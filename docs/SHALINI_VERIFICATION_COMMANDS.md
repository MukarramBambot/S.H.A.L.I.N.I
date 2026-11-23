# SHALINI verification commands

Run from the repository root on Windows with the existing Python research packages and verified local model files. This document includes the scripts used for the live probes. It creates a new disposable temporary directory. Existing weights, user databases, checkpoints and network settings are left in place.

## Inspect the repository and prepare a new audit directory

```powershell
# Run from D:\Projects\Shalini\S.H.A.L.I.N.I
git branch --show-current
git status --short
git log -18 --oneline
node "$HOME/.claude/gsd-core/bin/gsd-tools.cjs" init progress
Get-CimInstance Win32_Processor | Select-Object Name,NumberOfLogicalProcessors
Get-CimInstance Win32_ComputerSystem | Select-Object TotalPhysicalMemory
Get-CimInstance Win32_OperatingSystem | Select-Object Caption,BuildNumber
Get-CimInstance Win32_VideoController | Select-Object Name
Get-NetAdapter | Select-Object Name,Status
Get-FileHash brain/data/a.toon,brain/data/toon/a.toon,brain/data/toon/a.toon.bak

$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONPATH = (Get-Location).Path
$audit = Join-Path ([IO.Path]::GetTempPath()) ('shalini-audit-' + [guid]::NewGuid().ToString('n'))
New-Item -ItemType Directory $audit | Out-Null
```

## Run the safe automated suites

```powershell
python -m unittest -v test_brain_v1 tests.test_llama_backend tests.test_brain_task_state tests.test_brain_memory_manager tests.test_shalini_t1 tests.test_brain_computer tests.test_brain_resources
if ($LASTEXITCODE -ne 0) { throw 'Brain regression suite failed' }
if (Test-Path -LiteralPath '_test_migration_sandbox') { throw 'Rebrand fixture path already exists' }
python test_rebrand_integrity.py

# Targeted Core, SQLite, Windows and resource checks
python -m unittest -v tests.test_brain_task_state tests.test_brain_memory_manager tests.test_brain_computer tests.test_brain_resources
```

Audited output was `Ran 33 tests in 6.284s` and `OK`, plus six successful rebrand checks. The native hidden-window and actual T1 tests ran. Qwen protocol cases in the unittest suite use fixtures and mocks. The test module also uses mocked backend and tool behavior for some policy cases. An unclosed SQLite `ResourceWarning` and Keras deprecation warning were observed.

Avoid broad test discovery from the repository working directory. The legacy `test_memory.py` sets and removes a fixed relative `_test_memory.db` on import. The rebrand script uses a fixed migration fixture directory. Browser, keyring, live router/agent, voice and audio scripts can start services, use local credentials, make external calls, trigger additional model loading or write fixtures. `test_browser.py` writes/deletes a Windows credential and calls an external URL. The audit did not run those live integrations or change system firewall rules.

## Train the fresh T1 checkpoint

```powershell
python -m brain.transformer.experiment (Join-Path $audit 't1') --steps 48 | Tee-Object -FilePath (Join-Path $audit 'training.json')
if ($LASTEXITCODE -ne 0) { throw 'T1 training failed' }
```

The audit used seed 117 and generated four sequences per split. Training finished with loss 0.247660, validation loss 0.527066, 25,824 parameters, 3.07 s inside training, and 349.63 MiB peak process RAM. The normal research CLI also supports `--resume`; the independent unittest exercised that path.

## Fresh-process inference, independent modes, recall and deterministic coding fixture

The fixture intentionally compares backend-direct capability prompts with a separate full Core path. Python's loopback guard is application-level coverage. It does not restrict Windows or the native child process.

```powershell
@'
import ast, json, os, re, statistics, subprocess, sys, time
from dataclasses import asdict, replace
from pathlib import Path
from brain.core import ShaliniBrainCore
from brain.cognition.task_state import TaskRun
from brain.knowledge.sqlite_store import BrainSQLiteStore
from brain.knowledge.toon_codec import TOONCodec
from brain.resources.budget import BudgetExceededError
from brain.resources.monitor import ResourceMonitor

mode, directory = sys.argv[1:]
root = Path(directory)
store = BrainSQLiteStore(str(root / "audit.db"))
if mode == "seed":
    repo = root / "fixture"
    repo.mkdir()
    (repo / "pricing.py").write_text("def subtotal(price, quantity):\n    return price + quantity\n", encoding="utf-8")
    (repo / "test_pricing.py").write_text(
        "from pricing import subtotal\nimport unittest\n"
        "class Price(unittest.TestCase):\n"
        "    def test_total(self):\n        self.assertEqual(subtotal(5, 3), 15)\n"
        "        self.assertEqual(subtotal(20, 0), 0)\n", encoding="utf-8")
    store.save_project("audit", "Audit fixture", root_path=str(repo))
    core = ShaliniBrainCore("audit", store=store, tool_only=True)
    core.index_repository(str(repo))
    record = core.memories.save("semantic", "Pricing subtotal", "The fixture pricing codeword is ORCHID. Subtotal is per-unit price times quantity.", "Audit fixture requirements", verified=True)
    other = ShaliniBrainCore("other", store=store, tool_only=True)
    other.memories.save("semantic", "Pricing subtotal", "The fixture pricing codeword is DECOY.", "Other project", verified=True)
    task = TaskRun(store, "audit", 20, 8, 0)
    task.checkpoint("ACT")
    (root / "seed.json").write_text(json.dumps({"memory": record.memory_id, "task": task.task_id}))
    core.close()
    other.close()
    sys.exit(0)

for name in ("SHALINI_GGUF_MODEL", "SHALINI_LLAMA_SERVER", "SHALINI_GGUF_SHA256"):
    os.environ.pop(name, None)
def loopback(event, args):
    if event == "socket.connect" and args[1][0] not in ("127.0.0.1", "::1"):
        raise PermissionError("Audit Python loopback guard")
    if event == "socket.getaddrinfo" and args[0] not in ("127.0.0.1", "::1"):
        raise PermissionError("Audit Python DNS guard")
sys.addaudithook(loopback)
monitor = ResourceMonitor()
start = time.perf_counter()
options = {
    "t1": {"t1_checkpoint": str(root / "t1"), "llama_server": "disabled-llama-server.exe"},
    "qwen": {
        "model_path": str(Path("brain/models/qwen2.5-coder-0.5b-instruct-q4_k_m.gguf").resolve()),
        "llama_server": str(Path("brain/models/llama-runtime/b12359/llama-server.exe").resolve()),
        "model_sha256": "1d9614638d18024d0fbb36575a15f1302a3adf044df10345688ec4f6e1c4ff32",
    },
    "tools": {"tool_only": True, "llama_server": "disabled-llama-server.exe"},
}[mode]
core = ShaliniBrainCore("audit", store=store, **options)
load = time.perf_counter() - start

def code_ok(text, multiply=False):
    blocks = re.findall(r"```(?:python)?\s*(.*?)```", text, flags=re.S)
    for candidate in blocks or [text]:
        try:
            tree = ast.parse(candidate.strip())
        except SyntaxError:
            continue
        if multiply:
            expected = ast.parse("def subtotal(price, quantity):\n    return price * quantity")
            if ast.dump(tree) == ast.dump(expected):
                return True
        elif ast.dump(tree) == ast.dump(ast.parse("def square(n):\n    return n * n")):
            return True
    return False

checks = [
    ("understanding", "What animal says meow? Answer with one word.", lambda s: s.strip().lower().rstrip(".") == "cat"),
    ("instruction", "Reply with exactly the word READY.", lambda s: s.strip() == "READY"),
    ("arithmetic", "What is 6 multiplied by 7? Reply with the integer only.", lambda s: s.strip() == "42"),
    ("python", "Write Python def square(n) using n * n. Output Python code only.", code_ok),
    ("coding", "Fix this Python bug: def subtotal(price, quantity): return price + quantity. It should charge price per unit. Output the corrected function only.", lambda s: code_ok(s, True)),
    ("planning", "Plan a Python bug fix in three short steps: inspect the source, edit it, then run tests.", lambda s: bool(re.search(r"inspect.*(?:edit|fix|change).*test", s.lower(), re.S))),
    ("tool_proposal", 'Return JSON only with the key "tool" set to "get_time".', lambda s: bool(re.fullmatch(r'\s*\{\s*"tool"\s*:\s*"get_time"\s*\}\s*', s))),
]

def task(prompt):
    try:
        result = core.ask(prompt, max_tokens=24)
    except ValueError as exc:
        return {"response": "", "error": str(exc), "task_status": "FAILED"}
    return {key: result.get(key) for key in ("response","recalled_context","code_locators","completion_tokens","execution_mode","task_status","latency_seconds","first_token_seconds")}

try:
    ids = json.loads((root / "seed.json").read_text())
    status = core.status()
    memory = core.lookup_project_knowledge("Pricing subtotal")
    report = {"mode": mode, "load": load, "health": status["inference"],
              "recovery": core.recover_task(ids["task"])["task_status"],
              "lookups": [item["content"] for item in memory if item["entity_type"] == "MEMORY_RECORD"],
              "arithmetic": task("6 * 7")}
    if mode == "tools":
        report["language"] = task("What is the pricing codeword?")
        report["authorized_tool"] = core.ask("Time", authorized_tool="get_time")["execution_mode"]
        repo = root / "fixture"
        def verify():
            return subprocess.run([sys.executable, "-m", "unittest", "-q", "test_pricing"],
                                  cwd=repo, capture_output=True, timeout=10).returncode == 0
        started = time.perf_counter()
        report["baseline_tests_pass"] = verify()
        edit = lambda approved: core.apply_reviewed_replacement(str(repo), "pricing.py", "price + quantity",
                                                                 "price * quantity", approved=approved, verify=verify)
        report["before_approval"] = edit(False)["status"]
        report["after_fixture_approval"] = edit(True)["status"]
        report["post_approval_tests_pass"] = verify()
        report["fixture_patch_seconds"] = time.perf_counter() - started
        # Keep the failing fixture for model tests after proving deterministic patching.
        from brain.coding.patch_engine import PatchEngine
        assert PatchEngine.rollback(str(repo / "pricing.py"))
        core.index_repository(str(repo))
        reopened = ShaliniBrainCore("audit", store=BrainSQLiteStore(str(root / "audit.db")), tool_only=True)
        report["verified_findings"] = len(reopened.lookup_project_knowledge("Verified change pricing"))
        reopened.close()
    else:
        backend = core.backend
        backend.config.temperature = 0
        report["memory_task"] = task("What is the pricing codeword? Reply with the word only.")
        prompt = "Fix the bug in subtotal in pricing.py. Return only the corrected function."
        coding_start = time.perf_counter()
        candidate = task(prompt)
        retry = task(prompt + " Existing tests expect subtotal(5, 3) == 15 and subtotal(20, 0) == 0.")
        report["coding"] = {"first": candidate, "retry": retry,
                            "first_pass": code_ok(candidate["response"], True),
                            "retry_pass": code_ok(retry["response"], True),
                            "seconds": time.perf_counter() - coding_start}
        report["checks"] = []
        for label, prompt, check in checks:
            result = backend.generate([{"role": "user", "content": prompt}], {"max_tokens": 32, "temperature": 0})
            report["checks"].append({"case": label, "pass": check(result.text), **asdict(result)})
        if mode == "t1":
            msg = [{"role": "user", "content": "ab"}]
            a = backend.generate(msg, {"max_tokens": 12, "temperature": 0})
            b = backend.generate(msg, {"max_tokens": 12, "temperature": 0})
            report["pattern"] = asdict(a)
            report["repeat_equal"] = a.text == b.text
        else:
            data = core.memory.context_data("pricing subtotal", 3)
            compact = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
            plain = "Project: {project}\nProject ID: {id}".format(**data)
            for item in data["relevant_knowledge"]:
                plain += "\nMemory ID: {id}\nType: {type}\nTitle: {title}\nSummary: {summary}".format(**item)
            report["context_tokens"] = {k: backend.count_tokens(v) for k,v in {
                "toon": TOONCodec.encode(data), "json": compact, "plain": plain}.items()}
            timings = []
            for _ in range(30):
                began = time.perf_counter()
                core.memory.context_data("pricing subtotal")
                timings.append((time.perf_counter() - began) * 1000)
            report["context_median_ms"] = statistics.median(timings)
            child = ResourceMonitor(backend.health()["pid"])
            child.snapshot()
            report["benchmark"] = asdict(backend.generate([{"role": "user", "content": "Give a Python dictionary example."}],
                                                           {"max_tokens": 48, "temperature": 0, "cache_prompt": False}))
            report["child_resources"] = child.snapshot()
        core.budget.profile = replace(core.budget.profile, max_ram_mb=1)
        try:
            core.ask("Explain Python.")
        except BudgetExceededError:
            report["budget_refused"] = True
    report["process_resources"] = monitor.snapshot()
    with store._get_connection() as conn:
        report["database"] = [conn.execute(statement).fetchone()[0] for statement in (
            "PRAGMA quick_check", "PRAGMA journal_mode", "PRAGMA user_version")]
    (root / f"{mode}.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(mode, load, report["health"]["execution_mode"])
finally:
    core.close()
'@ | Set-Content -Encoding utf8 (Join-Path $audit 'audit_probe.py')
foreach ($mode in @('seed','t1','qwen','tools')) {
    python (Join-Path $audit 'audit_probe.py') $mode $audit
    if ($LASTEXITCODE -ne 0) { throw "Audit probe failed in $mode mode" }
}
```

## Repeat T1 restore across processes, check CodeCache freshness and cancel live Qwen

```powershell
@'
import ast, json, os, re, sys, time
from pathlib import Path
from tempfile import TemporaryDirectory
from brain.core import ShaliniBrainCore
from brain.inference import ModelConfig
from brain.inference.shalini_t1_backend import T1Backend
from brain.knowledge.sqlite_store import BrainSQLiteStore

root = Path(sys.argv[1])
model = Path("brain/models/qwen2.5-coder-0.5b-instruct-q4_k_m.gguf").resolve()
server = Path("brain/models/llama-runtime/b12359/llama-server.exe").resolve()
with TemporaryDirectory(dir=root) as scratch:
    repo = Path(scratch)
    source = repo / "pricing.py"
    source.write_text("def subtotal(price, quantity):\n    return price + quantity\n", encoding="utf-8")
    store = BrainSQLiteStore(str(repo / "brain.db"))
    store.save_project("fresh", "Fresh fixture", root_path=str(repo))
    core = ShaliniBrainCore("fresh", model_path=str(model), llama_server=str(server), store=store)
    target = ast.dump(ast.parse("def subtotal(price, quantity):\n    return price * quantity"))
    try:
        core.backend.config.temperature = 0
        core.memories.save("semantic", "Subtotal", "Charge the per-unit price for all units.", "Fixture rule", verified=True)
        core.index_repository(str(repo))
        outcomes = []
        for suffix in ("", " Tests expect subtotal(5, 3) == 15 and subtotal(20, 0) == 0."):
            started = time.perf_counter()
            result = core.ask("Fix the bug in subtotal in pricing.py. Return only the corrected function." + suffix, max_tokens=128)
            text = result["response"]
            recognized = False
            for candidate in re.findall(r"```(?:python)?\s*(.*?)```", text, re.S) or [text]:
                try:
                    recognized |= ast.dump(ast.parse(candidate.strip())) == target
                except SyntaxError:
                    pass
            outcomes.append({"pass": recognized, "output": text, "seconds": time.perf_counter() - started,
                             "tokens": result["completion_tokens"]})
            if recognized:
                break
        source.unlink()  # This file was created above in the disposable fixture.
        core.index_repository(str(repo))
        stale = len(core.code_cache.search_symbols("fresh", "subtotal"))
        chunks = core.backend.stream([{"role":"user","content":"Explain code testing in detail."}], {"max_tokens":128})
        first = next(chunks)
        core.backend.cancel()
        try:
            next(chunks)
        except RuntimeError as exc:
            cancellation = str(exc)
        else:
            cancellation = "stream returned another chunk after cancellation"
        finally:
            chunks.close()
        print(json.dumps({"coding128":outcomes,"removed_file_stale_hits":stale,"first_chunk":first,
                          "cancel":cancellation,"after_cancel":core.backend.health()["loaded"]}))
    finally:
        core.close()
backend = T1Backend()
backend.load(ModelConfig("T1", str(root / "t1"), max_tokens=12, temperature=0))
try:
    result = backend.generate([{"role":"user","content":"ab"}])
    reference = json.loads((root / "t1.json").read_text())["pattern"]["text"]
    print(json.dumps({"fresh_process_text":result.text,"matches_first_process":result.text == reference}))
finally:
    backend.unload()
'@ | Set-Content -Encoding utf8 (Join-Path $audit 'supplemental.py')
python (Join-Path $audit 'supplemental.py') $audit
```

## Verify one live Qwen coding proposal through approval and tests

This harness accepts only the exact expected function AST and runs a pre-authored disposable test module. Approval is explicitly withheld on the first application attempt. Synthetic approval is issued only for the allowlisted candidate. A rejected model's test suggestions are never executed.

```powershell
@'
import ast, json, re, subprocess, sys, time
from pathlib import Path
from tempfile import TemporaryDirectory
from brain.core import ShaliniBrainCore
from brain.knowledge.sqlite_store import BrainSQLiteStore
root = Path(sys.argv[1])
model = Path("brain/models/qwen2.5-coder-0.5b-instruct-q4_k_m.gguf").resolve()
server = Path("brain/models/llama-runtime/b12359/llama-server.exe").resolve()
with TemporaryDirectory(dir=root) as scratch:
    repo = Path(scratch)
    source = repo / "pricing.py"
    original = "def subtotal(price, quantity):\n    return price + quantity\n"
    source.write_text(original, encoding="utf-8")
    (repo / "test_pricing.py").write_text(
        "from pricing import subtotal\nimport unittest\nclass Price(unittest.TestCase):\n"
        "    def test_bulk(self):\n        self.assertEqual(subtotal(5, 3), 15)\n"
        "    def test_zero(self):\n        self.assertEqual(subtotal(20, 0), 0)\n", encoding="utf-8")
    store = BrainSQLiteStore(str(repo / "brain.db"))
    store.save_project("fresh", "Fresh fixture", root_path=str(repo))
    core = ShaliniBrainCore("fresh", model_path=str(model), llama_server=str(server), store=store)
    approved_shape = ast.dump(ast.parse("def subtotal(price, quantity):\n    return price * quantity"))
    def verify():
        return subprocess.run([sys.executable,"-m","unittest","-q","test_pricing"], cwd=repo,
                              capture_output=True, timeout=10).returncode == 0
    try:
        start = time.perf_counter()
        assert not verify()
        core.backend.config.temperature = 0
        core.memories.save("semantic", "Subtotal", "Charge the per-unit price for all units.", "Fixture rule", verified=True)
        core.index_repository(str(repo))
        attempts = []
        candidate = None
        for suffix in ("", " Tests expect subtotal(5, 3) == 15 and subtotal(20, 0) == 0."):
            output = core.ask("Fix the bug in subtotal in pricing.py. Return only the corrected function." + suffix, max_tokens=128)
            attempts.append(output["response"])
            for block in re.findall(r"```(?:python)?\s*(.*?)```", output["response"], re.S) or [output["response"]]:
                try:
                    tree = ast.parse(block.strip())
                    if ast.dump(tree) == approved_shape:
                        candidate = ast.unparse(tree) + "\n"
                        break
                except SyntaxError:
                    pass
            if candidate:
                break
        if candidate is None:
            print(json.dumps({"mode": output["execution_mode"], "attempts": attempts, "approved": False}))
            sys.exit(0)
        denied = core.apply_reviewed_replacement(str(repo),"pricing.py",original,candidate,approved=False,verify=verify)
        assert denied["status"] == "APPROVAL_REQUIRED" and source.read_text(encoding="utf-8") == original
        # The fixture driver gives approval only to the exact allowlisted AST above.
        applied = core.apply_reviewed_replacement(str(repo),"pricing.py",original,candidate,approved=True,verify=verify)
        assert applied["status"] == "VERIFIED" and verify()
        reopened = BrainSQLiteStore(str(repo / "brain.db"))
        evidence = reopened.search_fts("verified pricing","fresh",entity_type="VERIFIED_CHANGE")
        assert evidence and evidence[0]["entity_id"] == applied["finding_id"]
        print(json.dumps({"mode":output["execution_mode"],"tokens":output["completion_tokens"],
                          "attempts":attempts,"approval":denied["status"],"patch":applied["status"],"tests":2,
                          "reopened_finding":True,"seconds":time.perf_counter()-start}))
    finally:
        core.close()
'@ | Set-Content -Encoding utf8 (Join-Path $audit 'model_approved_patch.py')
python (Join-Path $audit 'model_approved_patch.py') $audit
```

## Verify actual interruption and restart classification

The child exits deliberately during a mock tool action in a temporary database. No model, personal file or OS-wide state is touched. Use a fresh audit directory on subsequent runs.

```powershell
@'
import json, os, subprocess, sys
from pathlib import Path
from unittest.mock import patch
from brain.core import ShaliniBrainCore
from brain.knowledge.sqlite_store import BrainSQLiteStore

root = Path(sys.argv[1])
store = BrainSQLiteStore(str(root / "interrupted.db"))
core = ShaliniBrainCore("interrupt-audit", store=store, tool_only=True)
if len(sys.argv) == 3:
    with patch("brain.core.authorize_read_only_tool", return_value=lambda: os._exit(23)):
        core.ask("Time", authorized_tool="get_time")
else:
    child = subprocess.run([sys.executable, __file__, str(root), "child"], timeout=15)
    assert child.returncode == 23
    with store._get_connection() as conn:
        task = conn.execute("SELECT task_id FROM tasks WHERE project_id = ?", ("interrupt-audit",)).fetchone()[0]
    restored = core.recover_task(task)
    result = {"child_exit": child.returncode, "status": restored["task_status"],
              "stages": [row["step_name"] for row in restored["history"]]}
    assert result["status"] == "INCOMPLETE" and result["stages"][-1] == "ACT"
    print(json.dumps(result))
    core.close()
'@ | Set-Content -Encoding utf8 (Join-Path $audit 'recovery_probe.py')
python (Join-Path $audit 'recovery_probe.py') $audit
```

## Run the native ECO benchmark

```powershell
python -m brain.inference.native_benchmark brain/models/qwen2.5-coder-0.5b-instruct-q4_k_m.gguf brain/models/llama-runtime/b12359/llama-server.exe --threads 4 --contexts 2048 --sha256 1d9614638d18024d0fbb36575a15f1302a3adf044df10345688ec4f6e1c4ff32 |
    Set-Content -Encoding utf8 (Join-Path $audit 'native-matrix.json')
if ($LASTEXITCODE -ne 0) { throw 'Native benchmark failed' }
$m = Get-Content (Join-Path $audit 'native-matrix.json') -Raw | ConvertFrom-Json
$m.runs | Select-Object threads,context,load_seconds,reload_seconds
$m.runs.runs | ConvertTo-Json -Depth 5
```

The rerun generated 68.06 and 72.40 tokens/s, with 0.277 and 0.259 s first-token latency. Both child launches took about 0.63 s. Target i3/8 GB and iGPU tests require the target equipment. OS-level egress denial requires an authorized isolated environment.

## T1 CPU utilization sample

This separate process samples utilization over eight warmed short generations.

```powershell
@'
import json, sys, time
from pathlib import Path
from brain.inference import ModelConfig
from brain.inference.shalini_t1_backend import T1Backend
from brain.resources.monitor import ResourceMonitor
monitor = ResourceMonitor()
backend = T1Backend()
start = time.perf_counter()
backend.load(ModelConfig("T1", str(Path(sys.argv[1]) / "t1"), max_tokens=12, temperature=0))
startup = time.perf_counter() - start
try:
    messages = [{"role": "user", "content": "ab"}]
    backend.generate(messages)
    monitor.snapshot()
    started = time.perf_counter()
    runs = [backend.generate(messages) for _ in range(8)]
    resources = monitor.snapshot()
    print(json.dumps({"startup": startup, "elapsed": time.perf_counter() - started,
                      "tokens": sum(run.completion_tokens for run in runs), "resources": resources}))
finally:
    backend.unload()
'@ | Set-Content -Encoding utf8 (Join-Path $audit 't1_cpu_probe.py')
python (Join-Path $audit 't1_cpu_probe.py') $audit
```

## Run the safe legacy selection

This is an explicit 29-case selection. It suppresses external sockets in the Python harness and replaces embedding calls with an outage fixture. Live browser/vault, legacy model/voice endpoints, real key use, and interactive desktop behavior are excluded.

```powershell
@'
import importlib, os, runpy, sys
from pathlib import Path
from unittest.mock import patch
repo, audit = map(Path, sys.argv[1:])
os.chdir(audit)
def guard(event, args):
    if event in ("socket.connect", "socket.getaddrinfo"):
        raise PermissionError("Network disabled in legacy fixture driver")
sys.addaudithook(guard)
import config
config.KEYS_FILE = str(audit / "no-keys.json")
for name in list(os.environ):
    if name.startswith(("GEMINI_KEY_", "GROQ_KEY_", "OPENROUTER_KEY_", "SARVAM_")):
        os.environ.pop(name)
cases = {
    "test_shalini": ["main"],
    "test_hardening": ["test_unhashable_deps", "test_heuristic_precision", "test_norm_toolcalls", "test_inflight_fanout", "test_enforced_local_fallback"],
    "test_routes": ["test_assignment_one_to_one", "test_affinity", "test_spill", "test_round_robin", "test_router_uses_route_key"],
    "test_router": ["test_rotation", "test_key_failover", "test_provider_failover", "test_offline_to_local"],
    "test_orchestrator": ["test_heuristic", "test_extract_json", "test_plan_validation", "test_execute_parallel", "test_roster"],
    "test_sarvam": ["test_script_detection", "test_lang_directive", "test_apply_lang"],
}
errors = []
passed = 0
for module_name, functions in cases.items():
    for function in functions:
        try:
            getattr(importlib.import_module(module_name), function)()
            passed += 1
        except Exception as exc:
            errors.append((module_name, function, type(exc).__name__, str(exc)))
try:
    with patch("memory.embed.embed", return_value=None):
        runpy.run_path(str(repo / "test_memory.py"), run_name="__main__")
    passed += 6
except Exception as exc:
    errors.append(("test_memory", "script", type(exc).__name__, str(exc)))
print("LEGACY SAFE CASES", passed, "ERRORS", errors)
'@ | Set-Content -Encoding utf8 (Join-Path $audit 'legacy_probe.py')
python (Join-Path $audit 'legacy_probe.py') (Get-Location).Path $audit
```

Expected audit summary `LEGACY SAFE CASES 29 ERRORS []`. The legacy embedding test reported `UNAVAILABLE → keyword fallback`, which is evidence for fallback behavior only.
