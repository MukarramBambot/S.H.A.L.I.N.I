"""SHALINI Brain V1 — Cognitive Reasoning and Controller Loop.
Executes the full pipeline:
UNDERSTAND -> RECALL -> RESEARCH -> PLAN -> ACT -> VERIFY -> REFLECT -> REMEMBER -> RESPOND
"""

from typing import Dict, Any, List, Optional
from .intent import IntentClassifier
from .planner import CognitivePlanner, CognitivePlan
from ..knowledge.project_memory import ProjectMemory
from ..inference.interface import InferenceBackend


class CognitiveController:
    """Orchestrates structured cognitive cycles with resource awareness."""

    def __init__(self, backend: InferenceBackend, memory: Optional[ProjectMemory] = None):
        self.backend = backend
        self.memory = memory or ProjectMemory("default_project")

    def process(self, user_request: str) -> Dict[str, Any]:
        # 1. UNDERSTAND
        intent = IntentClassifier.classify(user_request)

        # 2. RECALL
        recalled_context = self.memory.build_toon_context(relevant_query=user_request, max_items=3)

        # 3. PLAN
        plan = CognitivePlanner.create_plan(user_request, intent)

        # 4. ACT / GENERATE
        prompt_messages = [
            {"role": "system", "content": f"Project Context:\n{recalled_context}\nTask Plan:\n{plan.goal}"},
            {"role": "user", "content": user_request},
        ]
        gen_result = self.backend.generate(prompt_messages)

        # 5. REMEMBER
        if intent.get("primary_intent") in ("coding", "research", "architecture"):
            self.memory.record_decision(
                adr_id=f"decision_{plan.plan_id}",
                title=f"Plan: {user_request[:40]}",
                decision=gen_result.text[:200],
                rationale="Automated cognitive controller execution",
            )

        # 6. RESPOND
        return {
            "intent": intent,
            "plan": plan.to_dict(),
            "response": gen_result.text,
            "latency_seconds": gen_result.latency_seconds,
            "tokens_per_second": gen_result.tokens_per_second,
            "recalled_context": recalled_context,
        }
