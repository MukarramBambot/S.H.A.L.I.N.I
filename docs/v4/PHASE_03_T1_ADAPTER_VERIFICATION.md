# Actual SHALINI-T1 adapter verification

Existing artifact: brain/data/checkpoints/t1-phase06-disjoint, manifest2t1-decoder-v1,25,824parameters,48OLD synthetic training steps. No training or new model download. Actual source paths: brain/backends/t1.py -> brain/inference/shalini_t1_backend.py -> brain/transformer/experiment.py:load_checkpoint and tokenizer.py. Original loader validates parameter count against loaded weights; no mock model/weights used in the genuine probe.

Run tests.phase03_backend_probe with --checkpoint pointing to that existing directory and --output pointing to a new JSON file. Requires the pre-existing optional host runtime (TensorFlow2.22.0rc0/NumPy2.4.4/CPython3.14.4 Windows AMD64). This is separate from the minimal locked Core pytest environment; no dependency installation was performed. Raw positive and negative evidence: PHASE_03_REAL_T1_RESULTS.json.

Verified through backend_runtime -> existing RequestCoordinator model admission -> BackendManager -> concrete T1Adapter:

- Actual local weight load, CPU thread pools2/1, RESEARCH_TRANSFORMER mode and no external fallback.
- Exact tokenizer IDs/roundtrip for भारत café match original T1Tokenizer; no token format conversion.
- Prompt abc,16-token reservation, greedy temperature0/seed0: new native streaming response equals original backend output **dabcdabcdabcd**. Original buffered GenerationResult measured4prompt/14completion tokens; those are original backend measurements, not invented stream counts.
- Ten warm requests reproduce the same original output; each lifecycle stream has exactly one terminal event.
- Five actual generations cancelled after first real text chunk; each terminal outcome cancelled; subsequent fresh generation succeeds. No fabricated token chunking or arbitrary thread/process kill.
- Real buffered mode uses a separately explicitly configured coordinator/manager after original ownership is released; result matches original and real streamed output. Direct concrete adapter invocation without admission is denied.
- Shutdown settles, health STOPPED/loadedFalse, model lease released. TensorFlow runtime/allocator residency remains measured and is not claimed freed to OS.

The initial and second genuine probes completed positively. A later fresh-process repeat after the atomic cancel/cleanup guard/configuration hardening was refused resource_limit before load: available RAM observed afterward662.17MiB, below unchanged cold admission requirement450MiBadditional+256MiBreserve. The refusal is retained, not counted as a successful generation. Headroom subsequently recovered naturally (1126.8MiBobserved), and the FINAL-CODE genuine probe completed all positive checks above, including streaming/buffered/native cancellation/recovery/unload. No threshold weakened or unrelated process killed. Real operation remains conditional on current resources; optional clean-install/physical-target gates stay separate.

Source SHA256 before/after identical:

| File | SHA256 |
|---|---|
| manifest.json | fa8fcee80d4b7962d4c25b27208e0bd647f09a4a963ec1b29328d034d8eb8b24 |
| tokenizer.json | 89acd9cef2ebc297355d0b06feb00210bc4b34510bc8b17380ec1e6e63fba168 |
| model.npz | a9802b5dcc1e859044e23a01990338224f024e6e7bea2d2b06a1469d40eb4abf |

Capability is small synthetic-sequence text generation, not general coding/reasoning, tools, classifier or screenshot understanding. Existing Qwen reference retained. Other research checkpoints/architectures, full-length context performance, physical i3/8GB, privileged symlink and reproducibly installed optional T1 runtime are not certified by this probe. Native streaming final usage is unavailable in version1bridge; no token usage/first-token metric is inferred from character count. First-chunk measurement means decoded text, not necessarily first sampled token.
