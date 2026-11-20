# Phase02 final acceptance V4

2026-11-20. Baseline bbf7bc5570352851df4ef808cb4190824d5db08e, codex/v4-phase00-audit. The supplied29fc602/286-pass baseline predates the actual317-pass containment implementation. Both histories preserved; this milestone adds29cases and real disposable-read supervision rather than rebuilding02. No Phase03 started.

| Gate | Verdict and concrete evidence |
|---|---|
| Phase02 | **PASS** for the declared minimal Core, cancellation/isolation/verified containment requirements |
| V4-007 | **CONTAINED**: scoped file read now safely disposable; other unsafe calls retain bounded reservation/ownership and truthful unsettled reporting |
| V4-015 | **VERIFIED technically**: existing signed identities/atomic claims/fingerprints/permanent tombstones/reconciliation/storage/capacity/downgrade/backup/preflight tests pass; production adoption disabled |
| Legacy UI blocking | **CONTAINED** for four model-facing Ask/startup/request paths; existing caller backpressure and shutdown/late-result tests preserved |
| Provider blocking | **CONTAINED**: original native cancellation where available, scoped deadlines/size limits, loopback blocked transport retained, no cancelled fallback |
| Input blocking | **CONTAINED**: caller-side bounded consent handoff; physical input can remain pending and is reported; late yes cannot execute |
| I/O blocking | **CONTAINED**: real blocked-file read child terminated/reaped; native writes/SQLite/stateful browser/network retain owner and safe uncertainty policy |
| Worker cleanup | **VERIFIED** for supervised read jobs/descendants including owner crash, normal/cooperative and released faults. Injected failed cleanup remains unsettled and consumes capacity |
| Security | **PASS** in reviewed model-facing scope: no new mutation authority, callback/module/command IPC, automatic uncertain retry, silent model substitution or production adoption |
| Phase03 readiness | **READY** for separate review/approval; unstarted |

## Acceptance evidence

Every inventoried model-facing critical operation has cooperative/native cancellation, safe read isolation or bounded Class E ownership. Counts are enforced before external execution. Existing fixed coordinator, shared model/tool locks, tool-step/orchestration limits, caller/GUI admission and at most2disposable jobs prevent replacement accumulation. Worker IPC and process/memory limits bound the new resource domain; scoped embedding/browser/memory buffers remove previously unbounded response/fetch paths. Source details and operation-specific auth/replay/deadline/recovery/tests: PHASE_02_V4_007_OPERATION_INVENTORY.md and PHASE_02_V4_007_ISOLATION_IMPLEMENTATION.md.

File reads release operation parameters only after job assignment/READY, use a closed contract, and have no inline fallback. Job process-handle waits and active membership verify underlying stopped state; process/thread cancellation acknowledgements alone do not. Failed cleanup cannot publish a successful result. Stateful or side-effecting work is not forcibly killed; original intent/commit/unknown records and permanent/finite replay protections remain authoritative. Uncertain mutations are not replayed or raced; restart requires reconciliation. No second scheduler, authority or ledger.

Final full ordinary regression: **346passed/0failed/1skip/6deselected,45subtests in22.91s**, no budget plugin. All317previous passed IDs and original286 preserved;29new cases. Exact commands/IDs/development failures in PHASE_02_ISOLATION_RESULTS.json. Native Windows named pipe, spawn, job member waits, child/owner crashes, loopback HTTP and PID absence actually ran. Existing T1/Qwen compatibility remains model-free/double-based; no real weights executed. Symlink privilege1314 remains unverified; six training cases deselected, five StageA cases uncollected. Locked-env pip check and14AST parses pass. GSD3tasks valid. Six rebrand checks pass on pre-existing host Python/Pillow; minimal venv image check lacks optional Pillow and was not fabricated as passed.

## Performance and compatibility limits

Measured Core 5 210H,12logical CPUs,16,788,951,040bytes RAM, Windows11 build26300, CPython3.14.4. Actual read process startup/dispatch is substantially slower than inline reads; see current measurement addendum in PHASE_02_FINAL_PERFORMANCE.md and raw PHASE_02_ISOLATION_BENCHMARK.json. Isolation is a safety tradeoff, not a speedup. No physical i3/8GB validation. Memory job limits are ceilings, not total application RSS guarantees.

Model/backend/routing flags and production defaults unchanged. Scoped read dispatch intentionally uses Windows supervision and fails closed if unavailable. Scoped browser read requires an already-open page; trusted unscoped ABI preserved. Scoped legacy memory uses at most256recent rows with text/vector size bounds: older facts may be omitted or oversized old vectors fail safely. No database rows deleted/migrated. These are explicit resource/capability compatibility limits; broader memory quality and optional deployment acceptance remain separate. Dependency manifests/locks unchanged, no packages installed, no third-party model/asset/network download or training/native/GPU engine added.

## Remaining defects and boundaries

- V4-003: optional/full environments and untested platforms remain gated; minimal locked Windows CPU suite passes. Linux/ARM64 worker strategy unverified/unsupported, fails closed.
- V4-004: older trusted task helper remains outside model-facing strategy.
- V4-005: unsafe shell helper remains critically isolated; no new exposure/approval fallback.
- V4-006: privileged symlink fixture still unavailable; existing NTFS/junction evidence retained separately.
- V4-007: Class E may keep a bounded slot/caller until OS/provider returns; no universal hard shutdown promise. Read-job cleanup failure also retains bounded owner until safe cleanup/restart.
- V4-008/009: broader diagnostic/reopen work retains existing scope; no blanket closure from sanitized provider messages.
- V4-014: broad legacy read visibility remains; process isolation is not path authorization or a hostile-code sandbox.
- V4-015: technical protection verified; operator backup/quiescence/approval/sizing/reconciliation/adoption still required. Read-only production inventory found no V4 tables; no migration/adoption performed.
- Physical G6 and previous Phase08 release remain unaccepted; physical GUI/voice/LiveKit and real model checks are not newly claimed.

Ten runtime paths plus four test/support paths are listed exactly in the implementation report/static artifact; documentation/GSD/evidence recorded in Git. Seven pre-existing user-owned files excluded and untouched. Commit ID is the Git commit containing this report/final reply. Prior acceptance reports remain historical, superseded for current02scope by this V4 report. STOP after02; Phase03 needs separate authorization.
