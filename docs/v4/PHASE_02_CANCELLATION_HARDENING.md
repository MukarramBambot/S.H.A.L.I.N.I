# Cancellation hardening and structured failure policy

## Implemented corrections

1. Backend cancel callbacks formerly executed synchronously on cancel/watchdog/shutdown threads. A fixed single owned lane now handles at most one callback per admitted request. Public cancel remains idempotent; direct token, overflow, deadline and disconnect still converge on the same intent.
2. Final success check and terminal publication formerly had a cancellation gap. _finish now linearizes settlement under the handle RLock, rechecks cancellation and preserves response text/verified effects. Cancellation after completed publication is a no-op. A journal failure still yields FAILED with known effects retained.
3. Claim operations set connection-local SQLite busy_timeout50ms rather than inheriting10s writer-lock waits. Admission/finish remains transactional; no retries or tombstone deletion. Physical I/O is still not a hard wall-time guarantee.
4. Incoming phase01 stream objects must be actual typed StreamEvent values with strictly increasing sequence; malformed/repeated sequence fails without replay. Existing lifecycle/stream versions and public state names stay unchanged.
5. Added checks immediately before context/model/tool boundaries; constructor startup failure closes/joins already started lanes. inspect now adds reconciliation_required for unfinished or uncertain rows. ShutdownReport adds code=None or shutdown_incomplete without removing existing fields.

Unsettled active operations retain nonterminal states until returned, separate stop intent and effect uncertainty. Terminal payload effect and output_chars remain schema-compatible partial-output metadata. Output_chars counts charged/processed output, not acknowledgement by a disconnected client. No token stream replay or automatic retry. Cancellation of a queued request still settles its durable record; this can encounter synchronous SQLite I/O. Holding the settlement lock during a journal operation can delay a concurrent cancel/inspection; the50ms busy cap bounds lock contention, not all OS I/O. Universal wall-time shutdown is not claimed.

## Error policy (existing lowercase identifier ABI retained)

All diagnostic records are bounded code/identity/state, without raw exception/provider text, secrets or prompt. User-facing text below is the documented rendering policy; existing ErrorInfo remains the carrier and retryable defaults False. No new automatic retry dispatcher.

| Meaning / current code | Severity | Retry / message / cleanup and recovery |
|---|---|---|
| INVALID_REQUEST / invalid_request, invalid_tool_plan | warning | no same-ID retry; correct request before admission; no delegate invoked |
| INVALID_STATE_TRANSITION / invalid_state_transition | error | no retry; inspect lifecycle, release owned lane |
| REQUEST_CANCELLED / cancelled, consumer_disconnected | info | no automatic retry; request stopped/settling, inspect effects |
| REQUEST_TIMEOUT / deadline_exceeded | warning | no automatic retry; deadline reached, cancel and settle |
| QUEUE_FULL / queue_overload | warning | caller may resubmit fresh ID after pressure drops, only if admission failed; no active effect |
| BACKEND_UNAVAILABLE / backend_unavailable | error | configure explicit backend; no fallback/replay |
| BACKEND_TIMEOUT / model_timeout | error | stop output, inspect settlement; no inferred model retry |
| WORKER_CRASHED / backend_failure | error | unexpected delegate failure; sanitized diagnostic, finally release; no process worker crash claim |
| WORKER_UNRESPONSIVE / unsettled report | error | operation still settling; retain ownership and inspect; do not invent terminal cancellation |
| IPC_FAILURE | error | reserved future isolation policy, not emitted by current no-IPC runtime |
| startup / worker_startup_failed | error | join started lanes, construction fails; no requests admitted |
| AUTHORIZATION_REQUIRED / authorization_required | warning | no authority; use existing trusted gate, do not retry dispatch |
| PERMISSION_DENIED / approval_denied/expired/used/mismatch, project_mismatch | warning | no grant reuse; request fresh scoped consent only after review |
| TOOL_EXECUTION_FAILED / tool_execution_failed | error | inspect any prior effects; no non-idempotent replay |
| SIDE_EFFECT_UNCERTAIN / commit_outcome_unknown | critical reconciliation | inspect target/history; retry forbidden until reconciled |
| MEMORY_DATABASE_ERROR / memory_database_failure, journal_failure | error | admission rolls back or terminal facts retained; unfinished claim inspect-only |
| RESOURCE_EXHAUSTED / resource_limit, request_capacity, claim_capacity, output_limit | warning | release/settle work; lifetime tombstones remain, no automatic pruning |
| SHUTDOWN_INCOMPLETE / shutdown_incomplete | error | stop admission, retain live IDs/threads; owner retries inspection/join after actual return |
| stream protocol / invalid_stream_order, request_mismatch | error | fail stream, close iterator, no replay |
| cancellation_failed / diagnostic | error | token remains set; callback failure recorded; no extra helper threads |

Single-use/expiry/scope approval implementations are unchanged. Deadline checks at boundaries are cooperative, so in-flight native commits/OS calls can finish after intent; known facts survive. Full legacy production route remains outside the new coordinator guarantee, and its helper isolation is not a hostile-Python sandbox.


Completion checkpoint: 2026-11-19, base `a90442a46d5c249da9c8123910e46a519e5b146b`, branch `codex/v4-phase00-audit`. Original Phase02 reports/JSON remain historical evidence; this completion series supersedes their current implementation descriptions. No Phase03 work.
