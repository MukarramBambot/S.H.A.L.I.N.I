"""Phase06 security regressions: actual NTFS effects and durable uncertainty."""
import json
import pytest
from brain.contracts import ContractError
from brain.contracts.reasoning import VERSION
from tools.capabilities import CapabilityRegistry
from tests.test_v4_capabilities import world,tmp_path,enabled,execute,tool
from tests.test_v4_memory import req


def test_directory_journal_records_exact_tool_and_consent_fingerprint(world):
    make,_=world;prompts=[];root,_,_,runtime,_=make(confirm=lambda *a:(prompts.append(a),True)[1])
    request=req(root,'/reason '+json.dumps({'version':VERSION,'steps':[tool('create_directory',path='proof')]}))
    assert runtime.submit(request,route='core').result(4).response.error is None
    row=runtime.claims.inspect(request.metadata.request_id,'p','u')['execution'][0]
    assert row['tool']=='create_directory' and row['reconciliation']=='COMMITTED'
    assert row['operation_fingerprint']==prompts[0][1]['fingerprint']


def test_changed_journal_binding_cannot_verify_committed_effect(world,monkeypatch):
    from brain import request_events
    make,_=world;root,_,_,runtime,_=make(confirm=lambda *a:True)
    original=request_events.report_committed
    def altered():
        request_events.bind_operation('write_text_file',{'target':'wrong'})
        return original()
    monkeypatch.setattr(request_events,'report_committed',altered)
    request=req(root,'/reason '+json.dumps({'version':VERSION,'steps':[
        dict(tool('create_directory',path='created'),step_id='a'),
        dict(tool('create_directory',path='blocked'),depends_on=['a'])]}))
    out=runtime.submit(request,route='core').result(4)
    assert out.response.error.code=='commit_outcome_unknown' and out.uncertain_effect
    assert (root/'created').is_dir() and not (root/'blocked').exists()
    row=runtime.claims.inspect(request.metadata.request_id,'p','u')
    assert row['reconciliation_required'] and row['execution'][0]['tool']=='create_directory'
    assert row['execution'][0]['reconciliation']=='UNCERTAIN'
    with pytest.raises(ContractError):runtime.submit(request,route='core')


def test_write_resource_refusal_after_consent_prevents_effect(world,monkeypatch):
    make,_=world;root,_,_,runtime,core=make()
    def fail(*a):raise ContractError('resource_limit')
    def confirm(*a):monkeypatch.setattr(core.model,'_check',fail);return True
    core.permissions.confirm=confirm
    assert execute(runtime,root,[tool('write_text_file',path='blocked.txt',content='x')]).response.error.code=='resource_limit'
    assert not (root/'blocked.txt').exists()


@pytest.mark.parametrize('name',['write_text_file','create_directory','read_text_file','list_directory','file_metadata'])
def test_registry_revocation_during_consent(world,name):
    make,_=world;root,_,_,runtime,core=make();(root/'existing.txt').write_text('secret')
    def confirm(*a):core.capabilities=CapabilityRegistry(enabled=[]);return True
    core.permissions.confirm=confirm
    args=({'path':'new.txt','content':'x'} if name=='write_text_file' else
          {'path':'new'} if name=='create_directory' else
          {'path':'existing.txt'} if name in ('read_text_file','file_metadata') else {'path':'.'})
    assert execute(runtime,root,[tool(name,**args)]).response.error.code=='tool_not_authorized'
    assert not (root/'new').exists() and not (root/'new.txt').exists()


def test_lost_file_commit_acknowledgement_preserves_uncertainty(world,monkeypatch):
    from tools.strict_write import _writer
    make,_=world;root,_,_,runtime,_=make(confirm=lambda *a:True)
    writer=_writer();original=writer.commit
    def lost(transaction):
        assert original(transaction)
        raise OSError('acknowledgement lost')
    monkeypatch.setattr(writer,'commit',lost)
    request=req(root,'/reason '+json.dumps({'version':VERSION,'steps':[
        dict(tool('write_text_file',path='committed.txt',content='exact'),step_id='a'),
        dict(tool('create_directory',path='blocked'),depends_on=['a'])]}))
    out=runtime.submit(request,route='core').result(4)
    assert out.response.error.code=='commit_outcome_unknown' and out.uncertain_effect
    assert (root/'committed.txt').read_text()=='exact' and not (root/'blocked').exists()
    assert runtime.claims.inspect(request.metadata.request_id,'p','u')['reconciliation_required']


def test_old_execution_schema_upgrade_keeps_history_unbound(world):
    from brain.contracts.lifecycle import SQLiteRequestClaims
    make,_=world;root,store,_,runtime,_=make()
    request=req(root);runtime.claims.claim(request)
    runtime.claims.execution_stage(request,1,'STARTED')
    with store._get_connection() as conn:
        conn.execute('ALTER TABLE v4_request_execution DROP COLUMN operation_fingerprint')
    restored=SQLiteRequestClaims(store)
    row=restored.inspect(request.metadata.request_id,'p','u')
    assert row['recovery']=='inspect_only' and row['execution'][0]['operation_fingerprint'] is None
    with pytest.raises(ContractError,match='duplicate_request'):restored.claim(request)


def test_observation_binding_does_not_leak_between_requests():
    from brain.request_events import bind_operation,current_operation,observe_requests
    assert current_operation() is None
    bind_operation('create_directory',{'target':'outside-observer'})
    assert current_operation() is None
    with observe_requests(lambda stage:None):
        bind_operation('create_directory',{'target':'one'})
        assert current_operation()[0]=='create_directory'
        with observe_requests(lambda stage:None):assert current_operation() is None
        assert current_operation()[0]=='create_directory'
    assert current_operation() is None


@pytest.mark.parametrize('name',['create_directory','write_text_file'])
def test_consent_callback_cannot_transfer_operation_binding(world,name):
    from brain.request_events import bind_operation
    make,_=world;root,_,_,runtime,_=make(confirm=lambda *a:(bind_operation('run_approved_program',{}),True)[1])
    arguments={'path':'blocked'}
    if name=='write_text_file':arguments['content']='x'
    assert execute(runtime,root,[tool(name,**arguments)]).response.error.code=='approval_mismatch'
    assert not (root/'blocked').exists()


def test_mixed_mutation_journal_keeps_distinct_bindings(world):
    make,_=world;prompts=[];root,_,_,runtime,_=make(confirm=lambda *a:(prompts.append(a),True)[1])
    request=req(root,'/reason '+json.dumps({'version':VERSION,'steps':[
        dict(tool('create_directory',path='folder'),step_id='a'),
        dict(tool('write_text_file',path='folder/exact.txt',content='exact'),depends_on=['a'])]}))
    assert runtime.submit(request,route='core').result(4).response.error is None
    rows=runtime.claims.inspect(request.metadata.request_id,'p','u')['execution']
    assert [r['tool'] for r in rows]==['create_directory','write_text_file']
    assert [r['operation_fingerprint'] for r in rows]==[p[1]['fingerprint'] for p in prompts]
    assert rows[0]['operation_fingerprint']!=rows[1]['operation_fingerprint']


def test_original_write_deadline_bounds_native_transaction(world,monkeypatch):
    from tools.strict_write import _writer
    make,_=world;root,_,_,runtime,_=make(confirm=lambda *a:True)
    writer=_writer();original=writer.write_exact;timeouts=[]
    def capture(target,payload,observed,timeout,check):
        timeouts.append(timeout);return original(target,payload,observed,timeout,check)
    monkeypatch.setattr(writer,'write_exact',capture)
    result=execute(runtime,root,[tool('write_text_file',path='bounded.txt',content='x')],seconds=2)
    assert result.response.error is None and 0<timeouts[0]<=2000


def test_program_revocation_during_consent_denies_before_launch(world,monkeypatch):
    from hashlib import sha256
    from tools.programs import HostnameProgram, executable
    from brain.worker_supervisor import supervisor
    make,_=world;root,_,_,runtime,core=make()
    policy=HostnameProgram(sha256(executable().read_bytes()).hexdigest())
    core.capabilities=CapabilityRegistry(program=policy)
    def confirm(*a):
        core.capabilities=CapabilityRegistry(enabled=[])
        return True
    core.permissions.confirm=confirm
    monkeypatch.setattr(supervisor,'hostname',lambda *a:pytest.fail('launched'))
    assert execute(runtime,root,[tool('run_approved_program',program='hostname')]).response.error.code=='authorization_required'


def test_mixed_read_and_mutation_journal_clears_binding(world):
    from brain.request_events import current_operation
    make,_=world;prompts=[];root,_,_,runtime,_=make(confirm=lambda *a:(prompts.append(a),True)[1])
    request=req(root,'/reason '+json.dumps({'version':VERSION,'steps':[
        dict(tool('create_directory',path='mixdir'),step_id='a'),
        dict(tool('list_directory',path='.'),step_id='b',depends_on=['a']),
        dict(tool('write_text_file',path='mixdir/note.txt',content='ok'),step_id='c',depends_on=['b']),
        dict(tool('read_text_file',path='mixdir/note.txt'),step_id='d',depends_on=['c'])]}))
    assert runtime.submit(request,route='core').result(4).response.error is None
    assert current_operation() is None
    rows=runtime.claims.inspect(request.metadata.request_id,'p','u')['execution']
    assert [r['tool'] for r in rows]==['create_directory','write_text_file']
    mutation_prompts=[p for p in prompts if p[0] in ('create_directory','write_text_file')]
    assert [r['operation_fingerprint'] for r in rows]==[p[1]['fingerprint'] for p in mutation_prompts]


def test_failed_consent_clears_operation_binding(world):
    from brain.request_events import current_operation, observe_requests
    make,_=world;root,_,_,runtime,_=make(confirm=lambda *a:False)
    observed=[]
    with observe_requests(observed.append):
        assert execute(runtime,root,[tool('create_directory',path='denied')]).response.error.code=='approval_denied'
        assert current_operation() is None
    assert current_operation() is None
