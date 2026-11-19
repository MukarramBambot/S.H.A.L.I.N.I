"""Real legacy entry overhead plus unchanged model-free coordinator baseline."""
import argparse,json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event,Thread
from time import perf_counter,monotonic,process_time
from unittest.mock import patch
import psutil
from brain.agent import Agent
from brain import legacy_runtime
from brain.contracts import BrainRequest,RequestMetadata,ModelSelection,ContextLimits
from brain.execution_scope import execution_scope,current
from brain.knowledge.sqlite_store import BrainSQLiteStore
from tests.phase02_benchmark import run,summarize
from tests.phase02_replay_benchmark import timed_run


def actual_entry():
    samples=[];direct=[];cancellation=[];startup=[];shutdown=[];process=psutil.Process();cpu=process_time()
    with TemporaryDirectory() as directory:
        base=Path(directory);store=BrainSQLiteStore(str(base/'legacy.db'))
        before=process.memory_info();start=perf_counter();owned=legacy_runtime.LegacyBoundary(store);first_startup=perf_counter()-start
        idle=process.memory_info()
        with patch.object(legacy_runtime,'boundary',return_value=owned),patch.object(legacy_runtime,'_boundary',owned),patch.object(legacy_runtime,'_closing',False):
            actor=Agent()
            with patch('brain.agent.chat',return_value={'content':'42'}):
                for i in range(30):
                    request=BrainRequest(RequestMetadata(str(i),'direct','p','u',str(i)),'fixture',monotonic()+30,ModelSelection('legacy'),ContextLimits(1024,128))
                    with execution_scope(request):
                        start=perf_counter();assert actor.run('fixture')=='42';direct.append(perf_counter()-start)
                    start=perf_counter();assert actor.run('fixture')=='42';samples.append(perf_counter()-start)
            for i in range(10):
                entered=Event();actor=Agent();answers=[]
                def provider(*args,**kwargs):
                    entered.set();assert current().cancellation.event.wait(3);return {'content':'late'}
                def work():
                    try:actor.run('cancel')
                    except Exception as exc:answers.append(type(exc).__name__)
                with patch('brain.agent.chat',side_effect=provider):
                    worker=Thread(target=work);worker.start();assert entered.wait(3)
                    start=perf_counter();actor.cancel_pending();worker.join(3);cancellation.append(perf_counter()-start)
                    assert not worker.is_alive() and answers==['ContractError']
            start=perf_counter();report=owned.shutdown(3);shutdown.append(perf_counter()-start);assert report.settled
        for i in range(5):
            start=perf_counter();item=legacy_runtime.LegacyBoundary(BrainSQLiteStore(str(base/f'boot-{i}.db')));startup.append(perf_counter()-start)
            start=perf_counter();assert item.shutdown(3).settled;shutdown.append(perf_counter()-start)
        after=process.memory_info()
    return {'direct_real_agent_scoped_fixture':summarize(direct),'managed_real_agent':summarize(samples),
            'real_agent_cooperative_cancel':summarize(cancellation),'boundary_cold_store_startup':summarize(startup),
            'first_existing_store_boundary_startup_seconds':first_startup,'owned_shutdown':summarize(shutdown),
            'idle_rss_delta_bytes':idle.rss-before.rss,'peak_working_set_bytes':getattr(after,'peak_wset',None),
            'rss_after_bytes':after.rss,'cpu_seconds':process_time()-cpu,
            'cleanup':'all owned coordinator lanes settled; no new process worker/IPC/tree termination path',
            'fixture':'actual Agent.run with constant patched provider, no real inference/network/input; direct excludes coordinator/DB'}

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    result=run();result['finite_window']=timed_run();result['actual_legacy_entry']=actual_entry()
    args.output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
