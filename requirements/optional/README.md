# Optional dependency profiles

These features are **outside the verified minimal CPU lock**. Do not install them into a verified Core environment and continue calling that environment reproduced. Use a separate venv, then resolve and test a complete hash lock for its exact Python/OS target. The historical root requirements.txt is retained for compatibility, not as a lock.

| Profile | Direct packages and constraints | Gate |
|---|---|---|
| Qwen supervised llama-server | No extra Python package beyond Core. Requires separately reviewed llama-server executable and local GGUF path/hash. | Binary/model acquisition is explicit, never part of pip install. Existing adapter uses stdlib HTTP. No native inference tested here. |
| Legacy Ollama/cloud | HTTP adapters use stdlib. keyring is only for optional credential-vault code; keys/env are separately configured. | Ollama service/models and cloud keys are not installed or populated by Core setup. |
| Research page retrieval | httpx, with its own resolved transitives. | Optional fetch_url_text reports httpx not installed when absent; local query generation/ranking remain functional. No HTTP research profile lock/clean network test in this milestone. |
| SHALINI-T1 CPU inference | TensorFlow plus NumPy and complete resolved transitives; existing host has tensorflow2.22.0rc0/numpy2.4.4. See t1-cpu-experimental.in. | Experimental specification, NOT a verified lock or supported clean deployment. Python3.14 currently has host prerelease evidence only; do not silently enable --pre or substitute a package/version. |
| Training/research | Same tensor/autograd dependencies plus explicit scripts/data/checkpoint budgets. | No training dependency is necessary for Core; no training command is run by installation. Separate authorization required for training. |
| GUI | pywebview, Pillow, psutil; WebView2/Windows desktop prerequisites; Python.NET/CLR transitives depend on platform. | Existing root requirements.txt constraints are legacy, not clean-verified. Do not assume Tk availability on every interpreter. |
| Browser | playwright plus explicitly installed browser runtime/profile. | pip installation is not permission to run playwright install or launch/download a browser. Model browser mutations remain isolated by00.5. |
| Voice/LiveKit | faster-whisper, av, sounddevice, soundfile, webrtcvad-wheels, openwakeword, piper-tts, livekit-agents/plugins and their transitives. | Optional legacy requirements only; device/runtime/assets and Python wheel compatibility unverified here. Some runtime constructors can download assets; do not initialize them during Core setup. |
| GPU | None in verified manifests. | No CUDA/Vulkan/DirectML/and-cuda profile supplied or tested. Do not infer GPU support. |

For optional legacy GUI/browser/voice installations, the existing mechanism remains `python -m pip install -r requirements.txt` **in a dedicated legacy venv**, after reviewing the broad dependencies and current resolution. It is intentionally not advertised as reproducible. A narrower profile may be prepared there with pip download/report and then locked using the same hash procedure, but must pass its own tests before that gate closes. This milestone does not restore any isolated model-facing mutation.
