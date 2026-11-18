# Phase01 API contracts

Public API: `brain.contracts`; adapters: `brain.contracts.adapters`. Version `shalini.brain/1` is the first V4 contract ABI, distinct from the project release number. Existing brain.request.BrainRequest and native GenerationResult/InferenceBackend stay unchanged. Breaking changes require a new contract version; unknown envelope versions fail before delegation.

## Data envelopes

| Type | Contract |
|---|---|
| RequestMetadata | Explicit request_id/session_id/project_id/user_id/trace_id; nonblank strings <=128 chars, no control characters. Recommend fresh UUIDs for request/trace IDs. Caller owns uniqueness. These are correlation/claimed-principal fields, not grants. |
| ModelSelection | tools/t1/qwen/auto/legacy, explicit shalini_only bool. SHALINI-only disallows qwen/auto/legacy at construction. |
| ContextLimits | Positive integer output<context<=1,000,000; budgets/configs impose their smaller limits. bool is not accepted as an integer limit. |
| CancellationToken | Shared threading.Event, cancel() idempotently sets it; cancelled property reads it. Use adapter.cancel(request) for active native interruption. No reset operation in this contract. |
| BrainRequest | Metadata, bounded nonempty content<=4096, finite absolute monotonic deadline, selection, limits, token, source=text/voice, optional project_root and version. No confirmation callback/grant field from model content. |
| BrainResponse | Same metadata, status, text, independent verification, requested/actual backend, execution mode, structured error, explicit fallback flag/reason and model ID/version. Completed responses have no error; non-completed responses require one. |
| ErrorInfo | Stable identifier code, bounded generic message, retryable=False by default. Unknown commit cannot be marked retryable. Native category aliases are normalized; exception messages/paths are not copied into generic errors. |
| ToolCall | Name plus an immutable snapshot of string arguments. v1 supports argument-free time/system queries or strict path/content proposal. Extra write keys remain invalid under the original schema. |
| ToolResult | Structured status/text/error from the gate. A verified status reports actual native gate success, not a model's assertion. No approval token is returned. |
| StreamEvent | Same metadata/version, nonnegative sequence, kind, optional text and terminal response. Terminal metadata must match and outcome kind agree. No callback or grant in any event. |

Deadline clocks are process-local monotonic domains, not wall-clock timestamps. All components composed for a request must use the same clock. remaining() rejects cancellation, expiration and budgets beyond300seconds. Conversion to V3 uses the remaining duration and a fresh real V3 issued_at; native delegates retain their own existing clocks. FakeClock controls the wrapper, not TensorFlow/native transaction internals. External transports must convert duration at ingress; raw monotonic numbers are not portable between hosts.

## Protocols and implementations

| Protocol | Methods / adapter |
|---|---|
| BrainCore | submit(request)->BrainResponse; stream(request)->Iterator[StreamEvent]; cancel(request); close(). UnifiedCoreAdapter/LegacyCoreAdapter. |
| ModelBackend | generate(request,messages)->BrainResponse; stream(request,messages)->Iterator[StreamEvent]; cancel(request). ExistingModelAdapter over already-selected native InferenceBackend. |
| MemoryStore | get(project_id,memory_id), search(project_id,query,limit), put(MemoryRecord). SQLiteMemoryAdapter reuses existing record schema and bound manager; wrong project rejected before access. put is trusted service persistence, not a model tool. |
| ToolExecutor | execute(call,request)->ToolResult. RegistryToolAdapter exposes only explicitly reviewed read tools and protected writer. |
| PermissionService | authorize_and_execute(call,request)->ToolResult. StrictPermissionAdapter binds project/root/caller/request/cancel/deadline and delegates existing consent/commit gate. Unsupported mutation denied. |
| ResourceBudget | context_tokens property; check(request). ExistingBudget verifies deadline/output/context limits then calls original governor. Loading/lease ownership stays with original runtime. |
| Clock | now()->monotonic float; MonotonicClock or deterministic FakeClock. |

Example in-process composition uses an existing host and its same-profile budget, not a new global service:

```python
from brain.contracts import BrainRequest, ContextLimits, ModelSelection, RequestMetadata
from brain.contracts.adapters import ExistingBudget, MonotonicClock, UnifiedCoreAdapter

# existing_core and existing_host are owned/configured by the trusted application.
clock = MonotonicClock()
adapter = UnifiedCoreAdapter(existing_host, clock, ExistingBudget(existing_core.budget, clock))
request = BrainRequest(
    RequestMetadata(request_id, session_id, project_id, user_id, trace_id),
    "calculate 6 * 7", clock.now() + 30, ModelSelection("tools", shalini_only=True),
    ContextLimits(1024, 128),
)
response = adapter.submit(request)
```

The example deliberately supplies no mutation authority. Trusted UI composition may supply its reviewed consent handler separately; never create a callback from LLM text. Actual tests use disposable SQLite roots and bounded fixtures. Source/configuration selection remains explicit.

## Streams, errors and cancellation

Sequences start at0 with started. Native model iterators emit text_delta events, then exactly one terminal completed/failed/cancelled/deadline_exceeded event. Completed model terminal responses do not rebuffer all deltas or invent token metrics; the consumer owns aggregation. Core/legacy wrappers produce started then a terminal whole response. Blocked/incomplete response statuses use failed terminal kind while retaining detailed response status/verification.

Pull iteration gives consumer backpressure. An active stream holds its adapter admission slot until completion/close. Consumer must exhaust or close it. Early close cancels that request and closes the underlying iterator; no event can be delivered to an already-closed consumer. Cleanup errors on explicit close can raise redacted ContractError(stream_cleanup_failed); normal stream failures use terminal structured errors. There is no automatic producer thread or retry.

Common codes: cancelled, deadline_exceeded, busy, closed, resource_limit, context_limit, backend_mismatch, backend_unavailable, model_policy_denied, project_mismatch, request_mismatch, authorization_required, tool_not_authorized, execution_failed. Original strict categories such as approval_denied/expired/used/mismatch, unsafe_target, scope_changed, access_denied, disk_full and commit_outcome_unknown remain meaningful. Non-retryable errors do not prove no side effect; inspect verification/history for uncertain writes.

Native generate/stream validate selection and suppress mismatched/simulated/fallback output. Explicit auto retains fallback metadata through UnifiedCoreAdapter. Both neural adapters label text unverified, regardless of request phrasing or model claims. Post-commit cancellation keeps verified-effect evidence in the response while reporting cancellation; do not equate cancellation with rollback.

Thread safety is per adapter, not arbitrary shared-backend fan-out. Do not mutate host selection or share a loaded backend among independently admitted adapters concurrently. Old direct callers remain supported by the old interfaces; new contracts do not redefine their types or automatically reroute their requests. Async wrappers must explicitly propagate cancellation to the adapter; cancelling a worker Future alone cannot terminate Python threads.
