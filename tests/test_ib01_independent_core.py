"""Focused tests for Independent Brain Core V1 — Phase IB-01."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import monotonic
import pytest

from brain.cognition.intent import COMMAND_CONTRACT_VERSION, CommandRegistry, IntentClassifier
from brain.contracts import BrainRequest, ContextLimits, ContractError, ModelSelection, RequestMetadata
from brain.contracts.adapters import MonotonicClock, StrictPermissionAdapter
from brain.contracts.independent import CoreResourceAdapter, ModelFreeConfig
from brain.contracts.lifecycle import SQLiteRequestClaims
from brain.contracts.memory import MemoryRetentionPolicy, MemoryScope
from brain.independent_core import IndependentCore, independent_runtime
from brain.knowledge.context_store import ContextStore
from brain.knowledge.sqlite_store import BrainSQLiteStore
from brain.resources.budget import BudgetExceededError, ResourceBudget
from brain.resources.profiles import get_profile
from tools.capabilities import CapabilityRegistry


def _req(root: Path, text: str, *, seconds: float = 30.0, user: str = "u", project: str = "p", session: str = "s"):
    rid = f"req-{abs(hash((text, monotonic())))}"
    return BrainRequest(
        RequestMetadata(rid, session, project, user, rid),
        text,
        monotonic() + seconds,
        ModelSelection("tools", False),
        ContextLimits(1024, 16),
        project_root=str(root),
    )


@pytest.fixture
def tmp_path():
    with TemporaryDirectory(prefix="ib01-qa-", dir=Path.cwd()) as directory:
        yield Path(directory)


@pytest.fixture
def ib_world(tmp_path):
    items = []

    def create(*, confirm=None, capabilities=None, profile_name="CORE-ONLY", governor=None):
        db = tmp_path / f"ib_{len(items)}.db"
        base = BrainSQLiteStore(str(db))
        base.save_project("p", "IB01", str(tmp_path))
        clock = MonotonicClock()
        scoped = ContextStore(base, MemoryScope("p", "u", "s"), policy=MemoryRetentionPolicy(), wall=lambda: 1000000.0)
        scoped.initialize(tmp_path / f"backup_{len(items)}.db", fts=True)
        perms = StrictPermissionAdapter("p", str(tmp_path), clock, confirm=confirm)
        claims = SQLiteRequestClaims(base, capacity=1000)
        cfg = ModelFreeConfig(project_id="p", profile_name=profile_name)
        runtime, core = independent_runtime(cfg, scoped, claims, perms, governor=governor, capabilities=capabilities)
        items.append((runtime, core))
        return tmp_path, base, scoped, runtime, core, perms

    yield create
    for runtime, core in reversed(items):
        assert runtime.shutdown(3).settled
        core.close()


def test_model_free_cold_start_without_checkpoints_or_neural_backends(ib_world, monkeypatch):
    # Ensure TensorFlow, llama.cpp, and t1_registry are never invoked.
    import brain.backends.registry as reg_mod
    monkeypatch.setattr(reg_mod, "t1_registry", lambda *a, **kw: pytest.fail("t1_registry called"))
    monkeypatch.setitem(sys.modules, "tensorflow", None)
    monkeypatch.setitem(sys.modules, "brain.inference.llama_backend", None)

    make = ib_world
    root, _, _, runtime, core, _ = make()
    assert type(core) is IndependentCore
    assert type(core.model) is CoreResourceAdapter
    assert not core.model.governor.lease.held

    res = runtime.submit(_req(root, "what can you do"), route="core").result(4)
    assert res.response.error is None
    assert res.response.verification == "verified"
    body = json.loads(res.response.text)
    assert body["mode"] == "model_free" and body["intent"] == "help"
    assert any(c["name"] == "calculate" for c in body["data"]["commands"])


def test_invalid_model_free_config_and_adapter_fail_clearly(tmp_path):
    with pytest.raises(ContractError, match="invalid_backend_config"):
        ModelFreeConfig(project_id="")
    with pytest.raises(ContractError, match="invalid_backend_config"):
        ModelFreeConfig(pending_requests=0)
    with pytest.raises(ContractError, match="invalid_backend_config"):
        ModelFreeConfig(context_tokens=64)

    base = BrainSQLiteStore(str(tmp_path / "bad.db"))
    base.save_project("p", "IB01", str(tmp_path))
    clock = MonotonicClock()
    scoped = ContextStore(base, MemoryScope("p", "u", "s"), policy=MemoryRetentionPolicy(), wall=lambda: 1000000.0)
    scoped.initialize(tmp_path / "b2.db", fts=True)
    perms = StrictPermissionAdapter("p", str(tmp_path), clock)
    with pytest.raises(ContractError, match="invalid_backend_config"):
        IndependentCore(scoped, object(), perms)
    scoped.close()


def test_core_only_resource_admission_no_lease_and_low_memory_refusal(ib_world, monkeypatch):
    make = ib_world
    gov = ResourceBudget(get_profile("CORE-ONLY"))
    assert gov.profile.enable_gpu is False and gov.profile.max_generation_tokens == 0
    root, _, _, runtime, core, _ = make(governor=gov)
    assert not gov.lease.held

    # GPU profile is refused for model-free core admission.
    gpu_gov = ResourceBudget(get_profile("PERFORMANCE"))
    with pytest.raises(BudgetExceededError):
        gpu_gov.admit_core()

    # Low available RAM refuses model-free request without weakening ResourceBudget.
    monkeypatch.setattr(gov.monitor, "snapshot", lambda: {"available": True, "process_ram_mb": 100, "system_available_ram_mb": 64})
    res = runtime.submit(_req(root, "calculate 2 + 2"), route="core").result(4)
    assert res.response.error is not None and res.response.error.code == "resource_limit"
    assert not gov.lease.held


def test_command_grammar_normalization_aliases_ambiguity_and_unsupported():
    reg = CommandRegistry()
    assert IntentClassifier.classify("def foo(): pass")["primary_intent"] == "coding"

    p1 = reg.parse("   calc   15 / 3  ")
    assert p1.version == COMMAND_CONTRACT_VERSION and p1.status == "matched"
    assert p1.intent == "calculate" and p1.arguments == {"expression": "15 / 3"}

    p2 = reg.parse("2.5 * 4")
    assert p2.status == "matched" and p2.intent == "calculate" and p2.arguments == {"expression": "2.5 * 4"}

    p_amb = reg.parse("info")
    assert p_amb.status == "ambiguous" and "project_metadata" in p_amb.candidates

    p_miss = reg.parse("file metadata")
    assert p_miss.status == "missing_arguments" and p_miss.missing == ("path",)

    p_unsup = reg.parse("write me a poem about stars")
    assert p_unsup.status == "unsupported"


def test_deterministic_commands_calculator_metadata_and_unsupported(ib_world):
    make = ib_world
    root, _, _, runtime, _, _ = make()

    # Calculator
    r_calc = runtime.submit(_req(root, "compute 12 * 3"), route="core").result(4)
    assert r_calc.response.error is None and r_calc.response.verification == "verified"
    assert json.loads(r_calc.response.text)["data"]["value"] == "36"

    # Project metadata
    r_proj = runtime.submit(_req(root, "project status"), route="core").result(4)
    assert r_proj.response.error is None
    pdata = json.loads(r_proj.response.text)["data"]
    assert pdata["project_id"] == "p" and pdata["mode"] == "model_free" and pdata["profile"] == "CORE-ONLY"

    # Unsupported fails safely without model fallback
    r_bad = runtime.submit(_req(root, "tell me a joke"), route="core").result(4)
    assert r_bad.response.status == "failed" and r_bad.response.error.code == "invalid_request"
    assert json.loads(r_bad.response.text)["status"] == "unsupported"


def test_phase05_reasoning_and_memory_lookup_without_model(ib_world):
    make = ib_world
    root, _, _, runtime, _, _ = make(confirm=lambda *a: True)

    # /memory create + search via natural command
    mem_req = _req(root, "/memory " + json.dumps({"action": "create", "id": "fact1", "content": "python 3.14 target", "days": 7}))
    assert runtime.submit(mem_req, route="core").result(4).response.error is None

    r_lookup = runtime.submit(_req(root, "recall python"), route="core").result(4)
    assert r_lookup.response.error is None and r_lookup.response.verification == "unverified"
    matches = json.loads(r_lookup.response.text)["data"]["matches"]
    assert len(matches) == 1 and matches[0]["record"]["record_id"] == "fact1"

    # /reason calculation DAG without any model
    reason_req = _req(root, "/reason " + json.dumps({"version": "shalini.reasoning/1", "steps": [{"op": "calculate", "expression": "7 + 8"}]}))
    r_reason = runtime.submit(reason_req, route="core").result(4)
    assert r_reason.response.error is None and r_reason.response.verification == "verified"
    assert json.loads(r_reason.response.text)["results"][0]["value"] == "15"


def test_authorization_enforced_for_file_and_dir_commands(ib_world):
    make = ib_world
    (root_only, _, _, rt_no_caps, _, _) = make()
    (root_only / "doc.txt").write_text("hi", encoding="utf-8")

    # Without CapabilityRegistry -> tool_not_authorized
    r1 = rt_no_caps.submit(_req(root_only, "stat doc.txt"), route="core").result(4)
    assert r1.response.error.code == "tool_not_authorized"

    # With CapabilityRegistry but no confirm -> authorization_required (discovery != authorization)
    prompts = []
    caps = CapabilityRegistry()
    root2, _, _, rt_caps, _, perms = make(capabilities=caps)
    (root2 / "doc.txt").write_text("hi", encoding="utf-8")
    r_help = rt_caps.submit(_req(root2, "help"), route="core").result(4)
    assert any(c["name"] == "file_metadata" for c in json.loads(r_help.response.text)["data"]["capabilities"])
    r2 = rt_caps.submit(_req(root2, "stat doc.txt"), route="core").result(4)
    assert r2.response.error.code == "authorization_required"

    # With trusted confirm -> succeeds
    perms.confirm = lambda *a: (prompts.append(a), True)[1]
    r3 = rt_caps.submit(_req(root2, "ls ."), route="core").result(4)
    assert r3.response.error is None and len(prompts) == 1


def test_cancellation_and_deadline_preserved(ib_world):
    make = ib_world
    root, _, _, runtime, _, _ = make()

    expired = _req(root, "calculate 1 + 1", seconds=-1.0)
    with pytest.raises(ContractError, match="deadline_exceeded"):
        runtime.submit(expired, route="core")

    cancelled = _req(root, "calculate 1 + 1")
    cancelled.cancellation.cancel()
    with pytest.raises(ContractError, match="cancelled"):
        runtime.submit(cancelled, route="core")
