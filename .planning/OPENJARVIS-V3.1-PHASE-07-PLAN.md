---
phase: v3.1-07
plan: 01
type: execute
wave: 1
depends_on: [v3.1-06]
files_modified: [brain/resources, brain/inference, brain/core.py, brain/application.py, brain/knowledge, tests, docs]
autonomous: true
must_haves:
  truths:
    - "Only one managed local model can own resources across desktop processes."
    - "Optimizations preserve deterministic inference, authorization and project scope."
    - "Actual target hardware evidence is required for completion."
---

Baseline `6000855e69b5889c9d33738efe333e677e966fba`. CoreHost serializes a process-local Core. Separate text processes can each load a local model. TensorFlow owns T1 weights in the Python process. llama.cpp owns Qwen weights in a child. Existing caps protect current RSS and available memory, but provide no cross-process admission. Qwen uses four threads in ECO. T1 eagerly recomputes its full prefix and has no default TensorFlow thread cap. Deterministic commands still trigger initial model loading through the application host. SQLite opens short-lived WAL connections, and CodeCache validates bounded source bytes before recall.

Work proceeds in order. Benchmarks use disposable stores and existing local checkpoints. The host has a Core 5 210H and 16,788,951,040 bytes of RAM. Model compute runs on CPU. The actual i3/8 GB target is unavailable. Roll back by reverting the relevant package and rerunning the pinned benchmark. No application data migration or weight conversion is required. Keep model-execution identity, project boundaries and strict tool authorization through all packages.

<task type="auto">
  <name>07.1 — Baseline</name>
  <files>tests/phase07_benchmark.py</files>
  <action>Run repeated cold processes and warm prompts against the pinned revision.</action>
  <verify>Preserve raw CPU, memory, latency, I/O and identity samples.</verify>
  <done>Record measurements, regression results and acceptance status.</done>
</task>

<task type="auto">
  <name>07.2 — Governor</name>
  <files>brain/resources</files>
  <action>Extend the existing budgets and apply per-profile CPU settings.</action>
  <verify>Inject measured pressure without consuming physical RAM.</verify>
  <done>Record measurements, regression results and acceptance status.</done>
</task>

<task type="auto">
  <name>07.3 — Ownership</name>
  <files>brain/core.py and brain/inference</files>
  <action>Use a crash-released per-user lease and contain the native subprocess.</action>
  <verify>Test contention and owner termination.</verify>
  <done>Record measurements, regression results and acceptance status.</done>
</task>

<task type="auto">
  <name>07.4 — T1 decode</name>
  <files>brain/transformer and brain/inference</files>
  <action>Profile dynamic graph decode and compare with eager output.</action>
  <verify>Require token parity, bounded cost and improved warm throughput.</verify>
  <done>Record measurements, regression results and acceptance status.</done>
</task>

<task type="auto">
  <name>07.5 — Qwen</name>
  <files>brain/inference/llama_backend.py</files>
  <action>Apply measured settings without changing weights or implicit backend identity.</action>
  <verify>Measure startup, generation and orphan cleanup.</verify>
  <done>Record measurements, regression results and acceptance status.</done>
</task>

<task type="auto">
  <name>07.6 — GUI and startup</name>
  <files>brain/application.py and text launchers</files>
  <action>Defer work that is unnecessary for deterministic requests and expose real stages.</action>
  <verify>Exercise all real launchers during load and inference.</verify>
  <done>Record measurements, regression results and acceptance status.</done>
</task>

<task type="auto">
  <name>07.7 — Memory</name>
  <files>brain/knowledge and brain/coding</files>
  <action>Remove persistent WAL setup from hot reads if beneficial.</action>
  <verify>Repeat retrieval and preserve correction, deletion and source validation.</verify>
  <done>Record measurements, regression results and acceptance status.</done>
</task>

<task type="auto">
  <name>07.8 — Recovery</name>
  <files>tests/test_phase07_resources.py</files>
  <action>Bound load and generation pressure handling.</action>
  <verify>Retry after contention and interrupted load.</verify>
  <done>Record measurements, regression results and acceptance status.</done>
</task>

<task type="auto">
  <name>07.9 — Target hardware</name>
  <files>benchmark and documentation</files>
  <action>Publish bounded Windows runner and evidence return instructions.</action>
  <verify>Block G6 pending actual i3 and 8 GB results.</verify>
  <done>Record measurements, regression results and acceptance status.</done>
</task>

<task type="auto">
  <name>07.10 — Acceptance</name>
  <files>docs and .planning</files>
  <action>Record results and commit verified scope.</action>
  <verify>Verify status and stop before Phase 08.</verify>
  <done>Record measurements, regression results and acceptance status.</done>
</task>

Development implementation and verification are finished. The [verification record](OPENJARVIS-V3.1-PHASE-07-VERIFICATION.md) binds the reviewed files. Work package 07.9 and G6 remain blocked pending the device results described in the [acceptance report](../docs/SHALINI_BRAIN_V3_1_PHASE_07_ACCEPTANCE.md).
