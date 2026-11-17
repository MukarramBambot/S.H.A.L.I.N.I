# SHALINI Brain V3.1 Phase 06 acceptance

Baseline `825c37c0df6691738fae5b0c2de4800e46ffcaa5`. Phase 06 retains Brain Core, SQLite, TOON, CodeCache, Qwen and the existing defaults. The original local T1 reference checkpoint was preserved. The new 48-step checkpoint is available locally at `brain/data/checkpoints/t1-phase06-disjoint` under the existing Git ignore rule.

## Work packages

| Package | Evidence |
| --- | --- |
| 06.1 Architecture audit | Inspected the locally trained reference, backend selection, earlier security and lifecycle evidence, and all four text launchers. Reproduced the 115-test baseline with 114 passes and one permission skip. |
| 06.2 Backend contract | The existing interface now exposes text tokenization, exact counts for neural backends, capabilities, cancellation, load metrics and generated model identity. Text responses identify the actual model. |
| 06.3 Tokenizer | Round trips passed for Unicode, whitespace, empty input and null bytes. Invalid, boolean and fractional IDs were rejected. Mandatory BOS, UTF-8 bytes and newline separators are included in exact budgeting. |
| 06.4 Transformer | Tensor shape and context checks, rotary position checks, causal prefix invariance, finite gradients, NumPy scaled attention reference and residual identity exercised the existing topology. |
| 06.5 Training and recovery | CPU training lowered loss. Termination after an actual step-25 update left the published step-24 checkpoint intact. Recovery matched the continuous run byte for byte. |
| 06.6 CPU inference | The isolated T1 terminal executed nine model sampling calls in one recorded generation, using the custom TensorFlow model. The cancellation probe returned in 30.4 ms, a new request generated text, and unload discarded model references. |
| 06.7 Brain Core | T1 used the shared Core, supplied the right project fact in 510 prompt tokens, excluded a conflicting fact from another project and marked its neural response unverified. A typed Phase 04 task independently verified 42. |
| 06.8 Capability | T1 scored 0/5 and Qwen scored 3/5 on independent instructions, arithmetic, multi-step reasoning, logic and code examples. Both retrieved the correct memory fact. |
| 06.9 Security and resources | Exercised corrupt checkpoints, unexpected array layouts, untrusted instructions, strict authorization, project isolation, cancellation and resource accounting. |
| 06.10 Release | This report records the seven gates, real application checks, actual hardware and remaining limits. |

## Architecture and checkpoint

T1 has 25,824 trainable parameters, 258 token IDs, one decoder block, hidden width 32, FFN width 64, two query heads and one grouped KV head, head width 16 and a context limit of 1,024 positions. The existing implementation uses learned byte embeddings, RoPE, causal scaled dot-product attention, pre-RMSNorm, SwiGLU, residual connections, a final RMSNorm and an untied output projection. TensorFlow and Keras provide CPU tensors, layer initialization and autograd. There is no pad token. The training batches use fixed length within each split. The tokenizer uses IDs 0–255 for UTF-8 bytes, 256 for BOS and 257 for EOS. Unicode has a byte representation without an unknown ID. Generation stops at EOS, the configured output limit, timeout or cancellation. Temperature zero is greedy. Sampled requests can supply a seed. Invalid generated UTF-8 and display control bytes become replacement characters.

V2 checkpoints contain a bounded JSON manifest, versioned tokenizer and uncompressed NumPy weight and optimizer archives. The loader verifies SHA-256, expected names, array layouts, finite numeric values and model limits. Archive loading does not invoke pickle. Digests provide integrity and an artifact identity. They do not authenticate a checkpoint publisher. V1 migration compatibility is limited to the pinned reference artifacts. The legacy HDF5 weights are loaded from a temporary copy of the verified bytes. New checkpoints publish by same-parent directory rename. Resume restores Adam moments and the optimizer iteration that drives the learning-rate schedule.

## Training and reproducibility

Seed 117, Adam with global gradient norm 1, learning rate 0.004 with exponential decay by 0.5 every 64 steps. Training repeats `abcd`, `bcda`, `cdab`, `dabc`; validation repeats `abdc`, `bdac`, `dacb`, `acbd`. Each cycle repeats four times and each sequence includes BOS and EOS. No exact strings overlap across splits. All data are generated in source. The held-out cycles share the alphabet, so this is a controlled distribution-shift test of a tiny model. Private memory, journals and conversations were outside the dataset.

| Step | Training loss | Held-out loss |
| --- | ---: | ---: |
| 0 | 5.6470 | 5.6731 |
| 24 | 0.7699 | 2.8576 |
| 48 | 0.2477 | 3.6436 |

Held-out loss rose from step 24 to step 48 as the model fit the training cycles more closely. The step-48 model hash was `a9802b5dcc1e859044e23a01990338224f024e6e7bea2d2b06a1469d40eb4abf`. A killed process completed one optimizer update after the step-24 checkpoint. No partial destination was published. Restarting from step 24 reproduced both final archives exactly. Unsaved updates are recovered by recomputation from the preceding checkpoint.

```powershell
python -m brain.transformer.experiment "$env:TEMP\t1-step24" --steps 24 --seed 117
python -m brain.transformer.experiment "$env:TEMP\t1-step48" --steps 24 --resume "$env:TEMP\t1-step24"
python -m tests.phase06_model_acceptance --t1 "$env:TEMP\t1-step48"
python -m tests.phase06_model_acceptance --gguf brain/models/qwen2.5-coder-0.5b-instruct-q4_k_m.gguf --llama-server brain/models/llama-runtime/b12359/llama-server.exe
```

## Backend selection and security

Set `BRAIN_CORE_ENABLED=True` and `BRAIN_CORE_BACKEND` to `t1`, `qwen`, or `auto` for the text launchers. T1 uses `BRAIN_CORE_T1_CHECKPOINT`. Qwen uses `SHALINI_GGUF_MODEL` and `SHALINI_LLAMA_SERVER`. The repository's opt-in and tool-only defaults were preserved. Auto prefers T1 and may switch to configured Qwen on a T1 startup failure before any request is executed. Cancellation, generation errors, context overflow and bad model answers do not initiate fallback. The terminal displayed the fallback and the completed task checkpoint recorded requested mode, actual backend, model identity and reason. Explicit T1 failure produced an error even with Qwen configured. Explicit Qwen and Auto-with-valid-T1 both generated through the requested route.

For offline verification, the real terminal ran from a staged source tree containing the V2 checkpoint and no GGUF or llama.cpp executables or DLLs. Both Qwen paths pointed to absent files. Python audit hooks rejected attempts to access llama artifacts, connect to sockets, resolve DNS, send datagrams or start a subprocess. A control connection was denied, generation made no forbidden calls and the test process had no children. This was execution-path isolation inside a disposable Python process. The host firewall was outside the test.

The strict writer remains behind explicit typed request and consent. Neural output stays separate from trusted task results. Unit and application regression probes replayed malicious memory, proposed tool calls and cancelled writes in disposable roots. Verified terminal task inspection never repeats the completed action.

## Independent capability and performance

| Backend | Instruction | Arithmetic | Multi-step | Logic | Coding | Memory supplied / correct |
| --- | --- | --- | --- | --- | --- | --- |
| T1 | Fail | Fail | Fail | Fail | Fail | 1/1 / 0/1 |
| Qwen | Pass | Pass | Fail | Fail | Pass | 1/1 / 1/1 |

T1 replied `cdadabcdabcd` to the instruction probe and emitted EOS immediately on arithmetic. Qwen answered `12` when the expected multi-step answer was `9` and answered `No.` to the logic probe. It generated a Python function whose AST matched the expected multiplication. The evaluator never executes model-generated code. These are small fixed samples, not estimates of general capability. Token counts include EOS when emitted. The T1 first-token metric includes EOS-only first steps.

| Measurement | T1 | Qwen reference |
| --- | ---: | ---: |
| Cold Core start on capability run | 6.22 s | 1.89 s |
| Warm T1 checkpoint reload | 0.321 s | — |
| First model token, five prompts | 15.6–34.9 ms | 108.2–241.4 ms |
| Generated tokens per second, five prompts | 43.6–59.7 | 60.1–70.4 |
| Peak working set | 473,448,448 bytes for Python | 628,563,968 bytes for the llama.cpp child |
| CPU during capability run | 101.2% | 382.4% |

Windows 11 Home Single Language build 26300, Intel Core 5 210H with 12 logical processors and 16,788,951,040 bytes RAM. The runtime was Python 3.14.4, TensorFlow 2.22.0rc0 and NumPy 2.4.4. CPU percentages use one logical core as 100%. Token sizes differ across models. T1 used a two-thread inter-op and four-thread intra-op TensorFlow cap for the benchmark. KV caching was deferred because this milestone measures the full-prefix baseline and preserves model compatibility. TensorFlow may retain allocator pools until process exit. No target i3/8 GB measurements were made.

## Real application acceptance

| Test | Observed evidence |
| --- | --- |
| A T1-only cold start | The terminal booted from the isolated V2 checkpoint and reported SHALINI-T1. |
| B Genuine transformer generation | Observed nine calls to the existing T1 autoregressive model in a real terminal generation. |
| C Tokenizer | Empty input, whitespace, Unicode, invalid IDs, exact serialization and native context overflow passed verification. |
| D Training | Measured loss, finite gradients and changed weight archives on bounded synthetic data. |
| E Recovery | Terminated a live training process after update 25 and recovered bit-identical model and optimizer archives at step 48. |
| F Cancellation | Cancelled active isolated T1 work in 30.4 ms, then generated successfully on the same backend. Verified model references were released at unload. |
| G Backend selection | Explicit T1 and Qwen generated independently. Auto used T1 with a valid checkpoint and switched to Qwen with a missing checkpoint. |
| H Fallback transparency | The live terminal labeled Qwen as the Auto fallback. The SQLite terminal checkpoint recorded `t1_startup_failed`. |
| I Memory | Both models received the correct reopened project fact, with another project's conflicting fact excluded. T1's answer was incorrect. |
| J Task lifecycle | The isolated terminal ran a typed workflow and verified 42. Native authorization, source isolation and no-replay assertions ran in the regression suite. |
| K Independence | The disposable runtime contained no Qwen model, llama.cpp executable or DLL, and rejected outbound network and subprocess attempts. T1 generated without any fallback or child process. |
| L Terminal | Actual `main` input exercised remember, recall, generation, a verified workflow and clean exit. |
| M GUI | App-native controls opened Dashboard, HUD and Overlay. All rendered T1 output and remained responsive enough to inspect loading while inference was active. Closing each recorded a single `CANCELLED` terminal stage and unloaded T1. Startup-to-first-render took 18.8, 42.3 and 24.6 seconds respectively. Earlier probes with shorter QA deadlines timed out. |
| N Resources | Recorded startup, latency, throughput, CPU, peak RAM and cancellation on the development host. |
| O Regressions | See the release verification below. |

## Release verification

| Gate | Evidence |
| --- | --- |
| G1 Architecture integrity | Pass. Verified vocabulary, numerical attention, residual behavior, forward inputs, backward gradients and exact context constraints. |
| G2 Genuine execution | Pass. True T1 execution in the isolated terminal. Pinned local V1 checkpoint also loaded and greedily generated `dabc`. |
| G3 Training and recovery | Pass. Measured holdout and training losses, interrupted live process, and matched uninterrupted weights and optimizer state byte for byte. |
| G4 Brain Core integration | Pass. Real explicit and Auto routing, shared project memory, typed workflows and all text surfaces. |
| G5 Honest capability evaluation | Pass. Five fixed prompts and one memory fact per backend, with scores and failure cases reported separately from retrieval. |
| G6 Security and resources | Pass in the tested scope. Bounded numeric checkpoints, model-output authorization, project isolation and cancellation. |
| G7 Release evidence | Pass. Real terminal and GUI tests, reproducible evaluator, measured performance and final regression. This report and the verification record are included in the release commit. |

The final regression ran 118 tests with 117 passes, zero failures and one skip for Windows symlink creation error 1314. The native junction test and all six rebrand checks passed. An initial regression attempt used a mock object where an `isinstance` check required a class. The test now uses a class that raises if Qwen construction is attempted. The final rerun passed.

```powershell
python -m unittest -v test_brain_v1 tests.test_llama_backend tests.test_brain_task_state tests.test_brain_memory_manager tests.test_shalini_t1 tests.test_brain_computer tests.test_brain_resources tests.test_strict_write tests.test_unified_application tests.test_phase04_workflow tests.test_phase05_memory
python test_rebrand_integrity.py
```

**Phase 07 readiness is READY** for a separately authorized low-end performance milestone. Cold GUI startup, TensorFlow allocator cost, full-prefix inference and the i3/8 GB measurements remain open optimization work. T1 remains a research model with poor independent language accuracy. Phase 07 and voice development remain deferred.
