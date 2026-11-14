"""Backward-compatibility stub for shalini_live.py."""
import sys
import shalini_live

if __name__ == "__main__":
    print("[compat] Note: jarvis_live.py has been renamed to shalini_live.py\n")
    from livekit.agents import WorkerOptions, cli
    cli.run_app(WorkerOptions(entrypoint_fnc=shalini_live.entrypoint))
