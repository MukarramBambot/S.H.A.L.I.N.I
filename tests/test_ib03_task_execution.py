"""Focused tests for Independent Brain Core V1 — Phase IB-03."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import monotonic
import pytest

from brain.coding.project_inspector import BoundedASTCache, analyze_python_source
from brain.contracts import BrainRequest, ContextLimits, ContractError, ModelSelection, RequestMetadata
from brain.contracts.adapters import MonotonicClock, StrictPermissionAdapter
from brain.contracts.independent import ModelFreeConfig
from brain.contracts.lifecycle import SQLiteRequestClaims
from brain.contracts.memory import MemoryRetentionPolicy, MemoryScope
from brain.independent_core import independent_runtime
from brain.knowledge.context_store import ContextStore
from brain.knowledge.knowledge_graph import KnowledgeGraph
from brain.knowledge.sqlite_store import BrainSQLiteStore
from tools.capabilities import CapabilityRegistry


@pytest.fixture
def tmp_path():
    with TemporaryDirectory(prefix="ib03-qa-", dir=Path.cwd()) as directory:
        yield Path(directory)


def _req(root: Path, text: str, *, rid: str | None = None, seconds: float = 30.0):
    req_id = rid or f"req-{abs(hash((text, monotonic())))}"
    return BrainRequest(
        RequestMetadata(req_id, "s", "p", "u", req_id),
        text,
        monotonic() + seconds,
        ModelSelection("tools", False),
        ContextLimits(1024, 16),
        project_root=str(root),
    )


def test_end_to_end_inspect_project_saves_findings_and_summary(tmp_path, monkeypatch):
    import brain.backends.registry as reg_mod
    monkeypatch.setattr(reg_mod, "t1_registry", lambda *a, **kw: pytest.fail("t1_registry called"))
    monkeypatch.setitem(sys.modules, "tensorflow", None)

    (tmp_path / "alpha.py").write_text(
        "import os\nimport os\nimport beta\n\nclass Engine:\n    def run(self):\n        return 1\n\ndef helper(x):\n    return x\n\nif __name__ == '__main__':\n    helper(1)\n",
        encoding="utf-8",
    )
    (tmp_path / "beta.py").write_text("import alpha\n\ndef ping():\n    return 'ok'\n", encoding="utf-8")

    db_path = str(tmp_path / "ib03.db")
    base = BrainSQLiteStore(db_path)
    base.save_project("p", "IB03", str(tmp_path))
    clock = MonotonicClock()
    scoped = ContextStore(base, MemoryScope("p", "u", "s"), policy=MemoryRetentionPolicy(), wall=lambda: 1000.0)
    scoped.initialize(tmp_path / "backup.db", fts=True)
    perms = StrictPermissionAdapter("p", str(tmp_path), clock, confirm=lambda *a: True)
    claims = SQLiteRequestClaims(base, capacity=1000)
    runtime, core = independent_runtime(ModelFreeConfig(project_id="p"), scoped, claims, perms, capabilities=CapabilityRegistry())
    try:
        res = runtime.submit(_req(tmp_path, "inspect project ."), route="core").result(6)
        assert res.response.error is None and res.response.verification == "verified"
        body = json.loads(res.response.text)
        summary = body["data"]["summary"]
        assert summary["module_count"] == 2
        assert summary["function_count"] == 2
        assert summary["class_count"] == 1
        assert summary["entry_points"] == ["alpha.py"]
        assert summary["duplicate_import_files"] == ["alpha.py"]
        assert summary["dependency_cycles"] == [["alpha", "beta", "alpha"]]

        # Save summary via trusted strict writer through full RequestCoordinator admission
        res2 = runtime.submit(_req(tmp_path, "inspect project . save summary.json"), route="core").result(6)
        assert res2.response.error is None
        out2 = json.loads(res2.response.text)["data"]
        assert out2["saved_summary"]["effect"] == "verified"
        assert (tmp_path / "summary.json").is_file()

        # Replay same request ID rejected
        with pytest.raises(ContractError, match="duplicate_request"):
            runtime.submit(BrainRequest(
                res.response.metadata, "inspect project .", monotonic() + 30,
                ModelSelection("tools", False), ContextLimits(1024, 16), project_root=str(tmp_path),
            ), route="core")
    finally:
        assert runtime.shutdown(3).settled
        core.close()

    # Restart recovery of persisted inspection fact
    kg2 = KnowledgeGraph(BrainSQLiteStore(db_path), "p", "u")
    facts = kg2.query_facts(entity_id="project:p", relation="inspection_summary")
    assert len(facts) == 1 and facts[0].value["module_count"] == 2


def test_syntax_error_and_bounded_ast_cache():
    cache = BoundedASTCache(max_entries=2)
    bad = analyze_python_source("broken.py", "def oops(:\n", "h1", cache=cache)
    assert bad["syntax_error"] is not None and bad["syntax_error"]["line"] == 1
    assert analyze_python_source("broken.py", "def oops(:\n", "h1", cache=cache) is bad  # Cache hit

    analyze_python_source("b.py", "x = 1\n", "h2", cache=cache)
    analyze_python_source("c.py", "y = 2\n", "h3", cache=cache)
    assert len(cache) == 2  # Bounded LRU eviction


def test_security_gates_traversal_large_file_cancel_and_resource_refusal(tmp_path, monkeypatch):
    base = BrainSQLiteStore(str(tmp_path / "sec.db"))
    base.save_project("p", "IB03", str(tmp_path))
    clock = MonotonicClock()
    scoped = ContextStore(base, MemoryScope("p", "u", "s"), policy=MemoryRetentionPolicy(), wall=lambda: 1000.0)
    scoped.initialize(tmp_path / "b.db", fts=True)
    perms = StrictPermissionAdapter("p", str(tmp_path), clock, confirm=None)
    claims = SQLiteRequestClaims(base, capacity=1000)
    runtime, core = independent_runtime(ModelFreeConfig(project_id="p"), scoped, claims, perms, capabilities=CapabilityRegistry())
    try:
        # Missing consent -> authorization_required
        (tmp_path / "a.py").write_text("x = 1\n", encoding="utf-8")
        assert runtime.submit(_req(tmp_path, "inspect project ."), route="core").result(4).response.error.code == "authorization_required"

        # Directory traversal rejected
        perms.confirm = lambda *a: True
        assert runtime.submit(_req(tmp_path, "inspect project ../outside"), route="core").result(4).response.error.code == "unsafe_target"

        # Large file (>4096 bytes) rejected with output_limit
        (tmp_path / "huge.py").write_text("x = 1\n" * 1000, encoding="utf-8")
        assert runtime.submit(_req(tmp_path, "inspect project ."), route="core").result(4).response.error.code == "output_limit"
        (tmp_path / "huge.py").unlink()

        # Resource exhaustion refused
        monkeypatch.setattr(core.model.governor.monitor, "snapshot", lambda: {"available": True, "process_ram_mb": 100, "system_available_ram_mb": 32})
        assert runtime.submit(_req(tmp_path, "inspect project ."), route="core").result(4).response.error.code == "resource_limit"

        # Cancellation
        rq = _req(tmp_path, "inspect project .")
        rq.cancellation.cancel()
        with pytest.raises(ContractError, match="cancelled"):
            runtime.submit(rq, route="core")
    finally:
        assert runtime.shutdown(3).settled
        core.close()
