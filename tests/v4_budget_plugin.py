"""EXPLICIT test-only synthetic headroom: pytest -p tests.v4_budget_plugin.

Not an automatically discovered conftest/plugin and never imported by production.
Only budget monitor instances are injected; real ResourceMonitor measurements and
native filesystem/process tests stay real. Pressure tests can override snapshot
as usual, so production thresholds and rejection branches are still exercised.
Do not use this fixture to claim hardware/performance/admission acceptance.
"""

import pytest

from brain.resources.budget import ResourceBudget
from tests.v4_doubles import FakeMonitor


@pytest.fixture(autouse=True)
def synthetic_budget_headroom(monkeypatch):
    original = ResourceBudget.__init__

    def initialize(budget, *args, **kwargs):
        original(budget, *args, **kwargs)
        budget.monitor = FakeMonitor()

    monkeypatch.setattr(ResourceBudget, "__init__", initialize)
