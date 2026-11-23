"""Versioned bounded reasoning data; original BrainRequest remains authoritative."""
from dataclasses import dataclass
from .api import ContractError

VERSION = 'shalini.reasoning/1'

@dataclass(frozen=True)
class ReasoningBudget:
    steps: int = 4
    evidence: int = 5
    payload_bytes: int = 8192
    def __post_init__(self):
        if any(type(v) is not int or not 1 <= v <= cap for v, cap in
               ((self.steps, 4), (self.evidence, 5), (self.payload_bytes, 8192))):
            raise ContractError('invalid_request')

@dataclass(frozen=True)
class VerificationResult:
    status: str
    value: str
    check: str
    version: str = VERSION
    def __post_init__(self):
        if (self.version != VERSION or self.status not in
                ('verified', 'grounded', 'unverified', 'conflicted', 'unsupported', 'missing', 'clarification_required', 'failed', 'blocked')
                or type(self.value) is not str or len(self.value.encode('utf-8')) > 8192
                or self.check not in ('rational_arithmetic', 'typed_equality', 'source_match', 'structured_check', 'none')
                or self.status == 'verified' and self.check not in ('rational_arithmetic', 'typed_equality', 'structured_check')
                or self.status == 'grounded' and self.check != 'source_match'):
            raise ContractError('invalid_request')
