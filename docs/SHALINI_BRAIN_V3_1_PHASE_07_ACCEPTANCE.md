# SHALINI Brain V3.1 Phase 07 acceptance

Baseline `6000855e69b5889c9d33738efe333e677e966fba`. The development host is a Core 5 210H with 12 logical processors, 16,788,951,040 bytes RAM and Windows 11 build 26300. It has Intel integrated graphics and a discrete RTX 4050. Both benchmark models executed on CPU. The requested i3-1215U/8 GB device was unavailable.

## Implementation

The existing CoreHost serializes requests inside each text process. Phase 07 also leases one local model slot per Windows user through an OS-released lock. A conflicting launcher can continue deterministic commands and reports model contention when neural work is requested. Qwen is supervised by the application and assigned to a Windows kill-on-close Job Object before it is considered ready. The OS closes the job and lease on owner termination. Standalone research adapters bypass Core ownership. Separate OS accounts and externally started model servers have separate ownership.

The existing ResourceBudget estimates 450 MiB for a cold T1 load, 64 MiB when TensorFlow is already resident, or GGUF size plus 128 MiB for Qwen. It checks live available RAM with a 256 MiB reserve and the configured process-tree allowance. These are conservative admission estimates, separate from the observed working set. The LOW-END profile uses two threads, a 1,024-token window, a 128-token general output limit and a 128-token Qwen batch. T1 generation retains its 32-token cap. ECO retains the previous four-thread Qwen settings and a 2,048-token Qwen window. BALANCED and DEVELOPMENT provide opt-in larger budgets. TensorFlow thread limits apply before runtime initialization. An application that initialized TensorFlow beforehand keeps its existing thread pools. Resource checks run before model load and inference, plus bounded samples during decoding. Refusals leave the request retryable. Idle application models are unloaded after the active profile's idle timeout.

The T1 hot path uses one dynamic-shape CPU graph for next-token logits. Greedy selection and sampled decoding share the existing token loop and stop checks. The graph still recomputes the prefix. A stateful KV cache was deferred to avoid an unmeasured change to the decoder and cancellation contract. The unchanged checkpoint, tokenizer and model identity make eager-versus-graph token comparison possible. The first graph invocation incurs tracing cost.

Model files now load on the first neural request from an application, after deterministic routes and typed commands have been tried. The GUI can show actual loading and generating stages through the existing progress channel. First visible output is the completed reply because the text surfaces buffer generation. TensorFlow import and individual numerical operations remain cooperative cancellation boundaries.

SQLite continues to open short-lived connections and remains authoritative. Initialization enables persistent WAL mode. CodeCache skips FTS when a validated direct symbol match already determines the result. It preserves the bounded fingerprint checks, scoped pruning and FTS fallback.

## Reproducing on the target laptop

Use the repository's Windows Python environment with TensorFlow, NumPy and psutil installed. WebView2 and pywebview are needed for Dashboard and HUD. Overlay uses Windows Tk. Use the locally staged Phase 06 T1 checkpoint and the existing quantized Qwen GGUF and llama.cpp release. The runners do not fetch artifacts. Close other SHALINI model clients first. Run while plugged in or preserve the current power state in the returned report. Use a disposable results directory.

```powershell
$out = Join-Path $env:TEMP ('shalini-phase07-target-' + [guid]::NewGuid().ToString('N').Substring(0,8))
New-Item -ItemType Directory -Path $out | Out-Null
$t1 = (Resolve-Path 'brain/data/checkpoints/t1-phase06-disjoint').Path
$gguf = (Resolve-Path 'brain/models/qwen2.5-coder-0.5b-instruct-q4_k_m.gguf').Path
$llama = (Resolve-Path 'brain/models/llama-runtime/b12359/llama-server.exe').Path
$env:SHALINI_PROFILE = 'LOW-END'
python -m tests.phase07_benchmark --t1 $t1 --gguf $gguf --llama-server $llama --profile LOW-END --graph-pair --output "$out\model.json"
python -m tests.phase07_lifecycle_benchmark --t1 $t1 --gguf $gguf --llama-server $llama --output "$out\lifecycle.json"
foreach ($launcher in 'shalini_dashboard','shalini_hud','shalini_overlay') {
    python -m tests.phase07_gui_benchmark --t1 $t1 --launcher $launcher --output "$out\$launcher.json"
    python -m tests.phase07_gui_benchmark --t1 $t1 --launcher $launcher --action cancel-generating --output "$out\$launcher-cancel.json"
}
python -m tests.phase07_gui_benchmark --t1 $t1 --launcher shalini_dashboard --action cancel-loading --output "$out\cancel-loading.json"
Get-CimInstance Win32_VideoController | Select-Object Name | ConvertTo-Json | Set-Content "$out\gpu.json"
$out
```

Return the JSON files and any failed commands with their output. Also record whether the first reply was visible and whether the windows closed cleanly. The runner records actual CPU, RAM, available memory, power, model identities and repeated samples. Run the same model and GUI workloads against the pinned Phase 06 revision for a device-local before/after comparison if possible.

## Development measurements

The baseline ran in a source archive of the pinned commit. Both measurements used the same Phase 06 model artifacts and synthetic prompt. Each model used three cold Python processes, five warm generation samples per process and 12 memory samples per process. Prompt caching was disabled for the Qwen throughput comparison. T1 saw 415 byte tokens and emitted 14 tokens before EOS. Qwen saw 130 input tokens and generated 24. Token sizes and first-token timing boundaries differ by backend. Qwen timings include the native HTTP template and tokenization calls. CPU percent treats one logical CPU as 100%. Working-set totals add the application and child peaks, which are independent peak readings.

| Metric | Phase 06 | Phase 07 ECO | Change |
| --- | ---: | ---: | ---: |
| T1 cold Core, median | 14.22 s | 16.58 s | +2.36 s |
| T1 cold checkpoint and runtime, median | 14.21 s | 16.57 s | +2.36 s |
| T1 first warm token, median | 77.26 ms | 12.36 ms | −64.90 ms |
| T1 warm tokens/sec, median | 11.12 | 76.02 | 6.84× |
| T1 application peak working set, median | 416.91 MiB | 420.32 MiB | +3.41 MiB |
| T1 first complete loaded-Core request, median | 2.66 s | 1.79 s | −0.87 s |
| Qwen cold model load, median | 0.84 s | 0.78 s | −0.06 s |
| Qwen warm tokens/sec, median | 67.91 | 66.11 | −1.80 |
| Qwen combined peak working-set proxy, median | 639.31 MiB | 638.81 MiB | −0.50 MiB |
| FTS and ranking, median in T1 processes | 7.12 ms | 7.73 ms | +0.61 ms |
| TOON serialization, median in T1 processes | 0.044 ms | 0.043 ms | essentially flat |
| Context assembly, median in T1 processes | 16.42 ms | 15.85 ms | −0.57 ms |
| Validated direct CodeCache retrieval, median in T1 processes | 23.73 ms | 16.76 ms | −6.97 ms |
| HUD time to input, one cold observation | 1.24 s | 2.52 s | +1.28 s |
| HUD deterministic reply, same observations | 38.73 s | 3.35 s | −35.38 s |
| HUD first model reply, same observations | 45.09 s | 36.64 s | −8.45 s |

Warm T1 throughput ranged from 6.65–57.91 tokens/s on the baseline and 36.23–125.51 after the change. Substantial host variance prevents assigning the entire cross-run ratio to the graph. Cold T1 Core startup ranged from 6.70–25.86 seconds before and 15.68–20.26 seconds after. The four-second provisional target was missed on this host. Qwen ECO throughput stayed in the overlapping range. FTS performance remained mixed across workload groups. The hot-path changes remove redundant work, while OS cache and competing memory use influence wall-clock timings. The HUD values are individual observations. They establish ordering of deterministic work and model load.

Cold means a new Python process. The benchmark did not flush the Windows file cache. Runs used AC power, Python 3.14.4, TensorFlow 2.22.0rc0, llama.cpp build 12359 at `b1b770d90` and the unchanged 491,400,064-byte Qwen Q4_K_M GGUF. The raw JSON includes minimum, maximum, working set, private bytes, CPU, thread counts, manifests and hashes. P95 is calculated for summary series with at least 20 samples.

### LOW-END profile on the development host

Two clean processes and five warm samples per backend tested the profile on the Core 5. T1 used TensorFlow intra-op 2 and inter-op 1. Ten alternating eager/graph pairs within the same processes produced identical greedy outputs and token counts. Median paired throughput was **30.92 eager and 290.72 graph tokens/s**. Paired median first-token latency was 33.07 ms eager and 4.06 ms graph. T1 cold Core load was 9.03 s, warm checkpoint load 0.58 s and median process peak 425.43 MiB.

Qwen used two threads, 1,024 context and batch 128. It delivered 37.11 tokens/s, averaged about two logical CPUs and measured 626.24 MiB summed process peaks. ECO used about four logical CPUs and measured 66.11 tokens/s in the earlier comparison. The lower profile trades Qwen throughput for less CPU use and a smaller context. Interactive launches use the configured profile.

The CLI benchmark measured around 41 MiB in the Python process before loading either model. Dashboard and HUD initially showed about 101–102 MiB for their Python processes. WebView2 renderer processes are outside these idle numbers. LOW-END paused-stream cancellation took 0.047 ms for T1 and 2.31 ms for Qwen at a token boundary. These durations differ from active-window cancellation and startup cancellation.

### Lifecycle and safety evidence

- A live Qwen owner blocked a second process with `ModelBusyError`. Terminating that disposable owner released its Windows job and the native child exited in 106 ms. A later T1 request acquired the lease and generated.
- A controlled 430 MiB availability sample refused a cold T1 load. The same CoreHost later succeeded. A separate controlled mid-inference case unloaded and released the slot while leaving deterministic tasks usable. No memory exhaustion was attempted.
- Auto reported the actual Qwen fallback and recorded `t1_startup_failed` in the journal. The actual terminal used T1 with the Qwen paths pointing to absent files. A network control probe was denied. The interpreter refused network access, llama artifact access and native child startup. The terminal generated, verified a typed calculation workflow and exited. The host network policy was outside the test.
- Live Dashboard, HUD and Overlay close probes journaled cancellation and unloaded T1. Request-to-journal-and-unload took 3.19 s, 0.77 s and 0.64 s respectively. A controlled warm-runtime Dashboard close during model load took 0.63 s. An earlier cold Dashboard cancellation attempt returned a RAM refusal before loading.
- The existing strict writer, isolated memory and task inspection boundaries were exercised through the full regression. The Windows symbolic-link fixture remains environment-limited.

### Dashboard and Overlay with TensorFlow pre-initialized

Initial cold Dashboard attempts timed out before T1 visibly replied. Initial Overlay automation did not deliver the synthetic key event and used the real Tk submit handler on retry. The controlled comparison below starts the timer after importing TensorFlow and initializing its CPU runtime. It includes real window creation and checkpoint loading. TensorFlow pre-initialization separately took 7.86–9.42 seconds across these four runs. These are single observations per cell.

| Window and metric | Phase 06 | Phase 07 |
| --- | ---: | ---: |
| Dashboard interactive | 1.29 s | 1.35 s |
| Dashboard deterministic reply | 2.45 s | 1.54 s |
| Dashboard first model reply | 3.64 s | 3.29 s |
| Overlay interactive | 0.55 s | 0.59 s |
| Overlay deterministic reply | 3.20 s | 1.20 s |
| Overlay first model reply | 6.00 s | 5.00 s |

Loading order improved in all three windows. The data do not establish a general GUI startup speedup. Native app controls were exercised by automation. Widgets remain usable without importing T1 until a neural request arrives. Cold import can still delay the first neural reply. WebView2 emitted temporary-folder cleanup warnings during some closes.

## Work packages and gates

| Work package | Result |
| --- | --- |
| 07.1 Baseline | Repeated model, prompt and data-path samples on the pinned archive and optimized tree. Raw samples and GUI traces are in the [development JSON](benchmarks/shalini-phase07-development.json). |
| 07.2 Governor | Extended the existing budget with live admission, profile thread caps and bounded pressure checks. |
| 07.3 Lifecycle | Enforced the per-user lease in managed Core, verified contention and OS release on crash, added idle cleanup. |
| 07.4 T1 | Enabled one shape-polymorphic TensorFlow CPU graph with 10 matched greedy pairs. Deferred KV caching. |
| 07.5 Qwen | Preserved GGUF and ECO settings, added LOW-END resource settings and child lifetime containment. |
| 07.6 Startup and GUI | Deferred first model load, published real progress stages and notified HUD Core when its window begins closing. |
| 07.7 Memory | Moved persistent WAL initialization out of hot requests and short-circuited redundant CodeCache FTS. |
| 07.8 Recovery | Exercised cold refusal and retry, simulated runtime pressure, real model cancellation and native Qwen crash cleanup. |
| 07.9 Actual laptop | **BLOCKED.** Core 5 evidence cannot qualify the i3-1215U/8 GB device. Windows runners are ready for the device. |
| 07.10 Release | Development-only change set and verification evidence. The milestone stays open. |

| Gate | Result |
| --- | --- |
| G1 Reproducible baseline | **PASS.** Three cold processes and 15 warm inference samples per backend in the pinned checkout. |
| G2 Resource governor | **PASS.** Actual two-thread profile, memory refusal and retry, controlled pressure checks, and idle cleanup test. |
| G3 Model isolation | **PASS.** Cross-process refusal and native child crash cleanup; subsequent request acquired the slot. |
| G4 Inference correctness | **PASS.** Exact eager/graph output parity, same weight artifacts, real T1 and Qwen execution, observable Auto fallback. |
| G5 Responsive application | **PASS.** Real terminal and all three windows completed work. All three reported native cancellation and unload. Cold first-reply latency remains a limitation. |
| G6 Target evidence | **BLOCKED.** No result from the actual i3-1215U/8 GB laptop. |
| G7 Security and stability | **PASS.** Strict authorization, scoped retrieval, interruption and task recovery, and bounded memory checks exercised. |
| G8 Release evidence | **PASS.** Reproducible runners, raw measurements, final regression, GSD fingerprint and development-only Git release. |

Final regression ran 123 tests with 122 passes, zero failures and one skip for Windows symlink permission error 1314. All six rebrand checks passed. An initial test run found a legacy diagnostic mismatch; the resource error retains its existing diagnostic prefix. The final suite emitted an unclosed database warning at interpreter exit.

```powershell
python -m unittest -v test_brain_v1 tests.test_llama_backend tests.test_brain_task_state tests.test_brain_memory_manager tests.test_shalini_t1 tests.test_brain_computer tests.test_brain_resources tests.test_strict_write tests.test_unified_application tests.test_phase04_workflow tests.test_phase05_memory tests.test_phase07_resources
python test_rebrand_integrity.py
```

**Phase 07 status is IMPLEMENTED — TARGET HARDWARE VERIFICATION PENDING.** The release commit contains the code, test runners and development data. It leaves the milestone open.

**Phase 08 readiness is NOT READY.** G6 requires real device evidence. Phase 08 and voice development remain deferred.
