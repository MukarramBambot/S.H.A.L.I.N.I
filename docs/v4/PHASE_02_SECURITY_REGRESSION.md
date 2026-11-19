# Phase02 security regression

The Phase00.5 authorization invariant remains mandatory. All18 unsupported mutating registry tools remain isolated and fail closed. All8 reviewed read-only registry tools were exercised; the opt-in lifecycle tool route exposes the existing phase01 get_time/get_system_info and strict writer, not a new generic dispatch escape. Read-only classification is unchanged and is not an OS sandbox or new ACL.

Native strict writer still owns trusted consent, path/project scope, destination/content hash binding, single-use approval consumption, expiry, native target snapshots and atomic transaction. The only old runtime source change is observational stage reporting in tools/strict_write.py. Model-generated text, streaming, context retrieval, background workers and recovery do not mint approval or invoke legacy mutations.

Tests include cancelled consent returning late True (no file), native staged cancellation/rollback (one attempt), approved write once, invalid later tool step preventing earlier writes, partial actual Core task with2 verified writes and denied third, duplicate IDs blocking re-execution, post-commit observer failure retaining verified bytes/audit diagnostic, and terminal-journal failure preserving committed facts with inspect-only recovery. Existing expiry/single-use/overwrite/wrong-target checks remain in the regression suite. Existing Windows symbolic-link privilege skip stays open; no claim of privileged symlink verification.

New persisted claim rows contain identity/state/effect metadata only. No payload or approval replay. Existing SQL transaction/security helpers are reused; no arbitrary model SQL. Separate projects bind trusted service instances; injected services must honor their contracts. Legacy helper/shell risks remain isolated, not deleted or newly exposed. Production defaults, Qwen/T1 selection and SQLite authority remain unchanged.


Baseline: `c5389046159d24b7fa85ccdbbd3dab58116420d5`, branch `codex/v4-phase00-audit`, 2026-11-19. Phase01 covered fingerprint matched `v2:sha256:aa9870b9dad51047c218a2636347e1777558ba929bc124d0d8adcfe951b9fc6b` before updating tracking. Phase00.5 authorization acceptance remains applicable; Phase00.6 is PASS only for its minimal Windows CPU profile. No new dependency, model download, training, native inference, production routing change or Phase03 work.


## Completion addendum (2026-11-19)

Historical evidence above preserved. Current implementation/acceptance is documented in [final acceptance](PHASE_02_FINAL_ACCEPTANCE.md):223pass/1skip/6deselected,45subtests;0failed. Bounded interrupt lane, atomic terminal settlement,50ms claim lock waits, validated incoming stream order and startup cleanup added. Four default owned threads. Overall PARTIAL; no universal hard interruption, Phase03 not started. Original JSON remains unchanged; completion evidence stored separately.
