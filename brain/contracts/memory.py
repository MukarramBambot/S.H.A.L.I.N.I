"""Private memory v1 contracts; IDs are data, never authorization."""
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from math import isfinite
from .api import BrainRequest, ContractError

VERSION='shalini.memory/1'
ERRORS=frozenset('memory_not_found memory_access_denied memory_scope_mismatch memory_validation_failed memory_schema_unsupported memory_storage_busy memory_storage_corrupt memory_storage_failed memory_capacity_exceeded memory_write_uncertain memory_conflict memory_expired memory_retrieval_failed memory_context_overflow memory_tokenizer_unavailable memory_migration_failed memory_shutdown_incomplete memory_clock_invalid authorization_required cancelled deadline_exceeded'.split())
_admitted=ContextVar('shalini_private_memory_request',default=None)

@contextmanager
def _memory_admission(request):
    token=_admitted.set(request)
    try:yield
    finally:_admitted.reset(token)

def require_memory_admission(request):
    if type(request) is not BrainRequest or _admitted.get() is not request:
        raise ContractError('memory_access_denied')

def identifier(value):
    if type(value) is not str or not 1<=len(value)<=128 or any(ord(x)<32 for x in value):
        raise ContractError('memory_validation_failed')

def size(value):
    if type(value) is not str:raise ContractError('memory_validation_failed')
    try:return len(value.encode('utf-8'))
    except UnicodeError as exc:raise ContractError('memory_validation_failed') from exc

@dataclass(frozen=True)
class MemoryScope:
    project: str
    owner: str
    session: str
    def __post_init__(self):
        for value in (self.project,self.owner,self.session):identifier(value)
    @property
    def key(self):return self.project,self.owner,self.session

@dataclass(frozen=True)
class MemoryProvenance:
    origin: str
    source_id: str
    def __post_init__(self):
        if self.origin not in ('user','imported','model','conversation'):
            raise ContractError('memory_validation_failed')
        identifier(self.source_id)

@dataclass(frozen=True)
class MemoryRecord:
    record_id: str
    scope: MemoryScope
    category: str
    content: str
    created: float
    updated: float
    expires: float
    provenance: MemoryProvenance
    revision: int=1
    deleted: bool=False
    version: str=VERSION
    @property
    def identity(self):return MemoryIdentity(self.scope,self.record_id)
    def __post_init__(self):
        identifier(self.record_id)
        if self.version!=VERSION:raise ContractError('memory_schema_unsupported')
        if (type(self.scope) is not MemoryScope or type(self.provenance) is not MemoryProvenance
                or self.category not in ('explicit','turn','working') or type(self.content) is not str
                or size(self.content)>2048 or type(self.deleted) is not bool
                or not self.deleted and not self.content
                or type(self.revision) is not int or not 1<=self.revision<=1_000_000
                or any(type(x) not in (float,int) or not isfinite(x) or x<=0 for x in (self.created,self.updated,self.expires))
                or not self.created<=self.updated or not self.created<self.expires):
            raise ContractError('memory_validation_failed')

@dataclass(frozen=True)
class MemoryRetentionPolicy:
    record_limit: int=10000
    history_limit: int=128
    recent_limit: int=8
    candidates: int=64
    results: int=5
    history_days: int=30
    fact_days: int=365
    approval_seconds: float=60
    def __post_init__(self):
        for x,lo,hi in ((self.record_limit,1,20000),(self.history_limit,1,128),(self.recent_limit,0,8),
                        (self.candidates,8,64),(self.results,1,5),(self.history_days,1,30),(self.fact_days,1,365)):
            if type(x) is not int or not lo<=x<=hi:raise ContractError('memory_validation_failed')
        if type(self.approval_seconds) not in (float,int) or not 0<self.approval_seconds<=60:
            raise ContractError('memory_validation_failed')

@dataclass(frozen=True)
class MemorySearchResult:
    record: MemoryRecord
    method: str
    keyword_hits: int
    def __post_init__(self):
        if (type(self.record) is not MemoryRecord or self.method not in ('recent','fts5+keyword','indexed-keyword')
                or type(self.keyword_hits) is not int or not 0<=self.keyword_hits<=8):
            raise ContractError('memory_validation_failed')

@dataclass(frozen=True)
class ContextAssembly:
    messages: tuple[tuple[str,str],...]
    sources: tuple[MemorySearchResult,...]
    omitted: int
    input_tokens: int
    reserved_output: int
    dependencies: tuple[tuple[str,int],...]=()
    def __post_init__(self):
        if (type(self.messages) is not tuple or len(self.messages)!=1 or type(self.messages[0]) is not tuple
                or len(self.messages[0])!=2 or self.messages[0][0]!='user' or type(self.messages[0][1]) is not str
                or type(self.sources) is not tuple or len(self.sources)>13 or any(type(x) is not MemorySearchResult for x in self.sources)
                or type(self.omitted) is not int or self.omitted<0 or type(self.input_tokens) is not int
                or not 1<=self.input_tokens<=1024 or type(self.reserved_output) is not int or not 1<=self.reserved_output<=128
                or type(self.dependencies) is not tuple or len(self.dependencies)>128):raise ContractError('memory_validation_failed')

@dataclass(frozen=True)
class ConversationSession:
    scope: MemoryScope
    enabled: bool
    revision: int
    expires: float
    history_limit: int=128
    history_days: int=30
    def __post_init__(self):
        if (type(self.scope) is not MemoryScope or type(self.enabled) is not bool or type(self.revision) is not int
                or not 0<=self.revision<=1_000_000 or type(self.expires) not in (float,int)
                or not isfinite(self.expires) or self.expires<0 or type(self.history_limit) is not int
                or not 1<=self.history_limit<=128 or type(self.history_days) is not int or not 1<=self.history_days<=30):
            raise ContractError('memory_validation_failed')

@dataclass(frozen=True)
class MemoryPreview:
    action: str
    target: str
    scope: MemoryScope
    revision: int
    content_sha256: str
    retention_days: int
    content_preview: str=''

@dataclass(frozen=True)
class MemoryOperationResult:
    record_id: str
    revision: int
    status: str='verified'

@dataclass(frozen=True)
class MemoryIdentity:
    scope: MemoryScope
    record_id: str
    def __post_init__(self):
        if type(self.scope) is not MemoryScope:raise ContractError('memory_validation_failed')
        identifier(self.record_id)

@dataclass(frozen=True)
class MemoryQuery:
    text: str
    limit: int=5
    def __post_init__(self):
        if type(self.text) is not str or size(self.text)>256 or type(self.limit) is not int or not 1<=self.limit<=5:
            raise ContractError('memory_validation_failed')

@dataclass(frozen=True)
class ContextBudget:
    context_tokens: int
    output_tokens: int
    def __post_init__(self):
        if (type(self.context_tokens) is not int or not 2<=self.context_tokens<=1024
                or type(self.output_tokens) is not int or not 1<=self.output_tokens<self.context_tokens):
            raise ContractError('memory_context_overflow')

@dataclass(frozen=True)
class ConversationTurn:
    user_text: str
    assistant_text: str
    request_id: str
    assistant_origin: str='model'
    assistant_verified: bool=False
    def __post_init__(self):
        identifier(self.request_id)
        if (self.assistant_origin!='model' or self.assistant_verified is not False
                or any(type(x) is not str for x in (self.user_text,self.assistant_text))
                or size(self.user_text+self.assistant_text)>1800):
            raise ContractError('memory_capacity_exceeded')
