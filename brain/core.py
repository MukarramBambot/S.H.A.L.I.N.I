"""SHALINI Brain V1 — Central Core Controller.
Exposes a unified, stable API integrating Inference, Cognition, Knowledge,
Research, Coding, and Resource Governance.
"""

from typing import Callable, Dict, Any, Optional
from collections import OrderedDict
from dataclasses import replace
from hashlib import sha256
import os
import json
from pathlib import Path
from threading import Lock
from time import monotonic

from .inference.cpu_runtime import CPURuntimeAdapter
from .inference.interface import ModelConfig
from .inference.llama_backend import LlamaBackend, LlamaBackendError
from .cognition.reasoning import CognitiveController, authorize_read_only_tool
from .cognition.task_router import route_task
from .cognition.task_state import TASK_STATUSES, TaskRun, TaskStopped
from .cognition.workflow import Observation, PlanError, parse_plan
from .knowledge.project_memory import ProjectMemory
from .knowledge.memory_manager import MemoryManager
from .knowledge.sqlite_store import BrainSQLiteStore, TaskJournalConflict
from .resources.profiles import get_profile, ResourceProfile
from .resources.monitor import ResourceMonitor
from .resources.budget import BudgetExceededError, ResourceBudget
from .request import BrainRequest
from .research.search import InternetResearchEngine
from .coding.repository_map import RepositoryMapper
from .coding.code_cache import CodeCacheIndex


_DIRECT_READ_TOOLS = {
    "what time is it": "get_time",
    "get_time": "get_time",
    "get_system_info": "get_system_info",
}


class ShaliniBrainCore:
    """Master Brain V1 Controller.

    Decoupled from Ollama and cloud APIs, operating CPU-first on low-end hardware.
    """

    def __init__(
        self, project_id: str = "shalini_default", profile_name: Optional[str] = None, *,
        model_path: Optional[str] = None, llama_server: Optional[str] = None,
        model_sha256: Optional[str] = None, store: Optional[BrainSQLiteStore] = None,
        tool_only: bool = False,
        t1_checkpoint: Optional[str] = None,
        auto_backend: bool = False,
        startup_cancelled=None,
        defer_model=False,
        computer=None,
    ):
        self.profile: ResourceProfile = get_profile(profile_name)
        self.monitor = ResourceMonitor()
        self.budget = ResourceBudget(self.profile)
        self.store = store if store is not None else BrainSQLiteStore()
        self.memory = ProjectMemory(project_id, self.store)
        self.memories = MemoryManager(self.store, project_id)
        self.tool_only = tool_only
        self.computer = computer
        self._task_lock = Lock()
        self._active_task = None
        self._unloading_model = False
        self._conversations = OrderedDict()
        self.research_engine = InternetResearchEngine()
        
        if (tool_only and (t1_checkpoint or auto_backend)) or (t1_checkpoint and model_path and not auto_backend):
            raise ValueError("Choose one inference mode.")
        self.code_cache = CodeCacheIndex(self.store)
        qwen_path = None if tool_only else model_path or os.environ.get("SHALINI_GGUF_MODEL")
        self.requested_backend = ("auto" if auto_backend else "t1" if t1_checkpoint else
                                  "tools" if tool_only else "qwen" if qwen_path else "legacy")
        self.fallback_reason = None
        self._selection = (t1_checkpoint, qwen_path, llama_server, model_sha256)
        self._pending_model = bool(defer_model and self.requested_backend in ("t1", "qwen", "auto"))
        self.inference_error = None
        self.inference_monitor = None
        self._llama_config = None
        self.backend = CPURuntimeAdapter()
        if not self._pending_model:
            self._activate_model(startup_cancelled)
        self.cognitive_controller = CognitiveController(self.backend, self.memory, self.code_cache, self.memories)

    def _activate_model(self, startup_cancelled=None, timeout=120):
        from .inference.shalini_t1_backend import T1StartupError

        t1_checkpoint, qwen_path, llama_server, model_sha256 = self._selection
        prefer_t1 = self.requested_backend in ("t1", "auto")
        self.fallback_reason = None
        deadline = monotonic() + timeout
        try:
            try:
                self._load_backend(t1_checkpoint if prefer_t1 else qwen_path, prefer_t1=prefer_t1,
                                   llama_server=llama_server, model_sha256=model_sha256,
                                   cancelled=startup_cancelled, timeout=timeout)
            except T1StartupError:
                if (self.requested_backend != "auto" or not qwen_path
                        or (startup_cancelled is not None and startup_cancelled.is_set())):
                    raise
                remaining = deadline - monotonic()
                if remaining <= 0:
                    raise TimeoutError("Local model startup deadline expired.")
                self.backend.unload()
                self.fallback_reason = "t1_startup_failed"
                self._load_backend(qwen_path, prefer_t1=False, llama_server=llama_server,
                                   model_sha256=model_sha256, cancelled=startup_cancelled, timeout=remaining)
        except BaseException:
            self.budget.lease.release()
            raise
        if self.inference_error:
            self.budget.lease.release()

    def _load_backend(self, model_path, *, prefer_t1, llama_server, model_sha256, cancelled, timeout):
        if prefer_t1:
            from .inference.shalini_t1_backend import T1Backend
            self.backend = T1Backend()
        elif model_path:
            self.backend = LlamaBackend(llama_server or os.environ.get("SHALINI_LLAMA_SERVER", "llama-server"))
        else:
            self.backend = CPURuntimeAdapter()
        cfg = ModelConfig(
            model_name=os.path.basename(model_path) if model_path else "SHALINI-Brain-V1",
            model_path=model_path,
            context_window=1024 if prefer_t1 else 2048 if model_path and self.profile.name == "ECO" else self.profile.context_tokens,
            max_tokens=32 if prefer_t1 else self.budget.allocate_tokens(256) if model_path else self.profile.max_generation_tokens,
            extra_params={
                "n_threads": 4 if self.profile.name == "ECO" and not prefer_t1 else self.profile.cpu_threads,
                "load_cancelled": cancelled,
                "load_timeout_seconds": timeout,
                "graph_decode": prefer_t1,
                "batch_size": 128 if self.profile.name == "LOW-END" else 256,
                "sha256": model_sha256 or os.environ.get("SHALINI_GGUF_SHA256"),
            },
        )
        if model_path:
            # llama.cpp uses the model's end-of-generation tokens.
            cfg.stop_sequences = []
        self.inference_error = None
        self.inference_monitor = None
        self._llama_config = cfg if isinstance(self.backend, LlamaBackend) else None
        try:
            if model_path:
                self.budget.admit_model("t1" if prefer_t1 else "qwen", model_path)
            if not self.tool_only:
                self.backend.load(cfg)
        except LlamaBackendError as exc:
            self.inference_error = str(exc)
        pid = self.backend.health().get("pid")
        if pid is not None:
            self.inference_monitor = ResourceMonitor(pid)
        
    def _model_identity(self):
        health = self.backend.health()
        return {"requested_backend": self.requested_backend, "actual_backend": health["backend_type"],
                "model_id": health.get("model_name"), "model_version": health.get("model_version"),
                "fallback_used": self.fallback_reason is not None, "fallback_reason": self.fallback_reason}

    def ask(
        self, prompt: str, *, authorized_tool: Optional[str] = None, timeout_seconds: float = 120,
        max_tokens: int = 256, tool_calls: int = 1, _request: BrainRequest | None = None,
    ) -> Dict[str, Any]:
        """Run one bounded task and persist metadata-only checkpoints."""
        identity = {"task_id": _request.request_id, "cancelled": _request.cancelled} if _request else {}
        task = TaskRun(self.store, self.memory.project_id, timeout_seconds, max_tokens, tool_calls, **identity)
        with self._task_lock:
            if self._active_task is not None:
                raise RuntimeError("This Brain Core already has an active task.")
            self._active_task = task
        result = None
        try:
            task.checkpoint("UNDERSTAND")
            result = self._ask(prompt, authorized_tool, task, _request)
            state = result.get("task_status", "COMPLETED")
            workflow = "plan_version" in result
            committed = result.get("verification_status") == "VERIFIED"
            uncertain = result.get("failure") == "commit_outcome_unknown"
            if not (committed or workflow or uncertain):
                task.checkpoint("REMEMBER")
            with self._task_lock:
                if not (committed or workflow or uncertain):
                    task.remaining()
                details = None if not workflow else {
                    "verification_status": result["verification_status"],
                    "recovery": result["recovery"],
                }
                if result.get("execution_mode") in ("GGUF_NEURAL", "RESEARCH_TRANSFORMER"):
                    identity = self._model_identity()
                    result.update(identity)
                    details = {**(details or {}), "inference": identity}
                task.checkpoint("RESPOND", state, result.get("failure"), details=details)
                if _request is not None and state == "COMPLETED" and not result.get("tool_result"):
                    self._remember_conversation(_request, result)
                self._active_task = None
            return {**result, "task_id": task.task_id, "task_status": state}
        except (Exception, KeyboardInterrupt) as exc:
            if isinstance(exc, BudgetExceededError) and self.budget.lease.held:
                self.close()
                self._pending_model = True
            if isinstance(exc, KeyboardInterrupt):
                if _request is None:
                    raise
                task.cancelled.set()
            failure = {"TaskJournalConflict": "duplicate_or_closed_task",
                       "T1StartupError": "backend_startup_failed"}.get(type(exc).__name__, type(exc).__name__)
            try:
                task.remaining()
            except TaskStopped as stopped:
                failure = str(stopped)
            state = failure if failure in ("CANCELLED", "DEADLINE_EXCEEDED") else "FAILED"
            if result is not None and "plan_version" in result:
                recovery = result["recovery"]
                if any(step["committed"] for step in result["steps"]):
                    recovery = "reconcile_before_retry"
                try:
                    task.checkpoint("STOP", "INCOMPLETE", "workflow_checkpoint_failed",
                                    details={"recovery": recovery,
                                             "verification_status": result["verification_status"]})
                except Exception:
                    pass  # The previous durable stage remains available for inspection.
                return {**result, "task_id": task.task_id, "task_status": "INCOMPLETE",
                        "failure": "workflow_checkpoint_failed", "recovery": recovery,
                        "response": result["response"] + "\nCould not record the final outcome. Inspect task status."}
            if task.index or state != "FAILED":
                try:
                    task.checkpoint("STOP", state, failure)
                except Exception:
                    if _request is None:
                        raise
            if _request is not None and result and result.get("verification_status") == "VERIFIED":
                return {**result, "task_id": task.task_id, "task_status": "INCOMPLETE",
                        "failure": "write_committed_checkpoint_failed"}
            if state != "FAILED":
                return {"task_id": task.task_id, "task_status": state, "failure": failure}
            if _request is not None:
                return {"task_id": task.task_id, "task_status": "FAILED", "failure": failure}
            raise
        finally:
            with self._task_lock:
                if self._active_task is task:
                    self._active_task = None

    def cancel_task(self, task_id: str) -> bool:
        with self._task_lock:
            task = self._active_task
            if task is None or task.task_id != task_id:
                return False
            task.cancelled.set()
            cancel = getattr(self.backend, "cancel", None)
            if cancel is not None:
                cancel()
            return True

    def recover_task(self, task_id: str) -> Optional[Dict[str, Any]]:
        """Read the last durable stage. Incomplete work requires a fresh submission."""
        try:
            history = self.store.task_history(self.memory.project_id, task_id)
            if any(not isinstance(row["state_snapshot"], dict) or
                   not isinstance(row["state_snapshot"].get("status"), str) or
                   row["state_snapshot"]["status"] not in TASK_STATUSES or
                   not isinstance(row["state_snapshot"].get("details", {}), dict) for row in history):
                raise ValueError("Invalid journal snapshot")
        except (ValueError, TypeError):
            return {"task_id": task_id, "task_status": "BLOCKED", "failure": "journal_corrupt",
                    "recovery": "reconcile_before_retry", "history": []}
        if not history:
            return None
        last = history[-1]["state_snapshot"]
        status = last["status"]
        active = task_id == self.active_task_id
        unresolved_write = False
        for row in history:
            details = row["state_snapshot"].get("details", {})
            if details.get("operation") != "write":
                continue
            if row["step_name"] == "WORKFLOW_EXECUTING":
                unresolved_write = True
            elif row["step_name"] == "WORKFLOW_OBSERVED":
                unresolved_write = details.get("committed", False) or details.get("failure") == "commit_outcome_unknown"
            elif row["step_name"] == "WORKFLOW_VERIFIED":
                unresolved_write = False
        recovery = last.get("details", {}).get("recovery", "inspection_only")
        incomplete_proposal = status == "IN_PROGRESS" and history[-1]["step_name"] == "ACT_PROPOSAL"
        if (unresolved_write or incomplete_proposal or last.get("failure") == "commit_outcome_unknown") and not active:
            recovery = "reconcile_before_retry"
        return {
            "task_id": task_id,
            "task_status": "INCOMPLETE" if status == "IN_PROGRESS" and not active else status,
            "failure": last.get("failure"),
            "recovery": recovery,
            "history": history,
        }

    @property
    def active_task_id(self) -> Optional[str]:
        with self._task_lock:
            return self._active_task.task_id if self._active_task is not None else None

    def task_progress(self, task_id):
        task = self._active_task
        return task.progress if task is not None and task.task_id == task_id else None

    def submit(self, request: BrainRequest):
        """Structured application boundary. The existing ask API remains available."""
        if not isinstance(request.content, str) or not request.content.strip() or len(request.content) > 4096:
            result = {"task_status": "FAILED", "failure": "invalid_input"}
        elif request.source not in ("text", "voice"):
            result = {"task_status": "FAILED", "failure": "invalid_source"}
        elif monotonic() - request.issued_at >= request.timeout_seconds:
            result = {"task_status": "DEADLINE_EXCEEDED", "failure": "DEADLINE_EXCEEDED"}
        else:
            try:
                result = self.ask(
                    request.content, timeout_seconds=request.timeout_seconds - (monotonic() - request.issued_at),
                    max_tokens=request.max_tokens,
                    tool_calls=request.tool_calls, _request=request,
                    authorized_tool=_DIRECT_READ_TOOLS.get(request.content.strip().lower().rstrip("?.")),
                )
            except Exception as exc:
                result = {"task_status": "FAILED", "failure": type(exc).__name__}
        status = result.get("task_status")
        outcome = status
        if status == "COMPLETED":
            outcome = ("COMPLETED_VERIFIED" if result.get("verification_status") == "VERIFIED"
                       else "COMPLETED_UNVERIFIED")
        return {
            "request_id": request.request_id, "task_id": request.request_id, "source": request.source,
            "project_id": self.memory.project_id, "verification_status": "NOT_PERFORMED",
            **self._model_identity(), "generation_status": (
                "generated" if result.get("execution_mode") in ("GGUF_NEURAL", "RESEARCH_TRANSFORMER")
                else "cancelled" if status == "CANCELLED" else "error" if result.get("failure") else "not_requested"
            ),
            "backend": self.backend.health()["backend_type"], "task_outcome": outcome, **result,
        }

    def _instruction(self, request):
        if request is None:
            return ""
        import config

        instruction = ""
        if request.language and request.language in ("en", "hi", "kn", "ta", "te", "ml", "bn", "mr", "gu", "pa"):
            instruction = f"\nReply in the user's language ({request.language})."
        if config.STRICT_WRITE_TEXT_FILE and request.project_root and request.confirm and request.tool_calls:
            instruction += (
                '\nFor a requested file write, direct the user to the explicit /write command.'
                if request.require_typed_writes else
                '\nFor a user-requested file write, propose one JSON object with keys "tool" and "arguments".'
                ' The only supported tool is "write_text_file". Its arguments are "path" and "content".'
            )
        return instruction

    def _application_result(self, result, request, task, strict_at_start):
        text = result["response"].strip()
        if request.require_typed_writes and text.startswith(("{", "```")) and '"tool"' in text:
            return {"task_status": "FAILED", "failure": "typed_write_required"}
        if text.startswith("{") and '"tool"' in text:
            import config
            from tools.strict_write import TOOL, WriteRejected, _unique_object

            try:
                proposal = json.loads(text, object_pairs_hook=_unique_object)
            except (ValueError, WriteRejected, RecursionError):
                return {"task_status": "FAILED", "failure": "invalid_proposal"}
            if (type(proposal) is not dict or proposal.keys() != {"tool", "arguments"}
                    or proposal["tool"] != TOOL or not task.tool_calls or not strict_at_start
                    or not config.STRICT_WRITE_TEXT_FILE):
                return {"task_status": "FAILED", "failure": "tool_not_authorized"}
            return {**result, **self._write_proposal(proposal["arguments"], request, task)}
        return result

    def _file_scope(self, request, task):
        import config
        from tools.strict_write import WriteContext, WriteRejected

        if not task.tool_calls or not config.STRICT_WRITE_TEXT_FILE:
            raise WriteRejected("tool_not_authorized")
        project = self.store.get_project(self.memory.project_id)
        registered = project.get("root_path") if project else None
        if registered and (not request.project_root or Path(registered) != Path(request.project_root)):
            raise WriteRejected("project_scope_mismatch")

        def scope_current():
            task.remaining()
            return config.STRICT_WRITE_TEXT_FILE and config.STRICT_WRITE_PROJECT_ROOT == request.project_root

        return WriteContext(request.project_root, task.task_id, request.source, task.cancelled, scope_current)

    def _write_proposal(self, arguments, request, task):
        from tools.registry import dispatch_strict_write
        from tools.strict_write import WriteRejected

        try:
            context = self._file_scope(request, task)
        except WriteRejected as exc:
            return {"response": "", "task_status": "FAILED", "failure": exc.category}
        task.checkpoint("AUTHORIZE_PROPOSAL")
        task.checkpoint("ACT_PROPOSAL")
        action = dispatch_strict_write(arguments, context, request.confirm)
        if action["status"] == "verified":
            return {"response": "File write verified.", "tool_result": action,
                    "verification_status": "VERIFIED"}
        return {"response": "", "task_status": "FAILED", "tool_result": action,
                "failure": action["error"], "verification_status": "FAILED"}

    def _read_scoped_text(self, context, target):
        from tools.strict_write import WriteRejected, _writer

        if not context.scope_current():
            raise WriteRejected("project_scope_mismatch")
        return _writer().read_text(target)

    def _workflow(self, raw, request, task):
        import config
        from tools.registry import dispatch_strict_write
        from tools.strict_write import WriteRejected, prepare_request

        try:
            seconds = config.BRAIN_WORKFLOW_STEP_SECONDS
            if type(seconds) is not int or not 1 <= seconds <= 120:
                raise PlanError("invalid_workflow_budget")
            plan = parse_plan(raw, max_steps=config.BRAIN_WORKFLOW_MAX_STEPS,
                              max_file_calls=config.BRAIN_WORKFLOW_MAX_FILE_CALLS)
            targets = {}
            for step in plan.steps:
                if step.operation in ("read", "write"):
                    context = self._file_scope(request, task)
                    arguments = {"path": step.arguments["path"], "content": step.arguments.get("content", "")}
                    targets[step.step_id] = prepare_request(arguments, context).target
        except (PlanError, WriteRejected) as exc:
            reason = str(exc) if isinstance(exc, PlanError) else exc.category
            return {"task_status": "BLOCKED", "failure": reason}

        task.checkpoint("WORKFLOW_PLAN", details={"version": plan.version, "steps": len(plan.steps)})
        steps = []
        failure = None
        recovery = "inspection_only"
        for step in plan.steps:
            metadata = {"step_id": step.step_id, "operation": step.operation, "proposal": step.identity()}
            committed = False
            observing = False
            try:
                task.start_step_budget(seconds)
                task.checkpoint("WORKFLOW_READY", details=metadata)
                if request.on_progress:
                    request.on_progress(f"Task {task.task_id}: step {step.step_id}/{len(plan.steps)} ({step.operation}).")
                if step.operation == "write":
                    context = self._file_scope(request, task)
                    task.checkpoint("WORKFLOW_WAITING_AUTHORIZATION", details=metadata)
                    observing = True
                    if request.on_progress:
                        request.on_progress("Waiting for trusted authorization.")

                    def confirm(tool, preview, source):
                        if request.confirm is None or request.confirm(tool, preview, source) is not True:
                            return False
                        task.checkpoint("WORKFLOW_EXECUTING", details={**metadata, "approval": "granted"})
                        return True

                    action = dispatch_strict_write(step.arguments, context, confirm)
                    committed = action["status"] == "verified"
                    observation = Observation("ntfs_commit_reported" if committed else None,
                                              action.get("error"), committed)
                else:
                    task.checkpoint("WORKFLOW_EXECUTING", details=metadata)
                    observing = True
                    if step.operation == "read":
                        value = self._read_scoped_text(self._file_scope(request, task), targets[step.step_id])
                    else:
                        value = route_task(step.arguments["expression"]).response
                    observation = Observation(sha256(value.encode("utf-8")).hexdigest())
                task.checkpoint("WORKFLOW_OBSERVED", details={
                    **metadata, "evidence": observation.evidence,
                    "failure": observation.failure, "committed": observation.committed,
                }, after_effect=True)
                observing = False
                failure = observation.failure
                if failure == "commit_outcome_unknown":
                    recovery = "reconcile_before_retry"
                else:
                    task.remaining()
                if failure is None:
                    if committed:
                        value = self._read_scoped_text(self._file_scope(request, task), targets[step.step_id])
                    if value != step.expected:
                        failure = "verification_mismatch"
                    else:
                        task.checkpoint("WORKFLOW_VERIFIED", details={
                            **metadata, "evidence": sha256(value.encode("utf-8")).hexdigest(),
                            "method": {"write": "scoped_readback", "read": "expected_text",
                                       "calculate": "expected_calculation"}[step.operation],
                        })
            except (TaskStopped, WriteRejected, OSError, UnicodeError) as exc:
                failure = str(exc) if isinstance(exc, TaskStopped) else getattr(exc, "category", "read_failed")
                if observing:
                    task.checkpoint("WORKFLOW_OBSERVED", details={**metadata, "failure": failure,
                                    "committed": committed}, after_effect=True)
            if committed and failure:
                recovery = "reconcile_before_retry"
            steps.append({**metadata, "status": "VERIFIED" if failure is None else "STOPPED",
                          "failure": failure, "committed": committed})
            if failure is not None:
                break

        verified = failure is None and len(steps) == len(plan.steps)
        status = "COMPLETED" if verified else {
            "CANCELLED": "CANCELLED", "cancelled": "CANCELLED", "approval_denied": "BLOCKED",
            "DEADLINE_EXCEEDED": "DEADLINE_EXCEEDED",
        }.get(failure, "FAILED")
        lines = [f"Task {task.task_id}: {sum(step['status'] == 'VERIFIED' for step in steps)}/{len(plan.steps)} steps verified."]
        for item in steps:
            state = item["failure"] or "verified"
            if item["committed"]:
                state += " (write committed)"
            lines.append(f"{item['step_id']}. {item['operation']}: {state}")
        if recovery == "reconcile_before_retry":
            lines.append("Inspect the external state before submitting a new task.")
        return {"plan_version": plan.version, "steps": steps, "task_status": status, "failure": failure,
                "response": "\n".join(lines), "verification_status": "VERIFIED" if verified else "FAILED",
                "recovery": recovery, "execution_mode": "DETERMINISTIC", "tool_result": "workflow"}

    def _typed_command(self, request, task):
        from tools.strict_write import WriteRejected, _unique_object, _writer, prepare_request

        command, _, argument = request.content.strip().partition(" ")
        result = {"execution_mode": "DETERMINISTIC"}
        try:
            if command == "/help" and not argument:
                response = ('/write {"path":"note.txt","content":"exact text"}\n'
                            '/read {"path":"note.txt"}\n'
                            '/remember {"title":"project label","content":"the label is amber"}\n'
                            '/recall project label\n'
                            '/correct {"id":"MEMORY_ID","content":"corrected text"}\n/forget MEMORY_ID\n'
                            '/clear-history\n'
                            '/task {"steps":[{"operation":"calculate","arguments":{"expression":"6 * 7","expected":"42"}}]}\n'
                            '/task-status TASK_ID')
            elif command == "/task" and argument:
                return self._workflow(argument, request, task)
            elif command == "/task-status" and argument:
                saved = self.recover_task(argument)
                if saved is None:
                    response = "No such project task."
                else:
                    response = f"Task {argument}: {saved['task_status']}. Recovery: {saved['recovery']}."
                    for row in saved["history"]:
                        details = row["state_snapshot"].get("details", {})
                        if row["step_name"] in ("WORKFLOW_OBSERVED", "WORKFLOW_VERIFIED"):
                            response += f"\nStep {details.get('step_id')}: {row['step_name']}"
                            if details.get("committed"):
                                response += " (write committed)"
                    if saved.get("failure"):
                        response += f"\n{saved['failure']}"
            elif command == "/write" and argument:
                return {**result, **self._write_proposal(argument, request, task)}
            elif command == "/read" and argument:
                data = json.loads(argument, object_pairs_hook=_unique_object)
                if type(data) is not dict or data.keys() != {"path"}:
                    raise ValueError("Expected path")
                context = self._file_scope(request, task)
                target = prepare_request({**data, "content": ""}, context).target
                task.checkpoint("AUTHORIZE")
                task.checkpoint("ACT")
                response = self._read_scoped_text(context, target)
            elif command == "/remember" and argument:
                data = json.loads(argument, object_pairs_hook=_unique_object)
                if type(data) is not dict or data.keys() != {"title", "content"}:
                    raise ValueError("Expected title and content")
                task.checkpoint("ACT")
                record = self.memories.save("semantic", data["title"], data["content"], "user_text",
                                            verified=True, task_id=task.task_id)
                response = f"Saved project memory {record.memory_id}."
            elif command == "/recall" and argument:
                records = self.memories.search(argument)
                response = "\n".join(f'{r["entity_id"]} {r["title"]}: {r["content"]}' for r in records)
                response = response or "No matching project memory."
            elif command == "/correct" and argument:
                data = json.loads(argument, object_pairs_hook=_unique_object)
                if type(data) is not dict or data.keys() != {"id", "content"} or not isinstance(data["id"], str):
                    raise ValueError("Expected a memory ID and corrected content")
                task.checkpoint("ACT")
                corrected = self.memories.correct(data["id"], data["content"], task.task_id)
                response = f'Corrected project memory {data["id"]}.' if corrected else "No such project memory."
            elif command == "/forget" and argument:
                task.checkpoint("ACT")
                response = "Forgot project memory." if self.memories.delete(argument) else "No such project memory."
            elif command == "/clear-history" and not argument:
                task.checkpoint("ACT")
                if request.history_channel:
                    self.store.clear_text_turns(self.memory.project_id, request.history_channel)
                self._conversations.pop(request.session_id, None)
                response = "Cleared this chat history."
            else:
                return {**result, "task_status": "FAILED", "failure": "unknown_command"}
        except WriteRejected as exc:
            return {**result, "task_status": "FAILED", "failure": exc.category}
        except (ValueError, RecursionError):
            return {**result, "task_status": "FAILED", "failure": "invalid_command"}
        except OSError:
            return {**result, "task_status": "FAILED", "failure": "filesystem_error"}
        return {**result, "response": response, "tool_result": command}

    def _remember_conversation(self, request, result):
        # A generated answer can repeat recalled facts or source excerpts. Keeping
        # the turn out of recall prevents those copies outliving their source.
        if (result.get("execution_mode") == "UNAVAILABLE" or result.get("used_project_knowledge")
                or result.get("code_locators")):
            return
        if request.source == "text" and request.history_channel:
            if (result.get("execution_mode") in ("GGUF_NEURAL", "RESEARCH_TRANSFORMER")
                    and result["response"].strip() and '"tool"' not in result["response"]):
                self.store.append_text_turn(self.memory.project_id, request.history_channel,
                                            request.content, result["response"])
            return
        history = self._conversations.get(request.session_id, [])
        self._conversations[request.session_id] = [
            *history[-2:], {"role": "user", "content": request.content[:100]},
            {"role": "assistant", "content": result["response"][:100]},
        ]
        self._conversations.move_to_end(request.session_id)
        if len(self._conversations) > 16:
            self._conversations.popitem(last=False)

    def _conversation(self, request):
        if request.source == "text" and request.history_channel:
            turns = self.store.recent_text_turns(self.memory.project_id, request.history_channel)
            return [message for user, assistant in turns for message in (
                {"role": "user", "content": user}, {"role": "assistant", "content": assistant},
            )]
        return self._conversations.get(request.session_id, ())

    def _ask(self, prompt, authorized_tool, task, request=None):
        if request is not None and request.source == "text" and prompt.lstrip().startswith("/"):
            return self._typed_command(request, task)
        mem_before = self.monitor.snapshot()
        route = route_task(prompt, interpret_tool_result=authorized_tool is not None)
        if route.response is not None:
            result = {
                "response": route.response, "intent": route.intent, "route": route.kind,
                "execution_mode": "DETERMINISTIC" if route.kind == "deterministic" else "UNAVAILABLE",
            }
        else:
            if self.tool_only or (request is not None and authorized_tool is not None):
                if authorized_tool is not None:
                    if not task.tool_calls:
                        raise PermissionError("The task's tool budget is zero.")
                    task.checkpoint("AUTHORIZE")
                    tool = authorize_read_only_tool(authorized_tool)
                    task.checkpoint("ACT")
                    value = tool()
                    task.checkpoint("OBSERVE")
                    return {"response": value, "tool_result": value, "execution_mode": "DETERMINISTIC"}
                return {"response": "Language generation requires a configured transformer.",
                        "execution_mode": "UNAVAILABLE",
                        **({"task_status": "FAILED", "failure": "backend_unavailable"} if request else {})}
            if self._pending_model:
                task.checkpoint("LOAD_BACKEND")
                self._activate_model(task.cancelled, min(120, task.remaining()))
                if not self.inference_error:
                    self._pending_model = False
                    self.cognitive_controller.backend = self.backend
                    task.checkpoint("BACKEND_READY")
            if self.inference_error:
                if request is not None:
                    return {"task_status": "FAILED", "failure": "backend_startup_failed",
                            "execution_mode": "UNAVAILABLE"}
                raise LlamaBackendError(self.inference_error)
            if request is not None and self._llama_config and not self.backend.health()["loaded"]:
                task.checkpoint("LOAD_BACKEND")
                self.budget.admit_model("qwen", self._llama_config.model_path)
                cfg = replace(self._llama_config, extra_params={
                    **self._llama_config.extra_params, "load_timeout_seconds": min(120, task.remaining()),
                    "load_cancelled": task.cancelled,
                })
                self.inference_monitor = None
                try:
                    self.backend.load(cfg)
                except BaseException:
                    self.budget.lease.release()
                    raise
                pid = self.backend.health()["pid"]
                if pid is not None:
                    self.inference_monitor = ResourceMonitor(pid)
            def check_resources():
                inference_resources = self.inference_monitor.snapshot() if self.inference_monitor else {}
                self.budget.check_memory(inference_resources.get("process_ram_mb", 0.0))
            check_resources()
            if request is None:
                result = self.cognitive_controller.process(prompt, authorized_tool=authorized_tool, route=route,
                                                           task=task, check_resources=check_resources)
            else:
                import config

                strict = config.STRICT_WRITE_TEXT_FILE
                result = self.cognitive_controller.process(
                    prompt, route=route, task=task, instruction=self._instruction(request),
                    conversation=self._conversation(request),
                    check_resources=check_resources,
                )
                result = self._application_result(result, request, task, strict)
        mem_after = self.monitor.snapshot()
        result["resources"] = {
            "ram_before_mb": mem_before.get("process_ram_mb", 0.0),
            "ram_after_mb": mem_after.get("process_ram_mb", 0.0),
            "cpu_percent": mem_after.get("cpu_percent", 0.0),
            "profile": self.profile.name,
        }
        if self.inference_monitor is not None:
            result["resources"]["llama_server"] = self.inference_monitor.snapshot()
        return result

    def index_repository(self, directory_path: str) -> Dict[str, Any]:
        """Index a caller-selected repository into this project's existing store."""
        return self.code_cache.index_directory(self.memory.project_id, directory_path)

    def preview_computer_button(self, window: int, caption: str, expected_title: str):
        if self.computer is None:
            raise RuntimeError("Configure an optional allowlisted computer adapter first.")
        return self.computer.preview_button(window, caption, expected_title)

    def run_computer_action(self, approval_id: str, *, approved: bool, cancel=None):
        if self.computer is None:
            raise RuntimeError("Configure an optional allowlisted computer adapter first.")
        return self.computer.execute(approval_id, approved=approved, cancel=cancel)

    def lookup_project_knowledge(self, query: str, limit: int = 5) -> list:
        """Search the active project's local index without generation."""
        return self.memory.search_context(query, limit=max(1, min(limit, 20)))

    def read_project_file(self, relative_path: str) -> str:
        """Read up to 64 KiB from the active project's registered source tree."""
        project = self.store.get_project(self.memory.project_id)
        if not project or not project.get("root_path"):
            raise ValueError("Register a local project root before reading files.")
        root = Path(project["root_path"]).resolve(strict=True)
        relative = Path(relative_path)
        if relative.anchor:
            raise ValueError("Use a project-relative file path.")
        target = (root / relative).resolve(strict=True)
        if (not target.is_relative_to(root) or not target.is_file()
                or any(part.startswith(".") for part in target.relative_to(root).parts)):
            raise ValueError("Use a regular project file outside hidden directories.")
        with target.open("rb") as source:
            content = source.read(65537)
        if len(content) > 65536:
            raise ValueError("This file exceeds the 64 KiB direct-read limit.")
        return content.decode("utf-8")

    def close(self):
        self._unloading_model = True
        try:
            self.backend.unload()
        finally:
            self.budget.lease.release()
            self.inference_monitor = None
            self._unloading_model = False

    @property
    def model_idle_seconds(self):
        return self.profile.idle_timeout_seconds if self.budget.lease.held else None

    def unload_idle_model(self):
        self.close()
        self._pending_model = True

    def apply_reviewed_replacement(
        self, repository: str, relative_path: str, expected: str, replacement: str, *,
        approved: bool, verify: Callable[[], bool],
    ) -> Dict[str, Any]:
        return self.cognitive_controller.apply_reviewed_replacement(
            repository, relative_path, expected, replacement, approved=approved, verify=verify,
        )

    def research(self, topic: str) -> Dict[str, Any]:
        """Perform internet research on a given technical topic."""
        queries = self.research_engine.generate_search_queries(topic)
        return {"topic": topic, "generated_queries": queries, "engine": "InternetResearchEngine"}

    def map_repository(self, directory_path: str) -> Dict[str, Any]:
        """Generate an AST structural code map of the workspace."""
        files = RepositoryMapper.index_directory(directory_path, max_files=20)
        return {"directory": directory_path, "scanned_files_count": len(files), "outline": files}

    def status(self) -> Dict[str, Any]:
        """Return system health and resource metrics."""
        health = self.backend.health()
        active = self._active_task
        if self._unloading_model:
            state = "UNLOADING"
        elif active is not None and active.cancelled.is_set():
            state = "CANCELLING"
        elif active is not None and active.progress[0] in ("LOAD_BACKEND", "GENERATING"):
            state = "LOADING" if active.progress[0] == "LOAD_BACKEND" else "INFERENCING"
        elif self.inference_error:
            state = "FAILED"
        else:
            state = "READY" if health["loaded"] else "UNLOADED"
        return {
            "status": "ONLINE",
            "brain_version": "3.0.0",
            "profile": self.profile.name,
            "inference": {
                **health, "error": self.inference_error, "state": state, "exclusive": self.budget.lease.held,
                **({"execution_mode": "UNAVAILABLE"} if self.tool_only else {}),
            },
            "resources": self.monitor.snapshot(),
            "background_work_allowed": self.budget.can_start_background(),
        }
