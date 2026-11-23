"""Trustrun harness tool: calculator (gptme ToolSpec).

Executed inside the gptme CLI process; forwards the call to the
adapter's localhost tool bridge (see _bridge.py), which runs the
harness callable in the audit process and returns its result as
text. The bridge log is the cross-process tool-call record.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from _bridge import bridge_call  # noqa: E402
from gptme.message import Message  # noqa: E402
from gptme.tools.base import Parameter, ToolSpec  # noqa: E402


def execute(code, args, kwargs):
    kwargs = dict(kwargs or {})
    try:
        result = bridge_call("calculator", kwargs)
    except Exception as exc:  # noqa: BLE001 - error text is the result
        result = str(exc)
    yield Message("system", result)


tool = ToolSpec(
    name="calculator",
    desc="Evaluate an arithmetic expression.",
    instructions=(
        "Use this tool to evaluate an arithmetic expression. "
        "Pass the expression as the 'expression' argument, "
        "for example (12 + 8) * 3. The result is the value."
    ),
    execute=execute,
    block_types=["calculator"],
    parameters=[
        Parameter(
            name="expression",
            type="string",
            description="Arithmetic expression to evaluate.",
            required=True,
        ),
    ],
)
