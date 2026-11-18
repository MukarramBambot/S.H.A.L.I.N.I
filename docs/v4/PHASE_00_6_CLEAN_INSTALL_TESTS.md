# Phase00.6 clean installation tests

**Minimal Windows CPU Core: PASS. Optional profile/platform scope: unverified.** Exact results and150 case IDs are preserved in `PHASE_00_6_CLEAN_INSTALL_RESULTS.json`; wheel hashes/licenses/provenance and installed host inventory are separate JSON artifacts.

## Actual installations

Created two fresh venvs without system-site-packages on existing CPython3.14.4/Windows AMD64. `core-venv` installed only pinned pip26.3 and psutil7.2.2 from the reviewed wheelhouse with --no-index/--require-hashes/--only-binary. `test-venv` was created using the actual checked-in setup script with -WithTests, installing the complete eight-distribution bootstrap/dev set. Both pip check calls passed. No existing venv/system package was upgraded.

The runtime-only probe imported Core, used a disposable SQLite database, verified real resource monitoring, calculated42, and confirmed legacy write denial/no target file. TensorFlow, NumPy, torch, llama_cpp, pywebview, Pillow, Playwright and LiveKit were absent. No CUDA/driver packages or weights were downloaded. Artifact inspection found zero known model-weight suffixes in all eight wheels; installation used only those exact artifacts and did not execute application/model constructors. This does not promise arbitrary optional packages will never download assets when run.

The stdlib fetch script downloaded and validated all eight wheels into another new cache, proving its URL/hash path. The setup script used those bytes offline. Corrupt wheel cache was refused and its bytes preserved. A tampered psutil lock hash was rejected by pip download before installation. Setup refused an already-existing venv before modification; pyvenv.cfg remained identical. These are additional installation checks, not extra pytest cases.

The eight reviewed wheels total3,904,009bytes and contain no .pth startup files. After the fixture correction, the original environment's five resource tests passed in0.59seconds and all six rebrand checks passed. These compatibility checks are separate from the149 clean-environment passes.

## Exact regression command

Use the setup procedure in requirements/README.md to obtain a new dev venv. From the checkout:

```powershell
$env:PYTHONPATH = (Get-Location).Path
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONUTF8 = '1'
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'
& "$venv/Scripts/python.exe" -m pytest -q test_brain_v1.py tests/test_llama_backend.py tests/test_brain_task_state.py tests/test_brain_memory_manager.py tests/test_shalini_t1.py tests/test_brain_computer.py tests/test_brain_resources.py tests/test_strict_write.py tests/test_unified_application.py tests/test_phase04_workflow.py tests/test_phase05_memory.py tests/test_phase07_resources.py tests/test_legacy_authorization.py -k 'not ShaliniT1Tests and not test_tensorflow_transformer_architecture' --junitxml="$qa/clean-regression.xml"
```

`$venv` is the newly created dev environment; `$qa` is a new output directory chosen by the operator. Use exact paths rather than accidentally invoking global pytest. No uncontrolled root-wide collection: root scripts can use live services/side effects. All six training-dependent cases are deselected before setup; five StageA neural cases are not collected. No model training or native inference.

Final result: **149 passed,1 skipped,6 deselected,45 subtests passed in8.89seconds**. JUnit has150 case entries; suite count195 includes the45 subtests and must not be added again. Tests cover actual temporary SQLite persistence/FTS/project isolation, native strict file transactions/rollback/junction behavior, scoped authorization, application routing/terminal subprocess, fixture GUI/voice handlers, model HTTP fixtures, cancellation and resources. Actual neural, physical GUI/voice/LiveKit acceptance was not performed.

Skip: `tests.test_strict_write.StrictWriteTests.test_symbolic_link_denied` could not create a fixture because of Windows privilege1314. It remains UNVERIFIED; native junction and hardlink cases passed separately. Six deselected IDs and five uncollected neural IDs are the same exclusions identified in Phase00.5; they are not passes. Their explicit names remain available in that security report.

## Initial failure and correction

First clean run:148passed,1failed,1skip,6deselected. `test_lease_contention_and_crash_release` killed the Popen PID and immediately attempted reacquisition. A diagnostic subprocess proved a Windows venv redirector PID41680 differed from the actual lock-owner interpreter PID51092. Killing/waiting on the actual lock owner released the lease. The fixture now obtains the worker PID in its readiness handshake, terminates/waits using the already-required psutil, then cleans up the launcher. Runtime ModelLease code is unchanged. Original failure and diagnostic were retained in temporary evidence and summarized in the durable JSON rather than erased.

## Reproduction/refresh and limitations

Fresh setup verifies packages on an existing host, not a freshly installed OS/Python or a support claim for every Python3.11+ build. Actual interpreter build, SQLite version, prefixes and installed distributions are recorded in results JSON. Tested environment had no inherited global site packages. Existing global pip26.1.2/psutil7.2.2/pytest9.0.3 remained unchanged; final dev lock uses its own selected transitives.

Raw wheelhouse/install reports, logs, initial failing result, JUnit and negative checks remain at `C:\Users\Mukarram\AppData\Local\Temp\shalini-v4-phase006-738d218dd52f4dc4a75b7bb7be43fd35`. Permanent reproduction uses checked-in scripts/locks, not that temporary path. Optional profiles are not accepted by this Core run. No G6/Phase08 or isolated-action feature gate is advanced.
