from pathlib import Path
from hashlib import sha256
import json
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

try:
    import tensorflow as tf
except ImportError:
    tf = None


@unittest.skipIf(tf is None, "TensorFlow research runtime unavailable")
class ShaliniT1Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from brain.transformer.experiment import train

        directory = cls.enterClassContext(TemporaryDirectory())
        cls.root = Path(directory)
        cls.checkpoint = cls.root / "trained"
        cls.metrics = train(cls.checkpoint, steps=16)

    def test_tokenizer_layers_gradients_and_causality(self):
        from brain.transformer import GroupedQueryAttention, RMSNorm, SwiGLUFeedForward, TINY_TEST_CONFIG
        from brain.transformer.experiment import load_checkpoint
        from brain.transformer.tokenizer import T1Tokenizer

        tokenizer = T1Tokenizer()
        text = "भारत 🧠 café"
        self.assertEqual(T1Tokenizer.restore(tokenizer.serialize()).decode(tokenizer.encode(text)), text)
        for sample in ("", "  \r\n\t", "\0", "𐐷"):
            self.assertEqual(tokenizer.decode(tokenizer.encode(sample)), sample)
        self.assertEqual(tokenizer.decode([256, 65, 257]), "A")
        for token in (-1, 258, True, 9.5):
            with self.assertRaises(ValueError):
                tokenizer.decode([token])
        x = tf.Variable(tf.ones((1, 4, 32)))
        for layer in (RMSNorm(32), GroupedQueryAttention(TINY_TEST_CONFIG), SwiGLUFeedForward(TINY_TEST_CONFIG)):
            with tf.GradientTape() as tape:
                result = layer(x)
                loss = tf.reduce_sum(result)
            self.assertEqual(result.shape, x.shape)
            for gradient in tape.gradient(loss, [x, *layer.trainable_variables]):
                self.assertTrue(bool(tf.reduce_all(tf.math.is_finite(gradient))))
        model, _, _ = load_checkpoint(self.checkpoint)
        attention = model.blocks[0].attn
        positions = tf.ones((1, 2, 4, attention.head_dim))
        rotated = attention._rotate(positions, 4)
        tf.debugging.assert_near(positions[:, :, 0], rotated[:, :, 0])
        self.assertGreater(float(tf.reduce_max(tf.abs(positions[:, :, 1] - rotated[:, :, 1]))), 0.1)
        tf.debugging.assert_near(tf.norm(positions, axis=-1), tf.norm(rotated, axis=-1))
        a = model(tf.constant([[256, 97, 98, 99]]))
        b = model(tf.constant([[256, 97, 98, 101]]))
        self.assertEqual(tuple(a.shape), (1, 4, 258))
        tf.debugging.assert_near(a[:, :3], b[:, :3])
        for ids in (tf.constant([1]), tf.constant([[258]]), tf.constant([[1.5]]),
                    tf.constant([[]], dtype=tf.int32), tf.ones((1, 1025), tf.int32)):
            with self.assertRaises((tf.errors.InvalidArgumentError, ValueError)):
                model(ids)

    def test_checkpoint_rejects_corruption_and_substituted_array_layout(self):
        from brain.transformer.experiment import load_checkpoint
        import numpy as np

        target = self.root / "tampered"
        shutil.copytree(self.checkpoint, target)
        weights = target / "model.npz"
        with weights.open("ab") as file:
            file.write(b"unexpected")
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            load_checkpoint(target)
        np.savez(weights, np.asarray([{"invalid": True}], dtype=object))
        manifest_path = target / "manifest.json"
        manifest = json.loads(manifest_path.read_text())
        manifest["sha256"]["model.npz"] = sha256(weights.read_bytes()).hexdigest()
        manifest_path.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError, "array names"):
            load_checkpoint(target)
        manifest["architecture"] = "module.to.execute"
        manifest_path.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError, "architecture"):
            load_checkpoint(target)

    def test_attention_matches_numpy_reference_and_residual_identity(self):
        import numpy as np
        from brain.transformer.architecture import TransformerBlock
        from brain.transformer.config import TransformerConfig

        config = TransformerConfig(hidden_dim=4, intermediate_dim=8, num_heads=2, num_kv_heads=1)
        block = TransformerBlock(config)
        data = np.asarray([[[1., 2., 3., 4.], [2., -1., 3., 1.], [0., 1., -2., 1.]]], dtype=np.float32)
        actual = block.attn(tf.constant(data)).numpy()
        q, k, v = [data @ layer.kernel.numpy() for layer in (block.attn.q_proj, block.attn.k_proj, block.attn.v_proj)]
        expected = np.empty_like(actual)

        def rotate(vector, position):
            c, s = np.cos(position), np.sin(position)
            return np.asarray([c * vector[0] - s * vector[1], s * vector[0] + c * vector[1]])

        for i in range(3):
            heads = []
            for head in range(2):
                query = rotate(q[0, i, 2*head:2*head+2], i)
                scores = np.asarray([query @ rotate(k[0, j], j) / np.sqrt(2) for j in range(i+1)])
                probabilities = np.exp(scores - scores.max())
                heads.extend(probabilities @ v[0, :i+1] / probabilities.sum())
            expected[0, i] = heads @ block.attn.out_proj.kernel.numpy()
        np.testing.assert_allclose(actual, expected, atol=1e-6)
        block(tf.constant(data))
        block.attn.out_proj.kernel.assign(tf.zeros_like(block.attn.out_proj.kernel))
        block.ffn.w3.kernel.assign(tf.zeros_like(block.ffn.w3.kernel))
        np.testing.assert_array_equal(block(tf.constant(data)).numpy(), data)

    def test_auto_uses_valid_t1_without_starting_qwen(self):
        from brain.core import ShaliniBrainCore
        from brain.knowledge.sqlite_store import BrainSQLiteStore
        from brain.request import BrainRequest

        store = BrainSQLiteStore(str(self.root / "auto.db"))

        class ForbiddenQwen:
            def __init__(self, *args, **kwargs):
                raise AssertionError("Unexpected Qwen startup")

        with patch("brain.core.LlamaBackend", ForbiddenQwen):
            core = ShaliniBrainCore("auto", t1_checkpoint=str(self.checkpoint),
                                    model_path="unused.gguf", auto_backend=True, store=store)
            self.addCleanup(core.close)
            request = BrainRequest("Continue the sequence abc", "text", "qa", max_tokens=4)
            answer = core.submit(request)
            with patch.object(core.backend, "generate", side_effect=RuntimeError("generation failed")):
                failure = core.submit(BrainRequest("Continue abc", "text", "qa"))
        self.assertEqual(answer["requested_backend"], "auto")
        self.assertEqual(answer["actual_backend"], "shalini_t1")
        self.assertTrue(answer["model_version"].startswith("2:"))
        self.assertFalse(answer["fallback_used"])
        self.assertEqual(answer["generation_status"], "generated")
        self.assertEqual(failure["generation_status"], "error")
        self.assertFalse(failure["fallback_used"])
        history = store.task_history("auto", request.request_id)
        self.assertEqual(history[-1]["state_snapshot"]["details"]["inference"]["actual_backend"], "shalini_t1")

    def test_learning_checkpoint_resume_and_core_selection(self):
        from brain.core import ShaliniBrainCore
        from brain.inference import ModelConfig
        from brain.inference.shalini_t1_backend import T1Backend
        from brain.knowledge.sqlite_store import BrainSQLiteStore
        from brain.transformer.experiment import load_checkpoint, train

        self.assertLess(self.metrics["train_final"], self.metrics["train_initial"])
        self.assertLess(self.metrics["validation_final"], self.metrics["validation_initial"])
        a, _, _ = load_checkpoint(self.checkpoint)
        b, _, _ = load_checkpoint(self.checkpoint)
        inputs = tf.constant([[256, 97, 98]])
        tf.debugging.assert_near(a(inputs), b(inputs))
        result = train(self.root / "resumed", steps=2, resume=self.checkpoint)
        self.assertEqual(result["steps"], self.metrics["steps"] + 2)
        self.assertAlmostEqual(result["train_initial"], self.metrics["train_final"], places=5)
        backend = T1Backend()
        backend.load(ModelConfig("SHALINI-T1", str(self.checkpoint), max_tokens=12, temperature=0))
        self.addCleanup(backend.unload)
        messages = [{"role": "user", "content": "ab"}]
        generation = backend.generate(messages)
        self.assertEqual(generation.execution_mode, "RESEARCH_TRANSFORMER")
        self.assertEqual(backend.count_tokens("é"), 2)
        self.assertTrue(backend.capabilities()["exact_tokenization"])
        self.assertEqual(generation.actual_backend, "shalini_t1")
        self.assertTrue(generation.model_version.startswith("2:"))
        self.assertGreater(generation.completion_tokens, 0)
        self.assertEqual("".join(backend.stream(messages)), generation.text)
        sampled = {"temperature": 0.7, "seed": 117, "max_tokens": 4}
        self.assertEqual(backend.generate(messages, sampled).text, backend.generate(messages, sampled).text)
        with patch.object(backend.model, "generate_token", side_effect=[27, 257]):
            self.assertEqual(backend.generate(messages).text, "\ufffd")
        retained = [{"role": "system", "content": "Safety policy"}, {"role": "user", "content": "é"}]
        reduced = backend.generate([{"role": "system", "content": "é" * 600}, retained[-1]],
                                   {"context_alternatives": [retained]})
        self.assertEqual(reduced.context_variant, 1)
        self.assertEqual(reduced.prompt_tokens, 1 + len("Safety policy\né".encode("utf-8")))
        stream = backend.stream(messages)
        try:
            self.assertTrue(next(stream))
            backend.cancel()
            with self.assertRaisesRegex(RuntimeError, "cancelled"):
                next(stream)
        finally:
            stream.close()
        with self.assertRaises(TimeoutError):
            backend.generate(messages, {"timeout_seconds": 1e-9})
        with self.assertRaises(ValueError):
            backend.generate([{"role": "user", "content": "a" * 1024}])
        backend.unload()
        compiled = T1Backend()
        self.addCleanup(compiled.unload)
        compiled.load(ModelConfig("SHALINI-T1", str(self.checkpoint), max_tokens=12, temperature=0,
                                  extra_params={"graph_decode": True}))
        optimized = compiled.generate(messages)
        self.assertEqual((optimized.text, optimized.finish_reason), (generation.text, generation.finish_reason))
        compiled.generate(retained)
        self.assertEqual(compiled._decode.experimental_get_tracing_count(), 1)
        core = ShaliniBrainCore("t1", t1_checkpoint=str(self.checkpoint),
                               store=BrainSQLiteStore(str(self.root / "t1.db")))
        try:
            self.assertEqual(core.ask("ab", max_tokens=4)["execution_mode"], "RESEARCH_TRANSFORMER")
        finally:
            core.close()
