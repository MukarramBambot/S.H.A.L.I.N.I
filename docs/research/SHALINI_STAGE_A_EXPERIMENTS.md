# Stage A controlled experiment record

## Protocol

The starting implementation is `c27483513bc3d88690811ef6b4e29c9bf726dd54`. T1 and production Core files are unchanged. Each architecture is run in a fresh Python process. The final matrix uses seeds 117, 211 and 307, rotates architecture order between seeds, applies CPU-only TensorFlow with two intra-op threads and one inter-op thread, and uses FP32 throughout.

Each prototype has 71,088 parameters. Every run uses the same 128 training records, 32 validation records, seeded batch schedule, batch eight and 80 Adam updates at learning rate 0.003 with global gradient norm clipping at one. Each record is 34 ASCII bytes plus BOS/EOS. Each run receives **22,400 next-token targets**. Training validation reports are separate from language capability. There is no external corpus, pretrained tensor, private conversation or memory input.

`dataset()` shuffles the 1,600 ordered integer pairs from `0..39 × 0..39` with split seed 409 and formats records like `a=06;b=25;sum=031;copy=06,25;end.`. The first 128 pairs train; the next 32 validate. Exact sequence overlap is zero. SHA-256 hashes of both ordered splits are recorded. The validation pairs reuse the alphabet and template, so good average byte loss can come from punctuation and field formatting. Sum-digit accuracy and a greedy held-out arithmetic example expose a narrower capability.

### Pilot and frozen final matrix

The pilot established that all three models train, fit the resource budget and serialize correctly. During harness review, the first pilot's arithmetic probe was found in the training set. That probe was corrected to the first validation record. The final nine-run matrix freezes that probe and records its expected and actual bytes for every model. The pilot is retained separately in the raw JSON and excluded from the final comparison.

Each final process denies Python socket connections, DNS, datagrams, subprocess startup and reference model asset access. A connection control is denied before model loading. No additional forbidden attempt is permitted. This verifies the exercised Python paths, with the host firewall unchanged.

Checkpoint restoration compares exact logits before benchmarking. Stored artifacts are local numeric NPZ weights with a versioned manifest. The framework process measures initialization, warm restoration and process-level memory. Generation runs five repetitions each at prompt lengths 16, 64, 128 and 224, with a maximum of 16 greedy output tokens. EOS can shorten a sequence. Each prompt length is warmed before the repeated samples. The dynamic graph's first trace is reported separately. No KV cache or incremental recurrent state is enabled.

## Reproduction

The existing Python environment needs TensorFlow and NumPy for the models and psutil for measurements. Use a fresh result path and checkpoint directory. The runner refuses to overwrite existing artifacts.

```powershell
$run = Join-Path $env:TEMP ('shalini-stage-a-' + [guid]::NewGuid().ToString('N').Substring(0,8))
New-Item -ItemType Directory -Path $run | Out-Null
$env:TF_NUM_INTRAOP_THREADS = '2'
$env:TF_NUM_INTEROP_THREADS = '1'
python -m brain.research.stage_a_experiment --output "$run\results.json" --checkpoint-root "$run\checkpoints"
python -m unittest -v tests.test_stage_a
```

The experiment enforces 100 seconds of training per final run and a 150-second process deadline. Training admission requires 768 MiB available RAM. These are bounded research workloads. Small and Extended T2 tiers are never allocated by this runner.

## Evidence interpretation

Raw times and RAM are from the actual Core 5 210H / 16 GB Windows development host. The i3-1215U / 8 GB target is untested. Wall-clock values include scheduler and memory-pressure variation. Three seeds measure limited sensitivity to initialization and batch order. They do not support broad statistical superiority or a scaling claim. The scored arithmetic example is one item per run.

The raw final matrix and retained pilot are in [Stage A JSON](../benchmarks/shalini-stage-a-results.json). T1 baseline loss uses T1's cyclic dataset; candidate loss uses the generated pair dataset. Those losses should be interpreted within their respective tasks.

## Final results

All nine final runs completed, restored with zero maximum logit difference, updated weights and passed repeated greedy stability checks. Every final run matched its pilot's final weight hash for the same family and seed. The final workers each denied the network control and reported zero further forbidden attempts.

| Candidate | Train loss mean, initial → final | Validation mean ± sample SD | Byte accuracy, teacher-forced | Sum-digit accuracy, teacher-forced | Greedy arithmetic |
| --- | --- | --- | --- | --- | --- |
| MHA | 5.6403 → 0.5299 | 0.5498 ± 0.0116 | 78.18% | 44.44% | 0/3 |
| GQA | 5.7300 → 0.5068 | 0.5321 ± 0.0136 | 79.64% | 43.40% | 0/3 |
| Hybrid | 5.6306 → 0.5563 | 0.5721 ± 0.0039 | 77.32% | 43.75% | 0/3 |

The three-digit sums are below 100, so their leading zero supplies a trivial correct digit. Sum-digit accuracy near 44% and failure of all three greedy sum probes provide limited evidence of arithmetic learning. High template-token accuracy supplies no general language capability evidence. Validation was used for architecture selection. A new untouched test set is required before any confirmatory generalization claim.

| Candidate | Parameters | Checkpoint bytes | Training seconds, median | Peak process RAM, maximum | First token at length 128, median |
| --- | ---: | ---: | ---: | ---: | ---: |
| MHA | 71,088 | 289,852 | 11.34 | 572,870,656 bytes | 7.93 ms |
| GQA | 71,088 | 289,852 | 11.39 | 586,457,088 bytes | 7.32 ms |
| Hybrid | 71,088 | 289,611 | 11.80 | 594,001,920 bytes | 12.28 ms |

Checkpoint bytes include manifest and numeric model weights, with no optimizer archive. Model tensor bytes alone are 284,352 for every candidate. The process peak includes TensorFlow, training and restore allocations, and graph tracing. Median training CPU usage was 92.7%, 91.3% and 89.6% respectively, where one logical CPU is 100%. Final and pilot training together consumed approximately 202 seconds of measured update-loop time, within the 15-minute training budget.

| Prompt length | MHA tokens/s | GQA tokens/s | Hybrid tokens/s |
| --- | ---: | ---: | ---: |
| 16 | 186.19 | 179.02 | 188.84 |
| 64 | 142.20 | 187.65 | 107.04 |
| 128 | 113.86 | 133.80 | 70.14 |
| 224 | 70.47 | 97.25 | 48.56 |

Each cell is the median of 15 warm samples across three seeds. Each of these runs generated 16 tokens. They use full-prefix graph inference. The pilot length-128 medians were 117.98 MHA, 103.25 GQA and 74.98 hybrid tokens/s. The GQA/MHA timing rank reversed between matrices, so the measurements support only a provisional engineering choice.

T1 reloaded 25,824 parameters and reproduced training loss 0.247660 and disjoint-cycle validation loss 3.643644. Its checkpoint directory totaled 320,153 bytes including optimizer state. Initial checkpoint loading with TensorFlow imported took 2.06 seconds and warm reconstruction/restoration took 1.03 seconds. First generation included 0.928 seconds to first token, while five warmed prompts had a median 5.14 ms to first token and 183.37 tokens/s. That baseline's prompt and training distribution differ from the new candidate task. Its peak working set was 423,141,376 bytes.

Hardware was Intel Core 5 210H, Windows 11 build 26300, 16,788,951,040 bytes RAM, Python 3.14.4, TensorFlow 2.22.0rc0 and NumPy 2.4.4, on AC power. Candidate dependency import medians were 9.56–10.24 seconds. The metadata records varying available system memory. The parent process observed low headroom initially, while each candidate checked the admission floor inside its worker before training. No i3/8 GB result exists.

Three additional fresh-process T1 initialization probes included Python numerical/runtime imports and checkpoint loading. They took 13.01, 14.88 and 18.43 seconds, with a median of 14.88 seconds. Warm reloads in those processes took 1.30, 1.31 and 2.09 seconds. The raw JSON contains the complete probe source and timings. These cold measurements exclude application GUI startup and generation. They confirm that runtime initialization remains material even for the tiny model.

All nine final candidate checkpoints are retained locally under `brain/data/checkpoints/stage-a-20261118-r1`, with manifests and hashes recorded in the JSON. The directory follows the existing checkpoint Git ignore rule. No candidate model was made an application default.
