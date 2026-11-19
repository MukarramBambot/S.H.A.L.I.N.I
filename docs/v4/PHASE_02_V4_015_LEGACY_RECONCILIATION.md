# V4-015 legacy reconciliation — GATED

Read-only inspection of the actual production candidate brain/data/db/brain.db found no v4_request_* tables. No production V4 claims were migrated or compacted. Existing tasks/memory are a different journal and are not guessed into finite identities. The counts-only inventory is in PHASE_02_PRODUCTION_LEDGER_INVENTORY.json. Legacy state coverage uses disposable fixtures with completed, failed, cancelled, active and uncertain claims.

## Versioned safe policy

reconcile_legacy(limit=128,max1000) examines only untimed claims. A definite terminal row with uncertain_effect=0 and no unresolved execution record is eligible. Age is never evidence. Full original metadata is serialized into a bounded permanent tombstone with reconciliation_version=1 and SHA256 integrity digest, then removed from the live working set in the SAME BEGIN IMMEDIATE transaction. No identity/outcome information is lost. This is logical working-set compaction, not expiry or a disk-space reduction.

Original8-column migration snapshots remain immutable and globally burn their old request IDs. New compacted scoped tombstones block replay both in claim() and a DB insert trigger. An additional global legacy trigger prevents older original-column SQL clients from reusing migrated IDs across projects after compaction. inspect returns archived outcomes after digest/version validation. Unknown/active/unsettled records remain live/pinned; no inference of no-effect from cancellation or age.

Live capacity remains128default/max10000. Permanent tombstones have a separate explicit bound10000default/max100000. Exhaustion raises claim_capacity or tombstone_capacity; no in-memory fallback, no uncertain deletion. Tombstone migration is all-or-nothing. Concurrent reconciliation has one winner and an empty second pass. Archive corruption fails inspection; replay still fails closed by identity existence.

A live legacy coordinator's permanent in-memory handles are not silently evicted. Reconciliation is an operator maintenance operation after owners settle; restart the owner to recover its in-memory capacity. Finite expired completed handles continue to use the existing safe eviction protocol. Bound/archive policy is not a promise of indefinite storage: permanent identities eventually fill the reviewed archive bound, at which point admission must stop until a separately approved protocol addresses them.

## Native execution evidence

New metadata-only v4_request_execution rows have request scope, step<=8, tool, intent_at/start_at/outcome_at and STARTED/COMMITTED/UNCERTAIN state (INTENT reserved). Native intent commits before the Windows write call; commit record follows native success. finish marks remaining STARTED work UNCERTAIN, pins the claim and refuses to publish terminal success as if nothing were unsettled. Verified native bytes/counts survive post-commit record failure. Expired cleanup removes committed execution metadata only with an expired definite claim, and never removes any part of an unsettled request. Archive-associated committed evidence remains retained and bounded by the archive/step limits.

No automated resolution of an unknown write is provided. Operator inspection must compare native file/task evidence before any new operation; a new operation needs fresh consent. There is no general approval recovery or old-request renewal. Consistent backup, maintenance quiescence and explicit rollout approval remain required. Therefore the verified reconciliation policy is ready for operator review, while V4-015 adoption is **GATED**, not silently enabled or universally closed.
