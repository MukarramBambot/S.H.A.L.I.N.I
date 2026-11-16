"""Train and evaluate a tiny T1 on deterministic synthetic sequences."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import numpy as np
import tensorflow as tf

from .architecture import ShaliniTransformerModel
from .config import TransformerConfig
from .tokenizer import T1Tokenizer
from ..resources.monitor import ResourceMonitor


def build_model(config):
    with tf.device("/CPU:0"):
        model = ShaliniTransformerModel(config, dtype="float32")
        model(tf.constant([[T1Tokenizer.BOS]], dtype=tf.int32))
        return model


def load_checkpoint(directory):
    directory = Path(directory)
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    if manifest["version"] != 1:
        raise ValueError("Unsupported T1 checkpoint version.")
    tokenizer = T1Tokenizer.restore((directory / "tokenizer.json").read_text(encoding="utf-8"))
    config = TransformerConfig(**manifest["config"])
    if config.vocab_size != tokenizer.SIZE:
        raise ValueError("T1 vocabulary and checkpoint configuration differ.")
    dimensions = (
        (config.max_context_length, 1024), (config.hidden_dim, 256), (config.intermediate_dim, 1024),
        (config.num_layers, 8), (config.num_heads, 16), (config.num_kv_heads, 16),
    )
    if any(type(value) is not int or not 1 <= value <= maximum for value, maximum in dimensions):
        raise ValueError("T1 checkpoint exceeds the CPU research configuration limits.")
    model = build_model(config)
    with tf.device("/CPU:0"):
        model.load_weights(directory / "model.weights.h5")
    return model, tokenizer, manifest


def _batch(offsets, repeats, tokenizer):
    pattern = "abcd"
    return tf.constant([
        [tokenizer.BOS, *tokenizer.encode((pattern[offset:] + pattern[:offset]) * repeats), tokenizer.EOS]
        for offset in offsets
    ], dtype=tf.int32)


def train(directory, *, steps=48, seed=117, resume=None):
    if not 1 <= steps <= 1000:
        raise ValueError("Use between 1 and 1000 CPU training steps.")
    directory = Path(directory).resolve()
    if directory.exists():
        raise FileExistsError(directory)
    directory.parent.mkdir(parents=True, exist_ok=True)
    started = perf_counter()
    monitor = ResourceMonitor()
    with tf.device("/CPU:0"):
        tf.keras.utils.set_random_seed(seed)
        tokenizer = T1Tokenizer()
        config = TransformerConfig(vocab_size=tokenizer.SIZE, max_context_length=1024, hidden_dim=32,
                                   intermediate_dim=64, num_layers=1, num_heads=2, num_kv_heads=1)
        if resume:
            model, tokenizer, previous = load_checkpoint(resume)
            config = model.config
            seed = previous["seed"]
        else:
            model = build_model(config)
        optimizer = tf.keras.optimizers.Adam(
            tf.keras.optimizers.schedules.ExponentialDecay(0.004, 64, 0.5), global_clipnorm=1.0,
        )
        optimizer.build(model.trainable_variables)
        if resume:
            with np.load(Path(resume) / "optimizer.npz", allow_pickle=False) as saved:
                for index, variable in enumerate(optimizer.variables):
                    variable.assign(saved[f"arr_{index}"])
        training = _batch(range(4), 4, tokenizer)
        validation = _batch(range(4), 6, tokenizer)

        def loss(batch):
            logits = model(batch[:, :-1])
            return tf.reduce_mean(tf.nn.sparse_softmax_cross_entropy_with_logits(labels=batch[:, 1:], logits=logits))

        initial_train, initial_validation = float(loss(training)), float(loss(validation))
        for _ in range(steps):
            with tf.GradientTape() as tape:
                value = loss(training)
            gradients = tape.gradient(value, model.trainable_variables)
            for gradient in gradients:
                tf.debugging.assert_all_finite(gradient, "Non-finite gradient")
            optimizer.apply_gradients(zip(gradients, model.trainable_variables))
        metrics = {
            "train_initial": initial_train, "train_final": float(loss(training)),
            "validation_initial": initial_validation, "validation_final": float(loss(validation)),
            "parameters": model.count_params(), "steps": int(optimizer.iterations),
            "seed": seed, "dataset": "Generated cyclic ASCII abcd; train repeats=4, held-out repeats=6",
            "seconds": perf_counter() - started, "resources": monitor.snapshot(),
        }
        manifest = {"version": 1, "config": asdict(config), **metrics}
        with TemporaryDirectory(dir=directory.parent) as scratch:
            staged = Path(scratch) / "checkpoint"
            staged.mkdir()
            model.save_weights(staged / "model.weights.h5")
            np.savez(staged / "optimizer.npz", *(variable.numpy() for variable in optimizer.variables))
            (staged / "tokenizer.json").write_text(tokenizer.serialize(), encoding="utf-8")
            (staged / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
            staged.rename(directory)
        return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkpoint")
    parser.add_argument("--steps", type=int, default=48)
    parser.add_argument("--resume")
    args = parser.parse_args()
    print(json.dumps(train(args.checkpoint, steps=args.steps, resume=args.resume), indent=2))
