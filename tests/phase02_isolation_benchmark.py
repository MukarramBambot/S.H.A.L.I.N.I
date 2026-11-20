"""Actual Windows spawn/job metrics, plus equivalent earlier coordinator fixtures."""
import argparse
import json
import platform
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
from time import monotonic, perf_counter
import psutil
from brain.contracts import ContractError
from brain.worker_supervisor import ReadWorkerSupervisor
from tests.worker_fault_entries import stalled
from tests.phase02_benchmark import summarize
from tests.phase02_execution_benchmark import actual_entry, run, timed_run


class Observed(ReadWorkerSupervisor):
    def __init__(self, **kw):
        super().__init__(**kw)
        self.started=perf_counter(); self.receives=0; self.ready=Event()
        self.startup=0; self.cleanup=0; self.worker_rss=0

    def _receive(self, owner, check, deadline):
        self.receives+=1
        if self.receives==2: self.ready.set()
        value=super()._receive(owner,check,deadline)
        if self.receives==1:
            self.startup=perf_counter()-self.started
            self.worker_rss=psutil.Process(owner.process.pid).memory_info().rss
        return value

    def _cleanup(self, owner):
        before=perf_counter();result=super()._cleanup(owner);self.cleanup=perf_counter()-before
        return result


def workers():
    process=psutil.Process();idle_before=process.memory_info().rss
    dispatch=[];startup=[];cleanup=[];cancel=[];rss=[];shutdown=[]
    cpu_before=process.cpu_times();worker_cpu=[]
    with TemporaryDirectory() as directory:
        path=Path(directory)/'fixture.txt';path.write_text('x'*2000)
        for _ in range(10):
            s=Observed();before=perf_counter()
            assert s.read(str(path),'r',lambda:None,lambda:10)=='x'*2000
            dispatch.append(perf_counter()-before);startup.append(s.startup);cleanup.append(s.cleanup);rss.append(s.worker_rss)
            before=perf_counter();assert not s.shutdown();shutdown.append(perf_counter()-before)
        for _ in range(10):
            s=Observed(_entry=stalled);token=Event();outcome=[]
            def check():
                if token.is_set():raise ContractError('cancelled')
            def call():
                try:s.read(str(path),'cancel',check,lambda:10)
                except ContractError as e:outcome.append(e.code)
            t=Thread(target=call);t.start();assert s.ready.wait(5)
            before=perf_counter();token.set();t.join(4);cancel.append(perf_counter()-before)
            assert not t.is_alive() and outcome==['cancelled'] and not s.shutdown()
    cpu_after=process.cpu_times()
    return {'fixture':'actual Windows spawn + closed2000char read; cancellation uses trusted stalled pure worker',
            'dispatch':summarize(dispatch),'startup_to_ready':summarize(startup),'cleanup':summarize(cleanup),
            'cancellation_to_reaped':summarize(cancel),'idle_shutdown':summarize(shutdown),
            'worker_ready_rss_bytes':rss,'worker_ready_rss_peak':max(rss),
            'parent_idle_rss_before':idle_before,'parent_idle_rss_after':process.memory_info().rss,
            'parent_peak_working_set':getattr(process.memory_info(),'peak_wset',None),
            'parent_cpu_seconds':cpu_after.user+cpu_after.system-cpu_before.user-cpu_before.system,
            'limits':{'workers':2,'queue':0,'ipc_bytes':16384,'job_processes':4,
                      'process_memory_bytes':256*1024**2,'job_memory_bytes':384*1024**2},
            'tree_cleanup':'actual descendant test verifies child PID absent after parent exit/job termination; benchmark read spawns no descendants',
            'remaining_children':[p.pid for p in process.children(recursive=True)]}


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',required=True);args=parser.parse_args()
    baseline=run();baseline['finite_window']=timed_run();baseline['actual_legacy_entry']=actual_entry()
    baseline['disposable_read']=workers();baseline['metadata']['cpu_marketing_name']='Intel Core 5 210H'
    baseline['metadata']['conditions']='CPython3.14.4 Windows AMD64; model-free; no physical i3 or real model inference'
    Path(args.output).write_text(json.dumps(baseline,indent=2)+'\n')
