"""Model-free task executor connecting Planner, SkillRegistry, CapabilityRegistry, and KnowledgeGraph."""
import json
from typing import Any, Dict, Optional

from brain.coding.project_inspector import BoundedASTCache, inspect_project_via_capabilities
from brain.cognition.planner import ActionSpec, GoalPlanner, GoalSpec
from brain.contracts.api import ContractError


class IndependentTaskExecutor:
    """Executes bounded, reviewed workflows without any neural model."""

    def __init__(self, *, cache_capacity: int = 32):
        self.ast_cache = BoundedASTCache(max_entries=cache_capacity)

    def execute_inspect_and_save(
        self,
        core,
        request,
        rel_dir: str = ".",
        *,
        save_summary_path: Optional[str] = None,
    ) -> Dict[str, Any]:
        registry = getattr(core, "capabilities", None)
        if registry is None:
            raise ContractError("tool_not_authorized")

        # Validate reviewed skills exist in SkillRegistry
        core.skills.get("list_project_dir")
        core.skills.get("find_python_symbols")

        # Build bounded GoalPlan (never grants permission)
        actions = [
            ActionSpec("list_dir", "list_project_dir", ("authorized_read",), ("dir_listed",), 32, True, "read"),
            ActionSpec("inspect_ast", "find_python_symbols", ("dir_listed",), ("symbols_extracted",), 32, True, "read"),
        ]
        target_conds = ["symbols_extracted"]
        if save_summary_path is not None:
            actions.append(
                ActionSpec("save_summary", "find_python_symbols", ("symbols_extracted",), ("summary_saved",), 32, True, "write")
            )
            target_conds.append("summary_saved")

        plan = GoalPlanner(tuple(actions), max_depth=4).plan(
            GoalSpec("inspect_project", tuple(target_conds), ("authorized_read",), deadline=request.deadline)
        )
        if plan.status != "planned":
            raise ContractError("deadline_exceeded" if plan.status == "deadline_exceeded" else "invalid_request")

        # Execute bounded static inspection through CapabilityRegistry
        inspection = inspect_project_via_capabilities(core, request, rel_dir, cache=self.ast_cache)

        # Persist verified findings in scoped KnowledgeGraph
        fact_id = f"project_inspection:{rel_dir}"
        existing = core.knowledge.query_facts(entity_id=f"project:{core.store.scope.project}", relation="inspection_summary")
        expected_rev = existing[0].revision if existing and existing[0].fact_id == fact_id else 0
        fact = core.knowledge.put_fact(
            fact_id,
            f"project:{core.store.scope.project}",
            "inspection_summary",
            inspection["summary"],
            verification_status="verified",
            expected_revision=expected_rev,
            source_ref=f"ast:{rel_dir}",
        )
        core.knowledge.record_experience(
            "inspect_project",
            "find_python_symbols",
            "verified",
            inspection["summary"],
            preconditions=("authorized_read",),
            evidence_ref=fact.fact_id,
        )

        saved_effect = None
        if save_summary_path is not None:
            payload = json.dumps(inspection["summary"], sort_keys=True, separators=(",", ":"))
            saved_effect = registry.execute(core, request, "write_text_file", {"path": save_summary_path, "content": payload})

        return {
            "status": "completed",
            "plan": {"status": plan.status, "steps": [s.name for s in plan.steps], "grants_permission": plan.grants_permission},
            "summary": inspection["summary"],
            "modules": inspection["modules"],
            "dependencies": inspection["dependencies"],
            "persisted_fact": {"fact_id": fact.fact_id, "revision": fact.revision},
            "saved_summary": saved_effect,
        }
