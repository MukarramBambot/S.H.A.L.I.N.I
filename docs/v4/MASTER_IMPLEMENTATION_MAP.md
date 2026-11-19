# V4 master implementation map — Phase02 execution boundary

2026-11-19, verified629ca76676461d7cd9e5ab3b9eb825b396f17d46, existing codex/v4-phase00-audit checkout. No tracked user changes at start; seven untracked user artifacts excluded. Read historical00/00.5/00.6/01/02 acceptance, versioned API, strict authorization, dependency and GSD history. docs/AGENTS.md is historical architecture context; current default-deny registry supersedes its old generic-confirm descriptions.

| Responsibility / phase | Existing primary implementation | Required change / dependency / risk |
|---|---|---|
| Lifecycle/scheduling/streaming02 | brain/contracts/lifecycle.py and lifecycle_runtime.py | Preserve typed states, caps, fixed interrupt lane and terminal settlement. V4-007 remains contained, not universal interruption. |
| Durable duplicate claims02 | SQLiteRequestClaims, same BrainSQLiteStore | Add optional finite signed admission IDs, operation fingerprint and scoped composite keys; retain active/uncertain/legacy rows. Window enforcement must precede replay-safe pruning. |
| Host/UI09 | brain/application.py CoreHost/application_session; main.py, shalini_dashboard.py, shalini_hud.py, shalini_overlay.py | All use existing selection seam; BRAIN_CORE_ENABLED=False, STRICT_WRITE_TEXT_FILE=False. No rollout or defaults here. |
| Model03 | contracts/api.ModelBackend, ExistingModelAdapter, inference/interface, T1 and llama backends | Already typed, explicit identity/selection/cancel. Later health/settings/lifetime refinement; no duplicate inference engine, training or weights. SHALINI-only forbids external substitution. |
| Memory04 | MemoryManager, BrainSQLiteStore/FTS5, SQLiteMemoryAdapter | Reuse store; later user/project deletion/corruption/relevance audit. No new memory authority. |
| Reasoning05 | ShaliniBrainCore, cognition/workflow, task_state | Reuse bounded task plan and verification journal; future100-case evaluation gated. No neural reasoning training. |
| Permissions/tools06 | StrictPermissionAdapter -> strict_write -> WindowsWriter, registry | Preserve trusted scoped/single-use/expiring grants;18 unsupported mutations blocked,8 reviewed reads. No generic shell execution or approval deserialization. |
| Recovery07 | Existing ContractError/ErrorInfo, TaskRun journals and phase02 diagnostics | Retain no-retry uncertain effects; reusable transient retry/circuit policy only later where justified. |
| CPU/RAM08 | resource governor/profile/leases, phase02 benchmark | Measure actual Core5/16GB; physical i3 G6 remains open. No GPU/native rewrite. |
| Deployment/QA10 | requirements hashed minimal CPU locks and regression manifest |00.6 optional/full profiles and privileged symlink remain unverified; no blanket release PASS. |

Primary standard-library abstractions remain. No new dependency required. No equivalent safe fallback for consent, uncertain mutations or authoritative SQLite admission: fail closed. Model fallback remains explicit policy only. Cancellation: T1 checks Event; Qwen original owned-server interruption remains; provider/input/physical I/O cannot be arbitrarily killed. Safe pure plan validation is bounded and does not justify a new process executor. See existing PHASE_02_CANCELLATION_OPERATION_MATRIX.md and WORKER_ISOLATION_DESIGN.md.

## Precise Phase02 remediation plan

Extend the existing claim owner (relocating its implementation without duplicating it if needed). Preserve indefinite legacy identities with conservative permanent tombstones. Opt-in finite mode mints new unpredictable request IDs and a signed identity bound to project/user/session/trace, intent, backend policy, context and tool arguments. It is admission/replay evidence, never consent. Persist a signing key, policy and wall-clock high-water mark in the same SQLite DB; reject policy downgrade, invalid metadata or time rollback. Active/uncertain records never expire automatically. Delete only expired, definitively terminal timed rows atomically during claim/maintenance. Reject expired identities before claim, even after their row has gone. Prune coordinator retention only under the same expiry guarantee; caller-held handles keep their outcome. Preserve legacy rows and migration rollback. No automatic operation retry.

Tests must prove scoped identity/fingerprint binding, forged/expired/future/downgraded tickets refused, replay after restart+prune denied, busy/integrity/capacity fail closed, active/uncertain retention, migration rollback and original native authorization behavior. Report scoped V4-015 resolution separately from broad legacy deployment and V4-007. The master authorizes only02 now;03-10 remain review-gated even if02 passes.
