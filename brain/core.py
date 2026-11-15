"""SHALINI Brain V1 — Central Core Controller.
Exposes a unified, stable API integrating Inference, Cognition, Knowledge,
Research, Coding, and Resource Governance.
"""

from typing import Dict, Any, Optional
import os

from .inference.cpu_runtime import CPURuntimeAdapter
from .inference.interface import ModelConfig
from .cognition.reasoning import CognitiveController
from .knowledge.project_memory import ProjectMemory
from .knowledge.sqlite_store import BrainSQLiteStore
from .knowledge.toon_codec import TOONCodec
from .resources.profiles import get_profile, ResourceProfile
from .resources.monitor import ResourceMonitor
from .research.search import InternetResearchEngine
from .coding.repository_map import RepositoryMapper


class ShaliniBrainCore:
    """Master Brain V1 Controller.

    Decoupled from Ollama and cloud APIs, operating CPU-first on low-end hardware.
    """

    def __init__(self, project_id: str = "shalini_default", profile_name: str = "ECO"):
        self.profile: ResourceProfile = get_profile(profile_name)
        self.monitor = ResourceMonitor()
        self.store = BrainSQLiteStore()
        self.memory = ProjectMemory(project_id, self.store)
        self.research_engine = InternetResearchEngine()
        
        # Initialize inference backend
        self.backend = CPURuntimeAdapter()
        cfg = ModelConfig(
            model_name="SHALINI-Brain-V1",
            context_window=self.profile.context_tokens,
            max_tokens=self.profile.max_generation_tokens,
        )
        self.backend.load(cfg)
        
        # Initialize cognitive controller
        self.cognitive_controller = CognitiveController(self.backend, self.memory)

    def ask(self, prompt: str) -> Dict[str, Any]:
        """Process a natural language request through the full cognitive loop."""
        mem_before = self.monitor.snapshot()
        result = self.cognitive_controller.process(prompt)
        mem_after = self.monitor.snapshot()
        result["resources"] = {
            "ram_before_mb": mem_before.get("process_ram_mb", 0.0),
            "ram_after_mb": mem_after.get("process_ram_mb", 0.0),
            "cpu_percent": mem_after.get("cpu_percent", 0.0),
            "profile": self.profile.name,
        }
        return result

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
            "brain_version": "1.0.0",
            "profile": self.profile.name,
            "inference": self.backend.health(),
            "resources": self.monitor.snapshot(),
        }
