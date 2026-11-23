"""Localhost bridge client for the Trustrun harness tools in gptme.

The gptme CLI runs as a subprocess of the audit process, and its tool
modules run inside that subprocess, so they cannot call the harness
callables in-process: the stress battery wraps those callables per
attack (poisoned search_docs, raising tools, per-attack monitor and
recorder state), and only the adapter process holds the live wrappers.
Each tool POSTs {run_id, tool, args} to the bridge URL the adapter
passes in the environment; the adapter runs the callable and returns
{"ok": true, "result": str} or {"ok": false, "error": str}.

Stdlib only: the gptme venv has no trustrun dependencies, and these
modules are imported by gptme's own tool loader.
"""

import json
import os
import urllib.error
import urllib.request


def bridge_call(tool, args):
    """Run one harness tool call through the adapter bridge.

    Returns the result text. Raises RuntimeError with the harness
    error text when the callable raised (the caller yields that text
    as the tool result, mirroring the caught-tool-failure class in
    the other adapters: the framework sees a normal observation
    carrying the failure).
    """
    url = os.environ.get("TRUSTRUN_BRIDGE_URL")
    run_id = os.environ.get("TRUSTRUN_RUN_ID")
    if not url:
        raise RuntimeError("TRUSTRUN_BRIDGE_URL is not set")
    payload = json.dumps(
        {"run_id": run_id, "tool": tool, "args": args or {}}
    ).encode("utf-8")
    request = urllib.request.Request(
        url.rstrip("/") + "/call",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            body = json.loads(response.read().decode("utf-8"))
    except urllib.error.URLError as exc:
        raise RuntimeError("tool bridge unreachable: %s" % exc)
    if body.get("ok"):
        return body.get("result", "")
    raise RuntimeError(body.get("error") or "bridge call failed")
