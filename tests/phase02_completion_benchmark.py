"""Completion measurements; same baseline fixture plus bounded thread lifecycle probes."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event
from time import perf_counter
import tracemalloc
import psutil
from tests.phase02_benchmark import run, summarize, CoreFixture
from brain.contracts import BrainRequest, BrainResponse, ContextLimits, ModelSelection, RequestMetadata, StreamEvent
from brain.contracts.adapters import MonotonicClock
from brain.contracts.lifecycle import LifecycleLimits, SQLiteRequestClaims
from brain.contracts.lifecycle_runtime import ProjectServices, RequestCoordinator
from brain.knowledge.sqlite_store import BrainSQLiteStore

class StreamFixture(CoreFixture):
    def stream(self, request, messages):
        for i in range(20):yield StreamEvent(request.metadata,i,'text_delta',text='x')
        yield StreamEvent(request.metadata,20,'completed',response=BrainResponse(request.metadata,'completed'))

class BlockFixture(CoreFixture):
    def __init__(self):self.entered=Event()
    def stream(self, request):
        self.entered.set(); request.cancellation.event.wait(3)
        yield from super().stream(request)

def extended():
    clock=MonotonicClock(); process=psutil.Process()
    startup=[]; shutdown=[]; streams=[]; throughput=[]; cold=[]
    code='import time; s=time.perf_counter(); import brain.contracts.lifecycle_runtime; print(time.perf_counter()-s)'
    for _ in range(5):
        p=subprocess.run([sys.executable,'-c',code],capture_output=True,text=True,timeout=10,check=True)
        cold.append(float(p.stdout.strip()))
    with TemporaryDirectory() as directory:
        store=BrainSQLiteStore(str(Path(directory)/'bench.db')); claims=SQLiteRequestClaims(store,capacity=512)
        def req(i):return BrainRequest(RequestMetadata(str(i),str(i),'p','bench','trace-'+str(i)),'x',clock.now()+30,ModelSelection('tools'),ContextLimits(128,16))
        for _ in range(10):
            start=perf_counter(); runtime=RequestCoordinator({'p':ProjectServices(core=CoreFixture())},claims,clock)
            startup.append(perf_counter()-start)
            start=perf_counter(); assert runtime.shutdown(3).settled; shutdown.append(perf_counter()-start)
        runtime=RequestCoordinator({'p':ProjectServices(model=StreamFixture())},claims,clock)
        try:
            for i in range(10):
                start=perf_counter(); h=runtime.submit(req('stream-'+str(i)),route='model',stream_tokens=True)
                events=list(h.events(3)); assert sum(e.event_type.value=='TOKEN' for e in events)==20
                h.result(3); streams.append(perf_counter()-start)
        finally:assert runtime.shutdown(3).settled
        runtime=RequestCoordinator({'p':ProjectServices(core=CoreFixture())},claims,clock,LifecycleLimits(pending_requests=16))
        try:
            for batch in range(5):
                start=perf_counter(); jobs=[runtime.submit(req(f'batch-{batch}-{i}')) for i in range(10)]
                for h in jobs:h.result(3)
                throughput.append((perf_counter()-start)/10)
        finally:assert runtime.shutdown(3).settled
        block=BlockFixture(); runtime=RequestCoordinator({'p':ProjectServices(core=block)},claims,clock)
        tracemalloc.start(); before=process.memory_info().rss; traced_before=tracemalloc.get_traced_memory()[0]
        try:
            h=runtime.submit(req('active')); assert block.entered.wait(3)
            active={'rss_before':before,'rss_active':process.memory_info().rss,'traced_delta_bytes':tracemalloc.get_traced_memory()[0]-traced_before,'metrics':runtime.metrics()}
            h.cancel(); h.result(3)
        finally:
            tracemalloc.stop(); assert runtime.shutdown(3).settled
    return {'cold_module_import_fresh_interpreter':summarize(cold),'thread_coordinator_startup':summarize(startup),'settled_idle_shutdown':summarize(shutdown),'stream_20_tokens_end_to_end':summarize(streams),'batch_queue_seconds_per_request':summarize(throughput),'active_request_memory_one_blocked_fixture':active,'ipc':'not applicable: no new disposable runtime subprocess or IPC transport; cold-import measurement uses subprocess.run with fixed code, timeout and reap'}

if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--output',type=Path,required=True); args=parser.parse_args()
    result=run(); result['completion']=extended(); args.output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
