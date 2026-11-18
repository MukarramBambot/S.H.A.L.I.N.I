"""Opt-in V4 compatibility/security contracts in the minimal CPU environment."""

from dataclasses import replace
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
from unittest.mock import Mock, patch

import pytest

import config
from brain.application import CoreHost, UnifiedSession
from brain.core import ShaliniBrainCore
from brain.contracts import (API_VERSION, BrainCore, BrainRequest, CancellationToken, Clock,
                             BrainResponse, ContextLimits, ContractError, ErrorInfo, MemoryStore, ModelBackend, ModelSelection,
                             PermissionService, RequestMetadata, ResourceBudget, ToolCall, ToolExecutor)
from brain.contracts import StreamEvent
from brain.contracts.adapters import (ExistingBudget, ExistingModelAdapter, LegacyCoreAdapter,
                                      RegistryToolAdapter, SQLiteMemoryAdapter, StrictPermissionAdapter,
                                      UnifiedCoreAdapter)
from brain.knowledge.memory_manager import MemoryManager, MemoryRecord
from brain.knowledge.sqlite_store import BrainSQLiteStore
from tests.v4_doubles import DenyPermissions, FakeBudget, FakeClock, FakeInference, FakeMemory, FakeMonitor


def request(backend="tools", **kwargs):
    return BrainRequest(RequestMetadata("request", "session", "project", "operator", "trace"),
                        "calculate 6 * 7", 120.0, ModelSelection(backend), ContextLimits(128, 16), **kwargs)


@pytest.fixture
def project():
    with TemporaryDirectory(dir=Path.cwd()) as directory:
        yield Path(directory)


@pytest.mark.parametrize("change,code", [({"api_version": "shalini.brain/2"}, "unsupported_version"),
                                         ({"deadline": float("nan")}, "invalid_deadline"),
                                         ({"content": ""}, "invalid_input"),
                                         ({"metadata": "forged"}, "invalid_request_envelope")])
def test_envelope_rejects_invalid_boundary(change, code):
    with pytest.raises(ContractError, match=code):
        replace(request(), **change)


@pytest.mark.parametrize("backend", ["qwen", "auto", "legacy"])
def test_shalini_only_rejects_external_or_auto_selection_before_execution(backend):
    with pytest.raises(ContractError, match="model_policy_denied"):
        ModelSelection(backend, shalini_only=True)


def test_protocols_and_fake_memory_are_independently_injectable():
    clock = FakeClock()
    assert isinstance(clock, Clock)
    assert isinstance(FakeBudget(clock), ResourceBudget)
    assert isinstance(FakeMemory(), MemoryStore)
    assert isinstance(DenyPermissions(), PermissionService)
    tools = RegistryToolAdapter(DenyPermissions(), clock)
    assert isinstance(tools, ToolExecutor)
    assert tools.execute(ToolCall("write_text_file", {"path": "proof.txt", "content": "no"}), request()).status == "authorization_required"
    data = {"path": "proof.txt", "content": "original"}
    call = ToolCall("write_text_file", data)
    data["content"] = "changed"
    assert call.arguments["content"] == "original"
    with pytest.raises(TypeError):
        call.arguments["content"] = "changed"


def test_identity_token_and_limits():
    with pytest.raises(ContractError, match="invalid_identity"):
        RequestMetadata("", "s", "p", "u", "t")
    with pytest.raises(ContractError, match="invalid_context_limits"):
        ContextLimits(128, True)
    with pytest.raises(ContractError, match="invalid_cancellation_token"):
        CancellationToken({"approved": True})
    token = CancellationToken()
    assert not token.cancelled
    token.cancel()
    token.cancel()
    assert token.cancelled
    with pytest.raises(ContractError, match="unsafe_retry"):
        ErrorInfo("commit_outcome_unknown", retryable=True)
    response = BrainResponse(request().metadata, "completed")
    with pytest.raises(ContractError, match="stream_identity_mismatch"):
        StreamEvent(replace(request().metadata, trace_id="other"), 0, "completed", response=response)


@pytest.mark.parametrize("selected", ["t1", "qwen"])
def test_existing_model_contract_has_explicit_selection_and_no_implicit_loading(selected):
    clock, native = FakeClock(), FakeInference(selected)
    adapter = ExistingModelAdapter(native, selected, clock, FakeBudget(clock))
    assert isinstance(adapter, ModelBackend)
    req = request(selected)
    result = adapter.generate(req, [{"role": "user", "content": "fixture"}])
    assert result.status == "completed" and result.verification == "unverified"
    assert result.actual_backend == native.kind and result.metadata == req.metadata
    assert native.options["cancelled"] is req.cancellation.event
    assert native.options["timeout_seconds"] == 20 and native.options["max_tokens"] == 16


@pytest.mark.parametrize("selected", ["t1", "qwen"])
def test_actual_t1_qwen_interface_compatibility_with_model_calls_stubbed(selected):
    from brain.inference.shalini_t1_backend import T1Backend
    from brain.inference.llama_backend import LlamaBackend

    reference = T1Backend() if selected == "t1" else LlamaBackend()
    fixture = FakeInference(selected)
    reference.config = fixture.config
    clock = FakeClock()
    with patch.object(reference, "health", side_effect=fixture.health), \
            patch.object(reference, "generate", side_effect=fixture.generate), \
            patch.object(reference, "load", side_effect=AssertionError("Weights must not load")):
        result = ExistingModelAdapter(reference, selected, clock, FakeBudget(clock)).generate(
            request(selected), [{"role": "user", "content": "fixture"}])
    assert result.actual_backend == fixture.kind and result.status == "completed"


@pytest.mark.parametrize("failure", ["mismatch", "fallback", "mode", "context"])
def test_model_policy_never_exposes_substituted_or_over_budget_output(failure):
    clock, native = FakeClock(), FakeInference()
    adapter = ExistingModelAdapter(native, "t1", clock, FakeBudget(clock))
    if failure == "mismatch": native.kind = "llama_server"
    if failure == "fallback": native.fallback = True
    if failure == "mode": native.mode = "SIMULATED_FALLBACK"
    if failure == "context": native.config.context_window = 1024
    result = adapter.generate(request("t1"), [{"role": "user", "content": "fixture"}])
    assert result.error is not None and result.text == ""
    if failure in ("mismatch", "mode", "context"):
        assert native.calls == 0


def test_stream_sequence_cancellation_cleanup_and_next_request():
    clock, native = FakeClock(), FakeInference()
    adapter = ExistingModelAdapter(native, "t1", clock, FakeBudget(clock))
    req = request("t1")
    stream = adapter.stream(req, [{"role": "user", "content": "fixture"}])
    assert next(stream).kind == "started"
    assert next(stream).text == "first"
    adapter.cancel(req)
    rest = list(stream)
    assert [event.kind for event in rest] == ["cancelled"]
    assert native.closed and native.cancels == 1
    new = replace(request("t1"), metadata=replace(req.metadata, request_id="next"))
    events = list(adapter.stream(new, [{"role": "user", "content": "fixture"}]))
    assert [e.kind for e in events] == ["started", "text_delta", "text_delta", "completed"]
    assert [e.sequence for e in events] == list(range(4))
    assert all(e.api_version == API_VERSION and e.metadata == new.metadata for e in events)


@pytest.mark.parametrize("stop", ["close", "deadline"])
def test_stream_abandonment_or_deadline_stops_output_and_releases_admission(stop):
    clock, native = FakeClock(), FakeInference()
    adapter = ExistingModelAdapter(native, "t1", clock, FakeBudget(clock))
    req = request("t1")
    stream = adapter.stream(req, [{"role": "user", "content": "fixture"}])
    next(stream); next(stream)
    if stop == "close":
        stream.close()
        assert req.cancellation.cancelled and native.cancels == 1
    else:
        clock.value = 121
        assert [e.kind for e in stream] == ["deadline_exceeded"]
    assert native.closed


def test_model_errors_are_redacted_and_cancelled_requests_never_generate():
    clock, native = FakeClock(), FakeInference()
    adapter = ExistingModelAdapter(native, "t1", clock, FakeBudget(clock))
    native.exception = RuntimeError("secret path")
    response = adapter.generate(request("t1"), [{"role": "user", "content": "fixture"}])
    assert response.error.code == "execution_failed" and "secret" not in repr(response)
    req = request("t1"); req.cancellation.cancel()
    response = adapter.generate(req, [{"role": "user", "content": "fixture"}])
    assert response.status == "cancelled" and native.calls == 1
    native.on_generate = lambda: setattr(clock, "value", 121)
    response = adapter.generate(request("t1"), [{"role": "user", "content": "fixture"}])
    assert response.status == "deadline_exceeded" and response.error.code == "deadline_exceeded"


def test_model_busy_and_stale_cancel_cannot_affect_another_request():
    clock, native = FakeClock(), FakeInference()
    adapter = ExistingModelAdapter(native, "t1", clock, FakeBudget(clock))
    first = request("t1")
    stream = adapter.stream(first, [{"role": "user", "content": "fixture"}])
    next(stream); next(stream)
    second = request("t1")
    assert adapter.generate(second, [{"role": "user", "content": "fixture"}]).error.code == "busy"
    stream.close()
    native.on_generate = lambda: adapter.cancel(first)
    result = adapter.generate(second, [{"role": "user", "content": "fixture"}])
    assert result.status == "completed" and native.cancels == 1 and not second.cancellation.cancelled


def test_sqlite_memory_adapter_reuses_storage_and_refuses_cross_project(project):
    store = BrainSQLiteStore(str(project / "test.db"))
    store.save_project("project", "fixture")
    manager = MemoryManager(store, "project")
    memory = SQLiteMemoryAdapter(manager)
    assert isinstance(memory, MemoryStore)
    record = MemoryRecord("memory", "project", "semantic", "fact", "fixture fact", "user_text", 1000, True)
    memory.put(record)
    assert memory.get("project", "memory").content == "fixture fact"
    assert memory.search("project", "fixture")
    reopened = SQLiteMemoryAdapter(MemoryManager(BrainSQLiteStore(str(project / "test.db")), "project"))
    assert reopened.get("project", "memory").content == record.content
    for action in (lambda: memory.get("other", "memory"), lambda: memory.search("other", "fixture"),
                   lambda: memory.put(replace(record, project_id="other"))):
        with pytest.raises(ContractError, match="project_mismatch"):
            action()


def test_tool_adapter_has_no_generic_registry_shortcut_and_no_model_authority(project):
    clock = FakeClock()
    permissions = StrictPermissionAdapter("project", str(project), clock)
    tools = RegistryToolAdapter(permissions, clock)
    req = request(project_root=str(project))
    call = ToolCall("write_text_file", {"path": "proof.txt", "content": "no"})
    with patch("tools.strict_write._writer", side_effect=AssertionError("No authority")):
        assert tools.execute(call, req).error.code == "authorization_required"
    from tools.registry import names
    with patch("tools.registry.dispatch", side_effect=AssertionError("Unsafe fallback")):
        for name in set(names()) - {"write_text_file", "get_time", "get_system_info"}:
            assert tools.execute(ToolCall(name), req).error.code == "tool_not_authorized"
    assert not (project / "proof.txt").exists()
    assert tools.execute(ToolCall("get_time"), req).status == "completed"


@pytest.mark.skipif(os.name != "nt", reason="Native NTFS authorization adapter")
def test_strict_permission_adapter_requires_fresh_bound_consent(project):
    clock = FakeClock()
    confirm = Mock(return_value=False)
    permissions = StrictPermissionAdapter("project", str(project), clock, confirm=confirm)
    tools = RegistryToolAdapter(permissions, clock)
    req = request(project_root=str(project))
    call = ToolCall("write_text_file", {"path": "proof.txt", "content": "exact"})
    assert tools.execute(call, req).error.code == "approval_denied"
    assert not (project / "proof.txt").exists()
    confirm.return_value = True
    assert tools.execute(call, req).status == "verified"
    assert (project / "proof.txt").read_bytes() == b"exact"
    assert confirm.call_args.args[1]["task"] == req.metadata.request_id
    wrong = replace(req, metadata=replace(req.metadata, project_id="other"))
    assert tools.execute(call, wrong).error.code == "project_mismatch"
    assert tools.execute(replace(call, arguments={"path": "../escaped.txt", "content": "no"}), req).error.code == "unsafe_target"
    req.cancellation.cancel()
    assert tools.execute(call, req).error.code == "cancelled"
    assert confirm.call_count == 2


@pytest.mark.skipif(os.name != "nt", reason="Native NTFS authorization adapter")
@pytest.mark.parametrize("revocation,code", [("deadline", "deadline_exceeded"), ("scope", "scope_changed"),
                                              ("cancel", "cancelled")])
def test_permission_revocation_during_prompt_never_writes(project, revocation, code):
    clock = FakeClock()
    service = StrictPermissionAdapter("project", str(project), clock)
    req = request(project_root=str(project))
    def confirm(*_):
        if revocation == "deadline": clock.value = 121
        if revocation == "scope": service.root = str(project / "changed")
        if revocation == "cancel": req.cancellation.cancel()
        return True
    service.confirm = confirm
    result = RegistryToolAdapter(service, clock).execute(
        ToolCall("write_text_file", {"path": "proof.txt", "content": "no"}), req)
    assert result.error.code == code and not (project / "proof.txt").exists()


def test_legacy_agent_cannot_escape_read_only_tool_subset(project):
    from brain.agent import Agent

    clock = FakeClock()
    adapter = LegacyCoreAdapter(clock, FakeBudget(clock), factory=lambda _: Agent(tools=["write_text_file"]))
    assert isinstance(adapter, BrainCore)
    calls = [{"function": {"name": "write_text_file", "arguments": {
        "path": str(project / "proof.txt"), "content": "no"}}}]
    with patch("brain.agent.chat", side_effect=[{"tool_calls": calls}, {"content": "fixture reply"}]), \
            patch("brain.agent.dispatch_strict_write", side_effect=AssertionError("Unprotected write")), \
            patch("brain.agent.safety.confirm", side_effect=AssertionError("Model cannot grant consent")), \
            patch.object(config, "STRICT_WRITE_TEXT_FILE", True):
        response = adapter.submit(request("legacy"))
    assert response.text == "fixture reply" and response.verification == "unverified"
    assert not (project / "proof.txt").exists()
    adapter.close()
    assert adapter.submit(request("legacy")).error.code == "closed"


def test_legacy_backend_mismatch_and_late_cancel_never_publishes_output():
    from brain.agent import Agent

    clock = FakeClock()
    factory = Mock(side_effect=lambda _: Agent())
    adapter = LegacyCoreAdapter(clock, FakeBudget(clock), factory=factory)
    assert adapter.submit(request("t1")).error.code == "model_policy_denied"
    factory.assert_not_called()
    req = request("legacy")
    def chat(*args, **kwargs):
        adapter.cancel(req)
        return {"content": "late output"}
    with patch("brain.agent.chat", side_effect=chat):
        result = adapter.submit(req)
    assert result.status == "cancelled" and result.text == ""


def test_legacy_buffered_stream_is_explicitly_unverified():
    clock = FakeClock()
    adapter = LegacyCoreAdapter(clock, FakeBudget(clock))
    with patch("brain.agent.chat", return_value={"content": "fixture"}):
        events = list(adapter.stream(request("legacy")))
    assert [e.kind for e in events] == ["started", "completed"]
    assert events[-1].response.verification == "unverified"


def test_unified_host_adapter_and_old_session_share_the_existing_core(project):
    clock = FakeClock()
    core = ShaliniBrainCore("project", tool_only=True, store=BrainSQLiteStore(str(project / "test.db")))
    core.budget.monitor = FakeMonitor()
    with patch.object(config, "BRAIN_CORE_PROJECT_ID", "project"):
        host = CoreHost("tools", lambda: core)
    adapter = UnifiedCoreAdapter(host, clock, ExistingBudget(core.budget, clock))
    assert isinstance(adapter, BrainCore)
    try:
        req = request()
        response = adapter.submit(req)
        assert response.text == "42" and response.metadata == req.metadata
        assert UnifiedSession(host, "text").handle("6 * 7") == "42"
        req2 = replace(req, metadata=replace(req.metadata, request_id="second"))
        events = list(adapter.stream(req2))
        assert [e.kind for e in events] == ["started", "completed"]
        assert events[-1].response.text == "42"
        assert adapter.submit(replace(request(), selection=ModelSelection("qwen"))).error.code == "backend_mismatch"
    finally:
        adapter.close()


@pytest.mark.skipif(os.name != "nt", reason="Native NTFS compatibility")
def test_unified_contract_write_uses_existing_core_authorization(project):
    clock = FakeClock()
    core = ShaliniBrainCore("project", tool_only=True, store=BrainSQLiteStore(str(project / "test.db")))
    core.budget.monitor = FakeMonitor()
    with patch.object(config, "BRAIN_CORE_PROJECT_ID", "project"):
        host = CoreHost("tools", lambda: core)
    confirm = Mock(return_value=False)
    adapter = UnifiedCoreAdapter(host, clock, ExistingBudget(core.budget, clock), confirm=confirm)
    req = replace(request(project_root=str(project)), content='/write {"path":"proof.txt","content":"exact"}')
    try:
        with patch.multiple(config, STRICT_WRITE_TEXT_FILE=True, STRICT_WRITE_PROJECT_ROOT=str(project)):
            denied = adapter.submit(req)
            assert denied.error.code == "approval_denied" and not (project / "proof.txt").exists()
            confirm.return_value = True
            approved = adapter.submit(replace(req, metadata=replace(req.metadata, request_id="approved")))
        assert approved.verification == "verified" and approved.status == "completed"
        assert (project / "proof.txt").read_bytes() == b"exact"
    finally:
        adapter.close()


def test_unified_identity_checks_and_verified_effect_survives_late_cancellation():
    clock = FakeClock()
    req = request("t1")
    host = Mock(mode="t1", project_id="project")
    adapter = UnifiedCoreAdapter(host, clock, FakeBudget(clock))
    host.submit.return_value = {"task_status": "COMPLETED", "response": "external",
                              "execution_mode": "GGUF_NEURAL", "actual_backend": "llama_server"}
    assert adapter.submit(req).error.code == "model_policy_denied"
    req = request("tools"); host.mode = "tools"
    def committed(old):
        req.cancellation.cancel()
        return {"task_status": "COMPLETED", "verification_status": "VERIFIED", "response": "committed"}
    host.submit.side_effect = committed
    result = adapter.submit(req)
    assert result.status == "cancelled" and result.verification == "verified"
    assert "verified effect" in result.text


def test_unified_auto_is_explicit_and_context_identity_and_budget_are_enforced():
    clock, budget = FakeClock(), FakeBudget(FakeClock())
    host = Mock(mode="auto", project_id="project")
    adapter = UnifiedCoreAdapter(host, clock, budget)
    host.submit.return_value = {"task_status": "COMPLETED", "response": "fixture", "fallback_used": True,
                               "actual_backend": "llama_server", "execution_mode": "GGUF_NEURAL"}
    result = adapter.submit(request("auto"))
    assert result.status == "completed" and result.fallback_used and result.actual_backend == "llama_server"
    wrong = replace(request("auto"), limits=ContextLimits(256, 16))
    assert adapter.submit(wrong).error.code == "context_limit"
    host.submit.return_value = {"task_status": "COMPLETED", "request_id": "foreign"}
    assert adapter.submit(request("auto")).error.code == "request_mismatch"
    budget.failure = "resource_limit"
    host.submit.reset_mock()
    assert adapter.submit(request("auto")).error.code == "resource_limit"
    host.submit.assert_not_called()


def test_legacy_mode_cannot_enter_through_unified_adapter():
    clock = FakeClock()
    host = Mock(mode="legacy", project_id="project")
    result = UnifiedCoreAdapter(host, clock, FakeBudget(clock)).submit(request("legacy"))
    assert result.error.code == "backend_mismatch"
    host.submit.assert_not_called()


@pytest.mark.parametrize("old,code", [("BudgetExceededError", "resource_limit"),
                                      ("ContextBudgetError", "context_limit"),
                                      ("backend_startup_failed", "backend_unavailable")])
def test_unified_errors_normalize_old_failure_categories(old, code):
    clock = FakeClock()
    host = Mock(mode="tools", project_id="project")
    host.submit.return_value = {"task_status": "FAILED", "failure": old}
    result = UnifiedCoreAdapter(host, clock, FakeBudget(clock)).submit(request())
    assert result.error.code == code and not result.error.retryable


def test_unified_busy_cancel_targets_exact_active_request():
    clock = FakeClock()
    host = Mock(mode="tools", project_id="project")
    entered, release = Event(), Event()
    def submit(old):
        entered.set()
        assert release.wait(3)
        return {"task_status": "CANCELLED"}
    host.submit.side_effect = submit
    adapter = UnifiedCoreAdapter(host, clock, FakeBudget(clock))
    req, results = request(), []
    worker = Thread(target=lambda: results.append(adapter.submit(req)))
    worker.start()
    try:
        assert entered.wait(3)
        assert adapter.submit(request()).error.code == "busy"
        foreign = replace(req, cancellation=CancellationToken())
        adapter.cancel(foreign)
        host.cancel.assert_not_called()
        assert not req.cancellation.cancelled
        adapter.cancel(req)
        host.cancel.assert_called_once()
    finally:
        release.set(); worker.join(3)
    assert not worker.is_alive() and results[0].status == "cancelled"
