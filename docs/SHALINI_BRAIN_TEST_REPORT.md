# SHALINI Brain V1 — Comprehensive Test Report

**Execution Date:** 2026-11-16  
**Environment:** Windows 11, Python 3.14.4 (Global), TensorFlow 2.22.0rc0, Keras 3.15.1  

---

## 1. Test Suite Results (`test_brain_v1.py`)

| Test Case | Component | Result | Notes |
|---|---|---|---|
| `test_toon_primitive_roundtrip` | TOON Codec | **PASS** | Int, float, bool, None, string round-trip |
| `test_toon_tabular_format` | TOON Codec | **PASS** | 56% token compression verified |
| `test_sqlite_fts_and_projects` | SQLite Store | **PASS** | Project persistence and FTS5 search |
| `test_task_checkpoint_recovery`| SQLite Store | **PASS** | Task checkpoints and state snapshots |
| `test_cpu_inference_adapter` | Inference | **PASS** | Native CPU generation without Ollama |
| `test_intent_and_planner` | Cognition | **PASS** | Intent classification and DAG task graph |
| `test_research_query_generation` | Research | **PASS** | Multi-keyword expansion |
| `test_ast_mapper` | Coding | **PASS** | AST class and function extraction |
| `test_patch_engine_and_rollback`| Coding | **PASS** | Targeted patch application and backup rollback |
| `test_resource_monitor` | Governance | **PASS** | psutil process memory monitoring (<21 MB) |
| `test_brain_core_ask` | Core Controller | **PASS** | End-to-end cognitive loop execution |
| `test_tensorflow_transformer_architecture` | Research Transformer | **PASS** | Forward pass and gradient backprop verified |

**Total:** 12 Tests | **12 Passed** | **0 Failed** | **0 Errors**

---

## 2. Legacy Integration Verification

- `test_rebrand_integrity.py`: **PASS** (SHALINI constants, prompts, aliases, DB migration).
- `test_shalini.py`: **PASS** (27 tools registered, schemas intact, memory roundtrip).
