"""Caller-facing authorization for one scoped desktop action at a time."""

from collections import deque
from dataclasses import dataclass
import os
from threading import Event, Lock
from time import monotonic, time
from typing import Protocol
from uuid import uuid4


@dataclass(frozen=True)
class WindowIdentity:
    handle: int
    pid: int
    created_at: float
    executable: str


class ButtonAdapter(Protocol):
    def identity(self, window: int) -> WindowIdentity: ...
    def title(self, window: int) -> str: ...
    def invoke(self, window: int, caption: str, timeout_ms: int) -> None: ...


@dataclass(frozen=True)
class ButtonPreview:
    approval_id: str
    window: WindowIdentity
    caption: str
    initial_title: str
    expected_title: str
    expires_at: float


class ComputerControl:
    def __init__(self, adapter: ButtonAdapter, approved_buttons: set[tuple[str, str]]):
        self.adapter = adapter
        self.allowed = frozenset((os.path.normcase(os.path.abspath(exe)), button) for exe, button in approved_buttons)
        self._stop = Event()
        self._lock = Lock()
        self._pending = None
        self._last_action = float("-inf")
        self.audit = deque(maxlen=256)

    def emergency_stop(self):
        self._stop.set()

    def preview_button(self, window: int, caption: str, expected_title: str) -> ButtonPreview:
        with self._lock:
            if self._stop.is_set():
                raise RuntimeError("Computer control is stopped.")
            identity = self.adapter.identity(window)
            if (os.path.normcase(identity.executable), caption) not in self.allowed:
                raise PermissionError("This executable and button are outside the configured allowlist.")
            initial_title = self.adapter.title(window)
            if not expected_title or initial_title == expected_title:
                raise ValueError("Specify a changed window title as evidence of this action.")
            preview = ButtonPreview(uuid4().hex, identity, caption, initial_title, expected_title, monotonic() + 30)
            self._pending = preview
            return preview

    def execute(self, approval_id: str, *, approved: bool, cancel=None) -> str:
        status = "REJECTED"
        with self._lock:
            try:
                action = self._pending
                if action is None or action.approval_id != approval_id or approved is not True:
                    raise PermissionError("Approve the current exact desktop preview before execution.")
                self._pending = None
                if self._stop.is_set() or (cancel is not None and cancel.is_set()):
                    raise RuntimeError("Desktop action stopped.")
                now = monotonic()
                if now >= action.expires_at or now - self._last_action < 1:
                    raise RuntimeError("Desktop approval expired or the action rate limit was reached.")
                window = action.window.handle
                if self.adapter.identity(window) != action.window:
                    raise PermissionError("The approved window identity changed.")
                if self.adapter.title(window) != action.initial_title:
                    raise RuntimeError("The approved window title changed before execution.")
                if self._stop.is_set() or (cancel is not None and cancel.is_set()):
                    raise RuntimeError("Desktop action stopped.")
                self._last_action = now
                status = "UNVERIFIED"
                self.adapter.invoke(window, action.caption, timeout_ms=500)
                if self.adapter.identity(window) != action.window:
                    raise RuntimeError("The window changed during the action.")
                if self.adapter.title(window) == action.expected_title:
                    status = "VERIFIED"
                return status
            finally:
                self.audit.append({"approval_id": approval_id, "status": status, "timestamp": time()})
