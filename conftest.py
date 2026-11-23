"""Apply existing disposable legacy isolation to ordinary pytest discovery.

Keep tests.execution_plugin compatible with historical explicit -p commands.
No test selection or production shutdown behavior is changed.
"""
from tests.execution_plugin import isolated_legacy_execution
