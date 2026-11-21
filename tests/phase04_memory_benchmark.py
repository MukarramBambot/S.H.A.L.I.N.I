"""Bounded local memory dataset/latency probe; model-free, not semantic evaluation."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from time import perf_counter,monotonic,time
import argparse,json,platform,sys
import psutil

from brain.knowledge.sqlite_store import BrainSQLiteStore
from brain.knowledge.context_store import ContextStore,terms
from brain.knowledge.context_service import memory_runtime
from brain.contracts.memory import MemoryScope,MemoryQuery,_memory_admission
from brain.contracts.adapters import StrictPermissionAdapter,MonotonicClock
from brain.contracts.lifecycle import SQLiteRequestClaims
from brain.backends.manager import BackendManager
from brain.backends.registry import BackendRegistry,BackendConfig
from brain.contracts.model_backend import BackendIdentity,BackendCapabilities
from tests.test_v4_memory import Echo,req
from tests.test_v4_backends import Governor
from tests.phase02_benchmark import summarize


def probe(size=1000):
    process=psutil.Process();rss=process.memory_info().rss
    result={'fixture':'nonprivate1000row SQLite fixture; deterministic fake model, no neural/semantic claim',
            'platform':platform.platform(),'python':sys.version,'cpu':'Intel Core 5 210H','logical_cpus':psutil.cpu_count(),
            'ram_bytes':psutil.virtual_memory().total,'dataset_rows':size}
    with TemporaryDirectory(prefix='shalini-v4-memory-bench-') as temp:
        root=Path(temp);at=perf_counter();base=BrainSQLiteStore(str(root/'brain.db'));base.save_project('p','QA',str(root))
        store=ContextStore(base,MemoryScope('p','u','s'));store.initialize(root/'backup.db');result['startup_seconds']=perf_counter()-at
        def footprint():return sum(p.stat().st_size for p in (root/'brain.db',root/'brain.db-wal',root/'brain.db-shm') if p.exists())
        result['database_bytes_before_seed']=footprint()
        # Trusted admin fixture construction, not bypassing request APIs for measured mutations.
        now=int(time())
        with base._get_connection() as conn:
            fts=conn.execute('SELECT fts FROM v4_memory_schema').fetchone()[0];result['fts5_supported']=bool(fts)
            byte_sizes=[]
            for i in range(size):
                text=f'planet group{i%20} bounded private fixture item{i}'
                byte_sizes.append(len(text.encode()))
                cursor=conn.execute("INSERT INTO v4_memory_records(project,owner,session,record_id,category,content,created,updated,expires,origin,source_id,revision,deleted) VALUES('p','u','s',?,'explicit',?,?,?,?, 'user','fixture',1,0)",
                                    ('seed'+str(i),text,now,now,now+365*86400))
                key=cursor.lastrowid
                conn.executemany("INSERT INTO v4_memory_terms VALUES('p','u','s',?,?,?)",[(w,key,now) for w in terms(text)])
                if fts:conn.execute('INSERT INTO v4_memory_fts(rowid,content) VALUES(?,?)',(key,text))
            result['seed_content_bytes']={'min':min(byte_sizes),'max':max(byte_sizes),'total':sum(byte_sizes)}
        result['database_bytes_after_seed']=footprint()
        clock=MonotonicClock();permissions=StrictPermissionAdapter('p',str(root),clock,confirm=lambda p:True)
        registry=BackendRegistry();registry.register(BackendIdentity('t1'),BackendCapabilities(),Echo)
        config=BackendConfig(root,'unused','f'*64);model=BackendManager(config,registry=registry,governor=Governor(),clock=clock)
        claims=SQLiteRequestClaims(base);runtime,core=memory_runtime(config,store,claims,permissions,model=model)
        def call(op=None):
            text='/memory '+json.dumps(op) if op else 'planet group1'
            result_=runtime.submit(req(root,text),route='core').result(5)
            if result_.response.error:raise RuntimeError(result_.response.error.code)
            return result_
        inserts=[];updates=[];fts_samples=[];keyword=[];context=[];pipeline=[]
        original=core.build_context
        def timed(r):
            at=perf_counter();value=original(r);context.append(perf_counter()-at);return value
        core.build_context=timed
        try:
            for i in range(20):
                at=perf_counter();call({'action':'create','id':'bench'+str(i),'content':'planet insert record'});inserts.append(perf_counter()-at)
            for i in range(20):
                at=perf_counter();call({'action':'update','id':'bench'+str(i),'revision':1,'content':'planet updated record'});updates.append(perf_counter()-at)
            for _ in range(20):
                at=perf_counter();call({'action':'search','query':'planet group1'});fts_samples.append(perf_counter()-at)
            with base._get_connection() as conn:conn.execute('UPDATE v4_memory_schema SET fts=0')
            for _ in range(20):
                at=perf_counter();call({'action':'search','query':'planet group1'});keyword.append(perf_counter()-at)
            with base._get_connection() as conn:conn.execute('UPDATE v4_memory_schema SET fts=?',(int(fts),))
            for _ in range(20):
                at=perf_counter();call();pipeline.append(perf_counter()-at)
            concurrent=[];failures=[]
            def reads():
                for _ in range(10):
                    r=req(root);at=perf_counter()
                    try:
                        with _memory_admission(r):store.search(r,MemoryQuery('planet'),lambda:r.remaining(clock))
                        concurrent.append(perf_counter()-at)
                    except Exception as exc:failures.append(getattr(exc,'code',type(exc).__name__))
            at=perf_counter();threads=[Thread(target=reads) for _ in range(4)]
            for thread in threads:thread.start()
            for thread in threads:thread.join(5)
            assert all(not t.is_alive() for t in threads)
            result.update(insert=summarize(inserts),update=summarize(updates),keyword=summarize(keyword),
                          fts=summarize(fts_samples),context_build=summarize(context),model_free_pipeline=summarize(pipeline),
                          concurrent={'threads':4,'attempts':40,'completed':len(concurrent),'errors':failures,
                                      'elapsed_seconds':perf_counter()-at,'successful_latency':summarize(concurrent) if concurrent else None},
                          database_bytes_after=footprint(),runtime_metrics=runtime.metrics())
        finally:
            assert runtime.shutdown(5).settled;core.close()
        at=perf_counter();reopen=ContextStore(base,MemoryScope('p','u','s'));reopen.initialize(root/'unused-reopen.db')
        result['restart_integrity_seconds']=perf_counter()-at;reopen.close()
    memory=process.memory_info();result['memory']={'idle_rss_before':rss,'rss_after':memory.rss,'peak_working_set':getattr(memory,'peak_wset',None)}
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',required=True);args=parser.parse_args()
    Path(args.output).write_text(json.dumps(probe(),indent=2)+'\n')
