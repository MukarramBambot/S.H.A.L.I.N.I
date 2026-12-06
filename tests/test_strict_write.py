from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from threading import Event
from time import monotonic
import unittest
from unittest.mock import patch

import config
from brain.agent import Agent
from tools.strict_write import (
    MAX_BYTES, WriteContext, WritePreview, WriteRejected, audit_history, authorize,
    commit_approved, execute_strict_write, prepare_request,
)
from tools.windows_write import WindowsWriter


@unittest.skipUnless(os.name == "nt", "Requires native Windows NTFS transactions")
class StrictWriteTests(unittest.TestCase):
    def setUp(self):
        # Windows places the ordinary temp directory in a protected AppData tree.
        workspace = self.enterContext(TemporaryDirectory(dir=Path.cwd()))
        self.parent = Path(workspace)
        self.root = self.parent / "project"
        self.root.mkdir()
        self.outside = self.parent / "outside"
        self.outside.mkdir()
        self.cancel = Event()
        self.context = WriteContext(str(self.root), "test-task", "fixture", self.cancel)
        self.target = self.root / "report.txt"
        self.arguments = {"path": "report.txt", "content": "résumé\n"}
        self.enterContext(patch("tools.strict_write._AUDIT"))

    def execute(self, args=None, confirm=lambda *_: True, context=None):
        return execute_strict_write(
            self.arguments if args is None else args, context or self.context, confirm,
        )

    def run_agent(self, arguments, *, strict=True, root=True, yes=lambda *_: True):
        root = str(self.root) if root is True else root
        call = {"id": "call-1", "function": {"name": "write_text_file", "arguments": arguments}}
        model = [{"role": "assistant", "tool_calls": [call]}, {"role": "assistant", "content": "done"}]
        with patch.object(config, "STRICT_WRITE_TEXT_FILE", strict), \
                patch.object(config, "STRICT_WRITE_PROJECT_ROOT", root), \
                patch("brain.agent.chat", side_effect=model), patch("brain.agent.safety.confirm", side_effect=yes) as confirm:
            agent = Agent()
            self.assertEqual(agent.run("fixture", cancelled=self.cancel), "done")
            return agent.messages[-2]["content"], confirm

    def approval(self, *, expires=None, args=None):
        writer = WindowsWriter()
        request = prepare_request(self.arguments if args is None else args, self.context)
        preview = WritePreview(
            self.context, request, writer.snapshot(request.target),
            monotonic() + 30 if expires is None else expires,
        )
        return writer, request, authorize(preview, lambda *_: True)

    def assert_denied(self, category, args=None, **kwargs):
        result = self.execute(args, **kwargs)
        self.assertEqual(result["error"], category, result)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_agent_flag_off_denies_legacy_absolute_write(self):
        target = self.outside / "legacy.txt"
        result, confirm = self.run_agent({"path": str(target), "content": "compatibility"}, strict=False)
        self.assertEqual(json.loads(result)["error"], "authorization_required")
        self.assertFalse(target.exists())
        confirm.assert_not_called()

    def test_agent_create_and_redacted_approval(self):
        result, confirm = self.run_agent(json.dumps(self.arguments))
        self.assertEqual(json.loads(result)["operation"], "create")
        self.assertEqual(self.target.read_bytes(), self.arguments["content"].encode())
        preview = confirm.call_args.args[1]
        self.assertEqual(preview["content_sha256"], sha256(self.target.read_bytes()).hexdigest())
        self.assertNotIn("résumé", repr(preview))
        event = audit_history()[-1]
        self.assertEqual(event["execution"], "committed")
        self.assertNotIn(str(self.target), repr(event))

    def test_native_overwrite_and_truncate(self):
        self.target.write_bytes(b"old content goes here")
        result = self.execute()
        self.assertEqual(result["operation"], "overwrite")
        self.assertEqual(self.target.read_bytes(), self.arguments["content"].encode())

    def test_agent_overwrite_requires_approval_for_observed_bytes(self):
        self.target.write_bytes(b"before")
        denied, _ = self.run_agent(self.arguments, yes=lambda *_: False)
        self.assertEqual(json.loads(denied)["error"], "approval_denied")
        self.assertEqual(self.target.read_bytes(), b"before")
        approved, confirm = self.run_agent(self.arguments)
        self.assertEqual(json.loads(approved)["operation"], "overwrite")
        self.assertEqual(confirm.call_args.args[1]["previous_sha256"], sha256(b"before").hexdigest())
        self.assertEqual(self.target.read_bytes(), self.arguments["content"].encode())

    def test_configured_system_root_is_denied_before_filesystem_access(self):
        with patch.dict(os.environ, {"SystemRoot": str(self.root)}), \
                patch("tools.strict_write._writer", side_effect=AssertionError("unsafe writer reached")):
            self.assert_denied("unsafe_target")

    def test_agent_missing_root_and_no_fallback(self):
        result, confirm = self.run_agent({"path": str(self.target), "content": "no"}, root=None)
        self.assertEqual(json.loads(result)["error"], "missing_project_root")
        self.assertFalse(self.target.exists())
        confirm.assert_not_called()

    def test_no_approval_or_truthy_string(self):
        for confirm in (None, lambda *_: False, lambda *_: "yes"):
            with self.subTest(confirm=confirm):
                self.assert_denied("approval_denied", confirm=confirm)

    def test_expiry_during_prompt(self):
        with patch("tools.strict_write.APPROVAL_SECONDS", 0):
            self.assert_denied("approval_expired")

    def test_token_expiry_after_approval(self):
        writer, request, token = self.approval()
        with patch("tools.strict_write.monotonic", return_value=monotonic() + 60):
            with self.assertRaisesRegex(WriteRejected, "approval_expired"):
                commit_approved(writer, token, self.context, request)
        self.assertFalse(self.target.exists())

    def test_token_single_use(self):
        writer, request, token = self.approval()
        commit_approved(writer, token, self.context, request)
        with self.assertRaisesRegex(WriteRejected, "approval_used"):
            commit_approved(writer, token, self.context, request)

    def test_token_tied_to_target_content_root_and_task(self):
        writer, request, token = self.approval()
        for args, context in (
            ({**self.arguments, "path": "wrong.txt"}, self.context),
            ({**self.arguments, "content": "different"}, self.context),
            (self.arguments, WriteContext(str(self.outside), "test-task", "fixture", self.cancel)),
            (self.arguments, WriteContext(str(self.root), "another-task", "fixture", self.cancel)),
        ):
            with self.subTest(args=args, context=context), self.assertRaisesRegex(WriteRejected, "approval_mismatch"):
                commit_approved(writer, token, context, prepare_request(args, context))
        self.assertEqual(list(self.root.iterdir()), [])
        self.assertEqual(list(self.outside.iterdir()), [])

    def test_trusted_scope_change_during_agent_approval(self):
        def change_root(*_):
            config.STRICT_WRITE_PROJECT_ROOT = str(self.outside)
            config.STRICT_WRITE_TEXT_FILE = False
            return True

        result, _ = self.run_agent(self.arguments, yes=change_root)
        self.assertEqual(json.loads(result)["error"], "scope_changed")
        self.assertFalse(self.target.exists())

    def test_replaced_root_at_same_path_is_rejected(self):
        old_root = self.parent / "previous-project"

        def replace(*_):
            self.root.rename(old_root)
            self.root.mkdir()
            return True

        self.assert_denied("stale_target", confirm=replace)
        self.assertEqual(list(old_root.iterdir()), [])

    def test_create_collision_after_approval(self):
        def create(*_):
            self.target.write_bytes(b"other")
            return True

        self.assertEqual(self.execute(confirm=create)["error"], "stale_target")
        self.assertEqual(self.target.read_bytes(), b"other")

    def test_modified_target_after_approval(self):
        self.target.write_bytes(b"first")

        def modify(*_):
            self.target.write_bytes(b"other")
            return True

        self.assertEqual(self.execute(confirm=modify)["error"], "stale_target")
        self.assertEqual(self.target.read_bytes(), b"other")

    def test_replaced_target_even_if_contents_match(self):
        self.target.write_bytes(b"old")
        alternate = self.root / "replacement.txt"
        alternate.write_bytes(b"old")

        def replace(*_):
            alternate.replace(self.target)
            return True

        self.assertEqual(self.execute(confirm=replace)["error"], "stale_target")
        self.assertEqual(self.target.read_bytes(), b"old")

    def test_malformed_nonobject_missing_and_extra_arguments(self):
        for raw in (
            "{broken", "[]", "null", '"value"', {"path": "report.txt"},
            {**self.arguments, "approval": True}, {**self.arguments, "root": str(self.outside)},
            {**self.arguments, "content": 7}, {**self.arguments, "path": 7},
            '{"path":"first.txt","path":"second.txt","content":"sample"}',
            {**self.arguments, "content": "\ud800"},
        ):
            with self.subTest(raw=raw):
                self.assert_denied("invalid_arguments", raw)

    def test_malformed_model_call_never_reaches_legacy_dispatch(self):
        result, confirm = self.run_agent("{broken")
        self.assertEqual(json.loads(result)["error"], "invalid_arguments")
        confirm.assert_not_called()
        self.assertFalse(self.target.exists())

    def test_oversize_bytes_and_encoded_input(self):
        for raw in (
            {**self.arguments, "content": "é" * (MAX_BYTES // 2 + 1)},
            " " * (MAX_BYTES * 6 + 1025),
        ):
            self.assert_denied("payload_too_large", raw)

    def test_escape_and_disallowed_windows_forms(self):
        for path in (
            "../outside/report.txt", str(self.outside / "report.txt"), "C:drive.txt",
            r"\\server\share\file.txt", r"\\?\C:\file.txt", "report.txt:stream",
            r"sub\..\report.txt", "CON.txt", "NUL .txt", "file.txt.", "file.txt ",
            "config.py", "keys.json", ".git/config", "sample.pem", "tricky\x00.txt",
            "COM¹.txt", "%TEMP%/report.txt",
        ):
            with self.subTest(path=path):
                self.assert_denied("unsafe_target", {**self.arguments, "path": path})
        self.assertEqual(list(self.outside.iterdir()), [])

    def test_hardlink_denied(self):
        external = self.outside / "external.txt"
        external.write_bytes(b"intact")
        os.link(external, self.target)
        self.assertEqual(self.execute()["error"], "unsafe_target")
        self.assertEqual(external.read_bytes(), b"intact")

    def test_symbolic_link_denied(self):
        try:
            (self.root / "link").symlink_to(self.outside, target_is_directory=True)
        except OSError as exc:
            self.skipTest(f"Windows symlink creation unavailable: {exc.winerror}")
        self.assertEqual(self.execute({**self.arguments, "path": "link/report.txt"})["error"], "unsafe_target")
        self.assertEqual(list(self.outside.iterdir()), [])

    def test_native_junction_denied(self):
        link = self.root / "junction"
        result = subprocess.run(
            ["cmd.exe", "/d", "/c", "mklink", "/J", str(link), str(self.outside)],
            capture_output=True, timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        try:
            self.assertEqual(self.execute({**self.arguments, "path": "junction/report.txt"})["error"], "unsafe_target")
            self.assertEqual(list(self.outside.iterdir()), [])
        finally:
            link.rmdir()

    def test_cancel_before_approval(self):
        self.cancel.set()
        self.assert_denied("cancelled", confirm=lambda *_: self.fail("approval called"))

    def test_cancel_in_prompt(self):
        def cancel(*_):
            self.cancel.set()
            return True

        self.assert_denied("cancelled", confirm=cancel)

    def test_cancel_after_staging_rolls_back(self):
        self.target.write_bytes(b"old")
        writer = WindowsWriter()
        write = writer.write_exact

        def cancel_at_commit(target, payload, observed, timeout_ms, before_commit):
            checks = 0

            def stop():
                nonlocal checks
                checks += 1
                if checks == 3:
                    self.cancel.set()
                before_commit()
            return write(target, payload, observed, timeout_ms, stop)

        with patch.object(writer, "write_exact", side_effect=cancel_at_commit), \
                patch("tools.strict_write._writer", return_value=writer):
            self.assertEqual(self.execute()["status"], "cancelled")
        self.assertEqual(self.target.read_bytes(), b"old")
        self.assertEqual(list(self.root.iterdir()), [self.target])

    def test_native_timeout_rolls_back_without_late_write(self):
        writer = WindowsWriter()
        write = writer.write_exact

        def expire(target, payload, observed, timeout_ms, before_commit):
            import time
            checks = 0

            def wait():
                nonlocal checks
                checks += 1
                if checks == 3:
                    time.sleep(0.15)
                before_commit()
            return write(target, payload, observed, 20, wait)

        with patch.object(writer, "write_exact", side_effect=expire), \
                patch("tools.strict_write._writer", return_value=writer):
            # A failed commit acknowledgement is conservatively unknown even
            # when this fixture independently confirms no bytes were published.
            self.assert_denied("commit_outcome_unknown")
        self.assertFalse(self.target.exists())

    def test_failed_write_cleans_transaction(self):
        writer = WindowsWriter()
        with patch.object(writer, "truncate", return_value=0), \
                patch("tools.strict_write._writer", return_value=writer):
            self.assert_denied("filesystem_error")

    def test_two_threads_can_consume_approval_only_once(self):
        writer, request, token = self.approval()

        def consume():
            try:
                commit_approved(writer, token, self.context, request)
                return "committed"
            except WriteRejected as exc:
                return exc.category

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(list(pool.map(lambda _: consume(), range(2))), ["committed", "approval_used"])

    def test_concurrent_external_mutations_conflict_while_staged(self):
        self.target.write_bytes(b"old")
        alternate = self.root / "alternate.txt"
        alternate.write_bytes(b"new external")
        writer, request, token = self.approval()
        write = writer.write_exact

        def contend():
            for mutation in (
                lambda: self.target.write_bytes(b"external"),
                lambda: alternate.replace(self.target),
                lambda: self.root.rename(self.parent / "moved"),
            ):
                with self.assertRaises(OSError):
                    mutation()

        def attempt(target, payload, observed, timeout_ms, before_commit):
            checks = 0

            def race():
                nonlocal checks
                checks += 1
                if checks == 3:
                    with ThreadPoolExecutor(max_workers=1) as pool:
                        pool.submit(contend).result(timeout=2)
                before_commit()
            return write(target, payload, observed, timeout_ms, race)

        with patch.object(writer, "write_exact", side_effect=attempt):
            commit_approved(writer, token, self.context, request)
        self.assertEqual(self.target.read_bytes(), request.payload)

    def test_missing_parent_or_inaccessible_destination_refused(self):
        self.assert_denied("filesystem_error", {**self.arguments, "path": "missing/report.txt"})
        self.target.mkdir()
        self.assertEqual(self.execute()["error"], "access_denied")
        self.assertTrue(self.target.is_dir())

    def test_unsupported_adapter_never_calls_legacy(self):
        with patch("tools.strict_write._writer", side_effect=WriteRejected("unsupported_filesystem")), \
                patch("brain.agent.dispatch", side_effect=AssertionError("legacy writer reached")):
            result, confirm = self.run_agent(self.arguments)
        self.assertEqual(json.loads(result)["error"], "unsupported_filesystem")
        confirm.assert_not_called()
        self.assertFalse(self.target.exists())
