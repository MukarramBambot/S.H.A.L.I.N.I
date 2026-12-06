"""Exact-operation authorization for the legacy model-facing text writer."""

from collections import deque
from dataclasses import dataclass, field
import errno
from functools import lru_cache
from hashlib import sha256
import json
import logging
import os
from pathlib import Path, PureWindowsPath
import re
from threading import Event, Lock
from time import monotonic, time
from typing import Callable

from .windows_write import WindowsWriter, WriteRejected


TOOL = "write_text_file"
MAX_BYTES = 64 * 1024
APPROVAL_SECONDS = 60
TRANSACTION_MS = 5000
_NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_. -]*")
_DEVICE = re.compile(r"CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9]", re.I)
_PROTECTED = {
    "__pycache__", "appdata", "windows", "program files", "program files (x86)", "programdata",
    "system volume information", "recovery", "config", "config.py", "credentials",
    "credential", "keys", "secrets", "secret", "private", "tokens", "token", "auth",
    "id_rsa", "id_ed25519", "ntuser", "desktop.ini", "bootmgr", "pagefile", "hiberfil",
}
_PROTECTED_EXTENSIONS = {".db", ".sqlite", ".sqlite3", ".pem", ".pfx", ".p12", ".key", ".kdbx", ".env"}
_AUDIT = logging.getLogger("shalini.security")
_AUDIT_HISTORY = deque(maxlen=256)


def audit_history():
    return [dict(event) for event in list(_AUDIT_HISTORY)]


def _record(event):
    record = {**event, "timestamp": time()}
    _AUDIT_HISTORY.append(record)
    try:
        _AUDIT.log(logging.INFO if event["execution"] == "committed" else logging.WARNING,
                   "strict_write", extra={"security_event": dict(record)})
    except Exception:
        # The bounded local history remains available if an optional handler fails.
        pass


@lru_cache(maxsize=1)
def _writer():
    return WindowsWriter()


@dataclass(frozen=True)
class WriteContext:
    root: str | None
    task_id: str
    caller: str
    cancelled: Event
    scope_current: Callable[[], bool] | None = field(default=None, repr=False)
    expires_at: float | None = None


@dataclass(frozen=True)
class WriteRequest:
    target: Path
    payload: bytes = field(repr=False)
    digest: str


@dataclass(frozen=True)
class WritePreview:
    context: WriteContext
    request: WriteRequest
    observed: tuple
    expires_at: float

    @property
    def operation(self):
        return "create" if self.observed[1] is None else "overwrite"

    def summary(self):
        version = self.observed[1]
        return {
            "task": self.context.task_id,
            "project_root": self.context.root,
            "destination": str(self.request.target),
            "operation": self.operation,
            "utf8_bytes": len(self.request.payload),
            "content_sha256": self.request.digest,
            "previous_sha256": version[-1] if version is not None else None,
        }


class _Approval:
    def __init__(self, preview):
        self._preview = preview
        self._lock = Lock()
        self._used = False

    def consume(self, context, request):
        with self._lock:
            if self._used:
                raise WriteRejected("approval_used")
            if context is not self._preview.context or request != self._preview.request:
                raise WriteRejected("approval_mismatch")
            _check_active(self._preview)
            self._used = True
            return self._preview


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise WriteRejected("invalid_arguments")
        result[key] = value
    return result


def _parts(parts):
    if not 1 <= len(parts) <= 24:
        raise WriteRejected("unsafe_target")
    for part in parts:
        stem = part.partition(".")[0].rstrip(" ")
        if (len(part) > 120 or not _NAME.fullmatch(part) or part.endswith((".", " "))
                or _DEVICE.fullmatch(stem) or stem.lower() in _PROTECTED or part.lower() in _PROTECTED
                or PureWindowsPath(part).suffix.lower() in _PROTECTED_EXTENSIONS):
            raise WriteRejected("unsafe_target")


def prepare_request(raw, context):
    if isinstance(raw, str):
        # A JSON encoder can escape each UTF-8 byte several times.
        if len(raw) > MAX_BYTES * 6 + 1024:
            raise WriteRejected("payload_too_large")
        try:
            raw = json.loads(raw, object_pairs_hook=_unique_object)
        except (ValueError, RecursionError) as exc:
            raise WriteRejected("invalid_arguments") from exc
    if type(raw) is not dict or raw.keys() != {"path", "content"}:
        raise WriteRejected("invalid_arguments")
    path, content = raw["path"], raw["content"]
    if type(path) is not str or type(content) is not str or not path:
        raise WriteRejected("invalid_arguments")
    if len(content) > MAX_BYTES:
        raise WriteRejected("payload_too_large")
    try:
        payload = content.encode("utf-8", errors="strict")
    except UnicodeError as exc:
        raise WriteRejected("invalid_arguments") from exc
    if len(payload) > MAX_BYTES:
        raise WriteRejected("payload_too_large")
    if not isinstance(context.root, str) or not re.match(r"^[A-Za-z]:[\\/]", context.root):
        raise WriteRejected("missing_project_root")
    root_parts = re.split(r"[\\/]", context.root[3:])
    _parts(root_parts)
    path_parts = re.split(r"[\\/]", path)
    _parts(path_parts)
    if os.name != "nt":
        raise WriteRejected("unsupported_filesystem")
    target = Path(context.root).joinpath(*path_parts)
    if len(str(target)) > 240:
        raise WriteRejected("unsafe_target")
    for name in ("SystemRoot", "ProgramFiles", "ProgramFiles(x86)", "ProgramData", "LOCALAPPDATA", "APPDATA"):
        protected_root = os.environ.get(name)
        if protected_root and target.is_relative_to(Path(protected_root)):
            raise WriteRejected("unsafe_target")
    return WriteRequest(target, payload, sha256(payload).hexdigest())


def _check_active(preview):
    if preview.context.cancelled.is_set():
        raise WriteRejected("cancelled")
    if monotonic() >= preview.expires_at:
        raise WriteRejected("approval_expired")
    if preview.context.scope_current is not None and not preview.context.scope_current():
        raise WriteRejected("scope_changed")


def authorize(preview, confirm):
    from brain.request_events import report_stage, bind_operation, operation_matches

    _check_active(preview)
    summary = preview.summary()
    fingerprint = bind_operation(TOOL, summary)
    report_stage("AWAITING_CONSENT")
    if confirm is None or confirm(TOOL, {**summary,'fingerprint':fingerprint}, preview.context.caller) is not True:
        raise WriteRejected("approval_denied")
    if not operation_matches(TOOL, fingerprint):
        raise WriteRejected('approval_mismatch')
    _check_active(preview)
    return _Approval(preview)


def commit_approved(writer, approval, context, request):
    from brain.request_events import report_stage

    if type(approval) is not _Approval:
        raise WriteRejected("approval_denied")
    preview = approval.consume(context, request)
    remaining_ms = int((preview.expires_at - monotonic()) * 1000)
    if remaining_ms <= 0:
        raise WriteRejected("approval_expired")
    report_stage("EXECUTING")
    writer.write_exact(request.target, request.payload, preview.observed,
                       min(TRANSACTION_MS, remaining_ms), lambda: _check_active(preview))


def execute_strict_write(raw, context, confirm):
    """Return a redacted, structured result. This function never calls the legacy writer."""
    from brain.contracts import ContractError
    from brain.request_events import clear_operation
    if type(context) is not WriteContext:
        return {"status": "authorization_required", "error": "authorization_required", "operation": None}
    event = {"tool": TOOL, "task_id": context.task_id, "operation": None,
             "validation": "pending", "authorization": "not_granted", "execution": "not_started",
             "error_category": None}
    try:
        if context.cancelled.is_set():
            raise WriteRejected("cancelled")
        request = prepare_request(raw, context)
        writer = _writer()
        expires = min(monotonic() + APPROVAL_SECONDS, context.expires_at or float('inf'))
        preview = WritePreview(context, request, writer.snapshot(request.target), expires)
        event.update(operation=preview.operation, validation="passed")
        approval = authorize(preview, confirm)
        event.update(authorization="granted", execution="attempted")
        commit_approved(writer, approval, context, request)
        event["execution"] = "committed"
        from brain.request_events import report_committed

        observation_error = report_committed()
        result = {"status": "verified", "operation": preview.operation, "bytes_written": len(request.payload)}
        if observation_error is not None:
            event["observation_error"] = observation_error
            result["observation_error"] = observation_error
        return result
    except WriteRejected as exc:
        category = exc.category
    except ContractError as exc:
        category = exc.code
    except EOFError:
        context.cancelled.set()
        category = "cancelled"
    except KeyboardInterrupt:
        context.cancelled.set()
        category = "commit_outcome_unknown" if event["execution"] == "attempted" else "cancelled"
    except OSError as exc:
        category = _filesystem_error(exc)
    except Exception:
        category = "internal_error"
    finally:
        clear_operation()
        if event["execution"] == "committed":
            _record(event)
    if event["validation"] == "pending" and category != "cancelled":
        event["validation"] = "rejected"
    if event["execution"] == "attempted":
        event["execution"] = "unknown" if category == "commit_outcome_unknown" else "failed"
    event["error_category"] = category
    _record(event)
    status = {"cancelled": "cancelled", "commit_outcome_unknown": "unknown"}.get(category, "rejected")
    return {"status": status, "error": category, "operation": event["operation"]}


def _filesystem_error(exc, *, directory=False):
    """Stable redacted categories; never retry a failed/uncertain mutation."""
    code = getattr(exc, "winerror", None)
    if directory and (code in (80, 183) or exc.errno == errno.EEXIST):
        return "target_exists"
    if directory and (code in (2, 3) or exc.errno == errno.ENOENT):
        return "file_not_found"
    if exc.errno == errno.ENOSPC or code in (39, 112):
        return "disk_full"
    if exc.errno in (errno.EACCES, errno.EPERM) or code == 5:
        return "access_denied"
    if exc.errno == errno.EINTR or code == 995:
        return "commit_outcome_unknown"
    return "filesystem_error"


def execute_strict_directory(raw, context, confirm, *, remaining=APPROVAL_SECONDS):
    """One consent-bound leaf creation using existing request journal observations."""
    from brain.request_events import report_stage, report_committed, bind_operation, operation_matches, clear_operation
    from brain.contracts import ContractError
    expires_at = monotonic() + min(APPROVAL_SECONDS, remaining)
    try:
        if type(context) is not WriteContext or type(raw) is not dict or set(raw) != {'path'}:
            raise WriteRejected('invalid_arguments')
        request = prepare_request({'path': raw['path'], 'content': ''}, context)
        writer = _writer()
        parent = writer.directory_snapshot(request.target.parent)
        preview = WritePreview(context, request, (parent, None), expires_at)
        _check_active(preview)
        summary = preview.summary()
        fingerprint = bind_operation('create_directory', summary)
        report_stage('AWAITING_CONSENT')
        if not callable(confirm) or confirm('create_directory', {**summary,'fingerprint':fingerprint}, context.caller) is not True:
            raise WriteRejected('approval_denied')
        if not operation_matches('create_directory', fingerprint):
            raise WriteRejected('approval_mismatch')
        _check_active(preview)
        report_stage('EXECUTING')
        writer.create_directory(request.target, parent,
            min(TRANSACTION_MS, max(1, int((preview.expires_at - monotonic()) * 1000))),
            lambda: _check_active(preview))
        observation_error = report_committed()
        return {'status': 'verified', 'observation_error': observation_error}
    except WriteRejected as exc:
        code = exc.category
    except ContractError as exc:
        code = exc.code
    except OSError as exc:
        code = _filesystem_error(exc, directory=True)
    except (KeyboardInterrupt, EOFError):
        code = 'commit_outcome_unknown'
    except Exception:
        code = 'internal_error'
    finally:
        clear_operation()
    return {'status': 'unknown' if code == 'commit_outcome_unknown' else 'rejected', 'error': code}
