import subprocess
import sys
from threading import Event
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock, patch

import psutil

from brain.application import CoreHost

from brain.core import ShaliniBrainCore
from brain.knowledge.sqlite_store import BrainSQLiteStore
from brain.request import BrainRequest
from brain.resources.budget import BudgetExceededError, ModelBusyError, ModelLease, ResourceBudget
from brain.resources.profiles import get_profile


class Phase07ResourceTests(TestCase):
    def test_lease_contention_and_crash_release(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "test.lease"
            lease = ModelLease(path)
            script = ("import os,sys; from pathlib import Path; from brain.resources.budget import ModelLease; "
                      "a=ModelLease(Path(sys.argv[1])); a.acquire(); print('locked:'+str(os.getpid()), flush=True); input()")
            with subprocess.Popen([sys.executable, "-c", script, str(path)], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, text=True) as owner:
                worker = None
                try:
                    label, pid = owner.stdout.readline().strip().split(":", 1)
                    self.assertEqual(label, "locked")
                    worker = psutil.Process(int(pid))
                    with self.assertRaises(ModelBusyError):
                        lease.acquire()
                finally:
                    # Windows venv python.exe can be a redirector. Wait for the
                    # actual lock owner, not only the launcher, before reacquiring.
                    if worker is not None:
                        worker.kill()
                        worker.wait(timeout=5)
                    if owner.poll() is None:
                        owner.kill()
                    owner.wait(timeout=5)
            lease.acquire()
            self.assertTrue(lease.held)
            lease.release()

    def test_reserve_is_based_on_available_ram(self):
        budget = ResourceBudget(get_profile("LOW-END"))
        directory = Path(self.enterContext(TemporaryDirectory()))
        budget.lease = ModelLease(directory / "test.lease")
        with patch.object(budget.monitor, "snapshot", return_value={
                "available": True, "process_ram_mb": 100, "system_available_ram_mb": 300}):
            with self.assertRaises(BudgetExceededError):
                budget.admit_model("t1", None)
            self.assertFalse(budget.lease.held)
            budget.check_memory(400)
        self.assertEqual(budget.profile.cpu_threads, 2)

    def test_deferred_commands_and_failed_load_retry(self):
        with TemporaryDirectory() as directory:
            core = ShaliniBrainCore("phase07", t1_checkpoint=str(Path(directory) / "missing"),
                                   defer_model=True, store=BrainSQLiteStore(str(Path(directory) / "test.db")))
            self.addCleanup(core.close)
            core.budget.lease = ModelLease(Path(directory) / "test.lease")
            with patch.object(core.budget, "admit_model", wraps=core.budget.admit_model) as admit:
                self.assertEqual(core.submit(BrainRequest("6 * 7", "text", "s"))["response"], "42")
                admit.assert_not_called()
                for _ in range(2):
                    outcome = core.submit(BrainRequest("Continue this text.", "text", "s"))
                    self.assertEqual(outcome["failure"], "backend_startup_failed")
                    self.assertFalse(core.budget.lease.held)
                self.assertEqual(admit.call_count, 2)

    def test_idle_timer_releases_only_after_request(self):
        unloaded = Event()
        core = Mock(model_idle_seconds=.03)
        core.submit.return_value = {"task_status": "COMPLETED"}
        core.unload_idle_model.side_effect = unloaded.set
        host = CoreHost("t1", factory=lambda: core)
        self.addCleanup(host.close)
        result = host.submit(BrainRequest("hello", "text", "s"))
        self.assertEqual(result["task_status"], "COMPLETED")
        self.assertTrue(unloaded.wait(2))
        core.unload_idle_model.assert_called_once()

    def test_pressure_mid_request_releases_ownership(self):
        from brain.inference.llama_backend import LlamaBackend

        with TemporaryDirectory() as directory:
            root = Path(directory)
            lease = ModelLease(root / "test.lease")
            with patch("brain.resources.budget.ModelLease", return_value=lease), patch.object(LlamaBackend, "load"):
                core = ShaliniBrainCore("phase07", model_path="fixture.gguf",
                                        store=BrainSQLiteStore(str(root / "test.db")))
                self.addCleanup(core.close)

            def pressure(_, options):
                options["check_resources"]()

            with patch.object(core.backend, "generate", side_effect=pressure), patch.object(
                core.budget, "check_memory", side_effect=[None, BudgetExceededError("simulated pressure")]
            ), patch.object(core.backend, "health", wraps=core.backend.health) as health:
                snapshot = health()
                health.return_value = {**snapshot, "loaded": True}
                result = core.submit(BrainRequest("Continue this text.", "text", "s"))
            self.assertEqual(result["failure"], "BudgetExceededError")
            self.assertFalse(lease.held)
            self.assertEqual(core.submit(BrainRequest("6 * 7", "text", "s"))["response"], "42")
