"""Genuine memory-to-T1 proof on existing local weights; no training/download."""
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from time import monotonic,perf_counter
from uuid import uuid4
from unittest.mock import patch
import argparse,json,platform,sys,importlib.metadata
import psutil

from brain.contracts import BrainRequest,RequestMetadata,ModelSelection,ContextLimits
from brain.contracts.adapters import StrictPermissionAdapter,MonotonicClock
from brain.contracts.memory import MemoryScope
from brain.contracts.lifecycle import SQLiteRequestClaims,EventType
from brain.backends.registry import BackendConfig
from brain.resources.budget import ResourceBudget,ModelLease
from brain.resources.profiles import get_profile
from brain.knowledge.sqlite_store import BrainSQLiteStore
from brain.knowledge.context_store import ContextStore
from brain.knowledge.context_service import memory_runtime


def request(root,text,output=16):
    rid=uuid4().hex
    return BrainRequest(RequestMetadata(rid,'s','p','qa',rid),text,monotonic()+120,ModelSelection('t1',True),
                        ContextLimits(1024,output),project_root=str(root))


def probe(checkpoint, *, reasoning=False):
    checkpoint=checkpoint.absolute();hashes={n:sha256((checkpoint/n).read_bytes()).hexdigest() for n in ('manifest.json','tokenizer.json','model.npz')}
    proc=psutil.Process();rss=proc.memory_info().rss;latest=[None]
    result={'environment':{'platform':platform.platform(),'python':sys.version,'cpu':'Intel Core 5 210H','logical_cpus':psutil.cpu_count(),
                          'ram_bytes':psutil.virtual_memory().total,'available_bytes_before':psutil.virtual_memory().available,
                          'tensorflow':importlib.metadata.version('tensorflow'),'numpy':importlib.metadata.version('numpy')},
            'source_hashes_before':hashes,'training':False,'download':False,'real_inference':True}
    with TemporaryDirectory(prefix='shalini-v4-memory-qa-') as temp:
        root=Path(temp);base=BrainSQLiteStore(str(root/'brain.db'));base.save_project('p','QA',str(root))
        store=ContextStore(base,MemoryScope('p','qa','s'));store.initialize(root/'pre-memory-backup.db')
        claims=SQLiteRequestClaims(base);clock=MonotonicClock()
        previews=[];permission=StrictPermissionAdapter('p',str(root),clock,confirm=lambda p:(previews.append(p),True)[-1])
        cfg=BackendConfig(checkpoint.parent,checkpoint.name,hashes['manifest.json'])
        governor=ResourceBudget(get_profile('LOW-END'));governor.lease=ModelLease(root/'model.lock')
        def context(a):latest[0]=a
        runtime,core=memory_runtime(cfg,store,claims,permission,governor=governor,on_context=context,priority=('memory','recent'),reasoning=reasoning)
        def call(op=None,text='planet abc',output=16):
            message='/memory '+json.dumps(op) if op is not None else text
            h=runtime.submit(request(root,message,output),route='core');outcome=h.result(120)
            if outcome.response.error:raise RuntimeError(outcome.response.error.code)
            return outcome
        try:
            call({'action':'create','id':'planet','content':'planet note supplied by user','origin':'user'})
            if reasoning:
                response=call(text='/reason '+json.dumps({'version':'shalini.reasoning/1','steps':[{'op':'quote','id':'planet'}]}))
                assert json.loads(response.response.text)['results'][0]['status']=='grounded'
                result['reasoning_grounding']=True
                import statistics
                call({'action':'create','id':'structured','content':'{"attempts":3}'})
                workflows={
                    'arithmetic':[{'op':'calculate','expression':'123.125 / 7'}],
                    'dependent':[{'step_id':'a','op':'calculate','expression':'6+4'},
                                 {'step_id':'b','op':'calculate','operator':'*','left':{'ref':'a'},'right':3},
                                 {'op':'compare','operator':'eq','left':{'ref':'b'},'right':30}],
                    'structured':[{'step_id':'a','op':'field','id':'structured','field':'attempts'},
                                  {'op':'compare','operator':'eq','left':{'ref':'a'},'right':3}],
                    'quotation':[{'op':'quote','id':'planet'}]}
                result['reasoning_benchmark']={}
                for name,steps in workflows.items():
                    samples=[]
                    for _ in range(20):
                        at=perf_counter()
                        verified=call(text='/reason '+json.dumps({'version':'shalini.reasoning/1','steps':steps}))
                        samples.append(perf_counter()-at)
                        assert all(x['status'] in ('verified','grounded') for x in json.loads(verified.response.text)['results'])
                    result['reasoning_benchmark'][name]={'n':20,'p50_seconds':statistics.median(samples),'p95_seconds':sorted(samples)[18]}

            call({'action':'session','enabled':True,'revision':0})
            before=perf_counter();first=call();result['cold_context_generation_seconds']=perf_counter()-before
            assembly=latest[0];native=core.model._adapter.native
            assert any(x.record.record_id=='planet' for x in assembly.sources)
            assert native.count_tokens(assembly.messages[0][1])+1==assembly.input_tokens
            assert assembly.input_tokens+assembly.reserved_output<=1024
            original=native.generate([{'role':r,'content':t} for r,t in assembly.messages],
                                     {'max_tokens':16,'temperature':0.,'seed':0,'timeout_seconds':30})
            assert original.text==first.response.text
            result['first']={'text':first.response.text,'original_native_text':original.text,'input_tokens':assembly.input_tokens,
                             'output_reserved':assembly.reserved_output,'sources':[{'id':x.record.record_id,'revision':x.record.revision,
                             'origin':x.record.provenance.origin,'method':x.method} for x in assembly.sources],
                             'verification':first.response.verification,'execution_mode':first.response.execution_mode}
            turns=json.loads(call({'action':'list','category':'turn'}).response.text)
            stored=json.loads(turns[0]['record']['content'])
            assert stored['user_text']=='planet abc' and stored['assistant_text']==first.response.text
            result['history_after_first']=len(turns)
            at=perf_counter();call();result['warm_context_generation_seconds']=perf_counter()-at
            before_turns=json.loads(call({'action':'list','category':'turn'}).response.text)
            native=core.model._adapter.native;actual_model=native.model;real_token=actual_model.generate_token
            computed,release=Event(),Event()
            def token(*args,**kwargs):
                value=real_token(*args,**kwargs);computed.set()
                if not release.wait(5):raise RuntimeError('QA synchronization timeout')
                return value
            with patch.object(actual_model,'generate_token',side_effect=token):
                h=runtime.submit(request(root,'planet abc',128),route='core',stream_tokens=True)
                assert computed.wait(30);at=perf_counter();h.cancel();release.set();cancelled=h.result(30)
                result['actual_token_boundary_cancel_seconds']=perf_counter()-at
                assert cancelled.response.status=='cancelled'
            del actual_model,real_token
            after_turns=json.loads(call({'action':'list','category':'turn'}).response.text)
            assert len(before_turns)==len(after_turns)
            result['cancelled_turn_not_persisted']=True
            at=perf_counter();report=runtime.shutdown(5);health=core.close();result['first_shutdown_seconds']=perf_counter()-at
            assert report.settled and health.state.value=='stopped' and not governor.lease.held
            # Restart same DB and scope; session policy/history/facts survive, buffered mode explicit.
            reopened=ContextStore(base,MemoryScope('p','qa','s'));reopened.initialize(root/'unused-restart-backup.db')
            runtime,core=memory_runtime(replace(cfg,streaming=False),reopened,claims,permission,
                                       governor=governor,on_context=context,priority=('memory','recent'),reasoning=reasoning)
            saved=call({'action':'get','id':'planet'});assert json.loads(saved.response.text)['content']=='planet note supplied by user'
            assert json.loads(call({'action':'session_get'}).response.text)['enabled']
            at=perf_counter();buffered=call();result['restart_buffered_context_seconds']=perf_counter()-at
            assembly=latest[0];native=core.model._adapter.native
            original=native.generate([{'role':r,'content':t} for r,t in assembly.messages],
                                     {'max_tokens':16,'temperature':0.,'seed':0,'timeout_seconds':30})
            assert original.text==buffered.response.text
            assert any(x.record.category=='turn' for x in assembly.sources)
            result['restart']={'buffered_text':buffered.response.text,'same_as_original':True,'history_sources':sum(x.record.category=='turn' for x in assembly.sources),
                               'fact_retrieved':True,'context_tokens':assembly.input_tokens,'output_reserved':assembly.reserved_output}
            call({'action':'delete','id':'planet','revision':1})
            assert json.loads(call({'action':'search','query':'planet'}).response.text)==[]
            result['deletion_verified']=True;result['previews']=len(previews)
        finally:
            assert runtime.shutdown(5).settled
            assert core.close().state.value=='stopped' and not governor.lease.held
    result['source_hashes_after']={n:sha256((checkpoint/n).read_bytes()).hexdigest() for n in hashes}
    assert result['source_hashes_after']==hashes
    result['memory']={'idle_rss_before':rss,'rss_after':proc.memory_info().rss,'peak_working_set':getattr(proc.memory_info(),'peak_wset',None)}
    result['claim']='Context supplied/retrieved/persisted; no semantic recall, general coding, physicali3 or secure-erasure claim'
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--checkpoint',required=True);parser.add_argument('--output',required=True);args=parser.parse_args()
    Path(args.output).write_text(json.dumps(probe(Path(args.checkpoint)),indent=2)+'\n')
