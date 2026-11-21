"""Bounded opt-in fallback only for two reviewed offline read contracts."""
from dataclasses import dataclass
from .api import BrainRequest, Clock, ContractError, ErrorInfo, ToolCall, ToolExecutor, ToolResult

@dataclass(frozen=True)
class FailurePolicy:
    code: str
    severity: str
    retryable: bool
    cleanup: str
    message: str='Operation did not complete; inspect its structured outcome.'


def failure_policy(code: str) -> FailurePolicy:
    if code.startswith('memory_') and code!='memory_database_failure':
        return FailurePolicy(code,'critical' if code in ('memory_write_uncertain','memory_storage_corrupt') else 'error',
                             False,'preserve scope and durable evidence; reconcile uncertainty, never blindly replay')
    if code in ('backend_initialization_failed','model_artifact_missing','model_artifact_invalid','model_load_failed',
                'backend_crashed','stream_interrupted','backend_shutdown_incomplete','generation_timeout'):
        return FailurePolicy(code,'error',False,'retain unsettled owner or verify cleanup; no model substitution')
    if code in ('backend_not_found','backend_not_allowed','backend_protocol_mismatch','unsupported_capability',
                'invalid_generation_request','context_limit_exceeded','model_admission_required'):
        return FailurePolicy(code,'warning',False,'reject before inference; correct trusted configuration/request')
    if code in ('commit_outcome_unknown','execution_journal_failure','journal_failure'):
        return FailurePolicy(code,'critical',False,'retain evidence; reconcile; never replay')
    if code in ('claim_capacity','tombstone_capacity','memory_database_failure','ledger_integrity',
                'storage_busy','storage_corrupt'):
        return FailurePolicy(code,'error',False,'preserve durable records; reject mutation')
    if code in ('cancelled','deadline_exceeded','shutdown_incomplete','cancellation_failed',
                'worker_unresponsive','worker_cleanup_failed'):
        return FailurePolicy(code,'warning',False,'request stop; settle or retain owned worker')
    if code in ('worker_start_failed','worker_crashed','ipc_failure','worker_capacity',
                'worker_platform_unsupported'):
        return FailurePolicy(code,'error',False,'reap disposable job or retain owner; no automatic retry')
    if code in ('backend_unavailable','read_transport_failure'):
        return FailurePolicy(code,'warning',True,'explicit offline read fallback only')
    return FailurePolicy(code,'error',False,'no replay; inspect sanitized diagnostic code')

@dataclass(frozen=True)
class FallbackOutcome:
    result: ToolResult
    used_fallback: bool
    attempts: int

class ReadOnlyFallback:
    def __init__(self,primary: ToolExecutor,fallback: ToolExecutor,clock: Clock,*,enabled: bool=False):
        if type(enabled) is not bool:raise ContractError('invalid_fallback_policy')
        self.primary,self.fallback,self.clock,self.enabled=primary,fallback,clock,enabled

    def execute(self,call: ToolCall,request: BrainRequest) -> ToolResult:
        return self.run(call,request).result

    def run(self,call: ToolCall,request: BrainRequest) -> FallbackOutcome:
        if type(call) is not ToolCall or call.name not in ('get_time','get_system_info') or call.arguments:
            raise ContractError('tool_not_authorized')
        request.remaining(self.clock)
        result=self._execute(self.primary,call,request)
        request.remaining(self.clock)
        if (not self.enabled or result.error is None or result.status in ('unknown','verified')
                or not failure_policy(result.error.code).retryable):
            return FallbackOutcome(result,False,1)
        request.remaining(self.clock)
        result=self._execute(self.fallback,call,request)
        request.remaining(self.clock)
        return FallbackOutcome(result,True,2)

    @staticmethod
    def _execute(service,call,request):
        try:
            result=service.execute(call,request)
            if type(result) is not ToolResult:raise ContractError('invalid_tool_result')
            return result
        except Exception as exc:
            code=exc.code if isinstance(exc,ContractError) else 'tool_execution_failed'
            return ToolResult('rejected',error=ErrorInfo(code))
