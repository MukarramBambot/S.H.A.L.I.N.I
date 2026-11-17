"""Run a real Phase 03 launcher with a disposable project and task journal."""

import argparse
import os
from pathlib import Path
import runpy
import sys
from tempfile import mkdtemp

import config
from brain.knowledge.sqlite_store import BrainSQLiteStore


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("surface", choices=[
        "main", "shalini_dashboard", "shalini_hud", "shalini_overlay", "voice_main", "shalini_live",
    ])
    parser.add_argument("--backend", choices=["tools", "qwen", "t1"], default="tools")
    parser.add_argument("--strict", action="store_true", help="Allow the normal prompt for a disposable strict write.")
    parser.add_argument("--room", action="store_true", help="Use the configured LiveKit test room instead of console mode.")
    args = parser.parse_args()
    if args.room and args.surface != "shalini_live":
        parser.error("--room belongs to shalini_live")
    if args.room and not all(os.environ.get(key) for key in ("LIVEKIT_URL", "LIVEKIT_API_KEY", "LIVEKIT_API_SECRET")):
        parser.error("Set LIVEKIT_URL, LIVEKIT_API_KEY and LIVEKIT_API_SECRET privately in this shell.")
    if args.strict and (args.surface not in ("main", "voice_main", "shalini_live")
                        or (args.surface != "main" and args.backend != "qwen")):
        parser.error("--strict requires an interactive terminal. Voice also requires Qwen.")

    repo = Path(__file__).resolve().parents[1]
    # The strict writer intentionally rejects AppData, including the default Windows temp directory.
    directory = Path(mkdtemp(prefix="shalini-phase03-acceptance-", dir=repo.parent if args.strict else None))
    db = directory / "brain.db"
    config.BRAIN_CORE_ENABLED = True
    config.BRAIN_CORE_BACKEND = args.backend
    config.BRAIN_CORE_PROJECT_ID = "phase03_acceptance"
    config.BRAIN_CORE_T1_CHECKPOINT = str(repo / "brain/data/checkpoints/t1-v3-reference")
    config.STRICT_WRITE_TEXT_FILE = args.strict
    config.STRICT_WRITE_PROJECT_ROOT = str(directory)
    config.KEYS_FILE = str(directory / "no-cloud-keys.json")
    assets = Path(os.environ.get("TEMP", directory)) / "shalini-phase03-assets"
    if args.surface in ("voice_main", "shalini_live"):
        config.STT_MODEL = str(assets / "whisper-base")
        config.WAKEWORD_MODEL_DIR = str(assets / "wakeword")
    os.environ.pop("SARVAM_KEY", None)
    os.environ.setdefault("SHALINI_GGUF_MODEL", str(repo / "brain/models/qwen2.5-coder-0.5b-instruct-q4_k_m.gguf"))
    os.environ.setdefault("SHALINI_LLAMA_SERVER", str(repo / "brain/models/llama-runtime/b12359/llama-server.exe"))
    BrainSQLiteStore.__init__.__defaults__ = (str(db),)
    print(f"Phase 03 disposable QA directory: {directory}", flush=True)
    sys.argv = [args.surface] + (["dev" if args.room else "console"] if args.surface == "shalini_live" else [])
    runpy.run_module(args.surface, run_name="__main__")


if __name__ == "__main__":
    main()
