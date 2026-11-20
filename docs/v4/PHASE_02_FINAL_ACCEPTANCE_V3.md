# Phase02 final acceptance V3 â€” PASS for verified execution containment

2026-11-19, baseline29fc6020d1d53aa4f6e8483484d366047502e588, branch codex/v4-phase00-audit. This acceptance supersedes the earlier OPEN default-route cancellation finding because its actual call sites have changed and now have tests; it does not promise universal hard termination or close unrelated release gates.

| Required status | Result / evidence |
|---|---|
| Phase02 | PASS for deterministic Core/call-site containment and replay/authorization requirements |
| V4-007 | CONTAINED: actual default Agent/Orchestrator/factory paths admitted to existing lifecycle; native CoreHost remains singly owned/scoped |
| V4-015 | VERIFIED technical protocol; finite production adoption NOT ENABLED/NOT APPROVED |
| Legacy UI blocking | CONTAINED: one Ask callback per GUI, bounded factory/turn handoff, Ctrl+C/closing cancellation, late overlay callbacks rejected |
| Provider blocking | CONTAINED: single-generation scope lock, total deadline/transport clamps, response/error limits, late-result fences; remote/kernel abort not invented |
| Input blocking | CONTAINED: bounded one-prompt caller handoff, worker freed on cancel, physical caller separately reported unsettled, late consent invalid |
| I/O blocking | CONTAINED: owned counts, per-unit fences/traversal/response bounds and native approval/intent/unknown handling; OS calls can remain pending |
| Worker cleanup | VERIFIED for normal/cooperative/released-fault ownership; unsafe-to-abort owners are retained/reported, not falsely reaped |
| Security | PASS for reviewed model-facing scope; native authorization,18isolated mutations,8reviewed reads and SHALINI-only restrictions preserved |
| Phase03 | READY for separate review/authorization, not started |

## Test evidence and environment distinction

Final complete deterministic Core profile: **317passed,0failed,1skipped,6deselected,45subtests passed in17.64s**, preserving all286baseline IDs plus31new actual-execution cases. This uses the pre-existing explicitly selected tests.v4_budget_plugin plus a new disposable-DB-only execution_plugin. Original resource-pressure injections still test rejection; no production thresholds or original test sources changed. Current ordinary-headroom targeted actual-execution/replay/closure/authorization profile: **127passed,0failed in4.77s** without the budget plugin.

An earlier ordinary full run had308passed/1failed/1skip/6deselected: the existing deferred model-load test expected backend_startup_failed but real host pressure correctly returned BudgetExceededError. Available memory observed after failure was624799744bytes and later474185728bytes. That run is retained, not marked passed. Healthy natural-headroom model admission on this busy host is not claimed; the declared deterministic unit profile verifies the intended branches, while actual hardware/model admission remains separately constrained. All mandatory unit/contract assertions ran in the full deterministic profile; this is not hardware or deployment acceptance.

One Windows symlink privilege1314fixture remains unverified. Six training cases deselected and five StageA cases uncollected. No real neural generation/training, external provider, physical GUI/audio/LiveKit/i3 or optional full deployment acceptance. Actual UI bridge methods, native NTFS/lease fixtures and an existing owned-process crash/reap case did run. No new process/IPC/tree manager was introduced; its hypothetical corruption/spawn/tree tests are N/A, not invented passes.

Exact commands, case IDs, both profiles, failure log and environmental observation: PHASE_02_EXECUTION_RESULTS.json. Six rebrand checks, locked-env pip check, AST parse21changed/new Python files, git diff whitespace and GSD plan structure pass. No new linter/typechecker/package installed.

## Actual implementation

See PHASE_02_V4_007_IMPLEMENTATION.md for all18runtime source paths and responsibilities. New execution_scope.py supplies shared ID/deadline/token/model+tool locks/tool budget and one-prompt handoff; legacy_runtime.py composes the EXISTING RequestCoordinator and permanent SQLite claims for startup/turns. Actual Agent, Orchestrator, provider, memory, tool, safety and four launcher call sites are changed. Factory identities/model flags remain unchanged. This is not another scheduler, authorization service or generic fallback framework.

Critical blocked calls cannot trigger replacement work or unlimited workers: per-owner/session admission, bounded pending/handoff/weak owner maps, fixed lanes, bounded orchestration waves and serialized model/tool calls enforce limits. Timeout/cancel prevents additional dispatch/publication/persistence. Unsafe calls retain ownership; shutdown marks incomplete until they return. Failed native cleanup stays referenced and yields shutdown_incomplete instead of a false clean retry. A never-dispatched queued call that settles late has its registration reaped at admission/shutdown, not leaked indefinitely. No arbitrary thread kill or effectful subprocess termination.

Native grants, single-use/expiry/root/content/snapshot checks, intent/commit uncertainty and duplicate prevention remain authoritative. No model-generated approval, automatic uncertain replay or unauthorized fallback. Agent explicitly denies a nonlegacy/SHALINI-only scope before touching the legacy router. New default execution continues to use the chosen original legacy model route; BRAIN_CORE_ENABLED/STRICT defaults, T1/Qwen/auto policies, assets and UI appearance are unchanged. Finite identities are not silently enabled; default permanent capacity128 still fails closed until reviewed reconciliation/restart.

## Performance, dependencies and remaining gates

Actual Core5 210H/16,788,951,040bytes RAM/12logical CPUs, Windows11 build26300, Python3.14.4. Model-free real-Agent managed dispatch median15.13095ms/p9520.35730ms(n30); cooperative actual-Agent cancel8.52490ms/p9510.07600ms(n10); cold-store boundary startup24.17810ms(n5), owned shutdown0.23635ms(n6). Real-entry idle RSS delta96KiB and process peak42586112bytes. Equivalent coordinator baseline14.52360ms; finite dispatch24.17930ms plus issuance4.22550ms. Full conditions/p95/CPU/raw data in FINAL_PERFORMANCE_V2 and EXECUTION_BENCHMARK. No causal speedup or physical i3 claim.

Dependencies unchanged: stdlib contextvars/queue/threading/weakref and existing locked pytest/psutil. No model download, training, GPU/native engine, optional package or heavyweight framework. Source-only safety changes plus tests/docs/GSD committed; seven pre-existing user files excluded. Production DB inspected read-only and has no V4 request tables; no finite rollout/migration was executed.

Remaining defects/gates: V4-003 optional profiles/platforms, V4-004 older trusted task helper, V4-005 critical shell helper still isolated, V4-006 privileged symlink, V4-008/009 diagnostics/reopen and V4-014 broad legacy read visibility retain previous scopes. V4-007 is now contained rather than universally interruptible; stalled Class E work may retain a bounded slot/caller and process until return. V4-015 operator approval/backup/quiescence/adoption and capacity maintenance remain deployment operations, not technical protocol failures. Physical G6 and old Phase08 release remain unaccepted. No hostile-Python/privileged DB-admin sandbox or parent-kills-descendants guarantee.

Phase02 passes its permitted safe-containment alternative without changing those gates. Commit hash is in Git/final reply; historical reports preserved with a current-status addendum. STOP: Phase03 is ready for review only and has not started.


## Current Phase02 supervised-read acceptance — 2026-11-20

Historical evidence above preserved. [Final acceptance V4](PHASE_02_FINAL_ACCEPTANCE_V4.md) is current:346ordinary full passes/0fail/1privilege-skip/6training-deselected,45subtests in22.91s,29new cases; no budget plugin. Real Windows read-job/tree/owner-crash/blocked-I/O coverage added. V4-007 CONTAINED, V4-015 technically VERIFIED, Phase02 PASS for safe cancellation/isolation/containment. Production adoption/optional environments/G6/old release remain separate;03 READY for review, not started.
