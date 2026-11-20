"""Keep a Windows llama.cpp child bound to the lifetime of its owner."""

import ctypes
from ctypes import wintypes


class _BasicLimits(ctypes.Structure):
    _fields_ = [
        ("process_time", ctypes.c_int64), ("job_time", ctypes.c_int64), ("flags", wintypes.DWORD),
        ("min_working_set", ctypes.c_size_t), ("max_working_set", ctypes.c_size_t),
        ("active_limit", wintypes.DWORD), ("affinity", ctypes.c_size_t),
        ("priority", wintypes.DWORD), ("scheduling", wintypes.DWORD),
    ]


class _ExtendedLimits(ctypes.Structure):
    _fields_ = [
        ("basic", _BasicLimits), ("io", ctypes.c_uint64 * 6),
        ("process_memory", ctypes.c_size_t), ("job_memory", ctypes.c_size_t),
        ("peak_process_memory", ctypes.c_size_t), ("peak_job_memory", ctypes.c_size_t),
    ]


class KillOnCloseJob:
    def __init__(self, process_handle=None, *, process_memory=0, job_memory=0, active_limit=0):
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        create = kernel.CreateJobObjectW
        create.argtypes = (ctypes.c_void_p, wintypes.LPCWSTR)
        create.restype = wintypes.HANDLE
        configure = kernel.SetInformationJobObject
        configure.argtypes = (wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD)
        assign = kernel.AssignProcessToJobObject
        assign.argtypes = (wintypes.HANDLE, wintypes.HANDLE)
        self._assign = assign
        self._open = kernel.OpenProcess
        self._open.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        self._open.restype = wintypes.HANDLE
        self._terminate = kernel.TerminateJobObject
        self._terminate.argtypes = (wintypes.HANDLE, wintypes.UINT)
        self._query = kernel.QueryInformationJobObject
        self._query.argtypes = (wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p)
        self._wait = kernel.WaitForSingleObject
        self._wait.argtypes = (wintypes.HANDLE, wintypes.DWORD)
        self._wait.restype = wintypes.DWORD
        self._close = kernel.CloseHandle
        self._close.argtypes = (wintypes.HANDLE,)
        self._handle = create(None, None)
        if not self._handle:
            raise ctypes.WinError(ctypes.get_last_error())
        limits = _ExtendedLimits()
        limits.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if process_memory:
            limits.basic.flags |= 0x100
            limits.process_memory = process_memory
        if job_memory:
            limits.basic.flags |= 0x200
            limits.job_memory = job_memory
        if active_limit:
            limits.basic.flags |= 0x8
            limits.basic.active_limit = active_limit
        if (not configure(self._handle, 9, ctypes.byref(limits), ctypes.sizeof(limits))
                or process_handle is not None and not assign(self._handle, process_handle)):
            error = ctypes.WinError(ctypes.get_last_error())
            self.close()
            raise error

    def assign_pid(self, pid):
        handle = self._open(0x100 | 0x1, False, pid)
        if not handle:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            if not self._assign(self._handle, handle):
                raise ctypes.WinError(ctypes.get_last_error())
        finally:
            self._close(handle)

    def active(self):
        data = (ctypes.c_byte * 48)()
        if not self._query(self._handle, 1, data, 48, None):
            raise ctypes.WinError(ctypes.get_last_error())
        return ctypes.c_uint32.from_buffer(data, 40).value

    def terminate(self):
        if not self._terminate(self._handle, 1):
            raise ctypes.WinError(ctypes.get_last_error())

    def member_handles(self):
        """Snapshot bounded job membership BEFORE termination; caller owns handles."""
        class Members(ctypes.Structure):
            _fields_ = [('assigned', wintypes.DWORD), ('count', wintypes.DWORD),
                        ('pids', ctypes.c_size_t * 64)]
        members = Members()
        if not self._query(self._handle, 3, ctypes.byref(members), ctypes.sizeof(members), None):
            raise ctypes.WinError(ctypes.get_last_error())
        handles = []
        try:
            for pid in members.pids[:members.count]:
                handle = self._open(0x100000, False, pid)  # SYNCHRONIZE only.
                if handle:
                    handles.append(handle)
                elif ctypes.get_last_error() != 87:  # Already exited/reaped is safe.
                    raise ctypes.WinError(ctypes.get_last_error())
            return handles
        except BaseException:
            for handle in handles: self._close(handle)
            raise

    def wait_members(self, handles, timeout=.5):
        from time import monotonic
        until = monotonic() + timeout
        try:
            return all(self._wait(handle, max(0, int((until - monotonic()) * 1000))) == 0
                       for handle in handles)
        finally:
            for handle in handles: self._close(handle)

    def close(self):
        if self._handle:
            self._close(self._handle)
            self._handle = None
