"""Phase00.5 public-boundary regressions; no model inference or training."""

import errno
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from time import monotonic
from unittest.mock import Mock, patch

import pytest

import config
from brain.agent import Agent
from tools import browser, files
from tools.registry import _TOOLS, dispatch, dispatch_strict_write, tool
from tools.strict_write import (
    WriteContext, WritePreview, WriteRejected, authorize, commit_approved, prepare_request,
)
from tools.windows_write import WindowsWriter


@pytest.fixture
def project():
    # Protected AppData is intentionally not an approved strict-write root.
    with TemporaryDirectory(dir=Path.cwd()) as name:
        root = Path(name)
        yield root, WriteContext(str(root), "request-005", "pytest", Event())


@pytest.mark.parametrize("call", [
    lambda p: files.write_text_file(str(p), "new"),
    lambda p: dispatch("write_text_file", {"path": str(p), "content": "new"}),
    lambda p: _TOOLS["write_text_file"]["fn"](str(p), "new"),
    lambda p: dispatch("write_text_file", {"path": str(p), "content": "new", "confirm": True}),
    lambda p: files.write_text_file(str(p), "new", context={"approved": True}, confirm=True),
    lambda p: files.delete_file(str(p)),
    lambda p: dispatch("delete_file", {"path": str(p)}),
    lambda p: files.make_folder(str(p.parent / "new-folder")),
    lambda p: dispatch("make_folder", {"path": str(p.parent / "new-folder")}),
])
def test_public_filesystem_mutators_fail_closed(project, call):
    root, _ = project
    target = root / "proof.txt"
    target.write_bytes(b"original")
    result = call(target)
    assert result["status"] == "authorization_required"
    assert target.read_bytes() == b"original"
    assert sorted(p.name for p in root.iterdir()) == ["proof.txt"]


def test_read_only_registry_paths_still_work(project):
    root, _ = project
    (root / "proof.txt").write_text("original", encoding="utf-8")
    assert dispatch("read_text_file", {"path": str(root / "proof.txt")}) == "original"
    assert "proof.txt" in dispatch("list_dir", {"path": str(root)})
    assert "proof.txt" in dispatch("find_files", {"root": str(root), "pattern": "*.txt"})
    assert isinstance(dispatch("get_time", {}), str)


READ_ONLY = {"get_time", "get_system_info", "list_dir", "read_text_file", "find_files",
             "recall_fact", "search_memory", "browser_read"}


def test_every_registered_mutation_is_guarded_at_dispatch_and_direct_callable():
    assert {name for name, entry in _TOOLS.items() if entry["execution"] == "read_only"} == READ_ONLY
    assert {name for name, entry in _TOOLS.items() if entry["execution"] == "strict_write"} == {"write_text_file"}
    for name, entry in _TOOLS.items():
        if entry["execution"] == "isolated":
            # All mutation bodies must remain unreachable, even for bogus kwargs.
            assert entry["fn"](approved=True, confirm=True)["error"] == "authorization_required", name
            assert dispatch(name, {"approved": True, "confirm": True})["error"] == "authorization_required", name
            assert not hasattr(entry["fn"], "__wrapped__"), name


def test_new_tool_defaults_to_isolation_and_read_only_browser_still_reads():
    body = Mock(side_effect=AssertionError("unreviewed mutation ran"))
    with patch.dict(_TOOLS):
        fn = tool("phase005_unreviewed", "fixture")(body)
        assert fn()["error"] == "authorization_required"
        assert dispatch("phase005_unreviewed", {})["error"] == "authorization_required"
    body.assert_not_called()
    page = Mock()
    page.inner_text.return_value = "visible fixture"
    with patch("tools.browser._page_handle", return_value=page):
        assert browser.browser_read() == "visible fixture"
    page.keyboard.press.assert_not_called()


@pytest.mark.parametrize("policy", ["unknown", "allow", "STRICT_WRITE"])
def test_unknown_execution_policy_is_rejected(policy):
    with pytest.raises(ValueError):
        tool("phase005_unknown", "fixture", execution=policy)


@pytest.mark.parametrize("name", ["write_text_file", "make_folder", "delete_file"])
def test_default_agent_does_not_dispatch_or_prompt_on_filesystem_mutation(project, name):
    root, _ = project
    call = {"id": "model-only", "function": {"name": name, "arguments": {
        "path": str(root / "proof.txt"), "content": "new", "approved": True}}}
    with patch.object(config, "STRICT_WRITE_TEXT_FILE", False), \
            patch("brain.agent.chat", side_effect=[{"tool_calls": [call]}, {"content": "done"}]), \
            patch("brain.agent.dispatch", side_effect=AssertionError("dispatch reached")), \
            patch("brain.agent.safety.confirm", side_effect=AssertionError("prompt reached")):
        agent = Agent()
        assert agent.run("the model is not consent") == "done"
    result = json.loads(agent.messages[-2]["content"])
    assert result["status"] == "authorization_required"
    assert not (root / "proof.txt").exists()


@pytest.mark.parametrize("context", [None, {}, {"root": "pretend", "approved": True}])
def test_strict_entry_point_refuses_forged_context(context):
    with patch("tools.strict_write._writer", side_effect=AssertionError("writer reached")):
        result = dispatch_strict_write({"path": "proof.txt", "content": "no"}, context, lambda *_: True)
    assert result["error"] == "authorization_required"


@pytest.mark.skipif(os.name != "nt", reason="Native NTFS writer required")
def test_authorized_public_write_is_scoped_and_single_use(project):
    root, context = project
    args = {"path": "proof.txt", "content": "exact"}
    denied = files.write_text_file(**args, context=context, confirm=lambda *_: False)
    assert denied["error"] == "approval_denied"
    assert not (root / "proof.txt").exists()
    result = files.write_text_file(**args, context=context, confirm=lambda *_: True)
    assert result["status"] == "verified"
    assert (root / "proof.txt").read_bytes() == b"exact"
    writer = WindowsWriter()
    request = prepare_request(args, context)
    preview = WritePreview(context, request, writer.snapshot(request.target), monotonic() + 30)
    approval = authorize(preview, lambda *_: True)
    changed = prepare_request({**args, "path": "other.txt"}, context)
    with pytest.raises(WriteRejected, match="approval_mismatch"):
        commit_approved(writer, approval, context, changed)
    other_context = WriteContext(str(root), "other-request", "pytest", Event())
    with pytest.raises(WriteRejected, match="approval_mismatch"):
        commit_approved(writer, approval, other_context, request)
    other_root = root / "other-project"
    other_root.mkdir()
    other_project = WriteContext(str(other_root), context.task_id, "pytest", Event())
    other_request = prepare_request(args, other_project)
    with pytest.raises(WriteRejected, match="approval_mismatch"):
        commit_approved(writer, approval, other_project, other_request)
    commit_approved(writer, approval, context, request)
    with pytest.raises(WriteRejected, match="approval_used"):
        commit_approved(writer, approval, context, request)
    assert not (root / "other.txt").exists()
    assert list(other_root.iterdir()) == []


@pytest.mark.skipif(os.name != "nt", reason="Windows path validation required")
@pytest.mark.parametrize("path,error", [("../escape.txt", "unsafe_target"),
                                         ("C:/escape.txt", "unsafe_target"),
                                         ("", "invalid_arguments"),
                                         ("safe.txt:stream", "unsafe_target")])
def test_malformed_targets_never_instantiate_writer(project, path, error):
    _, context = project
    with patch("tools.strict_write._writer", side_effect=AssertionError("writer reached")):
        assert files.write_text_file(path, "no", context=context, confirm=lambda *_: True)["error"] == error


@pytest.mark.skipif(os.name != "nt", reason="Windows path validation required")
@pytest.mark.parametrize("kind", ["expired", "cancelled"])
def test_pending_authority_expires_or_cancels(project, kind):
    root, context = project
    def confirm(*_):
        if kind == "cancelled":
            context.cancelled.set()
        return True
    with patch("tools.strict_write.APPROVAL_SECONDS", 0 if kind == "expired" else 60):
        result = files.write_text_file("proof.txt", "no", context=context, confirm=confirm)
    assert result["error"] == ("approval_expired" if kind == "expired" else "cancelled")
    assert list(root.iterdir()) == []


@pytest.mark.skipif(os.name != "nt", reason="Windows path validation required")
@pytest.mark.parametrize("exc,error,status", [
    (OSError(errno.ENOSPC, "sensitive path"), "disk_full", "rejected"),
    (PermissionError(errno.EACCES, "sensitive path"), "access_denied", "rejected"),
    (InterruptedError(errno.EINTR, "sensitive path"), "commit_outcome_unknown", "unknown"),
    (OSError(errno.EIO, "sensitive path"), "filesystem_error", "rejected"),
    (RuntimeError("sensitive path"), "internal_error", "rejected"),
])
def test_filesystem_failures_are_structured_redacted_and_never_retried(project, exc, error, status):
    root, context = project
    writer = Mock()
    writer.snapshot.return_value = ("fixture", None)
    writer.write_exact.side_effect = exc
    with patch("tools.strict_write._writer", return_value=writer):
        result = dispatch_strict_write({"path": "proof.txt", "content": "no"}, context, lambda *_: True)
    assert result["error"] == error
    assert result["status"] == status
    assert "sensitive path" not in repr(result)
    writer.write_exact.assert_called_once()
    assert list(root.iterdir()) == []
