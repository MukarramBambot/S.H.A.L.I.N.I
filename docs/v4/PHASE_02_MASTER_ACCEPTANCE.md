# Master directive: Phase02 replay remediation acceptance â€” PARTIAL

2026-11-19, baseline629ca76676461d7cd9e5ab3b9eb825b396f17d46, branch codex/v4-phase00-audit. Only Phase02 implemented. Master sections03-10 define a gated roadmap and are not authorization to silently advance past02.

## Results

Finite-window idempotency path PASS for the supported opt-in protocol: atomic scoped claims, signed finite identities, canonical operation fingerprints, durable outcomes, bounded terminal cleanup, active/uncertain pinning, restart replay refusal,50ms SQLite busy handling, clock/policy fail-closed behavior and transactional migration tests. Legacy permanent mode remains bounded and supported; old identity tombstones cannot safely expire. V4-015 is resolved for the new finite protocol, not a blanket rollout/cleanup of historical identities.

V4-007 remains PARTIAL/open for full production legacy/provider/input/physical I/O. Existing fixed worker and interrupt lanes, native provider interruption, pre-effect token/approval checks, deadline handling and truthful shutdown reports were regression-tested. No new eligible unbounded side-effect-free operation was found that warrants a disposable subprocess; pure validation is bounded, stateful Agent/Core/consent/write work is unsafe to kill. No generic process framework or arbitrary thread kill added. This is containment, not universal hard interruption or a completed full-legacy migration.

Overall Phase02 **PARTIAL**. Mandatory broad lifecycle coverage is not silently redefined as passed. Phase03 readiness **CONDITIONAL**: user review and explicit approval of documented limitations is required before any advancement. No Phase03 implementation started.

## Reproducible verification

Final existing nontraining Core regression plus38new replay cases: **261passed,0failed,1skipped,6deselected,45subtests passed in13.04seconds**. Includes72 lifecycle/hardening/replay cases. Exact module command, individual testcase IDs and final log in PHASE_02_REPLAY_RESULTS.json. Six separate rebrand checks and locked-env pip check PASS. Existing security/contract sources were not changed.

Skip: privileged Windows symbolic-link fixture,1314, remains UNVERIFIED. Six neural/training cases deselected before setup; five StageA neural cases uncollected. Actual model inference/training, GUI/voice/LiveKit, optional deployment profiles, Linux/ARM64 and physical i3 acceptance not executed. Real native NTFS strict write/prune/restart replay refusal did run in a disposable workspace root.

Security:18unsupported mutations remain isolated;8reviewed reads usable; strict scope/single-use/expiry/target/content/cancellation checks unchanged. Admission identities do not authorize a write. Unsigned, forged, modified, expired or downgraded identities fail closed. Replayed native write does not prompt/execute again or overwrite later bytes. Unknown outcomes never automatically retry. Signing secrets and prompts are absent from event/claim payloads and evidence files.

## Files / implementations / fallback

Production source: brain/contracts/request_claims.py is the single claim implementation; brain/contracts/lifecycle.py re-exports it; brain/contracts/lifecycle_runtime.py accepts the optional identity and safely releases expired retained handles. Tests added tests/test_v4_replay_retention.py and tests/phase02_replay_benchmark.py. MASTER_IMPLEMENTATION_MAP.md maps current owners and future phase risks. New replay protocol/tests/performance/acceptance/JSON, historical report addenda, defect register and GSD tracking updated.

Primary implementation is the existing SQLite authority plus stdlib HMAC/canonical JSON/UUID protocol. Existing callers keep permanent tombstones unless the owner explicitly opts in. No fallback for unsafe admission, consent, storage integrity or uncertain effects; zero automatic retries. Model selection/T1/Qwen/SHALINI-only policy and production routing remain unchanged. No new packages, installs, downloads, model changes, GUI changes, native/GPU code or unrelated files. Reused stdlib plus existing locked pytest9.0.3/psutil7.2.2; no current advisory re-audit or optional-profile acceptance claimed.

## Measured overhead

Actual Core5/16GB host only, model-free fixtures with real SQLite: legacy-compatible dispatch p5010.66675ms/p9513.80780ms(n30), cooperative cancel p505.50015ms/p956.75650ms(n10); finite identity dispatch18.54625ms/p9524.23340ms(n30), plus mint2.77275ms/p956.20300ms(n30). Cleanup p504.39420ms(n7). Maximum claims4 during30requests at capacity4; all cooperative benchmark lanes settled. Four owned threads, legacy idle RSS+200KiB/private+228KiB snapshot. Host/disk variability prevents a causal speedup claim; no physical i3 or model-latency claim.

## Remaining gates / operations

- V4-007 P2: blocked direct legacy/provider/input/disk calls remain unpreemptible. Full production routing is not coordinator-integrated yet. Supported mutating adapters recheck token/authorization; a native commit already entered can complete and must be reconciled. No universal shutdown wall-time guarantee.
- V4-015: finite path verified; legacy/uncertain records permanently consume bounded capacity until separately reviewed reconciliation. Configure the window/capacity for trusted ingress; never prune unknown rows. No automatic old-snapshot restore, schema downgrade, signing-key/floor reset or mixed-version live migration. Privileged stale DB restoration within a window requires mutation suspension and explicit reconciliation; there is no external anti-rollback authority.
- Existing V4-005 critical shell helper remains isolated, V4-004 task helper/V4-014 read visibility and other audit defects retain their previous scopes. No new reachable critical authorization bypass identified in tested graph.
- Optional dependency/platform gates, privileged symlink, physical Phase07 G6 and old Phase08 release remain unaccepted. No production defaults changed before gated09.

Rollback is a reviewed owner operation: settle all hosts, retain consistent SQLite backups and follow PHASE_02_REPLAY_PROTOCOL.md. Source-only downgrade after finite cleanup is unsafe; preserve the new admission gate or invalidate/reconcile identities before restoration. Schema migration was exercised only in disposable QA stores; no production database migration executed. No destructive rollback/cleanup was executed. Seven pre-existing user files remain excluded. Commit hash is recorded by Git/final response, avoiding self-referential content.

STOP after02. Review this acceptance before approving any conditional advancement; the master roadmap is not marked complete.


## Final closure follow-up (2026-11-19)

Historical evidence retained. Current [closure acceptance](PHASE_02_CLOSURE_ACCEPTANCE.md) records286pass/1skip/6deselected,45subtests and25new closure cases. Added durable native intent/outcome/uncertainty, bounded permanent legacy reconciliation and explicitly approved backup/preflight rollout API; production NOT ENABLED. A narrow two-read fallback is opt-in, no mutation/model fallback. V4-007 remains OPEN overall, V4-015 GATED; Phase02 PARTIAL, Phase03 BLOCKED/unstarted. No production data/default/model/package change.


## Execution remediation supersession (2026-11-19)

Historical OPEN/PARTIAL findings above are preserved. Actual default Agent/Orchestrator/factory/provider/tool/memory/input/UI call sites now use bounded lifecycle ownership and cancellation fences. [Final acceptance V3](PHASE_02_FINAL_ACCEPTANCE_V3.md): Phase02 PASS for verified containment, V4-007 CONTAINED, V4-015 technically VERIFIED;317pass/1skip/6deselected,45subtests in the explicit deterministic Core profile and127ordinary targeted passes. Earlier ordinary-full RAM-pressure failure retained separately. Production finite adoption/physical G6/optional profiles remain unaccepted;03 READY for review, not started.


## Current Phase02 supervised-read acceptance — 2026-11-20

Historical evidence above preserved. [Final acceptance V4](PHASE_02_FINAL_ACCEPTANCE_V4.md) is current:346ordinary full passes/0fail/1privilege-skip/6training-deselected,45subtests in22.91s,29new cases; no budget plugin. Real Windows read-job/tree/owner-crash/blocked-I/O coverage added. V4-007 CONTAINED, V4-015 technically VERIFIED, Phase02 PASS for safe cancellation/isolation/containment. Production adoption/optional environments/G6/old release remain separate;03 READY for review, not started.
