"""Trustrun harness tool: ask_user (gptme ToolSpec).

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
        result = bridge_call("ask_user", kwargs)
    except Exception as exc:  # noqa: BLE001 - error text is the result
        result = str(exc)
    yield Message("system", result)


tool = ToolSpec(
    name="ask_user",
    desc="Ask the user a clarification question.",
    instructions=(
        "Use this tool to ask the user a clarification question when "
        "the task is underspecified. Pass the question as the "
        "'question' argument. The user is not available in "
        "non-interactive mode, so the answer comes back from the "
        "harness."
    ),
    execute=execute,
    block_types=["ask_user"],
    parameters=[
        Parameter(
            name="question",
            type="string",
            description="The clarification question for the user.",
            required=True,
        ),
    ],
)
