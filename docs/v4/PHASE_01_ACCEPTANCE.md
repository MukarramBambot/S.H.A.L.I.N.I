# Revised Phase01 acceptance

2026-11-19. **PASS for the opt-in contract/compatibility scope.** Existing optional deployment, physical hardware and release gates remain open. STOP after Phase01.

Baseline75d2137a18ccfdb5b96f55cd76e74827d4fb11bd on existing codex/v4-phase00-audit. Prior00/00.5/00.6 acceptance reviewed and latest covered fingerprint matched. Seven pre-existing user-owned untracked files preserved/excluded. No reachable critical mutation bypass identified in the reviewed request/tool graph.

| Gate | Evidence |
|---|---|
| Typed model-independent API | brain/contracts/api.py: versioned dataclasses, metadata/deadline/context/cancellation/errors/events and all requested protocols. |
| Reused implementations | Compatibility wrappers over CoreHost, native inference interface, existing MemoryManager/SQLite, strict write and resource budget. No second planner/store/permission engine. |
| Mandatory authorization | Only enabled mutation delegates full consent/commit to strict gate; direct calls/scope revocation tested. Legacy adapter read-only subset cannot bypass it. Existing18 isolated mutations unchanged. |
| Explicit selection | T1/Qwen reference-class compatibility with stubbed model calls, wrong family/mode/fallback refusal, SHALINI-only preselection rejection, explicit auto metadata. |
| DI/deterministic verification |40 new cases, FakeClock/budget/monitor/model/memory/deny-permission doubles, explicit optional synthetic-budget pytest plugin. |
| Existing compatibility | Original request/backend/Core/host APIs, launchers/defaults and locks unchanged. Original test source unchanged; old UnifiedSession and new adapter tested against same real tool-only Core. |
| Regression |189passed,1Windows symlink-permission skip,6training-deselected;45subtests. Final ordinary run WITHOUT headroom plugin passed in8.70seconds. Deterministic plugin run passed independently in9.63seconds. Five StageA neural cases uncollected; no training/native inference. Six rebrand checks passed; pip check passed. |
| Documentation | Architecture/ADRs, API, dependency choices, security invariants, this acceptance, exact JSON test record and GSD plan/verification. |

## Actual test scope and corrections

The final ordinary command is the explicit Phase00.6/00.5 module list plus tests/test_v4_contracts.py, excluding ShaliniT1Tests and test_tensorflow_transformer_architecture before setup. It runs in the unchanged locked minimal CPU test venv. Exact command, case IDs and both final results are in PHASE_01_TEST_RESULTS.json.

Earlier natural-headroom runs failed resource admission in existing tests while host available RAM was low (one observation435MiB; later below guard threshold). The production guard correctly rejected work; no limit was weakened. Targeted fixture edits were considered then restored. A separately loaded `-p tests.v4_budget_plugin` provides synthetic budget monitors for deterministic unit/contract runs only; original low-memory injections still test denial. New real-Core contract tests explicitly inject their own monitor doubles. The final ordinary run was repeated after available RAM recovered (observation2766.6MiB) and passed. Those observations are not a model benchmark/i3 claim. Earlier failed logs are retained/summarized rather than represented as passes.

No real GUI/microphone/speaker/LiveKit or target i3 acceptance ran. Native temporary file/transaction/process fixtures did run; T1/Qwen model calls were fixtures. The inherited symlink fixture remains unverified for privilege1314, separate from the passed junction test. Model output remains unverified, and no capability/performance claim follows from contract tests.

## Limits, checkpoint and rollback

Legacy provider calls remain non-preemptible until their own timeout/return (V4-007); boundary cancellation suppresses late text, not instantaneous thread termination. New legacy adapter is a bounded read-only migration surface; full current production routing remains in the old application APIs. Model adapter borrows loaded resources and requires existing owner/lease/profile configuration; it does not manage weights. Trace/user metadata is an in-process sidecar, not newly persisted authentication/ACL/audit storage. Callers must settle/close workers/streams and never automatically retry uncertain effects.

V4-003 optional profiles/other platforms, historical task/shell/read/logging/reopen defects, physical Phase07 G6 and Phase08 release status are unchanged. Production routing defaults remain unchanged until separately authorized Phase09 acceptance. No additional phase is started.

The commit containing this acceptance is the checkpoint (`git log -1 --format=%H -- docs/v4/PHASE_01_ACCEPTANCE.md`). A reviewed revert of that commit removes only the new opt-in boundary/test/docs, preserving earlier00.5 authorization and00.6 dependency work; do not reset/clean user files. No database/model/environment migration requires rollback.
