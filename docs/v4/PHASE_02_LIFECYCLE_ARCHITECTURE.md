# Phase02 lifecycle architecture

## Inspection and reuse

Existing `brain/application.py`, Brain Core, task state, phase01 adapters, SQLite store and strict writer remain owners of their existing functionality. Terminal, Dashboard, HUD and Overlay entry points are unchanged. Their production legacy/unified selection is unchanged (unified remains opt-in). Existing CoreHost serialization and fine-grained TaskRun journal are preserved. Legacy orchestration/provider futures have cooperative cancellation and can block beyond a caller deadline. T1 checks cancellation between compute work and Qwen has managed process cancellation; neither is replaced here.

New `brain/contracts/lifecycle.py` defines the state machine, validated events, limits and durable claims. `lifecycle_runtime.py` supplies opt-in RequestCoordinator, ProjectServices and RequestHandle. It wraps existing BrainCore/ModelBackend/MemoryStore/ToolExecutor protocols rather than creating a second model, memory service or tool authority. The coordinator borrows those services: callers close CoreHost/model owners only after requests settle.

## State and scheduling

RECEIVED -> VALIDATED -> CONTEXT_READY, then GENERATING (model route), EXECUTING (Core/tools), or VERIFYING/COMPLETED. GENERATING can enter AWAITING_CONSENT, EXECUTING or VERIFYING. AWAITING_CONSENT -> EXECUTING; EXECUTING -> AWAITING_CONSENT/VERIFYING; VERIFYING -> another consent/execution or COMPLETED. Every nonterminal state can enter CANCELLED/FAILED. Terminal and repeated transitions are rejected under an RLock. Bounded metadata-only history records actual transitions.

Fixed workers plus one watchdog own execution. Eligible FIFO scheduling reserves model/tool capacity atomically before dispatch, serializes each (project,user,session), and lets unrelated eligible sessions progress. Workers never wait holding a capacity semaphore. Blocking result/stream/shutdown calls from owned worker/watchdog threads are rejected to avoid nested waits. Caller cancellation invokes delegate cancellation outside coordinator/handle locks.

Defaults: active2, pending16, model1, tools1, steps4, duration120 seconds, buffer64 events, context1024 tokens, retained128 requests, history32 records, output32768 characters. Tool-plan payload is bounded to65536 UTF-8 bytes, at most two arguments per step. Core reserves both model/tool capacity conservatively. Context preparation in the model route uses the existing scoped MemoryStore with bounded records. Core-route context preparation remains delegated; it does not fabricate model-stage observations inside opaque adapters.

## Durable ownership and recovery

SQLiteRequestClaims adds a metadata-only table to the supplied existing BrainSQLiteStore, using BEGIN IMMEDIATE for globally unique request IDs and terminal updates. No prompts or tool payloads are persisted in the claim table. Scoped inspection requires project/user. An unfinished row is inspect-only after restart: never automatic retry, tool replay or approval recovery. Terminal tombstones also block replay. Default lifetime table capacity128 refuses new admission instead of deleting duplicate protection; operators must plan reviewed archival/new namespaces before long-running deployment. This is deliberately an opt-in bounded prototype, not an indefinitely available production queue.

A terminal journal failure produces a sanitized FAILED result, preserves known committed facts and leaves the claim inspect-only. Journal ownership is independent of the original TaskRun journal. No hard RSS reservation or OS sandbox is added. Limits bound counts and payloads, not all memory used by borrowed delegates.


Baseline: `c5389046159d24b7fa85ccdbbd3dab58116420d5`, branch `codex/v4-phase00-audit`, 2026-11-19. Phase01 covered fingerprint matched `v2:sha256:aa9870b9dad51047c218a2636347e1777558ba929bc124d0d8adcfe951b9fc6b` before updating tracking. Phase00.5 authorization acceptance remains applicable; Phase00.6 is PASS only for its minimal Windows CPU profile. No new dependency, model download, training, native inference, production routing change or Phase03 work.


## Completion addendum (2026-11-19)

Historical evidence above preserved. Current implementation/acceptance is documented in [final acceptance](PHASE_02_FINAL_ACCEPTANCE.md):223pass/1skip/6deselected,45subtests;0failed. Bounded interrupt lane, atomic terminal settlement,50ms claim lock waits, validated incoming stream order and startup cleanup added. Four default owned threads. Overall PARTIAL; no universal hard interruption, Phase03 not started. Original JSON remains unchanged; completion evidence stored separately.


## Master Phase02 replay follow-up (2026-11-19)

Historical results above retained. The single SQLiteRequestClaims implementation now lives in request_claims.py and remains re-exported by lifecycle.py. Opt-in finite signed admission identities, scoped fingerprints/outcomes, atomic migration and replay-safe terminal cleanup are verified in [master acceptance](PHASE_02_MASTER_ACCEPTANCE.md) and [protocol](PHASE_02_REPLAY_PROTOCOL.md).261pass/1skip/6deselected,45subtests;38new replay cases. Default legacy identities remain pinned. Supported cancellation containment unchanged; V4-007 and overall02 remain PARTIAL. No03 implementation or production rollout. Schema migration was exercised only in disposable QA stores; no production database migration executed here.
