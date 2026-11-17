"""Trusted application request metadata, separate from model output."""

from dataclasses import dataclass, field
from threading import Event
from time import monotonic
from typing import Callable, Literal
from uuid import uuid4


@dataclass(frozen=True)
class BrainRequest:
    content: str
    source: Literal["text", "voice"]
    session_id: str
    project_root: str | None = None
    language: str | None = None
    model_preference: str | None = None
    timeout_seconds: float = 120
    max_tokens: int = 256
    tool_calls: int = 1
    request_id: str = field(default_factory=lambda: uuid4().hex)
    issued_at: float = field(default_factory=monotonic)
    cancelled: Event = field(default_factory=Event, repr=False)
    confirm: Callable | None = field(default=None, repr=False)
    history_channel: str | None = None
    require_typed_writes: bool = False
    on_progress: Callable[[str], None] | None = field(default=None, repr=False)
