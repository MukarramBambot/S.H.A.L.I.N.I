# SHALINI OS — Setup & Installation Guide

Welcome to **SHALINI OS** — the Somewhat Hyperactive Assistant for Limitless Innovation & Nerdy Ideas! This guide walks you through setting up, configuring, and launching SHALINI on Windows 11.

---

## 1. Prerequisites & System Requirements

- **Operating System:** Windows 10/11 (64-bit)
- **Processor:** AMD Ryzen 7 / Intel Core i7 or equivalent
- **Memory:** 16 GB RAM recommended
- **Graphics Card:** NVIDIA RTX GPU (e.g. RTX 4050 6GB) or modern CPU
- **Python Version:** Python 3.11 or 3.12 (recommended for audio libraries) or Python 3.13/3.14 via the `py` launcher

---

## 2. Quick-Start Installation (5 Minutes)

### Step 2.1 Clone / Open the Repository
```powershell
cd d:\Projects\Shalini\S.H.A.L.I.N.I
```

### Step 2.2 Create & Activate Virtual Environment
```powershell
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
```
*(If PowerShell blocks script execution, run: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`)*

### Step 2.3 Install Core Dependencies
```powershell
py -m pip install --upgrade pip
py -m pip install -r requirements.txt
```

### Step 2.4 Install Playwright Browsers (for web automation)
```powershell
py -m playwright install chromium
```

---

## 3. Local Brain Setup (Ollama)

SHALINI runs 100% locally and privately using Ollama:

1. Download Ollama from <https://ollama.com/download>.
2. Start Ollama and download the recommended 4B model:
   ```powershell
   ollama pull qwen3.5:4b
   ollama pull nomic-embed-text
   ```
3. Test local inference:
   ```powershell
   ollama run qwen3.5:4b
   ```

---

## 4. Cloud Brain Setup (Optional Free-Tier Routing)

SHALINI includes an automated model router that can leverage high-speed cloud free tiers:

1. Copy the example keys template:
   ```powershell
   copy keys.example.json keys.json
   ```
2. Open `keys.json` and insert your free API keys:
   - **Google Gemini:** Free API keys from <https://aistudio.google.com>
   - **Groq:** Free API keys from <https://console.groq.com>
   - **Sarvam AI (optional Indian multilingual):** <https://dashboard.sarvam.ai>
3. SHALINI will automatically pool and load-balance across all configured keys.

---

## 5. Launching SHALINI

### 5.1 Terminal Chat Mode (Instant CLI)
```powershell
py main.py
```
*Talk, command tools, search the web, control apps, or build software directly in the console!*

### 5.2 Desktop Floating Orb
```powershell
py shalini_desktop.py
```
*Runs an interactive floating orb on your desktop with global hotkey support (`Ctrl+Space`).*

### 5.3 Full Holographic HUD Overlay
```powershell
py shalini_hud.py
```

### 5.4 System & Agent Dashboard
```powershell
py shalini_dashboard.py
```

### 5.5 Voice Mode (Microphone + Speaker)
```powershell
py voice_main.py
```

### 5.6 Silent Background Launch (Windows VBScript)
Double-click `SHALINI.vbs` or run:
```powershell
wscript SHALINI.vbs
```

---

## 6. Verification & Health Checks

Run the automated offline test suite at any time:
```powershell
py test_shalini.py
py test_rebrand_integrity.py
py test_router.py
py test_orchestrator.py
py test_memory.py
```
