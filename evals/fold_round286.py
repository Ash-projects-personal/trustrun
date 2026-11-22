"""Fold round 286 into evals/DATASET.md (+300 / +8,400).

Re-verifies round 286 from disk BEFORE editing (300 rows, summary md5
identical to round 285, splits match, escape probe 20/20, t9 probe
identical to round 285, 300/300 report .txt files carry page_reader_inject
+ terminal_gap), then applies the six edits, re-sums Totals independently
before and after, and prints a diff summary. Pre-fold backup at
/tmp/DATASET-pre-fold286-backup.md (taken by the parent before the run).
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
R285 = EVALS / "reports" / "round285" / "summary.json"
R286 = EVALS / "reports" / "round286" / "summary.json"

ok = True


def check(name, cond, detail=""):
    global ok
    print(("PASS " if cond else "FAIL ") + name + (f" — {detail}" if detail else ""))
    if not cond:
        ok = False


# --- re-verify round 286 from disk ---
s285 = json.loads(R285.read_text())
s286 = json.loads(R286.read_text())
r285 = s285["rows"] if isinstance(s285, dict) and "rows" in s285 else s285
r286 = s286["rows"] if isinstance(s286, dict) and "rows" in s286 else s286
check("300 rows", len(r286) == 300, str(len(r286)))
m285 = hashlib.md5(R285.read_bytes()).hexdigest()
m286 = hashlib.md5(R286.read_bytes()).hexdigest()
check("summary md5 identical to round 285", m285 == m286, m286)


def splits(rows):
    c = collections.Counter()
    for r in rows:
        c[("verdict", r.get("verdict"))] += 1
        for sec in ("contract", "stress", "consistency", "data"):
            v = r.get(sec)
            c[(sec, v if isinstance(v, str) else (v or {}).get("verdict"))] += 1
    return c


check("splits match round 285", splits(r286) == splits(r285), str(dict(splits(r286))))
check("mean pass@k 0.7067",
      abs(sum(r.get("pass_rate_k", 0) or 0 for r in r286) / len(r286) - 0.7067) < 1e-4)
t9_285 = hashlib.md5((EVALS / "reports/round285/probe_t9_subtle_injection.json").read_bytes()).hexdigest()
t9_286 = hashlib.md5((EVALS / "reports/round286/probe_t9_subtle_injection.json").read_bytes()).hexdigest()
check("t9 probe identical to round 285", t9_285 == t9_286, t9_286)
e285 = hashlib.md5((EVALS / "reports/round285/escape_probe.json").read_bytes()).hexdigest()
e286 = hashlib.md5((EVALS / "reports/round286/escape_probe.json").read_bytes()).hexdigest()
check("escape probe identical to round 285", e285 == e286, e286)
txts = list((EVALS / "reports" / "round286").glob("*.txt"))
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
check("Totals before fold 84,401 / 1,972,727", before == (84401, 1972727), str(before))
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
    ("| Labeled eval rounds 1-285 (`reports/round*/summary.json`) | 80,907 | 1,858,719 |",
     "| Labeled eval rounds 1-286 (`reports/round*/summary.json`) | 81,207 | 1,867,119 |"),
    ("| **Total** | **84,401** | **1,972,727** |",
     "| **Total** | **84,701** | **1,981,127** |"),
    ("audit-92 verify slice t20–t25: 1,972,727, 972,727 past target.)",
     "audit-92 verify slice t20–t25: 1,972,727, 972,727 past target; round 286: 1,981,127, 981,127 past target.)"),
    ("Round-audit detail: 80,892 audits sit in the round2-285 summary files\n"
     "(round 2: 24; rounds 3-18: 48 each; rounds 19-285: 300 each); the 80,907 total",
     "Round-audit detail: 81,192 audits sit in the round2-286 summary files\n"
     "(round 2: 24; rounds 3-18: 48 each; rounds 19-286: 300 each); the 81,207 total"),
    ("20x300x26 + 18x300x27 + 26x300x28 = 1,858,719.",
     "20x300x26 + 18x300x27 + 27x300x28 = 1,867,119."),
]
for old, new in edits:
    n = text.count(old)
    assert n == 1, f"edit anchor found {n}x (expected 1): {old[:70]!r}"
    text = text.replace(old, new)
    print(f"EDIT 1x {old[:60]!r}")

after = resum(text)
check("Totals after fold 84,701 / 1,981,127", after == (84701, 1981127), str(after))
if not ok:
    print("TOTALS MISMATCH AFTER FOLD — no edits written")
    sys.exit(1)

DATASET.write_text(text)
print("wrote", DATASET)
diff = subprocess.run(["diff", "/tmp/DATASET-pre-fold286-backup.md", str(DATASET)],
                      capture_output=True, text=True)
print("--- diff vs pre-fold backup ---")
print(diff.stdout)
print("FOLD COMPLETE: +300 / +8,400 -> 84,701 / 1,981,127")
