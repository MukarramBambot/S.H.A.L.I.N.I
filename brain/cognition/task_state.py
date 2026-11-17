"""Bounded execution state for one project-scoped Brain task."""

from dataclasses import dataclass, field
from math import isfinite
from threading import Event
from time import monotonic
from uuid import uuid4


class TaskStopped(RuntimeError):
    pass


TASK_STATUSES = frozenset({
    "IN_PROGRESS", "COMPLETED", "FAILED", "CANCELLED", "DEADLINE_EXCEEDED", "BLOCKED", "INCOMPLETE",
})


_WORKFLOW_TRANSITIONS = {
    None: {"WORKFLOW_PLAN"},
    "WORKFLOW_PLAN": {"WORKFLOW_READY"},
    "WORKFLOW_READY": {"WORKFLOW_WAITING_AUTHORIZATION", "WORKFLOW_EXECUTING"},
    "WORKFLOW_WAITING_AUTHORIZATION": {"WORKFLOW_EXECUTING", "WORKFLOW_OBSERVED"},
    "WORKFLOW_EXECUTING": {"WORKFLOW_OBSERVED"},
    "WORKFLOW_OBSERVED": {"WORKFLOW_VERIFIED"},
    "WORKFLOW_VERIFIED": {"WORKFLOW_READY"},
}


@dataclass
class TaskRun:
    store: object
    project_id: str
    timeout_seconds: float
    max_tokens: int
    tool_calls: int
    task_id: str = field(default_factory=lambda: uuid4().hex)
    cancelled: Event = field(default_factory=Event)
    index: int = 0
    _terminal: bool = field(default=False, init=False)
    _workflow_stage: str | None = field(default=None, init=False)
    _workflow_step: int = field(default=0, init=False)
    _workflow_count: int = field(default=0, init=False)
    _step_deadline: float | None = field(default=None, init=False)
    progress: tuple[str, int | None] = field(default=("CREATED", None), init=False)

    def __post_init__(self):
        if not isfinite(self.timeout_seconds) or not 0 < self.timeout_seconds <= 300:
            raise ValueError("Task timeout must be in (0, 300] seconds.")
        if not 1 <= self.max_tokens <= 1024 or self.tool_calls not in (0, 1):
            raise ValueError("A task allows 1–1024 output tokens and zero or one tool call.")
        self.deadline = monotonic() + self.timeout_seconds

    def remaining(self):
        if self.cancelled.is_set():
            raise TaskStopped("CANCELLED")
        deadline = min(self.deadline, self._step_deadline) if self._step_deadline is not None else self.deadline
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise TaskStopped("DEADLINE_EXCEEDED")
        return remaining

    def start_step_budget(self, seconds):
        self._step_deadline = monotonic() + seconds

    def checkpoint(self, stage, status="IN_PROGRESS", failure=None, *, details=None, after_effect=False):
        if self._terminal:
            raise ValueError("A terminal task cannot be restarted.")
        workflow = stage.startswith("WORKFLOW_")
        if status not in TASK_STATUSES or (workflow and status != "IN_PROGRESS"):
            raise ValueError("Invalid checkpoint status.")
        if workflow and stage not in _WORKFLOW_TRANSITIONS[self._workflow_stage]:
            raise ValueError("Invalid workflow transition.")
        if workflow and stage == "WORKFLOW_PLAN":
            if type((details or {}).get("steps")) is not int or not 1 <= details["steps"] <= 8:
                raise ValueError("Invalid workflow step count.")
        elif workflow:
            expected = self._workflow_step + (stage == "WORKFLOW_READY")
            if (details or {}).get("step_id") != expected or not 1 <= expected <= self._workflow_count:
                raise ValueError("Invalid workflow step identity.")
        elif self._workflow_stage:
            if stage not in ("RESPOND", "STOP") or status == "IN_PROGRESS":
                raise ValueError("A workflow can only leave its step sequence in a terminal state.")
            if status == "COMPLETED" and (
                self._workflow_stage != "WORKFLOW_VERIFIED" or self._workflow_step != self._workflow_count
            ):
                raise ValueError("A workflow must verify every step before completion.")
        if status == "IN_PROGRESS" and not after_effect:
            self.remaining()
        self.store.record_task_stage(self.project_id, self.task_id, self.index + 1, stage, status, failure,
                                     details=details)
        self.index += 1
        self._terminal = status != "IN_PROGRESS"
        self.progress = (stage, (details or {}).get("step_id"))
        if workflow:
            self._workflow_stage = stage
            if stage == "WORKFLOW_PLAN":
                self._workflow_count = details["steps"]
            elif stage == "WORKFLOW_READY":
                self._workflow_step = details["step_id"]
