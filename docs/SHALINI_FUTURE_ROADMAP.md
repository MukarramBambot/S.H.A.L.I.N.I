# SHALINI OS — Future Strategic Roadmap

This document outlines the strategic engineering roadmap for evolving **SHALINI OS** beyond the initial foundation and master rebranding into a premier personal AI operating system.

---

## 1. Near-Term Goals (Next 1–3 Months)

### 1.1 Custom Wake-Word Production Model (`hey_shalini.onnx`)
- **Objective:** Replace the fallback detection with a custom trained `hey_shalini.onnx` model.
- **Plan:** Execute synthetic data generation using openWakeWord's training pipeline on Google Colab (generating 20,000+ synthetic audio clips with varied pitch, tempo, and background noise). Export and benchmark the resulting ONNX model at false-positive rates $< 0.1$ per hour.
- **Deliverable:** Place `voices/hey_shalini.onnx` into the repo and enable true native wake detection out-of-the-box.

### 1.2 Streaming Token Text-to-Speech
- **Objective:** Eliminate speech latency during voice replies.
- **Plan:** Implement real-time sentence and clause chunking in `voice/livekit_adapters.py` and `voice_main.py`. As tokens stream from the LLM router, start synthesizing the first clause immediately rather than waiting for the entire response to complete.

### 1.3 Local Vision & "Computer Use" Integration
- **Objective:** Allow SHALINI to visually inspect desktop application screens where UI APIs or DOM access are unavailable.
- **Plan:** Leverage the multimodal capabilities of `qwen3.5:4b` (or a dedicated lightweight vision model like Moondream) to inspect screenshots captured via `pyautogui`, locate target buttons, and execute precise GUI interactions.

---

## 2. Mid-Term Goals (3–6 Months)

### 2.1 Native Desktop Widget / Electron-Free UI
- **Objective:** Provide a lightweight, GPU-accelerated desktop HUD without heavy browser runtimes.
- **Plan:** Migrate or expand the current webview HUD into a lightweight native Rust/C++ or lightweight Python framework (e.g. Makepad or lightweight Qt/Skia) for microsecond UI response times and sub-50MB memory footprint.

### 2.2 Proactive Autonomous Assistant Loop
- **Objective:** Enable SHALINI to surface proactive insights without explicit user wake queries.
- **Plan:** Implement scheduled background checks (calendar reminders, pending WhatsApp messages, GitHub issues, system disk/battery health) that trigger subtle orb pulse animations or contextual voice check-ins when the user is active.

### 2.3 Local Semantic Graph & Vector Memory Upgrade
- **Objective:** Move beyond flat memory tables to a contextual knowledge graph.
- **Plan:** Store relational connections between projects, people, preferences, and deadlines. Automatically link user queries to relevant subgraphs during the orchestrator's planning phase.

---

## 3. Long-Term Vision (6–12 Months)

### 3.1 Distributed Multi-Device SHALINI
- **Objective:** Access SHALINI OS seamlessly across desktop, phone (Android companion app / Telegram bridge), and smart displays.
- **Plan:** Host a private local server daemon with end-to-end encrypted WebSocket communication, enabling voice and task commands from any device on the local network.

### 3.2 Fine-Tuned "SHALINI-4B" Foundation Brain
- **Objective:** Bake SHALINI's hyperactive, witty personality and zero-error tool-calling directly into model weights.
- **Plan:** Curate a 50,000-turn dataset blending ShareGPT tool-calling trajectories with hand-crafted SHALINI persona dialogues. Perform bf16 LoRA fine-tuning on a free/cheap cloud GPU, quantize to Q4_K_M GGUF, and distribute as the default Ollama model for the project.
