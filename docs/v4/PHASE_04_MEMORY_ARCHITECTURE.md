# Phase04 memory architecture

This is an explicit opt-in Core composition. Production CoreHost, launchers, routing defaults, model selection and existing databases are unchanged. The Brain Core owns authorization, scheduling, persistence, provenance and budgets; T1 only generates unverified text from supplied context.

## Source and ownership

| File | Responsibility |
|---|---|
| brain/contracts/memory.py | Immutable shalini.memory/1 records, scope, provenance, sessions, history, query, budgets, results, structured errors; private exact-request admission |
| brain/knowledge/context_store.py:ContextStore | Additive private tables in existing BrainSQLiteStore DB; migration/backup, one serialized connection, revisions, retention, term/FTS indexes, transaction/recovery and dependency links |
| brain/knowledge/context_service.py:MemoryCore | Trusted session binding, strict command validation, existing permission-service consent, context construction, provenance guard, approved history capture and streaming delegation |
| brain/knowledge/context_service.py:memory_runtime | Compose existing RequestCoordinator/claims/backend manager and permission clock; active1/model1, bounded pending/event limits |
| brain/contracts/lifecycle_runtime.py | Core-only exact-request memory/model admission and observed consent/generation/capture stages; original scheduler and durable execution claims stay authoritative |
| brain/contracts/lifecycle.py | Add EXECUTING to GENERATING transition for context-mediated model calls |
| brain/contracts/model_backend.py | Exact T1 byte+BOS counter and private per-request context revalidation callback |
| brain/backends/manager.py | Invoke provenance guard at existing cancellation/admission fences; reuse same exact counter |
| brain/contracts/failure_policy.py | Memory errors fail closed without automatic write retries; existing memory_database_failure behavior preserved |

No second ledger, scheduler, permission service, embedding model, database server or model loader. Old memory/store.py and Brain memory APIs remain compatible; old ownerless data is not assigned to private users. Shared Brain DB project FK and original WAL initialization are reused. Logical separation protects API scopes, not an OS process holding database-file access.

## Trusted composition and API

The host constructs ContextStore(existing_store, MemoryScope(project,user,session)), explicitly initializes with a same-directory backup path, binds a real StrictPermissionAdapter to trusted project/root/current-scope callback/clock/confirmation, then calls memory_runtime(config, store, existing_claims, permissions). Submit through runtime.submit(request, route='core'). Request metadata must originate the trusted interface. An exact admitted request plus matching fixed scope/root/current permission is required; matching string IDs alone are insufficient. One service binding serves one session. Another owner/session needs another trusted binding, not caller-supplied JSON identity.

Commands are `/memory {JSON}`: create(id optional,content,days,origin); update(id,content,revision,origin); delete/expire(id,revision); session(enabled,revision,days); session_get; get(id); list(category explicit/turn); search(query). Unknown fields/actions, forged owners/grants and export paths are rejected. Every explicit mutation requires a trusted preview/callback. Session approval separately authorizes bounded future history capture, not personal-fact promotion. Reads return provenance and unverified content. Successful mutations attest persistence, never factual truth.

Normal requests assemble temporary context, delegate to the existing explicit T1 manager, preserve text deltas/terminal ordering, then persist history only under the approved live policy. Current input and temporary projections stay request-local; no retrieval cache or background worker is introduced. on_context is an optional trusted diagnostic/test callback and exposes private context to that trusted host, never to generic logs.

## Concurrency and compatibility

Existing coordinator owns one Core worker plus original bounded control/event machinery. Core already reserves model AND tool lanes, so the additive model-admission bridge grants no extra capacity. Store connection gate is50ms, SQLite busy50ms/VM250ms with cancellation progress checks. No DB lock is held across model load/generation. Trusted blocking consent/SQLite commit/TF kernels remain retained bounded Class E ownership; cancellation does not claim hard interruption or false rollback. Unknown cleanup remains referenced and shutdown reports incomplete. No production route is enabled before separately authorized rollout.

All new runtime code uses the standard library plus existing Brain/model dependencies. No requirements/lockfiles/model assets changed. Optional preinstalled TensorFlow is needed only for actual T1, not standalone memory/storage tests. Existing Qwen routes remain unchanged; the new exact-count context service intentionally rejects non-T1 families rather than silently choosing an external model.
