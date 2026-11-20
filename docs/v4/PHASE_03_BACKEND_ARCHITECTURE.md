# Phase03 backend architecture

The opt-in service composes the existing RequestCoordinator model route with BackendManager. Production application_session/CoreHost/config flags remain unchanged. Neural output remains unverified text, never a tool authorization or verified effect.

```mermaid
flowchart TD
  A[Trusted configuration and existing BrainRequest] --> B[Existing RequestCoordinator admission and durable claim]
  B --> C[Model-route admission context bound to exact request object]
  C --> D[BackendManager: validate selection / context / resources]
  D --> E[Trusted registry: T1 only by default]
  E --> F[Existing ResourceBudget and exclusive ModelLease]
  F --> G[T1Adapter: pinned NTFS snapshots]
  G --> H[Existing T1Backend / tokenizer / checkpoint loader]
  H --> I[True decoded-text chunks or one buffered response]
  I --> J[Existing bounded events and single terminal settlement]
```

## Ownership and compatibility

One manager owns at most one adapter/model and one active generation. The existing coordinator owns queued/active requests, event buffers, watchdog, interrupt lane, claims and terminal outcomes. The adapter introduces no new Python scheduling threads/executors/child processes; this explicit coordinator uses one existing execution lane plus watchdog/interrupt lane (3threads), and TensorFlow retains its own internal CPU pools. Default queue1/configurable1..16, buffer16/configurable4..64; the existing fail-closed buffer-overflow policy cancels and reserves a terminal event slot. This is not an unbounded push stream or per-token subprocess.

ResourceBudget gains reserve_model/release_model atop the ORIGINAL ModelLease/admit_model logic, with a nonblocking owner guard. Shared governor instances cannot admit two loaded models. Default OS lease also excludes other default local model owners. Tests/probe use isolated QA leases; no production lease or DB changed. Failed cleanup retains adapter/iterator/lease references; a new request cannot replace unsettled work. Cleanup and native cancellation claim ownership atomically under a short control lock, then run foreign methods outside it.

The model-route ContextVar is installed only after existing request/identity/project/resource/claim/lifecycle admission. Manager and concrete T1 adapter require the exact admitted BrainRequest object. Matching metadata/ID alone is not a grant. This is a trusted Python boundary, not protection against hostile in-process code importing private helpers. Direct legacy interfaces remain for compatibility; the new service offers no unprotected shortcut or tool execution method.

The registry is explicitly constructed in trusted Python; TOML cannot install/register/import a provider or change approved_root. Default only t1. Existing Qwen/native/legacy/auto callers continue using their original interfaces; SHALINI-only selection never silently substitutes them. The new opt-in factory backend_runtime(config,claims,project_id,...) returns the existing coordinator plus manager for explicit integration. Actual generated-weight tests exercise this path, not merely a detached wrapper.

## Decisions

- brain/backends is source code; existing brain/models stores local weights and is affected by model ignore patterns. Do not mix executable plugins into that asset directory.
- Stdlib dataclasses/Protocol/tomllib/ContextVar/Lock plus existing governor suffice. Pydantic, plugin frameworks, a second scheduler/ledger and a new inference engine were rejected as unnecessary.
- Reuse T1Backend and transformer.experiment.load_checkpoint, preserving checkpoint bytes/tokenizer/weights. No training, format conversion, model intelligence simulation or third-party downloads.
- Native NTFS ancestor pinning/final-name/reparse/hardlink checks are reused from WindowsWriter without calling its mutation/transaction methods. Identical bytes are staged privately to close source path/digest TOCTOU before original loader reopens them.
- Registry caps define the adapter's maximum envelope; configuration must fit the approved manifest and governor. Only the actual25,824parameter checkpoint has new genuine inference evidence; not every allowable research architecture is performance-certified.
- T1 state is not disposable: TensorFlow import/kernels/unload may stall. Retain one bounded owner under Phase02 rather than invent thread termination or put grants/DB/model state into killable workers.
- Production routing/GUI migration belongs to separately authorized rollout. This phase creates an exercised explicit model service, not Phase09 interface changes or Phase04 memory work.

Source: contracts/model_backend.py; backends/registry.py, manager.py, t1.py; lifecycle_runtime.py model-route bridge; resources/budget.py owner reservation; failure_policy.py classification. Exact paths/hashes are in PHASE_03_STATIC.json.
