# V4-007 call-site implementation

## One scheduler, real routes

New legacy_runtime.py adapts the existing synchronous Agent/Orchestrator entry points to the existing RequestCoordinator/SQLiteRequestClaims. It is a dispatcher/composition layer, not another scheduler. Factory results retain their original classes, so legacy callers and tests keep identity/model selection. Startup itself is admitted before MemoryManager/other potentially blocking construction. Actual Agent.run and Orchestrator.handle self-enter the boundary when no scope exists; nested specialists reuse the current scope rather than recursively scheduling/waiting on workers.

An18-entry pre-admission semaphore covers lazy runtime initialization and caller handoffs. Typed request ID/session/project/user/trace,120s overall deadline and shared Event reach the real call sites. The existing coordinator bounds active2/pending16, model1/tool1, tool steps4, output32768chars/history/events/claims. Legacy core calls conservatively reserve both leases, so normally one executes at a time. A32-owner weak registry bounds live sessions. Per-owner busy locks reject overlapping conversation mutation. A timed-out operation keeps its worker/resource ownership; no replacement worker is spawned. Default legacy permanent ledger capacity128 still fails closed and needs the existing operator reconciliation/restart policy.

ConsentHandoff has one queued trusted prompt. Existing safety.confirm sends only its trusted callback/preview to the caller, which services it while waiting for the outcome. The worker waits cancellation-aware on an Event, not stdin. Actual physical input can remain blocked, but the caller remains in the bounded handoff registry and shutdown reports its request even after logical cancellation settles. No input-reader/polling thread is added. KeyboardInterrupt cancels the handle; late yes is rejected by both the shared token and original native gate. Unified direct native submission has a scope too; its foreign callback remains at most one CoreHost-owned call where no handoff is composed.

Scope propagation uses ContextVar and copied contexts in the old bounded orchestration executor. Shared per-request model and tool RLocks enforce the single-generation budget and serialize tool/consent stages across specialist threads; a shared tool counter enforces the existing coordinator limit across specialists; cancellation-aware lock acquisition avoids starting another tool after stop. Model and tool iterations, orchestration waves/planning/aggregation, provider attempts/returns, caller publication, capture and persistence all check the token/deadline. Memory capture within a request stays on that owned lane; this can add latency versus the old unowned background extraction but cannot accumulate capture threads. Best-effort capture failure is observable as sanitized last_capture_error.

Provider transport bounds are real: _post and Ollama clamp socket timeout to remaining time, validate cancellation on return, cap normal responses1MiB and HTTP error bodies64KiB, and stop retry waits on cancellation. They do not claim to abort a remote provider or a kernel call. Directory enumeration/search is now bounded and cancellation-aware between entries, without following symbolic directory links; traversal/count caps also bound reparse-point cycles. File-read visibility policy remains unchanged; search is deliberately bounded and not exhaustive beyond the limits.

CoreHost foreign cancellation and cleanup no longer hold its control lock. It sends one native cancel per active request, keeps the admission slot through request cleanup, and gives an in-progress idle unload sole cleanup ownership. Repeated close does not launch another callback. Failed native cleanup remains strongly referenced and is reported as shutdown_incomplete with a sanitized diagnostic; the global application lock is not held across foreign close. Late-settled queued registrations are reaped instead of accumulating after caller timeout. Native output, consent and memory/model policies remain authoritative; no external model or mutation fallback added.

One additive legal transition permits AWAITING_CONSENT -> VERIFYING to conclude a declined/no-effect tool proposal within an otherwise completed legacy conversational turn. It does NOT grant execution; actual mutation still requires AWAITING_CONSENT -> EXECUTING through the original native gate. All existing approval tests pass.

## Exact runtime source changes

| Path | Responsibility |
|---|---|
| brain/legacy_runtime.py | existing-coordinator adapter, startup/handoff/session ownership, accurate shutdown |
| brain/execution_scope.py | shared deadline/Event/tool lock and one-prompt handoff |
| brain/agent.py | actual legacy public entry, provider/tool fences, request-bound write context, cancel/progress |
| agents/orchestrator.py | real handle admission, bounded waves, copied scope, stage/capture fences |
| brain/application.py | startup composition, native submit scope, control-lock/cleanup ownership and close report |
| brain/contracts/adapters.py | legacy typed adapter preserves its injected clock/scope |
| brain/contracts/lifecycle.py | no-effect consent verification transition |
| brain/router.py | stop checks around original router |
| brain/providers.py | remaining socket timeout, response bound and late-result fence |
| brain/ollama_client.py | same total deadline, cancel-aware retry wait/response bound |
| memory/manager.py | request-owned capture, bounded direct capture, per-fact fence/diagnostic |
| tools/registry.py | before/after real read dispatch check; original mutation guard unchanged |
| tools/files.py | bounded list/search and cooperative traversal |
| safety.py | cancellable prompt-lock acquisition and caller-side input handoff |
| main.py | Ctrl+C and finally cancellation before shutdown |
| shalini_dashboard.py | nonblocking Ask initialization admission and closing hook |
| shalini_hud.py | nonblocking Ask admission |
| shalini_overlay.py | cancellation on quit and rejection of late widget callbacks |

Tests: execution_plugin.py (only disposable DB isolation), test_v4_execution_paths.py (29actual-entry cases), phase02_execution_benchmark.py. No package, model, inference-native code, flag/default or original test source changed. No new generic process manager, Job Object, IPC transport or arbitrary thread termination. Parent executor ownership is retained until all existing bounded children return; new process/IPC crash tests are N/A, not passed by assertion.

## Shutdown/restart contract

Close cancels handoff tokens before stopping the coordinator and rejects new calls, including late initialization. Late-initialized lanes are shut down before returning. In-flight foreign calls can remain unsettled; report IDs/threads/callers, retain durable claim/intent and do not launch replacement work. A UI can close before an unsafe-to-abort call returns; do not interpret window closure as OS process termination. Normal/released-fixture cleanup is verified; universal hard wall-time shutdown is not promised. On restart unfinished/uncertain claims require inspection and cannot replay. This is verified containment permitted by Phase02, not an invented universal abort API.

Windows Job Objects were evaluated as unnecessary for this strategy: no new disposable child is introduced, and putting shared-state Agent/permission/DB work in a killable process would not prove rollback. No parent-kills-descendants assumption is used; original Qwen process ownership/lease tests remain separate.
