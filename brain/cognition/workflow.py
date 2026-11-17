"""Bounded plans explicitly submitted by a text user."""

from dataclasses import dataclass
from hashlib import sha256
import json
import ntpath

from .task_router import route_task
from tools.strict_write import WriteRejected, _unique_object


class PlanError(ValueError):
    pass


@dataclass(frozen=True)
class PlanStep:
    step_id: int
    operation: str
    arguments: dict[str, str]

    @property
    def expected(self):
        return self.arguments["content"] if self.operation == "write" else self.arguments["expected"]

    def identity(self):
        data = json.dumps([self.operation, self.arguments], sort_keys=True, ensure_ascii=True)
        return sha256(data.encode("ascii")).hexdigest()


@dataclass(frozen=True)
class TaskPlan:
    steps: tuple[PlanStep, ...]
    version: int = 1


@dataclass(frozen=True)
class Observation:
    evidence: str | None = None
    failure: str | None = None
    committed: bool = False


_ARGUMENTS = {
    "calculate": {"expression", "expected"},
    "read": {"path", "expected"},
    "write": {"path", "content"},
}


def parse_plan(raw, *, max_steps, max_file_calls):
    if (type(max_steps) is not int or not 1 <= max_steps <= 8
            or type(max_file_calls) is not int or not 0 <= max_file_calls <= 8):
        raise PlanError("invalid_workflow_budget")
    try:
        value = json.loads(raw, object_pairs_hook=_unique_object)
    except (ValueError, WriteRejected, RecursionError) as exc:
        raise PlanError("invalid_plan_json") from exc
    if type(value) is not dict or value.keys() != {"steps"} or type(value["steps"]) is not list:
        raise PlanError("invalid_plan")
    if not value["steps"]:
        raise PlanError("clarification_required")
    if len(value["steps"]) > max_steps:
        raise PlanError("step_budget_exhausted")
    steps, seen = [], set()
    file_calls = 0
    for index, entry in enumerate(value["steps"], 1):
        if type(entry) is not dict or entry.keys() != {"operation", "arguments"}:
            raise PlanError("invalid_step")
        operation, arguments = entry["operation"], entry["arguments"]
        if type(operation) is not str or operation not in _ARGUMENTS:
            raise PlanError("unsupported_operation")
        if type(arguments) is not dict or arguments.keys() != _ARGUMENTS[operation]:
            raise PlanError("invalid_step_arguments")
        if not all(type(item) is str for item in arguments.values()):
            raise PlanError("invalid_step_arguments")
        try:
            for item in arguments.values():
                item.encode("utf-8", errors="strict")
        except UnicodeError as exc:
            raise PlanError("invalid_step_arguments") from exc
        if operation == "calculate":
            expression = arguments["expression"].strip()
            if route_task(expression).kind != "deterministic" or not arguments["expected"]:
                raise PlanError("invalid_calculation")
            identity = (operation, "".join(expression.split()))
        else:
            file_calls += 1
            identity = (operation, ntpath.normcase(ntpath.normpath(arguments["path"])))
        if identity in seen:
            raise PlanError("repeated_operation")
        steps.append(PlanStep(index, operation, arguments))
        seen.add(identity)
    if file_calls > max_file_calls:
        raise PlanError("file_budget_exhausted")
    return TaskPlan(tuple(steps))
