"""Actual existing T1 weights through opt-in coordinator; never trains/downloads."""
import argparse
from dataclasses import asdict
from hashlib import sha256
from dataclasses import replace
import importlib.metadata
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event,Thread
from time import monotonic,perf_counter
from uuid import uuid4
import platform
import sys
import psutil

from brain.backends.registry import BackendConfig,t1_registry
from brain.backends.manager import backend_runtime
from brain.contracts import BrainRequest,RequestMetadata,ModelSelection,ContextLimits
from brain.contracts.lifecycle import SQLiteRequestClaims,EventType
from brain.knowledge.sqlite_store import BrainSQLiteStore
from brain.resources.budget import ResourceBudget,ModelLease
from brain.resources.profiles import get_profile
from tests.phase02_benchmark import summarize


def make_request(output=16):
    rid=uuid4().hex
    return BrainRequest(RequestMetadata(rid,'s','p','qa',rid),'abc',monotonic()+120,
                        ModelSelection('t1',True),ContextLimits(1024,output))


def probe(checkpoint):
    checkpoint=checkpoint.absolute();files=('manifest.json','tokenizer.json','model.npz')
    before={x:sha256((checkpoint/x).read_bytes()).hexdigest() for x in files}
    process=psutil.Process();idle=process.memory_info().rss
    data={'environment':{'platform':platform.platform(),'python':sys.version,'interpreter':sys.executable,
                        'cpu':'Intel Core 5 210H','logical_cpus':psutil.cpu_count(),'ram_bytes':psutil.virtual_memory().total,
                        'tensorflow':importlib.metadata.version('tensorflow'),'numpy':importlib.metadata.version('numpy'),
                        'dependency_profile':'pre-existing host optional runtime; not a new clean locked T1 install'},
          'source_sha256_before':before,'training_performed':False,'download_performed':False}
    registration=[];selection=[]
    for _ in range(30):
        at=perf_counter();registry=t1_registry();registration.append(perf_counter()-at)
        at=perf_counter();registry.resolve('t1',selection=ModelSelection('t1',True));selection.append(perf_counter()-at)
    data.update(registration=summarize(registration),selection=summarize(selection))
    with TemporaryDirectory(prefix='shalini-v4-model-qa-') as temp:
        root=Path(temp);gov=ResourceBudget(get_profile('LOW-END'));gov.lease=ModelLease(root/'model.lock')
        cfg=BackendConfig(checkpoint.parent,checkpoint.name,before['manifest.json'])
        claims=SQLiteRequestClaims(BrainSQLiteStore(str(root/'requests.db')))
        runtime,manager=backend_runtime(cfg,claims,'p',governor=gov)
        try:
            at=perf_counter();first=runtime.submit(make_request(),route='model').result(120)
            data['cold_first_generation_seconds']=perf_counter()-at
            if first.response.error:raise RuntimeError(first.response.error.code)
            native=manager._adapter.native
            data['native_load_seconds']=native.load_seconds
            data['native_health']=native.health()
            data['tokenizer_ids']=native.tokenize('भारत café')
            from brain.transformer.tokenizer import T1Tokenizer
            assert data['tokenizer_ids']==T1Tokenizer().encode('भारत café')
            assert T1Tokenizer().decode(data['tokenizer_ids'])=='भारत café'
            # Comparison uses original inference semantics without training/format conversion.
            direct=native.generate([{'role':'user','content':'abc'}],{'max_tokens':16,'temperature':0.,'seed':0,'timeout_seconds':30})
            assert first.response.text==direct.text
            data['actual_result']={'text':first.response.text,'expected_original_text':direct.text,
                                   'prompt_tokens_from_original':direct.prompt_tokens,'completion_tokens_from_original':direct.completion_tokens,
                                   'mode':first.response.execution_mode,'stream_usage':None}
            warm=[];ttft=[];terminal_counts=[]
            for _ in range(10):
                at=perf_counter();h=runtime.submit(make_request(),route='model',stream_tokens=True);seen_first=None;events=[]
                for event in h.events(30):
                    events.append(event)
                    if event.event_type==EventType.TOKEN and seen_first is None:seen_first=perf_counter()-at
                result=h.result(30);assert result.response.text==direct.text
                warm.append(perf_counter()-at)
                if seen_first is not None:ttft.append(seen_first)
                terminal_counts.append(sum(e.event_type in (EventType.REQUEST_COMPLETED,EventType.REQUEST_FAILED,EventType.REQUEST_CANCELLED) for e in events))
                assert terminal_counts[-1]==1
            data['warm_generation']=summarize(warm);data['native_stream_first_chunk']=summarize(ttft)
            data['terminal_counts']=terminal_counts;data['health_after_inference']=asdict(manager.health())
            cancel=[];statuses=[]
            for _ in range(5):
                h=runtime.submit(make_request(128),route='model',stream_tokens=True)
                for e in h.events(30):
                    if e.event_type==EventType.TOKEN:
                        at=perf_counter();h.cancel();result=h.result(30);cancel.append(perf_counter()-at)
                        statuses.append(result.response.status);assert result.response.status=='cancelled';break
                assert statuses[-1]=='cancelled'
            data['cancellation_after_real_first_chunk']=summarize(cancel);data['cancel_statuses']=statuses
            assert runtime.submit(make_request(),route='model').result(30).response.text==direct.text
            data['recovered_generation']=True
            data['runtime_metrics']=runtime.metrics()
        finally:
            at=perf_counter();report=runtime.shutdown(5);health=manager.close();data['shutdown_seconds']=perf_counter()-at
            data['shutdown']={'settled':report.settled,'health':asdict(health),'lease_held':gov.lease.held}
            assert report.settled and health.state.value=='stopped' and not gov.lease.held
        buffered,buffer_manager=backend_runtime(replace(cfg,streaming=False),claims,'p',governor=gov)
        try:
            result=buffered.submit(make_request(),route='model').result(30)
            assert result.response.text==direct.text and result.response.error is None
            data['real_buffered_result']=result.response.text
        finally:
            assert buffered.shutdown(5).settled
            assert buffer_manager.close().state.value=='stopped' and not gov.lease.held
    data['source_sha256_after']={x:sha256((checkpoint/x).read_bytes()).hexdigest() for x in files}
    assert data['source_sha256_after']==before
    mem=process.memory_info();data['memory']={'idle_rss_before':idle,'rss_after':mem.rss,'peak_working_set':getattr(mem,'peak_wset',None),
                                            'meaning':'process RSS including TensorFlow runtime; unload does not promise allocator/runtime RSS release'}
    return data


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--checkpoint',required=True);parser.add_argument('--output',required=True);args=parser.parse_args()
    result=probe(Path(args.checkpoint));Path(args.output).write_text(json.dumps(result,indent=2)+'\n')
