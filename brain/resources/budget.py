"""SHALINI Brain V1 — Resource Budget Manager.
Enforces execution time, memory ceilings, and token limits.
"""

import os
from pathlib import Path
import sys
from threading import Lock
from typing import Optional
from .profiles import ResourceProfile, get_profile
from .monitor import ResourceMonitor


class BudgetExceededError(RuntimeError):
    pass


class ModelBusyError(RuntimeError):
    pass


class ModelLease:
    """Per-user lock with operating-system release on owner exit."""

    def __init__(self, path=None):
        self.path = path or Path.home() / ".shalini-local-model.lock"
        self._file = None

    def acquire(self):
        if self._file is not None:
            return
        file = open(self.path, "a+b")
        try:
            file.seek(0)
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            file.close()
            raise ModelBusyError("A different SHALINI process owns the local model.") from exc
        self._file = file

    @property
    def held(self):
        return self._file is not None

    def release(self):
        if self._file is not None:
            self._file.close()
            self._file = None


class ResourceBudget:
    def __init__(self, profile: Optional[ResourceProfile] = None):
        self.profile = profile or get_profile()
        self.monitor = ResourceMonitor()
        self.lease = ModelLease()
        self._model_guard = Lock()
        self._model_owner = None

    def admit_model(self, kind, path, *, _owner=None):
        if self._model_owner is not None and self._model_owner is not _owner:
            raise ModelBusyError('A backend owns this model budget.')
        size = 0
        if kind == "qwen" and path:
            try:
                size = Path(path).stat().st_size / (1024 * 1024)
            except OSError:
                pass  # The backend supplies its normal missing-file diagnostic.
        held = self.lease.held
        self.lease.acquire()
        try:
            estimate = (64 if "tensorflow" in sys.modules else 450) if kind == "t1" else size + 128
            self.check_memory(estimate, loading=True)
        except BaseException:
            if not held:
                self.lease.release()
            raise

    def reserve_model(self, owner, kind, path):
        """One loaded owner even if trusted services share the same governor."""
        if owner is None:raise ModelBusyError('Missing model owner.')
        if not self._model_guard.acquire(blocking=False):
            raise ModelBusyError('Model admission is already owned.')
        try:
            if self._model_owner is not None or self.lease.held:
                raise ModelBusyError('A backend owns this model budget.')
            self._model_owner = owner
            try:self.admit_model(kind,path,_owner=owner)
            except BaseException:
                self._model_owner=None
                raise
        finally:self._model_guard.release()

    def release_model(self, owner):
        if not self._model_guard.acquire(blocking=False):
            raise ModelBusyError('Model admission is already owned.')
        try:
            if self._model_owner is not owner:raise ModelBusyError('Model ownership mismatch.')
            self.lease.release()
            self._model_owner=None
        finally:self._model_guard.release()

    def admit_core(self, additional_ram_mb: float = 0.0):
        """Admit a model-free Core operation without reserving GPU or model-lease allocations."""
        if self.profile.enable_gpu:
            raise BudgetExceededError("Model-free core operation cannot use GPU profile.")
        self.check_memory(additional_ram_mb, loading=False)

    def check_memory(self, additional_ram_mb: float = 0.0, *, loading=False):
        stats = self.monitor.snapshot()
        ram_mb = stats.get("process_ram_mb", 0) + additional_ram_mb
        if stats.get("available") and ram_mb > self.profile.max_ram_mb:
            raise BudgetExceededError(
                f"RAM budget exceeded: {ram_mb:.1f} MB > limit {self.profile.max_ram_mb} MB"
            )
        if stats.get("available") and stats["system_available_ram_mb"] < 256 + (additional_ram_mb if loading else 0):
            raise BudgetExceededError("System memory pressure: insufficient RAM for the operation and 256 MiB reserve.")

    def can_start_background(self):
        stats = self.monitor.snapshot()
        return self.profile.name != "ECO" and stats.get("available", False) and stats["system_available_ram_mb"] >= 512

    def allocate_tokens(self, requested_tokens: int) -> int:
        return min(requested_tokens, self.profile.max_generation_tokens)
