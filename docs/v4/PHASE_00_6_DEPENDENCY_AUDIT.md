# Phase00.6 dependency audit

2026-11-19. Starting commit `2c2a4f879ac796b95712aec24357d5b16f5c451a`, codex/v4-phase00-audit. Read Phase00.5 acceptance/defect history and verified its covered fingerprint before edits. Its eighteen unsupported mutations remain isolated. Seven pre-existing user-owned files are preserved and unstaged.

**Verdict: PARTIAL overall. Minimal Windows CPU Core reproducibility PASS; optional/model/platform gates remain blocked.** V4-003 is resolved for the explicitly tested minimal Core profile, not the old broad feature environment.

## Inventory and boundaries

Previously only requirements.txt existed: fourteen broad direct requirements, no lock, stale voice comments, missing explicit neural dependencies. There is no existing pyproject/setup package or established uv/pip-tools workflow. The source checkout is the application artifact; pin Git as well as packages. Root requirements dependency expressions are preserved, with only misleading header comments corrected.

`PHASE_00_6_HOST_INVENTORY.json` records seventeen imported third-party namespaces and fifty-one closure nodes reached from the legacy requirements plus host neural/test candidates; eleven distributions were not installed. It includes active marker-filtered Requires-Dist edges from installed metadata. Missing optional distributions cannot supply a complete resolved graph: this inventory is explicitly not an optional lock. The pricing import belongs to a model-validation fixture, not a Core dependency. Extras not selected are not installed. `requirements/locks/artifacts-win-amd64-py314.json` separately records the complete reviewed wheel graph, Python metadata, artifact SHA256, license metadata/files and empty model-weight member lists.

| Layer | Actual dependency and behavior |
|---|---|
| Brain Core/application/cognition/SQLite/TOON/CodeCache/tool-only execution | Standard library plus psutil for real resource monitoring and Windows control identity. psutil has no active runtime Python dependencies. It is deliberately required even though old code can degrade without it. |
| Supervised Qwen adapter | stdlib HTTP/process control plus Core; executable and GGUF are separately selected, reviewed external assets. No llama-cpp-python requirement for this path. |
| Legacy Ollama/cloud HTTP | stdlib adapters; services/models/credentials external. Optional keyring credential vault separate. |
| SHALINI-T1 inference | TensorFlow/NumPy and full framework transitives only when selected. Existing host has TF2.22.0rc0/NumPy2.4.4; this is prerelease host evidence, not clean CPU-profile acceptance. |
| Training/research | Same tensor backend can train; scripts/data/checkpoints are explicit research actions, not installation hooks. No training dependencies enter Core by default. |
| Direct llama bindings/ONNX/GPU | Legacy optional code paths, not Core requirements. No CUDA/and-cuda/Vulkan/DirectML/native-build profile introduced. |
| Research URL fetch | Optional httpx; missing package produces a structured unavailable result. Query generation/ranking do not need it. |
| GUI/browser | pywebview/Pillow/Playwright and platform transitives/runtime prerequisites, separate from text Core. Tk is interpreter/OS supplied. WebView2/CLR/browser provisioning is not a pip-only guarantee. |
| Voice/LiveKit | Optional legacy STT/microphone/wake/TTS/AV/SDK tree; asset/device and interpreter constraints remain unverified. Runtime constructors may download assets; none were initialized for installation. |
| Development | pytest and active colorama/iniconfig/packaging/pluggy/pygments transitives. No mypy/ruff/Pydantic/build frontend required. |

Core is orchestration/policy/memory, not the neural model. Minimal acceptance covers deterministic operations, existing model fixtures, authorization and persistence; it does not imply T1/Qwen native inference ran or every optional feature is installed. Defaults still select legacy routing unless deliberately configured; setup does not edit them.

## Tested target and graph

CPython3.14.4 (MSC1944,64bit AMD64), Windows11 build26300, SQLite3.50.4. Interpreter binary SHA256 measured on this host: `7ca24f26d6e3f463419ee4f537ddd3acd312c38fe45e678cce08572f26a8bd1a`. This is binary identification, not a Python installer hash or fresh-OS validation. Only this interpreter was available through the local launcher. Standard-library and SQLite versions inherit its build.

| Distribution | Exact lock | Role | License reviewed |
|---|---|---|---|
| psutil |7.2.2| Core direct |BSD-3-Clause|
| pip |26.3| isolated installer bootstrap |MIT|
| pytest |9.0.3| dev direct |MIT|
| colorama |0.4.6| pytest Windows transitive |BSD-3-Clause, wheel LICENSE.txt inspected; metadata only says BSD|
| iniconfig |2.3.1| pytest transitive |MIT|
| packaging |26.3| pytest transitive |Apache-2.0 OR BSD-2-Clause|
| pluggy |1.7.0| pytest transitive |MIT|
| pygments |2.21.0| pytest transitive |BSD-2-Clause|

Keep copyright/license/disclaimer notices when redistributing these wheels; retain Apache notices if applicable. No upstream source was copied into SHALINI. License-file hashes are in the artifact record. Optional legacy/neural transitives and their licenses have not been independently cleared as a clean distribution; do not infer that from the eight-package review.

One platform-specific psutil ABI3 Windows AMD64 wheel and seven universal wheels are allowed. All are pinned with SHA256. Core lock has one package; dev lock includes Core and every active test dependency; bootstrap lock contains pip separately. Markers for Python<3.11 are inactive on this target. There are no source builds, GPU wheels, model files or editable-install hooks.

## Packaging decision

Retain stdlib venv/pip requirements: the existing workflow is pip and the graph is small. uv/pip-tools would add migration/tool bootstrap obligations without solving an unmet runtime need. Hash locks plus a reviewed wheel inventory and fresh offline tests meet the current scope. The generator uses only stdlib, does not install/build/run packages, and rejects missing/duplicate/unexpected wheels. New target or optional lock requires separate resolution and test acceptance, not hand-editing one wheel hash.

## Provenance and security advisory check

All eight downloaded wheel hashes were independently matched against exact official PyPI release metadata; none were yanked. `PHASE_00_6_PACKAGE_AUDIT.json` contains URLs, exact versions, timestamps and raw PyPI/OSV results. The checked-in audit script repeats those queries and fails on network errors, pagination, digest changes or advisories. Final eight exact versions returned no PyPI/OSV advisory entries as of that recorded check. This is not a malware/vendored-library audit or a permanent security guarantee.

The initial candidate pip26.1.2 (also the unchanged working environment's pip) returned CVE-2026-13346 / GHSA-qwm4-qh6w-59xr / PYSEC-2026-3721: doubly encoded package-index URLs can escape intended destinations. The records identify fixes in26.2/26.2.0. It was rejected from the final lock in favor of26.3. Initial downloads used official PyPI; no malicious index was used. The final setup uses stdlib fetching of reviewed URLs/hashes and **offline** pip bootstrap, avoiding an online resolution with ensurepip's older version. The existing working environment was deliberately not upgraded; its installer advisory remains an operator follow-up, not silently claimed fixed globally.

Primary references: [pip repeatable installs](https://pip.pypa.io/en/stable/topics/repeatable-installs/), [hash-checking security](https://pip.pypa.io/en/stable/topics/secure-installs/), [OSV query API](https://google.github.io/osv.dev/api/), [pip advisory](https://github.com/advisories/GHSA-qwm4-qh6w-59xr), [TensorFlow CPU/platform installation](https://www.tensorflow.org/install/pip). No GPU TensorFlow extras are used.

## Portability and remaining gates

Python3.11+ is the architectural baseline, not a tested compatibility matrix. The setup script refuses targets other than verified CPython3.14.4/Windows AMD64. Linux/macOS/Windows ARM64 require different psutil artifacts, hash locks and native-write policy tests. SQLite/Core logic may be portable; NTFS transaction writer, Windows desktop control and some GUI/device APIs are not a portable contract. Wheel availability is not successful execution evidence. No Linux/ARM64 or physical i3 measurement occurred.

Optional T1 CPU, GUI, voice, browser, HTTP research and full legacy profiles remain unverified/unlocked. Their deployment gates stay **BLOCKED**. An explicit experimental T1 input documents the previously omitted versions without promoting prerelease evidence to a verified lock. See requirements/optional/README.md for separate installation paths and constraints. V4-003 must not be marked globally closed. Physical Phase07 G6 remains blocked; Phase08 and Phase01 remain unstarted. STOP after00.6.
