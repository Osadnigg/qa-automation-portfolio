"""QA Test Runner: desktop shell over the existing pytest suite.

The pure core (protocol, aggregation, run_state, commands, history, artifacts, pytest_plugin)
must not import Qt, so plain `pytest` keeps working without GUI dependencies.
"""

__version__ = "1.0.0"
