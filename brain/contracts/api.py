"""Standard-library contracts, independent of tensor, GUI and provider packages."""

from dataclasses import dataclass, field
from math import isfinite
from threading import Event
from typing import Iterator, Literal, Mapping, Protocol, runtime_checkable
from types import MappingProxyType

from brain.knowledge.memory_manager import MemoryRecord

API_VERSION = "shalini.brain/1"
BackendName = Literal["tools", "t1", "qwen", "auto", "legacy"]


class ContractError(Exception):
    """Stable redacted error code, never an approval or a retry instruction."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@runtime_checkable
class Clock(Protocol):
    def now(self) -> float: ...


@dataclass(frozen=True)
class CancellationToken:
    """Shared Event capability. Call adapter.cancel for active backend interruption."""

    event: Event = field(default_factory=Event, repr=False, compare=False)

    def __post_init__(self):
        if not isinstance(self.event, Event):
            raise ContractError("invalid_cancellation_token")

    def cancel(self) -> None:
        self.event.set()

    @property
    def cancelled(self) -> bool:
        return self.event.is_set()


@dataclass(frozen=True)
class RequestMetadata:
    request_id: str
    session_id: str
    project_id: str
    user_id: str
    trace_id: str

    def __post_init__(self):
        for value in (self.request_id, self.session_id, self.project_id, self.user_id, self.trace_id):
            if (type(value) is not str or not value.strip() or len(value) > 128
                    or any(ord(c) < 32 for c in value)):
                raise ContractError("invalid_identity")


@dataclass(frozen=True)
class ModelSelection:
    backend: BackendName
    shalini_only: bool = False

    def __post_init__(self):
        if self.backend not in ("tools", "t1", "qwen", "auto", "legacy") or type(self.shalini_only) is not bool:
            raise ContractError("invalid_model_selection")
        if self.shalini_only and self.backend not in ("tools", "t1"):
            raise ContractError("model_policy_denied")


@dataclass(frozen=True)
class ContextLimits:
    context_tokens: int = 1024
    output_tokens: int = 128

    def __post_init__(self):
        if (type(self.context_tokens) is not int or type(self.output_tokens) is not int
                or not 1 <= self.output_tokens < self.context_tokens <= 1_000_000):
            raise ContractError("invalid_context_limits")


@dataclass(frozen=True)
class BrainRequest:
    metadata: RequestMetadata
    content: str
    deadline: float  # Absolute monotonic time in the injected Clock domain, not UTC.
    selection: ModelSelection
    limits: ContextLimits = field(default_factory=ContextLimits)
    cancellation: CancellationToken = field(default_factory=CancellationToken, repr=False)
    source: Literal["text", "voice"] = "text"
    project_root: str | None = None
    api_version: str = API_VERSION

    def __post_init__(self):
        if (type(self.metadata) is not RequestMetadata or type(self.selection) is not ModelSelection
                or type(self.limits) is not ContextLimits or type(self.cancellation) is not CancellationToken):
            raise ContractError("invalid_request_envelope")
        if self.api_version != API_VERSION:
            raise ContractError("unsupported_version")
        if type(self.content) is not str or not self.content.strip() or len(self.content) > 4096:
            raise ContractError("invalid_input")
        if type(self.deadline) not in (float, int) or not isfinite(self.deadline):
            raise ContractError("invalid_deadline")
        if self.source not in ("text", "voice") or (self.project_root is not None and type(self.project_root) is not str):
            raise ContractError("invalid_scope")

    def remaining(self, clock: Clock) -> float:
        if self.cancellation.cancelled:
            raise ContractError("cancelled")
        remaining = self.deadline - clock.now()
        if remaining <= 0:
            raise ContractError("deadline_exceeded")
        if remaining > 300:
            raise ContractError("deadline_limit")
        return remaining


@dataclass(frozen=True)
class ErrorInfo:
    code: str
    message: str = "Request did not complete; inspect its structured outcome."
    retryable: bool = False

    def __post_init__(self):
        if type(self.code) is not str or not self.code.isidentifier() or len(self.code) > 64:
            raise ContractError("invalid_error_code")
        if type(self.message) is not str or len(self.message) > 512 or type(self.retryable) is not bool:
            raise ContractError("invalid_error")
        if self.code == "commit_outcome_unknown" and self.retryable:
            raise ContractError("unsafe_retry")


@dataclass(frozen=True)
class BrainResponse:
    metadata: RequestMetadata
    status: Literal["completed", "failed", "cancelled", "deadline_exceeded", "blocked", "incomplete"]
    text: str = ""
    verification: Literal["verified", "unverified", "not_performed"] = "not_performed"
    requested_backend: str = ""
    actual_backend: str | None = None
    execution_mode: str | None = None
    error: ErrorInfo | None = None
    fallback_used: bool = False
    fallback_reason: str | None = None
    model_id: str | None = None
    model_version: str | None = None
    api_version: str = API_VERSION

    def __post_init__(self):
        if self.api_version != API_VERSION or type(self.metadata) is not RequestMetadata:
            raise ContractError("invalid_response_envelope")
        if (self.status not in ("completed", "failed", "cancelled", "deadline_exceeded", "blocked", "incomplete")
                or self.verification not in ("verified", "unverified", "not_performed") or type(self.text) is not str):
            raise ContractError("invalid_response")
        if (self.error is not None and type(self.error) is not ErrorInfo) or ((self.status == "completed") == (self.error is not None)):
            raise ContractError("invalid_response_error")


@dataclass(frozen=True)
class StreamEvent:
    metadata: RequestMetadata
    sequence: int
    kind: Literal["started", "text_delta", "completed", "failed", "cancelled", "deadline_exceeded"]
    text: str = ""
    response: BrainResponse | None = None
    api_version: str = API_VERSION

    def __post_init__(self):
        if (self.api_version != API_VERSION or type(self.metadata) is not RequestMetadata
                or type(self.sequence) is not int or self.sequence < 0 or type(self.text) is not str
                or self.kind not in ("started", "text_delta", "completed", "failed", "cancelled", "deadline_exceeded")):
            raise ContractError("invalid_stream_event")
        if self.response is not None and (type(self.response) is not BrainResponse or self.response.metadata != self.metadata):
            raise ContractError("stream_identity_mismatch")
        terminal = self.kind not in ("started", "text_delta")
        if terminal != (self.response is not None) or (self.kind == "started" and self.sequence != 0):
            raise ContractError("invalid_stream_event")
        if self.response is not None:
            expected = self.response.status if self.response.status in ("completed", "cancelled", "deadline_exceeded") else "failed"
            if self.kind != expected:
                raise ContractError("invalid_stream_outcome")


@dataclass(frozen=True)
class ToolCall:
    name: str
    arguments: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self):
        if type(self.name) is not str or not self.name or len(self.name) > 128:
            raise ContractError("invalid_tool")
        if not isinstance(self.arguments, Mapping) or any(type(k) is not str or type(v) is not str
                                                         for k, v in self.arguments.items()):
            raise ContractError("invalid_tool_arguments")
        object.__setattr__(self, "arguments", MappingProxyType(dict(self.arguments)))


@dataclass(frozen=True)
class ToolResult:
    status: str
    text: str = ""
    error: ErrorInfo | None = None


@runtime_checkable
class BrainCore(Protocol):
    def submit(self, request: BrainRequest) -> BrainResponse: ...
    def stream(self, request: BrainRequest) -> Iterator[StreamEvent]: ...
    def cancel(self, request: BrainRequest) -> None: ...
    def close(self) -> None: ...


@runtime_checkable
class ModelBackend(Protocol):
    def generate(self, request: BrainRequest, messages: list[dict[str, str]]) -> BrainResponse: ...
    def stream(self, request: BrainRequest, messages: list[dict[str, str]]) -> Iterator[StreamEvent]: ...
    def cancel(self, request: BrainRequest) -> None: ...


@runtime_checkable
class MemoryStore(Protocol):
    def get(self, project_id: str, memory_id: str) -> MemoryRecord | None: ...
    def search(self, project_id: str, query: str, limit: int = 5) -> list[dict]: ...
    def put(self, record: MemoryRecord) -> None: ...


@runtime_checkable
class PermissionService(Protocol):
    # The existing strict service owns consent AND commit; a bool grant is not authority.
    def authorize_and_execute(self, call: ToolCall, request: BrainRequest) -> ToolResult: ...


@runtime_checkable
class ToolExecutor(Protocol):
    def execute(self, call: ToolCall, request: BrainRequest) -> ToolResult: ...


@runtime_checkable
class ResourceBudget(Protocol):
    @property
    def context_tokens(self) -> int: ...

    def check(self, request: BrainRequest) -> None: ...
