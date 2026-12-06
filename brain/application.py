"""Application adapters for the existing Core and compatibility interface."""

import asyncio
import atexit
import os
import sys
from threading import Lock, Timer, current_thread
from time import monotonic
from uuid import uuid4

import config
import safety
from .request import BrainRequest


def terminal_confirm(tool, preview, caller):
    return bool(sys.stdin and sys.stdin.isatty() and safety.confirm(tool, preview, caller))


class CoreHost:
    """Own one lazy Core and admit one request at a time per process."""

    def __init__(self, mode=None, factory=None):
        self.mode = config.BRAIN_CORE_BACKEND if mode is None else mode
        self.project_id = config.BRAIN_CORE_PROJECT_ID
        self._factory = self._build if factory is None else factory
        self._slot = Lock()
        self._state = Lock()
        self._active = None
        self._core = None
        self._closed = False
        self._idle_timer = None
        self._cancel_sent = None
        self._idle_owner = False

    def _build(self):
        from .core import ShaliniBrainCore

        settings = {}
        if self.mode in ("tools", "independent"):
            settings["tool_only"] = True
        elif self.mode == "qwen":
            settings["model_path"] = os.environ.get("SHALINI_GGUF_MODEL")
            if not settings["model_path"]:
                raise ValueError("Configure SHALINI_GGUF_MODEL for the Qwen backend.")
        elif self.mode in ("t1", "auto"):
            settings["t1_checkpoint"] = config.BRAIN_CORE_T1_CHECKPOINT
            settings["auto_backend"] = self.mode == "auto"
            if settings["auto_backend"] and self._active is not None:
                settings["startup_cancelled"] = self._active.cancelled
            if self.mode == "t1" and not settings["t1_checkpoint"]:
                raise ValueError("Configure BRAIN_CORE_T1_CHECKPOINT for the T1 backend.")
        else:
            raise ValueError("Select tools, independent, qwen, t1 or auto.")
        settings["defer_model"] = True
        return ShaliniBrainCore(project_id=self.project_id, **settings)

    def submit(self, request, *, settle_cancelled=False):
        def failure(category, status="FAILED"):
            return {"request_id": request.request_id, "task_id": request.request_id,
                    "source": request.source, "selected_backend": self.mode, "requested_backend": self.mode,
                    "actual_backend": None, "fallback_used": False, "fallback_reason": None,
                    "generation_status": "cancelled" if status == "CANCELLED" else "error",
                    "task_status": status,
                    "verification_status": "NOT_PERFORMED", "failure": category}

        if not self._slot.acquire(blocking=False):
            with self._state:
                previous = self._active
                same_cancelled_session = (previous is not None
                                          and previous.session_id == request.session_id
                                          and previous.cancelled.is_set())
            # A new voice turn can arrive while its cancelled predecessor is unwinding.
            remaining = request.timeout_seconds - (monotonic() - request.issued_at)
            wait = min(1.0, remaining) if settle_cancelled and same_cancelled_session else 0
            if not self._slot.acquire(timeout=max(0, wait)):
                return failure("busy")
        try:
            with self._state:
                if self._closed:
                    return failure("closed")
                if self._idle_timer is not None:
                    self._idle_timer.cancel()
                    self._idle_timer = None
                self._active = request
            if request.cancelled.is_set():
                return failure("cancelled", "CANCELLED")
            if request.model_preference not in (None, self.mode):
                return failure("backend_preference_mismatch")
            if self._core is None:
                try:
                    self._core = self._factory()
                except Exception:
                    if request.cancelled.is_set():
                        return failure("cancelled", "CANCELLED")
                    return failure("backend_startup_failed")
            if request.cancelled.is_set():
                return failure("cancelled", "CANCELLED")
            return {"selected_backend": self.mode, "fallback_used": False, **self._core.submit(request),
                    "requested_backend": self.mode}
        finally:
            cleanup=None
            try:
                with self._state:
                    self._active = None
                    if self._closed and self._core is not None:
                        cleanup=self._core
                    elif self._core is not None and self._core.model_idle_seconds:
                        timer = Timer(self._core.model_idle_seconds, self._unload_idle)
                        timer.daemon = True
                        self._idle_timer = timer
                        timer.start()
                if cleanup is not None:
                    cleanup.close()
                    with self._state:
                        if self._core is cleanup:self._core=None
            finally:
                self._slot.release()

    def _unload_idle(self):
        if not self._slot.acquire(blocking=False):return
        core=None
        try:
            with self._state:
                if self._idle_timer is current_thread() and self._core is not None:
                    self._idle_timer=None;core=self._core;self._idle_owner=True
            if core is not None:core.unload_idle_model()
        finally:
            try:
                with self._state:cleanup=core is not None and self._closed
                if cleanup:
                    core.close()
                    with self._state:
                        if self._core is core:self._core=None
            finally:
                with self._state:self._idle_owner=False
                self._slot.release()

    def cancel(self, request):
        request.cancelled.set()
        core=None
        with self._state:
            if self._active is request and self._core is not None and self._cancel_sent is not request:
                self._cancel_sent=request
                core=self._core
        if core is not None:core.cancel_task(request.request_id)

    def cancel_session(self, session_id):
        with self._state:
            active = self._active
        if active is not None and active.session_id == session_id:
            self.cancel(active)

    def close(self):
        active,core=None,None
        with self._state:
            if self._closed:return
            self._closed = True
            if self._idle_timer is not None:
                self._idle_timer.cancel()
                self._idle_timer = None
            if self._active is not None:
                active=self._active
            elif self._core is not None and not self._idle_owner:
                core=self._core
        if active is not None:self.cancel(active)
        elif core is not None:
            core.close()
            with self._state:
                if self._core is core:self._core=None

    def progress(self, session_id):
        active, core = self._active, self._core
        if active is None or active.session_id != session_id or core is None:
            return ""
        progress = core.task_progress(active.request_id)
        if progress is None:
            return ""
        stage, step = progress
        label = stage.removeprefix("WORKFLOW_").replace("_", " ").lower()
        return f"Task {active.request_id}: {'step ' + str(step) + ' · ' if step else ''}{label}"


class UnifiedSession:
    def __init__(self, host, source, confirm=terminal_confirm, *, history_channel=None, require_typed_writes=False,
                 on_progress=None):
        self.host = host
        self.source = source
        self.session_id = uuid4().hex
        self.confirm = confirm
        self.history_channel = history_channel
        self.require_typed_writes = require_typed_writes
        self.on_progress = on_progress

    def request(self, text, lang=None):
        return BrainRequest(text, self.source, self.session_id, language=lang,
                            project_root=config.STRICT_WRITE_PROJECT_ROOT, confirm=self.confirm,
                            history_channel=self.history_channel, require_typed_writes=self.require_typed_writes,
                            on_progress=self.on_progress)

    @staticmethod
    def render(result):
        if "plan_version" in result:
            return result["response"]
        if result["task_status"] == "COMPLETED":
            response = result.get("response", "")
            if result.get("context_reduced"):
                response += "\n[Some prior context was omitted to fit the model.]"
            if (result.get("source") == "text" and result.get("verification_status") == "NOT_PERFORMED"
                    and result.get("execution_mode") in ("GGUF_NEURAL", "RESEARCH_TRANSFORMER")):
                response = response or "The model returned no text."
                if result.get("model_id"):
                    fallback = " · Auto fallback from T1" if result.get("fallback_used") else ""
                    response += f'\n[Backend: {result["model_id"]}{fallback}]'
                return f"{response}\n[Model response · unverified]"
            return response
        if result.get("verification_status") == "VERIFIED":
            return "The file write committed, but I could not finish recording the task."
        if result.get("failure") == "commit_outcome_unknown":
            return "I could not confirm the write. Inspect the file before trying again."
        reason = result.get("failure", result["task_status"])
        if reason == "ContextBudgetError":
            return "The required prompt exceeds this model's context budget. Shorten the request."
        if reason == "typed_write_required":
            return 'No file was written. Use /write {"path":"note.txt","content":"exact text"} to request approval.'
        if reason in ("invalid_command", "unknown_command"):
            return f"I hit a snag, boss — {reason}. Use /help for command syntax."
        if reason == "clarification_required":
            return "Please specify at least one supported task step and its expected result. See /help."
        if reason in ("invalid_plan_json", "invalid_plan", "invalid_step", "invalid_step_arguments",
                      "unsupported_operation", "invalid_calculation"):
            return f"Task blocked — {reason}. Use /help for the supported operations and arguments."
        if reason == "backend_startup_failed":
            return "Local model startup failed. Check the configured model and try again."
        if reason == "ModelBusyError":
            return "Another SHALINI window or terminal owns the local model. Close it and retry."
        if reason == "BudgetExceededError":
            return "The local model exceeded the RAM budget. Free memory and retry."
        return f"I hit a snag, boss — {reason}."

    def handle(self, text, lang=None):
        return self.render(self._submit_scoped(self.request(text, lang)))

    def _submit_scoped(self,request,**kwargs):
        from .contracts import BrainRequest as TypedRequest,RequestMetadata,ModelSelection,ContextLimits
        from .contracts.api import CancellationToken
        from .execution_scope import execution_scope
        typed=TypedRequest(RequestMetadata(request.request_id,request.session_id,self.host.project_id,'local_operator',request.request_id),
                           request.content,request.issued_at+request.timeout_seconds,ModelSelection(self.host.mode),
                           ContextLimits(1024,128),CancellationToken(request.cancelled),request.source,request.project_root)
        with execution_scope(typed):return self.host.submit(request,**kwargs)

    async def handle_async(self, text, lang=None):
        request = self.request(text, lang)
        try:
            return self.render(await asyncio.to_thread(self._submit_scoped, request, settle_cancelled=True))
        except asyncio.CancelledError:
            self.host.cancel(request)
            raise

    def cancel_pending(self):
        self.host.cancel_session(self.session_id)

    def task_progress(self):
        return self.host.progress(self.session_id)


_host = None
_host_lock = Lock()


def application_session(source, *, plain_legacy=False, history_channel=None, on_progress=None):
    global _host
    if not config.BRAIN_CORE_ENABLED:
        from .legacy_runtime import build_legacy
        if plain_legacy:
            from .agent import Agent

            return build_legacy(Agent,source)
        from agents.orchestrator import Orchestrator

        return build_legacy(Orchestrator,source)
    with _host_lock:
        if _host is None:
            _host = CoreHost()
            atexit.register(_host.close)
        return UnifiedSession(_host, source, history_channel=history_channel, require_typed_writes=source == "text",
                              on_progress=on_progress)


def close_application():
    from . import legacy_runtime
    report=legacy_runtime.shutdown(.25)
    from .worker_supervisor import supervisor
    pending_reads = supervisor.shutdown(.25)
    if pending_reads:
        from .contracts.lifecycle_runtime import ShutdownReport
        report = ShutdownReport(tuple(sorted(set(report.unsettled_requests) | set(pending_reads))),
                                report.live_threads + ('disposable_read_workers',))
    with _host_lock:host=_host
    if host is not None:
        try:host.close()
        except Exception:
            host._cleanup_failure='core_cleanup_failed'
        with host._state:
            pending=host._core is not None
            active=host._active
        if pending:
            from .contracts.lifecycle_runtime import ShutdownReport
            request_id=active.request_id if active is not None else 'core_cleanup'
            report=ShutdownReport(tuple(sorted(set(report.unsettled_requests)|{request_id})),report.live_threads)
    return report
