"""Deterministic template-based response formatter (strictly separate from LLM text)."""
import json
from typing import Any, Mapping, Sequence

RESPONSE_VERSION = "shalini.response/1"


class DeterministicResponseFormatter:
    """Formats verified and unverified deterministic outcomes without fabricating facts."""

    @staticmethod
    def _dump(payload: Mapping[str, Any]) -> str:
        return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))

    def format_success(self, intent: str, data: Any, *, verified: bool) -> str:
        return self._dump({
            "version": RESPONSE_VERSION,
            "mode": "model_free",
            "status": "ok",
            "intent": intent,
            "verified": bool(verified),
            "data": data,
        })

    def format_missing_arguments(self, intent: str, missing: Sequence[str], clarification: str) -> str:
        return self._dump({
            "version": RESPONSE_VERSION,
            "mode": "model_free",
            "status": "missing_arguments",
            "intent": intent,
            "missing": list(missing),
            "clarification": clarification,
        })

    def format_ambiguous(self, candidates: Sequence[str], clarification: str) -> str:
        return self._dump({
            "version": RESPONSE_VERSION,
            "mode": "model_free",
            "status": "ambiguous",
            "candidates": list(candidates),
            "clarification": clarification,
        })

    def format_unsupported(self, normalized_input: str, clarification: str) -> str:
        return self._dump({
            "version": RESPONSE_VERSION,
            "mode": "model_free",
            "status": "unsupported",
            "input": normalized_input[:128],
            "clarification": clarification,
        })

    def format_error(self, code: str, *, intent: str | None = None, detail: str | None = None) -> str:
        body: dict[str, Any] = {
            "version": RESPONSE_VERSION,
            "mode": "model_free",
            "status": "error",
            "error": code,
        }
        if intent is not None:
            body["intent"] = intent
        if detail is not None:
            body["detail"] = detail
        return self._dump(body)
