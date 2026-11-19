# Phase02 cancellation design

## Guarantees for supported cooperative work

Cancel intent propagates through the existing request token, stage boundaries, model delegates, stream consumption, tool validation and native strict-write cancellation predicate. The watchdog checks injected clock and real monotonic duration. Pending requests settle without dispatch. Active requests remain nonterminal until their delegate returns and side effects settle. Cancellation suppresses further output; one terminal result/event follows settlement.

The trusted confirmation callback runs under request-local observation. Cancelling while it waits invalidates the request: a late True is checked before approval/commit and cannot write. The original approval remains single-use, deadline-bound and destination/content-bound. Native staged-write cancellation exercises original rollback. No completed effect is silently rolled back or retried. Known committed writes are counted even when a later step is denied/cancelled; uncertain tool results are preserved as uncertain, never verified success.

`brain/request_events.py` uses ContextVar observation, not authorization. Pre-effect stage errors fail closed. Post-commit observation failure is returned and audited as commit_observer_failed while retaining the native verified result. This prevents an observation error from erasing an already completed effect.

## Unresolved hard limits — PARTIAL

An uninterruptible legacy provider, blocked trusted input, SQLite I/O or already-entered native commit cannot be forcibly killed safely by Python threads. Deadlines request cancellation; they do not prove the operation stopped. Shutdown reports request IDs and live owned threads as unsettled, and subsequent shutdown can observe settlement. Fixed daemon workers are retained/reported; no replacement workers are spawned to hide them. Borrowed service cleanup is caller-owned.

The shutdown join budget is bounded, but synchronous delegate cancel and SQLite journal calls retain their underlying I/O timeout and can exceed the total wall-time budget. Hard end-to-end cancellation/shutdown therefore remains unaccepted (V4-007). Context retrieval is bounded by checks before/after the borrowed synchronous call, not preempted within it. An effect already inside uninterruptible commit can complete after cancel intent; its evidence must be inspected/preserved. There is no automatic restart/resume/replay. Process isolation or safely interruptible provider interfaces need a separately approved milestone.


Baseline: `c5389046159d24b7fa85ccdbbd3dab58116420d5`, branch `codex/v4-phase00-audit`, 2026-11-19. Phase01 covered fingerprint matched `v2:sha256:aa9870b9dad51047c218a2636347e1777558ba929bc124d0d8adcfe951b9fc6b` before updating tracking. Phase00.5 authorization acceptance remains applicable; Phase00.6 is PASS only for its minimal Windows CPU profile. No new dependency, model download, training, native inference, production routing change or Phase03 work.


## Completion addendum (2026-11-19)

Historical evidence above preserved. Current implementation/acceptance is documented in [final acceptance](PHASE_02_FINAL_ACCEPTANCE.md):223pass/1skip/6deselected,45subtests;0failed. Bounded interrupt lane, atomic terminal settlement,50ms claim lock waits, validated incoming stream order and startup cleanup added. Four default owned threads. Overall PARTIAL; no universal hard interruption, Phase03 not started. Original JSON remains unchanged; completion evidence stored separately.
