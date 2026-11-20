# Versioned backend contracts

Protocol is exactly shalini.model/1; unknown versions fail backend_protocol_mismatch. Existing shalini.brain/1 and shalini.lifecycle/1 ABIs remain unchanged.

| Type / source | Contract |
|---|---|
| model_backend.BackendIdentity | Frozen backend_id<=48identifier chars, explicit t1/qwen family, SHALINI ownership flag consistent with family, exact protocol. Registry code is trusted; metadata is not authority |
| BackendCapabilities | Frozen actual supported text_generation/CPU-only, max context/output, native incremental text, cooperative cancellation and separate native_abort flag. T1:1024/128upper envelope, streaming true, cooperative true, native_abort false |
| GenerationParameters | Frozen exact positive integer output<=128, finite temperature0..5, integer seed0..2^31-1; bools rejected. No top_p/top_k/tool/multimodal options silently accepted |
| GenerationRequest | Frozen original RequestMetadata, immutable tuple of role/content tuples, task/version/context/streaming flag and parameters.1..8messages, total<=16384characters, context<=1024; actual UTF-8+BOS/newline/output budget checked before load and again with native tokenizer |
| GenerationChunk | Frozen monotonic sequence starting0, bounded text, explicit buffered flag. True T1 native stream emits decoded UTF-8 fragments, not guaranteed one token/chunk. Buffered mode emits exactly one buffered chunk |
| BackendAdapter Protocol | load(request,check), stream(generation,request,check), cancel(),close(). Framework-independent; existing T1 native interface remains the concrete delegate |
| BackendHealth | Frozen UNINITIALIZED/INITIALIZING/READY/BUSY/FAILED/STOPPING/STOPPED/UNSETTLED plus registered/artifact_validated/loaded/inference_verified and last measured resources_available. Registration alone never READY. Successful load is distinct from successful inference |
| registry.BackendConfig | Frozen trusted absolute approved_root plus relative artifact, pinned manifest SHA256, backend selection, context/output/sampling/threads/load/generation/cleanup/queue/buffer limits. TOML has only [backend], root passed separately by trusted caller; unknown fields/import/device/plugins rejected |
| Existing BrainResponse/StreamEvent | Same trusted metadata, requested/actual backend and pinned model version; model text unverified; structured safe errors, no new effect/grant semantics |

BackendConfig defaults: t1, context1024/output128, temperature0/seed0, native streaming,2threads, load/generation120s (also bounded by original request), cleanup observer5s, pending1/buffer16. CPU thread ceiling is further constrained by governor; default LOW-END2. Concurrent generations/loaded models are conservatively fixed at1, no extra model workers; higher concurrency is rejected until separately reviewed. Generation requests may choose a smaller explicit output budget; limits are rejected, never silently security-clamped. Larger/other pinned T1 checkpoints may require smaller explicit context or separately revised architecture/resource bounds.

External TOML boundary:

```toml
[backend]
backend_id = "t1"
artifact = "t1-phase06-disjoint"
manifest_sha256 = "fa8fcee80d4b7962d4c25b27208e0bd647f09a4a963ec1b29328d034d8eb8b24"
context_tokens = 1024
max_output_tokens = 128
temperature = 0.0
seed = 0
streaming = true
threads = 2
```

Pass an approved local checkpoint parent Path separately, then explicitly call backend_runtime(settings,existing_claims,project_id). Submit through runtime.submit(existing_request,route='model',stream_tokens=True). Matching request ID alone cannot invoke manager/adapter directly. Shutdown runtime first, inspect its report, then close manager and inspect typed health. Do not call close blindly as proof of hard interruption.

Streaming reuses existing lifecycle sequence/identity/backpressure/terminal validation; late/cancelled output is checked before publication. Output characters are additionally bounded by requested T1 byte-token budget. Failed partial output remains failed/unverified; no success fabricated after a stream/cleanup failure. Current bridge does not publish token usage: native streaming exposes no final usage; chunk count/character length are not tokens. Native buffered token counts shown in the separate probe are ORIGINAL backend measurements, not inferred stream usage.

Typed errors reuse ContractError/ErrorInfo/failure_policy: backend_not_found/not_allowed/protocol_mismatch, invalid_backend_config/generation_request, unsupported_capability, model_admission_required, context_limit_exceeded, model_artifact_missing/invalid, model_load_failed, backend_initialization_failed/crashed, resource_limit, cancelled/deadline_exceeded/generation_timeout, stream_interrupted and backend_shutdown_incomplete. Policies provide safe message/severity/retry/cleanup; unknown faults become backend_crashed. Diagnostics retain at most4causal class categories without exception messages, paths/prompts/keys/grants. Manager propagates asyncio.CancelledError through finally cleanup; the existing coordinator still owns safe logical terminal settlement.

See tests/test_v4_backends.py for immutable/config/registry/admission/capability/resource/stream/recovery compatibility checks. No new mandatory dependencies or public legacy signature changes except backward-compatible optional owner reservation in ResourceBudget.
