# SHALINI full system audit

Audit date 2026-11-16. Baseline `master` at `e61ebb8`. No production code or Git history was changed. The initial tree contained the untracked GSD machine state and a V2 implementation note. Both were retained.

## Decision

V3 provides a usable local API for deterministic operations, scoped recall, and reference Qwen inference. It can also train, persist and run its own tiny CPU transformer. That checkpoint cannot replace Qwen for useful language or code work. The application-wide offline claim is still blocked. The shipped text CLI and voice integration still use the legacy agent path and its separate model and tool policy.

The audit required disposable inputs, explicit backend selection, fresh process loads, actual generated tokens, hardware-labeled measurements, auditable action approvals and evidence of OS-level isolation for any full offline claim. Unavailable or unsafe live integrations were excluded explicitly. GSD was used to read planned and recorded status, with no completion records changed. The test protocol and exact probes are in the [verification commands](SHALINI_VERIFICATION_COMMANDS.md).

## Git and GSD history

- V1 `1cbf25d` introduced Core, SQLite/TOON, CPU adapter and decoder research. V2 `68ca2f3` and `7b43b58` added model discovery/status and CodeCache. Native backend and Core integration were introduced in `5efe30c` and `4078243`.
- V2 follow-on `b03085f`, `28afa7d`, `40b03f5`, `0e8e7b3` established the live Qwen artifact, CPU benchmark, routing/recall and pending isolation gap. No independent V2.5 tag or GSD milestone was found. V2.5 is treated here as that follow-on.
- All reported V3 commits resolve. `d4a7ac0` scoped the work, `7f09448` added task stages, `e274a30` added typed memory and the TOON copy, `f481514` added the T1 training and inference path, `d609d09` tightened reviewed replacements, `ed94ba5` added native button control, and `e61ebb8` added headroom policy and documented evaluation limits.

## Core and cognition

| Stage | Audited behavior | Evidence |
| --- | --- | --- |
| Understand | Keyword/structured arithmetic router classifies requests; task ID and deadline created | `brain/core.py:95`, `brain/cognition/task_router.py:28` |
| Recall | Scoped committed knowledge enters TOON context | `brain/cognition/reasoning.py:50`, `brain/knowledge/project_memory.py:47` |
| Retrieve | AST/FTS excerpt selection for inferred coding intent | `brain/cognition/reasoning.py:53`, `brain/coding/code_cache.py:236` |
| Plan | Template plan with bounded steps, not a general executor | `brain/cognition/planner.py:49` |
| Authorize | Caller-selected time/system-info only in ordinary Core asks. Separate reviewed patch or desktop API supplies explicit approval. | `brain/cognition/reasoning.py:18`, `brain/cognition/reasoning.py:109`, `brain/computer/controller.py:63` |
| Act and observe | One model call, at most one explicitly selected read-only tool. Stage records outcome metadata. | `brain/cognition/reasoning.py:67`, `brain/cognition/reasoning.py:87` |
| Verify | Ordinary generation checks that response is text. Reviewed writes use caller-supplied checks and rollback. | `brain/cognition/reasoning.py:89`, `brain/cognition/reasoning.py:158` |
| Remember | Core logs stage metadata. Verified edit creates a project finding. Ordinary generated text remains outside verified memory. | `brain/core.py:108`, `brain/knowledge/sqlite_store.py:156`, `brain/cognition/reasoning.py:179` |
| Respond | Returns execution mode and task status. `COMPLETED` means the request returned through the controller. | `brain/core.py:113` |

Ten-stage fixture passed. A separate child exited with code 23 from a mock tool during a real Core task. The parent reopened the disposable DB and got `INCOMPLETE`, with durable stages `UNDERSTAND, AUTHORIZE, ACT`. This proves recovery metadata after a process interruption, with no replay. Model calls have token limits and cancellation, but SQLite and external callbacks do not all share hard interruptible deadlines. No autonomous patch retry loop was observed. The duplicate-failure filter applies to reviewed edits against unchanged source.

`ShaliniBrainCore` is the task authority inside the V3 API. `main.py:24` and `shalini_live.py:39` still construct the legacy `Orchestrator` or `Agent`. Legacy route tests and registry checks passed in isolated fixtures. The two paths have different trust and network boundaries.

## Neural implementation and training

The code owns embeddings, a decoder block with residuals, GQA, causal mask, RoPE, RMSNorm, SwiGLU and the output projection. Existing TensorFlow/Keras layers supply tensor operations, differentiation and optimization. Actual layer gradient, shape, causal suffix invariance and rotary norm tests passed. Keras initializers supply embedding and projection weights; RMSNorm scale starts at ones. Float32 attention score/softmax reduces low-precision risk in the implementation. Training checks gradients for nonfinite values and uses Adam, exponential learning-rate decay and global norm clipping. There is one custom neural model, with no Qwen weight import. [Architecture](../brain/transformer/architecture.py#L10) · [Attention](../brain/transformer/attention.py#L32) · [Experiment](../brain/transformer/experiment.py#L55)

| Fresh training evidence | Observed |
| --- | --- |
| Configuration | 1 layer, hidden width 32, intermediate width 64, 2 query heads, 1 KV head, 258 byte/special tokens, context 1,024 |
| Parameters, CPU steps, seed | 25,824, 48, 117 |
| Local dataset | Four rotations of `abcd`, four repeats for training and six for validation. Four sequences per split, with 68 and 100 next-token targets respectively. |
| Loss | Train 5.647020 → 0.247660. Validation 5.640727 → 0.527066. |
| Duration and peak | 3.07 s inside the training routine, 349.63 MiB peak process RAM. Python module import is outside the timer. |
| Saved artifacts | Model HDF5, optimizer NPZ, JSON config/manifest and tokenizer version |
| Restore | Training process exited. Two later processes loaded the audit checkpoint and both generated `cdabcdabcdab` for `ab` with greedy decoding. |

Exact rows differ in length while sharing the same periodic grammar and repeated substrings. The holdout verifies transfer to a longer version of the synthetic pattern. It supplies no evidence of independent language understanding. Optimizer resume and Unicode tokenizer tests passed. T1 has no KV cache, quantization, learned vocabulary or measured general-language coverage. In the same seven direct 32-token probes, T1 scored 0/7 and Qwen 3/7 under the stated rubric. [Model independence and per-case results](SHALINI_MODEL_INDEPENDENCE_READINESS.md)

## Memory and coding

Disposable SQLite returned `quick_check=ok`, `journal_mode=wal` and `user_version=0`. FTS5 was exercised. Typed episodic, semantic and procedural records, project isolation, update/delete, export/import and index rebuild passed. Working memory is bounded recall assembled at request time. This was a disposable integrity check; the existing user database was left alone. A new process retrieved the `ORCHID` pricing fact and excluded an unrelated project's `DECOY`. Qwen answered `ORCHID` from recalled evidence. T1 received the same context but returned pattern-like text. At 30 warm samples, median context construction was **2.71 ms**. The Qwen tokenizer counted **82 TOON, 81 compact JSON, 75 plain-text tokens** for the same fixture fields.

The original `a.toon`, ignored backup and migrated file each hashed to `fb20661a59418c0147c347b1a8ba5f7277cb220d502021e098adc221f46b1e3d`. Of the proposed portable data files and subdirectories, only `a.toon` is tracked under `brain/data/toon`. The resolver has a unit test but no current Core consumer. SQLite is authoritative for mutable V3 memory. The legacy agent has its own memory system. [Memory manager](../brain/knowledge/memory_manager.py#L29) · [Resolver](../brain/knowledge/migrations.py#L39)

The deterministic coding fixture began red. It returned `APPROVAL_REQUIRED`, then the fixture driver approved a supplied multiplication patch. The same tests passed, the result was indexed, and a reopened Core retrieved it. The sequence took **0.36 s** including test invocations. This verifies reviewed editing and retention. The deterministic tool path did not author that patch.

With 24 output tokens, the Qwen first and retry requests stopped in explanatory prose and produced no patch in **3.55 s** combined. T1 failed both Core coding attempts before generation because retrieved content exceeded its byte-token context. In a separate source-only Qwen fixture at 128 output tokens, the first attempt proposed the exact correct AST in **2.24 s** with 85 generated tokens. In the full fixture with test excerpts, the first attempt incorrectly retained addition. One test-informed retry produced the correct function. The harness selected only the exact allowlisted function AST from the generated output, received `APPROVAL_REQUIRED`, and then granted approval as the synthetic caller. Two pre-authored assertions passed and the exact finding ID was retrieved from a reopened database. This took **6.82 s** for the two proposals, approval and verification. Generated test suggestions were ignored. This is one successfully reviewed Qwen fix, with human-style approval simulated in a test harness. General or autonomous coding was not established.

The deleted-file probe found one stale CodeCache symbol after the disposable source was removed and the directory reindexed. [CodeCache](../brain/coding/code_cache.py#L92) · [Reviewed changes](../brain/cognition/reasoning.py#L109)

## Windows control

The native test created a hidden disposable Win32 window and reproduced its expected title change after an explicitly approved button press. Win32 through ctypes implements foreground lookup, process/window identity, title reads, bounded button lookup and dispatch. Mock tests verified wrong-window, denied approval, one-use, cancellation and emergency-stop behavior. The controller has a 30 s preview and 1 action/s limit, a 500 ms adapter timeout request and a 256-entry in-memory audit. Emergency stop prevents pending dispatch; it cannot undo an already-dispatched call. General mouse, keyboard, screenshots, UI Automation and PyAutoGUI are absent from this V3 adapter. Caller-configured allowlists determine allowed buttons. The adapter does not know whether a given caption performs a sensitive operation. [Authorization](../brain/computer/controller.py#L36) · [Win32 adapter](../brain/computer/windows.py#L11)

## Performance and offline status

Windows 11 Home build 26300, Core 5 210H with 12 logical processors, 16,011 MiB OS-visible RAM. Intel Graphics and an RTX 4050 Laptop GPU are installed. All inference measurements were CPU-only. Python 3.14.4, SQLite 3.50.4, TensorFlow 2.22.0rc0, Keras 3.15.1, NumPy 2.4.4, h5py 3.15.1 and psutil 7.2.2.

| Probe | Startup or load | First token | Output | Peak RAM and CPU |
| --- | --- | --- | --- | --- |
| Qwen live, four threads, 2,048 context | Core 1.02 s; child readiness 0.63 s | 0.211 s | 48 tokens at 73.75 tokens/s, prompt 226.81 tokens/s | child 621.24 MiB and 395.8% summed CPU; Python peak 41.52 MiB |
| Native benchmark, two prompts, same setting | 0.63 s load, 0.63 s reload | 0.259–0.277 s | 68.06–72.40 tokens/s | child peak 592.63 MiB, CPU about 398%, minimum sampled free RAM 911.23 MiB |
| T1 warmed short pattern | Core 5.95 s with runtime import; checkpoint build/load 0.57 s | 0.014 s | 12 tokens at 70.75 tokens/s | process peak 564.78 MiB across the T1 probe workload; CPU value was not sampled over a valid interval |
| T1 repeated CPU probe, separate process | Startup including import 9.71 s | See single-pattern probe | 96 tokens in 3.96 s, 24.3 tokens/s | process peak 358.11 MiB, 97.6% CPU, 474.47 MiB host free at sample |
| Tool-only Core | 0.003 s | N/A | Arithmetic `42`, lookup and approved time tool | Python peak 41.51 MiB |

T1 timing reflects a warmed, short byte sequence, so it cannot be compared directly to the earlier 21.5 tok/s cold short run or to Qwen token speed. ECO, BALANCED and PERFORMANCE exist. EXPERIMENTAL is absent. Guards rejected both live models under a deliberate 1 MiB process budget. ECO defers background work through an eligibility flag; no scheduler or hard RSS reservation was demonstrated. Qwen in-flight streaming cancellation unloaded the native server. No disk-cold cache purge, graphical responsiveness, iGPU performance or target i3/8 GB result was produced.

Core Qwen ran with local CPU files, loopback HTTP, `--offline`, `--no-webui` and an ephemeral loopback bearer value. Main isolation probes blocked nonloopback Python connections through an audit hook. The child process and Windows were outside that Python hook. Ethernet and Wi-Fi remained enabled. The session lacked administrator privileges and system firewall rules stayed unchanged. **Application-local operation VERIFIED for the tested Core paths. OS-isolated offline operation BLOCKED.** Legacy routing can reach Gemini, Groq, OpenRouter, Ollama, browser tools and voice providers. No production telemetry test or network capture was performed.

## Security and test quality

- **P0, default entry-point policy.** The legacy agent executes model-selected tools and applies confirmation only where tool metadata requests it. Legacy UTF-8 file reads/writes accept caller paths and overwrite lacks a confirmation flag. Scope and authorize at the tool boundary before wider deployment. [Legacy dispatch](../brain/agent.py#L76) · [File tools](../tools/files.py#L32)
- **P0, subprocess and actions.** The exported `SafeToolRunner` uses prefix matching and `shell=True`; no Core caller was found. Keep it outside model-facing paths or replace it with exact argument policy. Reviewed patch validity currently checks scope and Python syntax, while the callback runs with caller privileges. Bind review to an exact patch, root and test invocation and isolate execution. No shell bypass or real sensitive action was attempted. [Subprocess helper](../brain/coding/patch_engine.py#L84) · [Reviewed patch path](../brain/cognition/reasoning.py#L109)
- **P1, context and provenance.** SQLite imports can carry caller-provided verification metadata. Distinguish trusted import from facts safe to inject into a prompt. CodeCache freshness and token-aware clipping need tests. Add strict lifecycle results for callback exceptions, partial post-write failures and stale context.
- **P1, secret minimization.** The child environment copies most parent variables while filtering llama.cpp-specific overrides. Legacy confirmation prints its argument dictionary. Use an allowlisted child environment and redact sensitive arguments at the logging boundary. No live credential contents were inspected or exposed. [Native child environment](../brain/inference/llama_backend.py#L77) · [Legacy confirmation](../safety.py#L18)
- **Reproduced 33/33 targeted unittest cases, zero failures or skips, and 6/6 rebrand.** The legacy safe subset selected 29 checks with no exceptions, including an intentionally mocked embedding-outage exercise. The suite emitted TensorFlow/Keras runtime warnings and one unclosed SQLite connection warning. Broad discovery is unsafe because some root scripts perform work on import. Legacy live integrations were excluded and are documented in the reproduction report.

## GSD review

The installed CLI reports `v3.0`, **6/8** complete. That count reflects scoped evidence, with incomplete broader acceptance criteria below. Historical V2 offline phase 06 is still open. No GSD completion was advanced during this audit.

| Phase | GSD | Audit recommendation |
| --- | --- | --- |
| 09 Baseline | Complete | Retain. Git and previous baseline checks reproduced. |
| 10 Core | Complete | Retain bounded API scope. Keep application-wide consolidation and durable action recovery open. |
| 11 Memory | Complete | Retain typed persistence and immutable TOON migration scope. Proposed portable layout and versioned recovery remain partial. |
| 12 T1 | Complete | Retain research prototype scope. Genuine generation and training reproduced. Capability readiness failed. |
| 13 Cognition | Complete | Retain reviewed edit scope. General planning, safe execution isolation and autonomous recovery remain partial. |
| 14 Windows | Complete | Retain explicit native Button scope. Broader desktop automation remains unimplemented. |
| 15 Resource | In progress | Keep open. Headroom guards verified; target, scheduling and GPU evidence missing. |
| 16 Evaluation | In progress | Keep open. Integrated local components exercised; target hardware and OS-isolated evidence missing. |

Next milestone is action-policy and test-isolation hardening, followed by token-aware retrieval and an OS-isolated reference run. The [requirements matrix](SHALINI_BRAIN_V3_GAP_ANALYSIS.md) prioritizes the work.
