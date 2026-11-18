# Phase01 architecture

2026-11-19, baseline `75d2137a18ccfdb5b96f55cd76e74827d4fb11bd`, existing codex/v4-phase00-audit branch. Read Phase00/00.5/00.6 acceptance. The latest covered fingerprint matched before changes. Phase00's legacy-write finding is superseded by00.5 containment, not ignored. Unsupported mutations still default to isolation; optional dependency/physical gates remain open. No reachable critical authorization bypass was identified in the reviewed request/tool graph.

## Incremental boundaries and ownership

The existing Core remains the orchestrator. New `brain/contracts` defines an opt-in in-process API and compatibility wrappers; it is not another Brain Core implementation, language model or database. Existing imports and all four launchers are unchanged.

| Logical module | Current owner and new boundary |
|---|---|
| brain | ShaliniBrainCore, CoreHost, cognition/task state/workflow; UnifiedCoreAdapter/LegacyCoreAdapter implement the versioned BrainCore protocol. |
| memory | brain/knowledge SQLite/MemoryManager/CodeCache; SQLiteMemoryAdapter delegates to the existing bound manager. Top-level memory remains legacy compatibility, not a new authority. |
| tools | Existing registry and strict write entry; RegistryToolAdapter exposes only two offline read tools and the protected writer. Unsupported tools cannot fall through to generic dispatch. |
| security | Existing strict_write/WindowsWriter remain consent, approval, identity/snapshot and commit authorities; StrictPermissionAdapter supplies trusted project/request context and delegates the complete effect. |
| runtime | Existing inference interfaces/backends/model manager/resource governor; ExistingModelAdapter borrows a loaded explicit T1/Qwen backend and ExistingBudget wraps the same governor. |
| common | Frozen envelopes, IDs, errors, cancellation, clock and protocols in brain/contracts/api.py; no new top-level common/security/runtime package churn. |

Core path: typed request -> budget/identity/selection checks -> original BrainRequest -> CoreHost -> existing Core/task/store/tool policies -> typed response. Memory access: bound adapter -> existing MemoryManager -> same SQLite transactions. Mutation: ToolCall proposal -> PermissionService.authorize_and_execute -> existing execute_strict_write -> snapshot/consent/single-use approval -> native commit. A bool permission decision never authorizes a later generic dispatch.

## Composition and dependency injection

Adapters receive dependencies through constructors: host, clock, resource budget, memory manager, permissions, existing backend and trusted consent callback. CoreHost's existing factory remains the seam for supplying an existing Core/store/model configuration. No global router is replaced or new service locator introduced. Tests inject FakeClock/FakeBudget/FakeMonitor/FakeInference/FakeMemory/DenyPermissions from tests/v4_doubles.py. They are not production storage or models.

UnifiedCoreAdapter accepts a host whose project and explicit mode match the request. Supply ExistingBudget for that same Core/profile; host configuration is immutable for its lifetime. LegacyRequest.model_preference is populated too. Original CoreHost still owns admission, lazy model loading, cancellation and cleanup. The wrapper's slot protects its active-request mapping and does not schedule new work.

LegacyCoreAdapter uses the actual Agent class with a forced get_time/get_system_info subset, even when a factory returns an Agent configured more broadly. It does not wrap unrestricted Orchestrator delegation or grant write authority. Full production legacy behavior remains under the original application_session path and00.5 guards. This new migration surface is intentionally narrower, not a claim of unrestricted feature parity. Authorized writes are available through the strict tool adapter or typed unified Core route.

ExistingModelAdapter has no load/unload policy or factory fallback. Existing manager/Core must load/select the model and own its lease/unload lifecycle. The adapter rejects wrong family/mode, unavailable model and oversized configured context before inference. It exposes generation/streaming/cancellation while preserving model identity and unverified neural-output status. Actual weight inference was not needed to test this interface.

## Decisions

**ADR01 — standard-library dataclasses/Protocol.** Envelopes are frozen and validate bounded identities/version/deadlines/limits; ToolCall snapshots its argument mapping. Protocol supplies a structural integration seam, not runtime authorization. Pydantic/another schema framework is unnecessary for these in-process constructors. A future untrusted HTTP/IPC boundary needs a separate validated decoder and identity binding; do not deserialize callbacks/capabilities.

**ADR02 — reuse ownership, no package moves.** Keep SQLite authority, existing classes/import paths and both inference implementations. A new memory DB, permission ledger, scheduler or full directory reorganization would duplicate working state or enlarge migration risk. New ABI lives under brain.contracts to distinguish it from brain.request.BrainRequest and brain.inference.interface.

**ADR03 — permission owns consent plus commit.** Reuse WriteContext/WriteRequest/private approval and native transaction. A generic serializable AuthorizationDecision or approved=True was rejected: it would create a second competing permission system and a grant/execution gap. Unsupported mutations remain denied.

**ADR04 — explicit selection and borrowing.** T1 and Qwen are not interchangeable identities. SHALINI-only allows tools/T1 and refuses qwen/auto/legacy before delegation. Explicit auto is supported only through the original CoreHost and reports fallback; no fallback is added to the native adapter. No external model is silently selected in SHALINI-only mode.

**ADR05 — synchronous interfaces and pull streams.** Reuse existing sync delegates; no async framework/event bus/background watcher introduced. Model streams expose real deltas. Current Core/Agent wrappers expose started plus a terminal whole response, not invented token streaming. Async callers may run submit in a worker and must call adapter.cancel(request) on task cancellation and settle/close workers/iterators.

**ADR06 — conservative context contracts.** Resource checks reuse the existing profile. Native backend config must fit within the request's context cap; original backend token/template accounting remains authoritative. Unified neural requests must match the configured profile context since V3 requests cannot impose a smaller native context independently. Reject a mismatch rather than changing shared model configuration mid-request.

**ADR07 — preserve deployment and dependency boundaries.** No new dependencies, production flags, model weights, checkpoints or migrations. Phase00.6 minimal CPU lock remains the tested profile. Optional deployments, Linux/ARM64, G6 and release gates are not advanced. Production routing defaults remain unchanged until separately authorized Phase09 acceptance.

## Thread, lifetime and compatibility limits

One active call/stream per adapter, nonblocking busy outcome for another. Close/cancel belong to the trusted owner. Unified cancel maps the exact active V4 object to its original request; a different object with identical IDs cannot cancel that delegate. Memory uses existing per-operation SQLite connections/transactions. No copied DB/FTS authority.

Cancellation is cooperative: the token is a shared Event; adapter.cancel also requests native interruption when that request is active. Output is checked before publication and late output discarded. Existing blocking imports/kernels/provider calls are not magically preemptible. Legacy HTTP/Agent lacks a hard end-to-end interrupt (V4-007); a late result is suppressed, not a promise of immediate worker termination. Existing native timeout and resource policies remain in force. Do not reuse/clear cancellation capabilities.

Verified effects are independent of task termination: cancellation after a reported commit retains verification and directs the caller to inspect history. Unknown commit outcomes are never automatically retried. No new wire protocol, authentication system, multiuser ACL, persistent trace database or OS sandbox is claimed.
