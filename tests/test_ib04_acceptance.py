"""Final Phase IB-04 acceptance tests for Independent Brain Core V1."""
import json
from pathlib import Path
import socket
import sys
from tempfile import TemporaryDirectory
from time import monotonic
from types import SimpleNamespace
import pytest

from brain.application import CoreHost
from brain.contracts import BrainRequest, ContextLimits, ModelSelection, RequestMetadata
from brain.contracts.adapters import MonotonicClock, StrictPermissionAdapter
from brain.contracts.independent import (
    ModelFreeConfig,
    OptionalNeuralStatus,
    classify_neural_status,
)
from brain.contracts.lifecycle import SQLiteRequestClaims
from brain.contracts.memory import MemoryRetentionPolicy, MemoryScope
from brain.contracts.model_backend import BackendHealth, HealthState
from brain.independent_core import independent_runtime
from brain.knowledge.context_store import ContextStore
from brain.knowledge.knowledge_graph import KnowledgeGraph
from brain.knowledge.sqlite_store import BrainSQLiteStore
from tools.capabilities import CapabilityRegistry


@pytest.fixture
def tmp_path():
    with TemporaryDirectory(prefix="ib04-qa-", dir=Path.cwd()) as directory:
        yield Path(directory)


def _req(root: Path, text: str):
    rid = f"req-{abs(hash((text, monotonic())))}"
    return BrainRequest(
        RequestMetadata(rid, "s", "p", "u", rid),
        text,
        monotonic() + 30.0,
        ModelSelection("tools", False),
        ContextLimits(1024, 16),
        project_root=str(root),
    )


def test_full_natural_project_workflow_offline_without_neural_model(tmp_path, monkeypatch):
    import brain.backends.registry as reg_mod
    monkeypatch.setattr(reg_mod, "t1_registry", lambda *a, **kw: pytest.fail("t1_registry called"))
    monkeypatch.setitem(sys.modules, "tensorflow", None)
    monkeypatch.setitem(sys.modules, "brain.inference.llama_backend", None)
    monkeypatch.setattr(socket, "create_connection", lambda *a, **kw: pytest.fail("network accessed"))

    (tmp_path / "app.py").write_text(
        "class Service:\n    def handle(self):\n        return True\n\ndef main():\n    return Service().handle()\n",
        encoding="utf-8",
    )

    db_path = str(tmp_path / "ib04.db")
    base = BrainSQLiteStore(db_path)
    base.save_project("p", "IB04", str(tmp_path))
    clock = MonotonicClock()
    scoped = ContextStore(base, MemoryScope("p", "u", "s"), policy=MemoryRetentionPolicy(), wall=lambda: 1000.0)
    scoped.initialize(tmp_path / "bak.db", fts=True)
    perms = StrictPermissionAdapter("p", str(tmp_path), clock, confirm=lambda *a: True)
    claims = SQLiteRequestClaims(base, capacity=1000)
    runtime, core = independent_runtime(ModelFreeConfig(project_id="p"), scoped, claims, perms, capabilities=CapabilityRegistry())
    try:
        assert core.model.neural_status() == OptionalNeuralStatus.NO_MODEL_CONFIGURED
        prompt = "Inspect my Python project, identify its functions and classes, save the findings and summarize them."
        res = runtime.submit(_req(tmp_path, prompt), route="core").result(6)
        assert res.response.error is None and res.response.verification == "verified"
        data = json.loads(res.response.text)["data"]
        assert data["plan"]["grants_permission"] is False
        assert data["summary"]["function_count"] == 1 and data["summary"]["class_count"] == 1
        assert data["saved_summary"]["effect"] == "verified"
        assert (tmp_path / "summary.json").is_file()
    finally:
        assert runtime.shutdown(3).settled
        core.close()

    # Negative check: missing authorization denies writes
    base2 = BrainSQLiteStore(str(tmp_path / "ib04_neg.db"))
    base2.save_project("p", "IB04", str(tmp_path))
    scoped2 = ContextStore(base2, MemoryScope("p", "u", "s"), policy=MemoryRetentionPolicy(), wall=lambda: 1000.0)
    scoped2.initialize(tmp_path / "bak2.db", fts=True)
    perms2 = StrictPermissionAdapter("p", str(tmp_path), clock, confirm=None)
    rt2, core2 = independent_runtime(ModelFreeConfig(project_id="p"), scoped2, SQLiteRequestClaims(base2), perms2, capabilities=CapabilityRegistry())
    try:
        (tmp_path / "summary.json").unlink()
        neg = rt2.submit(_req(tmp_path, "Inspect my Python project, identify its functions and classes, save the findings and summarize them."), route="core").result(4)
        assert neg.response.error.code == "authorization_required"
        assert not (tmp_path / "summary.json").exists()
    finally:
        assert rt2.shutdown(3).settled
        core2.close()


def test_optional_neural_status_distinction_and_core_host_independent_mode(tmp_path, monkeypatch):
    assert classify_neural_status() == OptionalNeuralStatus.NO_MODEL_CONFIGURED
    assert classify_neural_status(available=True) == OptionalNeuralStatus.MODEL_AVAILABLE
    assert classify_neural_status(cancelled=True) == OptionalNeuralStatus.MODEL_CANCELLED
    assert classify_neural_status(resource_denied=True) == OptionalNeuralStatus.RESOURCE_DENIED

    def mgr(state, *, err=None, res=True):
        return SimpleNamespace(health=lambda: BackendHealth(state=state, last_error=err, resources_available=res))

    assert classify_neural_status(mgr(HealthState.INITIALIZING)) == OptionalNeuralStatus.MODEL_LOADING
    assert classify_neural_status(mgr(HealthState.READY)) == OptionalNeuralStatus.MODEL_READY
    assert classify_neural_status(mgr(HealthState.STOPPED)) == OptionalNeuralStatus.MODEL_UNAVAILABLE
    assert classify_neural_status(mgr(HealthState.UNSETTLED, err="load_failed")) == OptionalNeuralStatus.MODEL_FAILED
    assert classify_neural_status(mgr(HealthState.READY, res=False)) == OptionalNeuralStatus.RESOURCE_DENIED

    # The compatibility host still builds the tool-only Core. Keep this real
    # construction isolated from the user's default memory database.
    monkeypatch.setattr('brain.core.BrainSQLiteStore',
                        lambda: BrainSQLiteStore(str(tmp_path / 'host.db')))
    host = CoreHost(mode="independent")
    core = host._build()
    try:
        assert core.tool_only is True and core.requested_backend == "tools"
    finally:
        host.close()
