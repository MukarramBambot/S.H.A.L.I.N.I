# Phase02 closure acceptance â€” PARTIAL

2026-11-19, baseline19e72e789f62b49cfaddfdbce111298249237e60, codex/v4-phase00-audit. Seven user-owned files preserved. All prior acceptance/history retained; new reports supersede only current implementation descriptions. No Phase03 work.

| Gate | Verdict / evidence |
|---|---|
| Phase02 | PARTIAL: durable native intent, legacy reconciliation and rollout controls verified, full legacy cancellation not universally contained |
| V4-007 | OPEN overall; supported coordinator native/provider/input paths bounded/reported; full legacy UI and OS I/O remain unproven |
| V4-015 | GATED: safe version1 legacy reconciliation verified; active/uncertain/permanent IDs preserved and production adoption awaits approval |
| Tests |286passed/0failed/1skip/6deselected,45subtests in15.29seconds;25new closure cases, baseline261passes preserved |
| Security | PASS for reviewed Core authorization/replay/fallback boundary; privileged symlink and release-wide sandbox claims excluded |
| Production rollout | NOT ENABLED: actual production DB read-only inventory found no v4_request_* tables; all adoption/migration/restore tests disposable |
| Phase03 readiness | BLOCKED until V4-007 closure/gate review; no conditional advancement approved |

## Implementation

request_claims.py adds bounded full-metadata permanent tombstones and atomic definite-legacy reconciliation, with scoped/global old-SQL replay guards. It adds metadata-only native execution intent/start/outcome/reconciliation records and preserves unknown outcomes at finish/cleanup. lifecycle_runtime.py journals pre-effect/commit stages; post-commit journal failure preserves known bytes/counts plus uncertainty rather than false success. identity_rollout.py adds strict version1 TOML opt-in, read-only preflight, exclusive consistent backup/restore validation, explicit operator approval/quiescence and pre-activation rollback no-op. failure_policy.py adds typed error policies and an optional two-read-only fallback with at most2attempts; no general mutation/model fallback.

Production source paths: brain/contracts/request_claims.py; brain/contracts/lifecycle_runtime.py; brain/contracts/identity_rollout.py; brain/contracts/failure_policy.py. Added tests/test_v4_closure.py and tests/phase02_closure_benchmark.py. Eight requested reports, separate tests/benchmark/inventory JSON, GSD plan/verification/state/roadmap and defect appendices delivered. No native writer/authorizer, original tests, model assets/backends, configs/defaults or UI sources changed. No new dependencies; stdlib sqlite3/tomllib/dataclasses/contextlib/hashing reused with existing locked pytest9.0.3/psutil7.2.2. No package/network/model install, training or native/GPU inference.

## Verification and cost

Exact cases/log/command in PHASE_02_CLOSURE_TEST_RESULTS.json; six rebrand integrity checks and locked-env pip check pass. New tests cover safe compaction/capacity/integrity/concurrency/restart, native pre/post-effect journal faults, blocked input/I/O ownership, backup/restore/approval/downgrade/mixed clients and narrow fallback success/failure/cancel/deadline/mutation refusal. Existing full declared nontraining Core manifest ran. One privilege1314symlink skip, six training cases deselected, five StageA neural cases uncollected. No actual model/provider/GPU/GUI/voice/LiveKit/i3 or optional deployment acceptance.

Core5/16GB model-free fixture medians: legacy dispatch13.7538ms, finite dispatch22.80525ms plus identity issuance3.59395ms, cooperative cancel6.84935ms. Native intent metadata5.19155ms, commit record5.25840ms (n10each).100-row migration6.85030ms, reconciliation7.58960ms, validated backup14.31920ms (n5each). Tables and p95/resource/growth results in FINAL_PERFORMANCE and raw JSON. No speedup or physical i3 claim.

## Exact remaining risks

- V4-007 P2 OPEN: the original full legacy UI path is not globally governed by the coordinator. Provider calls, prompt input, physical file/SQLite I/O and foreign callbacks cannot safely be forcibly killed; future legacy migration must propagate stop/ownership to every critical entry before PASS. Existing per-orchestrator worker cap3 is not a global request bound. No new disposable-worker framework was invented for stateful/effectful work.
- V4-015 GATED: compaction preserves all IDs/outcomes and has an archive bound; unknown/active rows stay pinned. Owners must settle/restart for legacy in-memory retention reclamation and approve maintenance/finite adoption. Archive exhaustion stops safe compaction/admission; no indefinite availability promise or automatic stale restore.
- V4-005 critical shell helper remains isolated, V4-004 older task helper/V4-014 broad read visibility and prior diagnostics/optional deployment issues remain at their existing scope. No new reachable critical authorization bypass found. Privileged symlink/G6/old Phase08 release remain separate unaccepted gates.
- Backup/rollout quiescence is a trusted operator requirement, not an OS-wide lock. Backup files contain signing secrets and memory; no automated restore after irreversible policy/cleanup. A malicious/stale privileged DB restore is outside same-DB anti-rollback guarantees. No production schema/data was modified here.

The unresolved universal cancellation criterion prevents PASS. The useful closure controls are committed with reproducible evidence; production approval is not inferred. Git hash is in repository/final response, avoiding a self-referential digest. STOP after02.


## Execution remediation supersession (2026-11-19)

Historical OPEN/PARTIAL findings above are preserved. Actual default Agent/Orchestrator/factory/provider/tool/memory/input/UI call sites now use bounded lifecycle ownership and cancellation fences. [Final acceptance V3](PHASE_02_FINAL_ACCEPTANCE_V3.md): Phase02 PASS for verified containment, V4-007 CONTAINED, V4-015 technically VERIFIED;317pass/1skip/6deselected,45subtests in the explicit deterministic Core profile and127ordinary targeted passes. Earlier ordinary-full RAM-pressure failure retained separately. Production finite adoption/physical G6/optional profiles remain unaccepted;03 READY for review, not started.


## Current Phase02 supervised-read acceptance — 2026-11-20

Historical evidence above preserved. [Final acceptance V4](PHASE_02_FINAL_ACCEPTANCE_V4.md) is current:346ordinary full passes/0fail/1privilege-skip/6training-deselected,45subtests in22.91s,29new cases; no budget plugin. Real Windows read-job/tree/owner-crash/blocked-I/O coverage added. V4-007 CONTAINED, V4-015 technically VERIFIED, Phase02 PASS for safe cancellation/isolation/containment. Production adoption/optional environments/G6/old release remain separate;03 READY for review, not started.
