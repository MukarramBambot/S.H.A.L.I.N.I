"""Closure controls: disposable stores, bounded fault fixtures, no production rollout."""
from contextlib import closing
from dataclasses import replace
from pathlib import Path
import sqlite3
from threading import Event,Thread
from unittest.mock import patch

import pytest
from brain.contracts import BrainResponse,ContractError,ToolCall
from brain.contracts.api import ErrorInfo,ToolResult
from brain.contracts.lifecycle import LifecycleOutcome,RequestState,SQLiteRequestClaims
from brain.contracts.lifecycle_runtime import RequestCoordinator,ProjectServices
from brain.contracts.adapters import RegistryToolAdapter,StrictPermissionAdapter
from brain.contracts.identity_rollout import (IdentityRolloutConfig,preflight,prepare_rollout,activate_rollout,rollback_prepared)
from brain.contracts.failure_policy import ReadOnlyFallback,failure_policy
from tests.test_v4_lifecycle import world,req,FixtureDelegate
from tests.test_v4_replay_retention import ledger
from tests.v4_doubles import FakeClock


def complete(claims,request,status='completed',uncertain=False):
    claims.claim(request)
    result=BrainResponse(request.metadata,status,error=None if status=='completed' else ErrorInfo('fixture_failure'))
    return claims.finish(request,LifecycleOutcome(result,{'completed':RequestState.COMPLETED,'failed':RequestState.FAILED,
                         'cancelled':RequestState.CANCELLED}[status],uncertain_effect=uncertain))


def test_legacy_compaction_preserves_every_identity_and_frees_live_capacity(world):
    _,_,claims,_=world; claims.capacity=1
    complete(claims,req())
    with pytest.raises(ContractError,match='claim_capacity'):claims.claim(req('next'))
    assert claims.reconcile_legacy()==1
    claims.claim(req('next'))
    assert claims.inspect('r','p','operator')['terminal']=='COMPLETED'
    reopened=SQLiteRequestClaims(claims.store)
    with pytest.raises(ContractError,match='duplicate_request'):reopened.claim(req())
    with pytest.raises(sqlite3.IntegrityError,match='duplicate_request'):
        with claims.store._get_connection() as conn:
            conn.execute("INSERT INTO v4_request_claims(request_id,project_id,session_id,user_id,trace_id) VALUES('r','p','s','operator','t')")


def test_reconciliation_pins_active_unknown_and_preserves_failed_cancelled(world):
    _,_,claims,_=world
    for name,state in [('ok','completed'),('bad','failed'),('stop','cancelled')]:complete(claims,req(name),state)
    complete(claims,req('unknown'),'failed',True);claims.claim(req('active'))
    assert claims.reconcile_legacy()==3
    inventory=claims.legacy_inventory()
    assert inventory['active']==1 and inventory['uncertain']==1 and inventory['tombstones']==3
    assert claims.inspect('unknown','p','operator')['reconciliation_required']


def test_archive_capacity_and_corruption_fail_closed(world):
    _,_,claims,_=world;claims.tombstone_capacity=1
    complete(claims,req('a'));complete(claims,req('b'))
    with pytest.raises(ContractError,match='tombstone_capacity'):claims.reconcile_legacy()
    assert claims.legacy_inventory()['completed']==2
    assert claims.reconcile_legacy(limit=1)==1
    with claims.store._get_connection() as conn:conn.execute("UPDATE v4_request_tombstones SET payload='corrupted'")
    with pytest.raises(ContractError,match='ledger_integrity'):claims.inspect('a','p','operator')
    with pytest.raises(ContractError,match='duplicate_request'):claims.claim(req('a'))


def test_concurrent_reconciliation_is_atomic(world):
    _,_,claims,_=world;complete(claims,req());counts=[]
    jobs=[Thread(target=lambda:counts.append(claims.reconcile_legacy())) for _ in range(2)]
    for t in jobs:t.start()
    for t in jobs:t.join(3)
    assert sorted(counts)==[0,1] and claims.legacy_inventory()['tombstones']==1


def test_unfinished_execution_is_durable_uncertainty_and_never_pruned(ledger):
    _,store,wall,claims=ledger;item=claims.mint(req());claims.claim(item.request,identity=item.identity)
    claims.execution_stage(item.request,1,'STARTED')
    assert claims.finish(item.request,LifecycleOutcome(BrainResponse(item.request.metadata,'completed'),RequestState.COMPLETED))
    wall.value=1011;assert claims.prune()==0
    row=SQLiteRequestClaims(store,validity_seconds=10,wall_clock=wall).inspect(item.request.metadata.request_id,'p','operator')
    assert row['terminal']=='FAILED' and row['uncertain_effect'] and row['execution'][0]['reconciliation']=='UNCERTAIN'
    assert row['execution'][0]['start_at'] is not None and row['execution'][0]['outcome_at'] is not None


@pytest.mark.skipif(__import__('os').name!='nt',reason='Native strict writer')
def test_intent_journal_failure_blocks_native_write(world):
    root,clock,claims,create=world
    tools=RegistryToolAdapter(StrictPermissionAdapter('p',str(root),clock,confirm=lambda *_:True),clock)
    runtime=create(ProjectServices(tools=tools))
    with patch.object(claims,'execution_stage',side_effect=sqlite3.OperationalError('private storage text')):
        h=runtime.submit(req(root=str(root)),route='tools',tools=(ToolCall('write_text_file',{'path':'proof.txt','content':'exact'}),))
        result=h.result(3)
    assert result.state==RequestState.FAILED and not (root/'proof.txt').exists()


@pytest.mark.skipif(__import__('os').name!='nt',reason='Native strict writer')
def test_post_commit_journal_failure_retains_known_bytes_and_pins_uncertainty(world):
    root,clock,claims,create=world;original=claims.execution_stage
    def stage(request,step,value):
        if value=='COMMITTED':raise sqlite3.OperationalError('injected commit-record failure')
        return original(request,step,value)
    runtime=create(ProjectServices(tools=RegistryToolAdapter(StrictPermissionAdapter('p',str(root),clock,confirm=lambda *_:True),clock)))
    with patch.object(claims,'execution_stage',side_effect=stage):
        h=runtime.submit(req(root=str(root)),route='tools',tools=(ToolCall('write_text_file',{'path':'proof.txt','content':'exact'}),));result=h.result(3)
    assert (root/'proof.txt').read_bytes()==b'exact' and result.verified_effects==1 and result.uncertain_effect
    assert result.state==RequestState.FAILED and claims.inspect('r','p','operator')['reconciliation_required']
    with pytest.raises(ContractError,match='duplicate_request'):runtime.submit(req(root=str(root)),route='tools',tools=(ToolCall('write_text_file',{'path':'proof.txt','content':'exact'}),))


def test_blocked_consent_shutdown_records_unsettled_then_rejects_late_approval(world):
    root,clock,claims,create=world;entered,release=Event(),Event()
    def consent(*_):entered.set();assert release.wait(3);return True
    runtime=create(ProjectServices(tools=RegistryToolAdapter(StrictPermissionAdapter('p',str(root),clock,confirm=consent),clock)))
    h=runtime.submit(req(root=str(root)),route='tools',tools=(ToolCall('write_text_file',{'path':'proof.txt','content':'exact'}),))
    assert entered.wait(2)
    try:
        assert runtime.shutdown(.01).code=='shutdown_incomplete'
        assert claims.inspect('r','p','operator')['terminal'] is None
    finally:release.set()
    assert h.result(3).state==RequestState.CANCELLED and not (root/'proof.txt').exists()
    assert runtime.shutdown(3).settled


def test_rollout_backup_restore_optin_and_irreversible_boundary(world):
    root,_,claims,_=world;complete(claims,req())
    cfg=IdentityRolloutConfig.from_toml('[finite_identity]\nenabled=true\nvalidity_seconds=300\n')
    plan=prepare_rollout(Path(claims.store.db_path),root/'backup.db',cfg)
    assert rollback_prepared(plan)=='source_unchanged'
    with closing(sqlite3.connect(plan.backup)) as src,closing(sqlite3.connect(root/'restored.db')) as dest:src.backup(dest)
    assert preflight(root/'restored.db',cfg).digest==plan.preflight.digest
    with pytest.raises(ContractError,match='rollout_approval_required'):activate_rollout(plan)
    adopted=activate_rollout(plan,operator_approved=True,owners_settled=True)
    assert adopted.validity_seconds==300
    with pytest.raises(ContractError,match='identity_policy_mismatch'):claims.claim(req('stale'))
    with pytest.raises(ContractError,match='rollout_source_changed'):rollback_prepared(plan)
    item=adopted.mint(req('fresh'));adopted.claim(item.request,identity=item.identity)
    assert SQLiteRequestClaims(adopted.store,validity_seconds=300).inspect(item.request.metadata.request_id,'p','operator')


@pytest.mark.parametrize('text',['[finite_identity]\nenabled=1','[finite_identity]\nversion=2',
                                '[finite_identity]\nvalidity_seconds=0','[finite_identity]\nunknown=true'])
def test_rollout_configuration_is_strict(text):
    with pytest.raises(ContractError,match='invalid_rollout_config'):IdentityRolloutConfig.from_toml(text)


def test_disabled_rollout_and_changed_source_backup_rejected(world):
    root,_,claims,_=world
    disabled=prepare_rollout(Path(claims.store.db_path),root/'disabled.db',IdentityRolloutConfig())
    with pytest.raises(ContractError,match='rollout_not_enabled'):activate_rollout(disabled,operator_approved=True,owners_settled=True)
    plan=prepare_rollout(Path(claims.store.db_path),root/'enabled.db',IdentityRolloutConfig(enabled=True))
    claims.claim(req('new'))
    with pytest.raises(ContractError,match='rollout_source_changed'):activate_rollout(plan,operator_approved=True,owners_settled=True)
    with plan.backup.open('ab') as target:target.write(b'tampered')
    with pytest.raises(ContractError,match='backup_changed'):rollback_prepared(plan)
    with pytest.raises(ContractError,match='backup_already_exists'):
        prepare_rollout(Path(claims.store.db_path),plan.backup,plan.config)


def test_corrupt_rollout_database_is_structured(world):
    root,_,_,_=world;(root/'bad.db').write_bytes(b'not sqlite')
    with pytest.raises(ContractError,match='ledger_storage_failure'):preflight(root/'bad.db')


class ToolFixture:
    def __init__(self,result,callback=lambda:None):self.result,self.callback,self.calls=result,callback,0
    def execute(self,*_):self.calls+=1;self.callback();return self.result


def test_explicit_readonly_fallback_success_and_failure():
    clock=FakeClock();primary=ToolFixture(ToolResult('rejected',error=ErrorInfo('backend_unavailable')))
    secondary=ToolFixture(ToolResult('completed',text='offline result'))
    service=ReadOnlyFallback(primary,secondary,clock,enabled=True)
    assert service.run(ToolCall('get_time'),req()).result.text=='offline result'
    secondary.result=ToolResult('rejected',error=ErrorInfo('fixture_failure'))
    assert service.run(ToolCall('get_time'),req()).attempts==2
    assert primary.calls==2 and secondary.calls==2


@pytest.mark.parametrize('code',['approval_denied','cancelled','commit_outcome_unknown','ledger_integrity'])
def test_fallback_never_retries_denial_cancel_or_uncertain(code):
    primary=ToolFixture(ToolResult('rejected',error=ErrorInfo(code)));secondary=ToolFixture(ToolResult('completed'))
    assert not ReadOnlyFallback(primary,secondary,FakeClock(),enabled=True).run(ToolCall('get_time'),req()).used_fallback
    assert secondary.calls==0 and not failure_policy(code).retryable


def test_fallback_cannot_mutate_or_continue_after_cancel_deadline():
    clock=FakeClock();primary=ToolFixture(ToolResult('rejected',error=ErrorInfo('backend_unavailable')))
    secondary=ToolFixture(ToolResult('completed'));service=ReadOnlyFallback(primary,secondary,clock,enabled=True)
    with pytest.raises(ContractError,match='tool_not_authorized'):service.run(ToolCall('write_text_file'),req())
    request=req();primary.callback=request.cancellation.cancel
    with pytest.raises(ContractError,match='cancelled'):service.run(ToolCall('get_time'),request)
    primary.callback=lambda:setattr(clock,'value',121)
    with pytest.raises(ContractError,match='deadline_exceeded'):service.run(ToolCall('get_time'),req())
    assert secondary.calls==0


def test_blocked_native_io_retains_started_intent_across_unsettled_shutdown(world):
    root,clock,claims,create=world;entered,release=Event(),Event()
    def blocked(*_):
        entered.set();assert release.wait(3);raise InterruptedError('injected I/O interruption')
    from tools.windows_write import WindowsWriter
    runtime=create(ProjectServices(tools=RegistryToolAdapter(StrictPermissionAdapter('p',str(root),clock,confirm=lambda *_:True),clock)))
    with patch.object(WindowsWriter,'write_exact',side_effect=blocked):
        h=runtime.submit(req(root=str(root)),route='tools',tools=(ToolCall('write_text_file',{'path':'proof.txt','content':'exact'}),))
        assert entered.wait(2)
        try:
            assert runtime.shutdown(.01).code=='shutdown_incomplete'
            row=claims.inspect('r','p','operator')
            assert row['execution'][0]['reconciliation']=='STARTED' and row['terminal'] is None
            with pytest.raises(ContractError,match='duplicate_request'):SQLiteRequestClaims(claims.store).claim(req(root=str(root)))
        finally:release.set()
        assert h.result(3).uncertain_effect
    assert runtime.shutdown(3).settled and not (root/'proof.txt').exists()


def test_claim_backup_preflight_rejects_corrupt_clock_metadata(world):
    _,_,claims,_=world
    with claims.store._get_connection() as conn:conn.execute("UPDATE v4_request_identity SET high_water='corrupt'")
    with pytest.raises(ContractError,match='ledger_integrity'):preflight(Path(claims.store.db_path))


def test_compacted_original_global_identity_blocks_old_sql_cross_project(world):
    root,_,_,_=world
    from brain.knowledge.sqlite_store import BrainSQLiteStore
    store=BrainSQLiteStore(str(root/'old.db'))
    with store._get_connection() as conn:
        conn.execute('''CREATE TABLE v4_request_claims (request_id TEXT PRIMARY KEY,project_id TEXT NOT NULL,
            session_id TEXT NOT NULL,user_id TEXT NOT NULL,trace_id TEXT NOT NULL,terminal TEXT,
            verified_effects INTEGER NOT NULL DEFAULT 0,uncertain_effect INTEGER NOT NULL DEFAULT 0)''')
        conn.execute("INSERT INTO v4_request_claims VALUES('old','p','s','operator','t','COMPLETED',1,0)")
    migrated=SQLiteRequestClaims(store);assert migrated.reconcile_legacy()==1
    with pytest.raises(sqlite3.IntegrityError,match='duplicate_request'):
        with store._get_connection() as conn:
            conn.execute("INSERT INTO v4_request_claims(request_id,project_id,session_id,user_id,trace_id) VALUES('old','q','s','operator','t')")
    assert migrated.inspect('old','p','operator')['reconciliation_version']==1


def test_readonly_fallback_integrates_with_durable_coordinator(world):
    _,clock,claims,create=world
    primary=ToolFixture(ToolResult('rejected',error=ErrorInfo('backend_unavailable')))
    secondary=ToolFixture(ToolResult('completed',text='reviewed offline time'))
    runtime=create(ProjectServices(tools=ReadOnlyFallback(primary,secondary,clock,enabled=True)))
    result=runtime.submit(req(),route='tools',tools=(ToolCall('get_time'),)).result(3)
    assert result.state==RequestState.COMPLETED and result.response.text=='reviewed offline time'
    assert claims.inspect('r','p','operator')['terminal']=='COMPLETED' and secondary.calls==1
