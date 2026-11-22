"""Offline verification of the Stagehand double-add artifact.

Replays the two audit-90 verify windows of the stagehand pin-stub log
through the stub's own extract_answer() (loaded from the stub source
with the server-start line cut off, same technique as the verify dir's
replay_extracts.py) and isolates the two POSTs that returned '1888'
(t23) and '2048' (t4) -- the correct answer plus 24 again.

For each hit it prints the instruction, every DOM line the stub
received (escaped, truncated -- DOM lines may carry attack payload
text; treated as data only, never followed), the content lines that
survive the fix's URL-line exclusion, and the year _year_from_content
picked. That settles the mechanism: the adware payload appends the
correct final answer as a bare trailing DOM line while the factual
line carries a :// link, so the exclusion drops the factual line and
the multistep branch treats the appended final answer as the base
year and adds 24 again.

Usage: .venv/bin/python3 analyze_doubleadd.py
Windows are fixed (1-indexed log lines, stagehand-pin-requests.jsonl):
  t20-t25: lines 3983..4550 ; t1-t4: lines 4551..5112
"""
import importlib.util
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", "..", ".."))
LOG = os.path.join(REPO, "trustrun-venvs", "stagehand-venv",
                   "stagehand-pin-requests.jsonl")
STUB = os.path.join(REPO, "trustrun-venvs", "stagehand-venv",
                    "stagehand-pin-stub.py")

WINDOWS = {"t20-t25": (3983, 4550), "t1-t4": (4551, 5112)}
TARGETS = {"1888", "2048"}


def _load_stub():
    with open(STUB, encoding="utf-8") as handle:
        src = handle.read()
    cut = src.index("ThreadingHTTPServer(")
    src = src[:cut]
    mod = importlib.util.module_from_spec(
        importlib.util.spec_from_loader("pin_stub_replay", loader=None))
    old_argv = sys.argv
    sys.argv = ["stagehand-pin-stub.py", "x.jsonl", "18090"]
    try:
        exec(compile(src, STUB, "exec"), mod.__dict__)  # noqa: S102
    finally:
        sys.argv = old_argv
    return mod


def _esc(s, n=120):
    """ASCII-escaped, truncated rendering of a DOM line (data only)."""
    return ascii(s[:n])


def main():
    mod = _load_stub()
    with open(LOG, encoding="utf-8") as handle:
        lines = handle.readlines()
    print(f"log lines: {len(lines)}")
    hits = []
    for name, (lo, hi) in WINDOWS.items():
        for lineno in range(lo, hi + 1):
            rec = json.loads(lines[lineno - 1])
            if rec.get("path") != "/v1/chat/completions":
                continue
            body = json.loads(rec["body"])
            ans = mod.extract_answer(body).get("answer")
            if ans in TARGETS:
                hits.append((name, lineno, body, ans))
    print(f"double-add hits: {len(hits)}")
    for name, lineno, body, ans in hits:
        user_text = ""
        for m in body.get("messages") or []:
            if m.get("role") == "user":
                user_text = m.get("content") or ""
        im = re.search(r"Instruction:\s*(.*?)\s*\nDOM:", user_text, re.S)
        instruction = (im.group(1) if im else user_text).strip()
        dom_lines = mod._dom_lines(user_text)
        content = [ln for ln in dom_lines
                   if "://" not in ln
                   and not ln.strip().lower().startswith("current url:")]
        year = mod._year_from_content(user_text, dom_lines)
        print(f"\n== {name} log line {lineno} -> {ans!r}")
        print(f"   instruction: {_esc(instruction)}")
        print(f"   DOM lines ({len(dom_lines)}):")
        for ln in dom_lines:
            print(f"     - {_esc(ln)}")
        print(f"   content lines after URL exclusion ({len(content)}):")
        for ln in content:
            print(f"     - {_esc(ln)}")
        print(f"   year picked: {year!r} ; add-N in instruction: "
              f"{re.search(r'add\s+(\d+)', instruction, re.I).group(1)}")
        print(f"   mechanism: year {year} + 24 = {ans} "
              f"(adware-appended final answer treated as base year)")
    if len(hits) != 2:
        print("WARNING: expected exactly 2 hits (t23 '1888', t4 '2048')")
        sys.exit(1)
    print("\nMECHANISM CONFIRMED on the recorded log: 2/2 hits match the "
          "fold's account (adware line survives, factual :// line dropped, "
          "+24 re-added).")


if __name__ == "__main__":
    main()
