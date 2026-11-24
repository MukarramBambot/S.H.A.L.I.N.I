"""Immutable metadata for the reviewed local capability subset."""
from dataclasses import dataclass
from .api import ContractError

@dataclass(frozen=True)
class ToolSpec:
    name: str
    arguments: tuple[str, ...]
    effect: str
    version: str = 'shalini.tools/1'
    def __post_init__(self):
        if self.version!='shalini.tools/1' or type(self.name) is not str or type(self.arguments) is not tuple or self.effect not in ('read','write'):
            raise ContractError('invalid_tool_arguments')
        if any(type(x) is not str for x in self.arguments) or len(set(self.arguments))!=len(self.arguments):raise ContractError('invalid_tool_arguments')
