"""Optional Windows adapter for standard native Button controls."""

import ctypes
from ctypes import wintypes
import os
from time import monotonic

from .controller import WindowIdentity


class WindowsButtonAdapter:
    def __init__(self):
        if os.name != "nt":
            raise OSError("The native button adapter requires Windows.")
        import psutil

        self.psutil = psutil
        self.user = ctypes.WinDLL("user32", use_last_error=True)
        self.callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        for name, result, arguments in (
            ("GetForegroundWindow", wintypes.HWND, []),
            ("GetAncestor", wintypes.HWND, [wintypes.HWND, wintypes.UINT]),
            ("GetWindowThreadProcessId", wintypes.DWORD, [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]),
            ("GetClassNameW", ctypes.c_int, [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]),
            ("GetWindowTextW", ctypes.c_int, [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]),
            ("EnumChildWindows", wintypes.BOOL, [wintypes.HWND, self.callback, wintypes.LPARAM]),
            ("IsWindowEnabled", wintypes.BOOL, [wintypes.HWND]),
            ("SendMessageTimeoutW", wintypes.LPARAM, [
                wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM,
                wintypes.UINT, wintypes.UINT, ctypes.POINTER(ctypes.c_size_t),
            ]),
        ):
            function = getattr(self.user, name)
            function.restype = result
            function.argtypes = arguments

    def active_window(self):
        return self.user.GetForegroundWindow()

    def _pid(self, window):
        pid = wintypes.DWORD()
        if not self.user.GetWindowThreadProcessId(window, ctypes.byref(pid)):
            raise ValueError("The requested window does not exist.")
        return pid.value

    def identity(self, window):
        if self.user.GetAncestor(window, 2) != window:
            raise ValueError("Select a top-level Windows window.")
        process = self.psutil.Process(self._pid(window))
        return WindowIdentity(window, process.pid, process.create_time(), process.exe())

    def title(self, window):
        buffer = ctypes.create_unicode_buffer(256)
        self.user.GetWindowTextW(window, buffer, len(buffer))
        return buffer.value

    def _send(self, window, message, wparam, lparam, deadline):
        remaining = int((deadline - monotonic()) * 1000)
        if remaining <= 0:
            raise TimeoutError("Windows button action deadline exceeded.")
        result = ctypes.c_size_t()
        if not self.user.SendMessageTimeoutW(window, message, wparam, lparam, 3, remaining, ctypes.byref(result)):
            raise TimeoutError("The Windows control did not respond before the action deadline.")
        return result.value

    def invoke(self, window, caption, timeout_ms):
        owner = self.identity(window)
        deadline = monotonic() + timeout_ms / 1000
        matches = []
        failed = []

        @self.callback
        def visit(child, _):
            try:
                name = ctypes.create_unicode_buffer(64)
                self.user.GetClassNameW(child, name, len(name))
                if name.value == "Button" and self._pid(child) == owner.pid:
                    text = ctypes.create_unicode_buffer(256)
                    self._send(child, 0x000D, len(text), ctypes.addressof(text), deadline)
                    if text.value == caption:
                        matches.append(child)
                return monotonic() < deadline
            except (ValueError, TimeoutError) as exc:
                failed.append(exc)
                return False

        self.user.EnumChildWindows(window, visit, 0)
        if failed:
            raise failed[0]
        if monotonic() >= deadline:
            raise TimeoutError("The Windows control search timed out.")
        if len(matches) != 1 or not self.user.IsWindowEnabled(matches[0]):
            raise ValueError("The approved enabled native button was missing or ambiguous.")
        child = matches[0]
        if self.user.GetAncestor(child, 2) != window or self.identity(window) != owner or self._pid(child) != owner.pid:
            raise PermissionError("The Windows control identity changed.")
        self._send(child, 0x00F5, 0, 0, deadline)
