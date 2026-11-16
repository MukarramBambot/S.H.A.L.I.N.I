"""Bounded execution state for one project-scoped Brain task."""

from dataclasses import dataclass, field
from math import isfinite
from threading import Event
from time import monotonic
from uuid import uuid4


class TaskStopped(RuntimeError):
    pass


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

    def __post_init__(self):
        if not isfinite(self.timeout_seconds) or not 0 < self.timeout_seconds <= 300:
            raise ValueError("Task timeout must be in (0, 300] seconds.")
        if not 1 <= self.max_tokens <= 1024 or self.tool_calls not in (0, 1):
            raise ValueError("A task allows 1–1024 output tokens and zero or one tool call.")
        self.deadline = monotonic() + self.timeout_seconds

    def remaining(self):
        if self.cancelled.is_set():
            raise TaskStopped("CANCELLED")
        remaining = self.deadline - monotonic()
        if remaining <= 0:
            raise TaskStopped("DEADLINE_EXCEEDED")
        return remaining

    def checkpoint(self, stage, status="IN_PROGRESS", failure=None):
        if status == "IN_PROGRESS":
            self.remaining()
        self.index += 1
        self.store.record_task_stage(self.project_id, self.task_id, self.index, stage, status, failure)
