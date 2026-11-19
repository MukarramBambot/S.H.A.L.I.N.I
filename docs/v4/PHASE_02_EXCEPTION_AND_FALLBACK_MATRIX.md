# Exception and fallback policy

Reuse ContractError/ErrorInfo and request metadata/history rather than inventing another wire error ABI. New failure_policy.py adds typed FailurePolicy(code,severity,retryable,cleanup,message) and FallbackOutcome(result,used_fallback,attempts). Internal diagnostic context remains bounded request/project/session/trace/state in the existing lifecycle journal, never full prompt/provider exception text.

| Category / existing lowercase code | Severity | Retry / cleanup / public policy |
|---|---|---|
| REQUEST_CANCELLED / cancelled; REQUEST_TIMEOUT / deadline_exceeded | warning | no retry, propagate token, settle known/uncertain effects |
| WORKER_START_FAILED / worker_startup_failed | error | construction fails, join already-started owned lanes |
| WORKER_CRASHED / backend_failure | error | sanitized delegate failure, release capacity; no new process-crash claim |
| WORKER_UNRESPONSIVE / unsettled owner report | error | retain live IDs/threads, no false terminal cancellation |
| IPC_FAILURE | future only | no new runtime IPC, not reported as tested |
| SIDE_EFFECT_UNCERTAIN / commit_outcome_unknown, execution_journal_failure, journal_failure | critical | pin evidence, never replay or try another mutation |
| AUTHORIZATION_REQUIRED / authorization_required; PERMISSION_DENIED / approval_denied/expired/used/mismatch | error | no retry or fallback; fresh scoped consent only for an explicit new operation |
| IDEMPOTENCY_CONFLICT / duplicate_request, operation_mismatch, identity_mismatch | error | inspect outcome/correct request; never remint on automatic retry |
| IDEMPOTENCY_EXPIRED / identity_expired_or_future, identity_clock_rollback | error | fail closed; never renew old identity |
| LEDGER_CAPACITY_EXCEEDED / claim_capacity, tombstone_capacity, request_capacity | error | preserve records; reject admission, no in-memory ledger |
| LEDGER_STORAGE_FAILURE / memory_database_failure, ledger_storage_failure, ledger_integrity | error | preserve/inspect DB; no unsafe fallback; busy50ms is not a disk wall-time guarantee |
| SHUTDOWN_INCOMPLETE / shutdown_incomplete | warning | close admission, retain unsettled ownership and inspect after return |
| Rollout / rollout_approval_required, rollout_source_changed, backup_changed, invalid_rollout_config | error | do not migrate; validate plan or request operator review |
| Offline read temporary / backend_unavailable, read_transport_failure | warning | eligibility ONLY for explicit two-read wrapper below; not universal retry permission |

## Narrow implemented fallback

ReadOnlyFallback implements ToolExecutor and optionally wraps two existing trusted executors. It accepts only argument-free get_time/get_system_info. Enabled defaults false. Primary executes once. Only two explicitly classified temporary codes may select the explicitly configured fallback, once, sequentially, after cancellation/deadline checks. Unknown/verified outcomes, denial and cancellation never fall back. No second retry, new thread, grant or external model selection. Fallback success/failure and its attempt count are available through run(); execute() integrates with the existing coordinator, whose final outcome is durably recorded. This is not a new general tool registry.

Tests verify primary/fallback success/failure, disabled/default deny of mutation, denial/cancel/unknown refusal, deadline exhaustion before a second call and durable coordinator integration. All mutation entry points continue to use the original registry/native permission gate. No equivalent safe fallback exists for authoritative SQLite identity storage, trusted approval, unknown native write or unsafe shell operations; fail closed. A provider timeout is not evidence that a side effect did not occur.

No new circuit breaker: existing ModelRouter already owns bounded cooldown bookkeeping and there is no measured closure workload justifying a duplicate breaker. No mutating probe is introduced. Zero automatic mutation retries; at most2 attempts only for the two explicitly safe reads. No dependency added.
