# SHALINI — Master Rebranding & Migration Report

**Date of Execution:** 2026-11-14  
**Project:** SHALINI AI (Somewhat Hyperactive Assistant for Limitless Innovation & Nerdy Ideas)  
**Methodology:** GSD (Analyze → Understand → Plan → Execute → Verify → Document)  

---

## 1. Executive Summary

This report documents the end-to-end migration of the personal AI assistant repository from its legacy JARVIS identity to **SHALINI AI / SHALINI OS**. The rebranding was completed without destructive global find-and-replace actions, ensuring full functional preservation, non-destructive data migration, backward-compatibility support, and test verification.

---

## 2. Inventory of File Migrations

All primary entry points and UI scripts were renamed to reflect the new SHALINI identity, while backward-compatibility shim files were created to protect legacy shortcuts and existing automation workflows.

| Legacy File Path | New Primary File Path | Backward Compatibility Shim | Purpose |
|---|---|---|---|
| `jarvis_dashboard.py` | `shalini_dashboard.py` | `jarvis_dashboard.py` (forwards execution) | Multi-panel system dashboard & live feeds |
| `jarvis_desktop.py` | `shalini_desktop.py` | `jarvis_desktop.py` (forwards execution) | Desktop floating orb & global hotkey controller |
| `jarvis_hud.py` | `shalini_hud.py` | `jarvis_hud.py` (forwards execution) | Transparent HUD overlay & diagnostic console |
| `jarvis_live.py` | `shalini_live.py` | `jarvis_live.py` (forwards execution) | LiveKit real-time voice pipeline adapter |
| `jarvis_overlay.py` | `shalini_overlay.py` | `jarvis_overlay.py` (forwards execution) | Dynamic screen overlay UI |
| `jarvis_wallpaper.py` | `shalini_wallpaper.py` | `jarvis_wallpaper.py` (forwards execution) | Interactive desktop wallpaper controller |
| `JARVIS.vbs` | `SHALINI.vbs` | `JARVIS.vbs` (launches `SHALINI.vbs`) | Silent Windows background launcher script |
| `test_jarvis.py` | `test_shalini.py` | `test_jarvis.py` (invokes `test_shalini.py`) | Offline tool & memory suite verification |
| `assets/jarvis_wallpaper.png` | `assets/shalini_wallpaper.png` | `assets/jarvis_wallpaper.png` (updated copy) | 1920x1080 holographic branding wallpaper |

---

## 3. Renamed Classes, Identifiers & APIs

All user-facing and project-specific classes were refactored to the SHALINI identity, with backward-compatibility aliases maintained:

### 3.1 Voice & Streaming Adapters (`voice/livekit_adapters.py`)
- `JarvisSTT` → `ShaliniSTT` (alias: `JarvisSTT = ShaliniSTT`)
- `JarvisLLM` → `ShaliniLLM` (alias: `JarvisLLM = ShaliniLLM`)
- `JarvisLLMStream` → `ShaliniLLMStream` (alias: `JarvisLLMStream = ShaliniLLMStream`)
- `JarvisTTS` → `ShaliniTTS` (alias: `JarvisTTS = ShaliniTTS`)
- `JarvisTTSStream` → `ShaliniTTSStream` (alias: `JarvisTTSStream = ShaliniTTSStream`)

### 3.2 UI & Webview APIs (`shalini_dashboard.py`, `shalini_hud.py`)
- `JarvisAPI` → `ShaliniAPI` (backward-compatibility alias retained for JavaScript bindings)
- Window titles updated: `JARVIS-DASHBOARD` → `SHALINI-DASHBOARD`, `JARVIS-ORB` → `SHALINI-ORB`, `JARVIS-OVERLAY` → `SHALINI-OVERLAY`, `JARVIS-WALLPAPER` → `SHALINI-WALLPAPER`.
- Webview JavaScript bindings: `window.SHALINI_setPower` exported, with `window.JARVIS_setPower` alias maintained.

---

## 4. Configuration & Persona Upgrades (`config.py`)

- **Assistant Name:** `SHALINI`
- **Acronym Definition:** Somewhat Hyperactive Assistant for Limitless Innovation & Nerdy Ideas
- **Memory Database Name:** `shalini.db` (auto-migrated from `jarvis.db`)
- **Keyring Credential Service:** `shalini` (auto-fallback and migrated from `jarvis`)
- **Wake Word Identification:** `hey_shalini`
- **Persona Transformation:** Updated from formal British butler ("sir") to energetic, hyperactive, nerdy, and witty AI companion ("boss"):
  > *"You are SHALINI — Somewhat Hyperactive Assistant for Limitless Innovation & Nerdy Ideas. You are energetic, quick-witted, tech-savvy, playful, and genuinely helpful. You call the user 'boss' or 'dude' naturally, move fast, love solving hard problems, and never hesitate to suggest creative solutions. Stay sharp, snappy, and concise. Never be dull."*

---

## 5. Non-Destructive Data & Credential Migration

### 5.1 Memory Database (`memory/store.py`)
- Implemented `_migrate_legacy_db()`:
  - Detects if `jarvis.db` exists while `shalini.db` is missing.
  - Automatically creates a backup copy `jarvis.db.bak`.
  - Safely copies all existing records, schemas, and indices to `shalini.db`.
  - Leaves the original `jarvis.db` untouched to guarantee rollback readiness.

### 5.2 Windows Credential Vault (`memory/vault.py`)
- Sets `SERVICE = config.KEYRING_SERVICE` (`"shalini"`).
- `get_secret(key)` queries the `shalini` namespace first.
- If not found, it queries legacy namespace `jarvis`. Upon finding legacy credentials, it transparently stores them under `shalini` for seamless future access.

---

## 6. Wake-Word Architecture & Fallback Handling (`ears/wakeword.py`)

- **Audit Insight:** `openWakeWord` only contains pre-trained models for `hey_jarvis`, `alexa`, and `hey_mycroft`. There is no built-in `hey_shalini.onnx`.
- **Implementation:** `ears/wakeword.py` was enhanced with dynamic model auto-discovery:
  - Probes `voices/hey_shalini.onnx` and `assets/hey_shalini.onnx`.
  - If a custom model is found, it loads `hey_shalini`.
  - If not found, it logs an informative operational message and safely falls back to the built-in model, preventing crashes or startup failures.
  - Full instructions for training `hey_shalini.onnx` via Google Colab are documented in `docs/VOICE.md`.

---

## 7. Rollback Point & Repository Cleanliness

- **Git Baseline Commit:** `43221fc` captures the pre-migration state.
- **Offline Safety Backup:** Full directory mirror preserved in `_backup_pre_rebrand/` (excluded via `.gitignore`).
- **Security Check:** Verified that no API keys, credentials, or personal secrets were staged or committed.
