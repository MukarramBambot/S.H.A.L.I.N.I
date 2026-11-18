# Phase00.5 acceptance

2026-11-19. **PASS for bounded legacy authorization remediation by isolation.** This is not full feature parity, V4 release readiness or OS sandbox assurance.

| Gate | Evidence |
|---|---|
| Baseline/artifact verification | Correct branch/commit and Phase00 initial digest verified before edits; history/user files retained. |
| Unauthorized filesystem writes denied | Direct, registry, registry-held callable, Agent and forged-context tests; existing bytes unchanged. |
| Authorized writes functional | Existing strict NTFS gate; native create/overwrite/readback, scoped approval and single-use tests. |
| Equivalent registered bypass containment | Eighteen unsupported mutation registrations isolated at exported callable and dispatch; eight read-only registrations and one strict writer explicitly reviewed; new tools default isolated. |
| Path/TOCTOU/rollback/cancellation | Existing native tests passed; symlink fixture skipped for1314 and explicitly unverified, native junction passed separately. |
| Regression |149 passed,1 skipped,6 deselected;45 subtests passed. Five StageA neural cases intentionally not collected. Six rebrand checks passed. Exact IDs/commands in security tests report. |
| Defaults/data/models/dependencies | config.py and requirements.txt unchanged; no model training/inference/replacement or dependency additions. |
| Rollback | Reviewed single-commit revert documented with warning that old vulnerabilities return. |

V4-001's raw file-write entry point is fixed and equivalent currently registered mutations are isolated. Unsupported browser/app/power/web/memory-tool actions now return authorization_required even if they previously succeeded after a generic prompt. Names, interfaces and read-only functionality remain; these actions require future scoped adapters. The acceptance criterion is secure isolation rather than preserving unauthenticated effects.

No reachable equivalent critical mutation bypass was found within the reviewed model-facing tool graph. Trusted internal SQLite/media/cache writes and explicit human UI actions are separately inventoried. Unsafe Python development helpers are isolated from that graph, not repaired or safe to expose. Read-only legacy path confinement and persistent diagnostic limitations remain follow-up work. No physical GUI/voice/LiveKit/i3 acceptance was run; fixture evidence is labeled accordingly.

The critical V4-001 gate no longer requires blocking solely on legacy model writes. Phase00.6 **may be separately authorized** to restore scoped capabilities/resolve remaining issues; it has not started. Phase01 also has not started. V4-003 remains unresolved, physical Phase07 G6 blocked and Phase08 unstarted. Do not infer release approval.

Commit identity: the commit containing this file (`git log -1 --format=%H -- docs/v4/PHASE_00_5_ACCEPTANCE.md`). See [root cause](PHASE_00_5_SECURITY_ROOT_CAUSE.md), [design](PHASE_00_5_AUTHORIZATION_DESIGN.md), [fix/rollback](PHASE_00_5_FIX_LOG.md), [tests](PHASE_00_5_SECURITY_TESTS.md). STOP after Phase00.5.
