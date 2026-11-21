"""Owned model service for the EXISTING coordinator's model route; opt-in only."""
from dataclasses import replace
from threading import Lock
from time import monotonic

from brain.contracts import BrainResponse, ContractError, ErrorInfo, StreamEvent
from brain.contracts.adapters import MonotonicClock
from brain.contracts.model_backend import (BackendHealth, HealthState, GenerationParameters,
                                         GenerationRequest, GenerationChunk, require_admission,check_model_context,t1_prompt_tokens)
from brain.resources.budget import ResourceBudget, BudgetExceededError, ModelBusyError
from brain.resources.profiles import get_profile
from .registry import BackendConfig, t1_registry


class BackendManager:
    def __init__(self, config, *, registry=None, governor=None, clock=None):
        if type(config) is not BackendConfig:raise ContractError('invalid_backend_config')
        self.config = config; self.registry = registry or t1_registry()
        self.registration = self.registry.resolve(config.backend_id)
        self.clock = clock or MonotonicClock()
        self.governor = governor or ResourceBudget(get_profile('LOW-END'))
        self._slot, self._lock = Lock(), Lock()
        self._active = None; self._adapter = None; self._closed = False; self._interrupting = 0
        self._cancel_sent = False; self._lease = False; self._health = BackendHealth()
        self._phase_deadline = None
        self._cleanup_started = None
        self._cleaning = False
        self._iterator_unsettled = None
        self._diagnostic_chain = ()

    def diagnostics(self):
        """Bounded causal categories only; never retain raw prompts/paths/exceptions."""
        with self._lock:return self._diagnostic_chain

    def health(self):
        with self._lock:
            if (self._cleanup_started is not None and monotonic()-self._cleanup_started > self.config.cleanup_seconds):
                return replace(self._health,state=HealthState.UNSETTLED,last_error='backend_shutdown_incomplete')
            return self._health

    def _state(self, state, **kwargs):
        with self._lock: self._health = replace(self._health,state=state,**kwargs)

    def _check(self, request):
        request.remaining(self.clock)
        check_model_context()
        if self._phase_deadline is not None and monotonic() >= self._phase_deadline:
            raise ContractError('generation_timeout')
        try:
            stats = self.governor.monitor.snapshot()
            if not stats.get('available'): raise ContractError('resource_limit')
            self.governor.check_memory()
        except Exception as exc:
            with self._lock:self._health=replace(self._health,resources_available=False)
            raise ContractError('resource_limit') from exc
        with self._lock:self._health=replace(self._health,resources_available=True)

    def _validate(self, request, messages):
        require_admission(request)
        self.registry.resolve(self.config.backend_id,selection=request.selection)
        caps, cfg = self.registration.capabilities, self.config
        if (cfg.context_tokens > caps.context_tokens or cfg.max_output_tokens > caps.output_tokens
                or cfg.streaming and not caps.native_streaming): raise ContractError('unsupported_capability')
        if request.limits.context_tokens > cfg.context_tokens or request.limits.output_tokens > cfg.max_output_tokens:
            raise ContractError('context_limit_exceeded')
        profile = self.governor.profile
        if (cfg.context_tokens > profile.context_tokens or cfg.max_output_tokens > profile.max_generation_tokens
                or cfg.threads > profile.cpu_threads or profile.enable_gpu): raise ContractError('resource_limit')
        if (type(messages) is not list or not messages or any(type(m) is not dict or set(m) != {'role','content'} for m in messages)):
            raise ContractError('invalid_generation_request')
        generation = GenerationRequest(request.metadata,tuple((m['role'],m['content']) for m in messages),
                                       GenerationParameters(request.limits.output_tokens,cfg.temperature,cfg.seed),
                                       request.limits.context_tokens,cfg.streaming)
        # T1 UTF-8 tokenizer reserves BOS plus literal newline message separators.
        if self.registration.identity.family == 't1':
            count = t1_prompt_tokens(generation.messages)
            if count+generation.parameters.output_tokens > generation.context_tokens:
                raise ContractError('context_limit_exceeded')
        self._check(request)
        return generation

    def _load(self, request):
        self._phase_deadline = monotonic()+min(self.config.load_seconds,request.remaining(self.clock))
        self._state(HealthState.INITIALIZING,inference_verified=False)
        try:
            self.governor.reserve_model(self,self.registration.identity.family,None)
            self._lease = True
            self._adapter = self.registration.factory(self.config,self.clock)
            self._adapter.load(request,lambda:self._check(request))
            self._check(request)
            self._state(HealthState.READY,artifact_validated=True,loaded=True,last_error=None,diagnostic_category=None)
        except (BudgetExceededError, ModelBusyError) as exc: raise ContractError('resource_limit') from exc
        except ContractError: raise
        except Exception as exc: raise ContractError('backend_initialization_failed') from exc

    def _cleanup(self, *, recover=False):
        with self._lock:
            if self._interrupting or self._iterator_unsettled is not None and not recover:
                self._health=replace(self._health,state=HealthState.UNSETTLED,last_error='backend_shutdown_incomplete')
                return False
            self._cleaning=True;self._cleanup_started=monotonic()
            self._health=replace(self._health,state=HealthState.STOPPING)
        try:
            if self._iterator_unsettled is not None:
                self._iterator_unsettled.close();self._iterator_unsettled=None
            if self._adapter is not None: self._adapter.close()
            if monotonic()-self._cleanup_started > self.config.cleanup_seconds:
                raise ContractError('backend_shutdown_incomplete')
            self._adapter = None
            if self._lease: self.governor.release_model(self);self._lease = False
            self._state(HealthState.STOPPED,loaded=False)
            return True
        except Exception as exc:
            self._state(HealthState.UNSETTLED,last_error='backend_shutdown_incomplete',diagnostic_category=type(exc).__name__)
            return False
        finally:
            with self._lock:self._cleanup_started=None;self._cleaning=False

    def stream(self, request, messages):
        # Admission is checked before any event/provider call, not merely a matching request ID.
        require_admission(request)
        sequence=0; acquired=False; failed=False; iterator=None; text=''
        try:
            generation = self._validate(request,messages)
            if not self._slot.acquire(blocking=False): raise ContractError('busy')
            acquired=True
            with self._lock:
                if self._closed: raise ContractError('backend_unavailable')
                if self._interrupting or self._health.state == HealthState.UNSETTLED:
                    raise ContractError('backend_shutdown_incomplete')
                self._active=request;self._cancel_sent=False
            yield StreamEvent(request.metadata,sequence,'started');sequence+=1
            if self._adapter is None: self._load(request)
            self._phase_deadline=monotonic()+min(self.config.generation_seconds,request.remaining(self.clock))
            self._state(HealthState.BUSY)
            iterator=self._adapter.stream(generation,request,lambda:self._check(request))
            expected=0
            for chunk in iterator:
                self._check(request)
                if (type(chunk) is not GenerationChunk or chunk.sequence!=expected
                        or chunk.buffered == generation.streaming
                        or not generation.streaming and expected != 0
                        or len(text)+len(chunk.text)>generation.parameters.output_tokens):
                    raise ContractError('stream_interrupted')
                expected+=1;text+=chunk.text
                yield StreamEvent(request.metadata,sequence,'text_delta',text=chunk.text);sequence+=1
            self._check(request)
            self._state(HealthState.READY,inference_verified=True)
            response=BrainResponse(request.metadata,'completed',text,'unverified',request.selection.backend,
                                   self.config.backend_id,'RESEARCH_TRANSFORMER' if self.registration.identity.shalini else 'GGUF_NEURAL',
                                   model_id=self.registration.identity.backend_id,model_version=self.config.manifest_sha256[:12])
        except GeneratorExit:
            failed=True;request.cancellation.cancel()
            raise
        except Exception as exc:
            failed=True
            chain=[];cause=exc
            while cause is not None and len(chain)<4:
                name=type(cause).__name__
                chain.append(name if name.isidentifier() and len(name)<=128 else 'BackendError')
                cause=cause.__cause__
            with self._lock:self._diagnostic_chain=tuple(chain)
            try:self._check(request)
            except ContractError as stopped:exc=stopped
            code=exc.code if isinstance(exc,ContractError) else 'backend_crashed'
            if acquired:
                self._state(HealthState.FAILED,last_error=code,diagnostic_category=type(exc).__name__)
            response=BrainResponse(request.metadata,code if code in ('cancelled','deadline_exceeded') else 'failed',
                                   error=ErrorInfo(code),requested_backend=request.selection.backend)
        except BaseException:
            failed=True
            raise
        finally:
            if acquired:
                try:
                    if iterator is not None and hasattr(iterator,'close'):iterator.close()
                except Exception as exc:
                    failed=True
                    self._iterator_unsettled=iterator
                    self._state(HealthState.UNSETTLED,last_error='backend_shutdown_incomplete',diagnostic_category=type(exc).__name__)
                    response=BrainResponse(request.metadata,'failed',error=ErrorInfo('backend_shutdown_incomplete'))
                finally:
                    if failed or self._closed:
                        if not self._cleanup():
                            response=BrainResponse(request.metadata,'failed',error=ErrorInfo('backend_shutdown_incomplete'))
                    self._phase_deadline=None
                    with self._lock:self._active=None
                    self._slot.release()
        kind=response.status if response.status in ('completed','cancelled','deadline_exceeded') else 'failed'
        yield StreamEvent(request.metadata,sequence,kind,response=response)

    def generate(self, request, messages):
        for event in self.stream(request,messages):
            if event.response is not None:return event.response
        raise ContractError('stream_interrupted')

    def cancel(self, request):
        request.cancellation.cancel()
        with self._lock:
            if self._active is not request or self._cancel_sent or self._cleaning:return
            self._cancel_sent=True;adapter=self._adapter
            self._interrupting+=1
        try:
            if adapter is not None:adapter.cancel()
        finally:
            with self._lock:self._interrupting-=1

    def close(self):
        with self._lock:self._closed=True;active=self._active
        if active is not None: active.cancellation.cancel()
        if not self._slot.acquire(blocking=False):
            self._state(HealthState.UNSETTLED,last_error='backend_shutdown_incomplete');return self.health()
        try:self._cleanup(recover=True);return self.health()
        finally:self._slot.release()


def backend_runtime(config, claims, project_id, *, registry=None, governor=None, clock=None):
    """Explicit opt-in composition; existing application factory/defaults unchanged."""
    from brain.contracts.lifecycle import LifecycleLimits
    from brain.contracts.lifecycle_runtime import RequestCoordinator, ProjectServices
    manager=BackendManager(config,registry=registry,governor=governor,clock=clock)
    runtime=RequestCoordinator({project_id:ProjectServices(model=manager)},claims,manager.clock,
        LifecycleLimits(active_requests=1,pending_requests=config.pending_requests,model_generations=1,
                        buffered_events=config.buffered_events,context_tokens=config.context_tokens))
    return runtime,manager
