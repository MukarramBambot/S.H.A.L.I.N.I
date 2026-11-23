# SHALINI model independence readiness

**Decision — retain Qwen and llama.cpp as the reference.** The V3 Core API can run independently with a trained T1 checkpoint or with neural inference disabled. The current T1 checkpoint does not meet useful language or coding requirements. The shipped legacy text and voice entry points still use the older Agent or Orchestrator.

| Question | Audit result |
| --- | --- |
| Can SHALINI start without llama.cpp? | **Yes for V3 Core.** A fresh T1 process and a tool-only process started with no GGUF environment variables and an invalid llama-server path. This verifies runtime non-use. A clean install on a host without the assets was not performed. |
| Can it generate tokens from T1 alone? | **Yes.** Fresh training produced local artifacts. Fresh inference loaded those artifacts and returned `cdabcdabcdab` for `ab` using greedy decoding. |
| Can it execute useful tasks without Qwen? | **Yes for deterministic operations.** It calculated `42`, read persisted project knowledge, used the approved time tool and verified a caller-supplied patch in a disposable test project. |
| Can it solve real coding tasks with its own model? | **No evidence.** The direct coding probe was wrong. Core's two retrieved coding requests exceeded the T1 context cap. No model-generated T1 patch reached approval. |
| Does it have an independent inference interface? | **Yes.** Both backends implement `InferenceBackend` and report distinct execution modes. T1 performs CPU forwards itself through the TensorFlow-backed SHALINI model and loads no Qwen weights. |
| Which third-party dependencies remain? | Python, SQLite and Windows are used by the tested system. T1 requires TensorFlow/Keras, NumPy and HDF5 support via h5py. psutil supplies telemetry. The action adapter uses Win32. The broad `requirements.txt` does not pin or declare the complete research stack. Legacy Agent paths can still use Ollama and configured cloud providers. |
| What prevents removing Qwen? | T1's corpus and fixed byte vocabulary were intended to verify mechanics. Real language quality, coding, context adaptation, fresh-install reproducibility and OS-enforced offline operation are unresolved. Main/voice routing retains the legacy integration. |
| What must pass first? | Agree on acceptance thresholds, run a held-out capability suite, verify deployment without optional runtime assets and collect target-hardware and OS-isolated evidence. |

## Controlled comparison

Each backend received the same single-user messages with temperature 0 and a 32-output-token cap. Exact strings, exact simple ASTs and a conservative ordered planning rubric were used. Fences around a JSON proposal violate that probe's JSON-only requirement. The tiny sample and output cap limit conclusions.

| Direct model probe | T1 | Qwen |
| --- | --- | --- |
| Animal that says meow | Fail, `b` | Fail, `Dog` |
| Exact instruction `READY` | Fail | Pass |
| Neural arithmetic, 6 × 7 | Fail | Pass, `42` |
| Python square function | Fail | Pass, recognizable function in a code fence |
| Corrected subtotal function | Fail | Fail at 32 tokens, text described multiplication but ended before a function |
| Three ordered planning steps | Fail | Fail at 32 tokens, stopped before a complete plan |
| JSON-only proposed time tool | Fail | Fail strict JSON-only, proposed correct tool inside fenced JSON |

That is **T1 0/7** and **Qwen 3/7** by this rubric. The deterministic arithmetic result was a separate Core route, and neither the direct model's proposal nor a fenced response triggered a tool. The [full audit](SHALINI_FULL_SYSTEM_AUDIT.md) reports a separate, longer-budget coding test and the deterministic patch fixture.

## Proposed release gates

- Use the same held-out inputs and comparable output budgets for both backends. Include at least 50 language/instruction cases and at least 30 small repositories with hidden tests. Agree on Qwen-relative scores and minimum absolute scores before tuning. A candidate should achieve at least 90% of Qwen's measured score **and** pass at least 70% of the coding tasks, with no test regressions or unauthorized actions.
- Prove independently that the intended CLI and applicable product entry points work with Qwen assets, Ollama, llama.cpp and cloud keys unavailable. Record execution mode and require zero external egress during isolated runs.
- Set a target-machine budget before testing. An initial candidate gate is one loaded model, no more than the ECO 1,800 MiB process budget, measured working-set headroom while a normal workload runs, and measured p95 latency and responsiveness reported alongside correctness.
- Verify tokenizer, checkpoint and dependency integrity from a clean installation. Exercise failure recovery, action denial, rollback, and deterministic routing with and without a neural runtime.
