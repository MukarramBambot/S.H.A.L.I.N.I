# SHALINI Brain V1 — Development Roadmap

This is the historical Brain V1 plan. Current V3.1 phase status lives in the [GSD roadmap](../.planning/ROADMAP.md).

## Phase 1 (Completed):
- [x] Native CPU-first inference adapter independent of Ollama.
- [x] TOON serialization codec (>50% token compaction).
- [x] SQLite store with WAL mode and FTS5 search.
- [x] Full cognitive loop: UNDERSTAND ➔ RECALL ➔ PLAN ➔ ACT ➔ REMEMBER.
- [x] Internet research engine and caching.
- [x] AST repository mapping and atomic patch rollback engine.
- [x] Multi-tier resource governor (ECO, BALANCED, PERFORMANCE).
- [x] Experimental TensorFlow/Keras decoder-only causal transformer (GQA, SwiGLU, RMSNorm).

## Phase 2 (Next Milestone):
- [ ] Connect `ShaliniBrainCore` directly into `voice_main.py` and `shalini_desktop.py`.
- [ ] Implement synthetic training of `hey_shalini.onnx` using openWakeWord pipeline on Google Colab.
- [ ] Evaluate quantized Q4_K_M GGUF models (e.g. Qwen2.5-Coder-0.5B or 1.5B) loaded via `llama_cpp` for advanced offline coding tasks.
- [ ] Stream token synthesis directly into TTS chunk buffers.
