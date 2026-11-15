# SHALINI Brain V2 native evaluation

## Acquisition and activation

Verified 516,497,573 bytes against both publisher SHA-256 digests in the [setup guide](SHALINI_NATIVE_INFERENCE.md). Qwen is Apache-2.0 and llama.cpp is MIT. The GGUF contains 291 tensors, Qwen2 architecture, Q4_K_M tensors, GPT-2 BPE with Qwen2 pre-tokenization, and an embedded chat template. The executable identified as Windows x64 PE (0x8664). The running process loaded GGML's Alder Lake CPU variant and bundled OpenMP. Measurements were on a Core 5 210H with 8 cores, 12 logical processors, about 16 GB RAM, and Windows 11 build 26300. The i3-1215U/8 GB target was unavailable.

Brain Core reported `GGUF_NEURAL`. A smoke test evaluated 36 prompt tokens and predicted 24 output tokens at 73.3 tokens/s with a 0.218 s first token. A 12-token request streamed in 12 chunks. An overlong templated request failed before generation. Cancellation interrupted a live stream. A 100 ms deadline interrupted a request and the child exited with code 1. A normal close reaped the child.

## Measured CPU matrix

Each row averages two fixed prompts with prompt caching disabled and a 128-token output cap. First load starts a fresh process. Reload starts another process after both prompts. The Windows filesystem cache was left intact, so disk-cold startup is unmeasured. CPU is the native process percentage summed across logical CPUs. Available RAM is the lowest observed sample and includes other host activity.

| Threads | Context | Load (s) | Reload (s) | First token (s) | Prompt tok/s | Output tok/s | Peak child MiB | Available MiB | CPU % |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 1,024 | 0.62 | 0.64 | 0.53 | 100.1 | 29.8 | 579.92 | 1,778.26 | 96.2 |
| 2 | 1,024 | 0.61 | 0.61 | 0.28 | 201.7 | 56.1 | 579.70 | 1,725.62 | 196.7 |
| 4 | 1,024 | 0.62 | 0.64 | 0.25 | 230.3 | 67.9 | 580.42 | 1,685.55 | 397.6 |
| 6 | 1,024 | 0.62 | 0.63 | 0.20 | 261.6 | 71.7 | 581.73 | 2,171.54 | 596.8 |
| 1 | 2,048 | 0.64 | 0.64 | 0.51 | 102.1 | 29.9 | 592.15 | 2,087.48 | 96.8 |
| 2 | 2,048 | 0.64 | 0.61 | 0.29 | 195.7 | 54.8 | 592.14 | 2,030.64 | 197.6 |
| 4 | 2,048 | 0.63 | 0.64 | 0.27 | 212.2 | 68.5 | 592.77 | 1,989.84 | 395.8 |
| 6 | 2,048 | 0.64 | 0.66 | 0.24 | 235.4 | 73.4 | 593.15 | 1,727.59 | 586.6 |

Keep ECO at four threads and 2,048 context tokens on the measured host. Six threads added about 7% output throughput and used about 48% more CPU. Start the i3/8 GB evaluation at two and four threads under normal concurrent workloads. Interactive responsiveness was not separately measured.

## Coding exercise and retrieval

A disposable pricing project had a subtotal bug and two fixed tests. Brain Core recalled a project pricing rule and retrieved source and tests from CodeCache. The real model first repeated the buggy addition. Both baseline tests failed. A single test-informed retry at temperature zero added a special case for zero quantity and retained addition elsewhere. Neither proposal qualified for approval. The source stayed untouched and the failure and model/runtime provenance were stored in the disposable database. A separate automated fixture covers approved edits, rollback, and recording verified findings.

The first attempt took 4.58 s through the proposal including startup, with 3.54 s inference. The retry took 5.68 s after loading, including 5.55 s inference and 0.107 s for baseline tests. Peak native RAM during the exercise was 605.87 MiB and Python used about 40 MiB.

llama-server used offline mode and a loopback bind. Python blocked non-loopback connections and DNS with an audit hook, and the native process socket snapshot showed only 127.0.0.1. Windows network adapters remained active and the session lacked administrator privileges. An OS-isolated or adapter-disabled run remains outstanding.

Excluding code chunks from the memory section reduced the fixture's TOON block from 233 to 48 tokens. The same reduced data took 47 tokens in compact JSON, measured by the loaded Qwen tokenizer. TOON remains the current interchange format. Median warm retrieval over 40 trials was 1.80 ms for the SQLite memory context and 15.00 ms for CodeCache on the small fixture.

## Assistant foundation and next milestone

The router classifies language, coding, bounded multi-step coding and unsupported actions. Single-operation arithmetic, explicit knowledge lookup and scoped project file reads run directly. Coding shares the existing controller, CodeCache, memory and reviewed replacement path. The automated suites passed 22 Brain tests and six rebrand checks.

| Capability | Current building blocks | Future interface |
| --- | --- | --- |
| Personal | SQLite project tasks and checkpoints, project lookups and scoped files | Preferences, reminders and local scheduling with explicit caller-controlled actions |
| Development | Repository indexing, bounded plans, proposals, reviewed replacements and verification | A larger coding evaluation suite with approval and test evidence recorded together |
| Business | Deterministic arithmetic and scoped lookup of caller-provided knowledge | Validated record inputs for expense, revenue and inventory reports, with approval for edits |

Keep 0.5B for lightweight assistance and gated coding suggestions. This single coding exercise produced zero accepted fixes in two attempts. A separately authorized 1.5B Q4_K_M comparison is worth testing for correctness. The larger weights are about 1.12 GB, over twice the size of the current weights. Quality, speed, and the working set on 8 GB remain unmeasured. Run a repeatable coding suite on the target machine with one model at a time and OS-enforced offline networking before changing the default. [Official 1.5B artifacts](https://huggingface.co/Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF/tree/main)
