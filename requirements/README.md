# Reproducible Windows CPU Brain Core

Verified target: **CPython3.14.4, Windows11 AMD64**. Runtime: psutil7.2.2 only, plus Python stdlib. Core tests add pytest9.0.3 and its complete pinned transitives. Bootstrap pip26.3 is pinned separately. No CUDA/driver, TensorFlow, NumPy, model, browser, GUI or training package is included. Existing root requirements.txt is the historical broad optional environment, not this installation path.

The project currently runs from its source checkout rather than an installed distribution. Use the verified Git checkpoint as well as the dependency lock. No application build/install hook runs. Python itself must be installed separately; version/platform are checked by setup. This verifies a fresh venv on the existing host, not a fresh Windows image or Python installer provenance.

## Setup in PowerShell

From the checkout, select a **new** environment path; existing paths are refused rather than upgraded:

```powershell
$wheelhouse = Join-Path $env:TEMP ('shalini-wheels-' + [guid]::NewGuid().ToString('N'))
# Downloads only two reviewed wheels (pip/psutil); verifies SHA256 before publication.
python scripts/fetch_brain_wheels.py $wheelhouse
if ($LASTEXITCODE -ne 0) { throw 'Wheel verification failed' }
$venv = Join-Path (Get-Location).Path '.venv-brain-cpu'
& ./scripts/setup_brain_cpu.ps1 -VenvPath $venv -Wheelhouse $wheelhouse
& "$venv/Scripts/python.exe" -I -m pip --isolated check
```

For tests, fetch with `--with-tests` and use a separate new path such as `.venv-brain-dev` with `-WithTests`. Setup uses --no-index, --require-hashes and --only-binary=:all: for actual installation; the ensurepip bootstrap is upgraded from reviewed local bytes without contacting an index. No activation is required and system/user Python packages remain unchanged. If local execution policy prevents a PowerShell script, review the file and perform its explicit venv/offline pip commands manually; do not weaken machine-wide policy.

The fetch script retrieves only exact reviewed files.pythonhosted.org wheels, checks saved hashes and refuses corrupt existing files. No weights are downloaded. Package installation does not launch a model or initialize optional download-capable voice libraries. A wheelhouse may be copied offline after preserving the lock/audit files; do not bypass hash checks. No compiled model runtime is built.

## Smoke test without models

Use the new interpreter from the checkout:

```powershell
@'
from tempfile import TemporaryDirectory
from pathlib import Path
from brain.core import ShaliniBrainCore
from brain.knowledge.sqlite_store import BrainSQLiteStore
with TemporaryDirectory() as scratch:
    core = ShaliniBrainCore('smoke', tool_only=True,
        store=BrainSQLiteStore(str(Path(scratch) / 'brain.db')))
    try:
        print(core.ask('calculate 6 * 7')['response'])  # 42
    finally:
        core.close()
'@ | & "$venv/Scripts/python.exe" -
```

This explicitly selects tool-only Core. It is not a claim that a neural model generated42. Production routing defaults remain legacy/opt-in, unchanged by setup. See docs/v4/PHASE_00_6_CLEAN_INSTALL_TESTS.md for the exact pytest command. Use optional/README.md for separate model, GUI, browser and voice environments and their open gates.

## Lock maintenance

Existing pip/venv is sufficient; no uv/pip-tools migration or extra runtime build tooling was justified for this small graph. Inputs are brain-core.in, brain-dev.in and bootstrap.in. Locks contain every active dependency and one reviewed wheel hash per exact tested target. They deliberately fail on unsupported wheel/platform combinations rather than silently compile a source package. Other Python/OS targets require separately generated and tested locks.

In a reviewed maintenance environment with fixed pip, download candidates from official PyPI:

```powershell
$newWheelhouse = Join-Path $env:TEMP ('shalini-refresh-' + [guid]::NewGuid().ToString('N'))
& "$venv/Scripts/python.exe" -I -m pip --isolated download --index-url https://pypi.org/simple --only-binary=:all: --dest $newWheelhouse -r requirements/brain-dev.in -r requirements/bootstrap.in
python scripts/lock_brain_dependencies.py $newWheelhouse --output requirements/locks
python scripts/audit_brain_dependencies.py
```

Choose an empty new wheelhouse; the generator rejects missing/duplicate/unexpected distributions. Review direct pins versus inputs, active dependency markers, upstream hashes, licenses and advisories, then repeat fresh offline installs/tests before committing new locks. A generated hash alone is not independent provenance; the audit verifies against exact PyPI release records. OSV network failures, pagination or known findings fail the audit, not a clean result. License expressions and bundled license-file digests are retained in artifacts JSON; preserve notices when redistributing wheels.

See [dependency audit](../docs/v4/PHASE_00_6_DEPENDENCY_AUDIT.md) for package licenses, the rejected vulnerable installer candidate and portability constraints. No Linux/ARM64, optional TF/GUI/voice or physical i3 claim follows from this lock.
