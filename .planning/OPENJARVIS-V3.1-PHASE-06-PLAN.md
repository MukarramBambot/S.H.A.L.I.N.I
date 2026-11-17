---
phase: v3.1-06
plan: 01
type: execute
wave: 1
depends_on: [v3.1-05]
files_modified: [brain/transformer, brain/inference, brain/core.py, brain/application.py, tests, docs]
autonomous: true
must_haves:
  truths:
    - "T1-only generates from local SHALINI weights without llama.cpp."
    - "Auto discloses fallback and cannot retry acted requests."
    - "Training, task evidence and model capability are evaluated separately."
---

Baseline `825c37c0df6691738fae5b0c2de4800e46ffcaa5`. Phases 02–05 cover the NTFS consent boundary, single text host, durable workflow state, scoped SQLite and TOON, and exact backend context selection. The local reference manifest reports 25,824 parameters, 1,024 positions, 258 UTF-8 byte and control IDs, hidden size 32, one pre-RMSNorm decoder block, two query heads and one KV head of width 16, RoPE, SwiGLU width 64 and untied output weights. Keras initializes and executes SHALINI's own layers, and TensorFlow CPU supplies tensor operations and autograd. Adam state lives in a NumPy optimizer archive and the checkpoint records 48 trained steps. The reference validation used longer strings from the same trivial cycle. It is evidence of sequence learning only. Both text models already use the same application host, and T1 needs no llama.cpp execution. Missing coverage includes artifact integrity, exact resume equivalence, token/API diagnostics, explicit Auto and independent app acceptance.

Work proceeds in order, with tokenizer and layer validation preceding training and isolated inference. The default remains tools. Keep the reference checkpoint intact. New runs use disposable CPU-only directories and synthetic examples. Risks include archive/resource abuse, startup fallback misattribution, cancellation races, and conflating synthetic loss with language accuracy. Rollback reverts the code, selects the prior explicit mode and discards new disposable checkpoints. SQLite remains authoritative.

<task type="auto">
  <name>06.1 — Architecture audit</name>
  <files>existing T1 and acceptance records</files>
  <action>Verify the reference topology and reproduce baseline.</action>
  <verify>Review manifest, layers and regression output.</verify>
  <done>Record observed evidence and any unmet requirement.</done>
</task>

<task type="auto">
  <name>06.2 — Backend interface</name>
  <files>brain/inference/interface.py, brain/application.py, brain/core.py</files>
  <action>Expose tokenization and execution identity with startup-only Auto fallback.</action>
  <verify>Verify exclusive modes and fallback journal.</verify>
  <done>Record observed evidence and any unmet requirement.</done>
</task>

<task type="auto">
  <name>06.3 — Tokenizer</name>
  <files>brain/transformer/tokenizer.py</files>
  <action>Validate byte IDs, Unicode and version compatibility.</action>
  <verify>Run round trips and invalid input fixtures.</verify>
  <done>Record observed evidence and any unmet requirement.</done>
</task>

<task type="auto">
  <name>06.4 — Transformer</name>
  <files>brain/transformer/architecture.py, brain/transformer/config.py</files>
  <action>Validate input and configuration without changing weights.</action>
  <verify>Check causality, norms, shapes and gradients.</verify>
  <done>Record observed evidence and any unmet requirement.</done>
</task>

<task type="auto">
  <name>06.5 — Training and recovery</name>
  <files>brain/transformer/experiment.py</files>
  <action>Keep bounded training and add checkpoint validation and split metadata.</action>
  <verify>Compare held-out loss and resumed logits.</verify>
  <done>Record observed evidence and any unmet requirement.</done>
</task>

<task type="auto">
  <name>06.6 — Independent inference</name>
  <files>brain/inference/shalini_t1_backend.py</files>
  <action>Expose exact counts and cancellation-safe decoding.</action>
  <verify>Generate on CPU with GGUF artifacts inaccessible.</verify>
  <done>Record observed evidence and any unmet requirement.</done>
</task>

<task type="auto">
  <name>06.7 — Application integration</name>
  <files>brain/core.py, brain/application.py</files>
  <action>Expose real model identity through the existing text host.</action>
  <verify>Exercise terminal, Dashboard, HUD and Overlay.</verify>
  <done>Record observed evidence and any unmet requirement.</done>
</task>

<task type="auto">
  <name>06.8 — Capability evaluation</name>
  <files>tests and acceptance report</files>
  <action>Separate model outputs from deterministic task and memory correctness.</action>
  <verify>Score fixed prompts on both backends.</verify>
  <done>Record observed evidence and any unmet requirement.</done>
</task>

<task type="auto">
  <name>06.9 — Security and performance</name>
  <files>tests and native probes</files>
  <action>Verify format, resource limits and authorization.</action>
  <verify>Rerun regressions and measure available hardware.</verify>
  <done>Record observed evidence and any unmet requirement.</done>
</task>

<task type="auto">
  <name>06.10 — Acceptance and commit</name>
  <files>docs and .planning</files>
  <action>Record gates and commit verified scope.</action>
  <verify>Identify remaining gaps and stop before Phase 07.</verify>
  <done>Record observed evidence and any unmet requirement.</done>
</task>

The [verification record](OPENJARVIS-V3.1-PHASE-06-VERIFICATION.md) binds the reviewed file set. The [acceptance report](../docs/SHALINI_BRAIN_V3_1_PHASE_06_ACCEPTANCE.md) records all seven gates and the measured limitations.
