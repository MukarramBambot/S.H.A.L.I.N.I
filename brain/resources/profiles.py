"""SHALINI Brain V1 — Operating Resource Profiles and Governance.
Lightweight, CPU-first, on-demand initialization.
"""

from dataclasses import dataclass
from typing import Optional
import os


@dataclass(frozen=True)
class ResourceProfile:
    name: str
    max_ram_mb: int
    cpu_threads: int
    context_tokens: int
    max_generation_tokens: int
    enable_gpu: bool
    batch_size: int
    idle_timeout_seconds: int


PROFILES = {
    "CORE-ONLY": ResourceProfile("CORE-ONLY", 1024, 2, 1024, 0, False, 1, 60),
    "LOW-END": ResourceProfile("LOW-END", 1800, 2, 1024, 128, False, 1, 60),
    "DEVELOPMENT": ResourceProfile("DEVELOPMENT", 6000, 4, 2048, 256, False, 1, 60),
    "ECO": ResourceProfile(
        name="ECO",
        max_ram_mb=1800,
        cpu_threads=2,
        context_tokens=1024,
        max_generation_tokens=256,
        enable_gpu=False,
        batch_size=1,
        idle_timeout_seconds=60,
    ),
    "BALANCED": ResourceProfile(
        name="BALANCED",
        max_ram_mb=3500,
        cpu_threads=4,
        context_tokens=2048,
        max_generation_tokens=512,
        enable_gpu=False,
        batch_size=1,
        idle_timeout_seconds=180,
    ),
    "PERFORMANCE": ResourceProfile(
        name="PERFORMANCE",
        max_ram_mb=6000,
        cpu_threads=max(1, (os.cpu_count() or 4) - 1),
        context_tokens=4096,
        max_generation_tokens=1024,
        enable_gpu=True,
        batch_size=2,
        idle_timeout_seconds=600,
    ),
}


def get_profile(name: Optional[str] = None) -> ResourceProfile:
    chosen = (name or os.environ.get("SHALINI_PROFILE", "ECO")).upper().replace("_", "-")
    return PROFILES.get(chosen, PROFILES["ECO"])
