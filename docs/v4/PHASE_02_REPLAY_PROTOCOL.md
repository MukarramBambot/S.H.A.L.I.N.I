# Phase02 replay-safe bounded retention protocol

Baseline629ca76676461d7cd9e5ab3b9eb825b396f17d46. The master directive authorizes Phase02 completion only. Historical evidence and milestone statuses remain; no03-10 implementation.

## One claim owner, compatible import

SQLiteRequestClaims is relocated from lifecycle.py to brain/contracts/request_claims.py, re-exported at the old import path. There is one implementation and one authoritative BrainSQLiteStore, not a second memory service. Existing API methods claim/finish/inspect remain. Optional constructor validity_seconds activates finite mode (1..3600seconds). None preserves permanent, bounded legacy tombstones. CoreHost, native model interfaces, tool permission gate and production launchers are unchanged.

New typed values RequestIdentity and IssuedRequest plus mint/validate_and_prune/prune implement an opt-in in-process admission protocol. There is no network decoder, authentication service or model-exposed mint tool. Trusted composition owns identity issuance and the DB file. Identity is not an approval: the strict writer must still obtain fresh scope/content/target-bound single-use human consent.

## Finite identity lifecycle

1. Trusted ingress calls mint once for a genuinely new operation. It allocates an unpredictable new v4i-UUID request ID; it cannot renew the old ID. The caller uses the returned request plus identity together. Explicit retries reuse this pair; the runtime never automatically mints another identity after failure.
2. Canonical operation/1 SHA256 covers API version, project/user/session/request/trace identity, content, source, project root, backend/SHALINI-only selection, context/output limits, route, ordered tools and exact arguments. It excludes process-local monotonic deadline/Event. Inputs are bounded before JSON serialization (root4096chars, <=8tools, <=2arguments each, <=65536argument chars, encoded envelope<=100000bytes).
3. A32-byte random signing key in the same trusted SQLite DB signs metadata, fingerprint, issued_at/expires_at and identity version using HMAC-SHA256. Signature is excluded from repr and never stored in lifecycle logs/events. No raw prompt or tool bytes are persisted in the claim table. Fingerprints are hashes, not anonymization guarantees.
4. Admission verifies exact identity type/version, bounded hex fields, finite timestamps, policy window, signature, fingerprint and trusted clock. Expired/future/modified/unsigned identities are rejected before claim. Process-local request deadline/resource/authorization checks remain independent; identity validity is checked at admission, not a promise to preempt an already-started operation at ticket expiry.
5. A durable wall-clock high-water mark rejects backward time. Its observation commits independently of a rejected claim, so expiry/capacity errors do not roll back the floor. Validation samples time again under the claim writer lock and uses the durable floor. If a paused caller now observes expiry, claim changes roll back while the later clock observation is committed separately. A backward/NTP correction fails closed pending operator reconciliation; the runtime never resets the floor automatically.
6. Atomic BEGIN IMMEDIATE claims use (project_id,user_id,request_id) uniqueness. Session and trace remain bound in fingerprint/signature and finish checks. An in-memory coordinator conservatively keeps globally unique active request IDs. Concurrent duplicate submission has exactly one winner, no operation retry.
7. Terminal state, verified-effect count, uncertainty and sanitized error code are durable. Unknown/unfinished outcomes require reconciliation; duplicate identity is not permission to repeat an operation. Returned model text is not a verified effect.
8. Cleanup deletes ONLY timed rows whose identity has expired, terminal is definite and uncertain_effect=0. Active, uncertain and untimed legacy rows remain pinned regardless of age. Default capacity128 (max10000) rejects safely when pinned/unexpired rows fill it; a finite window is bounded retention, not unlimited admission capacity.
9. Once safe expiry is established, coordinator-owned expired completed handles may be released if no worker/interrupt still owns them. Caller-held handles retain their immutable result/events. Expired identity remains invalid after DB pruning, handle release and restart because acceptance depends on signed expiry plus durable clock/policy, not row existence alone.

Example using already composed trusted services and the same monotonic budget clock:

```python
from brain.contracts.lifecycle import SQLiteRequestClaims
from brain.contracts.lifecycle_runtime import ProjectServices, RequestCoordinator

claims = SQLiteRequestClaims(existing_store, capacity=128, validity_seconds=300)
runtime = RequestCoordinator(trusted_project_services, claims, monotonic_clock)
issued = claims.mint(request, route='tools', tools=reviewed_plan)
handle = runtime.submit(issued.request, identity=issued.identity,
                        route='tools', tools=reviewed_plan)
outcome = handle.result(30)
# Settle and shutdown owned lanes before closing borrowed host/model/store owners.
```

Do not put the signing key or identity minting authority in model context. Do not create a new request/approval automatically when a duplicate, expiry or uncertain effect is returned. A new explicit operation requires new consent. A local caller controlling arbitrary Python/DB files is outside an in-process security sandbox.

## Atomic migration and downgrade resistance

At owner startup, quiesce old hosts and back up SQLite using its supported consistent-backup procedure. Constructor recognizes the exact historical8-column ledger, renames it to v4_request_legacy_claims, creates the v2 composite-key table and copies outcome metadata within one transaction. The historical table remains an immutable global ID tombstone source: old IDs stay burned across scopes. It is a bounded snapshot, not another queue or live memory authority. Legacy copied rows have no expiry and cannot be guessed safe to delete.

A singleton metadata record stores version2/key/high-water/window policy. Missing/invalid key/clock/schema or missing v2 state is not silently reinitialized. Once finite policy is enabled, reopen without the same policy is rejected, including stale instances of the current implementation. A DB insert trigger also rejects original-column-only inserts from older code under finite mode. It is defense in depth, not permission for mixed-version live migration. Constructor errors roll back DDL and copied rows; no recovery by emptying the ledger.

Default legacy mode remains supported but cannot reclaim permanent identities. It gains scoped claims/fingerprints and typed outcome checks, with conservative migration tombstones. Optional finite mode is not forced on production. Old persisted rows may consume the configured bound permanently; increase only the reviewed bounded capacity or separately reconcile/migrate. Do not delete unknown claims as maintenance.

Rollback: settle all owners and retain a consistent DB backup before opt-in migration. Reverting source alone after finite mode/cleanup is unsafe: old binaries do not understand the complete identity protocol. Keep the new claim gate in place or restore only under a reviewed quiescent procedure with all outstanding identities invalidated/reconciled. No automatic schema downgrade, key/floor reset or old-snapshot restore is provided. Restoring a privileged stale v2 snapshot within an identity window can erase consumed claims: this is not a tamper-proof external anti-rollback service. Suspend mutation and reconcile/expire all outstanding identities before such maintenance. Do not claim protection against hostile DB administrators or OS clock owners.

## Failures and fallback

| Condition | Stable code / behavior |
|---|---|
| Missing/malformed/foreign identity | identity_required_or_invalid / identity_mismatch, no admission |
| Changed content/tools/backend/scope | operation_mismatch or identity_mismatch, no execution |
| Expired/future identity | identity_expired_or_future, never treated as new |
| Backward trusted time | identity_clock_rollback, fail closed |
| Policy downgrade/window change | identity_policy_mismatch, require reviewed owner migration |
| Damaged schema/key/policy/outcome metadata | ledger_integrity / claim_conflict or SQLite error, fail closed |
| Duplicate | duplicate_request, inspect existing outcome; no replay |
| Unexpired/active/uncertain capacity | claim_capacity / request_capacity, no unsafe pruning |
| SQLite contention |50ms busy cap then SQLite error; coordinator maps memory_database_failure |
| Unknown write/journal failure | existing uncertain/inspect-only behavior, never automatic retry |

No equivalent safe fallback for authoritative admission, consent or uncertain mutations. Retry count in this path is zero. No new packages: secrets/hmac/hashlib/json/uuid/sqlite3/dataclasses/contextlib are standard library; existing locked pytest and psutil remain. Physical I/O can exceed a busy timeout; that limit bounds SQLite writer contention, not total disk/shutdown time.


## Final closure follow-up (2026-11-19)

Historical evidence retained. Current [closure acceptance](PHASE_02_CLOSURE_ACCEPTANCE.md) records286pass/1skip/6deselected,45subtests and25new closure cases. Added durable native intent/outcome/uncertainty, bounded permanent legacy reconciliation and explicitly approved backup/preflight rollout API; production NOT ENABLED. A narrow two-read fallback is opt-in, no mutation/model fallback. V4-007 remains OPEN overall, V4-015 GATED; Phase02 PARTIAL, Phase03 BLOCKED/unstarted. No production data/default/model/package change.
