"""Exercise real model handoff, crash cleanup and terminal recovery with local models."""

import argparse
import json
import os
import runpy
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic
from unittest.mock import patch


def child(args):
    import config
    from brain.core import ShaliniBrainCore
    from brain.knowledge.sqlite_store import BrainSQLiteStore

    store = BrainSQLiteStore(str(Path(args.directory) / f"{args.mode}.db"))
    if args.mode == "owner":
        core = ShaliniBrainCore("owner", model_path=args.gguf, llama_server=args.llama_server,
                                profile_name=args.profile, store=store)
        try:
            health = core.backend.health()
            if not health.get("pid"):
                raise RuntimeError(core.status()["inference"])
            print(json.dumps({"pid": health["pid"], "backend": health["backend_type"]}), flush=True)
            input()
        finally:
            core.close()
        return

    if args.mode == "terminal":
        import socket

        def audit(event, arguments):
            if event in {"socket.connect", "socket.getaddrinfo", "socket.sendto", "subprocess.Popen"}:
                raise PermissionError("Phase 07 offline terminal test.")
            if event == "open" and isinstance(arguments[0], (str, bytes)):
                name = os.fsdecode(arguments[0]).lower()
                if name.endswith(".gguf") or "llama-server" in name or "llama_cpp" in name:
                    raise PermissionError("No reference backend files in the offline terminal test.")

        sys.addaudithook(audit)
        try:
            socket.create_connection(("127.0.0.1", 9))
        except PermissionError:
            print("OFFLINE_CONTROL_DENIED")
        else:
            raise AssertionError("Outbound network guard did not run.")
        config.BRAIN_CORE_ENABLED = True
        config.BRAIN_CORE_BACKEND = "t1"
        config.BRAIN_CORE_T1_CHECKPOINT = args.t1
        os.environ["SHALINI_GGUF_MODEL"] = str(Path(args.directory) / "absent.gguf")
        os.environ["SHALINI_LLAMA_SERVER"] = str(Path(args.directory) / "absent.exe")
        BrainSQLiteStore.__init__.__defaults__ = (store.db_path,)
        runpy.run_module("main", run_name="__main__")
        return

    from brain.application import CoreHost, UnifiedSession
    from brain.resources.monitor import ResourceMonitor

    config.BRAIN_CORE_ENABLED = True
    config.BRAIN_CORE_BACKEND = "t1"
    config.BRAIN_CORE_T1_CHECKPOINT = args.t1
    BrainSQLiteStore.__init__.__defaults__ = (store.db_path,)
    host = CoreHost()
    ui = UnifiedSession(host, "text")
    try:
        if args.mode == "blocked":
            result = host.submit(ui.request("Continue the sequence abcd."))
            assert result["failure"] == "ModelBusyError", result
            print(json.dumps({"contender": result["failure"]}))
        elif args.mode == "auto":
            config.BRAIN_CORE_T1_CHECKPOINT = str(Path(args.directory) / "missing")
            os.environ["SHALINI_GGUF_MODEL"] = args.gguf
            os.environ["SHALINI_LLAMA_SERVER"] = args.llama_server
            host.mode = "auto"
            result = host.submit(ui.request("Reply with the word amber."))
            assert result["actual_backend"] == "llama_server" and result["fallback_used"], result
            journal = store.task_history(host.project_id, result["task_id"])
            assert journal[-1]["state_snapshot"]["details"]["inference"]["fallback_used"]
            print(json.dumps({"auto_backend": result["actual_backend"], "fallback_reason": result["fallback_reason"]}))
        else:
            with patch.object(ResourceMonitor, "snapshot", return_value={
                "available": True, "process_ram_mb": 90, "system_available_ram_mb": 430,
            }):
                refusal = host.submit(ui.request("Continue the sequence abcd."))
            assert refusal["failure"] == "BudgetExceededError", refusal
            result = host.submit(ui.request("Continue the sequence abcd."))
            assert result["actual_backend"] == "shalini_t1" and result["generation_status"] == "generated", result
            print(json.dumps({"low_memory": refusal["failure"], "backend_after_retry": result["actual_backend"],
                              "output_tokens": result["completion_tokens"]}))
    finally:
        host.close()


def main(args):
    import psutil

    with TemporaryDirectory() as folder:
        cmd = [sys.executable, "-X", "utf8", "-m", __spec__.name, "--t1", args.t1,
               "--gguf", args.gguf, "--llama-server", args.llama_server, "--directory", folder,
               "--profile", args.profile]
        # A file rather than a blocking stdout read gives owner startup a hard deadline.
        owner_log = Path(folder) / "owner.json"
        with owner_log.open("w", encoding="utf-8") as log, subprocess.Popen(
            [*cmd, "--mode", "owner"], stdin=subprocess.PIPE, stdout=log, text=True
        ) as owner:
            try:
                from time import sleep

                deadline = monotonic() + 45
                while owner.poll() is None and not owner_log.stat().st_size and monotonic() < deadline:
                    sleep(.05)
                owner_info = json.loads(owner_log.read_text(encoding="utf-8"))
                native = psutil.Process(owner_info["pid"])
                blocked = subprocess.check_output([*cmd, "--mode", "blocked"], timeout=30, encoding="utf-8")
                started = monotonic()
            finally:
                if owner.poll() is None:
                    owner.kill()
                owner.wait(timeout=10)
        native.wait(timeout=6)
        cleanup = monotonic() - started
        recovered = subprocess.check_output([*cmd, "--mode", "recover"], timeout=120, encoding="utf-8")
        auto = subprocess.check_output([*cmd, "--mode", "auto"], timeout=45, encoding="utf-8")
        started = monotonic()
        terminal = subprocess.run([*cmd, "--mode", "terminal"], timeout=120, capture_output=True,
                                  encoding="utf-8", check=True,
                                  input=('6 * 7\nContinue the sequence abcd\n'
                                         '/task {"steps":[{"operation":"calculate","arguments":'
                                         '{"expression":"6 * 7","expected":"42"}}]}\nexit\n'))
        for required in ("OFFLINE_CONTROL_DENIED", "SHALINI: 42", "[Backend: SHALINI-T1]",
                         "1/1 steps verified", "Powering down"):
            assert required in terminal.stdout, terminal.stdout
        terminal_time = monotonic() - started
    args.output.write_text(json.dumps({"owner": owner_info, **json.loads(blocked), **json.loads(recovered),
                                       **json.loads(auto), "native_crash_cleanup_seconds": cleanup,
                                       "offline_terminal_seconds": terminal_time}, indent=2), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--t1", required=True)
    parser.add_argument("--gguf", required=True)
    parser.add_argument("--llama-server", required=True)
    parser.add_argument("--profile", default="LOW-END")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--directory")
    parser.add_argument("--mode", choices=("owner", "blocked", "recover", "auto", "terminal"))
    args = parser.parse_args()
    if args.mode:
        os.environ["SHALINI_PROFILE"] = args.profile
        child(args)
    else:
        if args.output is None:
            parser.error("--output is required")
        main(args)
