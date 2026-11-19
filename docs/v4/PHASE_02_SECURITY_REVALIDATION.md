# Security revalidation

Final nontraining regression223passed/1skip/6deselected,45subtests,0failed. Original strict/legacy authorization suites ran unchanged. All18 isolated mutations still default-deny at direct registry/dispatch/Agent boundaries. All8 reviewed read tools remain usable (file/time native fixtures; browser/memory fixtures avoid private user data). New lifecycle tool route still only exposes phase01 time/system and native strict writer.

No model text/callback serialization grants authority. StrictPermissionAdapter binds exact trusted project/root/user/request/Event; native approval binds context, path, payload hash, observed snapshot, expiry and single use. Revalidation occurs after trusted input and immediately before eligible native execution. Cancelled pending consent returning True cannot write; staged cancellation rolls back; already committed effects are reported rather than undone or retried. Existing wrong-target, overwrite, cross-context/root/task/content mismatch, expiration, replay and filesystem refusal cases remain passing.

Completion tests add cancellation/publication race, repeated concurrent stop, post-completion stop, blocked/failing interrupt hooks, unknown result reconciliation, concurrent atomic duplicate claims and DB lock/rollback. No cancellation recovery restores a grant. No scope or tool policy change, shell subprocess worker, generic executor, model substitution, dependency/default flag or native writer code change.

Unverified: privileged Windows symlink fixture remains skipped (1314). Real T1/Qwen inference, physical i3, GUI/voice/LiveKit and optional deployment profiles were not run here. Legacy read visibility and existing task/shell helper risks remain open/isolated. New interrupt lane is a bounded thread containment mechanism, not a security sandbox. Owner-provided implementations are trusted Python and must honor protocol and authorization invariants.


Completion checkpoint: 2026-11-19, base `a90442a46d5c249da9c8123910e46a519e5b146b`, branch `codex/v4-phase00-audit`. Original Phase02 reports/JSON remain historical evidence; this completion series supersedes their current implementation descriptions. No Phase03 work.


## Master Phase02 replay follow-up (2026-11-19)

Historical results above retained. The single SQLiteRequestClaims implementation now lives in request_claims.py and remains re-exported by lifecycle.py. Opt-in finite signed admission identities, scoped fingerprints/outcomes, atomic migration and replay-safe terminal cleanup are verified in [master acceptance](PHASE_02_MASTER_ACCEPTANCE.md) and [protocol](PHASE_02_REPLAY_PROTOCOL.md).261pass/1skip/6deselected,45subtests;38new replay cases. Default legacy identities remain pinned. Supported cancellation containment unchanged; V4-007 and overall02 remain PARTIAL. No03 implementation or production rollout. Schema migration was exercised only in disposable QA stores; no production database migration executed here.
