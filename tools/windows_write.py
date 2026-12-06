"""Local NTFS transaction adapter for the opt-in text writer."""

from contextlib import ExitStack, contextmanager
import ctypes as c
from ctypes import wintypes as w
from hashlib import sha256
import ntpath
import os
import json
import stat


_INVALID = c.c_void_p(-1).value
_REPARSE = 0x400
_DIRECTORY = 0x10
_OPEN_REPARSE = 0x00200000
_DIRECTORY_HANDLE = 0x02000000
_READ = 0x80000000
_WRITE = 0x40000000
_EXISTING = 3
_NEW = 1
_SHARE_READ = 1
_MAX_CONTENT = 64 * 1024


class WriteRejected(Exception):
    def __init__(self, category):
        super().__init__(category)
        self.category = category


class _FileInfo(c.Structure):
    _fields_ = [
        ("attributes", w.DWORD), ("created", w.FILETIME), ("accessed", w.FILETIME),
        ("modified", w.FILETIME), ("volume", w.DWORD), ("size_hi", w.DWORD),
        ("size_lo", w.DWORD), ("links", w.DWORD), ("index_hi", w.DWORD),
        ("index_lo", w.DWORD),
    ]


class _BasicInfo(c.Structure):
    _fields_ = [("created", c.c_longlong), ("accessed", c.c_longlong),
                ("modified", c.c_longlong), ("changed", c.c_longlong), ("attributes", w.DWORD)]


class WindowsWriter:
    def __init__(self):
        if os.name != "nt":
            raise WriteRejected("unsupported_filesystem")
        try:
            kernel = c.WinDLL("kernel32", use_last_error=True)
            ktm = c.WinDLL("KtmW32", use_last_error=True)
            self.open = self._api(kernel, "CreateFileW", w.HANDLE, w.LPCWSTR, w.DWORD, w.DWORD,
                                  w.LPVOID, w.DWORD, w.DWORD, w.HANDLE)
            self.open_tx = self._api(kernel, "CreateFileTransactedW", w.HANDLE, w.LPCWSTR,
                                     w.DWORD, w.DWORD, w.LPVOID, w.DWORD, w.DWORD, w.HANDLE,
                                     w.HANDLE, w.LPVOID, w.LPVOID)
            self.info = self._api(kernel, "GetFileInformationByHandle", w.BOOL, w.HANDLE, c.POINTER(_FileInfo))
            self.basic_info = self._api(kernel, "GetFileInformationByHandleEx", w.BOOL,
                                        w.HANDLE, c.c_int, w.LPVOID, w.DWORD)
            self.final_path = self._api(kernel, "GetFinalPathNameByHandleW", w.DWORD, w.HANDLE,
                                        w.LPWSTR, w.DWORD, w.DWORD)
            self.drive_type = self._api(kernel, "GetDriveTypeW", w.UINT, w.LPCWSTR)
            self.volume_info = self._api(kernel, "GetVolumeInformationByHandleW", w.BOOL, w.HANDLE,
                                         w.LPWSTR, w.DWORD, w.LPVOID, w.LPVOID,
                                         c.POINTER(w.DWORD), w.LPWSTR, w.DWORD)
            self.read = self._api(kernel, "ReadFile", w.BOOL, w.HANDLE, w.LPVOID,
                                  w.DWORD, c.POINTER(w.DWORD), w.LPVOID)
            self.write = self._api(kernel, "WriteFile", w.BOOL, w.HANDLE, w.LPCVOID,
                                   w.DWORD, c.POINTER(w.DWORD), w.LPVOID)
            self.seek = self._api(kernel, "SetFilePointerEx", w.BOOL, w.HANDLE, c.c_longlong, w.LPVOID, w.DWORD)
            self.truncate = self._api(kernel, "SetEndOfFile", w.BOOL, w.HANDLE)
            self.close = self._api(kernel, "CloseHandle", w.BOOL, w.HANDLE)
            self.begin = self._api(ktm, "CreateTransaction", w.HANDLE, w.LPVOID, w.LPVOID,
                                   w.DWORD, w.DWORD, w.DWORD, w.DWORD, w.LPCWSTR)
            self.commit = self._api(ktm, "CommitTransaction", w.BOOL, w.HANDLE)
            self.rollback = self._api(ktm, "RollbackTransaction", w.BOOL, w.HANDLE)
            self.mkdir_tx = self._api(kernel, "CreateDirectoryTransactedW", w.BOOL,
                                      w.LPCWSTR, w.LPCWSTR, w.LPVOID, w.HANDLE)
        except (OSError, AttributeError) as exc:
            raise WriteRejected("unsupported_filesystem") from exc

    @staticmethod
    def _api(library, name, result, *arguments):
        function = getattr(library, name)
        function.restype = result
        function.argtypes = arguments
        return function

    @staticmethod
    def _check(value):
        if not value:
            raise c.WinError(c.get_last_error())
        return value

    @staticmethod
    def _handle(value):
        if value in (None, _INVALID):
            raise c.WinError(c.get_last_error())
        return value

    def _metadata(self, handle, expected_path, *, directory=False, allow_links=False):
        info = _FileInfo()
        self._check(self.info(handle, c.byref(info)))
        if info.attributes & _REPARSE or bool(info.attributes & _DIRECTORY) != directory:
            raise WriteRejected("unsafe_target")
        if not directory and not allow_links and info.links != 1:
            raise WriteRejected("unsafe_target")
        expected = str(expected_path)
        guid = expected.startswith("\\\\?\\Volume{")
        name = self._canonical_name(handle, int(guid))
        if ntpath.normcase(name if guid else name[4:]) != ntpath.normcase(expected):
            raise WriteRejected("unsafe_target")
        return info

    def _canonical_name(self, handle, volume_format):
        name = c.create_unicode_buffer(512)
        length = self.final_path(handle, name, len(name), volume_format)
        if not 0 < length < len(name) or not name.value.startswith("\\\\?\\"):
            raise WriteRejected("unsafe_target")
        return name.value

    @staticmethod
    def _identity(info):
        return (info.volume, info.index_hi, info.index_lo,
                info.created.dwHighDateTime, info.created.dwLowDateTime)

    @contextmanager
    def _pin(self, parent):
        anchor = parent.anchor
        if self.drive_type(anchor) != 3:
            raise WriteRejected("unsupported_filesystem")
        with ExitStack() as stack:
            identities = []
            volume_root = None
            for path in (*reversed(parent.parents), parent):
                pinned_path = volume_root + str(path)[len(anchor):] if volume_root else str(path)
                handle = self._handle(
                    self.open(pinned_path, _READ, _SHARE_READ, None, _EXISTING,
                              _DIRECTORY_HANDLE | _OPEN_REPARSE, None)
                )
                stack.callback(self.close, handle)
                info = self._metadata(handle, pinned_path, directory=True)
                if not identities:
                    flags = w.DWORD()
                    filesystem = c.create_unicode_buffer(32)
                    self._check(self.volume_info(handle, None, 0, None, None,
                                                 c.byref(flags), filesystem, len(filesystem)))
                    if filesystem.value != "NTFS" or not flags.value & 0x00200000:
                        raise WriteRejected("unsupported_filesystem")
                    volume_root = self._canonical_name(handle, 1)
                    if not volume_root.startswith("\\\\?\\Volume{") or not volume_root.endswith("}\\"):
                        raise WriteRejected("unsupported_filesystem")
                elif info.volume != identities[0][0]:
                    raise WriteRejected("unsafe_target")
                identities.append(self._identity(info))
            yield volume_root, tuple(identities)

    def _bytes(self, handle):
        buffer = c.create_string_buffer(_MAX_CONTENT + 1)
        size = w.DWORD()
        self._check(self.seek(handle, 0, None, 0))
        self._check(self.read(handle, buffer, len(buffer), c.byref(size), None))
        if size.value > _MAX_CONTENT:
            raise WriteRejected("destination_too_large")
        return buffer.raw[:size.value]

    def _version(self, handle, target):
        info = self._metadata(handle, target)
        basic = _BasicInfo()
        self._check(self.basic_info(handle, 0, c.byref(basic), c.sizeof(basic)))
        return (*self._identity(info), basic.modified, basic.changed, basic.attributes,
                sha256(self._bytes(handle)).hexdigest())

    def snapshot(self, target):
        with self._pin(target.parent) as ancestors:
            pinned_target = ancestors[0] + str(target)[len(target.anchor):]
            try:
                handle = self._handle(self.open(pinned_target, _READ, _SHARE_READ, None,
                                                _EXISTING, _OPEN_REPARSE, None))
            except OSError as exc:
                if exc.winerror == 2:
                    return ancestors, None
                raise
            try:
                return ancestors, self._version(handle, pinned_target)
            finally:
                self.close(handle)

    def read_text(self, target):
        with self._pin(target.parent) as ancestors:
            pinned_target = ancestors[0] + str(target)[len(target.anchor):]
            handle = self._handle(self.open(pinned_target, _READ, _SHARE_READ, None,
                                            _EXISTING, _OPEN_REPARSE, None))
            try:
                self._metadata(handle, pinned_target)
                return self._bytes(handle).decode("utf-8")
            finally:
                self.close(handle)

    def directory_snapshot(self, target):
        with self._pin(target) as pinned:
            return pinned

    def list_directory(self, target, observed, check_active):
        """No recursive traversal; held no-delete handles prevent ancestor replacement."""
        with self._pin(target) as pinned:
            if pinned != observed:
                raise WriteRejected("stale_target")
            path = pinned[0] + str(target)[len(target.anchor):]
            entries = []
            with os.scandir(path) as iterator:
                for entry in iterator:
                    check_active()
                    if len(entries) >= 64:
                        raise WriteRejected("output_limit")
                    try:
                        info = entry.stat(follow_symlinks=False)
                    except FileNotFoundError:
                        kind = "disappeared"
                    except PermissionError:
                        kind = "inaccessible"
                    else:
                        kind = ("reparse" if getattr(info, "st_file_attributes", 0) & _REPARSE
                                else "directory" if stat.S_ISDIR(info.st_mode)
                                else "file" if stat.S_ISREG(info.st_mode) else "other")
                    entries.append({"name": entry.name, "type": kind})
                    if len(json.dumps({"entries": entries}, ensure_ascii=True).encode()) > 4096:
                        raise WriteRejected("output_limit")
            check_active()
            return {"entries": sorted(entries, key=lambda row: (row["name"].casefold(), row["name"]))}

    def create_directory(self, target, observed_parent, timeout_ms, check_active):
        """Create exactly one leaf transactionally; no exist_ok and no parents."""
        with self._pin(target.parent) as pinned:
            if pinned != observed_parent:
                raise WriteRejected("stale_target")
            path = pinned[0] + str(target)[len(target.anchor):]
            transaction = self._handle(self.begin(None, None, 0, 0, 0, timeout_ms, None))
            committed = False
            try:
                check_active()
                self._check(self.mkdir_tx(None, path, None, transaction))
                handle = self._handle(self.open_tx(path, _READ, _SHARE_READ, None, _EXISTING,
                    _DIRECTORY_HANDLE | _OPEN_REPARSE, None, transaction, None, None))
                try:
                    identity = self._identity(self._metadata(handle, path, directory=True))
                finally:
                    self.close(handle)
                check_active()
                # A failed/interrupting commit has no safe automatic retry.
                try:
                    self._check(self.commit(transaction))
                except BaseException as exc:
                    raise WriteRejected("commit_outcome_unknown") from exc
                committed = True
                try:
                    with self._pin(target) as created:
                        if created[1][-1] != identity:
                            raise WriteRejected("stale_target")
                except BaseException as exc:
                    raise WriteRejected("commit_outcome_unknown") from exc
            finally:
                if not committed:
                    self.rollback(transaction)
                self.close(transaction)

    def write_exact(self, target, payload, observed, timeout_ms, check_active):
        with self._pin(target.parent) as ancestors:
            if ancestors != observed[0]:
                raise WriteRejected("stale_target")
            pinned_target = ancestors[0] + str(target)[len(target.anchor):]
            transaction = self._handle(self.begin(None, None, 0, 0, 0, timeout_ms, None))
            committed = False
            try:
                check_active()
                previous = observed[1]
                try:
                    handle = self._handle(self.open_tx(
                        pinned_target, _READ | _WRITE, 0, None, _NEW if previous is None else _EXISTING,
                        _OPEN_REPARSE, None, transaction, None, None,
                    ))
                except OSError as exc:
                    if exc.winerror in (2, 80, 183):
                        raise WriteRejected("stale_target") from exc
                    raise
                try:
                    if previous is None:
                        self._metadata(handle, pinned_target)
                    elif self._version(handle, pinned_target) != previous:
                        raise WriteRejected("stale_target")
                    check_active()
                    size = w.DWORD()
                    self._check(self.seek(handle, 0, None, 0))
                    if payload:
                        self._check(self.write(handle, payload, len(payload), c.byref(size), None))
                    if size.value != len(payload):
                        raise WriteRejected("write_failed")
                    self._check(self.truncate(handle))
                    if self._bytes(handle) != payload:
                        raise WriteRejected("verification_failed")
                    self._metadata(handle, pinned_target)
                finally:
                    self._check(self.close(handle))
                check_active()
                try:
                    self._check(self.commit(transaction))
                except BaseException as exc:
                    raise WriteRejected('commit_outcome_unknown') from exc
                committed = True
            finally:
                if not committed:
                    self.rollback(transaction)
                self.close(transaction)
