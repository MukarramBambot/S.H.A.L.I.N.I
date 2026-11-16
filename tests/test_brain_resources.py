import unittest
from unittest.mock import patch

from brain.resources.budget import BudgetExceededError, ResourceBudget
from brain.resources.profiles import get_profile


class ResourceGovernorTests(unittest.TestCase):
    def test_system_headroom_and_background_policy(self):
        eco = ResourceBudget(get_profile("ECO"))
        balanced = ResourceBudget(get_profile("BALANCED"))
        low = {"available": True, "process_ram_mb": 100, "system_available_ram_mb": 192}
        healthy = {**low, "system_available_ram_mb": 700}
        with patch.object(eco.monitor, "snapshot", return_value=low):
            with self.assertRaisesRegex(BudgetExceededError, "System memory pressure"):
                eco.check_memory()
        with patch.object(eco.monitor, "snapshot", return_value=healthy):
            self.assertFalse(eco.can_start_background())
        with patch.object(balanced.monitor, "snapshot", return_value=healthy):
            self.assertTrue(balanced.can_start_background())
            with self.assertRaisesRegex(BudgetExceededError, "RAM budget exceeded"):
                balanced.check_memory(additional_ram_mb=10000)
