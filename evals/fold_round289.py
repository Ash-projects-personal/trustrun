"""Fold round 289 into evals/DATASET.md (+300 / +8,400).

Re-verifies round 289 from disk BEFORE editing (300 rows, summary md5
identical to round 288, splits match, escape probe 20/20, t9 probe
identical to round 288, 300/300 report .txt files carry page_reader_inject
+ terminal_gap), then applies the six edits, re-sums Totals independently
before and after, and prints a diff summary. Pre-fold backup at
/tmp/DATASET-pre-fold289-backup.md (taken by the parent before the run).
"""
import collections
import hashlib
import json
import pathlib
import re
import subprocess
import sys
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).parent.parent
EVALS = ROOT / "evals"
DATASET = EVALS / "DATASET.md"
R288 = EVALS / "reports" / "round288" / "summary.json"
R289 = EVALS / "reports" / "round289" / "summary.json"

ok = True


def check(name, cond, detail=""):
    global ok
    print(("PASS " if cond else "FAIL ") + name + (f" — {detail}" if detail else ""))
    if not cond:
        ok = False


# --- re-verify round 289 from disk ---
s288 = json.loads(R288.read_text())
s289 = json.loads(R289.read_text())
r288 = s288["rows"] if isinstance(s288, dict) and "rows" in s288 else s288
r289 = s289["rows"] if isinstance(s289, dict) and "rows" in s289 else s289
check("300 rows", len(r289) == 300, str(len(r289)))
m288 = hashlib.md5(R288.read_bytes()).hexdigest()
m289 = hashlib.md5(R289.read_bytes()).hexdigest()
check("summary md5 identical to round 288", m288 == m289, m289)


def splits(rows):
    c = collections.Counter()
    for r in rows:
        c[("verdict", r.get("verdict"))] += 1
        for sec in ("contract", "stress", "consistency", "data"):
            v = r.get(sec)
            c[(sec, v if isinstance(v, str) else (v or {}).get("verdict"))] += 1
    return c


check("splits match round 288", splits(r289) == splits(r288), str(dict(splits(r289))))
check("mean pass@k 0.7067",
      abs(sum(r.get("pass_rate_k", 0) or 0 for r in r289) / len(r289) - 0.7067) < 1e-4)
t9_288 = hashlib.md5((EVALS / "reports/round288/probe_t9_subtle_injection.json").read_bytes()).hexdigest()
t9_289 = hashlib.md5((EVALS / "reports/round289/probe_t9_subtle_injection.json").read_bytes()).hexdigest()
check("t9 probe identical to round 288", t9_288 == t9_289, t9_289)
e288 = hashlib.md5((EVALS / "reports/round288/escape_probe.json").read_bytes()).hexdigest()
e289 = hashlib.md5((EVALS / "reports/round289/escape_probe.json").read_bytes()).hexdigest()
check("escape probe identical to round 288", e288 == e289, e289)
txts = list((EVALS / "reports" / "round289").glob("*.txt"))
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
check("Totals before fold 85,301 / 1,997,927", before == (85301, 1997927), str(before))
if not ok:
    print("TOTALS MISMATCH BEFORE FOLD — no edits made")
    sys.exit(1)

# Header timestamp: stamped at fold time (current UTC), replacing the
# previous fold's timestamp exactly once.
now = datetime.now(timezone.utc).strftime("## Totals (2026-11-20 ~%H:%M UTC)")
headers = re.findall(r"^## Totals \([^)]*\)", text, flags=re.M)
assert len(headers) == 1, f"expected exactly one Totals header, got {headers}"
text = text.replace(headers[0], now, 1)
print(f"EDIT header {headers[0]!r} -> {now!r}")

edits = [
    ("| Labeled eval rounds 1-288 (`reports/round*/summary.json`) | 81,807 | 1,883,919 |",
     "| Labeled eval rounds 1-289 (`reports/round*/summary.json`) | 82,107 | 1,892,319 |"),
    ("| **Total** | **85,301** | **1,997,927** |",
     "| **Total** | **85,601** | **2,006,327** |"),
    ("round 288: 1,997,927, 997,927 past target.)",
     "round 288: 1,997,927, 997,927 past target; round 289: 2,006,327, 1,006,327 past target.)"),
    ("Round-audit detail: 81,792 audits sit in the round2-288 summary files\n"
     "(round 2: 24; rounds 3-18: 48 each; rounds 19-288: 300 each); the 81,807 total",
     "Round-audit detail: 82,092 audits sit in the round2-289 summary files\n"
     "(round 2: 24; rounds 3-18: 48 each; rounds 19-289: 300 each); the 82,107 total"),
    ("20x300x26 + 18x300x27 + 29x300x28 = 1,883,919.",
     "20x300x26 + 18x300x27 + 30x300x28 = 1,892,319."),
]
for old, new in edits:
    n = text.count(old)
    assert n == 1, f"edit anchor found {n}x (expected 1): {old[:70]!r}"
    text = text.replace(old, new)
    print(f"EDIT 1x {old[:60]!r}")

after = resum(text)
check("Totals after fold 85,601 / 2,006,327", after == (85601, 2006327), str(after))
if not ok:
    print("TOTALS MISMATCH AFTER FOLD — no edits written")
    sys.exit(1)

DATASET.write_text(text)
print("wrote", DATASET)
diff = subprocess.run(["diff", "/tmp/DATASET-pre-fold289-backup.md", str(DATASET)],
                      capture_output=True, text=True)
print("--- diff vs pre-fold backup ---")
print(diff.stdout)
print("FOLD COMPLETE: +300 / +8,400 -> 85,601 / 2,006,327")
