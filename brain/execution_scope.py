"""Request scope for existing synchronous call sites; no scheduler/authority."""
from contextvars import ContextVar
from contextlib import contextmanager
from threading import RLock
from threading import Event
from queue import Queue,Empty
from .contracts.adapters import MonotonicClock

_request=ContextVar('shalini_execution_request',default=None)
_clock=ContextVar('shalini_execution_clock',default=None)
_tools=ContextVar('shalini_execution_tools',default=None)
_models=ContextVar('shalini_execution_models',default=None)
_tool_budget=ContextVar('shalini_execution_tool_budget',default=None)
_consent=ContextVar('shalini_execution_consent',default=None)

def consent_handoff():return _consent.get()

class ConsentHandoff:
    """One trusted prompt; physical input stays on the calling interface thread."""
    def __init__(self,request,clock):
        self.request,self.clock=request,clock
        self.pending=Queue(maxsize=1)
    def ask(self,function,args):
        ready=Event();answer=[False]
        self.pending.put_nowait((function,args,ready,answer))
        while not ready.wait(.05):self.request.remaining(self.clock)
        self.request.remaining(self.clock)
        return answer[0]
    def service(self):
        try:function,args,ready,answer=self.pending.get_nowait()
        except Empty:return
        try:
            with execution_scope(self.request,self.clock):answer[0]=function(*args)
        finally:ready.set()

def current():return _request.get()

def check():
    request=current()
    if request is not None:request.remaining(_clock.get() or MonotonicClock())

def timeout(configured):
    request=current()
    return min(configured,request.remaining(_clock.get() or MonotonicClock())) if request is not None else configured

@contextmanager
def execution_scope(request,clock=None,consent=None,tool_limit=4):
    token=_request.set(request)
    timer=_clock.set(clock);tools=_tools.set(RLock())
    models=_models.set(RLock())
    budget=_tool_budget.set({'used':0,'limit':tool_limit})
    prompt=_consent.set(consent)
    try:
        check();yield;check()
    finally:
        _tool_budget.reset(budget);_consent.reset(prompt);_models.reset(models);_tools.reset(tools);_clock.reset(timer);_request.reset(token)

@contextmanager
def model_boundary():
    lock=_models.get()
    if lock is None:
        check();yield;return
    while not lock.acquire(timeout=.05):check()
    try:
        check();yield;check()
    finally:lock.release()

@contextmanager
def tool_boundary():
    lock=_tools.get()
    if lock is None:
        check();yield;return
    while not lock.acquire(timeout=.05):check()
    try:
        check()
        budget=_tool_budget.get()
        if budget is not None:
            if budget['used']>=budget['limit']:
                from .contracts import ContractError
                raise ContractError('tool_step_limit')
            budget['used']+=1
        yield
    finally:lock.release()
