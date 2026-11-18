"""Isolated Stage A architecture, training data and safe-checkpoint regressions."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

try:
    import tensorflow as tf
except ImportError:
    tf = None


@unittest.skipIf(tf is None, "TensorFlow research runtime unavailable")
class StageATests(unittest.TestCase):
    def test_matched_parameters_causality_and_gradients(self):
        from brain.research.stage_a_experiment import build
        from brain.research.stage_a_models import CandidateConfig

        for family in ("mha", "gqa", "hybrid"):
            with self.subTest(family=family), tf.device("/CPU:0"):
                tf.keras.utils.set_random_seed(117)
                model = build(CandidateConfig(family))
                self.assertEqual(model.count_params(), 71088)
                a = tf.constant([[256, 97, 98, 99]], tf.int32)
                b = tf.constant([[256, 97, 98, 100]], tf.int32)
                self.assertEqual(model(a).shape, (1, 4, 258))
                tf.debugging.assert_near(model(a)[:, :3], model(b)[:, :3], atol=1e-6)
                with tf.GradientTape() as tape:
                    logits = model(a)
                    loss = tf.reduce_mean(tf.nn.sparse_softmax_cross_entropy_with_logits(
                        labels=tf.constant([[97, 98, 99, 257]]), logits=logits))
                gradients = tape.gradient(loss, model.trainable_variables)
                for gradient in gradients:
                    self.assertIsNotNone(gradient)
                    self.assertTrue(bool(tf.reduce_all(tf.math.is_finite(gradient))))
                for length in (1, 16, 256):
                    self.assertEqual(model(tf.ones((1, length), tf.int32)).shape, (1, length, 258))
                for ids in (tf.constant([[258]]), tf.ones((1, 257), tf.int32),
                            tf.ones((1, 1), tf.float32), tf.constant([1]),
                            tf.constant([[]], tf.int32)):
                    with self.assertRaises((ValueError, tf.errors.InvalidArgumentError)):
                        model(ids)

    def test_recurrence_matches_numpy_and_is_bounded(self):
        from brain.research.stage_a_models import GatedRecurrence

        data = tf.constant([[[1., -2.], [3., 4.], [-2., 1.]]])
        layer = GatedRecurrence(2)
        layer(data)
        for projection in (layer.gate, layer.value, layer.output_projection):
            projection.kernel.assign(np.eye(2, dtype=np.float32))
        expected = []
        state = np.zeros((1, 2), np.float32)
        for item in data.numpy().transpose((1, 0, 2)):
            gate = 1/(1+np.exp(-item))
            state = gate*state + (1-gate)*np.tanh(item)
            expected.append(state.copy())
        np.testing.assert_allclose(layer(data).numpy(), np.asarray(expected).transpose((1, 0, 2)), atol=1e-6)
        self.assertLessEqual(float(tf.reduce_max(tf.abs(layer(data)))), 1)

    def test_checkpoint_restoration_and_corruption(self):
        from brain.research.stage_a_experiment import build, load_checkpoint, save_checkpoint
        from brain.research.stage_a_models import CandidateConfig

        with TemporaryDirectory() as directory:
            for family in ("mha", "gqa", "hybrid"):
                model = build(CandidateConfig(family, hidden_dim=24))
                checkpoint = Path(directory) / family
                save_checkpoint(checkpoint, model)
                restored = load_checkpoint(checkpoint)
                ids = tf.constant([[256, 97, 98]], tf.int32)
                tf.debugging.assert_near(model(ids), restored(ids))
                with (checkpoint / "model.npz").open("ab") as file:
                    file.write(b"corruption")
                with self.assertRaisesRegex(ValueError, "digest mismatch"):
                    load_checkpoint(checkpoint)
                with self.assertRaises(FileExistsError):
                    save_checkpoint(checkpoint, model)

    def test_dataset_and_configuration_contract(self):
        from brain.research.stage_a_experiment import dataset, dataset_manifest
        from brain.research.stage_a_models import CandidateConfig

        train, valid = dataset()
        self.assertEqual(len(train), 128)
        self.assertEqual(len(valid), 32)
        self.assertFalse(set(train) & set(valid))
        self.assertEqual(len(set(map(len, train+valid))), 1)
        self.assertEqual(dataset_manifest(), dataset_manifest())
        for config in (CandidateConfig("unknown"), CandidateConfig("mha", hidden_dim=True),
                       CandidateConfig("hybrid", context=257)):
            with self.assertRaises(ValueError):
                config.transformer()

    def test_t2_design_tier_parameter_formula(self):
        from brain.research.stage_a_models import decoder_parameter_count
        from brain.transformer.config import TransformerConfig

        for width, depth, feedforward, heads, kv, expected in (
            (128, 4, 352, 4, 2, 804480),
            (384, 8, 1024, 6, 2, 12787584),
            (512, 12, 1408, 8, 2, 34093568),
        ):
            config = TransformerConfig(vocab_size=258, hidden_dim=width, num_layers=depth,
                                       intermediate_dim=feedforward, num_heads=heads, num_kv_heads=kv)
            self.assertEqual(decoder_parameter_count(config), expected)
