"""Request-local, non-authorizing pre-effect observation; no global subscribers."""

from contextlib import contextmanager
from contextvars import ContextVar
from typing import Callable, Iterator

_observer: ContextVar[Callable[[str], None] | None] = ContextVar("shalini_request_stage", default=None)


@contextmanager
def observe_requests(callback: Callable[[str], None]) -> Iterator[None]:
    token = _observer.set(callback)
    try:
        yield
    finally:
        _observer.reset(token)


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
