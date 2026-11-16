import tempfile
from pathlib import Path
from threading import Event, Thread
import unittest
from unittest.mock import patch

from brain.cognition.task_state import TaskRun
from brain.core import ShaliniBrainCore
from brain.inference import GenerationResult
from brain.knowledge.sqlite_store import BrainSQLiteStore


class TaskStateTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.path = str(Path(directory) / "test.db")
        self.store = BrainSQLiteStore(self.path)
        self.core = ShaliniBrainCore("alpha", store=self.store)

    def test_stages_and_tool_budget(self):
        generated = GenerationResult("answer", 10, 1, 11, 0.1, 10)
        with patch.object(self.core.backend, "generate", return_value=generated) as generate:
            result = self.core.ask("hello", max_tokens=17)
            self.assertEqual(generate.call_args.kwargs["options"]["max_tokens"], 17)
            with self.assertRaises(PermissionError):
                self.core.ask("hello", authorized_tool="get_time", tool_calls=0)
        history = self.core.recover_task(result["task_id"])["history"]
        self.assertEqual([entry["step_name"] for entry in history], [
            "UNDERSTAND", "RECALL", "RETRIEVE", "PLAN", "AUTHORIZE", "ACT", "OBSERVE", "VERIFY", "REMEMBER", "RESPOND",
        ])

    def test_tool_only_and_restart_recovery(self):
        run = TaskRun(self.store, "alpha", 10, 8, 0)
        run.checkpoint("PLAN")
        reopened = BrainSQLiteStore(self.path)
        core = ShaliniBrainCore("alpha", store=reopened, tool_only=True)
        self.assertEqual(core.recover_task(run.task_id)["task_status"], "INCOMPLETE")
        other = ShaliniBrainCore("beta", store=reopened, tool_only=True)
        self.assertIsNone(other.recover_task(run.task_id))
        self.assertEqual(core.ask("6 * 7")["response"], "42")
        self.assertEqual(core.ask("hello")["execution_mode"], "UNAVAILABLE")

    def test_cancel_and_deadline(self):
        started, release = Event(), Event()
        generated = GenerationResult("answer", 10, 1, 11, 0.1, 10)
        results = []

        def wait(*args, **kwargs):
            started.set()
            release.wait(2)
            return generated

        with patch.object(self.core.backend, "generate", side_effect=wait):
            worker = Thread(target=lambda: results.append(self.core.ask("hello")))
            worker.start()
            try:
                self.assertTrue(started.wait(2))
                self.assertTrue(self.core.cancel_task(self.core.active_task_id))
            finally:
                release.set()
                worker.join(3)
        self.assertEqual(results[0]["task_status"], "CANCELLED")
        with patch("brain.cognition.task_state.monotonic", side_effect=[0, 1, 1]):
            self.assertEqual(self.core.ask("hello", timeout_seconds=0.1)["task_status"], "DEADLINE_EXCEEDED")
