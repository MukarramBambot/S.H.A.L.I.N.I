# SHALINI AI

![Offline](https://img.shields.io/badge/runs-fully%20offline-success?style=flat-square)
![Cost](https://img.shields.io/badge/cost-%E2%82%B90%2Fmonth-success?style=flat-square)
![Python](https://img.shields.io/badge/python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)
![License](https://img.shields.io/badge/license-MIT-blue?style=flat-square)

> **SHALINI** — **S**omewhat **H**yperactive **A**ssistant for **L**imitless **I**nnovation & **N**erdy **I**deas.  
> An intelligent, energetic personal AI assistant and modular personal operating system (**SHALINI OS**) that listens, talks back, remembers you, and runs your computer (browser, apps, WhatsApp, logins, multi-step tasks). Inspired by fictional advanced systems such as JARVIS and FRIDAY, built to be **local-first, privacy-respecting, and free**.

```powershell
py main.py                  # type to SHALINI in the terminal
py shalini_live.py console  # talk to SHALINI — real-time conversational voice (turn-taking, interruptions)
py voice_main.py            # hands-free: say "Hey Shalini", then talk
py shalini_dashboard.py     # fullscreen command center dashboard
py shalini_hud.py           # desktop HUD overlay
```

---

## What it does

- **Runs like a company.** A master **orchestrator** (the CEO) takes a request, and either
  answers it itself or splits it across specialist **departments** — research, software, data,
  browser, system — that run **in parallel** and report back. Each agent has its own job, its
  own tools, and its own dedicated brain. See [docs/AGENTS.md](docs/AGENTS.md).
- **Picks the best brain for every task.** A **model router** sends each request across
  **Gemini → Groq → OpenRouter → local Ollama**, with a pool of free API keys, automatic
  failover, and **task-based key routing** (each kind of work draws on its own key so no single
  free-tier limit becomes a bottleneck). Offline? It silently falls back to local. See
  [docs/MODEL_ROUTER.md](docs/MODEL_ROUTER.md).
- **Remembers you.** Long-term **semantic memory** — it recalls facts by *meaning* (not just
  keywords) and quietly learns durable things about you in the background, across restarts. See
  [docs/MEMORY.md](docs/MEMORY.md).
- **Speaks your languages.** **English, Hindi, Kannada, Hinglish, and mixed** — it hears the
  language spoken and replies in the same one. See [docs/MULTILINGUAL.md](docs/MULTILINGUAL.md).
- **Has a real conversation.** Natural **turn-taking and interruptions** (barge-in), via LiveKit
  + Silero VAD — cut it off mid-sentence and it stops and listens.
- **Does things on the computer:** drives the browser (Playwright), sends/reads WhatsApp, opens
  apps and websites, plays YouTube, controls power (lock/sleep/shutdown), manages files, and
  searches the web — through a plan → act → observe tool loop.
- **Talks with personality.** An energetic, hyperactive, witty, and nerdy persona — set in
  [config.py](config.py).

---

## How it works

```
            ┌──────────────────────────────────────────────┐
  you  ───▶ │            ORCHESTRATOR  (the CEO)           │
            │   classify → plan → delegate → aggregate      │
            └───────┬───────────────┬───────────────┬───────┘
                    │ (simple)      │ (complex: parallel task graph)
                    ▼               ▼               ▼
              general          research         software   …  data, browser, system
                    └───────────────┴───────────────┘
                                    ▼
        tools (hands)  +  model router (resource manager)  +  memory (knowledge)
```

Everyday messages take a fast path; complex ones get planned into a task graph and run across
departments. Every "thought" flows through the model router, so the whole org runs on the local
brain offline and upgrades to the cloud brains the moment keys are added. Voice is an I/O
wrapper around the same brain — which is why the whole thing is fully usable by typing.

---

## The stack (all free / open-source; local-first)

| Layer | What I use |
|---|---|
| Brains | **Gemini + Groq + OpenRouter** (free tiers) → **local Ollama**, via the model router |
| Orchestrator + agents | custom multi-agent layer (`agents/`) — departments scoped by prompt + tools |
| Memory | **SQLite** (`shalini.db`) + local **Ollama embeddings** (semantic recall) |
| Ears (speech-to-text) | **Sarvam** (Indian languages) → local **faster-whisper** |
| Voice (text-to-speech) | **Sarvam** (Hindi/Kannada) → local **Piper** → Windows voice |
| Conversational voice | **LiveKit Agents** (turn-taking, interruptions) + **Silero** VAD |
| Wake word | **openWakeWord** ("Hey Shalini" custom model or fallback) |
| Browser / apps / WhatsApp | **Playwright** + a persistent logged-in profile |
| Credentials | **keyring** → Windows Credential Manager (`shalini` namespace) |

---

## Run it yourself

1. **Install [Ollama](https://ollama.com)** and pull the local brain + embeddings:
   ```powershell
   ollama pull qwen2.5:3b           # offline brain (fits a 6 GB GPU)
   ollama pull nomic-embed-text     # for semantic memory
   ```
2. **Python** (3.11+; built on 3.14) + dependencies:
   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   py -m pip install -r requirements.txt
   playwright install               # one-time, for browser control
   ```
3. **(Optional) Free cloud brains + Indian-language voice** — copy the template and paste keys:
   ```powershell
   copy keys.example.json keys.json   # git-ignored; add Gemini/Groq/OpenRouter/Sarvam keys
   ```
   No keys? It runs fully local. See [docs/MODEL_ROUTER.md](docs/MODEL_ROUTER.md) for where to
   get free keys.
4. **Go:**
   ```powershell
   py main.py                  # text mode
   py shalini_live.py console  # conversational voice (local mic, no server)
   py voice_main.py            # wake-word voice loop
   py shalini_dashboard.py     # dashboard UI
   ```

Everything — model, persona, routes, voices, memory — is tuned in one place: [config.py](config.py).

---

## Project layout

```
config.py               every setting in one place
main.py                 text entry point
shalini_live.py         conversational voice (LiveKit: turn-taking + interruptions)
voice_main.py           wake-word voice loop
shalini_dashboard.py    fullscreen command center dashboard
shalini_desktop.py      desktop orb widget
shalini_hud.py          transparent desktop HUD
shalini_overlay.py      interactive desktop wallpaper overlay
shalini_wallpaper.py    living holographic wallpaper
SHALINI.vbs             silent desktop launcher
safety.py               confirm-before-irreversible-action guardrail
brain/                  model router, multi-key pool, provider adapters, agent loop
agents/                 the orchestrator (CEO) + specialist departments
tools/                  actions (time, apps, power, web, files, browser, youtube, whatsapp, memory)
memory/                 semantic long-term memory (embeddings + SQLite) + credential vault
ears/  voice/           speech-to-text and text-to-speech (Sarvam + local)
docs/                   architecture, router, agents, memory, multilingual, voice, roadmap
```

---

## Runs on

Built and running on an HP Victus laptop: **RTX 4050 (6 GB VRAM)**, Ryzen 7 8845HS, 16 GB RAM,
Windows 11. Every local model is chosen to fit 6 GB; lighter machines work too — pick a smaller
model in [config.py](config.py).

---

## Cost

**₹0.** Everything is free and open-source — free cloud tiers + local models, no paid models, no
paid datasets, no cloud bills. Details in [docs/BUDGET.md](docs/BUDGET.md).

---

## Docs

- [docs/SHALINI_ARCHITECTURE.md](docs/SHALINI_ARCHITECTURE.md) — complete system architecture
- [docs/SHALINI_REBRANDING_REPORT.md](docs/SHALINI_REBRANDING_REPORT.md) — complete rebranding log
- [docs/SHALINI_TEST_REPORT.md](docs/SHALINI_TEST_REPORT.md) — verification results and status
- [docs/SHALINI_SETUP_GUIDE.md](docs/SHALINI_SETUP_GUIDE.md) — setup & troubleshooting guide
- [docs/SHALINI_FUTURE_ROADMAP.md](docs/SHALINI_FUTURE_ROADMAP.md) — future capabilities roadmap
- [docs/AGENTS.md](docs/AGENTS.md) — orchestrator + specialist departments
- [docs/MODEL_ROUTER.md](docs/MODEL_ROUTER.md) — multi-provider routing, key pool, task-based keys
- [docs/MEMORY.md](docs/MEMORY.md) — long-term semantic memory
- [docs/MULTILINGUAL.md](docs/MULTILINGUAL.md) — English / Hindi / Kannada voice
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — how it all fits together
- [docs/CODE_OVERVIEW.md](docs/CODE_OVERVIEW.md) — a map of the code
- [docs/VOICE.md](docs/VOICE.md) · [docs/MODELS_AND_DATASETS.md](docs/MODELS_AND_DATASETS.md) ·
  [docs/ROADMAP.md](docs/ROADMAP.md) · [docs/BUDGET.md](docs/BUDGET.md)


## Engineering workflow

Use `.planning/STATE.md` as the authoritative execution checkpoint and `.planning/ROADMAP.md` for phase gates. Inspect briefly, implement coherent source changes, run relevant tests, and report results concisely in chat. Default: do not create new Markdown files or duplicate plans/reports. Update existing authoritative documents when GSD, tooling, security, acceptance, explicit user requests or material recovery needs require durable records. Preserve historical acceptance, licensing, unresolved defect evidence and user-owned files. Never weaken tests or security to reduce effort. Phase05 implementation requires separate approval; consult current state before work.
