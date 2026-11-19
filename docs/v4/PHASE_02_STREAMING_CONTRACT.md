# Phase02 streaming contract

LifecycleEvent schema `shalini.lifecycle/1` contains typed request/session/project/user/trace metadata, request_id accessor, strictly increasing per-request sequence, timestamp, EventType and immutable validated payload. Only exact allowed keys/types are accepted; strings are bounded to4096 characters. Stable metadata is checked on incoming phase01 events.

| Event | Payload |
|---|---|
| REQUEST_STARTED | route |
| CONTEXT_READY | records, delegated |
| GENERATION_STARTED | backend |
| TOKEN | text |
| TOOL_PROPOSED, AUTHORIZATION_REQUIRED, TOOL_STARTED | tool, step |
| TOOL_COMPLETED | status, step |
| VERIFICATION_STARTED | step |
| REQUEST_COMPLETED | effect, output_chars |
| REQUEST_CANCELLED, REQUEST_FAILED | effect, output_chars, code |

One RequestHandle.events consumer is permitted. `stream_tokens=True` explicitly opts into token queuing; ordinary result users do not need to drain tokens. Event queue reserves one terminal slot. Slow-consumer overflow requests cancellation instead of blocking trusted consent or allocating without bound. Closing/disconnecting a stream requests cancellation; queued earlier events remain attributable to their original request. Partial output and completed-effect facts are preserved independently. Exactly one terminal event is emitted after settlement, never merely because a stop was requested.

Model route reports real model start and token chunks. Core route reports delegated context/execution and native strict-write stages; it does not claim visibility into every opaque Core planning/model transition. No model text becomes a ToolCall in the model route. Metadata/history/claims contain no private prompt; TOKEN is explicit user-visible output. Exception diagnostics use sanitized codes instead of raw provider/path/SQL text.


Baseline: `c5389046159d24b7fa85ccdbbd3dab58116420d5`, branch `codex/v4-phase00-audit`, 2026-11-19. Phase01 covered fingerprint matched `v2:sha256:aa9870b9dad51047c218a2636347e1777558ba929bc124d0d8adcfe951b9fc6b` before updating tracking. Phase00.5 authorization acceptance remains applicable; Phase00.6 is PASS only for its minimal Windows CPU profile. No new dependency, model download, training, native inference, production routing change or Phase03 work.


## Completion addendum (2026-11-19)

Historical evidence above preserved. Current implementation/acceptance is documented in [final acceptance](PHASE_02_FINAL_ACCEPTANCE.md):223pass/1skip/6deselected,45subtests;0failed. Bounded interrupt lane, atomic terminal settlement,50ms claim lock waits, validated incoming stream order and startup cleanup added. Four default owned threads. Overall PARTIAL; no universal hard interruption, Phase03 not started. Original JSON remains unchanged; completion evidence stored separately.


## Master Phase02 replay follow-up (2026-11-19)

Historical results above retained. The single SQLiteRequestClaims implementation now lives in request_claims.py and remains re-exported by lifecycle.py. Opt-in finite signed admission identities, scoped fingerprints/outcomes, atomic migration and replay-safe terminal cleanup are verified in [master acceptance](PHASE_02_MASTER_ACCEPTANCE.md) and [protocol](PHASE_02_REPLAY_PROTOCOL.md).261pass/1skip/6deselected,45subtests;38new replay cases. Default legacy identities remain pinned. Supported cancellation containment unchanged; V4-007 and overall02 remain PARTIAL. No03 implementation or production rollout. Schema migration was exercised only in disposable QA stores; no production database migration executed here.
