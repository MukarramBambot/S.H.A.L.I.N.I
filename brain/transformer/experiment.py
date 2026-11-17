"""Train and evaluate a tiny T1 on deterministic synthetic sequences."""

import argparse
from dataclasses import asdict
from hashlib import sha256
from io import BytesIO
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from zipfile import ZipFile, ZIP_STORED

import numpy as np
import tensorflow as tf

from .architecture import ShaliniTransformerModel
from .config import TransformerConfig
from .tokenizer import T1Tokenizer
from ..resources.monitor import ResourceMonitor

_ARCHITECTURE = "t1-decoder-v1"
_DATASET = "disjoint-cycles-v1"
_LEGACY = {
    "model.weights.h5": "66f9379fcb7a2a43b63f658177c5e6d4da8425dbfc86a6ff10a334610740432c",
    "optimizer.npz": "8688928f65bce13935c428752501c4f23ba65a83b33408fab1e713ede7f344da",
}
_CAP = 32 * 1024 * 1024


def _read(path, limit):
    if not path.is_file() or path.is_symlink():
        raise ValueError(f"Missing or unsafe T1 artifact: {path.name}")
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError(f"T1 artifact exceeds its limit: {path.name}")
    return data


def _artifact(directory, name, digests):
    data = _read(directory / name, _CAP)
    if sha256(data).hexdigest() != digests.get(name):
        raise ValueError(f"T1 checkpoint digest mismatch: {name}")
    return data


def _restore_arrays(data, variables):
    with ZipFile(BytesIO(data)) as archive:
        entries = archive.infolist()
        names = [f"arr_{index}.npy" for index in range(len(variables))]
        if [entry.filename for entry in entries] != names:
            raise ValueError("Unexpected T1 checkpoint array names.")
        arrays = []
        for entry, variable in zip(entries, variables):
            dtype = np.dtype(variable.dtype)
            size = math.prod(variable.shape) * dtype.itemsize
            if entry.compress_type != ZIP_STORED or not size < entry.file_size <= size + 1024:
                raise ValueError("Unexpected T1 checkpoint array size or compression.")
            with archive.open(entry) as stream:
                if np.lib.format.read_magic(stream) != (1, 0):
                    raise ValueError("Unsupported T1 array format.")
                shape, fortran, actual_dtype = np.lib.format.read_array_header_1_0(stream, max_header_size=1024)
                if shape != tuple(variable.shape) or actual_dtype != dtype or fortran:
                    raise ValueError("Unexpected T1 checkpoint array layout.")
                raw = stream.read(size + 1)
                if len(raw) != size:
                    raise ValueError("Unexpected T1 checkpoint array length.")
                value = np.frombuffer(raw, dtype=dtype).reshape(shape)
                if not np.isfinite(value).all():
                    raise ValueError("Non-finite T1 checkpoint values.")
                arrays.append(value)
        for variable, value in zip(variables, arrays):
            variable.assign(value)


def build_model(config):
    with tf.device("/CPU:0"):
        model = ShaliniTransformerModel(config, dtype="float32")
        model(tf.constant([[T1Tokenizer.BOS]], dtype=tf.int32))
        return model


def load_checkpoint(directory):
    directory = Path(directory)
    manifest = json.loads(_read(directory / "manifest.json", 16384))
    if not isinstance(manifest, dict) or type(manifest.get("version")) is not int or manifest["version"] not in (1, 2):
        raise ValueError("Unsupported T1 checkpoint version.")
    legacy = manifest["version"] == 1
    if not legacy and (manifest.get("architecture") != _ARCHITECTURE or not isinstance(manifest.get("sha256"), dict)):
        raise ValueError("Unsupported T1 architecture or artifact manifest.")
    if type(manifest.get("steps")) is not int or not 0 < manifest["steps"] <= 1_000_000:
        raise ValueError("Invalid T1 checkpoint training step.")
    tokenizer = T1Tokenizer.restore(_read(directory / "tokenizer.json", 1024).decode("utf-8"))
    config = TransformerConfig(**manifest["config"])
    if config.vocab_size != tokenizer.SIZE:
        raise ValueError("T1 vocabulary and checkpoint configuration differ.")
    dimensions = (
        (config.max_context_length, 1024), (config.hidden_dim, 256), (config.intermediate_dim, 1024),
        (config.num_layers, 8), (config.num_heads, 16), (config.num_kv_heads, 16),
    )
    if any(type(value) is not int or not 1 <= value <= maximum for value, maximum in dimensions):
        raise ValueError("T1 checkpoint exceeds the CPU research configuration limits.")
    if (type(config.vocab_size) is not int or type(config.eps) not in (float, int)
            or not 0 < config.eps <= 1 or type(config.dropout_rate) not in (float, int)
            or config.dropout_rate != 0):
        raise ValueError("Unsupported T1 numeric configuration.")
    if legacy:
        weights = _artifact(directory, "model.weights.h5", _LEGACY)
    else:
        weights = _artifact(directory, "model.npz", manifest["sha256"])
    model = build_model(config)
    with tf.device("/CPU:0"):
        if legacy:
            with TemporaryDirectory() as scratch:
                trusted = Path(scratch) / "model.weights.h5"
                trusted.write_bytes(weights)
                model.load_weights(trusted)
        else:
            _restore_arrays(weights, model.weights)
    if manifest.get("parameters") != model.count_params():
        raise ValueError("T1 checkpoint parameter count mismatch.")
    return model, tokenizer, manifest


def _batch(patterns, repeats, tokenizer):
    return tf.constant([
        [tokenizer.BOS, *tokenizer.encode(pattern * repeats), tokenizer.EOS] for pattern in patterns
    ], dtype=tf.int32)


def train(directory, *, steps=48, seed=117, resume=None, learning_rate=None):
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
        dataset_id = _DATASET
        if resume:
            model, tokenizer, previous = load_checkpoint(resume)
            config = model.config
            seed = previous["seed"]
            dataset_id = previous.get("dataset_id", "legacy-cycle")
            saved_rate = previous.get("learning_rate", 0.004)
            if learning_rate is not None and learning_rate != saved_rate:
                raise ValueError("Resume must preserve the checkpoint learning rate.")
            learning_rate = saved_rate
        else:
            model = build_model(config)
        learning_rate = 0.004 if learning_rate is None else learning_rate
        if type(learning_rate) not in (int, float) or not 0 < learning_rate <= 0.05:
            raise ValueError("Learning rate must be in (0, 0.05].")
        optimizer = tf.keras.optimizers.Adam(
            tf.keras.optimizers.schedules.ExponentialDecay(learning_rate, 64, 0.5), global_clipnorm=1.0,
        )
        optimizer.build(model.trainable_variables)
        if resume:
            _restore_arrays(_artifact(Path(resume), "optimizer.npz", previous.get("sha256", _LEGACY)),
                            optimizer.variables)
            if int(optimizer.iterations) != previous["steps"]:
                raise ValueError("T1 optimizer step and checkpoint disagree.")
        if dataset_id not in (_DATASET, "legacy-cycle"):
            raise ValueError("Unknown T1 training dataset.")
        patterns = ("abcd", "bcda", "cdab", "dabc")
        training = _batch(patterns, 4, tokenizer)
        validation = (_batch(patterns, 6, tokenizer) if dataset_id == "legacy-cycle"
                      else _batch(("abdc", "bdac", "dacb", "acbd"), 4, tokenizer))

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
            "seed": seed, "dataset_id": dataset_id, "learning_rate": learning_rate,
            "dataset": "Synthetic ASCII cycles, four train and four validation sequences",
            "seconds": perf_counter() - started, "resources": monitor.snapshot(),
        }
        manifest = {"version": 2, "architecture": _ARCHITECTURE, "config": asdict(config), **metrics}
        with TemporaryDirectory(dir=directory.parent) as scratch:
            staged = Path(scratch) / "checkpoint"
            staged.mkdir()
            np.savez(staged / "model.npz", *(variable.numpy() for variable in model.weights))
            np.savez(staged / "optimizer.npz", *(variable.numpy() for variable in optimizer.variables))
            (staged / "tokenizer.json").write_text(tokenizer.serialize(), encoding="utf-8")
            manifest["sha256"] = {name: sha256(_read(staged / name, _CAP)).hexdigest()
                                  for name in ("model.npz", "optimizer.npz")}
            (staged / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
            staged.rename(directory)
        return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkpoint")
    parser.add_argument("--steps", type=int, default=48)
    parser.add_argument("--seed", type=int, default=117)
    parser.add_argument("--resume")
    parser.add_argument("--learning-rate", type=float)
    args = parser.parse_args()
    print(json.dumps(train(args.checkpoint, steps=args.steps, seed=args.seed, resume=args.resume,
                           learning_rate=args.learning_rate), indent=2))
