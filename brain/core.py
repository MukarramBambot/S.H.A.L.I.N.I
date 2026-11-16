"""SHALINI Brain V1 — Central Core Controller.
Exposes a unified, stable API integrating Inference, Cognition, Knowledge,
Research, Coding, and Resource Governance.
"""

from typing import Callable, Dict, Any, Optional
from collections import OrderedDict
from dataclasses import replace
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
from .cognition.task_state import TaskRun, TaskStopped
from .knowledge.project_memory import ProjectMemory
from .knowledge.memory_manager import MemoryManager
from .knowledge.sqlite_store import BrainSQLiteStore
from .resources.profiles import get_profile, ResourceProfile
from .resources.monitor import ResourceMonitor
from .resources.budget import ResourceBudget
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
        self, project_id: str = "shalini_default", profile_name: str = "ECO", *,
        model_path: Optional[str] = None, llama_server: Optional[str] = None,
        model_sha256: Optional[str] = None, store: Optional[BrainSQLiteStore] = None,
        tool_only: bool = False,
        t1_checkpoint: Optional[str] = None,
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
        self._conversations = OrderedDict()
        self.research_engine = InternetResearchEngine()
        
        # Initialize inference backend
        if t1_checkpoint and (model_path or tool_only):
            raise ValueError("Choose one inference mode.")
        model_path = None if tool_only else t1_checkpoint or model_path or os.environ.get("SHALINI_GGUF_MODEL")
        if t1_checkpoint:
            from .inference.shalini_t1_backend import T1Backend
            self.backend = T1Backend()
        elif model_path:
            self.backend = LlamaBackend(llama_server or os.environ.get("SHALINI_LLAMA_SERVER", "llama-server"))
        else:
            self.backend = CPURuntimeAdapter()
        self.code_cache = CodeCacheIndex(self.store)
        cfg = ModelConfig(
            model_name=os.path.basename(model_path) if model_path else "SHALINI-Brain-V1",
            model_path=model_path,
            context_window=1024 if t1_checkpoint else 2048 if model_path and self.profile.name == "ECO" else self.profile.context_tokens,
            max_tokens=32 if t1_checkpoint else self.budget.allocate_tokens(256) if model_path else self.profile.max_generation_tokens,
            extra_params={
                "n_threads": 4 if self.profile.name == "ECO" else self.profile.cpu_threads,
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
                self.budget.check_memory()
            if not tool_only:
                self.backend.load(cfg)
        except LlamaBackendError as exc:
            self.inference_error = str(exc)
        pid = self.backend.health().get("pid")
        if pid is not None:
            self.inference_monitor = ResourceMonitor(pid)
        
        # Initialize cognitive controller
        self.cognitive_controller = CognitiveController(self.backend, self.memory, self.code_cache, self.memories)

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
            committed = result.get("verification_status") == "VERIFIED"
            if not committed:
                task.checkpoint("REMEMBER")
            with self._task_lock:
                if not committed:
                    task.remaining()
                task.checkpoint("RESPOND", state, result.get("failure"))
                if _request is not None and state == "COMPLETED" and not result.get("tool_result"):
                    self._remember_conversation(_request, result)
                self._active_task = None
            return {**result, "task_id": task.task_id, "task_status": state}
        except Exception as exc:
            failure = type(exc).__name__
            try:
                task.remaining()
            except TaskStopped as stopped:
                failure = str(stopped)
            state = failure if failure in ("CANCELLED", "DEADLINE_EXCEEDED") else "FAILED"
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
        history = self.store.task_history(self.memory.project_id, task_id)
        if not history:
            return None
        status = history[-1]["state_snapshot"]["status"]
        return {
            "task_id": task_id,
            "task_status": "INCOMPLETE" if status == "IN_PROGRESS" and task_id != self.active_task_id else status,
            "history": history,
        }

    @property
    def active_task_id(self) -> Optional[str]:
        with self._task_lock:
            return self._active_task.task_id if self._active_task is not None else None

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
        return {
            "request_id": request.request_id, "task_id": request.request_id, "source": request.source,
            "project_id": self.memory.project_id, "verification_status": "NOT_PERFORMED",
            "backend": self.backend.health()["backend_type"], **result,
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
                '\nFor a user-requested file write, propose one JSON object with keys "tool" and "arguments".'
                ' The only supported tool is "write_text_file". Its arguments are "path" and "content".'
            )
        return instruction

    def _application_result(self, result, request, task, strict_at_start):
        text = result["response"].strip()
        if text.startswith("{") and '"tool"' in text:
            import config
            from tools.strict_write import TOOL, WriteContext, WriteRejected, _unique_object
            from tools.registry import dispatch_strict_write

            try:
                proposal = json.loads(text, object_pairs_hook=_unique_object)
            except (ValueError, WriteRejected, RecursionError):
                return {"task_status": "FAILED", "failure": "invalid_proposal"}
            if (type(proposal) is not dict or proposal.keys() != {"tool", "arguments"}
                    or proposal["tool"] != TOOL or not task.tool_calls or not strict_at_start
                    or not config.STRICT_WRITE_TEXT_FILE):
                return {"task_status": "FAILED", "failure": "tool_not_authorized"}
            project = self.store.get_project(self.memory.project_id)
            registered_root = project.get("root_path") if project else None
            if registered_root and (not request.project_root or Path(registered_root) != Path(request.project_root)):
                return {"task_status": "FAILED", "failure": "project_scope_mismatch"}
            task.checkpoint("AUTHORIZE_PROPOSAL")

            def scope_current():
                task.remaining()
                return (config.STRICT_WRITE_TEXT_FILE
                        and config.STRICT_WRITE_PROJECT_ROOT == request.project_root)

            context = WriteContext(request.project_root, task.task_id, request.source, task.cancelled, scope_current)
            task.checkpoint("ACT_PROPOSAL")
            action = dispatch_strict_write(proposal["arguments"], context, request.confirm)
            if action["status"] == "verified":
                return {**result, "response": "File write verified.", "tool_result": action,
                        "verification_status": "VERIFIED"}
            return {**result, "response": "", "task_status": "FAILED", "tool_result": action,
                    "failure": action["error"], "verification_status": "FAILED"}
        return result

    def _remember_conversation(self, request, result):
        if result.get("execution_mode") == "UNAVAILABLE":
            return
        history = self._conversations.get(request.session_id, [])
        self._conversations[request.session_id] = [
            *history[-2:], {"role": "user", "content": request.content[:100]},
            {"role": "assistant", "content": result["response"][:100]},
        ]
        self._conversations.move_to_end(request.session_id)
        if len(self._conversations) > 16:
            self._conversations.popitem(last=False)

    def _ask(self, prompt, authorized_tool, task, request=None):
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
            if self.inference_error:
                if request is not None:
                    return {"task_status": "FAILED", "failure": "backend_startup_failed",
                            "execution_mode": "UNAVAILABLE"}
                raise LlamaBackendError(self.inference_error)
            if request is not None and self._llama_config and not self.backend.health()["loaded"]:
                task.checkpoint("LOAD_BACKEND")
                self.budget.check_memory()
                cfg = replace(self._llama_config, extra_params={
                    **self._llama_config.extra_params, "load_timeout_seconds": min(120, task.remaining()),
                })
                self.inference_monitor = None
                self.backend.load(cfg)
                pid = self.backend.health()["pid"]
                if pid is not None:
                    self.inference_monitor = ResourceMonitor(pid)
            if self.code_cache is not None:
                inference_resources = self.inference_monitor.snapshot() if self.inference_monitor else {}
                self.budget.check_memory(inference_resources.get("process_ram_mb", 0.0))
            if request is None:
                result = self.cognitive_controller.process(prompt, authorized_tool=authorized_tool, route=route, task=task)
            else:
                import config

                strict = config.STRICT_WRITE_TEXT_FILE
                result = self.cognitive_controller.process(
                    prompt, route=route, task=task, instruction=self._instruction(request),
                    conversation=self._conversations.get(request.session_id, ()),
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
        self.backend.unload()
        self.inference_monitor = None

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
        return {
            "status": "ONLINE",
            "brain_version": "3.0.0",
            "profile": self.profile.name,
            "inference": {
                **self.backend.health(), "error": self.inference_error,
                **({"execution_mode": "UNAVAILABLE"} if self.tool_only else {}),
            },
            "resources": self.monitor.snapshot(),
            "background_work_allowed": self.budget.can_start_background(),
        }
