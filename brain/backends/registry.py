"""Trusted construction and bounded TOML settings; no dynamic plugin imports."""
from dataclasses import dataclass
from pathlib import Path
from threading import Lock
import re
import tomllib
from brain.contracts import ContractError
from brain.contracts.model_backend import BackendIdentity, BackendCapabilities


@dataclass(frozen=True)
class BackendConfig:
    approved_root: Path
    artifact: str
    manifest_sha256: str
    backend_id: str = 't1'
    context_tokens: int = 1024
    max_output_tokens: int = 128
    temperature: float = 0.0
    seed: int = 0
    streaming: bool = True
    threads: int = 2
    load_seconds: float = 120
    generation_seconds: float = 120
    cleanup_seconds: float = 5
    pending_requests: int = 1
    buffered_events: int = 16

    def __post_init__(self):
        from brain.contracts.model_backend import GenerationParameters
        GenerationParameters(self.max_output_tokens, self.temperature, self.seed)
        path = Path(self.artifact) if type(self.artifact) is str else None
        if (not isinstance(self.approved_root, Path) or not self.approved_root.is_absolute()
                or path is None or path.anchor or not path.parts
                or any(x in ('.', '..') for x in path.parts) or any(x in self.artifact for x in (':', '\x00'))
                or len(self.artifact) > 256 or type(self.manifest_sha256) is not str
                or not re.fullmatch('[0-9a-f]{64}', self.manifest_sha256)
                or type(self.backend_id) is not str or not self.backend_id.isidentifier()
                or type(self.context_tokens) is not int or not 2 <= self.context_tokens <= 1024
                or self.max_output_tokens >= self.context_tokens or type(self.streaming) is not bool
                or type(self.threads) is not int or not 1 <= self.threads <= 4
                or any(type(x) not in (int, float) or not 0 < x <= 120 for x in (self.load_seconds, self.generation_seconds))
                or type(self.cleanup_seconds) not in (int,float) or not 0 < self.cleanup_seconds <= 30
                or type(self.pending_requests) is not int or not 1 <= self.pending_requests <= 16
                or type(self.buffered_events) is not int or not 4 <= self.buffered_events <= 64):
            raise ContractError('invalid_backend_config')

    @classmethod
    def from_toml(cls, text, *, approved_root):
        if type(text) is not str or len(text) > 8192: raise ContractError('invalid_backend_config')
        try:
            data = tomllib.loads(text)
            if set(data) != {'backend'} or type(data['backend']) is not dict or 'approved_root' in data['backend']:
                raise ValueError()
            return cls(approved_root=approved_root, **data['backend'])
        except (ValueError, TypeError, KeyError) as exc:
            raise ContractError('invalid_backend_config') from exc


@dataclass(frozen=True)
class BackendRegistration:
    identity: BackendIdentity
    capabilities: BackendCapabilities
    factory: object


class BackendRegistry:
    def __init__(self, allowed=('t1',)):
        if type(allowed) is not tuple or not 1 <= len(allowed) <= 8 or any(type(x) is not str for x in allowed):
            raise ContractError('backend_not_allowed')
        self.allowed = frozenset(allowed)
        self._entries = {}; self._lock = Lock()

    def register(self, identity, capabilities, factory):
        if (type(identity) is not BackendIdentity or type(capabilities) is not BackendCapabilities
                or not callable(factory)): raise ContractError('backend_protocol_mismatch')
        if identity.backend_id not in self.allowed: raise ContractError('backend_not_allowed')
        with self._lock:
            if identity.backend_id in self._entries: raise ContractError('duplicate_backend')
            if len(self._entries) >= 8: raise ContractError('backend_capacity')
            self._entries[identity.backend_id] = BackendRegistration(identity, capabilities, factory)

    def resolve(self, backend_id, *, selection=None):
        if backend_id not in self.allowed: raise ContractError('backend_not_allowed')
        with self._lock: entry = self._entries.get(backend_id)
        if entry is None: raise ContractError('backend_not_found')
        if selection is not None and (entry.identity.family != selection.backend
                                      or selection.shalini_only and not entry.identity.shalini):
            raise ContractError('backend_not_allowed')
        return entry


def t1_registry():
    from .t1 import T1Adapter
    registry = BackendRegistry()
    registry.register(BackendIdentity('t1'), BackendCapabilities(), T1Adapter)
    return registry
