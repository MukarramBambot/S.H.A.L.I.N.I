"""Actual Windows spawned processes/jobs, plus deterministic containment faults."""
import ctypes
import io
import json
from pathlib import Path
from threading import Event, Thread
from time import monotonic, sleep
from unittest.mock import patch
from urllib.error import HTTPError

import psutil
import pytest
from brain.contracts import ContractError, BrainRequest, RequestMetadata, ModelSelection, ContextLimits
from brain.execution_scope import execution_scope
from brain.worker_supervisor import ReadWorkerSupervisor, WindowsJob
from tests import worker_fault_entries as faults


def check_until(token, deadline):
    def check():
        if token.is_set(): raise ContractError('cancelled')
        if monotonic() >= deadline: raise ContractError('deadline_exceeded')
    return check


def invoke(s, path='unused', rid='r', token=None, seconds=5):
    token = token or Event(); deadline = monotonic() + seconds
    return s.read(path, rid, check_until(token, deadline), lambda: max(.001, deadline - monotonic()))


def thread_call(fn):
    values=[]
    def call():
        try: values.append(fn())
        except BaseException as e: values.append(e)
    t=Thread(target=call); t.start(); return t, values


def wait_owned(s, n=1):
    until=monotonic()+4
    while monotonic()<until:
        with s.lock:
            if len(s.owned)==n and all(o.assigned for o in s.owned.values()): return
        sleep(.01)
    pytest.fail('workers did not enter owned job')


def test_actual_scoped_registry_read_uses_spawn_and_reaps(tmp_path, monkeypatch):
    from tools import files, registry
    from brain import worker_supervisor as module
    p=tmp_path/'read.txt'; p.write_text('hello π' * 400, encoding='utf-8')
    s=ReadWorkerSupervisor(); monkeypatch.setattr(module,'supervisor',s)
    monkeypatch.setitem(registry._TOOLS['read_text_file'],'fn',lambda **k: pytest.fail('inline read'))
    req=BrainRequest(RequestMetadata('r','s','p','u','t'),'read',monotonic()+10,ModelSelection('legacy'),ContextLimits(128,16))
    before={p.pid for p in psutil.Process().children(recursive=True)}
    with execution_scope(req): assert registry.dispatch('read_text_file',{'path':str(p)}) == ('hello π'*400)[:2000]
    assert not s.owned and not s.shutdown()
    assert {p.pid for p in psutil.Process().children(recursive=True)} <= before


@pytest.mark.parametrize('entry,code',[(faults.crashed,'worker_crashed'),(faults.oversized,'ipc_failure'),
                                     (faults.malformed,'ipc_failure'),(faults.bad_ready,'ipc_failure')])
def test_real_fault_process_reaped(entry,code):
    s=ReadWorkerSupervisor(_entry=entry)
    with pytest.raises(ContractError,match=code): invoke(s)
    assert not s.owned and not s.shutdown()


def test_real_spawn_start_failure_has_no_leaked_slot(monkeypatch):
    s=ReadWorkerSupervisor(); original=s.context.Process
    def process(*a,**kw):
        p=original(*a,**kw)
        def fail(): raise OSError('private detail')
        p.start=fail; return p
    monkeypatch.setattr(s.context,'Process',process)
    with pytest.raises(ContractError,match='worker_start_failed'): invoke(s)
    assert not s.owned
    assert s.slots.acquire(False) and s.slots.acquire(False) and not s.slots.acquire(False)


def test_cancel_before_spawn_has_no_process():
    s=ReadWorkerSupervisor(); token=Event(); token.set()
    with patch.object(s.context,'Process') as start:
        with pytest.raises(ContractError,match='cancelled'): invoke(s,token=token)
    assert not start.called and not s.owned


def test_actual_blocked_worker_cancel_and_repeated_cancel_reaps():
    s=ReadWorkerSupervisor(_entry=faults.stalled); token=Event()
    t,v=thread_call(lambda:invoke(s,token=token)); wait_owned(s)
    pid=next(iter(s.owned.values())).process.pid
    for _ in range(8): token.set()
    t.join(4)
    assert not t.is_alive() and v[0].code=='cancelled'
    assert not psutil.pid_exists(pid) and not s.owned


def test_real_worker_execution_timeout_reaps():
    s=ReadWorkerSupervisor(_entry=faults.stalled)
    with pytest.raises(ContractError,match='deadline_exceeded|worker_unresponsive'): invoke(s,seconds=.3)
    assert not s.owned


def test_real_job_kills_descendant_after_worker_parent_exits():
    s=ReadWorkerSupervisor(_entry=faults.descendant)
    child=int(invoke(s))
    until=monotonic()+1
    while psutil.pid_exists(child) and monotonic()<until:sleep(.01)
    assert not psutil.pid_exists(child)
    assert not s.owned


def test_two_blocked_jobs_saturate_without_replacement():
    s=ReadWorkerSupervisor(_entry=faults.stalled); token=Event()
    first,a=thread_call(lambda:invoke(s,rid='one',token=token)); second,b=thread_call(lambda:invoke(s,rid='two',token=token))
    try:
        wait_owned(s,2)
        for _ in range(12):
            with pytest.raises(ContractError,match='worker_capacity'): invoke(s,rid='three')
        assert len(s.owned)==2
    finally: token.set(); first.join(4); second.join(4)
    assert a[0].code==b[0].code=='cancelled' and not s.owned


def test_shutdown_signals_active_job_and_rejects_new_work():
    s=ReadWorkerSupervisor(_entry=faults.stalled)
    t,v=thread_call(lambda:invoke(s)); wait_owned(s)
    pending=s.shutdown(0); assert pending==('r',)
    t.join(4)
    assert v[0].code=='cancelled' and not s.shutdown()
    with pytest.raises(ContractError,match='shutdown_incomplete'): invoke(s)


def test_failed_cleanup_retains_owner_and_capacity_until_reconciled(monkeypatch):
    s=ReadWorkerSupervisor(); original=WindowsJob.terminate
    monkeypatch.setattr(WindowsJob,'terminate',lambda self: (_ for _ in ()).throw(OSError('fault')))
    with pytest.raises(ContractError,match='shutdown_incomplete'): invoke(s,path=__file__)
    assert s.shutdown(0)==('r',)
    owner=s.owned['r']
    assert owner.cleanup_diagnostic[0]=='terminate_job'
    assert owner.cleanup_diagnostic[1]>=0 and owner.cleanup_diagnostic[2] is None
    monkeypatch.setattr(WindowsJob,'terminate',original)
    assert s._cleanup(owner) and not s.shutdown()


@pytest.mark.parametrize('args',[{'path':'x','operation':'shell'},{'path':'x','context':{}},{'path':17}])
def test_closed_read_schema_never_accepts_authority_or_commands(args):
    from tools import files, registry
    req=BrainRequest(RequestMetadata('r','s','p','u','t'),'read',monotonic()+5,ModelSelection('legacy'),ContextLimits(128,16))
    with execution_scope(req),pytest.raises(ContractError,match='invalid_worker_request'):
        registry.dispatch('read_text_file',args)


def test_missing_read_has_sanitized_failure_without_inline_fallback(tmp_path):
    s=ReadWorkerSupervisor()
    with pytest.raises(ContractError,match='read_transport_failure') as error:invoke(s,path=str(tmp_path/'secret.txt'))
    assert 'secret' not in str(error.value) and not s.owned


def test_ollama_http_error_closed_when_cancelled_during_retry():
    from brain.ollama_client import chat
    req=BrainRequest(RequestMetadata('r','s','p','u','t'),'x',monotonic()+5,ModelSelection('legacy'),ContextLimits(128,16))
    stream=io.BytesIO(b'private')
    def failed(*a,**k):
        req.cancellation.cancel(); raise HTTPError('http://localhost',503,'failed',{},stream)
    with execution_scope(req), patch('urllib.request.urlopen',side_effect=failed):
        with pytest.raises(ContractError,match='cancelled'):chat('fixture',[])
        # Scope exit also raises cancellation, so clear only after the assertion.
        req.cancellation.event.clear()
    assert stream.closed


def test_startup_handshake_timeout_reaps_unreleased_worker():
    s=ReadWorkerSupervisor(_entry=faults.no_ready)
    with pytest.raises(ContractError,match='deadline_exceeded|worker_unresponsive'):invoke(s,seconds=.3)
    assert not s.owned


def test_actual_named_pipe_read_cancel_terminates_blocked_file_io():
    from ctypes import wintypes as w
    from uuid import uuid4
    api=ctypes.WinDLL('kernel32',use_last_error=True)
    api.CreateNamedPipeW.argtypes=(w.LPCWSTR,w.DWORD,w.DWORD,w.DWORD,w.DWORD,w.DWORD,w.DWORD,ctypes.c_void_p)
    api.CreateNamedPipeW.restype=w.HANDLE
    api.ConnectNamedPipe.argtypes=(w.HANDLE,ctypes.c_void_p)
    api.DisconnectNamedPipe.argtypes=(w.HANDLE,)
    api.CloseHandle.argtypes=(w.HANDLE,)
    name='\\\\.\\pipe\\shalini-qa-'+uuid4().hex
    handle=api.CreateNamedPipeW(name,2,0,1,4096,4096,0,None)
    assert handle and handle != ctypes.c_void_p(-1).value
    connected, release=Event(),Event()
    def server():
        ok=api.ConnectNamedPipe(handle,None)
        assert ok or ctypes.get_last_error()==535
        connected.set(); release.wait(5)
    server_thread=Thread(target=server);server_thread.start()
    s=ReadWorkerSupervisor();token=Event()
    t,v=thread_call(lambda:invoke(s,path=name,token=token))
    try:
        assert connected.wait(4); wait_owned(s)
        pid=s.owned['r'].process.pid
        token.set(); t.join(4)
        assert not t.is_alive() and v[0].code=='cancelled'
        assert not psutil.pid_exists(pid) and not s.owned
    finally:
        token.set();release.set();api.DisconnectNamedPipe(handle);api.CloseHandle(handle)
        server_thread.join(2);t.join(3)


def test_real_http_block_retains_legacy_owner_until_transport_returns():
    from http.server import HTTPServer,BaseHTTPRequestHandler
    from brain.providers import _post
    from brain.agent import Agent
    from brain import legacy_runtime
    entered,release=Event(),Event()
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers['Content-Length'])); entered.set()
            assert release.wait(4)
            self.send_response(200);self.end_headers();self.wfile.write(b'{}')
        def log_message(self,*a):pass
    server=HTTPServer(('127.0.0.1',0),Handler)
    transport=Thread(target=server.handle_request);transport.start()
    agent=Agent()
    def model(*a,**kw):
        _post('http://127.0.0.1:'+str(server.server_port),{},{});return {'content':'late'}
    with patch('brain.agent.chat',side_effect=model):
        t,v=thread_call(lambda:agent.run('fixture'))
        try:
            assert entered.wait(3);agent.cancel_pending()
            assert legacy_runtime.boundary().runtime.shutdown(.01).code=='shutdown_incomplete'
            assert legacy_runtime.boundary().runtime.metrics()['active']==1
            for _ in range(8):
                with pytest.raises(ContractError,match='busy'):agent.run('extra')
        finally:
            release.set();t.join(4);transport.join(4);server.server_close()
    assert v[0].code=='cancelled' and not t.is_alive()


def test_embedding_cancel_is_not_keyword_fallback_and_body_is_bounded(monkeypatch):
    import memory.embed as embedding
    from unittest.mock import Mock
    monkeypatch.setattr(embedding,'_unavailable_until',0)
    req=BrainRequest(RequestMetadata('r','s','p','u','t'),'x',monotonic()+5,ModelSelection('legacy'),ContextLimits(128,16))
    response=Mock();response.__enter__=Mock(return_value=response);response.__exit__=Mock(return_value=False)
    response.read.return_value=b'x'*1048577
    with execution_scope(req),patch('urllib.request.urlopen',return_value=response) as opened:
        with pytest.raises(ContractError,match='provider_output_limit'):embedding.embed('x')
        response.read.assert_called_once_with(1048577)
        assert 0<opened.call_args.kwargs['timeout']<=5
        def cancelled(*a):req.cancellation.cancel();return b'{"embedding":[1]}'
        response.read.side_effect=cancelled
        with pytest.raises(ContractError,match='cancelled'):embedding.embed('x')
        req.cancellation.event.clear()


def test_scoped_memory_search_bounds_legacy_rows_and_blocks_late_capture(tmp_path):
    from memory.store import Memory
    memory=Memory(str(tmp_path/'memory.db'))
    try:
        memory.db.executemany('INSERT INTO memories(text,kind,embedding,ts) VALUES(?,?,?,?)',
                             [('match-'+str(i),'fact',None,i) for i in range(300)])
        memory.db.commit();queries=[];memory.db.set_trace_callback(queries.append)
        req=BrainRequest(RequestMetadata('r','s','p','u','t'),'x',monotonic()+5,ModelSelection('legacy'),ContextLimits(128,16))
        with execution_scope(req),patch('memory.store.embed',return_value=None):
            assert memory.search('match')
            assert any('LIMIT 256' in q for q in queries)
            req.cancellation.cancel()
            with pytest.raises(ContractError,match='cancelled'):memory.log_turn('assistant','late')
            req.cancellation.event.clear()
        assert memory.db.execute('SELECT COUNT(*) FROM turns').fetchone()[0]==0
    finally:memory.close()


def test_browser_read_never_launches_unowned_browser_and_bounds_remote_result(monkeypatch):
    from tools import browser
    from unittest.mock import Mock
    monkeypatch.setattr(browser,'_page',None)
    req=BrainRequest(RequestMetadata('r','s','p','u','t'),'x',monotonic()+5,ModelSelection('legacy'),ContextLimits(128,16))
    with execution_scope(req),patch.object(browser,'_page_handle',side_effect=AssertionError('unowned launch')):
        assert browser.browser_read()=='(no browser page is open)'
    page=Mock();page.locator.return_value.evaluate.return_value='safe'
    monkeypatch.setattr(browser,'_page',page)
    with execution_scope(req):assert browser.browser_read()=='safe'
    assert 'slice(0, 1500)' in page.locator.return_value.evaluate.call_args.args[0]


def test_router_cancel_never_attempts_provider_fallback_or_logs_private_error(monkeypatch):
    import config
    from brain.router import ModelRouter
    router=ModelRouter()
    monkeypatch.setattr(config,'PROVIDER_PRIORITY',['local','gemini'])
    req=BrainRequest(RequestMetadata('r','s','p','u','t'),'x',monotonic()+5,ModelSelection('legacy'),ContextLimits(128,16))
    with execution_scope(req),patch.object(router,'_call_local',side_effect=ContractError('cancelled')) as local:
        with pytest.raises(ContractError,match='cancelled'):router.chat([])
    assert local.call_count==1 and not router.route_log


def test_actual_owner_process_crash_closes_job_and_kills_worker_tree():
    import multiprocessing as mp
    context=mp.get_context('spawn');parent,child=context.Pipe(duplex=False)
    owner=context.Process(target=faults.crash_supervisor_owner,args=(child,))
    owner.start();child.close()
    try:
        assert parent.poll(8)
        # The Windows venv launcher may add a base-interpreter descendant.
        pids=json.loads(parent.recv_bytes(16384));assert 2<=len(pids)<=4
        owner.join(5);assert owner.exitcode==31
        until=monotonic()+3
        while any(psutil.pid_exists(pid) for pid in pids) and monotonic()<until:sleep(.01)
        assert all(not psutil.pid_exists(pid) for pid in pids)
    finally:
        if owner.is_alive():owner.terminate();owner.join(3)
        owner.close();parent.close()


def test_cancel_after_worker_response_discards_result_and_reaps():
    token=Event()
    class CancelAtResult(ReadWorkerSupervisor):
        def _receive(self,owner,check,deadline):
            value=super()._receive(owner,check,deadline)
            if value.startswith(b'{'): token.set()
            return value
    s=CancelAtResult()
    with pytest.raises(ContractError,match='cancelled'):invoke(s,path=__file__,token=token)
    assert not s.owned


def test_actual_job_enforces_memory_and_process_limits():
    from brain.inference.windows_job import _ExtendedLimits
    job=WindowsJob()
    try:
        limits=_ExtendedLimits()
        assert job._query(job._handle,9,ctypes.byref(limits),ctypes.sizeof(limits),None)
        assert limits.basic.flags & 0x2000
        assert limits.basic.active_limit==4
        assert limits.process_memory==256*1024**2 and limits.job_memory==384*1024**2
    finally:job.close()


def test_job_assignment_failure_never_releases_operation_and_reaps(monkeypatch):
    s=ReadWorkerSupervisor()
    monkeypatch.setattr(WindowsJob,'assign',lambda self,pid: (_ for _ in ()).throw(OSError('denied')))
    before={p.pid for p in psutil.Process().children(recursive=True)}
    with pytest.raises(ContractError,match='worker_start_failed'):invoke(s,path=__file__)
    assert not s.owned
    assert {p.pid for p in psutil.Process().children(recursive=True)}<=before


def test_cooperative_exit_still_checks_job_settlement(monkeypatch):
    s=ReadWorkerSupervisor(_entry=faults.cooperative);token=Event();terminated=[]
    original=WindowsJob.terminate
    def terminate(job):terminated.append(True);return original(job)
    monkeypatch.setattr(WindowsJob,'terminate',terminate)
    thread,values=thread_call(lambda:invoke(s,token=token));wait_owned(s)
    token.set();thread.join(4)
    assert values[0].code=='cancelled' and terminated and not s.owned


def test_exit_before_ready_is_owned_and_reaped():
    s=ReadWorkerSupervisor(_entry=faults.before_ready_exit)
    with pytest.raises(ContractError,match='worker_crashed'):invoke(s)
    assert not s.owned


def test_job_assignment_uses_owned_handle_not_pid(monkeypatch):
    from brain.inference.windows_job import KillOnCloseJob
    def refuse(*a):raise AssertionError('PID reopen forbidden')
    monkeypatch.setattr(KillOnCloseJob,'assign_pid',refuse)
    s=ReadWorkerSupervisor()
    assert invoke(s,path=__file__)
    assert not s.owned


def test_close_failure_after_process_close_is_recoverable(monkeypatch):
    s=ReadWorkerSupervisor();original=WindowsJob.close
    def fail(job):raise OSError('close failed')
    monkeypatch.setattr(WindowsJob,'close',fail)
    with pytest.raises(ContractError,match='shutdown_incomplete'):invoke(s,path=__file__)
    owner=s.owned['r']
    assert owner.process_closed and owner.phase=='unsettled' and not owner.servicing
    assert owner.cleanup_diagnostic[0]=='close_handles'
    assert not s.reconcile('r')
    monkeypatch.setattr(WindowsJob,'close',original)
    assert s.reconcile('r') and not s.owned and owner.phase=='settled'
    assert s.reconcile('r')
    assert s.slots.acquire(False) and s.slots.acquire(False) and not s.slots.acquire(False)


def test_reconcile_cannot_close_live_invocation():
    s=ReadWorkerSupervisor(_entry=faults.stalled);token=Event()
    thread,values=thread_call(lambda:invoke(s,token=token));wait_owned(s)
    assert not s.reconcile('r')
    token.set();thread.join(4)
    assert values[0].code=='cancelled' and not s.owned


def test_cancellation_during_assignment_never_releases_worker(monkeypatch):
    s=ReadWorkerSupervisor(_entry=faults.bad_ready);token=Event();original=WindowsJob.assign
    def assign(job,process):original(job,process);token.set()
    monkeypatch.setattr(WindowsJob,'assign',assign)
    with pytest.raises(ContractError,match='cancelled'):invoke(s,token=token)
    assert not s.owned


@pytest.mark.parametrize('seconds',[float('nan'),float('inf'),0,-1,301,True])
def test_invalid_deadline_never_starts_worker(seconds):
    s=ReadWorkerSupervisor()
    with patch.object(s.context,'Process') as start:
        with pytest.raises(ContractError,match='invalid_worker_request'):
            s.read('x','r',lambda:None,lambda:seconds)
    assert not start.called and not s.owned


def test_resource_admission_refusal_never_starts_worker():
    s=ReadWorkerSupervisor()
    def deny():raise ContractError('resource_limit')
    with patch.object(s.context,'Process') as start:
        with pytest.raises(ContractError,match='resource_limit'):s.read('x','r',deny,lambda:5)
    assert not start.called and not s.owned


def test_native_job_close_failure_preserves_handle(monkeypatch):
    job=WindowsJob();handle=job._handle;original=job._close
    monkeypatch.setattr(job,'_close',lambda h:0)
    with pytest.raises(OSError):job.close()
    assert job._handle==handle
    monkeypatch.setattr(job,'_close',original);job.close()
    assert job._handle is None


def test_member_handle_close_failure_is_retained(monkeypatch):
    job=WindowsJob();other=WindowsJob();handle=other._handle;other._handle=None
    original=job._close
    monkeypatch.setattr(job,'_close',lambda h:0 if h==handle else original(h))
    assert not job._release_members([handle]) and handle in job._pending_handles
    with pytest.raises(OSError):job.close()
    monkeypatch.setattr(job,'_close',original);job.close()
    assert not job._pending_handles and job._handle is None


def test_partial_start_failure_retains_unclosed_job(monkeypatch):
    s=ReadWorkerSupervisor();original=WindowsJob.close
    monkeypatch.setattr(s.context,'Pipe',lambda **kw:(_ for _ in ()).throw(OSError('pipe failed')))
    monkeypatch.setattr(WindowsJob,'close',lambda self:(_ for _ in ()).throw(OSError('close failed')))
    with pytest.raises(ContractError,match='shutdown_incomplete'):invoke(s)
    assert s.owned['r'].process is None and s.owned['r'].phase=='unsettled'
    monkeypatch.setattr(WindowsJob,'close',original)
    assert s.reconcile('r') and not s.owned


def test_original_budget_enforced_without_caller_clock():
    s=ReadWorkerSupervisor(_entry=faults.stalled);calls=[];started=monotonic()
    def remaining():calls.append(1);return .2
    with pytest.raises(ContractError,match='deadline_exceeded|worker_unresponsive'):
        s.read('unused','r',lambda:None,remaining)
    assert calls==[1] and monotonic()-started<3 and not s.owned


def test_shutdown_during_stop_handle_creation_is_not_lost(monkeypatch):
    s=ReadWorkerSupervisor();entered,release=Event(),Event();original=s.context.Event
    def paused():
        value=original();entered.set();assert release.wait(3);return value
    monkeypatch.setattr(s.context,'Event',paused)
    thread,values=thread_call(lambda:invoke(s,path=__file__))
    try:
        assert entered.wait(3)
        assert s.shutdown(0)==('r',)
    finally:release.set();thread.join(4)
    assert not thread.is_alive() and values[0].code=='cancelled' and not s.owned


def test_failed_member_settlement_retains_slot_for_reconciliation(monkeypatch):
    s=ReadWorkerSupervisor();original=WindowsJob.wait_members
    def uncertain(job,handles,timeout=.5):original(job,handles,timeout);return False
    monkeypatch.setattr(WindowsJob,'wait_members',uncertain)
    with pytest.raises(ContractError,match='shutdown_incomplete'):invoke(s,path=__file__)
    assert s.owned['r'].phase=='unsettled'
    assert s.owned['r'].cleanup_diagnostic[0]=='wait_members'
    monkeypatch.setattr(WindowsJob,'wait_members',original)
    assert s.reconcile('r') and not s.owned
