"""Phase02 completion fault injection; no real providers or neural weights."""
from contextlib import closing
import sqlite3
from threading import Barrier, Event, Thread
from time import monotonic
from unittest.mock import patch

import pytest
from brain.contracts import BrainResponse, ContractError, StreamEvent, ToolCall
from brain.contracts.api import ToolResult
from brain.contracts.lifecycle import LifecycleLimits, RequestState, SQLiteRequestClaims
from brain.contracts.lifecycle_runtime import ProjectServices, RequestCoordinator
from tests.test_v4_lifecycle import FixtureDelegate, req, terminal_events, world


def test_blocked_cancel_hook_does_not_block_watchdog_or_shutdown(world):
    _, clock, _, create = world
    entered, release, hook, started = Event(), Event(), Event(), Event()
    class Delegate(FixtureDelegate):
        def cancel(self, request):
            hook.set(); assert release.wait(3)
    runtime = create(ProjectServices(model=Delegate(block=entered, entered=started, cooperative=False)),
                     LifecycleLimits(active_requests=2, model_generations=2))
    # Both generation and cancel can be deliberately unresponsive.
    h = runtime.submit(req('blocked'), route='model')
    assert started.wait(2); h.cancel(); assert hook.wait(2)
    second = runtime.submit(req('queued', session='other'), route='model')
    clock.value += 121; runtime.poll()
    start = monotonic(); report = runtime.shutdown(.01)
    assert monotonic() - start < .5 and report.code == 'shutdown_incomplete'
    assert report.live_threads and h.request.cancellation.cancelled
    release.set(); entered.set()
    assert h.result(3).state == RequestState.CANCELLED
    assert second.result(3).state != RequestState.COMPLETED
    assert runtime.shutdown(3).settled


def test_repeated_concurrent_cancellation_invokes_hook_at_most_once(world):
    _, _, _, create = world
    entered, release = Event(), Event()
    class Delegate(FixtureDelegate):
        count = 0
        def cancel(self, request):
            self.count += 1
            request.cancellation.cancel()
    delegate = Delegate(block=release, entered=entered, cooperative=False)
    runtime = create(ProjectServices(model=delegate)); h=runtime.submit(req(), route='model'); assert entered.wait(2)
    jobs=[Thread(target=h.cancel) for _ in range(12)]
    for t in jobs:t.start()
    for t in jobs:t.join(2)
    release.set(); assert h.result(3).state == RequestState.CANCELLED
    h.cancel(); assert runtime.shutdown(3).settled
    assert delegate.count <= 1 and len(terminal_events(h)) == 1


def test_cancellation_at_final_settlement_preserves_effect_metadata(world):
    _, _, _, create = world
    runtime=create()
    original=runtime._finish
    def stopped(handle,response):
        handle.request.cancellation.cancel()
        original(handle,response)
    with patch.object(runtime,'_finish',side_effect=stopped):
        h=runtime.submit(req(),route='model'); result=h.result(3)
    assert result.state == RequestState.CANCELLED
    assert result.response.error.code == 'cancelled'
    assert len(terminal_events(h)) == 1


def test_late_cancel_after_success_is_noop(world):
    _, _, _, create=world
    runtime=create(); h=runtime.submit(req(),route='model'); result=h.result(3)
    h.cancel(); h.cancel()
    assert h.result(0) is result and not h.request.cancellation.cancelled
    assert len(terminal_events(h)) == 1


def test_bad_stream_sequence_fails_without_replay(world):
    _, _, _, create=world
    class Delegate(FixtureDelegate):
        def stream(self,request,messages):
            yield StreamEvent(request.metadata,0,'started')
            yield StreamEvent(request.metadata,0,'text_delta',text='private')
    runtime=create(ProjectServices(model=Delegate())); h=runtime.submit(req(),route='model')
    assert h.result(3).response.error.code == 'invalid_stream_order'
    assert h.snapshot()['buffered_events'] <= runtime.limits.buffered_events


def test_interrupt_failure_is_observable_and_thread_is_reaped(world):
    _, _, _, create=world
    entered, release, hook=Event(),Event(),Event()
    class Delegate(FixtureDelegate):
        def cancel(self,request):
            hook.set(); raise RuntimeError('private credential')
    runtime=create(ProjectServices(model=Delegate(block=release,entered=entered,cooperative=False)))
    h=runtime.submit(req(),route='model'); assert entered.wait(2); h.cancel(); assert hook.wait(2)
    release.set(); h.result(3); assert runtime.shutdown(3).settled
    assert 'cancellation_failed' in h.snapshot()['diagnostics']
    assert 'credential' not in repr(h.snapshot())


def test_worker_startup_failure_joins_prior_workers(world):
    _, clock, claims, _=world
    original=Thread.start; started=[]
    def start(thread):
        if len(started)==1:raise RuntimeError('injected startup failure')
        started.append(thread); return original(thread)
    with patch.object(Thread,'start',start), pytest.raises(ContractError,match='worker_startup_failed'):
        RequestCoordinator({'p':ProjectServices(model=FixtureDelegate())},claims,clock)
    assert started and all(not t.is_alive() for t in started)


def test_concurrent_duplicate_claims_have_one_winner(world):
    _, _, claims, _=world
    barrier=Barrier(3); outcomes=[]
    def claim():
        barrier.wait()
        try:claims.claim(req()); outcomes.append('claimed')
        except ContractError as exc:outcomes.append(exc.code)
    jobs=[Thread(target=claim) for _ in range(2)]
    for t in jobs:t.start()
    barrier.wait()
    for t in jobs:t.join(3)
    assert sorted(outcomes)==['claimed','duplicate_request']
    assert claims.inspect('r','p','operator')['reconciliation_required']


def test_sqlite_lock_fails_admission_without_orphan_claim(world):
    _, _, claims, create=world
    runtime=create()
    with closing(sqlite3.connect(claims.store.db_path)) as lock:
        lock.execute('BEGIN IMMEDIATE')
        start=monotonic()
        with pytest.raises(ContractError,match='memory_database_failure'):runtime.submit(req(),route='model')
        assert monotonic()-start < 1
        lock.rollback()
    assert claims.inspect('r','p','operator') is None
    assert runtime.submit(req(),route='model').result(3).state == RequestState.COMPLETED


def test_interrupted_sqlite_transaction_rolls_back_claim(world):
    _, _, claims, _=world
    with pytest.raises(RuntimeError):
        with claims.store._get_connection() as conn:
            conn.execute('BEGIN IMMEDIATE')
            conn.execute("INSERT INTO v4_request_claims(request_id,project_id,session_id,user_id,trace_id) VALUES('r','p','s','operator','t')")
            raise RuntimeError('injected process boundary before commit')
    claims.claim(req())
    with pytest.raises(ContractError,match='duplicate_request'):claims.claim(req())


def test_unknown_tool_outcome_requires_reconciliation_no_retry(world):
    _, _, claims, create=world
    class Tools:
        calls=0
        def execute(self,call,request):
            self.calls+=1; return ToolResult('unknown')
    tools=Tools(); runtime=create(ProjectServices(tools=tools))
    h=runtime.submit(req(),route='tools',tools=(ToolCall('get_time'),)); result=h.result(3)
    assert result.state == RequestState.FAILED and result.uncertain_effect
    assert result.response.error.code == 'commit_outcome_unknown'
    assert claims.inspect('r','p','operator')['reconciliation_required']
    with pytest.raises(ContractError,match='duplicate_request'):runtime.submit(req(),route='tools',tools=(ToolCall('get_time'),))
    assert tools.calls == 1


def test_shutdown_closes_admission_and_reaps_all_owned_lanes(world):
    _, _, _, create=world
    runtime=create(); runtime.submit(req(),route='model').result(3)
    report=runtime.shutdown(3); assert report.code is None and report.settled
    with pytest.raises(ContractError,match='shutdown'):runtime.submit(req('later'),route='model')
    assert all(not t.is_alive() for t in runtime._threads())
