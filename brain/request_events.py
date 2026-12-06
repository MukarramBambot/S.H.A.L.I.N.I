"""Request-local, non-authorizing pre-effect observation; no global subscribers."""

from contextlib import contextmanager
from contextvars import ContextVar
from typing import Callable, Iterator
from hashlib import sha256
import json

_observer: ContextVar[Callable[[str], None] | None] = ContextVar("shalini_request_stage", default=None)
_operation = ContextVar('shalini_operation_binding', default=None)


def bind_operation(tool, summary):
    """Trusted observational binding, never a permission grant."""
    if tool not in ('write_text_file', 'create_directory', 'run_approved_program'):
        raise ValueError('invalid_operation_binding')
    digest = sha256(json.dumps({'tool':tool,'summary':summary}, sort_keys=True,
                              separators=(',',':')).encode()).hexdigest()
    if _observer.get() is not None:
        _operation.set((tool, digest))
    return digest


def current_operation():
    return _operation.get()


def clear_operation():
    _operation.set(None)


def operation_matches(tool, fingerprint):
    return _observer.get() is None or _operation.get() == (tool, fingerprint)


@contextmanager
def observe_requests(callback: Callable[[str], None]) -> Iterator[None]:
    token = _observer.set(callback)
    binding = _operation.set(None)
    try:
        yield
    finally:
        _observer.reset(token)
        _operation.reset(binding)


def report_stage(stage: str) -> None:
    callback = _observer.get()
    if callback is not None:
        callback(stage)  # Fail closed BEFORE an effect; never used after commit.


def report_committed() -> str | None:
    """Preserve verified commit evidence even if an observational subscriber fails.

    The caller must record/return the diagnostic; observer failure is not rollback.
    """
    callback = _observer.get()
    if callback is not None:
        try:
            callback("COMMITTED")
        except Exception:
            return "commit_observer_failed"
    return None
