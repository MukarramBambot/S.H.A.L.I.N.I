"""Versioned model data and the private scheduler admission bridge (stdlib only)."""
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from enum import Enum
from math import isfinite
from typing import Iterator, Protocol
from .api import BrainRequest, ContractError, RequestMetadata

PROTOCOL = 'shalini.model/1'
_admission = ContextVar('shalini_model_admission', default=None)
_context_check = ContextVar('shalini_model_context_check',default=None)

@contextmanager
def _model_context_guard(check):
    token=_context_check.set(check)
    try:yield
    finally:_context_check.reset(token)

def check_model_context():
    check=_context_check.get()
    if check is not None:check()

def t1_prompt_tokens(messages):
    return 1+len('\n'.join(text for _,text in messages).encode('utf-8'))


@contextmanager
def _model_admission(request):
    token = _admission.set(request)
    try: yield
    finally: _admission.reset(token)


def require_admission(request):
    if type(request) is not BrainRequest or _admission.get() is not request:
        raise ContractError('model_admission_required')


@dataclass(frozen=True)
class BackendIdentity:
    backend_id: str
    family: str = 't1'
    shalini: bool = True
    protocol: str = PROTOCOL

    def __post_init__(self):
        if self.protocol != PROTOCOL: raise ContractError('backend_protocol_mismatch')
        if (type(self.backend_id) is not str or not self.backend_id.isidentifier()
                or len(self.backend_id) > 48 or self.family not in ('t1', 'qwen')
                or type(self.shalini) is not bool or self.shalini != (self.family == 't1')):
            raise ContractError('invalid_backend_identity')


@dataclass(frozen=True)
class BackendCapabilities:
    context_tokens: int = 1024
    output_tokens: int = 128
    native_streaming: bool = True
    cooperative_cancel: bool = True
    native_abort: bool = False
    task: str = 'text_generation'
    cpu_only: bool = True

    def __post_init__(self):
        if (type(self.context_tokens) is not int or not 2 <= self.context_tokens <= 4096
                or type(self.output_tokens) is not int or not 1 <= self.output_tokens < self.context_tokens
                or self.task != 'text_generation'
                or any(type(x) is not bool for x in (self.native_streaming, self.cooperative_cancel,
                                                    self.native_abort, self.cpu_only)) or not self.cpu_only):
            raise ContractError('invalid_backend_capabilities')


@dataclass(frozen=True)
class GenerationParameters:
    output_tokens: int = 32
    temperature: float = 0.0
    seed: int = 0

    def __post_init__(self):
        if (type(self.output_tokens) is not int or not 1 <= self.output_tokens <= 128
                or type(self.temperature) not in (float, int) or not isfinite(self.temperature)
                or not 0 <= self.temperature <= 5 or type(self.seed) is not int or not 0 <= self.seed < 2**31):
            raise ContractError('invalid_generation_request')


@dataclass(frozen=True)
class GenerationRequest:
    metadata: RequestMetadata
    messages: tuple[tuple[str, str], ...]
    parameters: GenerationParameters
    context_tokens: int
    streaming: bool = True
    task: str = 'text_generation'
    protocol: str = PROTOCOL

    def __post_init__(self):
        if self.protocol != PROTOCOL: raise ContractError('backend_protocol_mismatch')
        if self.task != 'text_generation': raise ContractError('unsupported_capability')
        if (type(self.metadata) is not RequestMetadata or type(self.parameters) is not GenerationParameters
                or type(self.messages) is not tuple or not 1 <= len(self.messages) <= 8
                or any(type(x) is not tuple or len(x) != 2 or x[0] not in ('user', 'assistant', 'system')
                       or type(x[1]) is not str for x in self.messages)
                or sum(len(x[1]) for x in self.messages) > 16384
                or type(self.context_tokens) is not int or not 2 <= self.context_tokens <= 1024
                or type(self.streaming) is not bool):
            raise ContractError('invalid_generation_request')


@dataclass(frozen=True)
class GenerationChunk:
    sequence: int
    text: str
    buffered: bool = False

    def __post_init__(self):
        if (type(self.sequence) is not int or self.sequence < 0 or type(self.text) is not str
                or len(self.text) > 4096 or type(self.buffered) is not bool):
            raise ContractError('stream_interrupted')


class HealthState(str, Enum):
    UNINITIALIZED = 'uninitialized'
    INITIALIZING = 'initializing'
    READY = 'ready'
    BUSY = 'busy'
    FAILED = 'failed'
    STOPPING = 'stopping'
    STOPPED = 'stopped'
    UNSETTLED = 'unsettled'


@dataclass(frozen=True)
class BackendHealth:
    state: HealthState = HealthState.UNINITIALIZED
    registered: bool = True
    artifact_validated: bool = False
    loaded: bool = False
    inference_verified: bool = False
    resources_available: bool | None = None
    last_error: str | None = None
    diagnostic_category: str | None = None

    def __post_init__(self):
        if (type(self.state) is not HealthState
                or any(type(x) is not bool for x in (self.registered,self.artifact_validated,self.loaded,self.inference_verified))
                or self.resources_available is not None and type(self.resources_available) is not bool
                or any(x is not None and (type(x) is not str or not x.isidentifier() or len(x)>128)
                       for x in (self.last_error,self.diagnostic_category))):
            raise ContractError('invalid_backend_health')


class BackendAdapter(Protocol):
    def load(self, request: BrainRequest, check) -> None: ...
    def stream(self, generation: GenerationRequest, request: BrainRequest, check) -> Iterator[GenerationChunk]: ...
    def cancel(self) -> None: ...
    def close(self) -> None: ...
