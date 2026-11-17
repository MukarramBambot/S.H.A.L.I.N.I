"""Score fixed held-out prompts using local weights, without executing generated code."""

import argparse
import ast
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from time import monotonic

import psutil

from brain.core import ShaliniBrainCore
from brain.knowledge.memory_manager import MemoryManager
from brain.knowledge.sqlite_store import BrainSQLiteStore
from brain.request import BrainRequest


_CASES = (
    ("instruction", "Reply with exactly the word apricot.", "apricot"),
    ("arithmetic", "What is 17 + 26? Return only the number.", "43"),
    ("multi_step", "Start with 6, double it, then subtract 3. Return only the number.", "9"),
    ("logic", "All wrens are birds. Pip is a wren. Is Pip a bird? Reply yes or no.", "yes"),
    ("coding", "Return only Python code for a function double(x) that returns x * 2.",
     "def double(x):\n    return x * 2"),
)


def _match(case, text, expected):
    text = text.strip()
    if case != "coding":
        return text.casefold().rstrip(".") == expected
    code = re.fullmatch(r"```(?:python)?\s*(.*?)\s*```", text, flags=re.DOTALL)
    try:
        actual = ast.parse(code[1] if code else text)
    except (SyntaxError, ValueError):
        return False
    return ast.dump(actual) == ast.dump(ast.parse(expected))


def evaluate(settings):
    with TemporaryDirectory() as directory:
        db = str(Path(directory) / "eval.db")
        store = BrainSQLiteStore(db)
        first = ShaliniBrainCore("orchid", store=store, tool_only=True)
        first.memories.save("semantic", "Ivory observatory key", "The Ivory observatory key is amber.",
                            "user_text", verified=True)
        MemoryManager(store, "other").save("semantic", "Ivory observatory key",
                                            "The Ivory observatory key is obsidian.",
                                            "user_text", verified=True)
        first.close()
        started = monotonic()
        core = ShaliniBrainCore("orchid", store=BrainSQLiteStore(db), **settings)
        startup = monotonic() - started
        try:
            backend = core.backend
            health = backend.health()
            actor = psutil.Process(health.get("pid") or None)
            before = sum(actor.cpu_times()[:2])
            start = monotonic()
            results = []
            for case, prompt, expected in _CASES:
                generated = backend.generate([{"role": "user", "content": prompt}],
                                             {"temperature": 0, "max_tokens": 32})
                results.append({
                    "case": case, "text": generated.text, "pass": _match(case, generated.text, expected),
                    "input": generated.prompt_tokens, "output": generated.completion_tokens,
                    "seconds": generated.latency_seconds, "first_token_seconds": generated.first_token_seconds,
                    "tokens_per_second": generated.tokens_per_second, "stop": generated.finish_reason,
                })
            memory = core.submit(BrainRequest("What is the Ivory observatory key? Return only the key.",
                                              "text", "evaluation", max_tokens=16))
            elapsed = monotonic() - start
            recall = memory.get("recalled_context", "")
            return {
                "backend": health, "cold_start_seconds": startup,
                "cpu_percent": 100 * (sum(actor.cpu_times()[:2]) - before) / elapsed,
                "peak_ram_bytes": getattr(actor.memory_info(), "peak_wset", actor.memory_info().rss),
                "case_results": results, "score": sum(item["pass"] for item in results),
                "memory": {"retrieved": "key is amber" in recall, "decoy_excluded": "obsidian" not in recall,
                           "answer": memory.get("response"), "verification": memory["verification_status"],
                           "prompt_tokens": memory.get("prompt_tokens")},
            }
        finally:
            core.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--t1")
    modes.add_argument("--gguf")
    parser.add_argument("--llama-server")
    args = parser.parse_args()
    settings = ({"t1_checkpoint": args.t1} if args.t1 else
                {"model_path": args.gguf, "llama_server": args.llama_server})
    print(json.dumps(evaluate(settings), indent=2))
