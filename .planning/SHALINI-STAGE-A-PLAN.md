---
phase: stage-a
plan: 01
type: execute
wave: 1
depends_on: []
files_modified: [brain/research, tests/test_stage_a.py, docs/research, docs/benchmarks/shalini-stage-a-results.json]
autonomous: true
must_haves:
  truths:
    - "The T1 implementation and existing user data remain unchanged."
    - "Architecture candidates have equal parameters, tokens and evaluation data."
    - "No pretrained external model is used by research training or inference."
---

Starting revision `c27483513bc3d88690811ef6b4e29c9bf726dd54`. Stage A is separately authorized neural research. Phase 07 remains target-pending and Phase 08 remains unstarted. No voice work is included. Reuse TensorFlow CPU and existing T1 attention, norm, FFN and tokenizer. Three 71,088-parameter prototypes run 80 updates each for seeds 117, 211 and 307, batch 8 on a generated fixed-length structured ASCII dataset. A pilot validates the harness, followed by nine final small training runs with the evaluation frozen. Keep combined training below 15 minutes, use two intra-op threads and one inter-op thread, and require a 768 MiB available-RAM admission floor. Checkpoints and scratch results use fresh directories. There are no corpus or model downloads. A model run failure is recorded and investigated. Rollback removes the isolated research addition, preserving every original checkpoint and Core path.

<task type="auto">
  <name>A1 — T1 audit</name>
  <files>brain/transformer and existing checkpoints</files>
  <action>Reproduce topology, native inference and training provenance.</action>
  <verify>Compare loaded parameter count and artifacts with audit evidence.</verify>
  <done>Record observed result and remaining uncertainty.</done>
</task>

<task type="auto">
  <name>A2 — Baseline</name>
  <files>brain/research/stage_a_experiment.py</files>
  <action>Measure local T1 in a fresh CPU process.</action>
  <verify>Record cold/warm times, full-prefix generation, loss and resources.</verify>
  <done>Record observed result and remaining uncertainty.</done>
</task>

<task type="auto">
  <name>A3 — Architecture research</name>
  <files>docs/research</files>
  <action>Review transformer, GQA, recurrent-attention and state-space primary sources.</action>
  <verify>Identify inherited concepts and measured versus projected costs.</verify>
  <done>Record observed result and remaining uncertainty.</done>
</task>

<task type="auto">
  <name>A4 — Prototypes</name>
  <files>brain/research/stage_a_models.py</files>
  <action>Implement three parameter-matched models using the existing neural primitives.</action>
  <verify>Test shapes, causality, gradients, finite values and serialization.</verify>
  <done>Record observed result and remaining uncertainty.</done>
</task>

<task type="auto">
  <name>A5 — Controlled experiments</name>
  <files>brain/research/stage_a_experiment.py</files>
  <action>Train three candidates with three seeds and one disjoint generated dataset.</action>
  <verify>Preserve raw runs, compare held-out loss and CPU cost.</verify>
  <done>Record observed result and remaining uncertainty.</done>
</task>

<task type="auto">
  <name>A6 — T2 specification</name>
  <files>docs/research/SHALINI_T2_ARCHITECTURE_SPEC.md</files>
  <action>Select an engineering baseline after results and define Micro, Small, Extended.</action>
  <verify>Verify equations, parameter formula and cache/resource estimates.</verify>
  <done>Record observed result and remaining uncertainty.</done>
</task>

<task type="auto">
  <name>A7 — Verification</name>
  <files>tests/test_stage_a.py and GSD</files>
  <action>Rerun existing regression and record research limits.</action>
  <verify>Commit scoped research with the release gates still open.</verify>
  <done>Record observed result and remaining uncertainty.</done>
</task>

All seven tasks were executed. The [Stage A acceptance](../docs/research/SHALINI_STAGE_A_ACCEPTANCE.md) records the ten research gates and limitations. Final model hashes reproduced the pilot despite correcting its arithmetic diagnostic. The raw JSON retains both matrices. The [verification record](SHALINI-STAGE-A-VERIFICATION.md) fingerprints the reviewed source and evidence.
