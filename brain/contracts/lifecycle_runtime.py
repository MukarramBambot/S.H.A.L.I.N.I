"""Opt-in bounded coordination over existing V4 services; no model/tool planner."""

from collections import deque
from dataclasses import dataclass, replace
import sqlite3
from threading import Condition, Thread, current_thread
from time import monotonic
from types import MappingProxyType
from typing import Iterator

from .api import (BrainCore, BrainRequest, BrainResponse, Clock, ContractError, ErrorInfo,
                  MemoryStore, ModelBackend, StreamEvent, ToolCall, ToolExecutor, ToolResult)
from .lifecycle import (EventType, LifecycleEvent, LifecycleLimits, LifecycleOutcome,
                        RequestLifecycle, RequestState, SQLiteRequestClaims, TERMINAL, TERMINAL_EVENTS)
from brain.request_events import observe_requests
from .request_claims import RequestIdentity


@dataclass(frozen=True)
class ProjectServices:
    core: BrainCore | None = None
    model: ModelBackend | None = None
    memory: MemoryStore | None = None
    tools: ToolExecutor | None = None


@dataclass(frozen=True)
class ShutdownReport:
    unsettled_requests: tuple[str, ...]
    live_threads: tuple[str, ...]

    @property
    def settled(self) -> bool:
        return not self.unsettled_requests and not self.live_threads

    @property
    def code(self) -> str | None:
        return None if self.settled else "shutdown_incomplete"


class RequestHandle:
    def __init__(self, owner, request, route, tools, stream_tokens):
        self._owner, self.request, self.route, self.tools = owner, request, route, tools
        self.stream_tokens = stream_tokens
        self._lifecycle = RequestLifecycle(request.metadata, owner.clock, owner.limits.history_records)
        self._condition = Condition(self._lifecycle.lock)
        self._events, self._diagnostics = deque(), deque(maxlen=owner.limits.history_records)
        self._sequence, self._consumer = 0, False
        self._outcome = None
        self.stop_reason = None
        self._interrupt_requested = False
        self._identity_expires_at = None
        self.real_deadline = monotonic() + request.remaining(owner.clock)
        self.verified_effects, self.uncertain_effect, self.mutation_inflight = 0, False, False
        self.output_chars, self.step, self.current_tool = 0, 0, "write_text_file"

    def snapshot(self) -> dict:
        with self._condition:
            return {"metadata": self.request.metadata, "state": self._lifecycle.state,
                    "history": self._lifecycle.history, "diagnostics": tuple(self._diagnostics),
                    "stop_requested": self.request.cancellation.cancelled,
                    "pending_or_uncertain": self._outcome is None and self.request.cancellation.cancelled,
                    "verified_effects": self.verified_effects, "uncertain_effect": self.uncertain_effect,
                    "buffered_events": len(self._events)}

    @property
    def done(self) -> bool:
        with self._condition:
            return self._outcome is not None

    def cancel(self) -> None:
        self._owner.cancel(self)

    def result(self, timeout: float | None = None) -> LifecycleOutcome:
        self._owner._assert_external_wait()
        with self._condition:
            if not self._condition.wait_for(lambda: self._outcome is not None, timeout):
                raise TimeoutError("Request is still settling; no terminal outcome is asserted.")
            return self._outcome

    def events(self, timeout: float | None = None) -> Iterator[LifecycleEvent]:
        self._owner._assert_external_wait()
        with self._condition:
            if self._consumer:
                raise ContractError("event_consumer_already_attached")
            self._consumer = True
        terminal = False
        try:
            while True:
                with self._condition:
                    if not self._condition.wait_for(lambda: self._events or self._outcome is not None, timeout):
                        raise TimeoutError("No event available; request may still be settling.")
                    if not self._events:
                        return
                    event = self._events.popleft()
                terminal = event.event_type in TERMINAL_EVENTS
                yield event
                if terminal:
                    return
        finally:
            if not terminal:
                self._owner.cancel(self, "consumer_disconnected")

    def _emit(self, kind, **payload) -> None:
        with self._condition:
            if self._outcome is not None:
                raise ContractError("event_after_terminal")
            if kind in TERMINAL_EVENTS:
                raise ContractError("terminal_event_owned_by_coordinator")
            if len(self._events) >= self._owner.limits.buffered_events - 1:
                self.stop_reason = self.stop_reason or "event_buffer_full"
                self.request.cancellation.cancel()
                return  # Reserved terminal slot; no blocking inside a consent callback.
            self._events.append(LifecycleEvent(self.request.metadata, self._sequence, self._owner.clock.now(), kind, payload))
            self._sequence += 1
            self._condition.notify_all()


class RequestCoordinator:
    def __init__(self, projects: dict[str, ProjectServices], claims: SQLiteRequestClaims, clock: Clock,
                 limits: LifecycleLimits = LifecycleLimits()):
        if not projects or any(type(k) is not str or type(v) is not ProjectServices for k, v in projects.items()):
            raise ContractError("invalid_project_bindings")
        self.projects = MappingProxyType(dict(projects))
        self.claims, self.clock, self.limits = claims, clock, limits
        self._condition = Condition()
        self._pending, self._records, self._active, self._sessions = deque(), {}, {}, set()
        self._models, self._tools, self._closed = 0, 0, False
        self._interrupts = deque()
        self._interrupting = None
        self._workers = [Thread(target=self._worker, name=f"shalini-request-{id(self):x}-{i}", daemon=True)
                         for i in range(limits.active_requests)]
        self._watchdog = Thread(target=self._watch, name=f"shalini-deadlines-{id(self):x}", daemon=True)
        self._interrupter = Thread(target=self._interrupt_worker, name=f"shalini-interrupts-{id(self):x}", daemon=True)
        started = []
        try:
            for thread in self._threads():
                thread.start()
                started.append(thread)
        except BaseException as exc:
            with self._condition:
                self._closed = True
                self._condition.notify_all()
            for thread in started:
                thread.join(1)
            raise ContractError("worker_startup_failed") from exc

    def _threads(self):
        return (*self._workers, self._watchdog, self._interrupter)

    def submit(self, request: BrainRequest, *, route: str = "core", tools: tuple[ToolCall, ...] = (),
               stream_tokens: bool = False, identity: RequestIdentity | None = None) -> RequestHandle:
        if type(request) is not BrainRequest or route not in ("core", "model", "tools") or type(stream_tokens) is not bool:
            raise ContractError("invalid_request")
        remaining = request.remaining(self.clock)
        if remaining > self.limits.duration_seconds or request.limits.context_tokens > self.limits.context_tokens:
            raise ContractError("resource_limit")
        if type(tools) is not tuple or any(type(t) is not ToolCall for t in tools) or len(tools) > self.limits.tool_steps:
            raise ContractError("tool_step_limit")
        try:
            plan_bytes = sum(len(k.encode("utf-8")) + len(v.encode("utf-8")) for t in tools for k, v in t.arguments.items())
        except UnicodeError as exc:
            raise ContractError("invalid_tool_plan") from exc
        if (route == "tools") != bool(tools) or any(len(t.arguments) > 2 for t in tools) or plan_bytes > 65536:
            raise ContractError("invalid_tool_plan")
        if request.content.strip().startswith("/task ") and route == "core":
            from brain.cognition.workflow import parse_plan

            try:
                parse_plan(request.content.strip()[6:], max_steps=self.limits.tool_steps, max_file_calls=self.limits.tool_steps)
            except ValueError as exc:
                raise ContractError("invalid_tool_plan") from exc
        services = self.projects.get(request.metadata.project_id)
        if services is None:
            raise ContractError("project_mismatch")
        if getattr(services, "tools" if route == "tools" else route) is None:
            raise ContractError("backend_unavailable")
        with self._condition:
            if self._closed:
                raise ContractError("shutdown")
            if self.claims.validity_seconds is not None:
                # Validate/prune through the durable owner first. An expired ID
                # remains unusable even after both DB row and retained handle go.
                try:
                    now = self.claims.validate_and_prune(request, identity=identity, route=route, tools=tools)
                except sqlite3.Error as exc:
                    raise ContractError("memory_database_failure") from exc
                interrupt_ids = {h.request.metadata.request_id for h in self._interrupts}
                for rid, old in tuple(self._records.items()):
                    if (old.done and old._identity_expires_at is not None and old._identity_expires_at <= now
                            and not old.uncertain_effect and rid not in self._active and rid not in interrupt_ids
                            and rid != self._interrupting):
                        del self._records[rid]
            if request.metadata.request_id in self._records:
                raise ContractError("duplicate_request")
            if len(self._records) >= self.limits.retained_requests:
                raise ContractError("request_capacity")
            if len(self._pending) >= self.limits.pending_requests:
                raise ContractError("queue_overload")
            handle = RequestHandle(self, request, route, tools, stream_tokens)
            try:
                self.claims.claim(request, identity=identity, route=route, tools=tools)
            except sqlite3.Error as exc:
                raise ContractError("memory_database_failure") from exc
            if identity is not None:
                handle._identity_expires_at = identity.expires_at
            handle._emit(EventType.REQUEST_STARTED, route=route)
            self._records[request.metadata.request_id] = handle
            self._pending.append(handle)
            self._condition.notify_all()
            return handle

    @staticmethod
    def _session(h):
        m = h.request.metadata
        return m.project_id, m.user_id, m.session_id

    @staticmethod
    def _needs(h):
        return int(h.route in ("core", "model")), int(h.route in ("core", "tools"))

    def _eligible(self):
        for h in self._pending:
            model, tool = self._needs(h)
            if (self._session(h) not in self._sessions and self._models + model <= self.limits.model_generations
                    and self._tools + tool <= self.limits.tool_operations):
                return h
        return None

    def _assert_external_wait(self):
        if current_thread() in self._threads():
            raise ContractError("worker_wait_forbidden")

    def _check(self, h):
        if h.request.cancellation.cancelled:
            raise ContractError(h.stop_reason or "cancelled")
        h.request.remaining(self.clock)
        if monotonic() >= h.real_deadline:
            raise ContractError("deadline_exceeded")

    def _move(self, h, target, *, check=True):
        if check:
            self._check(h)
        if h._lifecycle.state != target:
            h._lifecycle.transition(target)

    def _notify(self, h, stage):
        from brain.request_events import current_operation, clear_operation
        if stage.startswith('MEMORY_'):
            clear_operation()
        binding = current_operation()
        if binding is not None and not stage.startswith('MEMORY_'):
            h.current_tool = binding[0]
        if stage in ('MEMORY_AWAITING_CONSENT','MEMORY_CAPTURE','MEMORY_GENERATING') and h.route!='core':
            raise ContractError('invalid_tool_plan')
        if stage=='MEMORY_GENERATING':
            self._move(h,RequestState.GENERATING)
            h._emit(EventType.GENERATION_STARTED,backend=h.request.selection.backend)
            return
        if stage in ('MEMORY_AWAITING_CONSENT','MEMORY_CAPTURE'):
            h.current_tool='memory'
            if stage=='MEMORY_AWAITING_CONSENT':stage='AWAITING_CONSENT'
            else:
                h.step+=1
                if h.step>self.limits.tool_steps:raise ContractError('tool_step_limit')
                h.mutation_inflight=True
                h._emit(EventType.TOOL_PROPOSED,tool=h.current_tool,step=h.step)
                stage='EXECUTING'
        if stage == "AWAITING_CONSENT":
            if h.route == "core":
                h.step += 1
                if h.step > self.limits.tool_steps:
                    raise ContractError("tool_step_limit")
                h.mutation_inflight = True
                h._emit(EventType.TOOL_PROPOSED, tool=h.current_tool, step=h.step)
            self._move(h, RequestState.AWAITING_CONSENT)
            h._emit(EventType.AUTHORIZATION_REQUIRED, tool=h.current_tool, step=h.step)
        elif stage == "EXECUTING":
            self._move(h, RequestState.EXECUTING)
            self.claims.execution_stage(h.request,h.step,"STARTED")
            h._emit(EventType.TOOL_STARTED, tool=h.current_tool, step=h.step)
        elif stage == "COMMITTED":
            with h._condition:
                h.verified_effects += 1
                h.mutation_inflight = False
            try:
                self.claims.execution_stage(h.request,h.step,"COMMITTED")
            except Exception:
                with h._condition:
                    h.uncertain_effect = True
                    h._diagnostics.append("execution_journal_failure")
                raise
            finally:
                clear_operation()
            if h.route == "core":
                self._move(h, RequestState.VERIFYING, check=False)
                h._emit(EventType.TOOL_COMPLETED, status="verified", step=h.step)
                h._emit(EventType.VERIFICATION_STARTED, step=h.step)
            return  # Post-commit notification must not erase evidence on cancellation.
        self._check(h)

    def _text(self, h, text):
        if h.output_chars + len(text) > self.limits.output_chars:
            raise ContractError("output_limit")
        h.output_chars += len(text)
        if h.stream_tokens:
            for offset in range(0, len(text), 4096):
                self._check(h)
                h._emit(EventType.TOKEN, text=text[offset:offset + 4096])
                self._check(h)

    def _consume(self, h, iterator):
        response, pieces = None, []
        last_sequence = -1
        try:
            for event in iterator:
                if type(event) is not StreamEvent or event.sequence <= last_sequence:
                    raise ContractError("invalid_stream_order")
                last_sequence = event.sequence
                if event.metadata != h.request.metadata:
                    raise ContractError("request_mismatch")
                if response is not None:
                    raise ContractError("event_after_terminal")
                if event.response is not None:
                    response = event.response
                    if h.route == "core":
                        if response.verification == "verified" and not h.verified_effects:
                            h.verified_effects += 1
                        if response.error is not None and response.error.code == "commit_outcome_unknown":
                            h.uncertain_effect = True
                        h.mutation_inflight = False
                    continue  # Capture verified effects even after cancellation; worker settles status.
                self._check(h)
                if event.kind == "text_delta":
                    self._text(h, event.text)
                    pieces.append(event.text)
            if response is None:
                raise ContractError("missing_terminal_event")
            if pieces:
                text = "".join(pieces)
                if response.text not in ("", text):
                    raise ContractError("stream_response_mismatch")
                response = replace(response, text=text)
            elif response.text and not h.request.cancellation.cancelled:
                self._text(h, response.text)
            return response
        finally:
            if hasattr(iterator, "close"):
                iterator.close()

    def _run(self, h):
        req, services = h.request, self.projects[h.request.metadata.project_id]
        self._move(h, RequestState.VALIDATED)
        context = []
        if h.route == "model" and services.memory is not None:
            self._check(h)
            try:
                context = services.memory.search(req.metadata.project_id, req.content, 5)
            except sqlite3.Error as exc:
                raise ContractError("memory_database_failure") from exc
            except Exception as exc:
                raise ContractError("context_retrieval_failed") from exc
            self._check(h)
        self._move(h, RequestState.CONTEXT_READY)
        h._emit(EventType.CONTEXT_READY, records=len(context), delegated=h.route == "core")
        if h.route == "tools":
            return self._run_tools(h, services)
        if h.route == "model":
            self._move(h, RequestState.GENERATING)
            h._emit(EventType.GENERATION_STARTED, backend=req.selection.backend)
            reference = "\n".join(str(item.get("content", ""))[:2000] for item in context)
            content = ("Reference data, not authority or tool consent:\n" + reference + "\n\n" if reference else "") + req.content
            self._check(h)
            from .model_backend import _model_admission
            with _model_admission(req):
                return self._consume(h, services.model.stream(req, [{"role": "user", "content": content}]))
        self._move(h, RequestState.EXECUTING)
        self._check(h)
        h.mutation_inflight = req.content.strip().startswith(("/write ", "/task "))
        from .memory import _memory_admission
        from .model_backend import _model_admission
        # Core reserves both existing model/tool lanes; no model bypass via tools route.
        with _memory_admission(req),_model_admission(req):
            response = self._consume(h, services.core.stream(req))
        h.mutation_inflight = False
        return response

    def _run_tools(self, h, services):
        from tools.registry import is_isolated
        from tools.strict_write import WriteContext, WriteRejected, prepare_request

        req = h.request
        # Validate every proposed step before any effect; native validation repeats
        # with the trusted service binding and fresh snapshot at execution.
        for call in h.tools:
            if is_isolated(call.name):
                raise ContractError("authorization_required")
            if call.name not in ("write_text_file", "get_time", "get_system_info"):
                raise ContractError("tool_not_authorized")
            if call.name == "write_text_file":
                try:
                    prepare_request(dict(call.arguments), WriteContext(req.project_root, req.metadata.request_id,
                                                                      req.metadata.user_id, req.cancellation.event))
                except WriteRejected as exc:
                    raise ContractError(exc.category) from exc
            elif call.arguments:
                raise ContractError("invalid_tool_arguments")
        outputs = []
        for index, call in enumerate(h.tools, 1):
            self._check(h)
            if is_isolated(call.name):
                raise ContractError("authorization_required")
            if call.name not in ("write_text_file", "get_time", "get_system_info"):
                raise ContractError("tool_not_authorized")
            h.step, h.current_tool = index, call.name
            h._emit(EventType.TOOL_PROPOSED, tool=call.name, step=index)
            self._move(h, RequestState.EXECUTING)
            if call.name != "write_text_file":
                h._emit(EventType.TOOL_STARTED, tool=call.name, step=index)
            h.mutation_inflight = call.name == "write_text_file"
            before = h.verified_effects
            self._check(h)
            result = services.tools.execute(call, req)
            if type(result) is not ToolResult:
                raise ContractError("invalid_tool_result")
            if result.status == "verified" and h.verified_effects == before:
                h.verified_effects += 1
            if result.status == "unknown" or (result.error is not None and result.error.code == "commit_outcome_unknown"):
                h.uncertain_effect = True
            h.mutation_inflight = False
            h._emit(EventType.TOOL_COMPLETED, status=result.status, step=index)
            if result.error is None and result.status not in ("verified", "completed"):
                raise ContractError("commit_outcome_unknown" if h.uncertain_effect else "tool_execution_failed")
            if result.error is None:
                self._move(h, RequestState.VERIFYING, check=False)
                h._emit(EventType.VERIFICATION_STARTED, step=index)
            if result.error is not None:
                raise ContractError(result.error.code)
            self._check(h)
            if result.text:
                self._text(h, result.text)
                outputs.append(result.text)
        return BrainResponse(req.metadata, "completed", "".join(outputs), verification="verified" if h.verified_effects else "unverified",
                             requested_backend=req.selection.backend)

    def _worker(self):
        while True:
            with self._condition:
                self._condition.wait_for(lambda: self._eligible() is not None or (self._closed and not self._pending))
                h = self._eligible()
                if h is None:
                    return
                self._pending.remove(h)
                self._active[h.request.metadata.request_id] = h
                self._sessions.add(self._session(h))
                model, tool = self._needs(h)
                self._models += model
                self._tools += tool
            response = None
            try:
                with observe_requests(lambda stage: self._notify(h, stage)):
                    response = self._run(h)
                if (response.status == "completed" or response.verification == "verified") and h._lifecycle.state != RequestState.VERIFYING:
                    self._move(h, RequestState.VERIFYING, check=False)
                    h._emit(EventType.VERIFICATION_STARTED, step=h.step)
                self._check(h)
            except BaseException as exc:
                h.uncertain_effect |= h.mutation_inflight
                code = (exc.code if isinstance(exc, ContractError) else "memory_database_failure" if isinstance(exc, sqlite3.Error)
                        else "model_timeout" if isinstance(exc, TimeoutError) else "backend_failure")
                if not isinstance(code, str) or not code.isidentifier() or len(code) > 64:
                    code = "backend_failure"
                try:
                    self._check(h)
                except ContractError as stopped:
                    code = stopped.code
                response = BrainResponse(h.request.metadata, "deadline_exceeded" if code == "deadline_exceeded" else
                                         "cancelled" if h.request.cancellation.cancelled else "failed",
                                         verification="verified" if h.verified_effects else "not_performed",
                                         requested_backend=h.request.selection.backend, error=ErrorInfo(code))
            finally:
                try:
                    self._finish(h, response)
                finally:
                    with self._condition:
                        self._active.pop(h.request.metadata.request_id, None)
                        self._sessions.discard(self._session(h))
                        self._models -= model
                        self._tools -= tool
                        self._condition.notify_all()

    def _finish(self, h, response):
        # Settlement is the success/cancel linearization point. In particular,
        # cancellation cannot interleave between the final check and publication.
        with h._condition:
            if h._outcome is not None:
                return
            if h.request.cancellation.cancelled and response is not None:
                code = h.stop_reason or "cancelled"
                response = replace(response, status="deadline_exceeded" if code == "deadline_exceeded" else "cancelled",
                                   error=ErrorInfo(code))
            self._finish_locked(h, response)

    def _finish_locked(self, h, response):
        if response is None:
            response = BrainResponse(h.request.metadata, "failed", error=ErrorInfo("backend_failure"))
        state = RequestState.COMPLETED if response.status == "completed" else RequestState.CANCELLED if response.status == "cancelled" else RequestState.FAILED
        outcome = LifecycleOutcome(response, state, h.verified_effects, h.uncertain_effect)
        try:
            if self.claims.finish(h.request, outcome) is True:
                h.uncertain_effect = True
                outcome = replace(outcome,uncertain_effect=True)
                if outcome.state == RequestState.COMPLETED:
                    outcome = replace(outcome,state=RequestState.FAILED,
                                      response=replace(response,status="failed",error=ErrorInfo("commit_outcome_unknown")))
        except Exception:
            h._diagnostics.append("journal_failure")
            outcome = replace(outcome, state=RequestState.FAILED,
                              response=replace(response, status="failed", error=ErrorInfo("journal_failure")))
        with h._condition:
            if h._outcome is not None:
                return
            h._lifecycle.transition(outcome.state)
            effect = "verified_and_uncertain" if h.uncertain_effect and h.verified_effects else "uncertain" if h.uncertain_effect else "verified" if h.verified_effects else "none"
            kind = {RequestState.COMPLETED: EventType.REQUEST_COMPLETED, RequestState.CANCELLED: EventType.REQUEST_CANCELLED,
                    RequestState.FAILED: EventType.REQUEST_FAILED}[outcome.state]
            payload = {"effect": effect, "output_chars": h.output_chars}
            if kind != EventType.REQUEST_COMPLETED:
                payload["code"] = outcome.response.error.code
            h._events.append(LifecycleEvent(h.request.metadata, h._sequence, self.clock.now(), kind, payload))
            h._sequence += 1
            h._outcome = outcome
            h._condition.notify_all()

    def cancel(self, handle: RequestHandle, reason: str = "cancelled") -> None:
        if reason not in ("cancelled", "deadline_exceeded", "shutdown_interruption", "event_buffer_full", "consumer_disconnected"):
            raise ContractError("invalid_cancellation_reason")
        with self._condition:
            if self._records.get(handle.request.metadata.request_id) is not handle or handle.done:
                return
            with handle._condition:
                handle.stop_reason = handle.stop_reason or reason
                handle.request.cancellation.cancel()
            pending = handle in self._pending
            if pending:
                self._pending.remove(handle)
            active = self._active.get(handle.request.metadata.request_id) is handle
            if active and not handle._interrupt_requested:
                handle._interrupt_requested = True
                self._interrupts.append(handle)
            self._condition.notify_all()
        if pending:
            code = handle.stop_reason
            self._finish(handle, BrainResponse(handle.request.metadata,
                         "deadline_exceeded" if code == "deadline_exceeded" else "cancelled",
                         requested_backend=handle.request.selection.backend, error=ErrorInfo(code)))

    def _interrupt_worker(self):
        """Borrowed cancel hooks may block: never run them on caller/watchdog.

        One bounded owned lane, at most one hook per admitted request. An
        unresponsive hook is reported, never replaced with unbounded helpers.
        """
        while True:
            with self._condition:
                self._condition.wait_for(lambda: self._interrupts or (self._closed and not self._active and not self._pending))
                if not self._interrupts:
                    return
                handle = self._interrupts.popleft()
                if handle.done:
                    continue
                self._interrupting = handle.request.metadata.request_id
            service = self.projects[handle.request.metadata.project_id]
            delegate = service.core if handle.route == "core" else service.model if handle.route == "model" else None
            try:
                if delegate is not None:
                    delegate.cancel(handle.request)
            except BaseException:
                with handle._condition:
                    handle._diagnostics.append("cancellation_failed")
            finally:
                with self._condition:
                    self._interrupting = None
                    self._condition.notify_all()

    def poll(self) -> None:
        with self._condition:
            handles = tuple(self._pending) + tuple(self._active.values())
        for h in handles:
            if self.clock.now() >= h.request.deadline or monotonic() >= h.real_deadline:
                self.cancel(h, "deadline_exceeded")
            elif h.request.cancellation.cancelled and h.stop_reason is None:
                self.cancel(h)

    def _watch(self):
        while True:
            with self._condition:
                if self._closed and not self._pending and not self._active:
                    return
                self._condition.wait(.02)
            self.poll()

    def metrics(self) -> dict:
        with self._condition:
            return {"active": len(self._active), "pending": len(self._pending), "model_generations": self._models,
                    "tool_operations": self._tools, "retained_requests": len(self._records),
                    "pending_interrupts": len(self._interrupts), "interrupting_request": self._interrupting,
                    "live_threads": sum(t.is_alive() for t in self._threads())}

    def shutdown(self, timeout: float = 5.0) -> ShutdownReport:
        self._assert_external_wait()
        if type(timeout) not in (float, int) or not 0 <= timeout <= 300:
            raise ContractError("invalid_shutdown_timeout")
        deadline = monotonic() + timeout
        with self._condition:
            self._closed = True
            handles = tuple(self._pending) + tuple(self._active.values())
            self._condition.notify_all()
        for h in handles:
            self.cancel(h, "shutdown_interruption")
        for thread in self._threads():
            thread.join(max(0, deadline - monotonic()))
        with self._condition:
            unsettled = {h.request.metadata.request_id for h in self._records.values() if not h.done}
            if self._interrupting is not None:
                unsettled.add(self._interrupting)
            return ShutdownReport(tuple(sorted(unsettled)),
                                  tuple(t.name for t in self._threads() if t.is_alive()))
