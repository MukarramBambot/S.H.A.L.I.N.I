"""Deterministic, bounded symbolic reasoning engine with provenance and contradiction detection.

Zero eval(), zero dynamic code execution, and untrusted facts never grant tool authority.
"""
from dataclasses import dataclass
import operator
from typing import Any, Dict, Iterable, List, Optional, Tuple

TRUTH_TRUE = "TRUE"
TRUTH_FALSE = "FALSE"
TRUTH_UNKNOWN = "UNKNOWN"
TRUTH_CONFLICTED = "CONFLICTED"

_CMP_OPS = {
    "eq": operator.eq,
    "ne": operator.ne,
    "lt": operator.lt,
    "le": operator.le,
    "gt": operator.gt,
    "ge": operator.ge,
}


@dataclass(frozen=True)
class Fact:
    """Typed symbolic fact with provenance and trust boundary."""

    fact_id: str
    subject: str
    predicate: str
    value: Any
    trusted: bool = False
    revision: int = 1
    source_ref: str = ""


@dataclass(frozen=True)
class Rule:
    """Bounded implication rule: premises -> conclusion."""

    rule_id: str
    premises: Tuple[Tuple[str, str, Any], ...]  # (subject_or_?var, predicate, expected_or_(op, val))
    conclusion: Tuple[str, str, Any]  # (subject_or_?var, predicate, value)
    description: str = ""


@dataclass(frozen=True)
class Conclusion:
    """Explainable symbolic query result; never authorizes execution."""

    subject: str
    predicate: str
    value: Any
    state: str  # TRUE | FALSE | UNKNOWN | CONFLICTED
    supporting_facts: Tuple[str, ...]
    supporting_rules: Tuple[str, ...]
    explanation: str
    trusted_for_auth: bool = False  # Always False: reasoning never grants permissions.


def _is_var(token: Any) -> bool:
    return isinstance(token, str) and token.startswith("?") and len(token) > 1


def _match_value(actual: Any, expected: Any) -> bool:
    if isinstance(expected, tuple) and len(expected) == 2 and expected[0] in _CMP_OPS:
        op_fn = _CMP_OPS[expected[0]]
        try:
            return bool(op_fn(actual, expected[1]))
        except TypeError:
            return False
    return actual == expected


class SymbolicEngine:
    """Bounded forward-chaining symbolic reasoner with cycle and contradiction detection."""

    def __init__(self, *, max_depth: int = 4, max_steps: int = 32):
        if not 1 <= max_depth <= 8 or not 1 <= max_steps <= 128:
            raise ValueError("Invalid symbolic reasoning bounds.")
        self.max_depth = max_depth
        self.max_steps = max_steps
        self._facts: List[Fact] = []
        self._rules: List[Rule] = []

    def add_fact(self, fact: Fact) -> None:
        if type(fact) is not Fact or not fact.fact_id or not fact.subject or not fact.predicate:
            raise ValueError("Invalid symbolic fact.")
        self._facts.append(fact)

    def add_facts(self, facts: Iterable[Fact]) -> None:
        for f in facts:
            self.add_fact(f)

    def add_rule(self, rule: Rule) -> None:
        if type(rule) is not Rule or not rule.rule_id or not rule.premises:
            raise ValueError("Invalid symbolic rule.")
        self._rules.append(rule)

    def _collect_state(self):
        # Map (subject, predicate) -> list of (value, fact_ids, rule_ids)
        assertions: Dict[Tuple[str, str], List[Tuple[Any, Tuple[str, ...], Tuple[str, ...]]]] = {}
        for f in self._facts:
            assertions.setdefault((f.subject, f.predicate), []).append((f.value, (f.fact_id,), ()))

        steps = 0
        seen_derivations = set()

        for _depth in range(self.max_depth):
            added = False
            for rule in self._rules:
                if steps >= self.max_steps:
                    break
                for bindings, used_facts, used_rules in self._match_premises(rule.premises, assertions):
                    steps += 1
                    if steps > self.max_steps:
                        break
                    c_subj, c_pred, c_val = rule.conclusion
                    subj = bindings.get(c_subj, c_subj) if _is_var(c_subj) else c_subj
                    val = bindings.get(c_val, c_val) if _is_var(c_val) else c_val
                    if _is_var(subj) or _is_var(val):
                        continue
                    key = (rule.rule_id, subj, c_pred, repr(val))
                    if key in seen_derivations:
                        continue
                    seen_derivations.add(key)
                    existing = assertions.get((subj, c_pred), [])
                    if not any(v == val for v, _, _ in existing):
                        assertions.setdefault((subj, c_pred), []).append(
                            (val, used_facts, tuple(sorted(set(used_rules) | {rule.rule_id})))
                        )
                        added = True
            if not added or steps >= self.max_steps:
                break
        return assertions

    def _match_premises(
        self,
        premises: Tuple[Tuple[str, str, Any], ...],
        assertions: Dict[Tuple[str, str], List[Tuple[Any, Tuple[str, ...], Tuple[str, ...]]]],
        idx: int = 0,
        bindings: Optional[Dict[str, Any]] = None,
        used_facts: Tuple[str, ...] = (),
        used_rules: Tuple[str, ...] = (),
    ):
        bindings = bindings or {}
        if idx >= len(premises):
            yield bindings, tuple(sorted(set(used_facts))), tuple(sorted(set(used_rules)))
            return

        p_subj, p_pred, p_exp = premises[idx]
        for (subj, pred), entries in list(assertions.items()):
            if pred != p_pred:
                continue
            # Skip conflicted keys as reliable premises
            distinct_vals = {repr(v) for v, _, _ in entries}
            if len(distinct_vals) > 1:
                continue
            next_bindings = dict(bindings)
            if _is_var(p_subj):
                if p_subj in next_bindings and next_bindings[p_subj] != subj:
                    continue
                next_bindings[p_subj] = subj
            elif p_subj != subj:
                continue

            for val, f_ids, r_ids in entries:
                if _is_var(p_exp):
                    b2 = dict(next_bindings)
                    if p_exp in b2 and b2[p_exp] != val:
                        continue
                    b2[p_exp] = val
                elif _match_value(val, p_exp):
                    b2 = next_bindings
                else:
                    continue
                yield from self._match_premises(
                    premises, assertions, idx + 1, b2, used_facts + f_ids, used_rules + r_ids
                )

    def query(self, subject: str, predicate: str, expected: Any = True) -> Conclusion:
        assertions = self._collect_state()
        entries = assertions.get((subject, predicate), [])
        if not entries:
            return Conclusion(
                subject, predicate, None, TRUTH_UNKNOWN, (), (),
                f"No supporting facts or rules for ({subject}, {predicate}).",
                trusted_for_auth=False,
            )

        distinct = []
        all_facts: List[str] = []
        all_rules: List[str] = []
        for val, f_ids, r_ids in entries:
            if val not in distinct:
                distinct.append(val)
            all_facts.extend(f_ids)
            all_rules.extend(r_ids)

        fact_tuple = tuple(sorted(set(all_facts)))
        rule_tuple = tuple(sorted(set(all_rules)))

        if len(distinct) > 1:
            return Conclusion(
                subject, predicate, None, TRUTH_CONFLICTED, fact_tuple, rule_tuple,
                f"Conflicting values for ({subject}, {predicate}): {distinct!r}.",
                trusted_for_auth=False,
            )

        actual = distinct[0]
        matched = _match_value(actual, expected)
        state = TRUTH_TRUE if matched else TRUTH_FALSE
        return Conclusion(
            subject, predicate, actual, state, fact_tuple, rule_tuple,
            f"Derived {actual!r} for ({subject}, {predicate}) -> {state}.",
            trusted_for_auth=False,
        )
