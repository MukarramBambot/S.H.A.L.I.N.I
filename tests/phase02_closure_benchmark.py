"""Closure overhead: metadata journals/reconciliation/rollout, constant model-free fixtures."""
import argparse,json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter,process_time
from brain.contracts import BrainResponse
from brain.contracts.lifecycle import SQLiteRequestClaims,LifecycleOutcome,RequestState
from brain.contracts.lifecycle_runtime import RequestCoordinator,ProjectServices
from brain.contracts.adapters import MonotonicClock
from brain.knowledge.sqlite_store import BrainSQLiteStore
from tests.phase02_benchmark import run,summarize,CoreFixture
from tests.phase02_replay_benchmark import timed_run
from tests.test_v4_lifecycle import req
from brain.contracts.identity_rollout import prepare_rollout,IdentityRolloutConfig


def closure_run():
    startup=[];shutdown=[];claim=[];intent=[];outcome=[];migration=[];reconcile=[];backup=[];growth=[]
    cpu_start=process_time()
    with TemporaryDirectory() as directory:
        base=Path(directory);store=BrainSQLiteStore(str(base/'journal.db'));claims=SQLiteRequestClaims(store)
        for i in range(10):
            start=perf_counter();runtime=RequestCoordinator({'p':ProjectServices(core=CoreFixture())},claims,MonotonicClock())
            startup.append(perf_counter()-start)
            start=perf_counter();assert runtime.shutdown(3).settled;shutdown.append(perf_counter()-start)
            request=req(str(i));start=perf_counter();claims.claim(request);claim.append(perf_counter()-start)
            start=perf_counter();claims.execution_stage(request,1,'STARTED');intent.append(perf_counter()-start)
            start=perf_counter();claims.execution_stage(request,1,'COMMITTED');outcome.append(perf_counter()-start)
            claims.finish(request,LifecycleOutcome(BrainResponse(request.metadata,'completed'),RequestState.COMPLETED,verified_effects=1))
        for i in range(5):
            target=base/f'migration-{i}.db';legacy=BrainSQLiteStore(str(target))
            with legacy._get_connection() as conn:
                conn.execute('''CREATE TABLE v4_request_claims (request_id TEXT PRIMARY KEY,project_id TEXT NOT NULL,
                    session_id TEXT NOT NULL,user_id TEXT NOT NULL,trace_id TEXT NOT NULL,terminal TEXT,
                    verified_effects INTEGER NOT NULL DEFAULT 0,uncertain_effect INTEGER NOT NULL DEFAULT 0)''')
                conn.executemany("INSERT INTO v4_request_claims VALUES(?,'p','s','operator','t','COMPLETED',0,0)",[(str(j),) for j in range(100)])
            before=target.stat().st_size
            start=perf_counter();migrated=SQLiteRequestClaims(legacy);migration.append(perf_counter()-start)
            start=perf_counter();assert migrated.reconcile_legacy()==100;reconcile.append(perf_counter()-start)
            growth.append({'before':before,'after':target.stat().st_size,'archived':migrated.legacy_inventory()['tombstones']})
            start=perf_counter();prepare_rollout(target,base/f'backup-{i}.db',IdentityRolloutConfig(enabled=True));backup.append(perf_counter()-start)
    return {'coordinator_thread_startup':summarize(startup),'settled_idle_shutdown':summarize(shutdown),
            'legacy_claim':summarize(claim),'execution_intent':summarize(intent),'commit_record':summarize(outcome),
            'migration_100_legacy_records':summarize(migration),'reconcile_100_records':summarize(reconcile),
            'validated_backup_100_records':summarize(backup),'database_growth_bytes':growth,
            'process_cpu_seconds_for_closure_probes':process_time()-cpu_start,
            'worker_termination':'N/A: no new disposable worker; unsafe threads reported unsettled, not killed',
            'intent_probe':'metadata-only stage calls; no native file effect in benchmark'}

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    result=run();result['finite_window']=timed_run();result['closure']=closure_run()
    args.output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
