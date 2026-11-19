"""Replay-window overhead on constant fixtures; no neural or target-hardware claim."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
import psutil
from tests.phase02_benchmark import CoreFixture, run, summarize
from tests.v4_doubles import FakeClock
from brain.contracts import BrainRequest, ContextLimits, ModelSelection, RequestMetadata
from brain.contracts.adapters import MonotonicClock
from brain.contracts.lifecycle import LifecycleLimits, SQLiteRequestClaims
from brain.contracts.lifecycle_runtime import ProjectServices, RequestCoordinator
from brain.knowledge.sqlite_store import BrainSQLiteStore


def timed_run():
    clock=MonotonicClock(); wall=FakeClock(1000.0); process=psutil.Process()
    def request(i):return BrainRequest(RequestMetadata(str(i),str(i),'p','bench','trace-'+str(i)),
        'calculate 6 * 7',clock.now()+30,ModelSelection('tools'),ContextLimits(128,16))
    with TemporaryDirectory() as directory:
        store=BrainSQLiteStore(str(Path(directory)/'timed.db'))
        claims=SQLiteRequestClaims(store,capacity=4,validity_seconds=10,wall_clock=wall)
        before=process.memory_info().rss
        runtime=RequestCoordinator({'p':ProjectServices(core=CoreFixture())},claims,clock,LifecycleLimits(retained_requests=4))
        idle=process.memory_info().rss
        mint,dispatch,cleanup=[],[],[]; max_rows=0; old=None
        try:
            for i in range(30):
                if i and i%4==0:
                    with runtime._condition:assert runtime._condition.wait_for(lambda:not runtime._active,3)
                    wall.value+=11
                    start=perf_counter(); claims.prune(); cleanup.append(perf_counter()-start)
                start=perf_counter(); issued=claims.mint(request(i)); mint.append(perf_counter()-start)
                start=perf_counter(); h=runtime.submit(issued.request,identity=issued.identity); result=h.result(3)
                dispatch.append(perf_counter()-start); assert result.response.text=='42'
                if old is None:old=issued
                with store._get_connection() as conn:
                    max_rows=max(max_rows,conn.execute('SELECT count(*) FROM v4_request_claims').fetchone()[0])
            assert max_rows<=4
            metrics=runtime.metrics()
        finally:shutdown=runtime.shutdown(3); assert shutdown.settled
    return {'mint':summarize(mint),'managed_dispatch_finite_identity':summarize(dispatch),
            'expired_terminal_cleanup':summarize(cleanup),'max_claim_rows':max_rows,
            'capacity':4,'window_seconds':10,'idle_rss_delta_bytes':idle-before,'metrics':metrics,
            'shutdown':asdict(shutdown),
            'clock':'synthetic trusted wall clock advanced11seconds every4requests for cleanup; real perf_counter timings',
            'transactions':'mint1; finite coordinator validation/prune2; claim2; finish1. Clock floor commits independently of rejected claims.'}

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    result=run();result['finite_window']=timed_run()
    args.output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
