# Phase 00 prioritized defect register

2026-11-19, baseline bba22456763a8e28a1e6a2562f711a500c1edae4. Findings are not fixed. P1: release/security prerequisite; P2: bounded compatibility/maintenance concern; P3: optional improvement. No new P0 critical exploit established.

| ID | Priority / evidence | Finding | Next acceptance |
|---|---|---|---|
| V4-001 | P1; config + disposable write | Core/strict default false; legacy write_text_file dispatch needs no confirmation. Opt-in Core tests do not secure default launches. | Explicit rollout decision; default four-interface target/hash-bound approval, denial, no bypass and legacy compatibility coverage. Do not blindly flip flags. |
| V4-002 | P1; inherited gate | Phase07 G6 lacks actual i3-1215U/8GB evidence; Phase08 unstarted. | Run reviewed physical target benchmark; separately authorize release verification. |
| V4-003 | P1; manifest | TensorFlow/NumPy missing; optional dependencies mixed; no tested lock; stale comments. | Define supported Python/backend and dependency groups; reproduce clean minimal install. |
| V4-004 | P2; reproduced | sqlite_store.save_task conflict update lacks project ownership guard; get_latest_checkpoint unscoped. Current Core journal uses scoped APIs. | Compatibility ownership guard and cross-project tests after caller/signature review. |
| V4-005 | P2; reproduced, dormant | SafeToolRunner prefix check with shell=True admits chains. No production callers found. | Retire/redesign as reviewed argv operations before any model-facing adoption. |
| V4-006 | P2; skip/platform | Symlink fixture needs privilege1314; junction passed separately. TxF availability is environment-specific. | Authorized privileged NTFS symlink test; verify fail-closed unavailable-TxF behavior. |
| V4-007 | P2; source | Legacy orchestration lacks unified request cancellation/deadline; HTTP limits are insufficient. | End-to-end deadline and hung-specialist cancellation tests or gated deprecation. |
| V4-008 | P2; source | Broad catches/swallowed logger/background errors reduce diagnosis; telemetry is not durable; UI error strings may expose paths. | Correlated bounded/redacted diagnostics and distinct storage/authorization/unknown-commit failures. |
| V4-009 | P2; source, not reproduced | close_application retains closed global CoreHost, risking same-process reopen. Normal process restart unaffected. | Define reopen support and test it before lifecycle changes. |
| V4-010 | P2; inherited capability | T1 is limited research; T2 remains research/specification. Sequence inference is not coding proof. | Honest labels, retain Qwen, agree capability benchmarks before rollout. No training here. |
| V4-011 | P3; source/residency | TensorFlow pools remain after refs drop; prefix decoding has no KV cache. | Measure target/representative workload before additional optimization. |
| V4-012 | P3; inventory | Duplicated legacy routing/memory/demo/aliases; root tests have side effects. | Caller/migration map and test classification before deleting anything. |

## Diagnostic boundaries

Unique temporary projects/SQLite only: task a/b collision, registry direct write, harmless `python -c "print(42)" & echo V4_AUDIT_CHAIN` through SafeToolRunner. Both markers returned. SQLite integrity_check returned ok. These are diagnostic findings, not extra passing regression tests. No credentials/private records required.

Future work must preserve task IDs/history, schema/migration backups, scoped chat, hash-bound single-use approval, cancellation outcomes, process cleanup, checkpoint integrity and both backend labels. Default-route rollout must handle cloud-provider compatibility and GUI consent explicitly. Completion is not verified correctness. Phase00 acceptance resolves none of these implementation findings.

## Phase00.5 verified follow-up — 2026-11-19

The table above records the historical Phase00 findings; it is not rewritten as though the defects never existed.

- **V4-001: fixed/contained for current model-facing legacy execution.** Raw filesystem writing removed. Direct writer delegates to the existing strict service with trusted scope/consent, registry filesystem calls deny, and strict-disabled Agent requests return authorization_required. Equivalent registered app/browser/power/web/memory mutations are isolated at their exported callable and dispatch boundaries. Eight reviewed read-only tools remain, one strict writer, eighteen isolated tools. New mutations default isolated. Final pytest149pass/1skip/6deselected,45subtests; six rebrand passes. See [00.5 acceptance](PHASE_00_5_ACCEPTANCE.md) and [exact tests](PHASE_00_5_SECURITY_TESTS.md).
- Unified routing remains opt-in, but that setting no longer re-enables unauthenticated legacy mutations. No production defaults changed. Isolation intentionally suspends unsupported side effects; it does not implement generic authorized browser/shell operations.
- **V4-005 remains critical but isolated** from current model tool/task interfaces; SafeToolRunner is not repaired or safe to expose. Trusted PatchEngine/explicit human UI/storage paths are separately inventoried in the [root-cause report](PHASE_00_5_SECURITY_ROOT_CAUSE.md). No hostile-Python sandbox claim.
- V4-002/003/004/006/007/008/009/010/011/012 remain open at their documented scope. The symlink fixture still requires1314 privilege; native junction refusal passed independently. G6 remains blocked; Phase08 unstarted.
- **V4-013 (high priority compatibility):** restore the eighteen isolated capabilities only through reviewed operation-specific scope/consent contracts; do not remove the guard or reclassify mutations read_only as a workaround.
- **V4-014 (medium priority):** legacy read tools retain broad path visibility and browser_read can initialize app-owned profile state. This is not arbitrary model-directed writing, but read/root/identity policy needs separate review before stronger project-confinement claims.

## Phase00.6 verified dependency follow-up — 2026-11-19

- **V4-003: resolved for minimal CPython3.14.4/Windows AMD64 Core only; remains open for optional/full deployments.** Hash-pinned psutil runtime, complete dev/bootstrap locks, upstream artifact/license/advisory records and fresh offline installs passed. Clean regression149pass/1skip/6deselected,45subtests. The actual setup/fetch scripts, tamper refusal and existing-environment refusal were tested. See [00.6 acceptance](PHASE_00_6_ACCEPTANCE.md).
- Optional T1 CPU, full legacy, GUI/browser/voice/research and other interpreter/OS/ARM64 deployment gates stay **BLOCKED** pending complete locks and clean tests. Prerelease TensorFlow host evidence is not a deployment pass. The old broad manifest retains its dependency expressions with corrected guidance.
- Old global pip26.1.2 matched CVE-2026-13346; new environments use audited fixed pip26.3. Existing working environments were deliberately not upgraded. No claim that the global installer advisory is resolved there.
- Clean install exposed a Windows venv launcher/worker PID mismatch in the lease crash-test fixture. It now terminates/waits for the actual owner; runtime lease behavior is unchanged. Five original-environment resource tests and six rebrand checks also passed.
- V4-001 containment remains intact. No model weights/training/native inference or default-routing changes. The privilege1314 symlink case, physical G6 and Phase08 statuses are unchanged. Phase01 has not started.

## Revised Phase01 follow-up — 2026-11-19

- Opt-in `brain.contracts` now defines versioned envelopes/protocols and wrappers over the existing CoreHost, inference, memory, strict permission gate and resource governor. V4-001 remains contained; no new registered mutation or generic legacy tool shortcut was added. New legacy adapter forces two offline read tools; protected writes use the existing strict service/Core route.
- Explicit selection and SHALINI-only restrictions are tested, including refusal of auto/external modes and substituted identity/output. Original production defaults, APIs, model loading, SQLite authority and dependency locks are unchanged.
- Forty new cases plus existing constrained regression passed naturally:189pass/1skip/6deselected,45subtests. Explicit synthetic-budget plugin run passed too. Earlier genuine host-memory admission failures remain in evidence; no production threshold changed. See [Phase01 acceptance](PHASE_01_ACCEPTANCE.md).
- V4-003 optional deployment/platform gates, V4-004 old task helper, V4-005 isolated shell helper, V4-006 symlink privilege, V4-007 legacy hard interruption, V4-008 diagnostics, V4-009 reopen behavior and V4-013/014 capability/read-path follow-ups remain open. New wrappers do not claim to repair them. No physical G6/Phase08 or next-phase gate advanced.

## Phase02 follow-up (2026-11-19)

- V4-007 mitigated for opt-in cooperative request routing, not closed: bounded queues, stage checks, cancellation tokens and truthful unsettled shutdown. Uninterruptible legacy/provider/input/I/O lacks hard preemption; inherited cancel/SQLite calls can exceed shutdown wall-time budget. PARTIAL acceptance.
- V4-015 (P2, new opt-in operational limit): durable duplicate ledger defaults to128 lifetime claims and rejects at capacity; no automatic pruning/replay. Production deployment needs reviewed retention/archive policy, not deletion of replay protection.
- Existing V4-003 optional profiles, isolated task/shell helpers, privileged symlink fixture, diagnostic/read-path follow-ups and physical G6 remain open. No Phase08 release or Phase03 gate closed.

## Phase02 completion hardening (2026-11-19)

- V4-007 remains P2 OPEN overall. Fixed watchdog/caller blockage by cancel hooks using one bounded owned lane; terminal cancellation/success settlement now atomic. Direct legacy/provider/input/physical I/O still unproven; no universal hard termination claim. Lifecycle PARTIAL.
- V4-015 P2 OPEN: lifetime ledger128 capacity, no expiry/replay. Added reconciliation_required for unfinished/uncertain records.50ms SQLite busy waits reduce writer-lock stalls; physical I/O still not hard-bounded.
- New completion defects found and resolved: interrupt callback watchdog blockage; final-check/publication race; duplicate backend sequence acceptance; failed thread startup cleanup. Regression223pass/1skip/6deselected. No new critical reachable authorization bypass found. Existing isolated V4-005 and other optional/symlink/target gates preserved.

## Master Phase02 replay follow-up (2026-11-19)

- V4-015 P2: resolved for the opt-in finite-window protocol, not for automatic legacy cleanup/production rollout. Signed expiring request identities and operation fingerprints reject replay after pruning/restart; composite scope, durable outcomes, capacity/busy/migration/clock/policy checks verified. Active/uncertain/permanent legacy rows remain pinned. Outstanding operator gates: reviewed adoption, window/capacity sizing, old record reconciliation and consistent-backup/restore policy. No unsafe tombstone deletion or source-only downgrade.
- V4-007 P2 remains open overall: original native provider interruption and bounded cooperative/interrupt lanes preserved and tested. Direct legacy orchestration, blocked input and physical I/O lack universal hard cancellation/shutdown guarantees. No new disposable process for stateful side-effecting work. Overall02 PARTIAL;03 requires explicit review and conditional approval.
- New replay faults resolved: expired rejection no longer masked by handle capacity; rejection preserves clock high-water; concurrently advanced clock floor wins; old-column SQL inserts cannot bypass enabled identity policy. No new reachable critical authorization bypass found in tested graph.261pass/1privilege-skip/6deselected,45subtests; original evidence retained.
- Existing V4-005 critical-but-isolated shell helper, task/read/diagnostic/optional deployment/symlink/physical G6 and old Phase08 gates retain prior statuses. No production defaults changed.

## Phase02 final closure controls (2026-11-19)

- V4-007 P2 OPEN overall: supported coordinator paths now journal native execution intent before effects, commit/uncertain outcomes and retain STARTED across unsettled shutdown/restart. Pre-effect journal failure blocks write; post-effect failure preserves verified bytes plus uncertainty. Full legacy UI/foreign I/O ownership still lacks universal containment; no forced thread kill/process wrapper. Phase02 remains PARTIAL, not falsely closed.
- V4-015 GATED: version1 legacy reconciliation preserves full metadata/IDs in bounded permanent tombstones, atomically freeing live slots; unknown/active remain pinned. SQL guards protect scoped and original-global identities even after compaction. Archive bound10000default rejects safe maintenance at capacity. Production inspection found no V4 claim tables; only disposable fixture migration/backup/restore/adoption executed. Owner quiescence/restart and explicit rollout approval remain required.
- Added guarded TOML/preflight/backup/activation and two-read-only fallback with max2attempts, no new authority.286pass/0fail/1skip/6deselected,45subtests;25new closure cases. Existing isolated V4-005, V4-004/014, optional/profile/privilege/G6/release gates unchanged. No new reachable critical authorization bypass in tested graph. Phase03 BLOCKED/unstarted.

## Phase02 actual execution remediation (2026-11-19)

- V4-007 **CONTAINED**, phase-blocking unbounded default route remediated at real call sites: factories/Agent.run/Orchestrator.handle use existing coordinator and bounded handoff/session registry; copied scope and separate model/tool locks+tool count fence provider returns, orchestration children, dispatch, capture and publication. Caller-side consent frees the Brain worker on cancel while retaining/reporting physical input caller. Native cancellation/close/unload do not hold control/global locks; callbacks are single-owner; failed cleanup stays referenced/reported; late queued registrations are reaped. No unsafe thread kill or fictitious provider abort. Class E work may remain pending in bounded ownership; this is the permitted containment alternative, not universal hard preemption.
- V4-015 **VERIFIED technically**, unchanged protocol/reconciliation/rollout code re-tested. Lack of production approval is an operator/deployment gate, not a reason to rebuild or mark the protocol open. Default permanent128capacity still fails closed pending reviewed reconciliation/restart; finite adoption NOT ENABLED.
- Phase02 PASS evidence:317passes/0fail/1privilege-skip/6deselected,45subtests,31new execution cases in deterministic Core profile;127ordinary targeted passes. Earlier ordinary-full308pass/1failure from real low-RAM admission is retained, not hidden; observed available625MB then474MB. Existing explicit unit-budget fixture used without changing thresholds/pressure tests; no hardware model-admission claim.
- Existing V4-003 optional deployments, V4-004 task helper/V4-005 critical-but-isolated shell helper, V4-006 privilege, V4-008/009 diagnostics/reopen and V4-014 read visibility remain at prior scope. Physical G6/old Phase08 release unaccepted.03 READY for review only, not started.

## Phase02 supervised-read completion � 2026-11-20

- V4-007 **CONTAINED**: original bounded default routing preserved and actual scoped read now disposable under original coordinator. Existing Windows job wrapper reused with bounded IPC/process/memory/handshake/member-handle wait/tree cleanup and owner-crash verification. File/device reads can be stopped safely; stateful provider/SQLite/consent/write work remains bounded retained ownership, never false hard abort. Added cancellation fences/resources in router/Ollama/embedding/browser/scoped memory buffers. No second scheduler/authority/ledger.
- V4-015 **VERIFIED technically** unchanged claims/rollout implementation re-tested; production adoption disabled, read-only production inventory no V4 tables, no migration.
- Full ordinary locked minimal Core346pass/0fail/1privilege-skip/6training-deselected,45subtests in22.91s;317previous passes preserved plus29new cases. No budget plugin; three development failures fixed and logged. Actual Windows jobs/named pipe/loopback/tree/owner-crash cases, not neural or physical i3 tests.
- V4-003 optional/full/platform profiles, V4-004 trusted task helper, V4-005 critical isolated shell helper, V4-006 privileged symlink, V4-008/009 diagnostics/reopen, V4-014 broad read visibility remain at previous scope. Scoped memory window256recent rows has explicit recall/size tradeoffs; no data deleted. Physical G6/old Phase08 unaccepted. Phase02 PASS within declared containment scope;03 READY for separate review, not started. See FINAL_ACCEPTANCE_V4.

## Phase03 secure backend follow-up � 2026-11-21

- Backend integration PASS for declared opt-in service and existing-host T1 PoC: versioned immutable data, trusted default T1 registry/config, existing coordinator exact-object admission, secure pinned snapshots/original loader, original governor/lease with exclusive shared-owner reservation, bounded streams/cancellation/cleanup/diagnostics. Model outputs remain unverified text with no tool authority; Qwen/defaults unchanged. No new critical authorization/replay bypass or unbounded model worker found.
- Final401pass/0fail/1privilege-skip/6training-deselected,45subtests in36.56s, all346baseline IDs retained plus55new. Final-code genuine T1 streaming/buffering/5cancellations+recovery/unload/hash preservation passed. One real cold-load refusal under662MiBheadroom retained; natural recovery1127MiBallowed positive probe, no reserve lowered.
- V4-007(P2) remains CONTAINED, including noninterruptible TF import/kernels/unload under single retained owner. V4-015 technically VERIFIED, production adoption disabled. Existing ledger/authorization/Phase02isolation source unchanged except minimal model-route admission bridge; resources add owner accounting, not another governor.
- V4-002(P1) physicalG6/old release; V4-003(P1 optional scope) clean locked optional T1/full/platform environments; V4-006(P2) privileged symlink/NTFS portability; V4-010(P2) synthetic T1 capability; V4-011(P3) resident TF pools/cold load/noKVcache remain open. New actual memory/latency measurements document these rather than close them. V4-004/005/008/009/012/014 retain historical scope/priority; no new model exposure of helpers or broad read-policy cure. No duplicate defect invented for expected low-memory admission refusal.
- No dependency/model/default/productionDB changes, no Phase04.04 READY for separately authorized review only. Exact code/tests/evidence and scoped acceptance in PHASE_03_FINAL_ACCEPTANCE.md.


2026-11-21 — V4 Phase04 PARTIAL checkpoint: scoped durable memory/context/real T1 implemented and verified; final ordinary448pass/1skip/6deselected/45subtests25.32s. Earlier10failures retained; deadline fixture corrected without budget inflation, RAM refusal preserved, two intermittent native worker cleanup causes remain undiagnosed (V4-007 P2 containment diagnostic follow-up). Production defaults/DB untouched; G6/optional/legacy release gates remain. Phase05 CONDITIONAL and NOT STARTED. See docs/v4/PHASE_04_FINAL_ACCEPTANCE.md and .planning/V4-PHASE-04-CHECKPOINT.md.

2026-11-22 — Phase04 closure PARTIAL: bounded per-owner cleanup diagnostics added/tested; ordinary448pass/1skip/6deselected/45subtests23.10s, worker29pass, finite5pairs pass. Original native failure cause remains unknown; V4-007 P2 contained diagnostic follow-up OPEN. Phase02 latest contained PASS supersedes historical partial entries; formal02.5unresolved. Phase05 planning only, implementation NOT approved. See PHASE_04_CLOSURE_ACCEPTANCE.md and V4-CURRENT-STATE.md.
