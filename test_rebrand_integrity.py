"""Regression test suite for SHALINI rebranding and migration integrity."""

import os
import shutil
import sqlite3
import sys

sys.stdout.reconfigure(encoding="utf-8")

import config
from agents.orchestrator import Orchestrator, PLAN_PROMPT, AGGREGATION_PROMPT
from agents.roster import (
    RESEARCH_PROMPT,
    SOFTWARE_PROMPT,
    DATA_PROMPT,
    BROWSER_PROMPT,
    SYSTEM_PROMPT,
)
from memory.store import Memory, _migrate_legacy_db


def test_config_identity():
    assert config.MEMORY_DB == "shalini.db", f"Expected shalini.db, got {config.MEMORY_DB}"
    assert config.KEYRING_SERVICE == "shalini", f"Expected shalini, got {config.KEYRING_SERVICE}"
    assert config.WAKEWORD == "hey_shalini", f"Expected hey_shalini, got {config.WAKEWORD}"
    assert "SHALINI" in config.PERSONA
    assert "JARVIS" not in config.PERSONA
    assert "Somewhat Hyperactive Assistant for Limitless Innovation & Nerdy Ideas" in config.PERSONA
    print("1) config identity & constants OK ✅")


def test_prompts_identity():
    for name, p in [
        ("PLAN_PROMPT", PLAN_PROMPT),
        ("AGGREGATION_PROMPT", AGGREGATION_PROMPT),
        ("RESEARCH_PROMPT", RESEARCH_PROMPT),
        ("SOFTWARE_PROMPT", SOFTWARE_PROMPT),
        ("DATA_PROMPT", DATA_PROMPT),
        ("BROWSER_PROMPT", BROWSER_PROMPT),
        ("SYSTEM_PROMPT", SYSTEM_PROMPT),
    ]:
        assert "SHALINI" in p, f"{name} missing SHALINI identity"
        assert "JARVIS" not in p, f"{name} contains stale JARVIS reference"
    print("2) departmental & orchestrator prompts OK ✅")


def test_classes_and_aliases():
    try:
        from voice.livekit_adapters import (
            ShaliniSTT,
            ShaliniLLM,
            ShaliniTTS,
            JarvisSTT,
            JarvisLLM,
            JarvisTTS,
        )
        assert ShaliniSTT is JarvisSTT
        assert ShaliniLLM is JarvisLLM
        assert ShaliniTTS is JarvisTTS
    except ImportError:
        # livekit-agents not installed in current environment; parse AST to verify classes and aliases
        import ast
        with open("voice/livekit_adapters.py", "r", encoding="utf-8") as f:
            tree = ast.parse(f.read())
        class_names = [n.name for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]
        assert "ShaliniSTT" in class_names
        assert "ShaliniLLM" in class_names
        assert "ShaliniTTS" in class_names

    import shalini_dashboard
    assert hasattr(shalini_dashboard, "ShaliniAPI")
    assert shalini_dashboard.ShaliniAPI is shalini_dashboard.JarvisAPI

    import shalini_hud
    assert hasattr(shalini_hud, "ShaliniAPI")
    assert shalini_hud.ShaliniAPI is shalini_hud.JarvisAPI
    print("3) classes and compatibility aliases OK ✅")


def test_entrypoint_files_exist():
    expected_files = [
        "shalini_dashboard.py",
        "shalini_desktop.py",
        "shalini_hud.py",
        "shalini_live.py",
        "shalini_overlay.py",
        "shalini_wallpaper.py",
        "SHALINI.vbs",
        "test_shalini.py",
        "assets/shalini_wallpaper.png",
    ]
    for ef in expected_files:
        assert os.path.exists(ef), f"Missing expected file: {ef}"
    print("4) entrypoint files & wallpaper asset exist OK ✅")


def test_database_migration():
    temp_dir = os.path.join(os.path.dirname(__file__), "_test_migration_sandbox")
    if os.path.exists(temp_dir):
        shutil.rmtree(temp_dir, ignore_errors=True)
    os.makedirs(temp_dir, exist_ok=True)

    try:
        legacy_db = os.path.join(temp_dir, "jarvis.db")
        target_db = os.path.join(temp_dir, "shalini.db")
        backup_db = os.path.join(temp_dir, "jarvis.db.bak")

        # 1. Create a legacy database with sample facts and memories
        con = sqlite3.connect(legacy_db)
        con.execute("CREATE TABLE facts (key TEXT PRIMARY KEY, value TEXT, ts REAL)")
        con.execute("CREATE TABLE memories (id INTEGER PRIMARY KEY, text TEXT, kind TEXT, embedding TEXT, ts REAL)")
        con.execute("INSERT INTO facts VALUES ('owner', 'Atul', 12345.0)")
        con.execute("INSERT INTO memories VALUES (1, 'Atul loves Python', 'fact', NULL, 12345.0)")
        con.commit()
        con.close()

        # 2. Run migration
        _migrate_legacy_db(target_db)

        # 3. Assertions
        assert os.path.exists(target_db), "Target shalini.db was not created"
        assert os.path.exists(backup_db), "Backup jarvis.db.bak was not created"
        assert os.path.exists(legacy_db), "Original jarvis.db was unexpectedly deleted"

        t_con = sqlite3.connect(target_db)
        fact_row = t_con.execute("SELECT value FROM facts WHERE key='owner'").fetchone()
        assert fact_row and fact_row[0] == "Atul", f"Migrated fact mismatch: {fact_row}"
        mem_row = t_con.execute("SELECT text FROM memories WHERE id=1").fetchone()
        assert mem_row and mem_row[0] == "Atul loves Python", f"Migrated memory mismatch: {mem_row}"
        t_con.close()

        # 4. Idempotency test: calling migration again on existing target does not overwrite or fail
        _migrate_legacy_db(target_db)
        assert os.path.exists(target_db)
        print("5) database non-destructive migration OK ✅")
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


def test_wallpaper_resolution():
    from PIL import Image
    wp_path = os.path.join("assets", "shalini_wallpaper.png")
    with Image.open(wp_path) as im:
        assert im.size == (1920, 1080), f"Unexpected wallpaper dimensions: {im.size}"
    print("6) wallpaper asset dimensions (1920x1080) OK ✅")


def main():
    print("=== SHALINI REBRAND INTEGRITY SUITE ===")
    test_config_identity()
    test_prompts_identity()
    test_classes_and_aliases()
    test_entrypoint_files_exist()
    test_database_migration()
    test_wallpaper_resolution()
    print("\nALL REBRAND INTEGRITY CHECKS PASSED ✅\n")


if __name__ == "__main__":
    main()
