"""Compatibility boundaries, not another orchestrator, memory DB or permission engine."""

from dataclasses import replace
from threading import Lock
from time import monotonic
from typing import Callable, Iterator

from .api import (BrainRequest, BrainResponse, Clock, ContractError, ErrorInfo,
                  ResourceBudget, StreamEvent, ToolCall, ToolResult, PermissionService)
from brain.inference.interface import ContextBudgetError, InferenceBackend
from brain.knowledge.memory_manager import MemoryManager, MemoryRecord
from brain.request import BrainRequest as LegacyRequest
from brain.resources.budget import BudgetExceededError


class MonotonicClock:
    def now(self) -> float:
        return monotonic()


def _code(exc: Exception) -> str:
    if isinstance(exc, ContractError):
        return exc.code
    if isinstance(exc, TimeoutError):
        return "deadline_exceeded"
    if isinstance(exc, ContextBudgetError):
        return "context_limit"
    if isinstance(exc, BudgetExceededError):
        return "resource_limit"
    return "execution_failed"


def _failure(request: BrainRequest, code: str) -> BrainResponse:
    status = code if code in ("cancelled", "deadline_exceeded") else "failed"
    return BrainResponse(request.metadata, status, requested_backend=request.selection.backend, error=ErrorInfo(code))


def _model_error(request: BrainRequest, clock: Clock, exc: Exception) -> BrainResponse:
    # Some existing transports report timeout/interruption as RuntimeError.
    # Prefer observable cancellation/deadline state over backend exception text.
    try:
        request.remaining(clock)
    except ContractError as stopped:
        return _failure(request, stopped.code)
    return _failure(request, _code(exc))


def _legacy_code(code) -> str:
    aliases = {"BudgetExceededError": "resource_limit", "ContextBudgetError": "context_limit",
               "ModelBusyError": "busy", "DEADLINE_EXCEEDED": "deadline_exceeded",
               "backend_startup_failed": "backend_unavailable", "backend_preference_mismatch": "backend_mismatch"}
    if not isinstance(code, str) or not code.isidentifier() or len(code) > 64:
        return "execution_failed"
    return aliases.get(code, code)


def _after(response: BrainResponse, request: BrainRequest, clock: Clock) -> BrainResponse:
    try:
        request.remaining(clock)
    except ContractError as exc:
        # Never erase independently verified effect evidence after late cancellation.
        return replace(response, status=exc.code if exc.code in ("cancelled", "deadline_exceeded") else "failed",
                       text="A verified effect was recorded; inspect task history." if response.verification == "verified" else "",
                       error=ErrorInfo(exc.code))
    return response


class ExistingBudget:
    """Existing resource governor remains owner of RAM/lease policy."""

    def __init__(self, budget, clock: Clock):
        self.budget, self.clock = budget, clock

    @property
    def context_tokens(self) -> int:
        return self.budget.profile.context_tokens

    def check(self, request: BrainRequest) -> None:
        request.remaining(self.clock)
        profile = self.budget.profile
        if request.limits.context_tokens > profile.context_tokens or request.limits.output_tokens > profile.max_generation_tokens:
            raise ContractError("resource_limit")
        self.budget.check_memory()


class SQLiteMemoryAdapter:
    def __init__(self, manager: MemoryManager):
        self.manager = manager

    def _scope(self, project_id: str) -> None:
        if project_id != self.manager.project_id:
            raise ContractError("project_mismatch")

    def get(self, project_id: str, memory_id: str) -> MemoryRecord | None:
        self._scope(project_id)
        return self.manager.get(memory_id)

    def search(self, project_id: str, query: str, limit: int = 5) -> list[dict]:
        self._scope(project_id)
        if type(limit) is not int or not 1 <= limit <= 20:
            raise ContractError("invalid_memory_limit")
        return self.manager.search(query, limit)

    def put(self, record: MemoryRecord) -> None:
        self._scope(record.project_id)
        self.manager.put(record)


class StrictPermissionAdapter:
    """Delegate the complete mutation to the existing audited authorization gate."""

    def __init__(self, project_id: str, root: str | None, clock: Clock, *, confirm: Callable | None = None,
                 scope_current: Callable[[], bool] = lambda: True):
        self.project_id, self.root, self.clock = project_id, root, clock
        self.confirm, self.scope_current = confirm, scope_current

    def confirm_memory(self, preview):
        """Canonical three-argument consent; bounded legacy one-preview adaptation.

        Choose by signature before invocation, never retry after callback failure.
        Legacy MemoryPreview retains the operation, owner/project/session and hash.
        """
        from dataclasses import asdict
        from inspect import signature
        callback = self.confirm
        if not callable(callback):
            raise ContractError('authorization_required')
        if preview.scope.owner == '' or preview.scope.project != self.project_id or not self.scope_current():
            raise ContractError('authorization_required')
        try:
            parameters = signature(callback)
            try:
                parameters.bind('memory', asdict(preview), preview.scope.owner)
            except TypeError:
                parameters.bind(preview)
                return callback(preview) is True
            return callback('memory', asdict(preview), preview.scope.owner) is True
        except Exception as exc:
            raise ContractError('memory_storage_failed') from exc

    def authorize_and_execute(self, call: ToolCall, request: BrainRequest, *, check_active=None) -> ToolResult:
        from tools.strict_write import WriteContext, execute_strict_write, execute_strict_directory

        try:
            request.remaining(self.clock)
            if call.name not in ("write_text_file", "create_directory"):
                raise ContractError("tool_isolated")
            if request.metadata.project_id != self.project_id or request.project_root != self.root:
                raise ContractError("project_mismatch")
            if self.confirm is None:
                raise ContractError("authorization_required")
            root, project, confirm = self.root, self.project_id, self.confirm
            context = WriteContext(root, request.metadata.request_id, request.metadata.user_id,
                                   request.cancellation.event, lambda: self.root == root and self.project_id == project
                                   and self.confirm is confirm and self.scope_current()
                                   and (check_active is None or check_active() is None)
                                   and self.clock.now() < request.deadline,
                                   expires_at=monotonic()+request.remaining(self.clock))
            if call.name == 'create_directory':
                result = execute_strict_directory(dict(call.arguments), context, confirm,
                                                 remaining=request.remaining(self.clock))
            else:
                result = execute_strict_write(dict(call.arguments), context, confirm)
            if result["status"] != "verified":
                request.remaining(self.clock)
            if result.get("observation_error"):
                return ToolResult("unknown", error=ErrorInfo("commit_outcome_unknown"))
            error = ErrorInfo(result["error"]) if result.get("error") else None
            return ToolResult(result["status"], error=error)
        except Exception as exc:
            code = _code(exc)
            return ToolResult(code if code in ("cancelled", "deadline_exceeded", "authorization_required") else "rejected",
                              error=ErrorInfo(code))


class RegistryToolAdapter:
    """No generic mutation-dispatch fallback. Grants never come from model kwargs."""

    def __init__(self, permissions: PermissionService, clock: Clock):
        self.permissions, self.clock = permissions, clock

    def execute(self, call: ToolCall, request: BrainRequest) -> ToolResult:
        try:
            request.remaining(self.clock)
            if call.name == "write_text_file":
                return self.permissions.authorize_and_execute(call, request)
            if call.name not in ("get_time", "get_system_info") or call.arguments:
                raise ContractError("tool_not_authorized")
            from tools.registry import dispatch

            text = str(dispatch(call.name, {}))
            request.remaining(self.clock)
            return ToolResult("completed", text=text)
        except Exception as exc:
            return ToolResult("rejected", error=ErrorInfo(_code(exc)))


class _BufferedCore:
    """Current host/Agent return whole responses; never fabricate token streaming."""

    def stream(self, request: BrainRequest) -> Iterator[StreamEvent]:
        completed = False
        try:
            yield StreamEvent(request.metadata, 0, "started")
            response = self.submit(request)
            terminal = response.status if response.status in ("completed", "cancelled", "deadline_exceeded") else "failed"
            completed = True
            yield StreamEvent(request.metadata, 1, terminal, response=response)
        finally:
            if not completed:
                self.cancel(request)


class UnifiedCoreAdapter(_BufferedCore):
    def __init__(self, host, clock: Clock, budget: ResourceBudget, *, confirm: Callable | None = None):
        self.host, self.clock, self.budget, self.confirm = host, clock, budget, confirm
        self._slot, self._state = Lock(), Lock()
        self._active = None

    def submit(self, request: BrainRequest) -> BrainResponse:
        if not self._slot.acquire(blocking=False):
            return _failure(request, "busy")
        try:
            self.budget.check(request)
            remaining = request.remaining(self.clock)
            if request.metadata.project_id != self.host.project_id:
                raise ContractError("project_mismatch")
            if request.selection.backend == "legacy" or request.selection.backend != self.host.mode:
                raise ContractError("backend_mismatch")
            if self.host.mode != "tools" and request.limits.context_tokens != self.budget.context_tokens:
                raise ContractError("context_limit")
            old = LegacyRequest(request.content, request.source, request.metadata.session_id,
                                project_root=request.project_root, request_id=request.metadata.request_id,
                                model_preference=request.selection.backend,
                                timeout_seconds=remaining, max_tokens=request.limits.output_tokens,
                                cancelled=request.cancellation.event, confirm=self.confirm,
                                history_channel="v4", require_typed_writes=True)
            with self._state:
                self._active = (request, old)
            raw = self.host.submit(old)
            if raw.get("request_id", request.metadata.request_id) != request.metadata.request_id:
                raise ContractError("request_mismatch")
            if raw.get("project_id", self.host.project_id) != request.metadata.project_id:
                raise ContractError("project_mismatch")
            actual = raw.get("actual_backend")
            neural = (raw.get("generation_status") == "generated" or raw.get("execution_mode") in
                      ("GGUF_NEURAL", "RESEARCH_TRANSFORMER", "SIMULATED_FALLBACK"))
            expected = {"t1": "shalini_t1", "qwen": "llama_server"}.get(request.selection.backend)
            expected_mode = {"t1": "RESEARCH_TRANSFORMER", "qwen": "GGUF_NEURAL"}.get(request.selection.backend)
            if ((neural and request.selection.backend == "tools")
                    or (request.selection.shalini_only and raw.get("fallback_used"))
                    or (neural and expected is not None and (actual != expected or raw.get("fallback_used")
                                                            or raw.get("execution_mode") != expected_mode))):
                raise ContractError("model_policy_denied")
            status = {"COMPLETED": "completed", "CANCELLED": "cancelled", "DEADLINE_EXCEEDED": "deadline_exceeded",
                      "BLOCKED": "blocked", "INCOMPLETE": "incomplete"}.get(raw.get("task_status"), "failed")
            # Keep old failure details out of the stable error message (may contain paths).
            failure = raw.get("failure")
            safe_code = _legacy_code(failure)
            if safe_code in ("cancelled", "deadline_exceeded") and failure:
                status = safe_code
            response = BrainResponse(request.metadata, status, raw.get("response", ""),
                                     "verified" if raw.get("verification_status") == "VERIFIED" else "unverified",
                                     request.selection.backend, actual, raw.get("execution_mode"),
                                     ErrorInfo(safe_code) if failure or status != "completed" else None,
                                     bool(raw.get("fallback_used")), "explicit_auto_fallback" if raw.get("fallback_used") else None,
                                     raw.get("model_id"), raw.get("model_version"))
            return _after(response, request, self.clock)
        except Exception as exc:
            return _failure(request, _code(exc))
        finally:
            with self._state:
                self._active = None
            self._slot.release()

    def cancel(self, request: BrainRequest) -> None:
        request.cancellation.cancel()
        with self._state:
            if self._active is not None and self._active[0] is request:
                try:
                    self.host.cancel(self._active[1])
                except Exception as exc:
                    raise ContractError("cancellation_failed") from exc

    def close(self) -> None:
        self.host.close()


class LegacyCoreAdapter(_BufferedCore):
    """Compatibility Agent with read-only tools only; no Orchestrator/tool shortcut."""

    def __init__(self, clock: Clock, budget: ResourceBudget, *, factory=None):
        self.clock, self.budget, self.factory = clock, budget, factory
        self._slot, self._state = Lock(), Lock()
        self._closed, self._active = False, None

    def submit(self, request: BrainRequest) -> BrainResponse:
        if not self._slot.acquire(blocking=False):
            return _failure(request, "busy")
        try:
            self.budget.check(request)
            request.remaining(self.clock)
            with self._state:
                if self._closed:
                    raise ContractError("closed")
                self._active = request
            if request.selection.backend != "legacy" or request.selection.shalini_only:
                raise ContractError("model_policy_denied")
            from brain.agent import Agent

            names = ["get_time", "get_system_info"]
            agent = Agent(tools=names) if self.factory is None else self.factory(names)
            if not isinstance(agent, Agent):
                raise ContractError("invalid_legacy_adapter")
            agent.tool_names = names
            request.remaining(self.clock)
            from brain.execution_scope import execution_scope
            with execution_scope(request,self.clock):
                text = agent.run(request.content, cancelled=request.cancellation.event)
            return _after(BrainResponse(request.metadata, "completed", text, "unverified", "legacy", "legacy",
                                        "LEGACY_UNVERIFIED"), request, self.clock)
        except Exception as exc:
            return _failure(request, _code(exc))
        finally:
            with self._state:
                self._active = None
            self._slot.release()

    def cancel(self, request: BrainRequest) -> None:
        request.cancellation.cancel()

    def close(self) -> None:
        with self._state:
            self._closed = True
            if self._active is not None:
                self._active.cancellation.cancel()


class ExistingModelAdapter:
    """Borrow a selected, loaded native adapter; never load/substitute a model.

    Model manager/Core retains weight, lease and unload ownership. No tensor
    dependency is imported by this wrapper. Cancellation is best-effort native
    interruption plus mandatory output suppression at the boundary.
    """

    def __init__(self, backend: InferenceBackend, selected: str, clock: Clock, budget: ResourceBudget):
        if selected not in ("t1", "qwen"):
            raise ContractError("invalid_model_selection")
        self.backend, self.selected, self.clock, self.budget = backend, selected, clock, budget
        self._slot, self._state = Lock(), Lock()
        self._active = None

    def _enter(self, request, messages):
        if not self._slot.acquire(blocking=False):
            raise ContractError("busy")
        try:
            self.budget.check(request)
            request.remaining(self.clock)
            expected = {"t1": "shalini_t1", "qwen": "llama_server"}[self.selected]
            health = self.backend.health()
            if request.selection.backend != self.selected or health.get("backend_type") != expected:
                raise ContractError("backend_mismatch")
            if not health.get("loaded"):
                raise ContractError("backend_unavailable")
            if health.get("execution_mode") != {"t1": "RESEARCH_TRANSFORMER", "qwen": "GGUF_NEURAL"}[self.selected]:
                raise ContractError("model_policy_denied")
            cfg = self.backend.config
            if cfg.context_window > request.limits.context_tokens:
                raise ContractError("context_limit")
            if (not isinstance(messages, list) or not messages
                    or any(type(m) is not dict or set(m) != {"role", "content"}
                           or m["role"] not in ("system", "user", "assistant") or type(m["content"]) is not str for m in messages)
                    or sum(len(m["content"]) for m in messages) > request.limits.context_tokens * 32):
                raise ContractError("invalid_messages")
            with self._state:
                self._active = request
            return {"max_tokens": request.limits.output_tokens, "timeout_seconds": request.remaining(self.clock),
                    "cancelled": request.cancellation.event, "check_resources": lambda: self.budget.check(request)}
        except BaseException:
            with self._state:
                self._active = None
            self._slot.release()
            raise

    def _leave(self):
        with self._state:
            self._active = None
        self._slot.release()

    def _response(self, request, text, mode):
        health = self.backend.health()
        if health.get("backend_type") != {"t1": "shalini_t1", "qwen": "llama_server"}[self.selected]:
            raise ContractError("model_policy_denied")
        expected_mode = {"t1": "RESEARCH_TRANSFORMER", "qwen": "GGUF_NEURAL"}[self.selected]
        if mode != expected_mode:
            raise ContractError("model_policy_denied")
        return _after(BrainResponse(request.metadata, "completed", text, "unverified", self.selected,
                                    health["backend_type"], mode, model_id=health.get("model_name"),
                                    model_version=health.get("model_version")), request, self.clock)

    def generate(self, request: BrainRequest, messages: list[dict[str, str]]) -> BrainResponse:
        entered = False
        try:
            options = self._enter(request, messages)
            entered = True
            result = self.backend.generate(messages, options)
            if result.fallback_used or result.actual_backend not in (None, {"t1": "shalini_t1", "qwen": "llama_server"}[self.selected]):
                raise ContractError("model_policy_denied")
            return self._response(request, result.text, result.execution_mode)
        except Exception as exc:
            return _model_error(request, self.clock, exc)
        finally:
            if entered:
                self._leave()

    def stream(self, request: BrainRequest, messages: list[dict[str, str]]) -> Iterator[StreamEvent]:
        entered, closing = False, False
        iterator = None
        sequence = 0
        try:
            yield StreamEvent(request.metadata, sequence, "started")
            sequence += 1
            options = self._enter(request, messages)
            entered = True
            iterator = self.backend.stream(messages, options)
            for text in iterator:
                request.remaining(self.clock)
                # Validate identity/mode before exposing ANY streamed text.
                checked = self._response(request, "", self.backend.health().get("execution_mode"))
                if checked.error is not None:
                    raise ContractError(checked.error.code)
                yield StreamEvent(request.metadata, sequence, "text_delta", text=text)
                sequence += 1
            response = self._response(request, "", self.backend.health().get("execution_mode"))
        except GeneratorExit:
            closing = True
            self.cancel(request)
            raise
        except Exception as exc:
            response = _model_error(request, self.clock, exc)
        finally:
            try:
                if iterator is not None and hasattr(iterator, "close"):
                    iterator.close()
            except Exception as exc:
                if closing:
                    raise ContractError("stream_cleanup_failed") from exc
                response = _failure(request, "stream_cleanup_failed")
            finally:
                if entered:
                    self._leave()
        # GeneratorExit bypasses this tail; the consumer cannot receive an event after close.
        kind = response.status if response.status in ("completed", "cancelled", "deadline_exceeded") else "failed"
        yield StreamEvent(request.metadata, sequence, kind, response=response)

    def cancel(self, request: BrainRequest) -> None:
        request.cancellation.cancel()
        with self._state:
            if self._active is request:
                try:
                    self.backend.cancel()
                except Exception as exc:
                    raise ContractError("cancellation_failed") from exc
