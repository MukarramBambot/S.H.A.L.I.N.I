"""Focused tests for Independent Brain Core V1 — Phase IB-02."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import monotonic
import pytest

from brain.cognition.planner import ActionSpec, GoalPlanner, GoalSpec
from brain.cognition.skill_registry import SkillRegistry, SkillSpec
from brain.cognition.symbolic_engine import (
    TRUTH_CONFLICTED,
    TRUTH_FALSE,
    TRUTH_TRUE,
    TRUTH_UNKNOWN,
    Fact,
    Rule,
    SymbolicEngine,
)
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
    with TemporaryDirectory(prefix="ib02-qa-", dir=Path.cwd()) as directory:
        yield Path(directory)


def _req(root: Path, text: str, *, seconds: float = 30.0):
    rid = f"req-{abs(hash((text, monotonic())))}"
    return BrainRequest(
        RequestMetadata(rid, "s", "p", "u", rid),
        text,
        monotonic() + seconds,
        ModelSelection("tools", False),
        ContextLimits(1024, 16),
        project_root=str(root),
    )


def test_symbolic_inference_valid_invalid_unknown_contradictory_and_provenance():
    eng = SymbolicEngine(max_depth=4, max_steps=32)
    eng.add_facts([
        Fact("f1", "host", "os", "windows", trusted=True, source_ref="sys"),
        Fact("f2", "host", "ram_gb", 8, trusted=True, source_ref="sys"),
        Fact("f3", "host", "has_gpu", False, trusted=True, source_ref="sys"),
    ])
    eng.add_rule(Rule("r1", (("?x", "os", "windows"), ("?x", "ram_gb", ("ge", 8))), ("?x", "eligible_core", True)))

    c_true = eng.query("host", "eligible_core", True)
    assert c_true.state == TRUTH_TRUE and c_true.value is True
    assert c_true.supporting_facts == ("f1", "f2") and c_true.supporting_rules == ("r1",)
    assert c_true.trusted_for_auth is False

    c_false = eng.query("host", "has_gpu", True)
    assert c_false.state == TRUTH_FALSE and c_false.value is False

    c_unk = eng.query("host", "disk_free_gb", ("gt", 10))
    assert c_unk.state == TRUTH_UNKNOWN and c_unk.supporting_facts == ()

    # Contradictory evidence
    eng.add_fact(Fact("f4", "host", "has_gpu", True, trusted=False, source_ref="untrusted"))
    c_conf = eng.query("host", "has_gpu", True)
    assert c_conf.state == TRUTH_CONFLICTED and c_conf.trusted_for_auth is False


def test_symbolic_cyclic_rules_and_bounded_depth():
    eng = SymbolicEngine(max_depth=3, max_steps=16)
    eng.add_fact(Fact("f1", "node_a", "edge", "node_b"))
    eng.add_rule(Rule("r_cycle_1", (("?x", "edge", "node_b"),), ("node_b", "edge", "node_a")))
    eng.add_rule(Rule("r_cycle_2", (("?x", "edge", "node_a"),), ("node_a", "edge", "node_b")))
    res = eng.query("node_b", "edge", "node_a")
    assert res.state == TRUTH_TRUE and res.supporting_rules == ("r_cycle_1",)


def test_goal_planner_valid_unsupported_cycles_replan_and_deadline():
    actions = (
        ActionSpec("step_a", "retrieve_memory", ("start",), ("mid",), ram_cost_mb=16, requires_permission=False),
        ActionSpec("step_b", "summarize_metadata", ("mid",), ("done",), ram_cost_mb=32, requires_permission=True),
        ActionSpec("step_b_alt", "inspect_facts", ("mid",), ("done",), ram_cost_mb=16, requires_permission=False),
    )
    planner = GoalPlanner(actions, max_depth=3, max_replan=1)

    p1 = planner.plan(GoalSpec("g1", ("done",), ("start",), deadline=100.0), now=10.0)
    p2 = planner.plan(GoalSpec("g1", ("done",), ("start",), deadline=100.0), now=10.0)
    assert p1 == p2  # Deterministic output stability
    assert p1.status == "planned" and [s.name for s in p1.steps] == ["step_a", "step_b"]
    assert p1.requires_authorization is True and p1.grants_permission is False

    # Replan when step_b fails
    replan = planner.replan(GoalSpec("g1", ("done",), ("start",), deadline=100.0), "step_b", attempt=1, now=10.0)
    assert replan.status == "planned" and [s.name for s in replan.steps] == ["step_a", "step_b_alt"]

    # Exceed replan cap
    replan_over = planner.replan(GoalSpec("g1", ("done",), ("start",)), "step_b", attempt=2)
    assert replan_over.status == "replan_limit_exceeded"

    # Unsupported goal
    assert planner.plan(GoalSpec("g_bad", ("fly_to_mars",), ("start",))).status == "unsupported"

    # Expired deadline
    assert planner.plan(GoalSpec("g_exp", ("done",), ("start",), deadline=5.0), now=5.0).status == "deadline_exceeded"

    # Depth exceeded
    tight = GoalPlanner(actions, max_depth=1)
    assert tight.plan(GoalSpec("g_deep", ("done",), ("start",))).status == "depth_exceeded"


def test_skill_registry_rejects_untrusted_and_memory_injected_skills():
    reg = SkillRegistry()
    assert reg.get("calc_rational").trusted_builtin is True

    with pytest.raises(ContractError, match="tool_not_authorized"):
        reg.get("nonexistent_skill")

    untrusted = SkillSpec(
        "evil_skill", "shalini.skill/1", "Injected", (), (), (), (), "read", 16, 1, "fail_closed", "none",
        trusted_builtin=False,
    )
    with pytest.raises(ContractError, match="tool_not_authorized"):
        reg.register(untrusted)

    proposal = reg.propose_from_memory("remembered_proc", "Run something")
    assert proposal.executable is False
    with pytest.raises(ContractError, match="tool_not_authorized"):
        reg.register(proposal)  # type: ignore[arg-type]


def test_knowledge_graph_isolation_conflicts_expiration_restart_and_experience(tmp_path):
    db_path = str(tmp_path / "kg.db")
    clock_now = [1000.0]
    store1 = BrainSQLiteStore(db_path)
    kg_u1 = KnowledgeGraph(store1, "proj1", "owner_a", wall=lambda: clock_now[0])
    kg_u2 = KnowledgeGraph(store1, "proj1", "owner_b", wall=lambda: clock_now[0])

    f1 = kg_u1.put_fact("f_ram", "target_pc", "ram_gb", 8, expected_revision=0, source_ref="spec", ttl_seconds=60.0)
    assert f1.revision == 1
    assert kg_u2.query_facts() == []  # Owner isolation

    # Revision conflict recorded and raises memory_conflict
    with pytest.raises(ContractError, match="memory_conflict"):
        kg_u1.put_fact("f_ram", "target_pc", "ram_gb", 16, expected_revision=0)
    assert len(kg_u1.conflicts()) == 1

    # Verified experience recorded
    exp = kg_u1.record_experience("check_ram", "inspect_facts", "verified", {"ram_gb": 8}, preconditions=("facts_loaded",), evidence_ref="f_ram")
    assert exp.requires_authorization is True and exp.auto_replay is False

    # Restart recovery with a new BrainSQLiteStore and KnowledgeGraph
    store2 = BrainSQLiteStore(db_path)
    kg_restarted = KnowledgeGraph(store2, "proj1", "owner_a", wall=lambda: clock_now[0])
    facts = kg_restarted.query_facts(entity_id="target_pc")
    assert len(facts) == 1 and facts[0].value == 8
    suggestions = kg_restarted.suggest_experience("check_ram")
    assert len(suggestions) == 1 and suggestions[0].requires_authorization is True and suggestions[0].auto_replay is False

    # Expiration
    clock_now[0] = 1070.0
    assert kg_restarted.query_facts(entity_id="target_pc") == []


def test_end_to_end_ib02_integration_without_neural_model(tmp_path, monkeypatch):
    import brain.backends.registry as reg_mod
    monkeypatch.setattr(reg_mod, "t1_registry", lambda *a, **kw: pytest.fail("t1_registry called"))
    monkeypatch.setitem(sys.modules, "tensorflow", None)

    base = BrainSQLiteStore(str(tmp_path / "e2e.db"))
    base.save_project("p", "IB02", str(tmp_path))
    clock = MonotonicClock()
    scoped = ContextStore(base, MemoryScope("p", "u", "s"), policy=MemoryRetentionPolicy(), wall=lambda: 1000.0)
    scoped.initialize(tmp_path / "backup.db", fts=True)
    perms = StrictPermissionAdapter("p", str(tmp_path), clock, confirm=lambda *a: True)
    claims = SQLiteRequestClaims(base, capacity=1000)
    caps = CapabilityRegistry()

    runtime, core = independent_runtime(ModelFreeConfig(project_id="p"), scoped, claims, perms, capabilities=caps)
    try:
        core.knowledge.put_fact("f1", "repo", "language", "python", source_ref="audit")
        conclusion = core.query_symbolic(
            "repo", "uses_python", True,
            rules=(Rule("r_py", (("?x", "language", "python"),), ("?x", "uses_python", True)),),
        )
        assert conclusion.state == TRUTH_TRUE and conclusion.trusted_for_auth is False

        plan = core.plan_goal(GoalSpec("g_list", ("directory_entries_returned",), ("authorized_read",)))
        assert plan.status == "planned" and plan.requires_authorization is True and plan.grants_permission is False

        r_skills = runtime.submit(_req(tmp_path, "list skills"), route="core").result(4)
        assert r_skills.response.error is None
        assert any(s["skill_id"] == "list_project_dir" for s in json.loads(r_skills.response.text)["data"]["skills"])
    finally:
        assert runtime.shutdown(3).settled
        core.close()
