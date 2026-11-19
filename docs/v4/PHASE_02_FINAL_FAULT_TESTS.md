# Final Phase02 fault and regression evidence

Final locked minimal CPU environment, CPython3.14.4 Windows AMD64, plugin autoload disabled: **286passed,0failed,1skipped,6deselected,45subtests passed in15.29seconds**. All261baseline passes preserved, plus25new closure cases. Exact command, case IDs and final log: PHASE_02_CLOSURE_TEST_RESULTS.json. Six separate rebrand checks and pip check PASS. No new package/install or original test changes.

| Fault/requirement | Executed evidence |
|---|---|
| Legacy completed/failed/cancelled versus active/unknown | only definite rows compact; all full metadata/identities retained, unknown/active pinned |
| Capacity | full live set rejects; safe compaction frees live DB slots; full archive rejects transaction atomically |
| Concurrent compaction/restart | one moves record, one empty; reopened owner still rejects old ID |
| Mixed/old SQL clients | scoped tombstone trigger and original-global-ID trigger reject replay, including cross-project old SQL |
| Archive corruption | digest mismatch fails inspection; identity still prevents admission |
| Native pre-effect journal failure | approved request cannot invoke native write, file absent |
| Native post-commit journal failure | exact bytes and verified_effects survive; FAILED+uncertain, unresolved execution pinned, duplicate denied |
| Interrupted execution | durable STARTED becomes UNCERTAIN and cannot expire; terminal success not fabricated |
| Blocking human input | bounded request owner remains unsettled on shutdown; late True after cancel cannot write |
| Blocking native I/O fixture | mocked write_exact waits on Event, records STARTED while blocked, shutdown reports incomplete; restart duplicate denied; released interruption leaves uncertainty and no fixture file |
| Rollout/backup/restore | config validation, SQLite backup integrity/equivalence, separate restore clone, pre-activation rollback no-op, explicit approvals, enabled policy and restart |
| Invalid/stale adoption | disabled/missing approval, changed source/backup, bad clock/corrupt DB, existing backup overwrite refused |
| Read-only fallback | success/failure, denial/cancel/uncertain refusal, mutation rejection, deadline before second attempt and durable coordinator integration |

First new closure run20passed/1failed: the replay assertion submitted to a model route with no model configured and correctly received backend_unavailable before reaching the duplicate check. Corrected only the new fixture to resubmit its original tool route. Focused93passed, subsequent25closure cases and final broader result above passed. Earlier milestones' faults remain in their original reports.

Original regression also re-runs cancellation/completion races, repeated cancel, blocked provider and cancel hook, thread startup failure/cleanup, queue/resource caps, native staging rollback, grant expiration/single-use/wrong-scope, memory isolation, finite signature/expiry/downgrade/fingerprint, concurrent claims, SQLite lock/rollback, restart and bound tests. Existing Qwen server kill/reap tests use doubles; existing process lease crash fixture owns/kills/reaps an actual subprocess. No new generic worker/IPC/spawn/tree manager was introduced, so its crash/IPC/termination-tree tests are N/A, not passes. No actual OS disk hang, cloud provider or power failure was induced.

One skip remains tests.test_strict_write.StrictWriteTests.test_symbolic_link_denied (privilege1314). Six neural/training cases deselected, five StageA cases uncollected. Optional live/manual/GUI/voice/LiveKit/hardware profiles not executed; no real neural weights/inference. Baseline nontraining manifest plus closure is the full available declared Core regression profile, not unrestricted discovery of live integration scripts.
