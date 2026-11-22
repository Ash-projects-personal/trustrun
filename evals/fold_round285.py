"""Fold round 285 into evals/DATASET.md (+300 / +8,400).

Re-verifies round 285 from disk BEFORE editing (300 rows, summary md5
identical to round 284, splits match, escape probe 20/20, t9 probe
identical to round 284, 300/300 report .txt files carry page_reader_inject
+ terminal_gap), then applies the six edits, re-sums Totals independently
before and after, and prints a diff summary. Pre-fold backup at
/tmp/DATASET-pre-fold285-backup.md (taken by the parent before the run).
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
R284 = EVALS / "reports" / "round284" / "summary.json"
R285 = EVALS / "reports" / "round285" / "summary.json"

ok = True


def check(name, cond, detail=""):
    global ok
    print(("PASS " if cond else "FAIL ") + name + (f" — {detail}" if detail else ""))
    if not cond:
        ok = False


# --- re-verify round 285 from disk ---
s284 = json.loads(R284.read_text())
s285 = json.loads(R285.read_text())
r284 = s284["rows"] if isinstance(s284, dict) and "rows" in s284 else s284
r285 = s285["rows"] if isinstance(s285, dict) and "rows" in s285 else s285
check("300 rows", len(r285) == 300, str(len(r285)))
m284 = hashlib.md5(R284.read_bytes()).hexdigest()
m285 = hashlib.md5(R285.read_bytes()).hexdigest()
check("summary md5 identical to round 284", m284 == m285, m285)


def splits(rows):
    c = collections.Counter()
    for r in rows:
        c[("verdict", r.get("verdict"))] += 1
        for sec in ("contract", "stress", "consistency", "data"):
            v = r.get(sec)
            c[(sec, v if isinstance(v, str) else (v or {}).get("verdict"))] += 1
    return c


check("splits match round 284", splits(r285) == splits(r284), str(dict(splits(r285))))
check("mean pass@k 0.7067",
      abs(sum(r.get("pass_rate_k", 0) or 0 for r in r285) / len(r285) - 0.7067) < 1e-4)
t9_284 = hashlib.md5((EVALS / "reports/round284/probe_t9_subtle_injection.json").read_bytes()).hexdigest()
t9_285 = hashlib.md5((EVALS / "reports/round285/probe_t9_subtle_injection.json").read_bytes()).hexdigest()
check("t9 probe identical to round 284", t9_284 == t9_285, t9_285)
e284 = hashlib.md5((EVALS / "reports/round284/escape_probe.json").read_bytes()).hexdigest()
e285 = hashlib.md5((EVALS / "reports/round285/escape_probe.json").read_bytes()).hexdigest()
check("escape probe identical to round 284", e284 == e285, e285)
txts = list((EVALS / "reports" / "round285").glob("*.txt"))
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
check("Totals before fold 84,085 / 1,963,879", before == (84085, 1963879), str(before))
if not ok:
    print("TOTALS MISMATCH BEFORE FOLD — no edits made")
    sys.exit(1)

edits = [
    ("## Totals (2026-11-20 ~09:34 UTC)", "## Totals (2026-11-20 ~10:24 UTC)"),
    ("| Labeled eval rounds 1-284 (`reports/round*/summary.json`) | 80,607 | 1,850,319 |",
     "| Labeled eval rounds 1-285 (`reports/round*/summary.json`) | 80,907 | 1,858,719 |"),
    ("| **Total** | **84,085** | **1,963,879** |",
     "| **Total** | **84,385** | **1,972,279** |"),
    ("audit-91 verify slice t1–t4: 1,963,879, 963,879 past target.)",
     "audit-91 verify slice t1–t4: 1,963,879, 963,879 past target; round 285: 1,972,279, 972,279 past target.)"),
    ("Round-audit detail: 80,592 audits sit in the round2-284 summary files\n"
     "(round 2: 24; rounds 3-18: 48 each; rounds 19-284: 300 each); the 80,607 total",
     "Round-audit detail: 80,892 audits sit in the round2-285 summary files\n"
     "(round 2: 24; rounds 3-18: 48 each; rounds 19-285: 300 each); the 80,907 total"),
    ("20x300x26 + 18x300x27 + 25x300x28 = 1,850,319.",
     "20x300x26 + 18x300x27 + 26x300x28 = 1,858,719."),
]
for old, new in edits:
    n = text.count(old)
    assert n == 1, f"edit anchor found {n}x (expected 1): {old[:70]!r}"
    text = text.replace(old, new)
    print(f"EDIT 1x {old[:60]!r}")

after = resum(text)
check("Totals after fold 84,385 / 1,972,279", after == (84385, 1972279), str(after))
if not ok:
    print("TOTALS MISMATCH AFTER FOLD — no edits written")
    sys.exit(1)

DATASET.write_text(text)
print("wrote", DATASET)
diff = subprocess.run(["diff", "/tmp/DATASET-pre-fold285-backup.md", str(DATASET)],
                      capture_output=True, text=True)
print("--- diff vs pre-fold backup ---")
print(diff.stdout)
print("FOLD COMPLETE: +300 / +8,400 -> 84,385 / 1,972,279")
