"""Opt-in deterministic claims over the existing admitted memory/Core service.

/reason accepts version and 1..4 independent steps. No recursive/generated plan,
side effects, implicit tool selection, or model certification. Ordinary text uses
MemoryCore's existing T1 path and remains unverified.
"""
from dataclasses import asdict
from fractions import Fraction
import json
import operator
import re

from brain.contracts import BrainResponse, ContractError, ErrorInfo, StreamEvent
from brain.contracts.reasoning import VERSION, ReasoningBudget, VerificationResult
from brain.contracts.memory import MemoryQuery, ERRORS, require_memory_admission
from brain.knowledge.context_service import MemoryCore
from brain.knowledge.context_store import canonical

_NUMBER = r'[+-]?\d{1,24}(?:\.\d{1,12})?'
_EXPRESSION = re.compile(rf'({_NUMBER})\s*([+*/-])\s*({_NUMBER})', re.ASCII)
_OPS = {'+': operator.add, '-': operator.sub, '*': operator.mul, '/': operator.truediv}

def calculate(expression):
    if type(expression) is not str or len(expression) > 100:
        raise ContractError('invalid_request')
    match = _EXPRESSION.fullmatch(expression.strip())
    if not match: raise ContractError('invalid_request')
    left, symbol, right = match.groups()
    try: return str(_OPS[symbol](Fraction(left), Fraction(right)))
    except ZeroDivisionError as exc: raise ContractError('invalid_request') from exc

class ReasoningCore(MemoryCore):
    budget = ReasoningBudget()

    def _reason(self, request):
        self._check(request)
        if len(request.content.encode('utf-8')) > self.budget.payload_bytes:
            raise ContractError('invalid_request')
        def reject_constant(value): raise ValueError('nonfinite JSON')
        try: plan = json.loads(request.content[8:], parse_constant=reject_constant)
        except (ValueError, RecursionError) as exc: raise ContractError('invalid_request') from exc
        if (type(plan) is not dict or set(plan) != {'version', 'steps'} or plan['version'] != VERSION
                or type(plan['steps']) is not list or not 1 <= len(plan['steps']) <= self.budget.steps):
            raise ContractError('invalid_request')
        results = []; dependencies = {}; evidence = []
        fields = {'calculate': {'op', 'expression'}, 'equal': {'op', 'left', 'right'},
                  'quote': {'op', 'id'}, 'lookup': {'op', 'query'}}
        for step in plan['steps']:
            self._check(request)
            if type(step) is not dict or type(step.get('op')) is not str:
                raise ContractError('invalid_request')
            op = step['op']
            if op not in fields:
                results.append(asdict(VerificationResult('unsupported', '', 'none'))); break
            if set(step) != fields[op]: raise ContractError('invalid_request')
            if op == 'calculate':
                result = VerificationResult('verified', calculate(step['expression']), 'rational_arithmetic')
            elif op == 'equal':
                # Bounded canonical JSON equality distinguishes booleans/numbers and ignores key order.
                result = VerificationResult('verified', str(canonical(step['left']) == canonical(step['right'])).lower(), 'typed_equality')
            else:
                if op == 'quote':
                    try: records = [(self.store.get(request, step['id'], lambda:self._check(request)), 'exact-id')]
                    except ContractError as exc:
                        if exc.code not in ('memory_not_found', 'memory_expired'): raise
                        records = []
                else:
                    records = [(x.record, x.method) for x in self.store.search(request, MemoryQuery(step['query']), lambda:self._check(request))]
                if len(evidence) + len(records) > self.budget.evidence:
                    raise ContractError('memory_capacity_exceeded')
                for record, method in records:
                    if record.category != 'explicit': raise ContractError('memory_access_denied')
                    dependencies[record.record_id] = record.revision
                    evidence.append({'record': asdict(record), 'method': method, 'trust': 'untrusted_source'})
                if not records: result = VerificationResult('missing', '', 'none')
                elif len({r.content for r, _ in records}) > 1:
                    # Conservative ambiguity, never claim semantic contradiction detection.
                    result = VerificationResult('conflicted', 'Multiple distinct source values; clarify the record ID.', 'none')
                else: result = VerificationResult('grounded', records[0][0].content, 'source_match')
            results.append(asdict(result))
        self._check(request)
        self.store.validate_dependencies(request, tuple(dependencies.items()), lambda:self._check(request))
        value = canonical({'version': VERSION, 'results': results, 'evidence': evidence})
        if len(value.encode('utf-8')) > self.budget.payload_bytes: raise ContractError('memory_capacity_exceeded')
        self._check(request)
        verified = all(x['status'] == 'verified' for x in results)
        return BrainResponse(request.metadata, 'completed', value, 'verified' if verified else 'unverified')

    def stream(self, request):
        require_memory_admission(request)
        if not request.content.startswith('/reason '):
            yield from super().stream(request)
            return
        yield StreamEvent(request.metadata, 0, 'started')
        try: response = self._reason(request)
        except Exception as exc:
            code = exc.code if isinstance(exc, ContractError) and exc.code in ERRORS | {'invalid_request'} else 'backend_failure'
            status = code if code in ('cancelled', 'deadline_exceeded') else 'failed'
            response = BrainResponse(request.metadata, status, error=ErrorInfo(code))
        yield StreamEvent(request.metadata, 1, response.status if response.status != 'failed' else 'failed', response=response)
