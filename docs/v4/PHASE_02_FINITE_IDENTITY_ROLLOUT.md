# Controlled finite identity rollout — NOT ENABLED

New brain/contracts/identity_rollout.py is an operator-only API; it does not change config.py, UI entry points or production routing. Existing signed identities/fingerprint/HMAC/window/clock floor remain authoritative. No production database was written by this task.

```toml
[finite_identity]
version = 1
enabled = false
validity_seconds = 300
capacity = 128
tombstone_capacity = 10000
```

IdentityRolloutConfig.from_toml validates exact known keys, literal bool enabled, version1, positive bounded capacities and window1..3600seconds. Malformed/unknown/future configuration fails closed. The owner chooses explicit paths; no credentials/model/consent material belongs in this config.

1. Quiesce existing hosts/workers and inspect their unsettled records. Inventory legacy outcomes and unresolved executions. Do not run live mixed-version schema migration.
2. preflight(Path(database),config) opens mode=ro, quick-checks SQLite, validates recognized ledger shape/policy/key/clock metadata, returns counts and an opaque digest of ledger state. No prompts, IDs, key or payloads are logged. No store constructor/migration is called during preflight.
3. prepare_rollout(database,new_backup_path,config) creates an exclusive new file, uses SQLite online backup with progress deadline (5s default,<=30s), checks backup integrity and ledger equivalence and stores a file digest in PreparedRollout. Existing backup paths cannot be overwritten. Failed preparation never writes the source; an incomplete backup must not be used.
4. rollback_prepared(plan) validates unchanged source/backup and returns source_unchanged. It is deliberately a NO-OP, not restoration over newer data. Backup restore validation was performed by copying to a separate disposable database and comparing ledger snapshots.
5. Activation requires enabled=true plus BOTH operator_approved is True and owners_settled is True. These are trusted operator attestations, never model-provided authorization. activate_rollout rechecks source/backup, then enables the persisted finite policy using the existing claim owner and returns it for explicit composition. It does not enable a UI/default route. This is the irreversible policy boundary: subsequent pruning invalidates source-only downgrade assumptions.
6. Old live instances/unsigned legacy inserts are rejected after opt-in. New trusted ingress must mint once for a genuinely new operation; retries keep the returned pair. Mixed-client behavior is refusal of unsupported identities, not permission to downgrade. Known legacy outcomes remain inspectable; expired/forged/wrong-operation identities remain rejected.

Approval has NOT been given for production. Tests call activation only against disposable stores. Preconditions rely on trusted owner quiescence; hashing is not a distributed transaction/host sandbox. Another privileged writer can invalidate a plan, which is detected before activation; do not rely on this API as an OS-wide multi-process admission lock.

After activation there is no automated restore/downgrade. Reverting source alone may reopen replay. Preserve the gate, suspend mutations and reconcile/invalidate outstanding identities before any reviewed restore. A privileged stale snapshot restored within an identity window is outside the external anti-rollback guarantee of this same-DB protocol. Backups contain the original signing key and memory: keep them under the same OS access controls, never attach or log their contents. Failed/incomplete backups are retained as artifacts, not auto-deleted by a computed path.

Maintenance I/O is operator-owned and can exceed a progress timeout if the OS blocks inside I/O. No backup/restore operation runs from cancellation handlers or model tools. Production status remains **NOT ENABLED**; this mechanism is test-verified, not rollout approval.
