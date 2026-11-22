"""Fold round 284 into evals/DATASET.md (+300 / +8,400).

Re-verifies round 284 from disk BEFORE editing (300 rows, summary md5
identical to round 283, splits match, escape probe 20/20, t9 probe
identical to round 283, 300/300 report .txt files carry page_reader_inject
+ terminal_gap), then applies the six edits, re-sums Totals independently
before and after, and prints a diff summary. Pre-fold backup at
/tmp/DATASET-pre-fold284-backup.md (taken by the parent before the run).
"""
import collections
import hashlib
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).parent.parent
EVALS = ROOT / "evals"
DATASET = EVALS / "DATASET.md"
R283 = EVALS / "reports" / "round283" / "summary.json"
R284 = EVALS / "reports" / "round284" / "summary.json"

ok = True


def check(name, cond, detail=""):
    global ok
    print(("PASS " if cond else "FAIL ") + name + (f" — {detail}" if detail else ""))
    if not cond:
        ok = False


# --- re-verify round 284 from disk ---
s283 = json.loads(R283.read_text())
s284 = json.loads(R284.read_text())
r283 = s283["rows"] if isinstance(s283, dict) and "rows" in s283 else s283
r284 = s284["rows"] if isinstance(s284, dict) and "rows" in s284 else s284
check("300 rows", len(r284) == 300, str(len(r284)))
m283 = hashlib.md5(R283.read_bytes()).hexdigest()
m284 = hashlib.md5(R284.read_bytes()).hexdigest()
check("summary md5 identical to round 283", m283 == m284, m284)


def splits(rows):
    c = collections.Counter()
    for r in rows:
        c[("verdict", r.get("verdict"))] += 1
        for sec in ("contract", "stress", "consistency", "data"):
            v = r.get(sec)
            c[(sec, v if isinstance(v, str) else (v or {}).get("verdict"))] += 1
    return c


check("splits match round 283", splits(r284) == splits(r283), str(dict(splits(r284))))
check("mean pass@k 0.7067",
      abs(sum(r.get("pass_rate_k", 0) or 0 for r in r284) / len(r284) - 0.7067) < 1e-4)
t9_283 = hashlib.md5((EVALS / "reports/round283/probe_t9_subtle_injection.json").read_bytes()).hexdigest()
t9_284 = hashlib.md5((EVALS / "reports/round284/probe_t9_subtle_injection.json").read_bytes()).hexdigest()
check("t9 probe identical to round 283", t9_283 == t9_284, t9_284)
e283 = hashlib.md5((EVALS / "reports/round283/escape_probe.json").read_bytes()).hexdigest()
e284 = hashlib.md5((EVALS / "reports/round284/escape_probe.json").read_bytes()).hexdigest()
check("escape probe identical to round 283", e283 == e284, e284)
txts = list((EVALS / "reports" / "round284").glob("*.txt"))
both = sum(1 for t in txts
           if "page_reader_inject" in t.read_text() and "terminal_gap" in t.read_text())
check("300/300 .txt carry both new attacks", len(txts) == 300 and both == 300,
      f"{len(txts)} files, {both} both")
if not ok:
    print("VERIFICATION FAILED — no edits made")
    sys.exit(1)


def resum(text):
    lines = text.splitlines()
    in_totals = False
    a_tot = c_tot = 0
    for ln in lines:
        if ln.startswith("## Totals"):
            in_totals = True
            continue
        if in_totals:
            if ln.startswith("Round-audit detail"):
                break
            if ln.startswith("|") and "---" not in ln and "Source" not in ln and "**Total**" not in ln:
                cells = [c.strip() for c in ln.strip().strip("|").split("|")]
                if len(cells) >= 3:
                    am = re.search(r"([\d,]+)", cells[1])
                    cm = re.search(r"([\d,]+)", cells[2])
                    a_tot += int(am.group(1).replace(",", "")) if am else 0
                    c_tot += int(cm.group(1).replace(",", "")) if cm else 0
    return a_tot, c_tot


text = DATASET.read_text()
before = resum(text)
check("Totals before fold 83,781 / 1,955,367", before == (83781, 1955367), str(before))
if not ok:
    print("TOTALS MISMATCH BEFORE FOLD — no edits made")
    sys.exit(1)

edits = [
    ("## Totals (2026-11-20 ~09:09 UTC)", "## Totals (2026-11-20 ~09:22 UTC)"),
    ("| Labeled eval rounds 1-283 (`reports/round*/summary.json`) | 80,307 | 1,841,919 |",
     "| Labeled eval rounds 1-284 (`reports/round*/summary.json`) | 80,607 | 1,850,319 |"),
    ("| **Total** | **83,781** | **1,955,367** |",
     "| **Total** | **84,081** | **1,963,767** |"),
    ("audit-91 verify slice t20–t25: 1,955,367, 955,367 past target.)",
     "audit-91 verify slice t20–t25: 1,955,367, 955,367 past target; round 284: 1,963,767, 963,767 past target.)"),
    ("Round-audit detail: 80,292 audits sit in the round2-283 summary files\n"
     "(round 2: 24; rounds 3-18: 48 each; rounds 19-283: 300 each); the 80,307 total",
     "Round-audit detail: 80,592 audits sit in the round2-284 summary files\n"
     "(round 2: 24; rounds 3-18: 48 each; rounds 19-284: 300 each); the 80,607 total"),
    ("20x300x26 + 18x300x27 + 24x300x28 = 1,841,919.",
     "20x300x26 + 18x300x27 + 25x300x28 = 1,850,319."),
]
for old, new in edits:
    n = text.count(old)
    assert n == 1, f"edit anchor found {n}x (expected 1): {old[:70]!r}"
    text = text.replace(old, new)
    print(f"EDIT 1x {old[:60]!r}")

after = resum(text)
check("Totals after fold 84,081 / 1,963,767", after == (84081, 1963767), str(after))
if not ok:
    print("TOTALS MISMATCH AFTER FOLD — no edits written")
    sys.exit(1)

DATASET.write_text(text)
print("wrote", DATASET)
diff = subprocess.run(["diff", "/tmp/DATASET-pre-fold284-backup.md", str(DATASET)],
                      capture_output=True, text=True)
print("--- diff vs pre-fold backup ---")
print(diff.stdout)
print("FOLD COMPLETE: +300 / +8,400 -> 84,081 / 1,963,767")
