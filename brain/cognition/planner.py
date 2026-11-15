"""SHALINI Brain V1 — Cognitive Task Planner and Checkpoint Recovery."""

from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
import time
import uuid


@dataclass
class PlanStep:
    step_id: str
    action: str
    target: str
    dependencies: List[str] = field(default_factory=list)
    status: str = "PENDING"  # PENDING, IN_PROGRESS, COMPLETED, FAILED
    result: Optional[str] = None


@dataclass
class CognitivePlan:
    plan_id: str
    goal: str
    steps: List[PlanStep] = field(default_factory=list)
    created_at: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "plan_id": self.plan_id,
            "goal": self.goal,
            "steps": [
                {
                    "step_id": s.step_id,
                    "action": s.action,
                    "target": s.target,
                    "dependencies": s.dependencies,
                    "status": s.status,
                    "result": s.result,
                }
                for s in self.steps
            ],
            "created_at": self.created_at,
        }


class CognitivePlanner:
    """Constructs bounded, executable task graphs without endless loops."""

    @classmethod
    def create_plan(cls, goal: str, intent_info: Dict[str, Any]) -> CognitivePlan:
        plan_id = f"plan_{uuid.uuid4().hex[:8]}"
        steps = []

        primary = intent_info.get("primary_intent", "chat")

        if primary == "coding":
            steps.append(PlanStep(step_id="step_1", action="inspect_repo", target="current_workspace"))
            steps.append(PlanStep(step_id="step_2", action="write_patch", target="code_files", dependencies=["step_1"]))
            steps.append(PlanStep(step_id="step_3", action="run_tests", target="test_suite", dependencies=["step_2"]))
        elif primary == "research":
            steps.append(PlanStep(step_id="step_1", action="generate_queries", target=goal))
            steps.append(PlanStep(step_id="step_2", action="execute_search", target="web_sources", dependencies=["step_1"]))
            steps.append(PlanStep(step_id="step_3", action="synthesize_findings", target="memory", dependencies=["step_2"]))
        elif primary == "debug":
            steps.append(PlanStep(step_id="step_1", action="diagnose_error", target="logs_and_code"))
            steps.append(PlanStep(step_id="step_2", action="apply_fix", target="source_file", dependencies=["step_1"]))
            steps.append(PlanStep(step_id="step_3", action="verify_repair", target="test_run", dependencies=["step_2"]))
        else:
            steps.append(PlanStep(step_id="step_1", action="formulate_reply", target="user_chat"))

        return CognitivePlan(plan_id=plan_id, goal=goal, steps=steps)
