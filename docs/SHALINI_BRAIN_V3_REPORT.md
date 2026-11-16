# SHALINI Brain V3 development report

## Architecture

Brain Core owns one live task per instance and uses the existing cognitive controller, inference interface, CodeCache, task planner and SQLite store. Language tasks have ten durable stages, one model pass, at most one caller-selected read-only tool, a bounded output budget and a deadline. Direct arithmetic, file reads and lookups can work in tool-only mode. The checkpoint log stores stage and failure metadata without prompts or tool arguments. After restart, a caller can inspect the last durable stage and decide whether to submit a fresh task. Incomplete actions are never replayed automatically.

The reviewed one-file replacement path checks scope, matching source and Python syntax, then uses caller-supplied tests. False verification rolls back and records a fingerprint so the same failed change against unchanged source can be rejected. A successful verification follows the existing CodeCache refresh and project finding path. Caller-supplied test callbacks must be trusted and bounded by the caller.

## Memory

The typed project memory manager stores episodic, semantic and procedural records in the existing SQLite database. Working context stays in the bounded recall operation. Records have provenance, timestamps, verification state and optional task IDs. Only explicitly verified records enter the prompt retrieval index. Corrections, deletion, transactional JSON import and FTS rebuilding were verified using disposable stores, including reopen and cross-project isolation. The index can be rebuilt from committed records. General database disaster recovery and additional portable preference or identity formats remain open.

The original `brain/data/a.toon`, its backup and the new `brain/data/toon/a.toon` have identical SHA-256 `fb20661a59418c0147c347b1a8ba5f7277cb220d502021e098adc221f46b1e3d`. The resolver uses the new path when present and the original on older layouts. Migration validates the legacy schema, refuses a differing destination, and keeps the source.

The measured Qwen tokenizer counted 68 TOON tokens, 68 compact JSON tokens and 62 plain-text tokens for the same one-record fixture, with the same ID, category, title and summary fields. This sample is too small to justify changing the existing TOON default. SQLite `quick_check` returned `ok` on the disposable store.

## Neural audit and T1 experiment

The original T1 already had embeddings, causal grouped-query attention, RMSNorm, SwiGLU, residuals and an output projection. Its attention described RoPE but did not apply rotary positions. This increment added the rotation and computes attention scores and softmax in float32. Tests cover per-layer gradients, rotary norm preservation, causal isolation from later tokens, Unicode round trips, checkpoint reload, optimizer resume, generation and Core integration.

| T1 measurement | Observed value |
| --- | --- |
| Configuration | 1 decoder block, width 32, SwiGLU width 64, 2 query heads, 1 KV head, 258 vocabulary entries |
| Parameters | 25,824 |
| Dataset | Generated cyclic ASCII pattern, 4 training repeats and 6 held-out repeats, seed 117, no external corpus |
| Actual training | 48 optimizer steps, 10.05 s, 349.12 MiB process peak |
| Training cross-entropy | 5.6470 → 0.2477 |
| Held-out cross-entropy | 5.6407 → 0.5271 |
| Startup | 7.16 s with first TensorFlow import, 1.16 s for checkpoint loading after imports |
| CPU inference | Prompt `ab`, output `cdabcdabcdab`, 12 generated tokens, 21.5 tokens/s |
| First token and RAM | 0.065 s, 363.79 MiB Python process peak |

The held-out split tests repeat length on the same synthetic pattern. The fixed byte tokenizer is reversible and versioned. It has no learned vocabulary. Checkpoints persist model weights, optimizer state and tokenizer configuration. Use the T1 backend explicitly with `ShaliniBrainCore(t1_checkpoint=...)`. Direct inference uses TensorFlow on CPU and has no llama.cpp dependency. Cancellation and timeouts are observed between forward passes. Generation stops at EOS or the output cap. The model has no demonstrated language or coding competence.

```powershell
python -m brain.transformer.experiment brain/data/checkpoints/t1-v3-repro --steps 48
python -m brain.transformer.experiment brain/data/checkpoints/t1-v3-resumed --steps 2 --resume brain/data/checkpoints/t1-v3-repro
```

Qwen remains the production reference. A V3 smoke run produced 24 genuine Qwen tokens at 65.6 tok/s, with 1.23 s startup and 0.52 s to first token. The T1 and Qwen prompts and tokenizers differ. Their measured rates describe individual runs and do not measure relative model quality. Hardware was Windows 11 build 26300, Intel Core 5 210H with 12 logical CPUs, and 16 GB RAM. The earlier Qwen matrix supports retaining ECO at four threads and a 2,048-token context on this host. The i3/8 GB machine and integrated GPU were unavailable for evaluation.

A separate live recall test produced 14 Qwen tokens and measured a 597.52 MiB child process peak.

## Optional Windows control and resource guard

The optional Windows adapter supports explicit selection of one top-level window and activation of one enabled, unambiguous native button on an executable-and-button allowlist. The approval binds process and window identity, original title, desired title change and a short expiry. It is single-use and rate-limited. Cancellation and emergency stop prevent pending dispatch. An in-flight native call cannot be recalled. Auditing records authorization IDs and outcomes without keystrokes or window contents. A hidden disposable Win32 window verified the click and title transition. Policy fixtures covered wrong windows, cancellation, emergency stop and approval. Free-form mouse or keyboard input, screenshots, and arbitrary desktop commands are outside the current adapter.

The resource guard checks working set and available host RAM before generation and model load, and exposes background-work eligibility. ECO defers background work. Target-hardware responsiveness, iGPU acceleration, KV caching, quantization and optional N6 ranking, classification or screenshot networks remain evaluation work. No additional model or dataset was downloaded.

## Evaluation boundary

The 0.5B coding-quality and OS-isolation gaps from V2 remain open. Live Qwen and T1 tests exercised local inference. Disposable integration tests exercised approval and rollback. They do not establish a successful model-generated coding patch under OS-enforced isolation. The next milestone is to run the same coding and resource suite with OS networking disabled on the target hardware.

The final regression run passed 33 Brain, memory, neural, desktop and governor tests plus all six rebrand checks.

```powershell
python -m unittest test_brain_v1 tests.test_llama_backend tests.test_brain_task_state tests.test_brain_memory_manager tests.test_shalini_t1 tests.test_brain_computer tests.test_brain_resources
python test_rebrand_integrity.py
```
