"""llama-server protocol tests. These fixtures perform no neural inference."""

from contextlib import contextmanager
from io import BytesIO
import json
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from unittest.mock import Mock, patch

from brain.core import ShaliniBrainCore
from brain.inference import GenerationResult, LlamaBackend, LlamaBackendError, ModelConfig
from brain.knowledge.sqlite_store import BrainSQLiteStore
from brain.request import BrainRequest


class TestLlamaBackend(unittest.TestCase):
    def setUp(self):
        self.backend = LlamaBackend()
        self.backend.config = ModelConfig("test", context_window=32, max_tokens=10)
        self.process = Mock()
        self.process.poll.return_value = None
        self.stopped = Event()

        def kill():
            self.process.poll.return_value = 1
            self.stopped.set()

        self.process.kill.side_effect = kill
        self.backend._process = self.process
        self.backend._cleanup = self.process.wait
        self.messages = [{"role": "user", "content": "Hello"}]
        self.requests = []

    @contextmanager
    def reply(self, path, payload, timeout):
        self.requests.append((path, payload))
        replies = {
            "/apply-template": {"prompt": "templated"},
            "/tokenize": {"tokens": [1, 2]},
        }
        if path in replies:
            yield BytesIO(json.dumps(replies[path]).encode())
        else:
            yield BytesIO(
                b'data: {"content":"Hel","stop":false}\n\n'
                b'data: {"content":"lo","stop":false}\n\n'
                b'data: {"stop":true,"tokens_predicted":2,"tokens_evaluated":2,'
                b'"stop_type":"eos","timings":{"predicted_per_second":16,"prompt_per_second":24}}\n\n'
            )

    def test_template_tokenization_streaming_and_metrics(self):
        with patch.object(self.backend, "_post", self.reply):
            result = self.backend.generate(self.messages, {"max_tokens": 100})
            self.assertEqual(list(self.backend.stream(self.messages)), ["Hel", "lo"])
        self.assertEqual([request[0] for request in self.requests[:3]],
                         ["/apply-template", "/tokenize", "/completion"])
        self.assertEqual(self.requests[2][1]["prompt"], [1, 2])
        self.assertEqual(self.requests[2][1]["n_predict"], 10)
        self.assertEqual(result.text, "Hello")
        self.assertEqual(result.total_tokens, 4)
        self.assertEqual(result.tokens_per_second, 16)
        self.assertEqual(result.prompt_tokens_per_second, 24)
        self.assertIsNotNone(result.first_token_seconds)

    def test_context_limit_rejects_before_generation(self):
        self.backend.config.context_window = 11
        with patch.object(self.backend, "_post", self.reply):
            with self.assertRaisesRegex(ValueError, "exceed the context window"):
                self.backend.generate(self.messages)
        self.assertEqual(len(self.requests), 2)
        self.assertTrue(self.backend.health()["loaded"])

    def test_context_retry_counts_the_serialized_alternative(self):
        required = [{"role": "system", "content": "Safety policy"}, *self.messages]

        @contextmanager
        def overflow_first(path, payload, timeout):
            if path == "/tokenize" and sum(item[0] == path for item in self.requests) == 0:
                self.requests.append((path, payload))
                yield BytesIO(json.dumps({"tokens": [1] * 30}).encode())
            else:
                with self.reply(path, payload, timeout) as response:
                    yield response

        full = [{"role": "system", "content": "Safety policy and optional context"}, *self.messages]
        with patch.object(self.backend, "_post", overflow_first):
            result = self.backend.generate(full, {"context_alternatives": [required]})
        self.assertEqual(result.context_variant, 1)
        self.assertEqual(self.requests[2][1]["messages"], required)
        self.assertEqual(self.requests[-1][1]["prompt"], [1, 2])

    def test_cancel_paused_stream_and_reap(self):
        with patch.object(self.backend, "_post", self.reply):
            stream = self.backend.stream(self.messages)
            self.assertEqual(next(stream), "Hel")
            self.backend.cancel()
            self.assertEqual(self.backend.health()["execution_mode"], "UNAVAILABLE")
            stream.close()
        self.assertIsNone(self.backend._process)

    def test_timeout_interrupts_wait_for_first_token(self):
        @contextmanager
        def delayed_reply(path, payload, timeout):
            if path == "/completion":
                if not self.stopped.wait(2):
                    self.fail("Timeout failed to interrupt the server")
                raise OSError("server stopped")
            with self.reply(path, payload, timeout) as response:
                yield response

        with patch.object(self.backend, "_post", delayed_reply):
            with self.assertRaisesRegex(LlamaBackendError, "timed out"):
                self.backend.generate(self.messages, {"timeout_seconds": 0.05})
        self.assertFalse(self.backend.health()["loaded"])

    def test_configured_native_failure_stays_unavailable(self):
        with patch("brain.inference.llama_backend.shutil.which", return_value=None):
            with TemporaryDirectory() as directory:
                store = BrainSQLiteStore(str(Path(directory) / "brain-test.db"))
                core = ShaliniBrainCore(model_path="missing.gguf", store=store)
                self.addCleanup(core.close)
                self.assertEqual(core.status()["inference"]["execution_mode"], "UNAVAILABLE")
                with self.assertRaisesRegex(LlamaBackendError, "SHALINI_LLAMA_SERVER"):
                    core.ask("Hello")

    def test_new_application_request_reloads_stopped_native_backend(self):
        with TemporaryDirectory() as directory, patch.object(LlamaBackend, "load", return_value=True) as load:
            store = BrainSQLiteStore(str(Path(directory) / "qa.db"))
            core = ShaliniBrainCore(model_path="fixture.gguf", store=store)
            self.addCleanup(core.close)
            result = GenerationResult("hello", 10, 1, 11, 0.1, 10, execution_mode="GGUF_NEURAL")
            with patch.object(core.backend, "generate", return_value=result) as generate:
                self.assertEqual(core.submit(BrainRequest("6 * 7", "text", "s"))["response"], "42")
                load.assert_called_once()
                reply = core.submit(BrainRequest("Say hello.", "text", "s"))
                self.assertEqual(reply["task_status"], "COMPLETED")
                self.assertEqual(reply["execution_mode"], "GGUF_NEURAL")
                self.assertEqual(load.call_count, 2)
                self.assertEqual(load.call_args.args[0].model_path, "fixture.gguf")
                generate.assert_called_once()

    def test_brain_retrieves_project_code_and_memory_for_advisory_generation(self):
        with TemporaryDirectory() as directory, patch.object(LlamaBackend, "load", return_value=True):
            repo = Path(directory)
            source = repo / "price.py"
            source.write_text("def subtotal(price, quantity):\n    return price + quantity\n", encoding="utf-8")
            store = BrainSQLiteStore(str(repo / "isolated.db"))
            core = ShaliniBrainCore(project_id="shop", model_path="fixture.gguf", store=store)
            self.addCleanup(core.close)
            store.save_project("shop", "Shop", root_path=directory)
            core.index_repository(directory)
            core.memory.record_decision("subtotal_rule", "subtotal", "Multiply price by quantity.")
            core.code_cache.index_file("another-project", str(source))
            fixture_result = GenerationResult(
                "Proposed change: return price * quantity", 30, 8, 38, 0.5, 16,
                execution_mode="GGUF_NEURAL",
            )
            with patch.object(core.backend, "generate", return_value=fixture_result) as generate:
                result = core.ask("Fix the bug in subtotal", authorized_tool="get_time")
                with self.assertRaises(ValueError):
                    core.ask("Fix the bug in subtotal", authorized_tool="shutdown_pc")
            context = generate.call_args.args[0][0]["content"]
            self.assertIn("Multiply price by quantity", context)
            self.assertIn("return price + quantity", context)
            self.assertIn("price.py:1-2", result["code_locators"])
            self.assertTrue(result["tool_result"])
            self.assertIn("return price + quantity", source.read_text(encoding="utf-8"))
            self.assertEqual(len(store.search_fts("subtotal", "shop", entity_type="ADR")), 1)

            source.write_text("def invoice_total(price, quantity):\n    return price * quantity\n", encoding="utf-8")
            core.code_cache.index_file("shop", str(source), force=True)
            self.assertEqual(core.code_cache.search_symbols("shop", "subtotal"), [])
            with store._get_connection() as conn:
                self.assertEqual(conn.execute(
                    "SELECT COUNT(*) FROM code_chunks WHERE project_id = ?", ("another-project",)
                ).fetchone()[0], 1)
            # A second project's index is independent, but its copy also becomes stale
            # when both projects refer to the same physical source.
            self.assertEqual(core.code_cache.search_symbols("another-project", "subtotal"), [])

    def test_reviewed_replacement_verifies_rolls_back_and_records(self):
        with TemporaryDirectory() as directory, patch.object(LlamaBackend, "load", return_value=True):
            repo = Path(directory)
            source = repo / "price.py"
            original = "def subtotal(price, quantity):\n    return price + quantity\n"
            source.write_text(original, encoding="utf-8")
            store = BrainSQLiteStore(str(repo / "isolated.db"))
            core = ShaliniBrainCore(project_id="shop", model_path="fixture.gguf", store=store)
            self.addCleanup(core.close)
            core.index_repository(directory)

            def verify():
                return run_path(str(source))["subtotal"](5, 3) == 15

            apply = core.apply_reviewed_replacement
            denied = apply(directory, "price.py", "+", "*", approved=False, verify=verify)
            self.assertEqual(denied["status"], "APPROVAL_REQUIRED")
            self.assertEqual(source.read_text(encoding="utf-8"), original)
            syntax = apply(directory, "price.py", "+", ")", approved=True, verify=verify)
            self.assertEqual(syntax["status"], "INVALID_SYNTAX")
            failed = apply(directory, "price.py", "+", "-", approved=True, verify=verify)
            self.assertEqual(failed["status"], "VERIFICATION_FAILED")
            self.assertEqual(source.read_text(encoding="utf-8"), original)
            duplicate = apply(directory, "price.py", "+", "-", approved=True, verify=verify)
            self.assertEqual(duplicate["status"], "DUPLICATE_FAILED_PATCH")
            self.assertEqual(store.search_fts("price", "shop", entity_type="VERIFIED_CHANGE"), [])
            passed = apply(directory, "price.py", "+", "*", approved=True, verify=verify)
            self.assertEqual(passed["status"], "VERIFIED")
            self.assertTrue(verify())
            self.assertEqual(len(store.search_fts("price", "shop", entity_type="VERIFIED_CHANGE")), 1)
