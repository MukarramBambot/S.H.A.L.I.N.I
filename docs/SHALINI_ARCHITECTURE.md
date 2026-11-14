# SHALINI OS — System Architecture

**Official Identity:** SHALINI (**S**omewhat **H**yperactive **A**ssistant for **L**imitless **I**nnovation & **N**erdy **I**deas)  
**System Name:** SHALINI OS  
**Wake Phrase:** "Hey Shalini" (fallback: built-in model auto-discovery)  
**Primary Database:** `shalini.db` (with non-destructive migration from `jarvis.db`)  
**Credential Namespace:** `shalini` (with transparent fallback to `jarvis`)  

---

## 1. High-Level System Architecture

SHALINI OS operates on a modular, multi-tier agentic architecture designed for high availability, zero operating costs, and resilient local-first or cloud-accelerated intelligence.

```
                      ┌──────────────────────────────────────────────┐
                      │                 USER INTERFACE                │
                      │  CLI (main.py) / HUD / Dock / Orb / Desktop   │
                      └──────────────────────┬───────────────────────┘
                                             │ User Request
                                             ▼
                      ┌──────────────────────────────────────────────┐
                      │              ORCHESTRATOR (CEO)              │
                      │  agents/orchestrator.py                      │
                      │  - Fast Classify (Simple vs Complex)         │
                      │  - Dynamic DAG Task Planner                  │
                      │  - Parallel Step Execution (Thread Pool)     │
                      │  - Result Aggregator (SHALINI Persona)       │
                      └───────┬──────────────────────────────┬───────┘
                              │ Simple Route                 │ Complex DAG Steps
                              ▼                              ▼
                 ┌──────────────────────────┐   ┌────────────────────────────┐
                 │      GENERAL AGENT       │   │     SPECIALIST ROSTER      │
                 │   - Full persona         │   │   - research (web/files)   │
                 │   - All tools available  │   │   - software (coding/arch) │
                 │   - Immediate reply      │   │   - data (SQL/analytics)   │
                 └────────────┬─────────────┘   │   - browser (Playwright)   │
                              │                 │   - system (OS control)    │
                              │                 └─────────────┬──────────────┘
                              └───────────────┬───────────────┘
                                              ▼
 ┌────────────────────────────────────────────────────────────────────────────────────────┐
 │                                   CORE SUBSYSTEMS                                      │
 ├─────────────────────────┬──────────────────────────┬───────────────────────────────────┤
 │     MODEL ROUTER        │      TOOL REGISTRY       │        MEMORY & SECURITY          │
 │  (brain/router.py)      │  (tools/registry.py)     │  (memory/store.py, vault.py)      │
 │  - Gemini (task-pooled) │  - 27 Registered Tools   │  - shalini.db (vector/keyword)    │
 │  - Groq / OpenRouter    │  - Safety Confirmation   │  - Windows Credential Manager     │
 │  - Local Ollama 4B/7B   │  - Playwright / System   │  - Non-destructive DB migration   │
 └─────────────────────────┴──────────────────────────┴───────────────────────────────────┘
```

---

## 2. Core Execution Flows

### 2.1 The Two-Path Orchestration Loop
1. **Classify:** The incoming user prompt is analyzed. Short greetings, single-intent inquiries, or immediate tool actions are classified as `simple` with zero overhead.
2. **Simple Flow:** The request routes immediately to the `general` agent, which evaluates the prompt against the registered tool schemas, executes any tool calls, and replies.
3. **Complex Flow (Task Graph / DAG):** Multi-part requests trigger the planner LLM call, generating a JSON dependency graph:
   - Each step specifies `step_id`, `department` (`research`, `software`, `data`, `browser`, `system`), `task`, and `depends_on`.
   - Independent steps execute concurrently in worker threads (`config.ORCH_MAX_WORKERS`).
   - Dependent steps receive outputs from prerequisite steps.
   - The final aggregator synthesizes all outputs into SHALINI's energetic and witty voice.

### 2.2 Model Routing & Fault Tolerance
SHALINI never crashes when an API rate limit or outage occurs:
- **Priority Tiering:** `Gemini` → `Groq` → `OpenRouter` → `Local Ollama`.
- **Task-Based Key Routing:** Dedicated Gemini API keys are partitioned per route (`conversation`, `planning`, `research`, `coding`, `data`, `browser`, `system`, `memory`). Heavy web research never exhausts quota needed for daily conversation.
- **Circuit Breakers & Automatic Recovery:** Keys hitting rate limits (429) or quota limits are benched for predetermined cooldown intervals (60s to 1 hour) and rejoin the pool transparently.
- **Offline Guarantee:** If no internet is available, all requests route to local Ollama (`qwen3.5:4b` or `qwen2.5:7b`).

---

## 3. Specialist Agent Roster (`agents/roster.py`)

| Department | Primary Responsibilities | Allowed Tools | Key Task Route |
|---|---|---|---|
| **general** | Everyday conversation, instant queries, triage | All 27 tools | `conversation` |
| **research** | Deep web exploration, fact-checking, literature lookup | `browser_*`, `web_search`, file tools, memory | `research` |
| **software** | Code generation, architecture design, bug fixing, refactoring | File read/write/list, web search, memory | `coding` |
| **data** | Data analysis, SQL schemas, metric summaries, document review | File tools, memory, web search | `data` |
| **browser** | Direct Playwright actions, YouTube control, WhatsApp automation | `browser_*`, `youtube_*`, `whatsapp_*` | `browser` |
| **system** | Desktop applications, power states, system time, diagnostics | `open_app`, `get_time`, `lock_pc`, `shutdown_pc` | `system` |

---

## 4. Memory & Credential Architecture

### 4.1 Hybrid Semantic & Keyword Store (`memory/store.py`)
- **Primary Database:** `shalini.db` (SQLite).
- **Auto-Migration Engine:** On startup, `_migrate_legacy_db()` checks for `jarvis.db`. If found and `shalini.db` does not exist, it makes a safe backup copy `jarvis.db.bak` and clones the database to `shalini.db`.
- **Semantic Vector Storage:** Durable memories store embedding vectors generated via local Ollama (`nomic-embed-text`).
- **Resilient Fallback:** If Ollama embeddings are unavailable, search degrades gracefully to SQLite `LIKE` keyword search.
- **Asynchronous Auto-Capture:** After each conversation turn, a non-blocking background thread runs `memory/manager.py` to extract durable user facts and preferences without adding latency to user replies.

### 4.2 Credential Security (`memory/vault.py`)
- **Storage:** Integrated directly with Windows Credential Manager via the `keyring` library (OS-level DPAPI encryption).
- **Namespace Strategy:** Primary service name `shalini`. Lookups transparently check `shalini` first, fallback to legacy `jarvis` if missing, and auto-migrate legacy credentials into `shalini`.

---

## 5. Voice & Wake-Word Pipeline

```
 [Microphone] ──▶ [openWakeWord] ──▶ [faster-whisper / Sarvam] ──▶ [SHALINI Brain] ──▶ [EdgeTTS / Piper / Sarvam] ──▶ [Speaker]
```
- **Wake Word Detection:** `ears/wakeword.py` scans for custom ONNX models (`voices/hey_shalini.onnx` or `assets/hey_shalini.onnx`). If absent, it logs an informative notice and runs the built-in fallback model so execution continues seamlessly.
- **Speech Recognition (STT):** `faster-whisper` (GPU/CPU int8) or Sarvam AI for native Indian language detection.
- **Speech Synthesis (TTS):** Low-latency EdgeTTS / Piper / Kokoro / Sarvam AI with support for English, Hindi, and Kannada.
