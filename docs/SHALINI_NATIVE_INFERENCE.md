# SHALINI Brain V2 native inference

Configure the native runtime and weights from PowerShell after verifying the publisher digests. Keep the Windows executable and the runtime DLLs together.

```powershell
$env:SHALINI_LLAMA_SERVER = (Resolve-Path "brain/models/llama-runtime/b12359/llama-server.exe").Path
$env:SHALINI_GGUF_MODEL = (Resolve-Path "brain/models/qwen2.5-coder-0.5b-instruct-q4_k_m.gguf").Path
$env:SHALINI_GGUF_SHA256 = "1d9614638d18024d0fbb36575a15f1302a3adf044df10345688ec4f6e1c4ff32"
```

```python
from brain.core import ShaliniBrainCore

core = ShaliniBrainCore(project_id="sample")
try:
    print(core.status()["inference"])
    core.index_repository(r"D:\path\to\project")
    print(core.ask("Fix the subtotal bug and suggest a test.")["response"])
finally:
    core.close()
```

The Brain Core native entry point uses a private loopback llama-server process in offline mode with one CPU model. ECO starts with four threads, a 2,048-token context and no more than 256 output tokens. The backend tokenizes the model-formatted prompt before generation. An overlong request needs a shorter prompt or lower output budget. Close a partially consumed stream. Cancellation and timeout stop the child, so reload the model before the next native request. A configured startup failure appears as `UNAVAILABLE` with an error in `status()`.

Reindex after external source edits. The response and plan are advisory. To apply a one-file replacement, review the exact path and edit, collect approval, and call `apply_reviewed_replacement` with an approved flag and a verification function supplied by the caller. A failed verification rolls back the edit. A successful verification retains the backup and indexes the finding in the project store. Resolve an existing backup before applying another reviewed patch to the same file.

Use `BrainBenchmark.run_native_benchmark(core.backend, prompts)` after load for first-token latency, native throughput and server process resources. Run each thread/context configuration with a freshly loaded model. The benchmark helper requires a live native child process. It does not score coding success.

## Verified artifacts

| Artifact | Published download | Publisher SHA-256 |
| --- | ---: | --- |
| [Qwen2.5-Coder-0.5B-Instruct Q4_K_M, Apache-2.0](https://huggingface.co/Qwen/Qwen2.5-Coder-0.5B-Instruct-GGUF/blob/bf1da6c/qwen2.5-coder-0.5b-instruct-q4_k_m.gguf) | 491 MB | `1d9614638d18024d0fbb36575a15f1302a3adf044df10345688ec4f6e1c4ff32` |
| [llama.cpp b12359 Windows x64 CPU](https://github.com/ggml-org/llama.cpp/releases/expanded_assets/b12359) | 23.9 MB | `837c1655e87df3b66989f4be33a792a1399c785bf259038dc75c900096683e69` |

The two downloads totaled 516,497,573 bytes. The model and runtime files are under the ignored local `brain/models/` tree. The runtime directory was extracted from the verified CPU ZIP. The source archives were inspected in place. The llama.cpp snapshot vendors GGML, and the Qwen source ZIP contains no discovered GGUF, safetensors or BIN weights.

Run the full thread and context matrix with the live model.

```powershell
python -m brain.inference.native_benchmark $env:SHALINI_GGUF_MODEL $env:SHALINI_LLAMA_SERVER --sha256 $env:SHALINI_GGUF_SHA256
```

See the [native evaluation](SHALINI_NATIVE_EVALUATION.md) for real inference, measurements, and the limits of the coding and offline checks.
