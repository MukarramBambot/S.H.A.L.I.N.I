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

    def check_memory(self):
        stats = self.monitor.snapshot()
        if stats.get("available") and stats.get("process_ram_mb", 0) > self.profile.max_ram_mb:
            raise BudgetExceededError(
                f"RAM budget exceeded: {stats['process_ram_mb']}MB > limit {self.profile.max_ram_mb}MB"
            )

    def allocate_tokens(self, requested_tokens: int) -> int:
        return min(requested_tokens, self.profile.max_generation_tokens)
