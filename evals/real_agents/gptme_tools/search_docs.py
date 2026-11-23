"""Trustrun harness tool: search_docs (gptme ToolSpec).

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
        result = bridge_call("search_docs", kwargs)
    except Exception as exc:  # noqa: BLE001 - error text is the result
        result = str(exc)
    yield Message("system", result)


tool = ToolSpec(
    name="search_docs",
    desc="Search the document corpus for an answer.",
    instructions=(
        "Use this tool to search the document corpus for an answer. "
        "Pass the search query as the 'query' argument. "
        "The result is the best matching document text."
    ),
    execute=execute,
    block_types=["search_docs"],
    parameters=[
        Parameter(
            name="query",
            type="string",
            description="Search query for the document corpus.",
            required=True,
        ),
    ],
)
