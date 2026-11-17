"""Supervise a single local CPU-only llama.cpp server."""

from collections import deque
from contextlib import closing, contextmanager
from http.client import HTTPConnection, HTTPException
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
from threading import Lock, RLock, Thread, Timer
from time import monotonic, sleep
import weakref

from .interface import ContextBudgetError, GenerationResult, InferenceBackend, ModelConfig
from .model_manager import GGUFModelManager


class LlamaBackendError(RuntimeError):
    pass


def _stop_process(process, job=None):
    try:
        if process.poll() is None:
            process.kill()
        process.wait(timeout=5)
    finally:
        if job is not None:
            job.close()


def _drain_log(pipe, lines):
    with pipe:
        for line in pipe:
            lines.append(line.strip()[-1000:])


class LlamaBackend(InferenceBackend):
    """Use a trusted llama-server binary with a local instruction-tuned GGUF."""

    def __init__(self, executable="llama-server"):
        self.executable = executable
        self.config = None
        self._process = None
        self._cleanup = None
        self._lock = RLock()
        self._interrupt_lock = Lock()
        self._active = None
        self._cancelled = None
        self._port = None
        self._key = None
        self.load_seconds = None
        self._model_version = None

    def load(self, model_config: ModelConfig) -> bool:
        with self._lock:
            if self._active is not None:
                raise LlamaBackendError("Close the current token stream before reloading.")
            self._unload()
            self.load_seconds = None
            executable = shutil.which(self.executable)
            if not executable:
                raise LlamaBackendError("Set SHALINI_LLAMA_SERVER to a local llama-server executable.")
            if not model_config.model_path:
                raise LlamaBackendError("Set SHALINI_GGUF_MODEL to a local instruction-tuned GGUF file.")
            model = Path(model_config.model_path).resolve()
            cancellation = model_config.extra_params.get("load_cancelled")
            if cancellation is not None and cancellation.is_set():
                raise LlamaBackendError("Local model startup cancelled.")
            try:
                GGUFModelManager.validate_for_inference(model, model_config.extra_params.get("sha256"))
                stat = model.stat()
                identity = model_config.extra_params.get("sha256") or f"local:{stat.st_size}:{stat.st_mtime_ns}"
            except (OSError, ValueError) as exc:
                raise LlamaBackendError(str(exc)) from exc
            if not 0 < model_config.max_tokens < model_config.context_window:
                raise ValueError("The output limit must be positive and smaller than the context window.")
            threads = int(model_config.extra_params.get("n_threads", 4))
            if threads < 1:
                raise ValueError("n_threads must be positive.")
            batch = int(model_config.extra_params.get("batch_size", 256))
            if not 1 <= batch <= 512:
                raise ValueError("llama.cpp batch size must be in [1, 512].")
            timeout = float(model_config.extra_params.get("load_timeout_seconds", 120))
            if not 0 < timeout <= 1800:
                raise ValueError("load_timeout_seconds must be in (0, 1800].")

            with socket.socket() as port_probe:
                port_probe.bind(("127.0.0.1", 0))
                self._port = port_probe.getsockname()[1]
            self._key = secrets.token_urlsafe()
            # Keep external llama.cpp settings from overriding the local-only configuration.
            env = {key: value for key, value in os.environ.items() if not key.upper().startswith(("LLAMA_", "GGML_"))}
            env["LLAMA_API_KEY"] = self._key
            command = [
                str(Path(executable).resolve()), "--model", str(model), "--offline",
                "--host", "127.0.0.1", "--port", str(self._port), "--no-webui",
                "--n-gpu-layers", "0", "--parallel", "1", "--threads", str(threads),
                "--threads-batch", str(threads), "--ctx-size", str(model_config.context_window),
                "--no-context-shift", "--batch-size", str(batch), "--jinja", "--check-tensors",
            ]
            log = deque(maxlen=20)
            start = monotonic()
            try:
                if cancellation is not None and cancellation.is_set():
                    raise LlamaBackendError("Local model startup cancelled.")
                self._process = subprocess.Popen(
                    command, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace",
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                self._cleanup = weakref.finalize(self, _stop_process, self._process)
                if os.name == "nt":
                    from .windows_job import KillOnCloseJob

                    job = KillOnCloseJob(int(self._process._handle))
                    self._cleanup.detach()
                    self._cleanup = weakref.finalize(self, _stop_process, self._process, job)
                reader = Thread(target=_drain_log, args=(self._process.stderr, log), daemon=True)
                reader.start()
                while self._process.poll() is None and monotonic() - start < timeout:
                    if cancellation is not None and cancellation.is_set():
                        raise LlamaBackendError("Local model startup cancelled.")
                    try:
                        headers = {"Authorization": f"Bearer {self._key}"}
                        with closing(HTTPConnection("127.0.0.1", self._port, timeout=0.5)) as conn:
                            conn.request("GET", "/props", headers=headers)
                            with conn.getresponse() as response:
                                if response.status == 200 and self._process.poll() is None:
                                    if not json.load(response).get("chat_template"):
                                        raise LlamaBackendError("Use an instruct model with an embedded chat template.")
                                    self.config = model_config
                                    self._model_version = identity
                                    self.load_seconds = monotonic() - start
                                    return True
                    except (OSError, HTTPException):
                        pass
                    sleep(0.1)
                if self._process.poll() is not None:
                    reader.join(timeout=0.5)
                details = "\n".join(tuple(log)[-8:])
                raise LlamaBackendError(f"llama-server did not become ready. Check the binary and GGUF.\n{details}")
            except BaseException as exc:
                self._unload()
                if isinstance(exc, (OSError, ValueError)):
                    raise LlamaBackendError(f"Could not start llama-server: {exc}") from exc
                raise

    @contextmanager
    def _post(self, route, payload, timeout):
        with closing(HTTPConnection("127.0.0.1", self._port, timeout=timeout)) as conn:
            conn.request("POST", route, json.dumps(payload), {
                "Authorization": f"Bearer {self._key}", "Content-Type": "application/json",
            })
            with conn.getresponse() as response:
                if response.status != 200:
                    details = response.read(2048).decode("utf-8", errors="replace")
                    raise LlamaBackendError(f"llama-server {route} returned HTTP {response.status}: {details}")
                yield response

    def tokenize(self, text: str) -> list[int]:
        """Return raw text IDs using the currently loaded model's tokenizer."""
        with self._lock:
            if not self.health()["loaded"] or self._active is not None:
                raise LlamaBackendError("Token counting requires an idle, loaded llama-server.")
            with self._post("/tokenize", {"content": text, "add_special": False, "parse_special": False}, 10) as response:
                return json.load(response)["tokens"]

    def _complete(self, messages, options, metrics):
        options = options or {}
        timeout = float(options.get("timeout_seconds", 120))
        if not 0 < timeout <= 1800:
            raise ValueError("timeout_seconds must be in (0, 1800].")
        with self._lock:
            if not self.health()["loaded"]:
                raise LlamaBackendError("llama-server is unavailable. Load the GGUF before generating.")
            config = self.config
            metrics["model_name"] = config.model_name
            metrics["model_version"] = self._model_version
            limit = min(int(options.get("max_tokens", config.max_tokens)), config.max_tokens)
            if limit < 1:
                raise ValueError("max_tokens must be positive.")
            with self._interrupt_lock:
                if self._active is not None:
                    raise LlamaBackendError("Close the current token stream before starting another request.")
                request = object()
                self._active = request
                self._cancelled = None
            timer = Timer(timeout, self._interrupt, args=(request, "timed out"))
            timer.daemon = True
            timer.start()
            completed = False
            started_generation = False
            started_at = monotonic()
            try:
                for variant, candidate in enumerate((messages, *options.get("context_alternatives", ())[:3])):
                    # Bound data sent to the tokenizer separately from the actual token budget.
                    if sum(len(message["content"]) for message in candidate) > config.context_window * 32:
                        continue
                    with self._post("/apply-template", {"messages": candidate}, timeout) as response:
                        prompt = json.load(response)["prompt"]
                    with self._post("/tokenize", {"content": prompt, "add_special": True}, timeout) as response:
                        tokens = json.load(response)["tokens"]
                    if len(tokens) + limit <= config.context_window:
                        metrics["context_variant"] = variant
                        break
                else:
                    raise ContextBudgetError("The templated prompt and output exceed the context window.")

                started_generation = True
                check_resources = options.get("check_resources")
                next_check = monotonic() + 0.5
                with self._post("/completion", {
                    "prompt": tokens, "n_predict": limit, "stream": True,
                    "cache_prompt": options.get("cache_prompt", True),
                    "temperature": options.get("temperature", config.temperature),
                    "top_p": config.top_p, "top_k": config.top_k,
                    "stop": options.get("stop", config.stop_sequences),
                }, timeout) as response:
                    for line in response:
                        if check_resources is not None and monotonic() >= next_check:
                            check_resources()
                            next_check = monotonic() + 0.5
                        if line.startswith(b"data:"):
                            data = json.loads(line[5:].strip())
                            if "error" in data:
                                raise LlamaBackendError(str(data["error"]))
                            if data.get("content"):
                                metrics.setdefault("first_token_seconds", monotonic() - started_at)
                                yield data["content"]
                            if data.get("stop"):
                                metrics.update(data)
                                completed = True
                                break
                if not completed or self._cancelled:
                    raise LlamaBackendError("llama-server closed the stream before generation finished.")
            except (OSError, HTTPException, ValueError, KeyError, LlamaBackendError) as exc:
                if self._cancelled:
                    raise LlamaBackendError(f"Generation {self._cancelled}. Reload the model to continue.") from exc
                if isinstance(exc, (json.JSONDecodeError, OSError, HTTPException, KeyError)):
                    raise LlamaBackendError(f"Invalid or interrupted llama-server response: {exc}") from exc
                raise
            finally:
                timer.cancel()
                timer.join()
                with self._interrupt_lock:
                    self._active = None
                    interrupted = self._cancelled
                if interrupted or (started_generation and not completed):
                    self._unload()
                if interrupted and completed:
                    raise LlamaBackendError(f"Generation {interrupted}. Reload the model to continue.")

    def _interrupt(self, request, reason):
        with self._interrupt_lock:
            process = self._process
            if request is None or request is not self._active or process is None or process.poll() is not None:
                return
            self._cancelled = reason
            try:
                process.kill()
            except OSError:
                if process.poll() is None:
                    raise

    def cancel(self):
        """Stop an active request from another thread and release the model."""
        self._interrupt(self._active, "cancelled")

    def generate(self, messages, options=None) -> GenerationResult:
        start = monotonic()
        metrics = {}
        text = "".join(self._complete(messages, options, metrics))
        timings = metrics.get("timings", {})
        generated = metrics["tokens_predicted"]
        prompt = metrics["tokens_evaluated"]
        latency = monotonic() - start
        return GenerationResult(
            text=text, prompt_tokens=prompt, completion_tokens=generated,
            total_tokens=prompt + generated, latency_seconds=latency,
            tokens_per_second=timings.get("predicted_per_second", generated / max(latency, 0.001)),
            execution_mode="GGUF_NEURAL", finish_reason=metrics.get("stop_type", "stop"),
            model_name=metrics["model_name"], first_token_seconds=metrics.get("first_token_seconds"),
            prompt_tokens_per_second=timings.get("prompt_per_second"),
            context_variant=metrics["context_variant"],
            requested_backend="qwen", actual_backend="llama_server", model_version=metrics["model_version"],
        )

    def stream(self, messages, options=None):
        yield from self._complete(messages, options, {})

    def _unload(self):
        if self._cleanup is not None:
            self._cleanup()
        self._process = None
        self._cleanup = None
        self.config = None

    def unload(self) -> bool:
        self.cancel()
        if self._active is not None:
            # A generator can be suspended in its caller. The process has
            # stopped and the generator will reap it when closed or resumed.
            return True
        with self._lock:
            self._unload()
        return True

    def health(self):
        process, config = self._process, self.config
        loaded = config is not None and process is not None and process.poll() is None
        return {
            "loaded": loaded, "backend_type": "llama_server", "cpu_only": True,
            "execution_mode": "GGUF_NEURAL" if loaded else "UNAVAILABLE",
            "model_name": config.model_name if config else None,
            "model_version": self._model_version if config else None,
            "threads": config.extra_params.get("n_threads", 4) if config else None,
            "context": config.context_window if config else None,
            "batch_size": config.extra_params.get("batch_size", 256) if config else None,
            "pid": process.pid if loaded else None, "load_seconds": self.load_seconds,
        }
