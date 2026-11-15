# SHALINI Brain V1 — System Architecture & Cognitive Design

## 1. System Overview

**SHALINI Brain V1** is an autonomous, lightweight, token-prediction-based intelligence engine designed from the ground up for low-end hardware (e.g. Windows 11, Intel Core i3-1215U, 8 GB RAM, integrated graphics).

The brain operates without requiring Ollama or mandatory external cloud APIs for normal local operation. It introduces:
- A model-independent inference backend interface with a native CPU-first execution adapter.
- An experimental decoder-only causal transformer in TensorFlow and Keras featuring Grouped-Query Attention (GQA), SwiGLU feed-forward networks, and RMSNorm.
- A **TOON (Token-Oriented Object Notation)** codec yielding >50% token reduction over JSON for structured project knowledge.
- Persistent SQLite storage with Write-Ahead Logging (WAL) and FTS5 full-text indexing.
- A 9-stage cognitive loop: `UNDERSTAND` ➔ `RECALL` ➔ `RESEARCH` ➔ `PLAN` ➔ `ACT` ➔ `VERIFY` ➔ `REFLECT` ➔ `REMEMBER` ➔ `RESPOND`.
- AST-based repository intelligence and safe patch execution with automated rollback.
- A multi-tier resource governor (ECO, BALANCED, PERFORMANCE).

---

## 2. Architectural Blueprint

```
                      ┌──────────────────────────────────────────────┐
                      │              SHALINI BRAIN CORE              │
                      │               (brain/core.py)                │
                      └──────────────────────┬───────────────────────┘
                                             │ User Request
                                             ▼
                      ┌──────────────────────────────────────────────┐
                      │             COGNITIVE CONTROLLER             │
                      │       (brain/cognition/reasoning.py)         │
                      │  UNDERSTAND ➔ RECALL ➔ PLAN ➔ ACT ➔ REMEMBER │
                      └───────┬──────────────┬──────────────┬────────┘
                              │              │              │
                              ▼              ▼              ▼
 ┌──────────────────────────────┐  ┌────────────────┐  ┌──────────────────────┐
 │       KNOWLEDGE & TOON       │  │ INFERENCE HUB  │  │  CODING & RESEARCH   │
 ├──────────────────────────────┤  ├────────────────┤  ├──────────────────────┤
 │ - TOONCodec (toon_codec.py)  │  │ - CPURuntime   │  │ - RepositoryMapper   │
 │ - BrainSQLiteStore (FTS5)    │  │ - Llama-cpp    │  │ - PatchEngine        │
 │ - ProjectMemory (decisions)  │  │ - ModelConfig  │  │ - SafeToolRunner     │
 │ - a.toon artifact context    │  │ - Benchmarks   │  │ - ResearchEngine     │
 └──────────────────────────────┘  └────────────────┘  └──────────────────────┘
                              │              ▲
                              ▼              │
                      ┌──────────────────────────────────────────────┐
                      │              RESOURCE GOVERNOR               │
                      │       (brain/resources/monitor.py)           │
                      │       ECO Profile: <150MB Idle RAM           │
                      └──────────────────────────────────────────────┘
```

---

## 3. Cognitive Pipeline Workflow

1. **UNDERSTAND:** `IntentClassifier` analyzes user prompts to differentiate between `coding`, `research`, `debug`, `architecture`, and `chat`.
2. **RECALL:** `ProjectMemory` queries `brain.db` via FTS5 and formats active decisions and project constraints into concise TOON format.
3. **PLAN:** `CognitivePlanner` generates bounded, dependency-aware task graphs.
4. **ACT:** `InferenceBackend` generates token completions with budget controls.
5. **REMEMBER:** Architecture decisions, task checkpoints, and research findings are automatically committed to SQLite.
6. **RESPOND:** Outputs are returned with latency, memory delta, and resource telemetry.
