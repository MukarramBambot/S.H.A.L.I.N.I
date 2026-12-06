# SHALINI AI

**An Independent, Model-Free Brain Core for Offline AI Assistance**

[![Python](https://img.shields.io/badge/python-3.14.4%20(Windows%20x64)-3776AB?style=flat-square&logo=python&logoColor=white)](requirements/README.md)
[![License](https://img.shields.io/badge/license-MIT-blue?style=flat-square)](LICENSE)
[![Status](https://img.shields.io/badge/status-restricted%20acceptance%20%7C%20pre--release-orange?style=flat-square)](.planning/STATE.md)

> **SHALINI** — **S**omewhat **H**yperactive **A**ssistant for **L**imitless **I**nnovation & **N**erdy **I**deas.  
> An independent, local-first, offline-first AI assistant and modular personal operating system built around a deterministic, CPU-first **Independent Brain Core**.

SHALINI is engineered to understand supported commands, run bounded symbolic reasoning, construct goal-based task plans, retrieve and persist scoped SQLite/TOON knowledge, inspect Python codebases via static AST analysis, and execute reviewed local tools **without requiring Ollama, Qwen, `llama.cpp`, TensorFlow, or cloud LLM APIs**. Neural models such as the experimental **SHALINI-T1** transformer are strictly optional and never own tool authorization or system control.

---

## What Makes SHALINI Different?

Conventional AI assistants are thin wrappers around a language model:

```text
Conventional Assistant:  User -> LLM -> Unverified Response
```

SHALINI separates deterministic cognition, memory, authorization, and execution from optional neural inference:

```text
SHALINI Brain Core:      User -> Independent Brain Core -> Intent / Planner / Symbolic Reasoner / Memory / Trusted Tools -> Verified Result
```

- **Model-free by default for supported tasks:** Startup, command parsing, rational arithmetic, symbolic inference, goal planning, scoped memory lookup, and static AST project inspection operate offline with zero neural weights loaded.
- **No model-granted authority:** Neither optional neural outputs nor retrieved memory records can authorize filesystem mutations or program execution.
- **Explicit scope:** Independence applies to implemented deterministic tasks and reviewed workflows; open-ended general-purpose natural-language generation remains a separate optional capability.

---

## Key Features

- **Independent Brain Core (`brain/independent_core.py`):** Model-free startup (`CoreResourceAdapter`), request lifecycle coordination (`RequestCoordinator`), strict deadlines, cancellation, and typed error outcomes without loading `BackendManager` or any LLM.
- **Deterministic Intent Understanding (`brain/cognition/intent.py`):** Versioned command grammar (`shalini.intent/1`), whitespace normalization, longest-alias matching, typed argument extraction, ambiguity detection, missing-argument clarification, and safe rejection of unsupported input.
- **Symbolic Reasoning (`brain/cognition/symbolic_engine.py`):** Typed facts, variable-binding rules (`?x`), equality/comparison predicates, bounded inference depth/steps, cycle prevention, contradiction detection (`TRUE`, `FALSE`, `UNKNOWN`, `CONFLICTED`), and full fact/rule provenance (`trusted_for_auth=False`).
- **Goal-Based Planning (`brain/cognition/planner.py`):** Bounded `GoalPlanner` with preconditions, postconditions, resource costs, deadline propagation, cycle detection, and bounded replanning (`grants_permission=False`).
- **Knowledge and Memory (`brain/knowledge/`):** SQLite WAL + FTS5 persistence, TOON schema templates (`brain/data/a.toon`), `KnowledgeGraph` entity/relation facts with `project_id`/`owner_id` isolation, revision conflict tracking, TTL expiration, and restart recovery.
- **Verified Experience Learning (`brain/knowledge/knowledge_graph.py`):** Stores verified workflow outcomes as advisory suggestions (`requires_authorization=True`, `auto_replay=False`) without replaying side effects or bypassing current permissions.
- **Reviewed Skill Registry (`brain/cognition/skill_registry.py`):** Immutable `SkillSpec` catalog (`shalini.skill/1`) that rejects untrusted or memory-injected procedures.
- **Bounded Task Execution (`brain/cognition/task_executor.py`):** Connects intent, planning, skill validation, `CapabilityRegistry`, `KnowledgeGraph`, and `DeterministicResponseFormatter` (`shalini.response/1`).
- **Static Coding Assistance (`brain/coding/project_inspector.py`):** Single-pass Python AST inspection extracting functions, classes, methods, imports, duplicate imports, `__main__` entry points, syntax errors, and local dependency cycles using a bounded LRU cache (`BoundedASTCache`) without importing or executing project code.
- **Windows Security & Containment (`tools/`, `brain/worker_supervisor.py`):** Explicit consent bound to SHA-256 operation fingerprints, `SQLiteRequestClaims` replay protection, local NTFS KTM transactions with ancestor handle pinning, `commit_outcome_unknown` preservation, `KillOnCloseJob` worker containment, and pinned `hostname`-only program execution.
- **Resource Efficiency (`brain/resources/`):** CPU-first `CORE-ONLY` profile (`enable_gpu=False`), RAM admission checks via `ResourceBudget.admit_core()`, and low-memory refusal without GPU or `ModelLease` reservations.
- **Optional Neural Models (`brain/transformer/`, `brain/backends/`):** Explicit opt-in support for the experimental **SHALINI-T1** TensorFlow/Keras decoder-only transformer and legacy/optional local GGUF or router adapters.

---

## System Architecture

```mermaid
flowchart LR
    UI["User Interfaces\n(Terminal / Dashboard / HUD / Overlay / Programmatic API)"] --> Core["Independent Brain Core\n(RequestCoordinator + IndependentCore)"]
    Core --> Intent["Intent Engine\n(CommandRegistry)"]
    Intent --> Planner["Goal Planner\n(GoalPlanner)"]
    Planner --> Reasoner["Symbolic Reasoner\n(SymbolicEngine + ReasoningCore)"]
    Reasoner --> Skills["Verified Skill Registry\n(SkillRegistry)"]
    Skills --> Auth["Trusted Authorization\n(StrictPermissionAdapter + Consent Fingerprint)"]
    Auth --> Exec["Tool Executor\n(CapabilityRegistry + IndependentTaskExecutor)"]
    Exec --> Verify["Effect Verification\n(NTFS Pinning + SQLiteRequestClaims)"]
    Verify --> Result["Deterministic Result\n(DeterministicResponseFormatter)"]

    Mem["Memory Engine\n(ContextStore + KnowledgeGraph)"] -. shared service .-> Core
    Gov["Resource Governor\n(ResourceBudget + CORE-ONLY Profile)"] -. admission & deadlines .-> Core
    T1["Optional SHALINI-T1\n(Opt-in Neural Backend)"] -. optional / never authorizes .-> Core
```

---

## Model-Free Execution Flow

For a supported instruction such as:

> `"Inspect my Python project, identify its functions and classes, save the findings and summarize them."`

SHALINI executes without loading any language model:

1. **Parse instruction:** `CommandRegistry` normalizes the input and matches `inspect_project` with `path="."` and `save_summary_path="summary.json"`.
2. **Validate scope & admission:** `RequestCoordinator` and `CoreResourceAdapter` verify original deadlines, cancellation state, `MemoryScope`, and `CORE-ONLY` RAM admission.
3. **Construct bounded plan:** `GoalPlanner` builds a 3-step `GoalPlan` (`list_dir` → `inspect_ast` → `save_summary`) with `grants_permission=False`.
4. **Validate skills & tools:** `IndependentTaskExecutor` verifies reviewed skills in `SkillRegistry` and dispatches only through `CapabilityRegistry`.
5. **Authorize & inspect:** `list_directory` and `read_text_file` run with trusted consent, NTFS ancestor pinning, and the 4096-byte read cap.
6. **Extract AST facts:** `analyze_python_source()` parses each `.py` file statically to extract functions, classes, methods, imports, duplicate imports, entry points, and dependency cycles.
7. **Persist verified knowledge:** `KnowledgeGraph` stores the verified summary under `(project_id, owner_id)` and records an advisory `VerifiedExperience`.
8. **Commit summary safely:** `write_text_file` writes `summary.json` via a local NTFS transaction (`WindowsWriter`) bound to the consent fingerprint and verifies the committed bytes.
9. **Format response:** `DeterministicResponseFormatter` emits canonical `shalini.response/1` JSON with `verification="verified"`.

**Grammar limitations:** `CommandRegistry` is intentionally bounded to registered commands, aliases, arithmetic expressions, `/reason`, and `/memory`. Arbitrary conversational prompts return `status="unsupported"` rather than guessing or silently invoking an LLM.

---

## Core Modules

| Layer | Module Path | Responsibility |
|---|---|---|
| **Independent Core** | [brain/independent_core.py](brain/independent_core.py) | `IndependentCore` and `independent_runtime()` model-free entry point |
| **Contracts** | [brain/contracts/independent.py](brain/contracts/independent.py) | `ModelFreeConfig`, `CoreResourceAdapter`, `OptionalNeuralStatus` |
| **Lifecycle & Replay** | [brain/contracts/lifecycle_runtime.py](brain/contracts/lifecycle_runtime.py), [brain/contracts/request_claims.py](brain/contracts/request_claims.py) | `RequestCoordinator`, state machine, `SQLiteRequestClaims` journal |
| **Intent & Formatting** | [brain/cognition/intent.py](brain/cognition/intent.py), [brain/cognition/response_formatter.py](brain/cognition/response_formatter.py) | `CommandRegistry` (`shalini.intent/1`), `DeterministicResponseFormatter` |
| **Symbolic & Planning** | [brain/cognition/symbolic_engine.py](brain/cognition/symbolic_engine.py), [brain/cognition/planner.py](brain/cognition/planner.py) | `SymbolicEngine` (`TRUE`/`FALSE`/`UNKNOWN`/`CONFLICTED`), `GoalPlanner` |
| **Reasoning & Skills** | [brain/cognition/verified_reasoning.py](brain/cognition/verified_reasoning.py), [brain/cognition/skill_registry.py](brain/cognition/skill_registry.py) | Phase 05 `ReasoningCore` DAG, reviewed `SkillRegistry` |
| **Task Execution** | [brain/cognition/task_executor.py](brain/cognition/task_executor.py) | `IndependentTaskExecutor` bounded workflow orchestration |
| **Coding Analysis** | [brain/coding/project_inspector.py](brain/coding/project_inspector.py), [brain/coding/code_cache.py](brain/coding/code_cache.py) | Static Python AST inspection, `BoundedASTCache`, `CodeCacheIndex` |
| **Knowledge & Memory** | [brain/knowledge/knowledge_graph.py](brain/knowledge/knowledge_graph.py), [brain/knowledge/context_service.py](brain/knowledge/context_service.py) | Scoped `KnowledgeGraph`, `MemoryCore`, `ContextStore` |
| **Tool Execution** | [tools/capabilities.py](tools/capabilities.py), [tools/strict_write.py](tools/strict_write.py), [tools/windows_write.py](tools/windows_write.py), [tools/programs.py](tools/programs.py) | Static `CapabilityRegistry`, NTFS KTM writer, pinned `hostname` probe |
| **Resources & Workers** | [brain/resources/budget.py](brain/resources/budget.py), [brain/resources/profiles.py](brain/resources/profiles.py), [brain/worker_supervisor.py](brain/worker_supervisor.py) | `ResourceBudget`, `CORE-ONLY` profile, `ReadWorkerSupervisor` + `KillOnCloseJob` |
| **Optional Inference** | [brain/transformer/](brain/transformer/), [brain/backends/t1.py](brain/backends/t1.py), [brain/inference/](brain/inference/) | Experimental SHALINI-T1 transformer and optional/legacy model backends |
| **UI Integration** | [brain/application.py](brain/application.py), [main.py](main.py), [shalini_dashboard.py](shalini_dashboard.py), [shalini_hud.py](shalini_hud.py), [shalini_overlay.py](shalini_overlay.py) | `CoreHost` (`mode="independent"` opt-in) and legacy-default UI launchers |

---

## Installation

**Verified target:** Windows 11 x64, CPU-only (designed for Intel Core i3-1215U / 8 GB RAM target; tested on Intel Core 5 210H / 15.64 GiB RAM), **CPython 3.14.4**.  
Minimal Core runtime requires only `psutil==7.2.2` plus the Python standard library (see [requirements/README.md](requirements/README.md) and [requirements/brain-core.in](requirements/brain-core.in)). No Ollama server or model downloads are required.

```powershell
# 1. Clone the repository
git clone https://github.com/MukarramBambot/S.H.A.L.I.N.I.git
cd S.H.A.L.I.N.I

# 2. Create and activate a virtual environment
py -3.14 -m venv .venv-brain-dev
.\.venv-brain-dev\Scripts\Activate.ps1

# 3. Install minimal Brain Core + test dependencies
python -m pip install -r requirements/brain-dev.in

# 4. Run Independent Brain Core tests (no model weights required)
python -m pytest -q -rs tests/test_ib01_independent_core.py tests/test_ib02_cognitive_engine.py tests/test_ib03_task_execution.py tests/test_ib04_acceptance.py
```

For hash-locked offline installation using `scripts/fetch_brain_wheels.py` and `scripts/setup_brain_cpu.ps1`, see [requirements/README.md](requirements/README.md).

**Entry points note:** An official unified CLI launcher for `independent_runtime()` is pending. Existing UI entry points (`main.py`, `shalini_dashboard.py`, `shalini_hud.py`, `shalini_overlay.py`) default to `config.BRAIN_CORE_ENABLED = False` (legacy routing) unless explicitly opted into `CoreHost(mode="independent")`. Use the programmatic API shown below for direct model-free execution.

---

## Usage Examples

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

from brain.contracts import BrainRequest, ContextLimits, ModelSelection, RequestMetadata
from brain.contracts.adapters import MonotonicClock, StrictPermissionAdapter
from brain.contracts.independent import ModelFreeConfig
from brain.contracts.lifecycle import SQLiteRequestClaims
from brain.contracts.memory import MemoryRetentionPolicy, MemoryScope
from brain.independent_core import independent_runtime
from brain.knowledge.context_store import ContextStore
from brain.knowledge.sqlite_store import BrainSQLiteStore
from tools.capabilities import CapabilityRegistry

with TemporaryDirectory(dir=Path.cwd()) as tmp:
    root = Path(tmp)
    (root / "app.py").write_text("def hello():\n    return 'shalini'\n", encoding="utf-8")

    store = BrainSQLiteStore(str(root / "brain.db"))
    store.save_project("demo", "Demo", str(root))
    clock = MonotonicClock()
    ctx = ContextStore(store, MemoryScope("demo", "user", "s1"), MemoryRetentionPolicy(), clock.now)
    ctx.initialize(root / "backup.db", fts=True)

    # Operations that inspect or write files require trusted consent (confirm callback).
    perms = StrictPermissionAdapter("demo", str(root), clock, confirm=lambda tool, preview, caller: True)
    runtime, core = independent_runtime(
        ModelFreeConfig(project_id="demo"),
        ctx,
        SQLiteRequestClaims(store),
        perms,
        capabilities=CapabilityRegistry(),
    )

    def submit(text: str, rid: str):
        req = BrainRequest(
            RequestMetadata(rid, "s1", "demo", "user", rid),
            text,
            monotonic() + 30.0,
            ModelSelection("tools", False),
            ContextLimits(1024, 16),
            project_root=str(root),
        )
        return runtime.submit(req, route="core").result(5)

    print(submit("help", "r1").response.text)                      # Capability discovery (no consent needed)
    print(submit("calculate 12 * 3", "r2").response.text)          # Exact rational arithmetic
    print(submit("project status", "r3").response.text)            # Scoped project metadata
    print(submit("ls .", "r4").response.text)                      # Authorized directory listing (requires consent)
    print(submit("stat app.py", "r5").response.text)               # Approved file metadata (requires consent)
    print(submit("recall shalini", "r6").response.text)            # Explicit memory lookup
    print(submit(
        "Inspect my Python project, identify its functions and classes, save the findings and summarize them.",
        "r7",
    ).response.text)                                               # End-to-end AST inspection + summary.json write

    runtime.shutdown(3)
    core.close()
```

Supported prefixes also include `/memory {...}` (scoped memory CRUD/search) and `/reason {"version":"shalini.reasoning/1","steps":[...]}` (bounded 4-step verified DAG).

---

## Performance

Measured on the **development host** at commit `b10df31` (Intel Core 5 210H, 15.64 GiB RAM, Windows 11, CPython 3.14.4). These are development-host measurements for the Core-only runtime, **not** verified physical Intel Core i3-1215U / 8 GB RAM measurements and **not** full GUI/voice process RSS:

| Metric | Sample Size | Result |
|---|---|---|
| Model-free startup | 1 cold init | `37.08 ms` |
| Idle process RSS | 1 | `~33.65 MiB` (`35,287,040` bytes) |
| Core-only peak working set | 1 | `~34.91 MiB` (`36,605,952` bytes) |
| Intent parsing (`CommandRegistry`) | `n = 10` | median `0.035 ms` (`p95 0.073 ms`) |
| Symbolic reasoning (`SymbolicEngine`) | `n = 10` | median `0.053 ms` (`p95 0.065 ms`) |
| Goal planning (`GoalPlanner`) | `n = 10` | median `0.023 ms` (`p95 0.034 ms`) |
| Memory lookup (`recall`) | `n = 10` | median `13.062 ms` (`p95 16.662 ms`) |
| End-to-end project inspection + save workflow | `n = 10` | median `57.176 ms` (`p95 64.057 ms`) |
| In-flight request cancellation | `n = 5` | median `10.788 ms` (`p95 11.790 ms`) |

---

## Testing and Verified Status

Recorded on `main` at commit `b10df31` (Windows 11, CPython 3.14.4, Core 5 210H):

- **Full ordinary regression (`python -m pytest -q -rs tests`):** **669 passed, 0 failed, 1 skipped, 48 subtests passed** in `68.36s`.
  - The single skip (`tests/test_strict_write.py:242`) requires Windows `SeCreateSymbolicLinkPrivilege` (error 1314).
  - Under transient low host RAM (< 256 MiB available), `ResourceBudget` refuses model/core allocations as designed.
- **Independent Brain Core V1 suites (`tests/test_ib01..ib04`):** **19 passed** in `1.66s`.
- **Optional SHALINI-T1 probe (`tests/phase03_backend_probe.py` on `t1-phase06-disjoint`):** **PASS** (`7.56s` cold first generation, `292.12 ms` warm median, `54.45 ms` chunk cancel median, checkpoint SHA-256 hashes preserved).

### Milestone & Gate Status

| Gate / Phase | Status |
|---|---|
| **IB-01** (Model-free foundation & intent engine) | **PASS** |
| **IB-02** (Symbolic reasoning, planning, skills, knowledge) | **PASS** |
| **IB-03** (Task execution, AST coding tools, CPU cache) | **PASS** |
| **IB-04** (Integration, optional T1, final acceptance) | **RESTRICTED PASS** |
| **Independent Brain Core V1 Milestone** | **RESTRICTED PASS** |
| **V4 Phase 04** (Memory & evidence closure) | **PARTIAL** |
| **V4 Phase 06** (Capabilities & security hardening) | **RESTRICTED PASS** |
| **V4-007** (Native worker hard-cancellation & physical stress) | **OPEN / CONTAINED** |
| **V4 Phase 07** | **NOT STARTED** |
| **Production Release** | **BLOCKED** |

---

## Optional Neural Intelligence

Neural inference is strictly optional and decoupled from the Independent Brain Core:

- **Independent Brain Core:** Owns deterministic commands, symbolic reasoning, goal planning, scoped memory, authorization, and tool control.
- **SHALINI-T1 (`brain/transformer/`, `brain/backends/t1.py`):** Experimental custom decoder-only causal transformer (TensorFlow/Keras, UTF-8 byte tokenizer) available behind explicit opt-in configuration (`OptionalNeuralStatus`).
- **Legacy / Optional Backends (`brain/core.py`, `brain/inference/llama_backend.py`, `brain/router.py`):** Legacy Ollama, local GGUF, and free-tier cloud router paths remain in the repository for backward compatibility when explicitly configured; they are **not** required for Independent Brain Core operation, and model output never grants tool authorization.

---

## Security and Limitations

- **Default-deny & explicit consent:** State-changing tools (`write_text_file`, `create_directory`) and restricted reads require `CapabilityRegistry` enablement and trusted `confirm` callbacks bound to SHA-256 operation fingerprints.
- **Windows NTFS containment:** Rejects path traversal, UNC/device namespaces, alternate data streams, and junctions/reparse escapes; binds local NTFS transactions to pinned ancestor handles and preserves `commit_outcome_unknown` if commit acknowledgement is lost.
- **Restricted program execution:** Only `run_approved_program(program="hostname")` is implemented behind a trusted SHA-256 executable pin (`HostnameProgram`); arbitrary shells (`cmd`, `powershell`), scripts, and interpreters remain disabled.
- **Current limitations:**
  - General-purpose natural-language generation is unavailable without an optional neural model.
  - Hard cancellation of in-flight native OS/filesystem calls remains unverified (`V4-007` OPEN/contained).
  - Windows symlink creation security tests require elevated privileges (skipped on standard accounts).
  - Physical Intel Core i3-1215U / 8 GB target hardware acceptance is pending.
  - Production routing remains disabled (`config.BRAIN_CORE_ENABLED = False`, `config.STRICT_WRITE_TEXT_FILE = False`); legacy code paths do not carry the same guarantees as the opt-in Core/Phase 06 registries.

---

## Development Roadmap

- **Completed:** Independent Brain Core V1 (`IB-01`–`IB-03` PASS; `IB-04` RESTRICTED PASS).
- **Pending:**
  - Physical target-hardware (Intel Core i3-1215U / 8 GB RAM) validation.
  - Native-call lifecycle & hard-cancellation resolution (`V4-007`).
  - Privilege-dependent Windows symlink verification.
  - Remaining V4 gates (Phase 04 closure, Phase 07+, and production-readiness cutover).
  - Future SHALINI-T1 transformer research and training improvements.

See [.planning/ROADMAP.md](.planning/ROADMAP.md) and [.planning/STATE.md](.planning/STATE.md) for authoritative tracking.

---

## Contributing

SHALINI AI is an open-source research and systems-engineering project. Contributions are welcome in:

- Independent cognition, symbolic rules, and bounded planning.
- CPU and memory efficiency for low-end Windows hardware.
- Windows runtime safety, NTFS containment, and test coverage.
- Offline memory, provenance, and optional SHALINI-T1 research.

Please fork the repository, create a feature branch, preserve existing security/authorization contracts (`CapabilityRegistry`, `ResourceBudget`, `SQLiteRequestClaims`), and verify your changes with `python -m pytest -q -rs tests` before opening a pull request.

---

## License and Acknowledgments

- **License:** Released under the [MIT License](LICENSE) (`Copyright (c) 2026 MukBambot118`).
- **Engineering References:** Bounded-cache and CPU resource-budgeting ideas in `brain/coding/project_inspector.py` (`BoundedASTCache`) were informed by general systems-engineering concepts studied from [kimi-k3-in-c](https://github.com/FareedKhan-dev/kimi-k3-in-c); no Kimi model weights or C source files are included in SHALINI.

---

## Project Status and Links

- **Status:** Pre-release / Research & Engineering (`Independent Brain Core V1: RESTRICTED PASS`; **Production release: BLOCKED**).
- **GitHub Repository:** https://github.com/MukarramBambot/S.H.A.L.I.N.I
- **Issue Tracker:** https://github.com/MukarramBambot/S.H.A.L.I.N.I/issues
