"""Legacy call ownership through the existing coordinator; unchanged model route."""
from threading import Lock,Event,BoundedSemaphore
from time import monotonic
from uuid import uuid4
from weakref import WeakKeyDictionary
import atexit

from .contracts import BrainRequest,BrainResponse,ContextLimits,ModelSelection,RequestMetadata,StreamEvent,ContractError
from .contracts.api import CancellationToken
from .contracts.adapters import MonotonicClock
from .contracts.lifecycle import SQLiteRequestClaims
from .contracts.lifecycle_runtime import RequestCoordinator,ProjectServices
from .execution_scope import execution_scope,ConsentHandoff
from .knowledge.sqlite_store import BrainSQLiteStore

class _Dispatch:
    def __init__(self,owner):self.owner=owner
    def stream(self,request):
        with self.owner.lock:job=self.owner.jobs[request.metadata.request_id]
        try:
            yield StreamEvent(request.metadata,0,'started')
            with execution_scope(request,consent=job[2],tool_limit=self.owner.runtime.limits.tool_steps):text=job[1]()
            yield StreamEvent(request.metadata,1,'completed',response=BrainResponse(request.metadata,'completed',str(text)))
        finally:
            with self.owner.lock:self.owner.jobs.pop(request.metadata.request_id,None)
    def cancel(self,request):
        request.cancellation.cancel()
        with self.owner.lock:job=self.owner.jobs.get(request.metadata.request_id)
        if job is not None and hasattr(job[0],'_cancel_underlying'):job[0]._cancel_underlying()
    def close(self):pass

class LegacyBoundary:
    def __init__(self,store=None):
        import config
        self.lock=Lock();self.jobs={};self.owners=WeakKeyDictionary();self.clock=MonotonicClock()
        self.project=config.BRAIN_CORE_PROJECT_ID
        self.claims=SQLiteRequestClaims(store or BrainSQLiteStore())
        self.runtime=RequestCoordinator({self.project:ProjectServices(core=_Dispatch(self))},self.claims,self.clock)
    def _reap_jobs(self):
        # Called with the job lock: late settlement of a never-dispatched queued
        # call has no stream-finally callback, but must release its registration.
        for rid,job in tuple(self.jobs.items()):
            if job[3] is not None and job[3].done:self.jobs.pop(rid,None)
    def invoke(self,owner,operation,text,source='text',cancelled=None,deadline=None,rid=None):
        with self.lock:
            entry=self.owners.get(owner)
            if entry is None:
                if len(self.owners)>=32:raise ContractError('session_capacity')
                entry=(getattr(owner,'session_id',uuid4().hex),Lock());self.owners[owner]=entry
        sid,slot=entry
        if not slot.acquire(blocking=False):raise ContractError('busy')
        handle=None;rid=rid or uuid4().hex
        try:
            request=BrainRequest(RequestMetadata(rid,sid,self.project,'local_operator',uuid4().hex),text,
                                 deadline or monotonic()+120,ModelSelection('legacy'),ContextLimits(1024,128),source=source,
                                 cancellation=CancellationToken(cancelled if cancelled is not None else Event()))
            consent=ConsentHandoff(request,self.clock)
            with self.lock:
                self._reap_jobs()
                if len(self.jobs)>=18:raise ContractError('queue_overload')
                self.jobs[rid]=[owner,operation,consent,None]
            try:handle=self.runtime.submit(request)
            except BaseException:
                with self.lock:self.jobs.pop(rid,None)
                raise
            with self.lock:
                if rid in self.jobs:self.jobs[rid][3]=handle
            owner._execution_handle=handle
            while True:
                try:
                    outcome=handle.result(min(.05,max(.001,request.deadline-monotonic())))
                    break
                except TimeoutError:
                    consent.service()
                    if monotonic()>=request.deadline:
                        handle.cancel()
                        raise ContractError('worker_unresponsive') from None
            if outcome.response.error:raise ContractError(outcome.response.error.code)
            return outcome.response.text
        except BaseException:
            if handle is not None:handle.cancel()
            elif cancelled is not None:cancelled.set()
            raise
        finally:
            if handle is not None and handle.done:
                with self.lock:self.jobs.pop(rid,None)
            slot.release()
    def shutdown(self,timeout=.25):
        report=self.runtime.shutdown(timeout)
        with self.lock:self._reap_jobs()
        return report

_boundary=None
_boundary_lock=Lock()
_entries=BoundedSemaphore(18)
_handoffs={}
_handoff_lock=Lock()
_closing=False
def boundary():
    global _boundary
    with _boundary_lock:
        if _closing:raise ContractError('shutdown')
        if _boundary is None:
            _boundary=LegacyBoundary()
            if _closing:
                _boundary.shutdown(.25)
                raise ContractError('shutdown')
            atexit.register(shutdown)
        return _boundary

def bounded_call(owner,operation,text,source='text',cancelled=None):
    if cancelled is not None and not isinstance(cancelled,Event):raise ContractError('invalid_cancellation_token')
    with _handoff_lock:
        owner_slot=getattr(owner,'_execution_entry_slot',None)
        if owner_slot is None:
            owner_slot=Lock();owner._execution_entry_slot=owner_slot
    if not owner_slot.acquire(blocking=False):raise ContractError('busy')
    if not _entries.acquire(blocking=False):
        owner_slot.release();raise ContractError('queue_overload')
    rid=uuid4().hex;token=cancelled if cancelled is not None else Event();deadline=monotonic()+120
    owner._pending_cancel=token
    try:
        with _handoff_lock:
            if _closing:raise ContractError('shutdown')
            _handoffs[rid]=token
        if token.is_set():raise ContractError('cancelled')
        return boundary().invoke(owner,operation,text,source,token,deadline,rid)
    finally:
        with _handoff_lock:_handoffs.pop(rid,None)
        _entries.release()
        owner_slot.release()

def shutdown(timeout=.25):
    global _closing
    from .contracts.lifecycle_runtime import ShutdownReport
    with _handoff_lock:
        _closing=True
        pending=tuple(_handoffs)
        for token in _handoffs.values():token.set()
    if _boundary is None:return ShutdownReport(pending,('legacy_startup_caller',) if pending else ())
    report=_boundary.shutdown(timeout)
    with _handoff_lock:remaining=tuple(_handoffs)
    if remaining:
        return ShutdownReport(tuple(sorted(set(report.unsettled_requests)|set(remaining))),report.live_threads)
    return report

class _StartupOwner:
    pass

def build_legacy(factory,source):
    """Preserve the factory return type while owning potentially blocking init."""
    result=[]
    def initialize():
        result.append(factory())
        return 'initialized'
    bounded_call(_StartupOwner(),initialize,'Initialize legacy interface.',source)
    return result[0]
