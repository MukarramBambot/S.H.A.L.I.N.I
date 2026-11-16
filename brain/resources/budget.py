"""SHALINI Brain V1 — Resource Budget Manager.
Enforces execution time, memory ceilings, and token limits.
"""

from typing import Optional
from .profiles import ResourceProfile, get_profile
from .monitor import ResourceMonitor


class BudgetExceededError(RuntimeError):
    pass


class ResourceBudget:
    def __init__(self, profile: Optional[ResourceProfile] = None):
        self.profile = profile or get_profile()
        self.monitor = ResourceMonitor()

    def check_memory(self, additional_ram_mb: float = 0.0):
        stats = self.monitor.snapshot()
        ram_mb = stats.get("process_ram_mb", 0) + additional_ram_mb
        if stats.get("available") and ram_mb > self.profile.max_ram_mb:
            raise BudgetExceededError(
                f"RAM budget exceeded: {ram_mb:.1f} MB > limit {self.profile.max_ram_mb} MB"
            )
        if stats.get("available") and stats["system_available_ram_mb"] < 256:
            raise BudgetExceededError("System memory pressure: at least 256 MiB available RAM is required.")

    def can_start_background(self):
        stats = self.monitor.snapshot()
        return self.profile.name != "ECO" and stats.get("available", False) and stats["system_available_ram_mb"] >= 512

    def allocate_tokens(self, requested_tokens: int) -> int:
        return min(requested_tokens, self.profile.max_generation_tokens)
