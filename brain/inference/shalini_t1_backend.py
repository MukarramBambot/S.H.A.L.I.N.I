"""CPU autoregressive inference from local SHALINI-T1 research checkpoints."""

import codecs
from threading import Event, RLock
from time import monotonic

from .interface import ContextBudgetError, GenerationResult, InferenceBackend


class T1Backend(InferenceBackend):
    def __init__(self):
        self._lock = RLock()
        self._cancelled = Event()
        self.model = None
        self.config = None
        self.load_seconds = None

    def load(self, model_config):
        from ..transformer.experiment import load_checkpoint

        with self._lock:
            if not model_config.model_path:
                raise ValueError("T1 inference requires a trained checkpoint directory.")
            started = monotonic()
            self.model, self.tokenizer, self.manifest = load_checkpoint(model_config.model_path)
            self.config = model_config
            self.load_seconds = monotonic() - started
        return True

    def _generate(self, messages, options, metrics):
        import tensorflow as tf

        options = options or {}
        timeout = float(options.get("timeout_seconds", 120))
        if not 0 < timeout <= 300:
            raise ValueError("T1 timeout must be in (0, 300] seconds.")
        started = monotonic()
        with self._lock, tf.device("/CPU:0"):
            if self.model is None:
                raise RuntimeError("Load a trained T1 checkpoint first.")
            self._cancelled.clear()
            limit = min(int(options.get("max_tokens", self.config.max_tokens)), self.config.max_tokens)
            if limit < 1:
                raise ValueError("max_tokens must be positive.")
            temperature = float(options.get("temperature", self.config.temperature))
            if not 0 <= temperature <= 5:
                raise ValueError("T1 temperature must be in [0, 5].")
            context_window = min(self.config.context_window, self.model.config.max_context_length)
            for variant, candidate in enumerate((messages, *options.get("context_alternatives", ())[:3])):
                self._check_stop(started, timeout)
                prompt = "\n".join(message["content"] for message in candidate)
                tokens = [self.tokenizer.BOS, *self.tokenizer.encode(prompt)]
                if len(tokens) + limit <= context_window:
                    metrics["context_variant"] = variant
                    break
            else:
                raise ContextBudgetError("T1 prompt and output exceed the context window.")
            metrics.update(prompt=len(tokens), generated=0, reason="length")
            decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
            for _ in range(limit):
                self._check_stop(started, timeout)
                token = self.model.generate_token(tf.constant([tokens], dtype=tf.int32), temperature)
                self._check_stop(started, timeout)
                metrics["generated"] += 1
                metrics.setdefault("first", monotonic() - started)
                if token == self.tokenizer.EOS:
                    metrics["reason"] = "eos"
                    break
                tokens.append(token)
                if token != self.tokenizer.BOS:
                    text = decoder.decode(bytes([token]))
                    if text:
                        yield text
            tail = decoder.decode(b"", final=True)
            if tail:
                yield tail

    def _check_stop(self, started, timeout):
        if self._cancelled.is_set():
            raise RuntimeError("T1 generation cancelled.")
        if monotonic() - started >= timeout:
            raise TimeoutError("T1 generation timed out.")

    def cancel(self):
        self._cancelled.set()

    def generate(self, messages, options=None):
        started = monotonic()
        metrics = {}
        text = "".join(self._generate(messages, options, metrics))
        elapsed = monotonic() - started
        return GenerationResult(
            text, metrics["prompt"], metrics["generated"], metrics["prompt"] + metrics["generated"],
            elapsed, metrics["generated"] / max(elapsed, 0.001), "RESEARCH_TRANSFORMER",
            metrics["reason"], "SHALINI-T1", metrics.get("first"),
            context_variant=metrics["context_variant"],
        )

    def stream(self, messages, options=None):
        yield from self._generate(messages, options, {})

    def unload(self):
        self.cancel()
        with self._lock:
            self.model = None
            self.config = None
        return True

    def health(self):
        return {
            "loaded": self.model is not None, "backend_type": "shalini_t1",
            "execution_mode": "RESEARCH_TRANSFORMER" if self.model is not None else "UNAVAILABLE",
            "model_name": "SHALINI-T1", "cpu_only": True, "load_seconds": self.load_seconds,
        }
