"""Deterministic lifecycle coordination; model/provider calls are fixtures only."""

from dataclasses import replace
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Barrier, Event, Thread
from unittest.mock import Mock, patch

import pytest

from brain.contracts import BrainRequest, BrainResponse, ContextLimits, ContractError, ModelSelection, RequestMetadata, StreamEvent, ToolCall
from brain.contracts.adapters import RegistryToolAdapter, StrictPermissionAdapter
from brain.contracts.lifecycle import (EventType, LifecycleEvent, LifecycleLimits, RequestLifecycle, RequestState,
                                       SQLiteRequestClaims, TERMINAL_EVENTS)
from brain.contracts.lifecycle_runtime import ProjectServices, RequestCoordinator
from brain.knowledge.memory_manager import MemoryRecord
from brain.knowledge.sqlite_store import BrainSQLiteStore
from tests.v4_doubles import FakeClock, FakeMemory


def req(rid="r", *, session="s", project="p", root=None):
    return BrainRequest(RequestMetadata(rid, session, project, "operator", "trace-" + rid), "topic", 120,
                        ModelSelection("t1"), ContextLimits(128, 16), project_root=root)


class FixtureDelegate:
    def __init__(self, chunks=("a", "b"), block=None, entered=None, cooperative=True, failure=None):
        self.chunks, self.block, self.entered = chunks, block, entered
        self.cooperative, self.failure = cooperative, failure
        self.calls, self.messages = [], {}

    def stream(self, request, messages=None):
        self.calls.append(request.metadata.request_id)
        self.messages[request.metadata.request_id] = messages
        if self.entered: self.entered.set()
        yield StreamEvent(request.metadata, 0, "started")
        if self.block:
            assert (request.cancellation.event if self.cooperative else self.block).wait(3)
        if self.failure: raise self.failure
        for index, text in enumerate(self.chunks, 1):
            yield StreamEvent(request.metadata, index, "text_delta", text=text)
        yield StreamEvent(request.metadata, len(self.chunks) + 1, "completed",
                          response=BrainResponse(request.metadata, "completed", verification="unverified"))

    def cancel(self, request):
        request.cancellation.cancel()

    def close(self):
        pass


@pytest.fixture
def world():
    with TemporaryDirectory(dir=Path.cwd()) as directory:
        root, clock, runtimes = Path(directory), FakeClock(), []
        claims = SQLiteRequestClaims(BrainSQLiteStore(str(root / "test.db")))
        def create(services=None, limits=None, projects=None):
            runtime = RequestCoordinator(projects or {"p": services or ProjectServices(model=FixtureDelegate())},
                                         claims, clock, limits or LifecycleLimits())
            runtimes.append(runtime)
            return runtime
        yield root, clock, claims, create
        for runtime in runtimes:
            report = runtime.shutdown(3)
            assert report.settled, report


def terminal_events(handle):
    return [e for e in handle.events(3) if e.event_type in TERMINAL_EVENTS]


def test_state_transitions_are_bounded_private_and_terminal_once():
    clock = FakeClock()
    machine = RequestLifecycle(req().metadata, clock, 3)
    for state in (RequestState.VALIDATED, RequestState.CONTEXT_READY, RequestState.GENERATING,
                  RequestState.VERIFYING, RequestState.COMPLETED):
        machine.transition(state)
    assert len(machine.history) == 3
    assert all(r.metadata == req().metadata for r in machine.history)
    with pytest.raises(ContractError, match="invalid_state_transition"):
        machine.transition(RequestState.COMPLETED)
    other = RequestLifecycle(req().metadata, clock)
    with pytest.raises(ContractError): other.transition(RequestState.GENERATING)
    barrier, outcomes = Barrier(3), []
    def finish(state):
        barrier.wait()
        try: other.transition(state); outcomes.append("accepted")
        except ContractError: outcomes.append("rejected")
    threads = [Thread(target=finish, args=(s,)) for s in (RequestState.CANCELLED, RequestState.FAILED)]
    for t in threads: t.start()
    barrier.wait()
    for t in threads: t.join(3)
    assert sorted(outcomes) == ["accepted", "rejected"]


def test_validated_event_schema_rejects_private_extra_payload():
    with pytest.raises(ContractError, match="invalid_event_payload"):
        LifecycleEvent(req().metadata, 0, 100, EventType.REQUEST_STARTED, {"route": "model", "prompt": "secret"})
    with pytest.raises(ContractError):
        LifecycleLimits(active_requests=1, model_generations=2)


def test_model_lifecycle_stream_and_ledger_are_attributable(world):
    root, clock, claims, create = world
    runtime = create()
    handle = runtime.submit(req(), route="model", stream_tokens=True)
    events = list(handle.events(3))
    result = handle.result(3)
    assert result.state == RequestState.COMPLETED and result.response.text == "ab"
    assert [e.sequence for e in events] == list(range(len(events)))
    assert events[0].event_type == EventType.REQUEST_STARTED and len([e for e in events if e.event_type in TERMINAL_EVENTS]) == 1
    assert all(e.metadata == req().metadata for e in events)
    assert claims.inspect("r", "p", "operator")["terminal"] == "COMPLETED"
    assert claims.inspect("r", "other", "operator") is None
    assert "topic" not in repr(handle.snapshot())


def test_cancel_before_dispatch_and_duplicate_claims_survive_restart(world):
    _, _, claims, create = world
    entered, release = Event(), Event()
    delegate = FixtureDelegate(block=release, entered=entered)
    runtime = create(ProjectServices(model=delegate), LifecycleLimits(active_requests=1))
    first = runtime.submit(req("first"), route="model")
    assert entered.wait(3)
    pending = runtime.submit(req("pending", session="other"), route="model")
    pending.cancel()
    assert pending.result(3).state == RequestState.CANCELLED and "pending" not in delegate.calls
    first.cancel(); assert first.result(3).state == RequestState.CANCELLED
    with pytest.raises(ContractError, match="duplicate_request"): runtime.submit(req("first"), route="model")
    assert runtime.shutdown(3).settled
    restarted = create()
    with pytest.raises(ContractError, match="duplicate_request"): restarted.submit(req("first"), route="model")


def test_stream_cancel_disconnect_and_overflow_are_bounded(world):
    _, _, _, create = world
    runtime = create(ProjectServices(model=FixtureDelegate(chunks=tuple("x" for _ in range(100)))),
                     LifecycleLimits(buffered_events=4))
    handle = runtime.submit(req(), route="model", stream_tokens=True)
    assert handle.result(3).state == RequestState.CANCELLED
    assert handle.snapshot()["buffered_events"] <= 4
    assert handle.result().response.error.code == "event_buffer_full"
    assert len(terminal_events(handle)) == 1
    handle2 = runtime.submit(req("disconnect"), route="model", stream_tokens=True)
    iterator = handle2.events(3); next(iterator); iterator.close()
    assert handle2.result(3).state == RequestState.CANCELLED


def test_concurrent_sessions_context_isolation_and_resource_caps(world):
    _, _, _, create = world
    memory = FakeMemory()
    for project in ("p", "q"):
        memory.put(MemoryRecord(project, project, "semantic", "fact", "topic private-" + project, "fixture", 1000))
    entered = {p: Event() for p in ("p", "q")}
    releases = {p: Event() for p in ("p", "q")}
    delegates = {p: FixtureDelegate(block=releases[p], entered=entered[p], cooperative=False) for p in ("p", "q")}
    runtime = create(projects={p: ProjectServices(model=delegates[p], memory=memory) for p in ("p", "q")},
                     limits=LifecycleLimits(active_requests=2, model_generations=2))
    jobs = [runtime.submit(req(p, project=p), route="model") for p in ("p", "q")]
    try:
        assert all(e.wait(3) for e in entered.values())
        assert runtime.metrics()["active"] == runtime.metrics()["model_generations"] == 2
    finally:
        for e in releases.values(): e.set()
    for h in jobs: assert h.result(3).state == RequestState.COMPLETED
    assert "private-q" not in repr(delegates["p"].messages)
    assert "private-p" not in repr(delegates["q"].messages)


def test_fifo_same_session_queue_overload_and_timeout(world):
    _, clock, _, create = world
    entered, release = Event(), Event()
    delegate = FixtureDelegate(block=release, entered=entered)
    runtime = create(ProjectServices(model=delegate), LifecycleLimits(active_requests=1, pending_requests=1))
    active = runtime.submit(req("active"), route="model"); assert entered.wait(3)
    pending = runtime.submit(req("pending"), route="model")
    with pytest.raises(ContractError, match="queue_overload"): runtime.submit(req("overflow"), route="model")
    clock.value = 121; runtime.poll()
    assert active.result(3).response.error.code == "deadline_exceeded"
    assert pending.result(3).response.error.code == "deadline_exceeded"
    assert delegate.calls == ["active"]


@pytest.mark.parametrize("failure,code", [(RuntimeError("private prompt"), "backend_failure"),
                                          (TimeoutError("private"), "model_timeout")])
def test_unexpected_backend_failure_is_sanitized(world, failure, code):
    _, _, _, create = world
    runtime = create(ProjectServices(model=FixtureDelegate(failure=failure)))
    h = runtime.submit(req(), route="model")
    assert h.result(3).response.error.code == code
    assert "private" not in repr(h.snapshot())
    assert len(terminal_events(h)) == 1


def test_context_database_failure_and_lifetime_caps(world):
    _, _, _, create = world
    memory = Mock(); memory.search.side_effect = sqlite3.OperationalError("private DB path")
    model = FixtureDelegate()
    runtime = create(ProjectServices(model=model, memory=memory), LifecycleLimits(retained_requests=1))
    result = runtime.submit(req(), route="model").result(3)
    assert result.response.error.code == "memory_database_failure" and model.calls == []
    with pytest.raises(ContractError, match="request_capacity"): runtime.submit(req("next"), route="model")


def test_uninterruptible_legacy_shutdown_is_unsettled_until_actual_return(world):
    _, _, claims, create = world
    entered, release = Event(), Event()
    delegate = FixtureDelegate(block=release, entered=entered, cooperative=False)
    runtime = create(ProjectServices(core=delegate))
    h = runtime.submit(replace(req(), selection=ModelSelection("legacy")))
    assert entered.wait(3)
    try:
        report = runtime.shutdown(.01)
        assert not report.settled and report.unsettled_requests == ("r",)
        assert h.snapshot()["pending_or_uncertain"] and not h.done
        assert claims.inspect("r", "p", "operator")["recovery"] == "inspect_only"
        with pytest.raises(ContractError, match="shutdown"): runtime.submit(req("new"), route="core")
    finally:
        release.set()
    assert h.result(3).state == RequestState.CANCELLED
    assert runtime.shutdown(3).settled


@pytest.mark.skipif(os.name != "nt", reason="Native strict NTFS writes")
def test_cancel_pending_consent_never_executes_late_approval(world):
    root, clock, _, create = world
    entered, release = Event(), Event()
    def consent(*_):
        entered.set(); assert release.wait(3); return True
    service = StrictPermissionAdapter("p", str(root), clock, confirm=consent)
    runtime = create(ProjectServices(tools=RegistryToolAdapter(service, clock)))
    h = runtime.submit(req(root=str(root)), route="tools", tools=(ToolCall("write_text_file", {"path": "proof.txt", "content": "exact"}),))
    assert entered.wait(3)
    assert h.snapshot()["state"] == RequestState.AWAITING_CONSENT
    h.cancel(); release.set()
    result = h.result(3)
    assert result.state == RequestState.CANCELLED and result.verified_effects == 0
    assert not (root / "proof.txt").exists()
    events = list(h.events(3))
    assert any(e.event_type == EventType.AUTHORIZATION_REQUIRED for e in events)
    assert not any(e.event_type == EventType.TOOL_STARTED for e in events)


@pytest.mark.skipif(os.name != "nt", reason="Native strict NTFS writes")
def test_approved_write_is_not_duplicated_or_replayed_and_security_defaults_hold(world):
    root, clock, _, create = world
    consent = Mock(return_value=True)
    service = StrictPermissionAdapter("p", str(root), clock, confirm=consent)
    runtime = create(ProjectServices(tools=RegistryToolAdapter(service, clock)))
    call = ToolCall("write_text_file", {"path": "proof.txt", "content": "exact"})
    h = runtime.submit(req(root=str(root)), route="tools", tools=(call,))
    result = h.result(3)
    assert result.state == RequestState.COMPLETED and result.verified_effects == 1
    assert (root / "proof.txt").read_bytes() == b"exact"
    with pytest.raises(ContractError, match="duplicate_request"): runtime.submit(req(root=str(root)), route="tools", tools=(call,))
    assert consent.call_count == 1
    events = list(h.events(3))
    assert sum(e.event_type == EventType.TOOL_STARTED for e in events) == 1
    from tools.registry import _TOOLS
    for name, entry in _TOOLS.items():
        if entry["execution"] == "isolated":
            denied = runtime.submit(req("deny-" + name), route="tools", tools=(ToolCall(name),)).result(3)
            assert denied.response.error.code == "authorization_required"
    assert sum(e["execution"] == "read_only" for e in _TOOLS.values()) == 8


@pytest.mark.skipif(os.name != "nt", reason="Native transaction cancellation")
def test_cancellation_during_staged_write_rolls_back_without_retry(world):
    from tools.windows_write import WindowsWriter
    root, clock, _, create = world
    entered, release = Event(), Event()
    native = WindowsWriter(); write = native.write_exact
    def staged(target, payload, observed, timeout, check):
        calls = 0
        def gate():
            nonlocal calls
            calls += 1
            if calls == 3: entered.set(); assert release.wait(3)
            check()
        return write(target, payload, observed, timeout, gate)
    service = StrictPermissionAdapter("p", str(root), clock, confirm=lambda *_: True)
    runtime = create(ProjectServices(tools=RegistryToolAdapter(service, clock)))
    with patch.object(native, "write_exact", side_effect=staged) as attempted, patch("tools.strict_write._writer", return_value=native):
        h = runtime.submit(req(root=str(root)), route="tools", tools=(ToolCall("write_text_file", {"path": "proof.txt", "content": "exact"}),))
        assert entered.wait(3); h.cancel(); release.set()
        assert h.result(3).state == RequestState.CANCELLED
        attempted.assert_called_once()
    assert not (root / "proof.txt").exists()


def test_real_legacy_adapter_compatibility_and_worker_wait_guard(world):
    from brain.contracts.adapters import LegacyCoreAdapter
    from tests.v4_doubles import FakeBudget
    _, clock, _, create = world
    adapter = LegacyCoreAdapter(clock, FakeBudget(clock))
    runtime = create(ProjectServices(core=adapter))
    with patch("brain.agent.chat", return_value={"content": "legacy fixture"}):
        result = runtime.submit(replace(req(), selection=ModelSelection("legacy"))).result(3)
    assert result.state == RequestState.COMPLETED and result.response.text == "legacy fixture"
    assert result.response.verification == "unverified"


@pytest.mark.skipif(os.name != "nt", reason="Native Core write integration")
def test_core_workflow_reports_each_committed_effect_without_replaying_partial_plan(world):
    import config
    from brain.application import CoreHost
    from brain.core import ShaliniBrainCore
    from brain.contracts.adapters import UnifiedCoreAdapter
    from tests.v4_doubles import FakeBudget, FakeMonitor
    import json

    root, clock, claims, create = world
    core = ShaliniBrainCore("p", tool_only=True, store=claims.store)
    core.budget.monitor = FakeMonitor()
    with patch.object(config, "BRAIN_CORE_PROJECT_ID", "p"):
        host = CoreHost("tools", lambda: core)
    confirm = Mock(side_effect=[True, True, False])
    adapter = UnifiedCoreAdapter(host, clock, FakeBudget(clock), confirm=confirm)
    runtime = create(ProjectServices(core=adapter))
    plan = {"steps": [{"operation": "write", "arguments": {"path": name + ".txt", "content": name}}
                      for name in ("one", "two", "three")]}
    request = replace(req(root=str(root)), selection=ModelSelection("tools"), content="/task " + json.dumps(plan))
    try:
        with patch.multiple(config, STRICT_WRITE_TEXT_FILE=True, STRICT_WRITE_PROJECT_ROOT=str(root)):
            h = runtime.submit(request)
            result = h.result(3)
        assert result.state == RequestState.FAILED and result.verified_effects == 2
        assert (root / "one.txt").read_text() == "one" and (root / "two.txt").read_text() == "two"
        assert not (root / "three.txt").exists() and confirm.call_count == 3
        assert sum(e.event_type == EventType.TOOL_STARTED for e in h.events(3)) == 2
        with pytest.raises(ContractError, match="duplicate_request"): runtime.submit(request)
    finally:
        runtime.shutdown(3); adapter.close()


@pytest.mark.skipif(os.name != "nt", reason="Native strict write")
def test_invalid_later_plan_step_and_observer_failure_do_not_create_unsafe_effects(world):
    from brain.request_events import observe_requests
    from tools.strict_write import WriteContext, audit_history, execute_strict_write
    root, clock, _, create = world
    service = StrictPermissionAdapter("p", str(root), clock, confirm=lambda *_: True)
    runtime = create(ProjectServices(tools=RegistryToolAdapter(service, clock)))
    calls = (ToolCall("write_text_file", {"path": "one.txt", "content": "one"}),
             ToolCall("write_text_file", {"path": "../escaped.txt", "content": "no"}))
    result = runtime.submit(req(root=str(root)), route="tools", tools=calls).result(3)
    assert result.response.error.code == "unsafe_target" and not (root / "one.txt").exists()
    def broken(stage):
        if stage == "COMMITTED": raise RuntimeError("private observer details")
    with observe_requests(broken):
        outcome = execute_strict_write({"path": "committed.txt", "content": "exact"},
                                       WriteContext(str(root), "observer", "fixture", Event()), lambda *_: True)
    assert outcome["status"] == "verified" and outcome["observation_error"] == "commit_observer_failed"
    assert audit_history()[-1]["observation_error"] == "commit_observer_failed"
    assert (root / "committed.txt").read_text() == "exact"


def test_all_eight_existing_read_only_tools_stay_usable(world):
    from tools.registry import dispatch
    root, _, _, _ = world
    (root / "read.txt").write_text("fixture", encoding="utf-8")
    memory = Mock(); memory.recall.return_value = "fixture"; memory.search.return_value = ["fixture"]
    page = Mock(); page.inner_text.return_value = "fixture"
    calls = {"get_time": {}, "get_system_info": {}, "list_dir": {"path": str(root)},
             "read_text_file": {"path": str(root / "read.txt")},
             "find_files": {"root": str(root), "pattern": "*.txt"}, "recall_fact": {"key": "fixture"},
             "search_memory": {"query": "fixture"}, "browser_read": {}}
    with patch("tools.memory_tools._mem", memory), patch("tools.browser._page_handle", return_value=page):
        assert all(isinstance(dispatch(name, arguments), str) for name, arguments in calls.items())


def test_session_fifo_does_not_starve_an_eligible_other_session(world):
    _, _, _, create = world
    entered = {n: Event() for n in ("first", "second", "other")}
    release = {n: Event() for n in entered}
    order = []
    class Model(FixtureDelegate):
        def stream(self, request, messages=None):
            name = request.metadata.request_id
            order.append(name); entered[name].set()
            assert release[name].wait(3)
            yield StreamEvent(request.metadata, 0, "started")
            yield StreamEvent(request.metadata, 1, "completed", response=BrainResponse(request.metadata, "completed"))
    runtime = create(ProjectServices(model=Model()), LifecycleLimits(active_requests=2, model_generations=2))
    first = runtime.submit(req("first"), route="model"); assert entered["first"].wait(3)
    second = runtime.submit(req("second"), route="model")
    other = runtime.submit(req("other", session="other"), route="model")
    try:
        assert entered["other"].wait(3) and not entered["second"].is_set()
    finally:
        for e in release.values(): e.set()
    assert all(h.result(3).state == RequestState.COMPLETED for h in (first, second, other))
    assert order == ["first", "other", "second"]


def test_tool_capacity_does_not_block_independent_model_work(world):
    _, _, _, create = world
    from brain.contracts import ToolResult
    entered, release = Event(), Event()
    class Tools:
        def execute(self, call, request):
            if request.metadata.request_id == "tool-first":
                entered.set(); assert release.wait(3)
            return ToolResult("completed", text="fixture read")
    runtime = create(ProjectServices(tools=Tools(), model=FixtureDelegate()), LifecycleLimits(active_requests=2, tool_operations=1))
    plan = (ToolCall("get_time"),)
    first = runtime.submit(req("tool-first"), route="tools", tools=plan); assert entered.wait(3)
    second = runtime.submit(req("tool-next", session="other"), route="tools", tools=plan)
    model = runtime.submit(req("model", session="model"), route="model")
    try:
        assert model.result(3).state == RequestState.COMPLETED
        assert runtime.metrics()["tool_operations"] == 1 and not second.done
    finally:
        release.set()
    assert all(h.result(3).response.text == "fixture read" for h in (first, second))


@pytest.mark.skipif(os.name != "nt", reason="Native commit/journal failure")
def test_failed_terminal_journal_preserves_known_commit_and_blocks_replay(world):
    root, clock, claims, create = world
    service = StrictPermissionAdapter("p", str(root), clock, confirm=lambda *_: True)
    runtime = create(ProjectServices(tools=RegistryToolAdapter(service, clock)))
    call = ToolCall("write_text_file", {"path": "proof.txt", "content": "exact"})
    with patch.object(claims, "finish", side_effect=sqlite3.OperationalError("private DB details")):
        h = runtime.submit(req(root=str(root)), route="tools", tools=(call,))
        result = h.result(3)
    assert result.state == RequestState.FAILED and result.response.error.code == "journal_failure"
    assert result.verified_effects == 1 and (root / "proof.txt").read_text() == "exact"
    assert claims.inspect("r", "p", "operator")["recovery"] == "inspect_only"
    assert "journal_failure" in h.snapshot()["diagnostics"]
    with pytest.raises(ContractError, match="duplicate_request"): runtime.submit(req(root=str(root)), route="tools", tools=(call,))
    assert len(terminal_events(h)) == 1


def test_step_duration_and_context_limits_fail_before_dispatch(world):
    _, _, _, create = world
    runtime = create(limits=LifecycleLimits(tool_steps=1, context_tokens=128, duration_seconds=20))
    with pytest.raises(ContractError, match="tool_step_limit"):
        runtime.submit(req(), route="tools", tools=(ToolCall("get_time"), ToolCall("get_time")))
    with pytest.raises(ContractError, match="resource_limit"):
        runtime.submit(replace(req(), deadline=121), route="model")
    with pytest.raises(ContractError, match="resource_limit"):
        runtime.submit(replace(req(), limits=ContextLimits(256, 16)), route="model")
    assert runtime.metrics()["retained_requests"] == 0
