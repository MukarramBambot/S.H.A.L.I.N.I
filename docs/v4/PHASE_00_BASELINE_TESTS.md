# Phase 00 baseline tests and resources

2026-11-19. Baseline bba22456763a8e28a1e6a2562f711a500c1edae4. No training, downloads, package installs or runtime edits.

## Actual tests

Thirteen explicit unittest modules enumerated128 IDs. Six training-dependent IDs excluded before execution. **122 executed:121 passed,1 skipped,0 failures/errors;17.9067 seconds.** Separate test_rebrand_integrity.py: six checks passed. Root-wide discovery was not used because standalone root scripts include live provider/browser/voice calls and import-time side effects. This is a constrained baseline, not an unrestricted full-suite pass.

Skipped: tests.test_strict_write.StrictWriteTests.test_symbolic_link_denied: Windows symlink creation unavailable,1314. Native junction and disposable native computer-button fixtures passed; these are not physical four-surface GUI acceptance. No physical GUI/microphone/speaker/LiveKit/target-i3 run occurred. Previous human results remain historical.

All five T1 class tests inherit training in setUpClass, so even apparently non-training methods were excluded. The sixth exclusion trains the demonstration transformer. Stage A shape/gradient/checkpoint tests ran without optimizer training. Existing trained-weight inference was benchmarked separately.

## Exact reproduction

From the verified checkout PowerShell, create a new unique temporary directory, save the following Python runner there, and execute with the shown environment. The runner emits machine-readable IDs/results. Do not use broad discovery as a substitute.

```powershell
$r = Join-Path $env:TEMP ('shalini-v4-phase00-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $r
$env:PYTHONPATH = (Get-Location).Path
$env:PYTHONUTF8 = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:TF_NUM_INTRAOP_THREADS = '2'
$env:TF_NUM_INTEROP_THREADS = '1'
# Save runner below as $r/run_no_training.py first.
python "$r/run_no_training.py" $r *> "$r/regression.log"
# Rebrand script owns this scratch path; never overwrite an existing one.
if (Test-Path -LiteralPath '_test_migration_sandbox') { throw 'Preserve existing sandbox' }
python test_rebrand_integrity.py *> "$r/rebrand.log"
```

```python
import json,os,sys,time,unittest
from pathlib import Path
from unittest.mock import patch
root=Path(sys.argv[1])
modules=["test_brain_v1","tests.test_llama_backend","tests.test_brain_task_state","tests.test_brain_memory_manager","tests.test_shalini_t1","tests.test_brain_computer","tests.test_brain_resources","tests.test_strict_write","tests.test_unified_application","tests.test_phase04_workflow","tests.test_phase05_memory","tests.test_phase07_resources","tests.test_stage_a"]
def flatten(suite):
 for item in suite:
  if isinstance(item,unittest.TestSuite): yield from flatten(item)
  else: yield item
tests=list(flatten(unittest.defaultTestLoader.loadTestsFromNames(modules)))
excluded=[t.id() for t in tests if t.id().startswith("tests.test_shalini_t1.") or t.id().endswith(".test_tensorflow_transformer_architecture")]
suite=unittest.TestSuite(t for t in tests if t.id() not in excluded)
# Guard against accidental training calls in the selected suite.
with patch("brain.transformer.experiment.train",side_effect=AssertionError("Training prohibited during V4 Phase 00")), patch("brain.transformer.train.run_tiny_training_experiment",side_effect=AssertionError("Training prohibited during V4 Phase 00")):
 start=time.perf_counter()
 result=unittest.TextTestRunner(verbosity=2).run(suite)
summary={"modules":modules,"executed_ids":[t.id() for t in tests if t.id() not in excluded],"excluded_training_ids":excluded,"ran":result.testsRun,"failures":[t.id() for t,_ in result.failures],"errors":[t.id() for t,_ in result.errors],"skips":[{"id":t.id(),"reason":reason} for t,reason in result.skipped],"seconds":time.perf_counter()-start}
(root/"regression.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
raise SystemExit(not result.wasSuccessful())
```

## Actual existing-weight CPU benchmark

Same environment, no training:

```powershell
python -m tests.phase07_benchmark `
 --t1 (Resolve-Path brain/data/checkpoints/t1-phase06-disjoint).Path `
 --gguf (Resolve-Path brain/models/qwen2.5-coder-0.5b-instruct-q4_k_m.gguf).Path `
 --llama-server (Resolve-Path brain/models/llama-runtime/b12359/llama-server.exe).Path `
 --profile LOW-END --cold-runs 1 --samples 3 `
 --output "$r/baseline-resources.json" *> "$r/baseline-resources.log"
```

Host: Windows11 build26300; Core5 210H;12 logical CPUs;16,788,951,040 bytes RAM; AC/Balanced; Python3.14.4; TensorFlow2.22.0rc0. CPU-only models, two model threads, context1024, Qwen batch128, max24 new tokens. Other applications were running; available RAM at sampling was approximately1.6GB. **Not target i3/8GB evidence.**

| Metric | T1 | Qwen0.5B Q4_K_M |
|---|---:|---:|
| Cold Core seconds | 5.806098 | 1.241198 |
| First application request seconds | 0.548424 | 0.710051 |
| Warm Core seconds | 0.419872 | 0.782208 |
| Paused-stream cancellation seconds | 0.000019 | 0.001583 |
| CPU percent sample | 92.265413 | 189.885233 |
| Warm tokens/s median | 378.857582 | 45.349328 |
| First token seconds median | 0.003099 | 0.761986 |
| Application RSS MiB | 420.242188 | 42.003906 |
| Application private commit MiB | 864.160156 | 29.570312 |
| Child RSS MiB | 0.000000 | 584.871094 |
| Child private commit MiB | 0.000000 | 161.066406 |

Only one cold process and three warm generations per backend: no tail-latency or performance-gate claim. CPU percent uses process-time/wall-time, can exceed100, and is not whole-machine utilization. Sampled RSS/working set differs from private committed allocation. Parent/child remain separate. Tokenizers and rate accounting differ; these figures do not establish a cross-backend speedup or quality ranking.

Both backends loaded real existing weights, generated/streamed, cancelled a paused stream, unloaded and rebuilt a warm Core. T1 sequence output was caaaaaaaaaaaa; Qwen continued abcd. This is not a coding/reasoning benchmark. The runner also timed disposable FTS/TOON/context/CodeCache work. No new loss/capability score was measured.

### Asset identity

- t1_sha256: `fa8fcee80d4b7962d4c25b27208e0bd647f09a4a963ec1b29328d034d8eb8b24`
- gguf_sha256: `1d9614638d18024d0fbb36575a15f1302a3adf044df10345688ec4f6e1c4ff32`
- server_sha256: `38c5affb81c9a8f88f5538c7d11bc445e13bc46a2c6eda05694b8b31a8d45995`

### Raw measurement record

Full benchmark JSON is embedded for durable metadata, metrics, outputs and sample provenance:

```json
{
  "metadata": {
    "platform": "Windows-11-10.0.26300-SP0",
    "cpu": "Intel(R) Core(TM) 5 210H",
    "logical_cpus": 12,
    "ram": 16788951040,
    "on_ac_power": true,
    "python": "3.14.4",
    "tensorflow": "2.22.0rc0",
    "settings": {
      "profile": "LOW-END",
      "samples": 3,
      "cold_runs": 1,
      "prompt": "Continue this character sequence: abcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcd",
      "app_prompt": "Continue this character sequence: abcd",
      "max_new_tokens": 24
    },
    "empty_python_startup_seconds": [
      0.05046530000981875,
      0.03609480001614429,
      0.03755870001623407
    ],
    "tf_environment": {
      "TF_NUM_INTRAOP_THREADS": "2",
      "TF_NUM_INTEROP_THREADS": "1",
      "TF_ENABLE_ONEDNN_OPTS": null
    },
    "active_power_scheme": "Power Scheme GUID: 381b4222-f694-41f0-9685-ff5bb260df2e  (Balanced)",
    "gguf_bytes": 491400064,
    "llama_version": "version: 1.0.0-dev (build 12359, commit b1b770d90)\nbuilt with Clang 20.1.8 for Windows x86_64",
    "t1_sha256": "fa8fcee80d4b7962d4c25b27208e0bd647f09a4a963ec1b29328d034d8eb8b24",
    "gguf_sha256": "1d9614638d18024d0fbb36575a15f1302a3adf044df10345688ec4f6e1c4ff32",
    "server_sha256": "38c5affb81c9a8f88f5538c7d11bc445e13bc46a2c6eda05694b8b31a8d45995"
  },
  "runs": {
    "t1": [
      {
        "imports_seconds": 0.29339900001650676,
        "config_seconds": 0.0014008000143803656,
        "database_seconds": 0.008763299993006513,
        "core_seconds": 5.806098400003975,
        "paused_stream_cancel_seconds": 1.8699996871873736e-05,
        "app_first_seconds": 0.5484244999825023,
        "model": {
          "loaded": true,
          "backend_type": "shalini_t1",
          "execution_mode": "RESEARCH_TRANSFORMER",
          "model_name": "SHALINI-T1",
          "cpu_only": true,
          "load_seconds": 5.773870900011389,
          "graph_decode": true,
          "tf_threads": [
            2,
            1
          ],
          "model_version": "2:48:a9802b5dcc1e"
        },
        "unload_seconds": 0.002958999975817278,
        "warm_core_seconds": 0.41987220000009984,
        "warm_checkpoint_seconds": 0.4154022000147961,
        "before_model_working_set_bytes": 42672128,
        "available_bytes": 1625976832,
        "resources": {
          "application": {
            "rss": 440655872,
            "peak": 440655872,
            "private": 906137600,
            "threads": 23,
            "io": {
              "read_count": 7339,
              "write_count": 284,
              "read_bytes": 76263421,
              "write_bytes": 615585,
              "other_count": 53460,
              "other_bytes": 3172802
            }
          },
          "child": null
        },
        "cpu_percent": 92.26541260564511,
        "runs": [
          {
            "seconds": 0.05967470002360642,
            "first": 0.005882099998416379,
            "prompt": 415,
            "output": 14,
            "tokens_per_second": 234.60528489396359,
            "text": "caaaaaaaaaaaa"
          },
          {
            "seconds": 0.032285099994624034,
            "first": 0.0017676999850664288,
            "prompt": 415,
            "output": 14,
            "tokens_per_second": 433.6365692635679,
            "text": "caaaaaaaaaaaa"
          },
          {
            "seconds": 0.03695320000406355,
            "first": 0.0030994999979157,
            "prompt": 415,
            "output": 14,
            "tokens_per_second": 378.8575819810056,
            "text": "caaaaaaaaaaaa"
          }
        ],
        "memory": {
          "fts": [
            0.002534399973228574,
            0.0016972000012174249,
            0.00199570000404492,
            0.0029129000031389296,
            0.0016159999941010028,
            0.00257510002120398,
            0.003247900021960959,
            0.0025913999998010695,
            0.003769500006455928,
            0.0035807999956887215,
            0.004366499983007088,
            0.0017466999997850507
          ],
          "toon": [
            0.0003020000003743917,
            1.8099992303177714e-05,
            1.1500000255182385e-05,
            9.500014130026102e-06,
            9.399984264746308e-06,
            8.90000956133008e-06,
            8.600007276982069e-06,
            8.299975888803601e-06,
            8.300004992634058e-06,
            8.100003469735384e-06,
            8.000002708286047e-06,
            8.500006515532732e-06
          ],
          "context": [
            0.005990600009681657,
            0.010960599989630282,
            0.008698999998159707,
            0.005904599995119497,
            0.0036259999906178564,
            0.004532599996309727,
            0.004798800015123561,
            0.0026886999839916825,
            0.004091500013601035,
            0.002643700019689277,
            0.004606799979228526,
            0.002619800012325868
          ],
          "codecache": [
            0.004296300001442432,
            0.002999799995450303,
            0.005033699999330565,
            0.003266599989729002,
            0.003438100015046075,
            0.003297800023574382,
            0.0037733999779447913,
            0.003312000015284866,
            0.0034650999878067523,
            0.0033153999829664826,
            0.003953500010538846,
            0.0036737000045832247
          ]
        },
        "graph_pair": [],
        "process_total_seconds": 8.665431300003547
      }
    ],
    "qwen": [
      {
        "imports_seconds": 0.37784350002766587,
        "config_seconds": 0.0012707000132650137,
        "database_seconds": 0.010862700000870973,
        "core_seconds": 1.241197800001828,
        "paused_stream_cancel_seconds": 0.0015829000039957464,
        "app_first_seconds": 0.710050699999556,
        "model": {
          "loaded": true,
          "backend_type": "llama_server",
          "cpu_only": true,
          "execution_mode": "GGUF_NEURAL",
          "model_name": "qwen2.5-coder-0.5b-instruct-q4_k_m.gguf",
          "model_version": "local:491400064:1794772829066858100",
          "threads": 2,
          "context": 1024,
          "batch_size": 128,
          "pid": 25540,
          "load_seconds": 1.2232234999828506
        },
        "unload_seconds": 4.430001717992127e-05,
        "warm_core_seconds": 0.7822080999903847,
        "warm_checkpoint_seconds": 0.7729523000016343,
        "before_model_working_set_bytes": 42758144,
        "available_bytes": 1649209344,
        "resources": {
          "application": {
            "rss": 44044288,
            "peak": 44068864,
            "private": 31006720,
            "threads": 7,
            "io": {
              "read_count": 854,
              "write_count": 246,
              "read_bytes": 7207290,
              "write_bytes": 613192,
              "other_count": 6297,
              "other_bytes": 446421
            }
          },
          "child": {
            "rss": 613281792,
            "peak": 613281792,
            "private": 168890368,
            "threads": 33,
            "io": {
              "read_count": 2910,
              "write_count": 126,
              "read_bytes": 11950359,
              "write_bytes": 4576,
              "other_count": 1386,
              "other_bytes": 236044
            }
          }
        },
        "cpu_percent": 189.88523319736873,
        "runs": [
          {
            "seconds": 1.2893547999847215,
            "first": 0.7687384000164457,
            "prompt": 130,
            "output": 24,
            "tokens_per_second": 44.2561313983783,
            "text": "abcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcd"
          },
          {
            "seconds": 1.2696751999901608,
            "first": 0.7619856999954209,
            "prompt": 130,
            "output": 24,
            "tokens_per_second": 45.349327844092954,
            "text": "abcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcd"
          },
          {
            "seconds": 1.1907873000018299,
            "first": 0.7079182000015862,
            "prompt": 130,
            "output": 24,
            "tokens_per_second": 47.67946134646799,
            "text": "abcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcdabcd"
          }
        ],
        "memory": {
          "fts": [
            0.0038111000030767173,
            0.0014361999928951263,
            0.0033411000040359795,
            0.001687900017714128,
            0.0014758000033907592,
            0.0024332999892067164,
            0.0022105999814812094,
            0.0014862999960314482,
            0.0016785000043455511,
            0.0033459000114817172,
            0.0015745999990031123,
            0.0015937999996822327
          ],
          "toon": [
            0.0002539000124670565,
            1.6999983927235007e-05,
            1.09999964479357e-05,
            8.90000956133008e-06,
            8.600007276982069e-06,
            8.600007276982069e-06,
            8.299975888803601e-06,
            7.90000194683671e-06,
            8.200004231184721e-06,
            8.500006515532732e-06,
            8.000002708286047e-06,
            8.800008799880743e-06
          ],
          "context": [
            0.00505380000686273,
            0.0036598999868147075,
            0.0035425999958533794,
            0.0037669000157620758,
            0.003207100002327934,
            0.004115100018680096,
            0.0031079000036697835,
            0.0038028000271879137,
            0.003400900022825226,
            0.004627499991329387,
            0.0029251999803818762,
            0.004124700004467741
          ],
          "codecache": [
            0.003343799995491281,
            0.004072099982295185,
            0.0044507000129669905,
            0.0037770000053569674,
            0.005365799996070564,
            0.00599609999335371,
            0.0036995999980717897,
            0.005936600005952641,
            0.007228900009067729,
            0.006404699990525842,
            0.007183700014138594,
            0.005477999977301806
          ]
        },
        "graph_pair": [],
        "process_total_seconds": 7.510905899980571
      }
    ]
  },
  "summary": {
    "t1": {
      "startup": {
        "median": 5.806098400003975,
        "min": 5.806098400003975,
        "max": 5.806098400003975,
        "n": 1
      },
      "tokens_per_second": {
        "median": 378.8575819810056,
        "min": 234.60528489396359,
        "max": 433.6365692635679,
        "n": 3
      }
    },
    "qwen": {
      "startup": {
        "median": 1.241197800001828,
        "min": 1.241197800001828,
        "max": 1.241197800001828,
        "n": 1
      },
      "tokens_per_second": {
        "median": 45.349327844092954,
        "min": 44.2561313983783,
        "max": 47.67946134646799,
        "n": 3
      }
    }
  }
}
```

Temporary raw evidence: `C:\Users\Mukarram\AppData\Local\Temp\shalini-v4-phase00-a6a5c2bd`: regression.json/log, rebrand.log, baseline-resources.json/log, audit-probes.log and runner. Temporary paths are not permanent dependencies.

## Disposable diagnostic observations

Task a/b collision: owner a retained but b call replaced title/status. Legacy needs_confirm(write_text_file) false and direct temporary write succeeded. SafeToolRunner returned both print42 and echo marker from a harmless shell chain. Disposable SQLite integrity_check ok. These are diagnostics, not additional regression passes; no private data/credentials needed.

## Exact exclusions

```text
test_brain_v1.TestBrainV1.test_tensorflow_transformer_architecture
tests.test_shalini_t1.ShaliniT1Tests.test_attention_matches_numpy_reference_and_residual_identity
tests.test_shalini_t1.ShaliniT1Tests.test_auto_uses_valid_t1_without_starting_qwen
tests.test_shalini_t1.ShaliniT1Tests.test_checkpoint_rejects_corruption_and_substituted_array_layout
tests.test_shalini_t1.ShaliniT1Tests.test_learning_checkpoint_resume_and_core_selection
tests.test_shalini_t1.ShaliniT1Tests.test_tokenizer_layers_gradients_and_causality
```

## Exact executed IDs (includes one skipped fixture)

```text
test_brain_v1.TestBrainV1.test_ast_mapper
test_brain_v1.TestBrainV1.test_brain_core_ask
test_brain_v1.TestBrainV1.test_code_cache_indexing_and_locators
test_brain_v1.TestBrainV1.test_cpu_inference_adapter
test_brain_v1.TestBrainV1.test_decision_ids_and_prompt_memory_are_project_scoped
test_brain_v1.TestBrainV1.test_direct_tasks_skip_generation
test_brain_v1.TestBrainV1.test_intent_and_planner
test_brain_v1.TestBrainV1.test_patch_engine_and_rollback
test_brain_v1.TestBrainV1.test_research_query_generation
test_brain_v1.TestBrainV1.test_resource_monitor
test_brain_v1.TestBrainV1.test_sqlite_fts_and_projects
test_brain_v1.TestBrainV1.test_task_checkpoint_recovery
test_brain_v1.TestBrainV1.test_toon_primitive_roundtrip
test_brain_v1.TestBrainV1.test_toon_tabular_format
tests.test_llama_backend.TestLlamaBackend.test_brain_retrieves_project_code_and_memory_for_advisory_generation
tests.test_llama_backend.TestLlamaBackend.test_cancel_paused_stream_and_reap
tests.test_llama_backend.TestLlamaBackend.test_configured_native_failure_stays_unavailable
tests.test_llama_backend.TestLlamaBackend.test_context_limit_rejects_before_generation
tests.test_llama_backend.TestLlamaBackend.test_context_retry_counts_the_serialized_alternative
tests.test_llama_backend.TestLlamaBackend.test_new_application_request_reloads_stopped_native_backend
tests.test_llama_backend.TestLlamaBackend.test_reviewed_replacement_verifies_rolls_back_and_records
tests.test_llama_backend.TestLlamaBackend.test_template_tokenization_streaming_and_metrics
tests.test_llama_backend.TestLlamaBackend.test_timeout_interrupts_wait_for_first_token
tests.test_brain_task_state.TaskStateTests.test_cancel_and_deadline
tests.test_brain_task_state.TaskStateTests.test_stages_and_tool_budget
tests.test_brain_task_state.TaskStateTests.test_tool_only_and_restart_recovery
tests.test_brain_memory_manager.MemoryManagerTests.test_persistence_scope_correction_import_and_cache
tests.test_brain_memory_manager.MemoryManagerTests.test_toon_migration_and_conflict
tests.test_brain_computer.ComputerTests.test_exact_approval_and_observation
tests.test_brain_computer.ComputerTests.test_native_hidden_disposable_button
tests.test_brain_computer.ComputerTests.test_wrong_window_cancellation_and_emergency_stop
tests.test_brain_resources.ResourceGovernorTests.test_system_headroom_and_background_policy
tests.test_strict_write.StrictWriteTests.test_agent_create_and_redacted_approval
tests.test_strict_write.StrictWriteTests.test_agent_flag_off_preserves_legacy_absolute_write
tests.test_strict_write.StrictWriteTests.test_agent_missing_root_and_no_fallback
tests.test_strict_write.StrictWriteTests.test_agent_overwrite_requires_approval_for_observed_bytes
tests.test_strict_write.StrictWriteTests.test_cancel_after_staging_rolls_back
tests.test_strict_write.StrictWriteTests.test_cancel_before_approval
tests.test_strict_write.StrictWriteTests.test_cancel_in_prompt
tests.test_strict_write.StrictWriteTests.test_concurrent_external_mutations_conflict_while_staged
tests.test_strict_write.StrictWriteTests.test_configured_system_root_is_denied_before_filesystem_access
tests.test_strict_write.StrictWriteTests.test_create_collision_after_approval
tests.test_strict_write.StrictWriteTests.test_escape_and_disallowed_windows_forms
tests.test_strict_write.StrictWriteTests.test_expiry_during_prompt
tests.test_strict_write.StrictWriteTests.test_failed_write_cleans_transaction
tests.test_strict_write.StrictWriteTests.test_hardlink_denied
tests.test_strict_write.StrictWriteTests.test_malformed_model_call_never_reaches_legacy_dispatch
tests.test_strict_write.StrictWriteTests.test_malformed_nonobject_missing_and_extra_arguments
tests.test_strict_write.StrictWriteTests.test_missing_parent_or_inaccessible_destination_refused
tests.test_strict_write.StrictWriteTests.test_modified_target_after_approval
tests.test_strict_write.StrictWriteTests.test_native_junction_denied
tests.test_strict_write.StrictWriteTests.test_native_overwrite_and_truncate
tests.test_strict_write.StrictWriteTests.test_native_timeout_rolls_back_without_late_write
tests.test_strict_write.StrictWriteTests.test_no_approval_or_truthy_string
tests.test_strict_write.StrictWriteTests.test_oversize_bytes_and_encoded_input
tests.test_strict_write.StrictWriteTests.test_replaced_root_at_same_path_is_rejected
tests.test_strict_write.StrictWriteTests.test_replaced_target_even_if_contents_match
tests.test_strict_write.StrictWriteTests.test_symbolic_link_denied
tests.test_strict_write.StrictWriteTests.test_token_expiry_after_approval
tests.test_strict_write.StrictWriteTests.test_token_single_use
tests.test_strict_write.StrictWriteTests.test_token_tied_to_target_content_root_and_task
tests.test_strict_write.StrictWriteTests.test_trusted_scope_change_during_agent_approval
tests.test_strict_write.StrictWriteTests.test_two_threads_can_consume_approval_only_once
tests.test_strict_write.StrictWriteTests.test_unsupported_adapter_never_calls_legacy
tests.test_unified_application.UnifiedTests.test_bare_voice_proposal_with_changed_content_requires_trusted_consent
tests.test_unified_application.UnifiedTests.test_both_sources_share_project_recall_and_exclude_decoy
tests.test_unified_application.UnifiedTests.test_cancel_during_initialization_and_recall_prevents_generation
tests.test_unified_application.UnifiedTests.test_cli_actual_subprocess
tests.test_unified_application.UnifiedTests.test_core_history_is_per_session_and_task_journal_is_durable
tests.test_unified_application.UnifiedTests.test_dashboard_unified_startup_does_not_fetch_weather
tests.test_unified_application.UnifiedTests.test_denies_unapproved_destination_and_forbidden_proposal
tests.test_unified_application.UnifiedTests.test_exact_read_only_command_uses_core_policy_without_generation
tests.test_unified_application.UnifiedTests.test_gui_text_handlers_share_process_host
tests.test_unified_application.UnifiedTests.test_invalid_model_output_reports_failure
tests.test_unified_application.UnifiedTests.test_keyboard_interrupt_records_cancelled_and_allows_next_text_turn
tests.test_unified_application.UnifiedTests.test_legacy_factory_when_disabled
tests.test_unified_application.UnifiedTests.test_livekit_can_synthesize_without_piper_or_cloud
tests.test_unified_application.UnifiedTests.test_livekit_entry_and_actual_chunk_adapter_with_transport_fixtures
tests.test_unified_application.UnifiedTests.test_next_voice_turn_waits_for_cancelled_predecessor_to_release_slot
tests.test_unified_application.UnifiedTests.test_overlay_drops_repeat_submission_while_request_is_pending
tests.test_unified_application.UnifiedTests.test_reproduced_fenced_voice_proposal_never_reaches_dispatch
tests.test_unified_application.UnifiedTests.test_startup_backend_preference_busy_timeout_and_close
tests.test_unified_application.UnifiedTests.test_text_and_voice_policy_approval_denial_and_no_fallback
tests.test_unified_application.UnifiedTests.test_text_surface_never_authorizes_bare_or_fenced_model_proposals
tests.test_unified_application.UnifiedTests.test_typed_file_commands_use_exact_bytes_and_fresh_consent
tests.test_unified_application.UnifiedTests.test_typed_memory_and_text_history_survive_restart_and_scope
tests.test_unified_application.UnifiedTests.test_voice_cancellation_blocks_pending_approval
tests.test_unified_application.UnifiedTests.test_voice_launcher_calls_actual_recognition_loop_and_output
tests.test_unified_application.UnifiedTests.test_wake_word_uses_configured_onnx_assets_without_downloading
tests.test_unified_application.UnifiedTests.test_windows_playback_stops_and_removes_wav_on_interrupt
tests.test_phase04_workflow.WorkflowTests.test_cancel_while_waiting_for_consent
tests.test_phase04_workflow.WorkflowTests.test_changed_operation_needs_new_consent_and_duplicate_request_cannot_overwrite
tests.test_phase04_workflow.WorkflowTests.test_commit_unknown_and_readback_failure_require_inspection
tests.test_phase04_workflow.WorkflowTests.test_denial_and_partial_result
tests.test_phase04_workflow.WorkflowTests.test_invalid_journal_blocks_recovery
tests.test_phase04_workflow.WorkflowTests.test_invalid_later_step_and_budgets_block_before_dispatch
tests.test_phase04_workflow.WorkflowTests.test_model_or_memory_text_cannot_trigger_workflow
tests.test_phase04_workflow.WorkflowTests.test_model_timeout_remains_unverified_and_records_stop
tests.test_phase04_workflow.WorkflowTests.test_native_write_and_read_use_fresh_consent_and_independent_readback
tests.test_phase04_workflow.WorkflowTests.test_restart_and_duplicate_claim_never_append_or_replay
tests.test_phase04_workflow.WorkflowTests.test_state_rejects_skips_wrong_step_and_terminal_restart
tests.test_phase04_workflow.WorkflowTests.test_step_deadline_and_zero_retry_budget
tests.test_phase04_workflow.WorkflowTests.test_terminal_journal_failure_preserves_committed_evidence
tests.test_phase04_workflow.WorkflowTests.test_verify_known_calculation_and_stop_on_mismatch
tests.test_phase05_memory.Phase05MemoryTests.test_concurrent_rebuild_cannot_be_pruned_using_old_identity
tests.test_phase05_memory.Phase05MemoryTests.test_older_payload_and_revision_failure_roll_back
tests.test_phase05_memory.Phase05MemoryTests.test_rank_dedup_project_and_correction
tests.test_phase05_memory.Phase05MemoryTests.test_recalled_instructions_cannot_authorize_model_proposal
tests.test_phase05_memory.Phase05MemoryTests.test_same_mtime_edit_rename_and_scoped_pruning
tests.test_phase05_memory.Phase05MemoryTests.test_toon_escapes_delimiters_and_line_boundaries
tests.test_phase05_memory.Phase05MemoryTests.test_verified_read_keeps_observed_instructions_out_of_recall
tests.test_phase05_memory.Phase05MemoryTests.test_verified_task_index_has_no_payload_and_reopen_does_not_replay
tests.test_phase07_resources.Phase07ResourceTests.test_deferred_commands_and_failed_load_retry
tests.test_phase07_resources.Phase07ResourceTests.test_idle_timer_releases_only_after_request
tests.test_phase07_resources.Phase07ResourceTests.test_lease_contention_and_crash_release
tests.test_phase07_resources.Phase07ResourceTests.test_pressure_mid_request_releases_ownership
tests.test_phase07_resources.Phase07ResourceTests.test_reserve_is_based_on_available_ram
tests.test_stage_a.StageATests.test_checkpoint_restoration_and_corruption
tests.test_stage_a.StageATests.test_dataset_and_configuration_contract
tests.test_stage_a.StageATests.test_matched_parameters_causality_and_gradients
tests.test_stage_a.StageATests.test_recurrence_matches_numpy_and_is_bounded
tests.test_stage_a.StageATests.test_t2_design_tier_parameter_formula
```
