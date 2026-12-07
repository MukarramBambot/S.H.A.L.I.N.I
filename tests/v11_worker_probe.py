"""Harmless blocked-worker cancellation measurement; not a GUI/voice benchmark."""
import json,sys,time,statistics,math
from threading import Event,Thread
from brain.worker_supervisor import ReadWorkerSupervisor
from brain.contracts import ContractError
from tests.worker_fault_entries import stalled


def measure():
    samples=[]
    for index in range(5):
        worker=ReadWorkerSupervisor(_entry=stalled);token=Event();errors=[];deadline=time.monotonic()+10
        def check():
            if token.is_set():raise ContractError('cancelled')
            if time.monotonic()>=deadline:raise ContractError('deadline_exceeded')
        def run():
            try:worker.read('unused','qa',check,lambda:deadline-time.monotonic())
            except ContractError as exc:errors.append(exc.code)
        thread=Thread(target=run);thread.start()
        try:
            while time.monotonic()<deadline:
                with worker.lock:
                    ready=bool(worker.owned) and all(x.assigned for x in worker.owned.values())
                if ready:break
                time.sleep(.01)
            assert ready
            at=time.perf_counter();token.set();thread.join(4);samples.append((time.perf_counter()-at)*1000)
            assert not thread.is_alive() and errors==['cancelled'] and not worker.owned
        finally:
            token.set();thread.join(4);assert not worker.shutdown(2)
    return {'scope':'isolated supervised blocked worker','n':len(samples),'median_ms':statistics.median(samples),'p95_ms':max(samples),'samples_ms':samples}

if __name__=='__main__':
    report=measure()
    from pathlib import Path
    Path(sys.argv[1]).write_text(json.dumps(report,indent=2))
    print(json.dumps(report))
