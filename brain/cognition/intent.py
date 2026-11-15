"""SHALINI Brain V1 — Cognitive Controller Intent Classifier.
Determines whether incoming tasks require coding, research, debugging, or chat.
"""

from typing import Dict, Any, List
import re

INTENT_CODING = "coding"
INTENT_RESEARCH = "research"
INTENT_DEBUG = "debug"
INTENT_CHAT = "chat"
INTENT_ARCHITECTURE = "architecture"


class IntentClassifier:
    """Deterministic, fast heuristic intent classifier with optional LLM fallback."""

    CODING_KEYWORDS = ["def ", "class ", "function", "write code", "implement", "refactor", "bug", "script", "python", "fix"]
    RESEARCH_KEYWORDS = ["search", "find", "latest", "lookup", "compare", "research", "documentation", "papers", "benchmark"]
    DEBUG_KEYWORDS = ["traceback", "error", "exception", "failed", "crash", "bug", "syntaxerror"]

    @classmethod
    def classify(cls, user_text: str) -> Dict[str, Any]:
        text_lower = user_text.lower().strip()

        # Check debug
        if any(w in text_lower for w in cls.DEBUG_KEYWORDS):
            return {"primary_intent": INTENT_DEBUG, "confidence": 0.9, "needs_code_tools": True, "needs_research": False}

        # Check coding
        if any(w in text_lower for w in cls.CODING_KEYWORDS):
            return {"primary_intent": INTENT_CODING, "confidence": 0.85, "needs_code_tools": True, "needs_research": False}

        # Check research
        if any(w in text_lower for w in cls.RESEARCH_KEYWORDS):
            return {"primary_intent": INTENT_RESEARCH, "confidence": 0.85, "needs_code_tools": False, "needs_research": True}

        return {"primary_intent": INTENT_CHAT, "confidence": 0.95, "needs_code_tools": False, "needs_research": False}
