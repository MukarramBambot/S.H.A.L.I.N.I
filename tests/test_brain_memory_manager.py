from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from brain.knowledge.memory_manager import MemoryManager
from brain.knowledge.migrations import migrate_legacy_toon, resolve_legacy_toon
from brain.knowledge.sqlite_store import BrainSQLiteStore


class MemoryManagerTests(unittest.TestCase):
    def test_persistence_scope_correction_import_and_cache(self):
        with TemporaryDirectory() as directory:
            path = str(Path(directory) / "test.db")
            store = BrainSQLiteStore(path)
            first = MemoryManager(store, "alpha")
            record = first.save("procedural", "Compiler", "Verified procedure", "unit tests", verified=True)
            exported = first.export_json()
            other = MemoryManager(store, "beta")
            self.assertIsNone(other.get(record.memory_id))
            with self.assertRaises(ValueError):
                other.import_json(exported)
            reopened = MemoryManager(BrainSQLiteStore(path), "alpha")
            self.assertEqual(reopened.get(record.memory_id), record)
            reopened.put(replace(record, title="Corrected build"))
            reopened.rebuild_cache()
            self.assertEqual(len(reopened.search("build")), 1)
            self.assertEqual(reopened.search("compiler"), [])
            self.assertTrue(reopened.delete(record.memory_id))
            self.assertEqual(reopened.import_json(exported), 1)
            with self.assertRaises(ValueError):
                reopened.import_json(exported)
            reopened.put(replace(record, verified=False))
            self.assertEqual(reopened.search("compiler"), [])

    def test_toon_migration_and_conflict(self):
        source = resolve_legacy_toon().read_bytes()
        with TemporaryDirectory() as directory:
            root = Path(directory)
            original = root / "a.toon"
            original.write_bytes(source)
            self.assertEqual(resolve_legacy_toon(root), original)
            migrated = migrate_legacy_toon(root)
            self.assertEqual(migrated.read_bytes(), original.read_bytes())
            self.assertEqual(migrated.with_suffix(".toon.bak").read_bytes(), source)
            self.assertEqual(migrate_legacy_toon(root), migrated)
            migrated.write_text("corrupt", encoding="utf-8")
            with self.assertRaises(ValueError):
                migrate_legacy_toon(root)
            self.assertEqual(original.read_bytes(), source)
