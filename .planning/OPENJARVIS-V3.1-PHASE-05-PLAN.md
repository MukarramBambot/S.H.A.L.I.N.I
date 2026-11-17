---
phase: v3.1-05
plan: 01
type: execute
wave: 1
depends_on: [v3.1-04]
files_modified: [brain/knowledge/sqlite_store.py, brain/knowledge/project_memory.py, brain/knowledge/memory_manager.py, brain/coding/code_cache.py, brain/cognition/reasoning.py, brain/inference/llama_backend.py, brain/inference/shalini_t1_backend.py]
autonomous: true
must_haves:
  truths:
    - "Retrieval stays scoped and treats persisted content as data."
    - "Native tokenizers protect the required instructions and latest user message."
    - "The task journal remains authoritative and never replays side effects."
---

Baseline `5da598468104be43d4c04915e6e75d1e0ac13907`. SQLite WAL is authoritative. TOON serializes recall and supports a legacy file migration. Conversation turns have a bounded per-project, per-interface window. Explicit user facts use JSON payloads and scoped FTS rows, and Phase 04 journals verified task evidence. FTS ranking has no freshness tie-break, CodeCache serves old source without checking the file, and backends reject overflow without selecting a smaller context. No new storage or inference dependency is needed.

Each package reuses the named component, retains project checks, and depends on preceding packages except CodeCache and token budgeting, which depend on the audit. Revert the package's code on rollback; retain the original SQLite payloads and existing TOON backups. Use disposable database copies for rollback tests. New derived indexes can be rebuilt locally.

<task type="auto">
  <name>05.1 — Architecture audit</name>
  <files>Existing SQLite, TOON and Core</files>
  <action>Record authoritative storage, trust boundaries and rollback</action>
  <verify>Validate baseline and document gaps</verify>
  <done>Observed results recorded with limitations.</done>
</task>

<task type="auto">
  <name>05.2 — Contracts and provenance</name>
  <files>MemoryRecord and task journal</files>
  <action>Add compatible update metadata and explicit verified task provenance</action>
  <verify>Reopen legacy and current records</verify>
  <done>Observed results recorded with limitations.</done>
</task>

<task type="auto">
  <name>05.3 — Retrieval and ranking</name>
  <files>SQLite FTS and ProjectMemory</files>
  <action>Bound candidates, rank evidence and deduplicate</action>
  <verify>Test labeled relevance and stale exclusions</verify>
  <done>Observed results recorded with limitations.</done>
</task>

<task type="auto">
  <name>05.4 — Scope isolation</name>
  <files>Project IDs and trusted history channels</files>
  <action>Enforce scoped queries and recovery</action>
  <verify>Test cross-project hits and malformed scope</verify>
  <done>Observed results recorded with limitations.</done>
</task>

<task type="auto">
  <name>05.5 — Lifecycle</name>
  <files>MemoryManager transactions</files>
  <action>Preserve stable correction IDs and prevent automatic resurrection</action>
  <verify>Test correction, deletion and rollback</verify>
  <done>Observed results recorded with limitations.</done>
</task>

<task type="auto">
  <name>05.6 — CodeCache freshness</name>
  <files>Existing AST index</files>
  <action>Fingerprint bounded sources and prune stale rows conditionally</action>
  <verify>Test same-mtime edits, deletion and rename</verify>
  <done>Observed results recorded with limitations.</done>
</task>

<task type="auto">
  <name>05.7 — Exact context budgets</name>
  <files>Native tokenizer paths</files>
  <action>Drop optional context only after exact token checks</action>
  <verify>Test Qwen and T1 overflow and required prompts</verify>
  <done>Observed results recorded with limitations.</done>
</task>

<task type="auto">
  <name>05.8 — Integration and acceptance</name>
  <files>Phase 04 Core and existing text launchers</files>
  <action>Exercise disposable data and verify each gate independently</action>
  <verify>Run regression, local acceptance and report remaining gaps</verify>
  <done>Observed results recorded with limitations.</done>
</task>

## Execution record

All eight packages were implemented and checked. The [verification record](OPENJARVIS-V3.1-PHASE-05-VERIFICATION.md) binds the verified file set. The [acceptance report](../docs/SHALINI_BRAIN_V3_1_PHASE_05_ACCEPTANCE.md) records native runs, database migration, timings, regression results and the scope of each gate.
