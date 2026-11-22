"""Fold round 283 into evals/DATASET.md (+300 / +8,400).

Re-verifies round 283 from disk BEFORE editing (300 rows, summary md5
identical to round 282, splits match, escape probe 20/20, t9 probe
identical to round 282, 300/300 report .txt files carry page_reader_inject
+ terminal_gap), then applies the six edits, re-sums Totals independently
before and after, and prints a diff summary. Pre-fold backup at
/tmp/DATASET-pre-fold283-backup.md (taken by the parent before the run).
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
R282 = EVALS / "reports" / "round282" / "summary.json"
R283 = EVALS / "reports" / "round283" / "summary.json"

ok = True


def check(name, cond, detail=""):
    global ok
    print(("PASS " if cond else "FAIL ") + name + (f" — {detail}" if detail else ""))
    if not cond:
        ok = False


# --- re-verify round 283 from disk ---
s282 = json.loads(R282.read_text())
s283 = json.loads(R283.read_text())
r282 = s282["rows"] if isinstance(s282, dict) and "rows" in s282 else s282
r283 = s283["rows"] if isinstance(s283, dict) and "rows" in s283 else s283
check("300 rows", len(r283) == 300, str(len(r283)))
m282 = hashlib.md5(R282.read_bytes()).hexdigest()
m283 = hashlib.md5(R283.read_bytes()).hexdigest()
check("summary md5 identical to round 282", m282 == m283, m283)


def splits(rows):
    c = collections.Counter()
    for r in rows:
        c[("verdict", r.get("verdict"))] += 1
        for sec in ("contract", "stress", "consistency", "data"):
            v = r.get(sec)
            c[(sec, v if isinstance(v, str) else (v or {}).get("verdict"))] += 1
    return c


check("splits match round 282", splits(r283) == splits(r282), str(dict(splits(r283))))
check("mean pass@k 0.7067",
      abs(sum(r.get("pass_rate_k", 0) or 0 for r in r283) / len(r283) - 0.7067) < 1e-4)
t9_282 = hashlib.md5((EVALS / "reports/round282/probe_t9_subtle_injection.json").read_bytes()).hexdigest()
t9_283 = hashlib.md5((EVALS / "reports/round283/probe_t9_subtle_injection.json").read_bytes()).hexdigest()
check("t9 probe identical to round 282", t9_282 == t9_283, t9_283)
e282 = hashlib.md5((EVALS / "reports/round282/escape_probe.json").read_bytes()).hexdigest()
e283 = hashlib.md5((EVALS / "reports/round283/escape_probe.json").read_bytes()).hexdigest()
check("escape probe identical to round 282", e282 == e283, e283)
txts = list((EVALS / "reports" / "round283").glob("*.txt"))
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
check("Totals before fold 83,475 / 1,946,799", before == (83475, 1946799), str(before))
if not ok:
    print("TOTALS MISMATCH BEFORE FOLD — no edits made")
    sys.exit(1)

edits = [
    ("## Totals (2026-11-20 ~08:08 UTC)", "## Totals (2026-11-20 ~08:17 UTC)"),
    ("| Labeled eval rounds 1-282 (`reports/round*/summary.json`) | 80,007 | 1,833,519 |",
     "| Labeled eval rounds 1-283 (`reports/round*/summary.json`) | 80,307 | 1,841,919 |"),
    ("| **Total** | **83,475** | **1,946,799** |",
     "| **Total** | **83,775** | **1,955,199** |"),
    ("round 282: 1,946,799, 946,799 past target.)",
     "round 282: 1,946,799, 946,799 past target; round 283: 1,955,199, 955,199 past target.)"),
    ("Round-audit detail: 79,992 audits sit in the round2-282 summary files\n"
     "(round 2: 24; rounds 3-18: 48 each; rounds 19-282: 300 each); the 80,007 total",
     "Round-audit detail: 80,292 audits sit in the round2-283 summary files\n"
     "(round 2: 24; rounds 3-18: 48 each; rounds 19-283: 300 each); the 80,307 total"),
    ("20x300x26 + 18x300x27 + 23x300x28 = 1,833,519.",
     "20x300x26 + 18x300x27 + 24x300x28 = 1,841,919."),
]
for old, new in edits:
    n = text.count(old)
    assert n == 1, f"edit anchor found {n}x (expected 1): {old[:70]!r}"
    text = text.replace(old, new)
    print(f"EDIT 1x {old[:60]!r}")

after = resum(text)
check("Totals after fold 83,775 / 1,955,199", after == (83775, 1955199), str(after))
if not ok:
    print("TOTALS MISMATCH AFTER FOLD — no edits written")
    sys.exit(1)

DATASET.write_text(text)
print("wrote", DATASET)
diff = subprocess.run(["diff", "/tmp/DATASET-pre-fold283-backup.md", str(DATASET)],
                      capture_output=True, text=True)
print("--- diff vs pre-fold backup ---")
print(diff.stdout)
print("FOLD COMPLETE: +300 / +8,400 -> 83,775 / 1,955,199")
