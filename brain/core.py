"""SHALINI Brain V1 — Central Core Controller.
Exposes a unified, stable API integrating Inference, Cognition, Knowledge,
Research, Coding, and Resource Governance.
"""

from typing import Callable, Dict, Any, Optional
import os
from pathlib import Path

from .inference.cpu_runtime import CPURuntimeAdapter
from .inference.interface import ModelConfig
from .inference.llama_backend import LlamaBackend, LlamaBackendError
from .cognition.reasoning import CognitiveController
from .cognition.task_router import route_task
from .knowledge.project_memory import ProjectMemory
from .knowledge.sqlite_store import BrainSQLiteStore
from .resources.profiles import get_profile, ResourceProfile
from .resources.monitor import ResourceMonitor
from .resources.budget import ResourceBudget
from .research.search import InternetResearchEngine
from .coding.repository_map import RepositoryMapper
from .coding.code_cache import CodeCacheIndex


class ShaliniBrainCore:
    """Master Brain V1 Controller.

    Decoupled from Ollama and cloud APIs, operating CPU-first on low-end hardware.
    """

    def __init__(
        self, project_id: str = "shalini_default", profile_name: str = "ECO", *,
        model_path: Optional[str] = None, llama_server: Optional[str] = None,
        model_sha256: Optional[str] = None, store: Optional[BrainSQLiteStore] = None,
    ):
        self.profile: ResourceProfile = get_profile(profile_name)
        self.monitor = ResourceMonitor()
        self.budget = ResourceBudget(self.profile)
        self.store = store if store is not None else BrainSQLiteStore()
        self.memory = ProjectMemory(project_id, self.store)
        self.research_engine = InternetResearchEngine()
        
        # Initialize inference backend
        model_path = model_path or os.environ.get("SHALINI_GGUF_MODEL")
        self.backend = (
            LlamaBackend(llama_server or os.environ.get("SHALINI_LLAMA_SERVER", "llama-server"))
            if model_path else CPURuntimeAdapter()
        )
        self.code_cache = CodeCacheIndex(self.store) if model_path else None
        cfg = ModelConfig(
            model_name=os.path.basename(model_path) if model_path else "SHALINI-Brain-V1",
            model_path=model_path,
            context_window=2048 if model_path and self.profile.name == "ECO" else self.profile.context_tokens,
            max_tokens=self.budget.allocate_tokens(256) if model_path else self.profile.max_generation_tokens,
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
        try:
            self.backend.load(cfg)
        except LlamaBackendError as exc:
            self.inference_error = str(exc)
        pid = self.backend.health().get("pid")
        if pid is not None:
            self.inference_monitor = ResourceMonitor(pid)
        
        # Initialize cognitive controller
        self.cognitive_controller = CognitiveController(self.backend, self.memory, self.code_cache)

    def ask(self, prompt: str, *, authorized_tool: Optional[str] = None) -> Dict[str, Any]:
        """Process a natural language request through the full cognitive loop."""
        mem_before = self.monitor.snapshot()
        route = route_task(prompt, interpret_tool_result=authorized_tool is not None)
        if route.response is not None:
            result = {
                "response": route.response, "intent": route.intent, "route": route.kind,
                "execution_mode": "DETERMINISTIC" if route.kind == "deterministic" else "UNAVAILABLE",
            }
        else:
            if self.inference_error:
                raise LlamaBackendError(self.inference_error)
            if self.code_cache is not None:
                inference_resources = self.inference_monitor.snapshot() if self.inference_monitor else {}
                self.budget.check_memory(inference_resources.get("process_ram_mb", 0.0))
            result = self.cognitive_controller.process(prompt, authorized_tool=authorized_tool, route=route)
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
        if self.code_cache is None:
            raise RuntimeError("Configure a local GGUF to enable Brain V2 repository retrieval.")
        return self.code_cache.index_directory(self.memory.project_id, directory_path)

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
            "brain_version": "2.0.0" if self.code_cache is not None else "1.0.0",
            "profile": self.profile.name,
            "inference": {**self.backend.health(), "error": self.inference_error},
            "resources": self.monitor.snapshot(),
        }
