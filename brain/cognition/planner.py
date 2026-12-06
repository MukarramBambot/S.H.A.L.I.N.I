"""SHALINI Brain — Cognitive Task Planner and Bounded Goal-Based Planner."""

from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Tuple, Set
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


@dataclass(frozen=True)
class ActionSpec:
    """Typed operator for bounded goal planning; planning never grants permissions."""

    name: str
    skill_id: str
    preconditions: Tuple[str, ...]
    postconditions: Tuple[str, ...]
    ram_cost_mb: int = 16
    requires_permission: bool = False
    effect: str = "read"  # read | write


@dataclass(frozen=True)
class GoalSpec:
    """Target goal with required postcondition predicates and original deadline."""

    goal_id: str
    required_conditions: Tuple[str, ...]
    initial_conditions: Tuple[str, ...] = ()
    deadline: Optional[float] = None


@dataclass(frozen=True)
class GoalPlan:
    """Structured plan output; must be validated and authorized by trusted executor."""

    status: str  # planned | unsupported | cycle_detected | depth_exceeded | deadline_exceeded | replan_limit_exceeded
    goal_id: str
    steps: Tuple[ActionSpec, ...] = ()
    total_ram_cost_mb: int = 0
    requires_authorization: bool = False
    grants_permission: bool = False  # Always False.
    reason: str = ""


class GoalPlanner:
    """Deterministic, bounded backward/forward operator planner with cycle & replan caps."""

    def __init__(self, actions: Tuple[ActionSpec, ...], *, max_depth: int = 4, max_replan: int = 2):
        if not 1 <= max_depth <= 6 or not 0 <= max_replan <= 4:
            raise ValueError("Invalid planner bounds.")
        self._actions = tuple(sorted(actions, key=lambda a: a.name))
        self.max_depth = max_depth
        self.max_replan = max_replan

    def plan(
        self,
        goal: GoalSpec,
        *,
        excluded_actions: Set[str] = frozenset(),
        replan_attempt: int = 0,
        now: Optional[float] = None,
    ) -> GoalPlan:
        if replan_attempt > self.max_replan:
            return GoalPlan("replan_limit_exceeded", goal.goal_id, reason="Maximum replanning attempts exceeded.")
        if goal.deadline is not None:
            current = time.monotonic() if now is None else now
            if current >= goal.deadline:
                return GoalPlan("deadline_exceeded", goal.goal_id, reason="Original goal deadline expired.")
        if not goal.required_conditions:
            return GoalPlan("unsupported", goal.goal_id, reason="Goal specifies no target conditions.")

        state = set(goal.initial_conditions)
        target = set(goal.required_conditions)
        if target <= state:
            return GoalPlan("planned", goal.goal_id, (), 0, False, False, "Goal already satisfied.")

        selected: List[ActionSpec] = []
        used_names: Set[str] = set()
        seen_states: Set[frozenset] = {frozenset(state)}

        while not (target <= state):
            if len(selected) >= self.max_depth:
                return GoalPlan("depth_exceeded", goal.goal_id, reason=f"Plan depth exceeded max_depth={self.max_depth}.")

            # Deterministic selection: first applicable action that adds a new condition needed or progresses toward target.
            candidates = [
                a for a in self._actions
                if a.name not in excluded_actions
                and a.name not in used_names
                and set(a.preconditions) <= state
                and not (set(a.postconditions) <= state)
            ]
            # Prefer actions that directly satisfy target conditions first, then lexical order.
            candidates.sort(key=lambda a: (-len(set(a.postconditions) & target), a.name))
            if not candidates:
                return GoalPlan("unsupported", goal.goal_id, reason="No registered operator can satisfy remaining goal conditions.")

            chosen = candidates[0]
            next_state = frozenset(state | set(chosen.postconditions))
            if next_state in seen_states:
                return GoalPlan("cycle_detected", goal.goal_id, reason="Operator selection repeated state.")
            seen_states.add(next_state)
            state = set(next_state)
            selected.append(chosen)
            used_names.add(chosen.name)

        return GoalPlan(
            status="planned",
            goal_id=goal.goal_id,
            steps=tuple(selected),
            total_ram_cost_mb=sum(a.ram_cost_mb for a in selected),
            requires_authorization=any(a.requires_permission for a in selected),
            grants_permission=False,
            reason="Deterministic bounded plan constructed.",
        )

    def replan(self, goal: GoalSpec, failed_action: str, *, attempt: int = 1, now: Optional[float] = None) -> GoalPlan:
        return self.plan(goal, excluded_actions={failed_action}, replan_attempt=attempt, now=now)
