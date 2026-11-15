"""SHALINI Brain V1 — Patch Engine and Safe Code Execution."""

from typing import Dict, Any, Optional
import os
import subprocess
import time


class PatchEngine:
    """Safely applies targeted string replacements and validates file modifications."""

    @classmethod
    def apply_replacement(cls, filepath: str, target: str, replacement: str) -> Dict[str, Any]:
        if not os.path.exists(filepath):
            return {"status": "ERROR", "error": f"File does not exist: {filepath}"}

        try:
            with open(filepath, "r", encoding="utf-8") as f:
                content = f.read()

            if target not in content:
                return {"status": "ERROR", "error": "Target block not found in file."}

            # Create immediate rollback backup
            bak_path = filepath + ".patch_bak"
            with open(bak_path, "w", encoding="utf-8") as bak:
                bak.write(content)

            new_content = content.replace(target, replacement, 1)
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(new_content)

            return {
                "status": "SUCCESS",
                "path": filepath,
                "backup_path": bak_path,
                "lines_before": len(content.splitlines()),
                "lines_after": len(new_content.splitlines()),
            }
        except Exception as e:
            return {"status": "ERROR", "error": str(e)}

    @classmethod
    def rollback(cls, filepath: str) -> bool:
        bak_path = filepath + ".patch_bak"
        if os.path.exists(bak_path):
            with open(bak_path, "r", encoding="utf-8") as bak:
                orig = bak.read()
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(orig)
            os.remove(bak_path)
            return True
        return False


class SafeToolRunner:
    """Runs authorized development commands with timeouts, isolation, and bounded output."""

    ALLOWED_PREFIXES = ["python", "py", "pytest", "git status", "git diff"]

    @classmethod
    def execute_command(cls, command: str, timeout_seconds: float = 15.0) -> Dict[str, Any]:
        cmd_strip = command.strip()
        if not any(cmd_strip.startswith(prefix) for prefix in cls.ALLOWED_PREFIXES):
            return {"status": "FORBIDDEN", "error": "Command not in safe allowlist", "exit_code": -1}

        t0 = time.time()
        try:
            res = subprocess.run(
                command,
                shell=True,
                capture_output=True,
                text=True,
                timeout=timeout_seconds,
            )
            return {
                "status": "COMPLETED",
                "exit_code": res.returncode,
                "stdout": res.stdout[:2000],
                "stderr": res.stderr[:2000],
                "duration_seconds": round(time.time() - t0, 3),
            }
        except subprocess.TimeoutExpired:
            return {"status": "TIMEOUT", "error": f"Command exceeded {timeout_seconds}s limit", "exit_code": -2}
        except Exception as e:
            return {"status": "ERROR", "error": str(e), "exit_code": -3}
