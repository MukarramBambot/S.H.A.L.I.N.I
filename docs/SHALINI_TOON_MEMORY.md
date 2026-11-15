# SHALINI Brain V1 — TOON Context & SQLite Memory Design

## 1. TOON (Token-Oriented Object Notation)

TOON is an optimized serialization specification designed to pass structured context into transformer prompts with minimal token overhead.

### Key Syntax Features:
- **Tabular Lists:** Represented via `[col1|col2|...]` headers followed by `|val1|val2|...|` rows, eliminating repeated JSON keys, brackets, and colons.
- **Hierarchical Maps:** Clean YAML-like indentation without trailing commas or redundant quotes.
- **Type Compaction:** `true` ➔ `t`, `false` ➔ `f`, `None` ➔ `~`.

### Benchmark Results (TOON vs Compact JSON):
- **Test Dataset:** 20 structured task records (`task_id`, `department`, `status`, `latency_ms`).
- **Compact JSON Size:** 1,671 characters
- **TOON Size:** 728 characters
- **Size & Token Reduction:** **56.43% reduction**
- **Serialization Speed:** 0.044 ms (encode) / 0.11 ms (decode)
- **Round-Trip Validation:** 100% exact fidelity

---

## 2. Database Schema (`brain/data/db/brain.db`)

Managed by `BrainSQLiteStore`:
1. `projects`: High-level workspaces and repository paths.
2. `tasks`: Active and archived tasks with plans and execution statuses.
3. `checkpoints`: Step-by-step state snapshots for pause and recovery.
4. `architecture_decisions`: Persistent Architecture Decision Records (ADRs).
5. `research_sources`: Verified web sources and cryptographic content hashes.
6. `brain_fts`: FTS5 virtual table supporting fast porter-stemmed keyword search across all entities.
