from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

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
        self.assertGreater(generation.completion_tokens, 0)
        self.assertEqual("".join(backend.stream(messages)), generation.text)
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
        core = ShaliniBrainCore("t1", t1_checkpoint=str(self.checkpoint),
                               store=BrainSQLiteStore(str(self.root / "t1.db")))
        try:
            self.assertEqual(core.ask("ab", max_tokens=4)["execution_mode"], "RESEARCH_TRANSFORMER")
        finally:
            core.close()
