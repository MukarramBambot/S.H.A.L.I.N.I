"""SHALINI Brain V1 — Comprehensive Automated Test Suite.
Verifies Transformer architecture, TOON encoding, SQLite persistence,
Inference adapter, Cognitive controller, Research query generation,
Repository AST mapping, and Patch application.
"""

import unittest
import os
import shutil
import tempfile
import json
import time

# Brain modules
from brain.knowledge.toon_codec import TOONCodec
from brain.knowledge.sqlite_store import BrainSQLiteStore
from brain.knowledge.project_memory import ProjectMemory
from brain.inference.cpu_runtime import CPURuntimeAdapter
from brain.inference.interface import ModelConfig
from brain.inference.benchmark import BrainBenchmark
from brain.cognition.intent import IntentClassifier
from brain.cognition.planner import CognitivePlanner
from brain.research.search import InternetResearchEngine
from brain.coding.repository_map import RepositoryMapper
from brain.coding.patch_engine import PatchEngine, SafeToolRunner
from brain.coding.code_cache import CodeCacheIndex
from brain.resources.profiles import get_profile
from brain.resources.monitor import ResourceMonitor
from brain.core import ShaliniBrainCore

# Optional TensorFlow research test
try:
    import tensorflow as tf
    from brain.transformer.config import TINY_TEST_CONFIG
    from brain.transformer.architecture import ShaliniTransformerModel
    from brain.transformer.train import run_tiny_training_experiment
    TF_AVAILABLE = True
except Exception:
    TF_AVAILABLE = False


class TestBrainV1(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.temp_dir, "test_brain.db")
        self.store = BrainSQLiteStore(self.db_path)

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    # --- 1. TOON Codec Tests ---
    def test_toon_primitive_roundtrip(self):
        data = {"count": 42, "ratio": 3.14, "active": True, "note": "hello world", "none_val": None}
        encoded = TOONCodec.encode(data)
        decoded = TOONCodec.decode(encoded)
        self.assertEqual(decoded["count"], 42)
        self.assertAlmostEqual(decoded["ratio"], 3.14)
        self.assertTrue(decoded["active"])
        self.assertEqual(decoded["note"], "hello world")
        self.assertIsNone(decoded["none_val"])

    def test_toon_tabular_format(self):
        table = [
            {"id": "A1", "score": 90, "pass": True},
            {"id": "B2", "score": 85, "pass": True},
        ]
        encoded = TOONCodec.encode(table)
        self.assertIn("[id|score|pass]", encoded)
        self.assertIn("|A1|90|t|", encoded)
        decoded = TOONCodec.decode(encoded)
        self.assertEqual(len(decoded), 2)
        self.assertEqual(decoded[0]["id"], "A1")
        self.assertEqual(decoded[0]["score"], 90)
        self.assertTrue(decoded[0]["pass"])

    # --- 2. Database & Project Memory Tests ---
    def test_sqlite_fts_and_projects(self):
        self.store.save_project("p1", "Test Project", description="Testing Brain DB")
        proj = self.store.get_project("p1")
        self.assertEqual(proj["name"], "Test Project")

        self.store.index_document("doc1", "p1", "ADR", "Use SQLite", "SQLite with WAL mode is great for local storage.")
        results = self.store.search_fts("SQLite", project_id="p1")
        self.assertGreaterEqual(len(results), 1)
        self.assertEqual(results[0]["entity_id"], "doc1")

    def test_task_checkpoint_recovery(self):
        self.store.save_project("p2", "Checkpoint Project")
        self.store.save_task("t1", "p2", "Code Task", "IN_PROGRESS")
        self.store.save_checkpoint("cp1", "t1", 1, "step_ast", {"status": "analyzed_repo"})
        self.store.save_checkpoint("cp2", "t1", 2, "step_patch", {"status": "patched_file"})

        latest = self.store.get_latest_checkpoint("t1")
        self.assertIsNotNone(latest)
        self.assertEqual(latest["step_index"], 2)
        self.assertEqual(latest["state_snapshot"]["status"], "patched_file")

    # --- 3. Inference Adapter & Benchmarks ---
    def test_cpu_inference_adapter(self):
        adapter = CPURuntimeAdapter()
        cfg = ModelConfig(model_name="SHALINI-CPU-TEST", max_tokens=64)
        self.assertTrue(adapter.load(cfg))
        
        res = adapter.generate([{"role": "user", "content": "Who are you?"}])
        self.assertIn("SHALINI", res.text)
        self.assertGreater(res.tokens_per_second, 0.0)
        self.assertTrue(adapter.unload())

    # --- 4. Intent Classification & Planning ---
    def test_intent_and_planner(self):
        intent = IntentClassifier.classify("Can you write a python function to parse json?")
        self.assertEqual(intent["primary_intent"], "coding")
        self.assertTrue(intent["needs_code_tools"])

        plan = CognitivePlanner.create_plan("write code", intent)
        self.assertEqual(len(plan.steps), 3)
        self.assertEqual(plan.steps[0].action, "inspect_repo")

    # --- 5. Research Engine ---
    def test_research_query_generation(self):
        engine = InternetResearchEngine()
        queries = engine.generate_search_queries("openWakeWord model training")
        self.assertGreaterEqual(len(queries), 2)
        self.assertIn("openWakeWord model training", queries[0])

    # --- 6. Coding Tools (AST Mapper & Patch Engine) ---
    def test_ast_mapper(self):
        sample_py = os.path.join(self.temp_dir, "sample.py")
        with open(sample_py, "w", encoding="utf-8") as f:
            f.write("import os\nclass Foo:\n    def bar(self):\n        pass\n")
        
        info = RepositoryMapper.analyze_python_file(sample_py)
        self.assertEqual(len(info["classes"]), 1)
        self.assertEqual(info["classes"][0]["name"], "Foo")
        self.assertIn("bar", info["classes"][0]["methods"])

    def test_patch_engine_and_rollback(self):
        test_file = os.path.join(self.temp_dir, "target.txt")
        with open(test_file, "w", encoding="utf-8") as f:
            f.write("Alpha\nBravo\nCharlie\n")

        res = PatchEngine.apply_replacement(test_file, "Bravo", "Beta")
        self.assertEqual(res["status"], "SUCCESS")
        with open(test_file, "r", encoding="utf-8") as f:
            self.assertIn("Beta", f.read())

        self.assertTrue(PatchEngine.rollback(test_file))
        with open(test_file, "r", encoding="utf-8") as f:
            self.assertIn("Bravo", f.read())

    def test_code_cache_indexing_and_locators(self):
        sample_code_file = os.path.join(self.temp_dir, "cache_sample.py")
        with open(sample_code_file, "w", encoding="utf-8") as f:
            f.write("class Service:\n    def compute(self, x):\n        return x * 10\n")

        cache = CodeCacheIndex(self.store)
        chunks = cache.index_file("test_proj", sample_code_file)
        self.assertEqual(len(chunks), 2)  # 1 class + 1 method

        # Freshness test
        skipped = cache.index_file("test_proj", sample_code_file)
        self.assertEqual(len(skipped), 0)

        # Search & TOON locator test
        hits = cache.search_symbols("test_proj", "compute")
        self.assertEqual(len(hits), 1)
        locators = cache.format_toon_locators(hits)
        self.assertIn("cache_sample.py:", locators)
        self.assertIn("method Service.compute", locators)

    # --- 7. Resource Governor ---
    def test_resource_monitor(self):
        mon = ResourceMonitor()
        snap = mon.snapshot()
        self.assertTrue(snap.get("available"))
        self.assertGreater(snap.get("process_ram_mb", 0), 0)

    # --- 8. Core Controller ---
    def test_brain_core_ask(self):
        core = ShaliniBrainCore(project_id="test_core_proj", profile_name="ECO", store=self.store)
        ans = core.ask("What is your identity?")
        self.assertIn("response", ans)
        self.assertIn("SHALINI", ans["response"])
        self.assertIn("resources", ans)

    def test_direct_tasks_skip_generation(self):
        from unittest.mock import patch

        core = ShaliniBrainCore(project_id="direct", store=self.store)
        self.store.save_project("direct", "Direct", root_path=self.temp_dir)
        self.store.index_document("fact", "direct", "NOTE", "Inventory", "Three items.")
        path = os.path.join(self.temp_dir, "note.txt")
        with open(path, "w", encoding="utf-8") as note:
            note.write("Inventory")
        with patch.object(core.backend, "generate", side_effect=AssertionError("Unexpected generation")):
            self.assertEqual(core.ask("calculate 2.5 * 4")["response"], "10")
            self.assertEqual(core.ask("1 / 0")["execution_mode"], "DETERMINISTIC")
            self.assertEqual(core.ask("send an email")["route"], "unsupported")
            self.assertEqual(core.lookup_project_knowledge("inventory")[0]["content"], "Three items.")
            self.assertEqual(core.read_project_file("note.txt"), "Inventory")
            with self.assertRaises(ValueError):
                core.read_project_file(path)

    def test_decision_ids_and_prompt_memory_are_project_scoped(self):
        for project_id in ("first", "second"):
            self.store.save_project(project_id, project_id)
        first = ProjectMemory("first", self.store)
        second = ProjectMemory("second", self.store)
        first.record_decision("shared", "Pricing", "First pricing decision.")
        second.record_decision("shared", "Pricing", "Second pricing decision.")
        second.record_decision("shared", "Pricing", "Second pricing decision updated.")
        self.store.index_document("chunk", "second", "CODE_CHUNK", "Pricing code", "Source excerpt.")
        self.assertEqual(len(second.context_data("pricing")["relevant_knowledge"]), 1)
        self.assertIn("updated", second.build_toon_context("pricing"))
        self.assertNotIn("Source excerpt", second.build_toon_context("pricing"))
        self.assertIn("First pricing decision.", first.build_toon_context("pricing"))
        self.assertNotIn("Second pricing", first.build_toon_context("pricing"))

    # --- 9. Experimental TensorFlow Transformer ---
    def test_tensorflow_transformer_architecture(self):
        if not TF_AVAILABLE:
            self.skipTest("TensorFlow not installed or unavailable")
        
        model = ShaliniTransformerModel(TINY_TEST_CONFIG)
        dummy_input = tf.constant([[10, 20, 30]], dtype=tf.int32)
        logits = model(dummy_input)
        self.assertEqual(logits.shape, (1, 3, TINY_TEST_CONFIG.vocab_size))

        exp_result = run_tiny_training_experiment(epochs=2)
        self.assertEqual(exp_result["status"], "PASS")
        self.assertLessEqual(exp_result["final_loss"], exp_result["initial_loss"] + 0.1)


if __name__ == "__main__":
    unittest.main()
