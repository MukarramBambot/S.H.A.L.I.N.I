# Brain V3.1 end-to-end audit results

Development host only. Fresh regression ran **123 tests, 122 passed, zero failed, one skipped**. All six rebrand checks passed. The skipped symlink test requires Windows privilege 1314. The regression emitted an unclosed SQLite connection warning at interpreter exit.

| Scenarios | Evidence from this audit |
| --- | --- |
| A–E, cold start and model modes | Actual terminal and local engine processes generated with T1 and Qwen. The isolated terminal denied Python network access, native process launch and llama artifact access. Auto selected Qwen on an absent T1 checkpoint and recorded the reason. OS-level offline enforcement was outside this probe. |
| F–I, memory | Fresh real terminal processes stored, reopened, corrected and forgot a fixture. Captured prompts excluded obsolete and other-project values. Reopened SQLite, FTS and TOON agreed. |
| J–L, tasks and writes | The actual terminal verified a typed calculation. The full regression ran typed multi-step workflows and native disposable NTFS writes with controlled consent, denial, readback and rollback. No new human consent exercise was performed. |
| M, coding | Qwen passed a Python AST fixture. The evaluator did not execute generated code. An independent interactive coding workflow remains pending for Phase 08. |
| N–Q, cancellation and stability | Regression exercised model cancellation and typed task cancellation. A live Qwen owner rejected a second process, then its native child exited after owner termination. Injected low available RAM caused refusal and the subsequent live T1 request generated. Regression covered restart inspection without replay. |
| R, terminal | Real terminal accepted input, recalled a fixture, generated neural output, verified a typed task and exited. |
| S–U, GUI | Fresh app-native automation opened Dashboard, HUD and Overlay. All accepted a deterministic request, displayed a T1-labeled neural reply and closed. These probes used pre-initialized TensorFlow. Earlier Phase 07 runs recorded native cancellation and unload for all three windows. GUI memory and cancellation were outside the fresh GUI probes. |
| V–W, backend switching and repeats | Live owner handoff and Auto fallback reran. The Phase 07 repeated matrix remains development evidence. Long-duration stability was not rerun. |
| X, target laptop | BLOCKED. No physical i3-1215U / 8 GB results. |
| Y, regression | Passed with the permission skip recorded above. |

## Scored model probes

The fixed native prompts scored instruction following, arithmetic, multi-step reasoning, logic, and coding. T1 scored **0/5**. Qwen scored **3/5**, passing instruction following, arithmetic, and the Python AST check. Both retrieved the expected memory and excluded the other-project decoy. Both answered the separately scored memory probe incorrectly in this run. Earlier Qwen recall successes remain historical evidence. Unsupported-request refusal and broader consistency remain unevaluated in this audit.

[Raw model scores, GUI timings and lifecycle evidence](benchmarks/shalini-brain-v3.1-master-audit.json)
