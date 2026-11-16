import os
from threading import Event
import unittest

from brain.computer.controller import ComputerControl, WindowIdentity


class SimulatedButton:
    def __init__(self):
        self.executable = os.path.abspath("fixture.exe")
        self.pid = 101
        self.current_title = "Ready"
        self.calls = []

    def identity(self, window):
        return WindowIdentity(window, self.pid, 1, self.executable)

    def title(self, window):
        return self.current_title

    def invoke(self, window, caption, timeout_ms):
        self.calls.append((window, caption, timeout_ms))
        self.current_title = "Done"


class ComputerTests(unittest.TestCase):
    def setUp(self):
        self.adapter = SimulatedButton()
        self.control = ComputerControl(self.adapter, {(self.adapter.executable, "Evaluate")})

    def test_exact_approval_and_observation(self):
        with self.assertRaises(PermissionError):
            self.control.preview_button(9, "Send", "Done")
        preview = self.control.preview_button(9, "Evaluate", "Done")
        with self.assertRaises(PermissionError):
            self.control.execute(preview.approval_id, approved=False)
        self.assertEqual(self.control.execute(preview.approval_id, approved=True), "VERIFIED")
        self.assertEqual(self.adapter.calls, [(9, "Evaluate", 500)])
        with self.assertRaises(PermissionError):
            self.control.execute(preview.approval_id, approved=True)

    def test_wrong_window_cancellation_and_emergency_stop(self):
        preview = self.control.preview_button(9, "Evaluate", "Done")
        self.adapter.pid += 1
        with self.assertRaises(PermissionError):
            self.control.execute(preview.approval_id, approved=True)
        preview = self.control.preview_button(9, "Evaluate", "Done")
        cancel = Event()
        cancel.set()
        with self.assertRaises(RuntimeError):
            self.control.execute(preview.approval_id, approved=True, cancel=cancel)
        self.control.emergency_stop()
        with self.assertRaises(RuntimeError):
            self.control.preview_button(9, "Evaluate", "Done")
        self.assertEqual(self.adapter.calls, [])

    @unittest.skipUnless(os.name == "nt", "Requires a Windows desktop session")
    def test_native_hidden_disposable_button(self):
        import ctypes as c
        from ctypes import wintypes as w
        from brain.computer.windows import WindowsButtonAdapter

        user = c.WinDLL("user32", use_last_error=True)
        callback = c.WINFUNCTYPE(w.LPARAM, w.HWND, w.UINT, w.WPARAM, w.LPARAM)

        def api(name, result, arguments):
            fn = getattr(user, name)
            fn.restype = result
            fn.argtypes = arguments
            return fn

        create = api("CreateWindowExW", w.HWND, [
            w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, c.c_int, c.c_int, c.c_int, c.c_int,
            w.HWND, w.HMENU, w.HINSTANCE, w.LPVOID,
        ])
        set_proc = api("SetWindowLongPtrW", w.LPARAM, [w.HWND, c.c_int, w.LPARAM])
        call_proc = api("CallWindowProcW", w.LPARAM, [w.LPARAM, w.HWND, w.UINT, w.WPARAM, w.LPARAM])
        title = api("SetWindowTextW", w.BOOL, [w.HWND, w.LPCWSTR])
        destroy = api("DestroyWindow", w.BOOL, [w.HWND])
        root = create(0, "STATIC", "Ready", 0x80000000, 0, 0, 180, 90, None, None, None, None)
        self.assertTrue(root)
        self.addCleanup(destroy, root)
        button = create(0, "Button", "Evaluate", 0x50000000, 0, 0, 80, 30, root, 1, None, None)
        self.assertTrue(button)

        @callback
        def receive(window, message, wparam, lparam):
            if message == 0x111 and lparam == button:
                title(window, "Done")
                return 0
            return call_proc(previous, window, message, wparam, lparam)

        previous = set_proc(root, -4, c.cast(receive, c.c_void_p).value)
        self.assertTrue(previous)
        try:
            adapter = WindowsButtonAdapter()
            control = ComputerControl(adapter, {(adapter.identity(root).executable, "Evaluate")})
            preview = control.preview_button(root, "Evaluate", "Done")
            self.assertEqual(control.execute(preview.approval_id, approved=True), "VERIFIED")
        finally:
            set_proc(root, -4, previous)
