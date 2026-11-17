"""Phase 04 workflow contracts, native effects and durable recovery."""

import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
from unittest import TestCase, skipUnless
from unittest.mock import Mock, patch

import config
from brain.application import CoreHost, UnifiedSession
from brain.cognition.task_state import TaskRun
from brain.core import ShaliniBrainCore
from brain.inference import GenerationResult
from brain.knowledge.sqlite_store import BrainSQLiteStore


def calculate(expression="6 * 7", expected="42"):
    return {"operation": "calculate", "arguments": {"expression": expression, "expected": expected}}


def write(path="note.txt", content="exact text"):
    return {"operation": "write", "arguments": {"path": path, "content": content}}


def read(path="note.txt", expected="exact text"):
    return {"operation": "read", "arguments": {"path": path, "expected": expected}}


def command(*steps):
    return "/task " + json.dumps({"steps": steps}, ensure_ascii=False)


class WorkflowTests(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory(dir=Path.cwd())))
        self.store = BrainSQLiteStore(str(self.root / "workflow.db"))
        self.core = ShaliniBrainCore("workflow", store=self.store, tool_only=True)
        self.host = CoreHost("tools", lambda: self.core)
        self.addCleanup(self.host.close)
        self.confirm = Mock(return_value=True)
        self.session = UnifiedSession(self.host, "text", confirm=self.confirm, require_typed_writes=True)
        self.enterContext(patch.multiple(config, STRICT_WRITE_TEXT_FILE=True,
                                         STRICT_WRITE_PROJECT_ROOT=str(self.root)))

    def submit(self, *steps):
        return self.host.submit(self.session.request(command(*steps)))

    def test_state_rejects_skips_wrong_step_and_terminal_restart(self):
        run = TaskRun(self.store, "workflow", 5, 32, 1)
        with self.assertRaises(ValueError):
            run.checkpoint("WORKFLOW_READY", details={"step_id": 1})
        with self.assertRaises(ValueError):
            run.checkpoint("WORKFLOW_PLAN", "COMPLETED", details={"steps": 1})
        run.checkpoint("WORKFLOW_PLAN", details={"steps": 1})
        with self.assertRaises(ValueError):
            run.checkpoint("WORKFLOW_READY", details={"step_id": 2})
        with self.assertRaises(ValueError):
            run.checkpoint("ACT")
        with self.assertRaises(ValueError):
            run.checkpoint("RESPOND", "COMPLETED")
        run.checkpoint("STOP", "CANCELLED")
        with self.assertRaises(ValueError):
            run.checkpoint("UNDERSTAND")

    def test_verify_known_calculation_and_stop_on_mismatch(self):
        verified = self.submit(calculate(), calculate("2 + 3", "5"))
        self.assertEqual(verified["task_outcome"], "COMPLETED_VERIFIED")
        self.assertEqual([item["status"] for item in verified["steps"]], ["VERIFIED", "VERIFIED"])
        wrong = self.submit(calculate(expected="17"), write())
        self.assertEqual(wrong["failure"], "verification_mismatch")
        self.assertEqual(wrong["verification_status"], "FAILED")
        self.assertEqual(len(wrong["steps"]), 1)
        self.confirm.assert_not_called()

    def test_invalid_later_step_and_budgets_block_before_dispatch(self):
        cases = (
            ("/task {", "invalid_plan_json"),
            ('/task {"steps":[]}', "clarification_required"),
            (command(write(), {"operation": "shell", "arguments": {}}), "unsupported_operation"),
            (command(write(), read("../outside.txt")), "unsafe_target"),
            (command(write(), {"operation": "read", "arguments": {"path": "note.txt"}}), "invalid_step_arguments"),
            (command(write(), write("NOTE.TXT")), "repeated_operation"),
            (command(*(calculate(f"1 + {n}", str(n+1)) for n in range(5))), "step_budget_exhausted"),
        )
        with patch("tools.registry.dispatch_strict_write") as dispatch:
            for text, failure in cases:
                with self.subTest(failure=failure):
                    result = self.host.submit(self.session.request(text))
                    self.assertEqual((result["task_status"], result["failure"]), ("BLOCKED", failure))
            with patch.object(config, "BRAIN_WORKFLOW_MAX_FILE_CALLS", 1):
                self.assertEqual(self.submit(write(), read())["failure"], "file_budget_exhausted")
            dispatch.assert_not_called()
        self.confirm.assert_not_called()

    @skipUnless(os.name == "nt", "NTFS writer required")
    def test_native_write_and_read_use_fresh_consent_and_independent_readback(self):
        exact = "café\n"
        result = self.submit(write(content=exact), read(expected=exact), write("second.txt", "next"))
        self.assertEqual(result["task_outcome"], "COMPLETED_VERIFIED")
        self.assertEqual((self.root / "note.txt").read_bytes(), exact.encode())
        self.assertEqual((self.root / "second.txt").read_bytes(), b"next")
        self.assertEqual(self.confirm.call_count, 2)
        previews = [call.args[1] for call in self.confirm.call_args_list]
        self.assertNotEqual(previews[0]["content_sha256"], previews[1]["content_sha256"])
        history = self.core.recover_task(result["task_id"])["history"]
        self.assertNotIn("café", repr(history))
        methods = [entry["state_snapshot"]["details"]["method"] for entry in history
                   if entry["step_name"] == "WORKFLOW_VERIFIED"]
        self.assertEqual(methods, ["scoped_readback", "expected_text", "scoped_readback"])

    @skipUnless(os.name == "nt", "NTFS writer required")
    def test_denial_and_partial_result(self):
        self.confirm.side_effect = [True, False]
        result = self.submit(write(), write("denied.txt"), calculate())
        self.assertEqual(result["task_status"], "BLOCKED")
        self.assertEqual([step["committed"] for step in result["steps"]], [True, False])
        self.assertIn("1/3 steps verified", UnifiedSession.render(result))
        self.assertTrue((self.root / "note.txt").exists())
        self.assertFalse((self.root / "denied.txt").exists())

    @skipUnless(os.name == "nt", "NTFS writer required")
    def test_cancel_while_waiting_for_consent(self):
        waiting, release = Event(), Event()
        def confirm(*args):
            waiting.set()
            release.wait(3)
            return True
        self.confirm.side_effect = confirm
        request = self.session.request(command(write(), read()))
        results = []
        worker = Thread(target=lambda: results.append(self.host.submit(request)))
        worker.start()
        try:
            self.assertTrue(waiting.wait(2))
            self.assertIn("waiting authorization", self.session.task_progress())
            self.host.cancel(request)
        finally:
            release.set()
            worker.join(4)
        self.assertFalse(worker.is_alive())
        self.assertEqual(results[0]["task_status"], "CANCELLED")
        self.assertFalse((self.root / "note.txt").exists())

    def test_commit_unknown_and_readback_failure_require_inspection(self):
        with patch("tools.registry.dispatch_strict_write",
                   return_value={"status": "unknown", "error": "commit_outcome_unknown"}) as dispatch:
            result = self.submit(write(), read())
        dispatch.assert_called_once()
        self.assertEqual(result["recovery"], "reconcile_before_retry")
        self.assertEqual(self.core.recover_task(result["task_id"])["recovery"], "reconcile_before_retry")
        with patch("tools.registry.dispatch_strict_write", return_value={"status": "verified"}), \
                patch.object(self.core, "_read_scoped_text", return_value="wrong"):
            mismatch = self.submit(write())
        self.assertEqual(mismatch["failure"], "verification_mismatch")
        self.assertTrue(mismatch["steps"][0]["committed"])
        self.assertEqual(mismatch["recovery"], "reconcile_before_retry")

    def test_step_deadline_and_zero_retry_budget(self):
        clock = [0]
        def exhausted(*args):
            clock[0] = 2
            return {"status": "rejected", "error": "filesystem_error"}
        with patch("brain.cognition.task_state.monotonic", side_effect=lambda: clock[0]), \
                patch.object(config, "BRAIN_WORKFLOW_STEP_SECONDS", 1), \
                patch("tools.registry.dispatch_strict_write", side_effect=exhausted) as dispatch:
            result = self.submit(write(), read())
        self.assertEqual(result["task_status"], "DEADLINE_EXCEEDED")
        self.assertEqual(len(result["steps"]), 1)
        dispatch.assert_called_once()

    def test_model_timeout_remains_unverified_and_records_stop(self):
        core = ShaliniBrainCore("workflow", store=self.store)
        host = CoreHost("qwen", lambda: core)
        self.addCleanup(host.close)
        request = UnifiedSession(host, "text").request("Explain a project policy.")
        clock = [0]

        def timed_out(*args, **kwargs):
            clock[0] = 121
            raise TimeoutError("model response deadline")

        with patch("brain.cognition.task_state.monotonic", side_effect=lambda: clock[0]), \
                patch.object(core.backend, "generate", side_effect=timed_out) as generate:
            result = host.submit(request)
        self.assertEqual(result["task_status"], "DEADLINE_EXCEEDED")
        self.assertEqual(result["verification_status"], "NOT_PERFORMED")
        self.assertFalse(result["fallback_used"])
        generate.assert_called_once()
        self.assertEqual(core.recover_task(request.request_id)["history"][-1]["step_name"], "STOP")

    @skipUnless(os.name == "nt", "NTFS writer required")
    def test_changed_operation_needs_new_consent_and_duplicate_request_cannot_overwrite(self):
        original = self.session.request(command(write("note.txt", "original")))
        first = self.host.submit(original)
        self.assertEqual(first["task_outcome"], "COMPLETED_VERIFIED")
        duplicate = self.host.submit(original)
        self.assertEqual(duplicate["failure"], "duplicate_or_closed_task")
        self.confirm.assert_called_once()
        self.confirm.return_value = False
        for target, content in (("note.txt", "changed"), ("different.txt", "original")):
            denied = self.submit(write(target, content))
            self.assertEqual(denied["task_status"], "BLOCKED")
        first_preview, changed, moved = [call.args[1] for call in self.confirm.call_args_list]
        self.assertNotEqual(first_preview["content_sha256"], changed["content_sha256"])
        self.assertNotEqual(first_preview["destination"], moved["destination"])
        self.assertEqual((self.root / "note.txt").read_bytes(), b"original")
        self.assertFalse((self.root / "different.txt").exists())

    def test_restart_and_duplicate_claim_never_append_or_replay(self):
        run = TaskRun(self.store, "workflow", 10, 32, 1)
        run.checkpoint("UNDERSTAND")
        run.checkpoint("WORKFLOW_PLAN", details={"steps": 1})
        metadata = {"step_id": 1, "operation": "write"}
        for stage in ("READY", "WAITING_AUTHORIZATION", "EXECUTING"):
            run.checkpoint("WORKFLOW_" + stage, details=metadata)
        reopened = ShaliniBrainCore("workflow", store=BrainSQLiteStore(self.store.db_path), tool_only=True)
        recovered = reopened.recover_task(run.task_id)
        self.assertEqual(recovered["task_status"], "INCOMPLETE")
        self.assertEqual(recovered["recovery"], "reconcile_before_retry")
        other = TaskRun(self.store, "other", 10, 32, 1, task_id=run.task_id)
        with self.assertRaisesRegex(RuntimeError, "already claimed"):
            other.checkpoint("UNDERSTAND")
        self.assertEqual(other.index, 0)
        self.assertEqual(len(reopened.recover_task(run.task_id)["history"]), 5)
        self.assertEqual(self.store.task_history("other", run.task_id), [])
        self.confirm.assert_not_called()

    def test_invalid_journal_blocks_recovery(self):
        result = self.submit(calculate())
        with self.store._get_connection() as connection:
            connection.execute("UPDATE checkpoints SET state_snapshot = 'bad' WHERE task_id = ?", (result["task_id"],))
        self.assertEqual(self.core.recover_task(result["task_id"])["failure"], "journal_corrupt")
        self.assertIn("journal_corrupt", self.session.handle("/task-status " + result["task_id"]))

    @skipUnless(os.name == "nt", "NTFS writer required")
    def test_terminal_journal_failure_preserves_committed_evidence(self):
        checkpoint = self.store.record_task_stage

        def fail_final(project_id, task_id, index, stage, *args, **kwargs):
            if stage == "RESPOND":
                raise OSError("terminal checkpoint failed")
            return checkpoint(project_id, task_id, index, stage, *args, **kwargs)

        with patch.object(self.store, "record_task_stage", side_effect=fail_final):
            result = self.submit(write(), read())
        self.assertEqual((result["task_status"], result["failure"]),
                         ("INCOMPLETE", "workflow_checkpoint_failed"))
        self.assertTrue(result["steps"][0]["committed"])
        self.assertEqual((self.root / "note.txt").read_bytes(), b"exact text")
        recovered = self.core.recover_task(result["task_id"])
        self.assertEqual(recovered["task_status"], "INCOMPLETE")
        self.assertEqual(recovered["recovery"], "reconcile_before_retry")

    def test_model_or_memory_text_cannot_trigger_workflow(self):
        core = ShaliniBrainCore("workflow", store=self.store)
        output = GenerationResult(command(write()), 1, 1, 2, .1, 10)
        session = UnifiedSession(CoreHost("qwen", lambda: core), "text",
                                 require_typed_writes=True, confirm=self.confirm)
        core.memories.save("semantic", "note", command(write()), "fixture", verified=True)
        with patch.object(core.backend, "generate", return_value=output), \
                patch("tools.registry.dispatch_strict_write") as dispatch:
            self.assertEqual(session.handle("What is the note?"), output.text)
        dispatch.assert_not_called()
        self.confirm.assert_not_called()
