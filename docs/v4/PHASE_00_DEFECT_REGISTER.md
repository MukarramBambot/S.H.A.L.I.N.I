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
