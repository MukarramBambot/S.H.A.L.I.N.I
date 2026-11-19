"""Finite replay protocol tests; identity is admission evidence, never consent."""
from contextlib import closing
from dataclasses import replace
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Barrier, Thread
from unittest.mock import patch

import pytest
from brain.contracts import BrainResponse, ContextLimits, ContractError, ToolCall
from brain.contracts.api import ErrorInfo
from brain.contracts.lifecycle import LifecycleLimits, LifecycleOutcome, RequestState, SQLiteRequestClaims
from brain.contracts.request_claims import RequestIdentity
from brain.contracts.lifecycle_runtime import ProjectServices, RequestCoordinator
from brain.knowledge.sqlite_store import BrainSQLiteStore
from tests.test_v4_lifecycle import FixtureDelegate, req
from tests.v4_doubles import FakeClock

@pytest.fixture
def ledger():
    with TemporaryDirectory(dir=Path.cwd()) as directory:
        root=Path(directory); store=BrainSQLiteStore(str(root/'ledger.db')); wall=FakeClock(1000.0)
        claims=SQLiteRequestClaims(store,capacity=4,validity_seconds=10,wall_clock=wall)
        yield root,store,wall,claims

def finish(claims,issued,uncertain=False):
    response=BrainResponse(issued.request.metadata,'failed' if uncertain else 'completed',
                           error=ErrorInfo('commit_outcome_unknown') if uncertain else None)
    claims.finish(issued.request,LifecycleOutcome(response,RequestState.FAILED if uncertain else RequestState.COMPLETED,
                                                uncertain_effect=uncertain))


def test_expired_pruned_identity_stays_rejected_after_restart(ledger):
    _,store,wall,claims=ledger
    issued=claims.mint(req()); claims.claim(issued.request,identity=issued.identity); finish(claims,issued)
    wall.value=1011; assert claims.prune()==1
    reopened=SQLiteRequestClaims(store,capacity=4,validity_seconds=10,wall_clock=wall)
    assert reopened.inspect(issued.request.metadata.request_id,'p','operator') is None
    with pytest.raises(ContractError,match='identity_expired_or_future'):
        reopened.claim(issued.request,identity=issued.identity)
    fresh=reopened.mint(req()); assert fresh.request.metadata.request_id != issued.request.metadata.request_id
    reopened.claim(fresh.request,identity=fresh.identity)


def test_active_and_uncertain_records_stay_pinned_at_capacity(ledger):
    _,store,wall,claims=ledger
    claims.capacity=2
    active=claims.mint(req()); unknown=claims.mint(req())
    for item in (active,unknown):claims.claim(item.request,identity=item.identity)
    finish(claims,unknown,True); wall.value=1011
    assert claims.prune()==0
    fresh=claims.mint(req())
    with pytest.raises(ContractError,match='claim_capacity'):claims.claim(fresh.request,identity=fresh.identity)
    for item in (active,unknown):
        row=claims.inspect(item.request.metadata.request_id,'p','operator'); assert row['reconciliation_required']
    reopened=SQLiteRequestClaims(store,validity_seconds=10,wall_clock=wall)
    assert reopened.inspect(unknown.request.metadata.request_id,'p','operator')['error_code']=='commit_outcome_unknown'


@pytest.mark.parametrize('change',['project','user','session','trace','request','content','selection','context','root','source'])
def test_identity_binds_scope_and_operation(ledger,change):
    _,_,_,claims=ledger
    item=claims.mint(req()); request=item.request
    if change in ('project','user','session','trace','request'):
        request=replace(request,metadata=replace(request.metadata,**{change+'_id':'different'}))
    elif change=='content':request=replace(request,content='changed')
    elif change=='context':request=replace(request,limits=ContextLimits(256,16))
    elif change=='root':request=replace(request,project_root='different-root')
    elif change=='source':request=replace(request,source='voice')
    else:request=replace(request,selection=replace(request.selection,backend='qwen'))
    with pytest.raises(ContractError,match='identity_mismatch|operation_mismatch'):
        claims.claim(request,identity=item.identity)
    assert claims.inspect(item.request.metadata.request_id,'p','operator') is None


def test_tool_arguments_and_route_are_fingerprinted(ledger):
    _,_,_,claims=ledger
    plan=(ToolCall('write_text_file',{'path':'proof.txt','content':'exact'}),)
    item=claims.mint(req(),route='tools',tools=plan)
    changed=(ToolCall('write_text_file',{'path':'proof.txt','content':'different'}),)
    for route,tools in [('tools',changed),('core',())]:
        with pytest.raises(ContractError,match='operation_mismatch'):
            claims.claim(item.request,identity=item.identity,route=route,tools=tools)
    claims.claim(item.request,identity=item.identity,route='tools',tools=plan)


@pytest.mark.parametrize('identity_change',[{'signature':'f'*64},{'signature':'é'*64},{'expires_at':9999},
                                            {'issued_at':float('nan')},{'version':'future'}])
def test_forged_or_malformed_identity_fails_closed(ledger,identity_change):
    _,_,_,claims=ledger; item=claims.mint(req())
    with pytest.raises(ContractError):claims.claim(item.request,identity=replace(item.identity,**identity_change))
    assert claims.inspect(item.request.metadata.request_id,'p','operator') is None


def test_clock_rollback_and_policy_downgrade_fail_closed(ledger):
    _,store,wall,claims=ledger
    claims.mint(req()); wall.value=999
    with pytest.raises(ContractError,match='identity_clock_rollback'):claims.mint(req())
    with pytest.raises(ContractError,match='identity_policy_mismatch'):SQLiteRequestClaims(store)
    with pytest.raises(ContractError,match='identity_policy_mismatch'):SQLiteRequestClaims(store,validity_seconds=20)


def test_preexisting_legacy_instance_cannot_bypass_enabled_policy(tmp_path):
    store=BrainSQLiteStore(str(tmp_path/'ledger.db')); old=SQLiteRequestClaims(store)
    SQLiteRequestClaims(store,validity_seconds=10,wall_clock=FakeClock(1000))
    with pytest.raises(ContractError,match='identity_policy_mismatch'):old.claim(req())


def test_legacy_schema_migration_preserves_global_tombstones(tmp_path):
    store=BrainSQLiteStore(str(tmp_path/'old.db'))
    with store._get_connection() as conn:
        conn.execute('''CREATE TABLE v4_request_claims (request_id TEXT PRIMARY KEY,project_id TEXT NOT NULL,
            session_id TEXT NOT NULL,user_id TEXT NOT NULL,trace_id TEXT NOT NULL,terminal TEXT,
            verified_effects INTEGER NOT NULL DEFAULT 0,uncertain_effect INTEGER NOT NULL DEFAULT 0)''')
        conn.execute("INSERT INTO v4_request_claims VALUES('r','p','s','operator','trace-r','COMPLETED',1,0)")
    migrated=SQLiteRequestClaims(store)
    assert migrated.inspect('r','p','operator')['verified_effects']==1
    with pytest.raises(ContractError,match='duplicate_request'):migrated.claim(req(project='q'))
    assert migrated.prune()==0
    new=req('new'); migrated.claim(new)
    # New scoped identities may coexist across separate project/user bindings.
    migrated.claim(req('new',project='q'))
    assert migrated.inspect('new','wrong','operator') is None


def test_migration_exception_rolls_back_schema_and_rows(tmp_path):
    store=BrainSQLiteStore(str(tmp_path/'old.db'))
    with store._get_connection() as conn:
        conn.execute('''CREATE TABLE v4_request_claims (request_id TEXT PRIMARY KEY,project_id TEXT NOT NULL,
            session_id TEXT NOT NULL,user_id TEXT NOT NULL,trace_id TEXT NOT NULL,terminal TEXT,
            verified_effects INTEGER NOT NULL DEFAULT 0,uncertain_effect INTEGER NOT NULL DEFAULT 0)''')
        conn.execute("INSERT INTO v4_request_claims VALUES('r','p','s','operator','trace-r',NULL,0,1)")
    with patch.object(SQLiteRequestClaims,'_meta',side_effect=ContractError('injected_migration_failure')):
        with pytest.raises(ContractError,match='injected_migration_failure'):SQLiteRequestClaims(store)
    with store._get_connection() as conn:
        assert len(conn.execute('PRAGMA table_info(v4_request_claims)').fetchall())==8
        assert conn.execute('SELECT uncertain_effect FROM v4_request_claims').fetchone()[0]==1
        assert conn.execute("SELECT 1 FROM sqlite_master WHERE name='v4_request_legacy_claims'").fetchone() is None
    assert SQLiteRequestClaims(store).inspect('r','p','operator')['reconciliation_required']


def test_signed_concurrent_duplicate_has_one_winner(ledger):
    _,_,_,claims=ledger; item=claims.mint(req()); barrier=Barrier(3); outcomes=[]
    def claim():
        barrier.wait()
        try:claims.claim(item.request,identity=item.identity); outcomes.append('claimed')
        except ContractError as exc:outcomes.append(exc.code)
    jobs=[Thread(target=claim) for _ in range(2)]
    for job in jobs:job.start()
    barrier.wait()
    for job in jobs:job.join(3)
    assert sorted(outcomes)==['claimed','duplicate_request']


def test_timed_coordinator_reclaims_expired_handles_but_never_replays(ledger):
    _,_,wall,claims=ledger
    runtime=RequestCoordinator({'p':ProjectServices(model=FixtureDelegate())},claims,FakeClock(),LifecycleLimits(retained_requests=1))
    try:
        first=claims.mint(req(),route='model'); h=runtime.submit(first.request,identity=first.identity,route='model')
        assert h.result(3).state==RequestState.COMPLETED
        with runtime._condition:assert runtime._condition.wait_for(lambda:not runtime._active,3)
        wall.value=1011
        second=claims.mint(req(),route='model')
        assert runtime.submit(second.request,identity=second.identity,route='model').result(3).state==RequestState.COMPLETED
        with pytest.raises(ContractError,match='identity_expired_or_future'):
            runtime.submit(first.request,identity=first.identity,route='model')
        assert h.result(0).state==RequestState.COMPLETED  # caller-owned old handle remains usable
    finally:assert runtime.shutdown(3).settled


def test_storage_lock_does_not_admit_signed_operation(ledger):
    _,store,_,claims=ledger; item=claims.mint(req())
    with closing(sqlite3.connect(store.db_path)) as conn:
        conn.execute('BEGIN IMMEDIATE')
        with pytest.raises(sqlite3.OperationalError):claims.claim(item.request,identity=item.identity)
        conn.rollback()
    assert claims.inspect(item.request.metadata.request_id,'p','operator') is None


@pytest.mark.parametrize('damage',['delete_meta','drop_claims','bad_key','bad_clock'])
def test_ledger_integrity_damage_is_not_silently_reinitialized(ledger,damage):
    _,store,wall,claims=ledger; item=claims.mint(req())
    with store._get_connection() as conn:
        if damage=='delete_meta':conn.execute('DELETE FROM v4_request_identity')
        elif damage=='drop_claims':conn.execute('DROP TABLE v4_request_claims')
        elif damage=='bad_key':conn.execute("UPDATE v4_request_identity SET signing_key=X'00'")
        else:conn.execute("UPDATE v4_request_identity SET high_water='bad'")
    with pytest.raises(ContractError,match='ledger_integrity'):
        SQLiteRequestClaims(store,validity_seconds=10,wall_clock=wall)


def test_unsigned_submit_and_identity_never_grant_write_authority(ledger):
    root,_,_,claims=ledger
    from brain.contracts.adapters import RegistryToolAdapter, StrictPermissionAdapter
    clock=FakeClock(); tools=RegistryToolAdapter(StrictPermissionAdapter('p',str(root),clock),clock)
    runtime=RequestCoordinator({'p':ProjectServices(tools=tools)},claims,clock)
    call=(ToolCall('write_text_file',{'path':'proof.txt','content':'exact'}),)
    try:
        with pytest.raises(ContractError,match='identity_required_or_invalid'):
            runtime.submit(req(root=str(root)),route='tools',tools=call)
        item=claims.mint(req(root=str(root)),route='tools',tools=call)
        result=runtime.submit(item.request,identity=item.identity,route='tools',tools=call).result(3)
        assert result.response.error.code=='authorization_required' and not (root/'proof.txt').exists()
    finally:assert runtime.shutdown(3).settled


def test_rejected_expiry_still_persists_clock_floor(ledger):
    _,_,wall,claims=ledger; item=claims.mint(req())
    wall.value=1011
    with pytest.raises(ContractError,match='identity_expired_or_future'):
        claims.claim(item.request,identity=item.identity)
    wall.value=1001
    with pytest.raises(ContractError,match='identity_clock_rollback'):
        claims.claim(item.request,identity=item.identity)


def test_concurrent_clock_advance_cannot_admit_an_expired_snapshot(ledger):
    _,_,wall,claims=ledger; item=claims.mint(req())
    wall.value=1011; claims.prune()
    with patch.object(claims,'_trusted_now',return_value=1000):
        with pytest.raises(ContractError,match='identity_expired_or_future'):
            claims.claim(item.request,identity=item.identity)


@pytest.mark.skipif(__import__('os').name!='nt',reason='Native NTFS transaction')
def test_finite_identity_native_write_once_and_expired_replay_no_overwrite(ledger):
    root,store,wall,claims=ledger
    from brain.contracts.adapters import RegistryToolAdapter, StrictPermissionAdapter
    clock=FakeClock(); approvals=[]
    def consent(*args):approvals.append(args[0]); return True
    tools=RegistryToolAdapter(StrictPermissionAdapter('p',str(root),clock,confirm=consent),clock)
    plan=(ToolCall('write_text_file',{'path':'proof.txt','content':'exact'}),)
    runtime=RequestCoordinator({'p':ProjectServices(tools=tools)},claims,clock)
    item=claims.mint(req(root=str(root)),route='tools',tools=plan)
    try:
        result=runtime.submit(item.request,identity=item.identity,route='tools',tools=plan).result(3)
        assert result.verified_effects==1 and (root/'proof.txt').read_bytes()==b'exact'
    finally:assert runtime.shutdown(3).settled
    wall.value=1011; assert claims.prune()==1
    (root/'proof.txt').write_bytes(b'reviewed-later-content')
    reopened=SQLiteRequestClaims(store,validity_seconds=10,wall_clock=wall)
    runtime=RequestCoordinator({'p':ProjectServices(tools=tools)},reopened,clock)
    try:
        with pytest.raises(ContractError,match='identity_expired_or_future'):
            runtime.submit(item.request,identity=item.identity,route='tools',tools=plan)
        assert approvals==['write_text_file'] and (root/'proof.txt').read_bytes()==b'reviewed-later-content'
    finally:assert runtime.shutdown(3).settled


@pytest.mark.parametrize('oversize',['root','tool_payload'])
def test_identity_fingerprint_input_is_bounded_before_serialization(ledger,oversize):
    _,_,_,claims=ledger
    request=req(project='p')
    plan=()
    if oversize=='root':request=replace(request,project_root='x'*4097)
    else:plan=(ToolCall('write_text_file',{'path':'proof.txt','content':'x'*65537}),)
    with pytest.raises(ContractError,match='identity_operation_limit'):
        claims.mint(request,route='tools' if plan else 'core',tools=plan)


def test_durable_outcome_cannot_be_attached_to_another_request(ledger):
    _,_,_,claims=ledger; item=claims.mint(req()); claims.claim(item.request,identity=item.identity)
    other=claims.mint(req())
    outcome=LifecycleOutcome(BrainResponse(other.request.metadata,'completed'),RequestState.COMPLETED)
    with pytest.raises(ContractError,match='claim_conflict'):claims.finish(item.request,outcome)
    assert claims.inspect(item.request.metadata.request_id,'p','operator')['terminal'] is None


def test_old_sql_insert_cannot_bypass_finite_policy_after_migration(ledger):
    _,store,_,claims=ledger
    with pytest.raises(sqlite3.IntegrityError,match='finite_identity_required'):
        with store._get_connection() as conn:
            conn.execute("INSERT INTO v4_request_claims(request_id,project_id,session_id,user_id,trace_id) VALUES('old-client','p','s','operator','t')")
    assert claims.inspect('old-client','p','operator') is None


def test_pause_between_clock_sample_and_claim_does_not_extend_identity(ledger):
    _,_,wall,claims=ledger; item=claims.mint(req()); validate=claims._validate
    def paused(*args):
        wall.value=1011
        return validate(*args)
    with patch.object(claims,'_validate',side_effect=paused):
        with pytest.raises(ContractError,match='identity_expired_or_future'):
            claims.claim(item.request,identity=item.identity)
    wall.value=1001
    with pytest.raises(ContractError,match='identity_clock_rollback'):
        claims.claim(item.request,identity=item.identity)
    assert claims.inspect(item.request.metadata.request_id,'p','operator') is None
