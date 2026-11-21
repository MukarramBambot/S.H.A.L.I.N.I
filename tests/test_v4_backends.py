"""Versioned backend integration faults; no neural training or optional runtime."""
import asyncio
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from threading import Event,Thread
from time import monotonic,sleep
from types import SimpleNamespace
from unittest.mock import Mock,patch
import json
import subprocess
import pytest

from brain.backends.registry import BackendConfig,BackendRegistry,t1_registry
from brain.backends.manager import BackendManager,backend_runtime
from brain.backends.t1 import T1Adapter,_snapshot
from brain.contracts import BrainRequest,RequestMetadata,ModelSelection,ContextLimits,ContractError
from brain.contracts.model_backend import (BackendIdentity,BackendCapabilities,GenerationParameters,_model_admission,
    GenerationRequest,GenerationChunk,HealthState,PROTOCOL)
from brain.contracts.lifecycle import SQLiteRequestClaims
from brain.knowledge.sqlite_store import BrainSQLiteStore
from brain.resources.profiles import get_profile
from brain.resources.budget import BudgetExceededError


class Governor:
    def __init__(self):
        self.profile=get_profile('LOW-END');self.monitor=SimpleNamespace(snapshot=lambda:{'available':True})
        self.lease=SimpleNamespace(release=Mock());self.admit_model=Mock();self.check_memory=Mock()
    def reserve_model(self,owner,kind,path):self.admit_model(kind,path)
    def release_model(self,owner):self.lease.release()


class Fake:
    def __init__(self, cfg, clock):self.closed=0;self.cancelled=0
    def load(self,req,check):check()
    def stream(self,generation,request,check):
        for i,text in enumerate(('a','b')):check();yield GenerationChunk(i,text,not generation.streaming)
    def cancel(self):self.cancelled+=1
    def close(self):self.closed+=1


def artifact_fixture():
    """Non-model bytes for pre-load rejection tests, NOT a trained checkpoint."""
    weights=b'not-neural-weights-test-only'
    manifest={'version':2,'architecture':'t1-decoder-v1','steps':1,'parameters':25824,
              'config':{'vocab_size':258,'max_context_length':1024,'hidden_dim':32,'intermediate_dim':64,
                        'num_layers':1,'num_heads':2,'num_kv_heads':1,'eps':1e-5,'dropout_rate':0.},
              'sha256':{'model.npz':sha256(weights).hexdigest()}}
    tokenizer=json.dumps({'bos':256,'eos':257,'size':258,'type':'utf8-byte','version':1}).encode()
    return manifest,tokenizer,weights


def request(rid='r',*,seconds=120,selection=None,output=16,context=1024,text='abc'):
    return BrainRequest(RequestMetadata(rid,'s','p','u',rid),text,monotonic()+seconds,
                        selection or ModelSelection('t1',True),ContextLimits(context,output))


@pytest.fixture
def setup(tmp_path):
    created=[]
    def create(adapter=Fake,*,cfg=None,caps=None,governor=None):
        config=cfg or BackendConfig(tmp_path,'artifact','f'*64)
        registry=BackendRegistry()
        registry.register(BackendIdentity('t1'),caps or BackendCapabilities(),adapter)
        claims=SQLiteRequestClaims(BrainSQLiteStore(str(tmp_path/('db'+str(len(created))+'.db'))))
        runtime,manager=backend_runtime(config,claims,'p',registry=registry,governor=governor or Governor())
        created.append((runtime,manager));return runtime,manager
    yield create
    for runtime,manager in created:
        assert runtime.shutdown(3).settled
        assert manager.close().state==HealthState.STOPPED


def complete(runtime,req=None):return runtime.submit(req or request(),route='model').result(4)


@pytest.mark.parametrize('kw',[
    {'output_tokens':True},{'output_tokens':129},{'temperature':float('nan')},{'temperature':6},
    {'seed':True},{'seed':-1}])
def test_invalid_parameters_rejected(kw):
    with pytest.raises(ContractError,match='invalid_generation_request'):GenerationParameters(**kw)


@pytest.mark.parametrize('kw,code',[
    ({'protocol':'future'},'backend_protocol_mismatch'),({'task':'classification'},'unsupported_capability'),
    ({'messages':(('user',1),)},'invalid_generation_request'),({'messages':[('user','x')]},'invalid_generation_request')])
def test_generation_contract_validates_frozen_boundary(kw,code):
    values=dict(metadata=request().metadata,messages=(('user','x'),),parameters=GenerationParameters(),context_tokens=128)
    with pytest.raises(ContractError,match=code):GenerationRequest(**(values|kw))


def test_registry_protocol_duplicate_unknown_external_denial():
    r=t1_registry();assert r.resolve('t1').capabilities.native_streaming
    with pytest.raises(ContractError,match='duplicate_backend'):r.register(BackendIdentity('t1'),BackendCapabilities(),Fake)
    with pytest.raises(ContractError,match='backend_not_allowed'):r.resolve('qwen',selection=ModelSelection('t1',True))
    with pytest.raises(ContractError,match='backend_protocol_mismatch'):BackendIdentity('x',protocol='other')
    with pytest.raises(ContractError,match='backend_not_found'):BackendRegistry().resolve('t1')
    with pytest.raises(ContractError,match='backend_not_allowed'):r.register(BackendIdentity('qwen','qwen',False),BackendCapabilities(),Fake)


@pytest.mark.parametrize('fields',[{'artifact':'../escape'},{'artifact':'C:/escape'},{'artifact':'\\escape'},{'artifact':'x:stream'},
    {'context_tokens':2048},{'streaming':'yes'},{'pending_requests':17},{'buffered_events':2},
    {'threads':0},{'manifest_sha256':'no'},{'cleanup_seconds':0}])
def test_config_rejects_invalid_or_untrusted_values(tmp_path,fields):
    with pytest.raises(ContractError):BackendConfig(**(dict(approved_root=tmp_path,artifact='ok',manifest_sha256='f'*64)|fields))


def test_toml_has_no_import_root_or_plugin_injection(tmp_path):
    text='[backend]\nartifact="ok"\nmanifest_sha256="'+'f'*64+'"\n'
    assert BackendConfig.from_toml(text,approved_root=tmp_path).backend_id=='t1'
    for extra in ('plugin="os.system"','approved_root="C:/"','device="cuda"'):
        with pytest.raises(ContractError,match='invalid_backend_config'):
            BackendConfig.from_toml(text+extra,approved_root=tmp_path)


def test_direct_request_id_cannot_bypass_scheduler(setup):
    _,manager=setup()
    with pytest.raises(ContractError,match='model_admission_required'):
        list(manager.stream(request(),[{'role':'user','content':'x'}]))
    assert manager.health().state==HealthState.UNINITIALIZED


def test_real_lifecycle_bridge_orders_identity_text_terminal_and_replay(setup):
    runtime,manager=setup();req=request();handle=runtime.submit(req,route='model')
    outcome=handle.result(3);events=list(handle.events(.1))
    assert outcome.response.text=='ab' and outcome.response.verification=='unverified'
    assert manager.health().state==HealthState.READY and manager.health().inference_verified
    assert [e.sequence for e in events]==list(range(len(events)))
    assert all(e.metadata==req.metadata for e in events)
    with pytest.raises(ContractError,match='duplicate_request'):runtime.submit(req,route='model')
    assert sum(e.event_type.value in ('REQUEST_COMPLETED','REQUEST_FAILED','REQUEST_CANCELLED') for e in events)==1


def test_buffered_backend_not_simulated_stream(setup,tmp_path):
    class Buffered(Fake):
        def stream(self,g,r,c):yield GenerationChunk(0,'ab',True)
    runtime,_=setup(Buffered,cfg=BackendConfig(tmp_path,'x','f'*64,streaming=False),
                    caps=BackendCapabilities(native_streaming=False))
    assert complete(runtime).response.text=='ab'


def test_unsupported_streaming_rejected_before_load(setup):
    loaded=Mock()
    class NoStream(Fake):
        def load(self,*a):loaded()
    runtime,_=setup(NoStream,caps=BackendCapabilities(native_streaming=False))
    assert complete(runtime).response.error.code=='unsupported_capability' and not loaded.called


@pytest.mark.parametrize('req,code',[({'output':127,'context':128,'text':'abc'}, 'context_limit_exceeded'),
                                  ({'selection':ModelSelection('qwen')}, 'backend_not_allowed')])
def test_context_and_explicit_selection_fail_before_model(setup,req,code):
    # A fresh request starts its unchanged 120-second budget at execution, not collection.
    runtime,manager=setup();assert complete(runtime,request(**req)).response.error.code==code
    assert manager._adapter is None


def test_insufficient_or_unavailable_resource_monitor_prevents_load(setup):
    gov=Governor();gov.check_memory.side_effect=BudgetExceededError('private bytes')
    runtime,_=setup(governor=gov)
    assert complete(runtime).response.error.code=='resource_limit' and not gov.admit_model.called
    gov.check_memory.side_effect=None;gov.monitor.snapshot=lambda:{'available':False}
    assert complete(runtime,request('second')).response.error.code=='resource_limit'


def test_load_crash_cleanup_and_fresh_request_recovery(setup):
    class CrashOnce(Fake):
        calls=0
        def load(self,*a):
            CrashOnce.calls+=1
            if CrashOnce.calls==1:raise RuntimeError('private model path')
    runtime,manager=setup(CrashOnce)
    failed=complete(runtime);assert failed.response.error.code=='backend_initialization_failed'
    assert 'private' not in str(failed.response.error)
    assert complete(runtime,request('fresh')).response.text=='ab'


@pytest.mark.parametrize('mode',['sequence','excess','partial_crash','late'])
def test_stream_faults_never_report_success(setup,mode):
    class Bad(Fake):
        def stream(self,g,r,c):
            if mode=='sequence':yield GenerationChunk(1,'x')
            elif mode=='excess':yield GenerationChunk(0,'x'*129)
            elif mode=='partial_crash':yield GenerationChunk(0,'a');raise RuntimeError('private prompt')
            else:r.cancellation.cancel();yield GenerationChunk(0,'late')
    runtime,_=setup(Bad);outcome=complete(runtime)
    assert outcome.response.status!='completed'
    assert outcome.response.error.code in ('stream_interrupted','backend_crashed','cancelled')


def test_cancel_during_load_and_generation_block_remain_owned(setup):
    for stage in ('load','generation'):
        entered,release=Event(),Event()
        class Block(Fake):
            def load(self,r,c):
                if stage=='load':entered.set();assert release.wait(3);c()
            def stream(self,g,r,c):
                if stage=='generation':entered.set();assert release.wait(3);c()
                yield from super().stream(g,r,c)
        runtime,manager=setup(Block);h=runtime.submit(request(stage),route='model');assert entered.wait(2)
        h.cancel();assert runtime.shutdown(.01).code=='shutdown_incomplete'
        assert manager.close().state==HealthState.UNSETTLED
        release.set();assert h.result(3).response.status=='cancelled'
        assert manager.close().state==HealthState.STOPPED


def test_bounded_queue_backpressure_and_unresponsive_generation(setup):
    entered,release=Event(),Event()
    class Block(Fake):
        def stream(self,g,r,c):entered.set();assert release.wait(3);yield from super().stream(g,r,c)
    runtime,manager=setup(Block);one=runtime.submit(request('one'),route='model');assert entered.wait(2)
    two=runtime.submit(request('two'),route='model')
    with pytest.raises(ContractError,match='queue_overload'):runtime.submit(request('three'),route='model')
    assert runtime.metrics()['active']==1
    one.cancel();two.cancel();assert runtime.shutdown(.01).code=='shutdown_incomplete'
    release.set();one.result(3);two.result(3)


def test_close_failure_retains_model_lease_until_explicit_cleanup(setup):
    broken=[True]
    class BadClose(Fake):
        def close(self):
            if broken[0]:raise RuntimeError('private cleanup')
            super().close()
    runtime,manager=setup(BadClose);assert complete(runtime).response.status=='completed'
    assert manager.close().state==HealthState.UNSETTLED and manager._lease
    broken[0]=False;assert manager.close().state==HealthState.STOPPED and not manager._lease


def test_async_cancelled_error_not_swallowed_and_owned_cleanup(setup):
    class Cancel(Fake):
        def stream(self,g,r,c):raise asyncio.CancelledError();yield
    runtime,manager=setup(Cancel)
    outcome=complete(runtime)
    assert outcome.response.status=='failed' and manager._adapter is None


def test_snapshot_missing_hardlink_junction_and_size_are_rejected(tmp_path):
    with pytest.raises(ContractError,match='model_artifact_missing'):_snapshot(tmp_path/'absent',16,lambda:None)
    file=tmp_path/'file';file.write_bytes(b'abc')
    assert _snapshot(file,3,lambda:None)==b'abc'
    with pytest.raises(ContractError,match='model_artifact_invalid'):_snapshot(file,2,lambda:None)
    hard=tmp_path/'hard';hard.hardlink_to(file)
    with pytest.raises(ContractError,match='model_artifact_invalid'):_snapshot(file,3,lambda:None)
    hard.unlink()
    target=tmp_path/'target';target.mkdir();(target/'x').write_bytes(b'a');link=tmp_path/'junction'
    done=subprocess.run(['cmd.exe','/d','/c','mklink','/J',str(link),str(target)],capture_output=True)
    assert done.returncode==0
    try:
        with pytest.raises(ContractError,match='model_artifact_invalid'):_snapshot(link/'x',1,lambda:None)
    finally:link.rmdir()


def test_t1_missing_and_pinned_manifest_tampering_fail_before_tensor_import(tmp_path):
    cfg=BackendConfig(tmp_path,'model','f'*64);adapter=T1Adapter(cfg,SimpleNamespace(now=monotonic))
    req=request()
    with _model_admission(req),pytest.raises(ContractError,match='model_artifact_missing'):adapter.load(req,lambda:None)
    folder=tmp_path/'model';folder.mkdir();(folder/'manifest.json').write_text('{}')
    with _model_admission(req),pytest.raises(ContractError,match='model_artifact_invalid'):adapter.load(req,lambda:None)
    adapter.close()


def test_invalid_manifest_dimensions_and_tokenizer_are_not_loaded(tmp_path):
    for defect in ('dimensions','tokenizer'):
        data,_,_=artifact_fixture()
        if defect=='dimensions':data['config']['hidden_dim']=1_000_000
        payload=json.dumps(data).encode();folder=tmp_path/defect;folder.mkdir()
        (folder/'manifest.json').write_bytes(payload);(folder/'tokenizer.json').write_text('{}')
        adapter=T1Adapter(BackendConfig(tmp_path,defect,sha256(payload).hexdigest()),SimpleNamespace(now=monotonic))
        req=request()
        with patch.object(adapter.native,'load') as native:
            with _model_admission(req),pytest.raises(ContractError,match='model_artifact_invalid'):adapter.load(req,lambda:None)
        assert not native.called


@pytest.mark.parametrize('phase',['load','generation'])
def test_total_and_phase_deadlines_no_retry(setup,tmp_path,phase):
    calls=[]
    class Slow(Fake):
        def load(self,r,c):
            calls.append('load')
            if phase=='load':sleep(.03);c()
        def stream(self,g,r,c):sleep(.03);c();yield GenerationChunk(0,'late')
    cfg=BackendConfig(tmp_path,'x','f'*64,load_seconds=.01 if phase=='load' else 120,generation_seconds=.01)
    runtime,manager=setup(Slow,cfg=cfg)
    assert complete(runtime).response.error.code=='generation_timeout' and calls==['load']
    assert manager._adapter is None and not manager._lease


def test_backpressure_bounded_chunks_cancel_after_full_buffer(setup,tmp_path):
    class Many(Fake):
        def stream(self,g,r,c):
            for i in range(80):c();yield GenerationChunk(i,'a')
    runtime,_=setup(Many,cfg=BackendConfig(tmp_path,'x','f'*64,buffered_events=4))
    h=runtime.submit(request(output=80),route='model',stream_tokens=True)
    until=monotonic()+2
    while h.snapshot()['buffered_events']<4 and monotonic()<until:sleep(.005)
    # Existing lifecycle backpressure cancels on overflow and reserves one terminal slot.
    result=h.result(3)
    assert result.response.error.code=='event_buffer_full' and result.response.status=='cancelled'
    h.cancel()
    assert h.snapshot()['buffered_events']<=4


def test_blocked_cancel_callback_prevents_replacement_load(setup):
    entered,release,hook,hook_release=Event(),Event(),Event(),Event()
    class Hooks(Fake):
        loads=0
        def load(self,*a):Hooks.loads+=1
        def stream(self,g,r,c):entered.set();assert release.wait(3);c();yield GenerationChunk(0,'a')
        def cancel(self):hook.set();assert hook_release.wait(3)
    runtime,manager=setup(Hooks);h=runtime.submit(request('one'),route='model');assert entered.wait(2)
    h.cancel();assert hook.wait(2);release.set();h.result(3)
    try:
        assert manager.health().state==HealthState.UNSETTLED
        result=complete(runtime,request('two'))
        assert result.response.error.code=='backend_shutdown_incomplete' and Hooks.loads==1
        assert runtime.shutdown(.01).code=='shutdown_incomplete'
    finally:hook_release.set()


def test_blocked_cleanup_is_visible_and_reconciliation_requires_stopped_owner(setup,tmp_path):
    entered,release=Event(),Event()
    class Close(Fake):
        block=True
        def close(self):
            if Close.block:entered.set();assert release.wait(3)
    runtime,manager=setup(Close,cfg=BackendConfig(tmp_path,'x','f'*64,cleanup_seconds=.01))
    assert complete(runtime).response.status=='completed'
    results=[];t=Thread(target=lambda:results.append(manager.close()));t.start();assert entered.wait(2)
    sleep(.02)
    assert manager.health().state==HealthState.UNSETTLED and manager._lease
    assert manager.close().state==HealthState.UNSETTLED
    release.set();t.join(3);assert results[0].state==HealthState.UNSETTLED
    Close.block=False;assert manager.close().state==HealthState.STOPPED


def test_iterator_close_failure_retained_then_explicitly_reconciled(setup):
    class Iterator:
        count=0;broken=True
        def __iter__(self):return self
        def __next__(self):
            if self.count:raise StopIteration
            self.count+=1;return GenerationChunk(0,'a')
        def close(self):
            if self.broken:raise RuntimeError('cleanup')
    item=Iterator()
    class Close(Fake):
        def stream(self,*args):return item
    runtime,manager=setup(Close);outcome=complete(runtime)
    assert outcome.response.error.code=='backend_shutdown_incomplete'
    assert manager.health().state==HealthState.UNSETTLED and manager._iterator_unsettled is item
    item.broken=False;assert manager.close().state==HealthState.STOPPED


def test_cancellation_before_dispatch_never_constructs_adapter(setup):
    constructed=Mock(side_effect=AssertionError('should not construct'))
    runtime,_=setup(constructed);req=request();req.cancellation.cancel()
    with pytest.raises(ContractError,match='cancelled'):runtime.submit(req,route='model')
    assert not constructed.called


def test_shared_real_governor_cannot_admit_two_loaded_instances(setup,tmp_path):
    from brain.resources.budget import ResourceBudget,ModelLease
    from tests.v4_doubles import FakeMonitor
    gov=ResourceBudget(get_profile('LOW-END'));gov.monitor=FakeMonitor();gov.lease=ModelLease(tmp_path/'lease.lock')
    one,first=setup(governor=gov);two,second=setup(governor=gov)
    assert complete(one,request('first')).response.status=='completed'
    assert complete(two,request('second')).response.error.code=='resource_limit'
    assert first._adapter is not None and second._adapter is None
    assert first.close().state==HealthState.STOPPED
    assert complete(two,request('third')).response.status=='completed'


def test_causality_categories_are_kept_without_private_exception_details(setup):
    class Cause(Fake):
        def load(self,*a):
            try:raise ValueError('private path and token')
            except ValueError as exc:raise RuntimeError('private prompt') from exc
    runtime,manager=setup(Cause);failed=complete(runtime)
    assert failed.response.error.code=='backend_initialization_failed'
    assert manager.diagnostics()==('ContractError','RuntimeError','ValueError')
    assert 'private' not in str(manager.health())+str(manager.diagnostics())


def test_t1_adapter_rejects_direct_load_or_generation_without_admission(tmp_path):
    from brain.contracts.model_backend import GenerationRequest,GenerationParameters
    req=request();adapter=T1Adapter(BackendConfig(tmp_path,'x','f'*64),SimpleNamespace(now=monotonic))
    with pytest.raises(ContractError,match='model_admission_required'):adapter.load(req,lambda:None)
    g=GenerationRequest(req.metadata,(('user','abc'),),GenerationParameters(),1024)
    with pytest.raises(ContractError,match='model_admission_required'):list(adapter.stream(g,req,lambda:None))


def test_corrupt_weights_rejected_before_native_load(tmp_path):
    folder=tmp_path/'model';folder.mkdir()
    manifest,tokenizer,weights=artifact_fixture()
    for name,data in [('manifest.json',json.dumps(manifest).encode()),('tokenizer.json',tokenizer),('model.npz',weights)]:
        (folder/name).write_bytes(data)
    data=bytearray((folder/'model.npz').read_bytes());data[-1]^=1;(folder/'model.npz').write_bytes(data)
    cfg=BackendConfig(tmp_path,'model',sha256((folder/'manifest.json').read_bytes()).hexdigest())
    adapter=T1Adapter(cfg,SimpleNamespace(now=monotonic));req=request()
    with _model_admission(req),patch.object(adapter.native,'load') as load:
        with pytest.raises(ContractError,match='model_artifact_invalid'):adapter.load(req,lambda:None)
    assert not load.called


def test_manager_rejects_untyped_config():
    with pytest.raises(ContractError,match='invalid_backend_config'):BackendManager({'backend_id':'t1'})


def test_cancel_cannot_begin_native_hook_after_cleanup_claims_ownership(setup):
    cleanup,release=Event(),Event();cancel=Mock()
    class Race(Fake):
        def stream(self,*args):raise RuntimeError('fault before cleanup');yield
        def close(self):cleanup.set();assert release.wait(3)
        def cancel(self):cancel()
    runtime,manager=setup(Race);h=runtime.submit(request(),route='model');assert cleanup.wait(2)
    h.cancel()
    until=monotonic()+1
    while runtime.metrics()['pending_interrupts'] and monotonic()<until:sleep(.005)
    assert not cancel.called and manager.health().state==HealthState.STOPPING
    release.set();assert h.result(3).response.status=='cancelled'
