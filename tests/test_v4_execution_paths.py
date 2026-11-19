"""Actual legacy entry/call-site containment, no live provider or model."""
import asyncio,json
from pathlib import Path
from threading import Event,Thread
from unittest.mock import Mock,patch
import pytest
import config
from brain.agent import Agent
from brain import legacy_runtime
REAL_BOUNDARY=legacy_runtime.boundary
from brain.contracts import BrainRequest,RequestMetadata,ModelSelection,ContextLimits,ContractError
from brain.contracts.api import CancellationToken
from brain.execution_scope import execution_scope
from tests.v4_doubles import FakeClock
from tests.test_v4_lifecycle import world

def run_thread(function):
    result=[]
    def run():
        try:result.append(function())
        except BaseException as exc:result.append(exc)
    thread=Thread(target=run);thread.start();return thread,result


def test_actual_agent_late_provider_tool_cannot_run_after_cancel():
    entered,release=Event(),Event();agent=Agent()
    def provider(*args,**kwargs):
        entered.set();assert release.wait(3)
        return {'role':'assistant','tool_calls':[{'id':'x','function':{'name':'get_time','arguments':{}}}]}
    with patch('brain.agent.chat',side_effect=provider),patch('brain.agent.dispatch') as tool:
        thread,result=run_thread(lambda:agent.run('time'))
        assert entered.wait(2);agent.cancel_pending()
        assert legacy_runtime.boundary().runtime.shutdown(.01).code=='shutdown_incomplete'
        release.set();thread.join(3)
        assert isinstance(result[0],ContractError) and not tool.called
        assert legacy_runtime.boundary().runtime.metrics()['active']==0


def test_real_agent_session_rejects_overlap_and_no_worker_replacement():
    entered,release=Event(),Event();agent=Agent()
    with patch('brain.agent.chat',side_effect=lambda *a,**k:(entered.set(),release.wait(3),{'content':'done'})[-1]):
        thread,_=run_thread(lambda:agent.run('one'));assert entered.wait(2)
        for _ in range(10):
            with pytest.raises(ContractError,match='busy'):agent.run('two')
        assert legacy_runtime.boundary().runtime.metrics()['active']==1
        release.set();thread.join(3)


def test_cancel_during_actual_legacy_bootstrap_prevents_generation(monkeypatch):
    entered,release=Event(),Event();original=legacy_runtime.boundary;agent=Agent()
    def blocked():entered.set();assert release.wait(3);return original()
    monkeypatch.setattr(legacy_runtime,'boundary',blocked)
    with patch('brain.agent.chat') as provider:
        thread,result=run_thread(lambda:agent.run('startup'));assert entered.wait(2)
        agent.cancel_pending();release.set();thread.join(3)
        assert isinstance(result[0],ContractError) and result[0].code=='cancelled' and not provider.called


def test_real_terminal_consent_late_yes_cannot_write(world):
    root,_,_,_=world;entered,release=Event(),Event();agent=Agent()
    proposal={'role':'assistant','tool_calls':[{'id':'w','function':{'name':'write_text_file','arguments':{'path':'proof.txt','content':'exact'}}}]}
    def input_line(*_):entered.set();assert release.wait(3);return 'yes'
    with patch.multiple(config,STRICT_WRITE_TEXT_FILE=True,STRICT_WRITE_PROJECT_ROOT=str(root)),patch('brain.agent.chat',return_value=proposal),patch('builtins.input',side_effect=input_line):
        thread,result=run_thread(lambda:agent.run('write proof'));assert entered.wait(2)
        agent.cancel_pending()
        assert agent._execution_handle.result(2).state.value=='CANCELLED'
        assert not thread.is_alive() or legacy_runtime.shutdown(.01).code=='shutdown_incomplete'
        release.set();thread.join(3)
    assert isinstance(result[0],ContractError) and not (root/'proof.txt').exists()


def test_actual_provider_timeout_and_late_response_checks():
    from brain.providers import _post
    request=BrainRequest(RequestMetadata('r','s','p','u','t'),'x',101,ModelSelection('legacy'),ContextLimits(128,16))
    response=Mock();response.__enter__=Mock(return_value=response);response.__exit__=Mock(return_value=False)
    def read(*_):request.cancellation.cancel();return b'{}'
    response.read.side_effect=read
    with patch('urllib.request.urlopen',return_value=response) as opened:
        with pytest.raises(ContractError,match='cancelled'):
            with execution_scope(request,FakeClock()):_post('http://fixture',{}, {},timeout=90)
    assert opened.call_args.kwargs['timeout']==1


def test_actual_provider_response_size_limit():
    from brain.providers import _post
    response=Mock();response.__enter__=Mock(return_value=response);response.__exit__=Mock(return_value=False)
    response.read.return_value=b'x'*1048577
    with patch('urllib.request.urlopen',return_value=response):
        with pytest.raises(ContractError,match='provider_output_limit'):_post('http://fixture',{}, {})
    response.read.assert_called_once_with(1048577)


def test_orchestrator_real_handle_scope_and_cancel_stops_capture(monkeypatch):
    from agents.orchestrator import Orchestrator
    memory=Mock();entered,release=Event(),Event()
    with patch('agents.orchestrator.MemoryManager',return_value=memory):owner=Orchestrator()
    def respond(*_):entered.set();assert release.wait(3);return 'late'
    monkeypatch.setattr(owner,'_respond',respond)
    thread,result=run_thread(lambda:owner.handle('question'))
    assert entered.wait(2);owner.cancel_pending();release.set();thread.join(3)
    assert isinstance(result[0],ContractError) and not memory.capture_async.called


def test_orchestrator_wave_propagates_scope_before_queued_step():
    from agents.orchestrator import Orchestrator
    from brain.execution_scope import current
    with patch('agents.orchestrator.MemoryManager'):owner=Orchestrator()
    seen=[]
    class Worker:
        def set_memory_context(self,*_):pass
        def run(self,*_):
            seen.append(current().metadata.request_id)
            current().cancellation.cancel();return 'first'
    steps=[{'id':'a','agent':'general','task':'one','depends_on':[]},{'id':'b','agent':'general','task':'two','depends_on':['a']}]
    monkey=patch('agents.orchestrator.make_agent',return_value=Worker())
    with monkey,patch.object(owner,'_respond',side_effect=lambda *_:owner._execute(steps)):
        with pytest.raises(ContractError,match='cancelled'):owner.handle('wave request')
    assert len(seen)==1


def test_memory_capture_is_request_owned_and_cancel_prevents_persistence():
    from memory.manager import MemoryManager
    request=BrainRequest(RequestMetadata('r','s','p','u','t'),'x',120,ModelSelection('legacy'),ContextLimits(128,16))
    with patch('memory.manager.get_memory',return_value=Mock()) as store:memory=MemoryManager()
    def response(*_,**__):request.cancellation.cancel();return {'content':'{"facts":["private"]}'}
    with patch('memory.manager.chat',side_effect=response),patch('memory.manager.threading.Thread') as thread:
        with pytest.raises(ContractError,match='cancelled'):
            with execution_scope(request,FakeClock()):memory.capture_async('three word question','reply')
    assert not thread.called and not memory.store.add_memory.called


def test_real_application_default_identity_and_close_cancel():
    from brain.application import application_session,close_application
    entered,release=Event(),Event()
    with patch.object(config,'BRAIN_CORE_ENABLED',False):owner=application_session('text',plain_legacy=True)
    assert isinstance(owner,Agent)
    with patch('brain.agent.chat',side_effect=lambda *a,**k:(entered.set(),release.wait(3),{'content':'late'})[-1]):
        thread,result=run_thread(lambda:owner.run('ask'));assert entered.wait(2)
        report=close_application();assert report.code=='shutdown_incomplete'
        release.set();thread.join(3)
    assert isinstance(result[0],ContractError)


def test_actual_global_legacy_queue_is_bounded_under_blocked_provider():
    entered,release=Event(),Event();calls=[]
    def provider(*args,**kwargs):
        calls.append(1);entered.set();assert release.wait(5);return {'content':'late'}
    owners=[Agent() for _ in range(18)];jobs=[]
    with patch('brain.agent.chat',side_effect=provider):
        jobs.append(run_thread(lambda:owners[0].run('active')));assert entered.wait(2)
        for owner in owners[1:17]:jobs.append(run_thread(lambda o=owner:o.run('pending')))
        runtime=legacy_runtime.boundary().runtime
        with runtime._condition:assert runtime._condition.wait_for(lambda:len(runtime._pending)==16,3)
        with pytest.raises(ContractError,match='queue_overload'):owners[17].run('overflow')
        assert runtime.metrics()['active']==1 and runtime.metrics()['live_threads']==4
        for owner in owners[:17]:owner.cancel_pending()
        release.set()
        for thread,result in jobs:
            thread.join(3);assert result and isinstance(result[0],ContractError)
    assert len(calls)==1 and runtime.shutdown(3).settled


@pytest.mark.parametrize('surface',['dashboard','hud'])
def test_actual_gui_bridge_rejects_duplicate_callback_during_startup(surface):
    if surface=='dashboard':from shalini_dashboard import ShaliniAPI
    else:from shalini_hud import ShaliniAPI
    owner=ShaliniAPI();entered,release=Event(),Event()
    def startup():entered.set();assert release.wait(3);return Mock(handle=Mock(return_value='42'))
    with patch.object(owner,'_orchestrator',side_effect=startup):
        thread,result=run_thread(lambda:owner.ask('one'));assert entered.wait(2)
        assert owner.ask('two')=='Another request is still settling.'
        release.set();thread.join(3);assert result==['42']


def test_actual_overlay_drops_late_widget_callback_after_close():
    from shalini_overlay import Overlay
    owner=Overlay.__new__(Overlay);owner._execution_closed=True;owner.root=Mock()
    owner._brain=Mock();owner._lock=__import__('threading').Lock()
    owner._brain.handle.return_value='late'
    owner._ask_worker('ask')
    owner.root.after.assert_not_called()


def test_actual_legacy_gui_routes_use_bounded_agent_and_keep_model_selection():
    from shalini_dashboard import ShaliniAPI as Dashboard
    from shalini_hud import ShaliniAPI as Hud
    from shalini_overlay import Overlay
    owner=Overlay.__new__(Overlay);owner._brain=None;owner._lock=__import__('threading').Lock();owner._bubble=Mock()
    from types import SimpleNamespace
    owner.root=SimpleNamespace(after=lambda delay,callback:callback())
    with patch.multiple(config,BRAIN_CORE_ENABLED=False,MEMORY_ENABLED=False),patch('agents.roster.Agent',Agent),patch('brain.agent.chat',return_value={'content':'42'}):
        assert Dashboard().ask('hi')=='42';assert Hud().ask('hi')=='42';owner._ask_worker('hi')
    owner._bubble.assert_called_once_with('42')
    assert legacy_runtime.boundary().runtime.metrics()['retained_requests']==6


def test_unified_cancel_callback_does_not_hold_control_lock_or_repeat():
    from brain.application import CoreHost
    from brain.request import BrainRequest as NativeRequest
    entered,release=Event(),Event();core=Mock()
    core.cancel_task.side_effect=lambda *_:(entered.set(),release.wait(3))
    host=CoreHost('tools',lambda:core);request=NativeRequest('x','text','s')
    host._active=request;host._core=core
    thread,_=run_thread(lambda:host.cancel(request));assert entered.wait(2)
    host.cancel(request);host.close()
    assert core.cancel_task.call_count==1
    release.set();thread.join(3)
    host._active=None;host._core=None


def test_actual_startup_shutdown_reaps_late_initialized_workers(monkeypatch,world):
    _,_,claims,_=world;entered,release=Event(),Event();created=[];original=legacy_runtime.LegacyBoundary
    def startup():
        entered.set();assert release.wait(3)
        item=original(claims.store);created.append(item);return item
    monkeypatch.setattr(legacy_runtime,'boundary',REAL_BOUNDARY)
    with patch.object(legacy_runtime,'LegacyBoundary',side_effect=startup),patch('brain.agent.chat') as provider:
        actor=Agent();thread,result=run_thread(lambda:actor.run('bootstrap'));assert entered.wait(2)
        report=legacy_runtime.shutdown(.01);assert report.code=='shutdown_incomplete'
        release.set();thread.join(3)
        assert isinstance(result[0],ContractError) and not provider.called
    assert created and created[0].shutdown(3).settled and created[0].runtime.metrics()['live_threads']==0


def test_actual_core_idle_close_keeps_single_owner_and_control_lock_free():
    from brain.application import CoreHost
    from brain.request import BrainRequest as NativeRequest
    entered,release=Event(),Event();core=Mock()
    core.unload_idle_model.side_effect=lambda:(entered.set(),release.wait(3))
    host=CoreHost('tools',lambda:core);host._core=core
    worker=Thread(target=host._unload_idle);host._idle_timer=worker;worker.start();assert entered.wait(2)
    try:
        closer,result=run_thread(host.close);closer.join(.5);assert not closer.is_alive()
        assert not core.close.called
        assert host.submit(NativeRequest('x','text','s'))['failure']=='busy'
    finally:release.set();worker.join(3)
    assert core.close.call_count==1 and host._core is None


def test_actual_file_search_checks_cancellation_between_entries(world):
    root,_,_,_=world
    for i in range(3):(root/f'{i}.txt').write_text('fixture')
    request=BrainRequest(RequestMetadata('r','s','p','u','t'),'x',120,ModelSelection('legacy'),ContextLimits(128,16))
    from tools.files import find_files
    request.cancellation.cancel()
    with pytest.raises(ContractError,match='cancelled'):
        with execution_scope(request,FakeClock()):find_files('*.txt',str(root))


def test_actual_gui_factory_block_is_admitted_and_late_init_rejected():
    from shalini_hud import ShaliniAPI
    from brain.application import close_application
    entered,release=Event(),Event();instance=Mock()
    def factory():entered.set();assert release.wait(3);return instance
    with patch.object(config,'BRAIN_CORE_ENABLED',False),patch('agents.orchestrator.Orchestrator',side_effect=factory):
        owner=ShaliniAPI();thread,result=run_thread(lambda:owner.ask('hi'));assert entered.wait(2)
        assert close_application().code=='shutdown_incomplete'
        release.set();thread.join(3)
    assert not instance.handle.called and result


def test_actual_provider_crash_is_sanitized_and_admission_recovers():
    actor=Agent()
    with patch('brain.agent.chat',side_effect=RuntimeError('private provider token')):
        with pytest.raises(ContractError,match='backend_failure') as error:actor.run('failure')
    assert 'private' not in str(error.value)
    with patch('brain.agent.chat',return_value={'content':'42'}):assert actor.run('recovery')=='42'
    assert legacy_runtime.boundary().runtime.metrics()['active']==0


def test_real_legacy_agent_cannot_substitute_provider_in_shalini_only_scope():
    request=BrainRequest(RequestMetadata('r','s','p','u','t'),'x',120,ModelSelection('t1',shalini_only=True),ContextLimits(128,16))
    with patch('brain.agent.chat') as provider:
        with pytest.raises(ContractError,match='model_policy_denied'):
            with execution_scope(request,FakeClock()):Agent().run('x')
    provider.assert_not_called()


def test_actual_provider_error_body_is_bounded_and_closed():
    import io,urllib.error
    from brain.providers import _post,Transient
    body=io.BytesIO(b'x'*100000)
    error=urllib.error.HTTPError('http://fixture',500,'failure',{},body)
    with patch('urllib.request.urlopen',side_effect=error):
        with pytest.raises(Transient):_post('http://fixture',{}, {})
    assert body.closed


def test_real_router_serializes_specialists_and_cancels_waiting_generation():
    from contextvars import copy_context
    from brain.router import chat
    request=BrainRequest(RequestMetadata('r','s','p','u','t'),'x',120,ModelSelection('legacy'),ContextLimits(128,16))
    entered,release=Event(),Event();provider=Mock()
    provider.chat.side_effect=lambda *a,**k:(entered.set(),release.wait(3),{'content':'late'})[-1]
    with pytest.raises(ContractError,match='cancelled'):
        with patch('brain.router.get_router',return_value=provider),execution_scope(request,FakeClock()):
            first_ctx=copy_context();second_ctx=copy_context()
            first,_=run_thread(lambda:first_ctx.run(chat,[]));assert entered.wait(2)
            second,_=run_thread(lambda:second_ctx.run(chat,[]))
            request.cancellation.cancel();release.set();first.join(3);second.join(3)
            assert provider.chat.call_count==1


def test_actual_legacy_tool_budget_stops_excess_read_dispatch():
    actor=Agent()
    calls=[{'id':str(i),'function':{'name':'get_time','arguments':{}}} for i in range(5)]
    with patch('brain.agent.chat',return_value={'role':'assistant','tool_calls':calls}),patch('brain.agent.dispatch',return_value='read') as dispatch:
        with pytest.raises(ContractError,match='tool_step_limit'):actor.run('many reads')
    assert dispatch.call_count==4


def test_real_directory_iteration_stops_after_cancelled_io_unit():
    from tools.files import list_dir
    from types import SimpleNamespace
    request=BrainRequest(RequestMetadata('r','s','p','u','t'),'x',120,ModelSelection('legacy'),ContextLimits(128,16))
    calls=[]
    def entries():
        calls.append(1);request.cancellation.cancel();yield SimpleNamespace(name='first')
        calls.append(2);yield SimpleNamespace(name='second')
    scan=Mock();scan.__enter__=Mock(return_value=entries());scan.__exit__=Mock(return_value=False)
    with patch('tools.files.os.scandir',return_value=scan):
        with pytest.raises(ContractError,match='cancelled'):
            with execution_scope(request,FakeClock()):list_dir('fixture')
    assert calls==[1]


def test_actual_failed_native_cleanup_is_retained_and_reported_not_retried():
    from brain.application import CoreHost,close_application
    host=CoreHost('tools');core=Mock();core.close.side_effect=RuntimeError('private cleanup details');host._core=core
    with patch('brain.application._host',host):
        assert close_application().code=='shutdown_incomplete'
        assert close_application().code=='shutdown_incomplete'
    assert host._core is core and host._cleanup_failure=='core_cleanup_failed' and core.close.call_count==1


def test_actual_blocked_native_close_does_not_serialize_shutdown_callers():
    from brain.application import CoreHost,close_application
    entered,release=Event(),Event();core=Mock()
    core.close.side_effect=lambda:(entered.set(),release.wait(3))
    host=CoreHost('tools');host._core=core
    with patch('brain.application._host',host):
        first,_=run_thread(close_application);assert entered.wait(2)
        second,result=run_thread(close_application);second.join(.5)
        try:assert not second.is_alive() and result[0].code=='shutdown_incomplete'
        finally:release.set();first.join(3);second.join(3)
    assert core.close.call_count==1


def test_late_queued_settlement_releases_dispatch_registration_on_shutdown():
    owner=Agent();owned=legacy_runtime.boundary()
    handle=Mock();handle.done=False;handle.result.side_effect=TimeoutError()
    with patch.object(owned.runtime,'submit',return_value=handle):
        with pytest.raises(ContractError,match='worker_unresponsive'):
            owned.invoke(owner,lambda:'never','queued',deadline=1)
    assert len(owned.jobs)==1
    handle.done=True
    assert owned.shutdown(3).settled and not owned.jobs


def test_duplicate_during_bootstrap_cannot_replace_active_cancel_token(monkeypatch):
    entered,release=Event(),Event();original=legacy_runtime.boundary;actor=Agent()
    def startup():entered.set();assert release.wait(3);return original()
    monkeypatch.setattr(legacy_runtime,'boundary',startup)
    with patch('brain.agent.chat') as provider:
        first,result=run_thread(lambda:actor.run('one'));assert entered.wait(2)
        with pytest.raises(ContractError,match='busy'):actor.run('two')
        actor.cancel_pending();release.set();first.join(3)
        assert isinstance(result[0],ContractError) and not provider.called


def test_invalid_legacy_cancel_token_is_rejected_before_handoff():
    with pytest.raises(ContractError,match='invalid_cancellation_token'):Agent().run('x',cancelled='invalid')
