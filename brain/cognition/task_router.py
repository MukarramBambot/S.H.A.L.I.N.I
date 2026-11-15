"""Route exact arithmetic and classify requests for the local Brain Core."""

from dataclasses import dataclass
from decimal import Decimal, DivisionByZero, InvalidOperation, localcontext
import operator
import re

from .intent import IntentClassifier


_OPERATIONS = {"+": operator.add, "-": operator.sub, "*": operator.mul, "/": operator.truediv}
_NUMBER = r"[+-]?\d{1,24}(?:\.\d{1,12})?"
_CALCULATION = re.compile(rf"(?:calculate\s+)?({_NUMBER})\s*([+*/-])\s*({_NUMBER})\s*\??", re.I | re.ASCII)
_UNAVAILABLE = re.compile(
    r"^(?:please\s+)?(?:send\s+(?:an?\s+)?(?:email|message)|"
    r"transfer\s+(?:money|funds)|place\s+(?:an?\s+)?order|"
    r"schedule\s+(?:an?\s+)?(?:reminder|appointment))\b", re.I,
)


@dataclass(frozen=True)
class TaskRoute:
    kind: str
    intent: dict
    response: str | None = None


def route_task(prompt: str, *, interpret_tool_result: bool = False) -> TaskRoute:
    text = prompt.strip()
    intent = IntentClassifier.classify(text)
    if _UNAVAILABLE.match(text):
        return TaskRoute("unsupported", intent, "This Brain Core cannot carry out that action.")
    if not interpret_tool_result:
        match = _CALCULATION.fullmatch(text)
        if match:
            left, symbol, right = match.groups()
            try:
                with localcontext() as context:
                    context.prec = 80
                    result = _OPERATIONS[symbol](Decimal(left), Decimal(right))
                answer = format(result, "f")
                if "." in answer:
                    answer = answer.rstrip("0").rstrip(".")
            except (DivisionByZero, InvalidOperation):
                answer = "Division by zero is undefined."
            return TaskRoute("deterministic", intent, answer)
    if intent["needs_code_tools"]:
        kind = "complex" if re.search(r"\b(?:and\s+then|then\s+run|then\s+test)\b", text, re.I) else "coding"
        return TaskRoute(kind, intent)
    return TaskRoute("language", intent)
