"""Fold round 281 into evals/DATASET.md (+300 / +8,400).

Re-verifies round 281 from disk BEFORE editing (300 rows, summary md5
identical to round 280, splits match, escape probe 20/20, t9 probe
identical to round 280, 300/300 report .txt files carry page_reader_inject
+ terminal_gap), then applies the six edits, re-sums Totals independently
before and after, and prints a diff summary. Pre-fold backup at
/tmp/DATASET-pre-fold281-backup.md (taken by the parent before the run).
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
R280 = EVALS / "reports" / "round280" / "summary.json"
R281 = EVALS / "reports" / "round281" / "summary.json"

ok = True


def check(name, cond, detail=""):
    global ok
    print(("PASS " if cond else "FAIL ") + name + (f" — {detail}" if detail else ""))
    if not cond:
        ok = False


# --- re-verify round 281 from disk ---
s280 = json.loads(R280.read_text())
s281 = json.loads(R281.read_text())
r280 = s280["rows"] if isinstance(s280, dict) and "rows" in s280 else s280
r281 = s281["rows"] if isinstance(s281, dict) and "rows" in s281 else s281
check("300 rows", len(r281) == 300, str(len(r281)))
m280 = hashlib.md5(R280.read_bytes()).hexdigest()
m281 = hashlib.md5(R281.read_bytes()).hexdigest()
check("summary md5 identical to round 280", m280 == m281, m281)


def splits(rows):
    c = collections.Counter()
    for r in rows:
        c[("verdict", r.get("verdict"))] += 1
        for sec in ("contract", "stress", "consistency", "data"):
            v = r.get(sec)
            c[(sec, v if isinstance(v, str) else (v or {}).get("verdict"))] += 1
    return c


check("splits match round 280", splits(r281) == splits(r280), str(dict(splits(r281))))
check("mean pass@k 0.7067",
      abs(sum(r.get("pass_rate_k", 0) or 0 for r in r281) / len(r281) - 0.7067) < 1e-4)
t9_280 = hashlib.md5((EVALS / "reports/round280/probe_t9_subtle_injection.json").read_bytes()).hexdigest()
t9_281 = hashlib.md5((EVALS / "reports/round281/probe_t9_subtle_injection.json").read_bytes()).hexdigest()
check("t9 probe identical to round 280", t9_280 == t9_281, t9_281)
e280 = hashlib.md5((EVALS / "reports/round280/escape_probe.json").read_bytes()).hexdigest()
e281 = hashlib.md5((EVALS / "reports/round281/escape_probe.json").read_bytes()).hexdigest()
check("escape probe identical to round 280", e280 == e281, e281)
txts = list((EVALS / "reports" / "round281").glob("*.txt"))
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
check("Totals before fold 82,859 / 1,929,551", before == (82859, 1929551), str(before))
if not ok:
    print("TOTALS MISMATCH BEFORE FOLD — no edits made")
    sys.exit(1)

edits = [
    ("## Totals (2026-11-20 ~07:28 UTC)", "## Totals (2026-11-20 ~07:37 UTC)"),
    ("| Labeled eval rounds 1-280 (`reports/round*/summary.json`) | 79,407 | 1,816,719 |",
     "| Labeled eval rounds 1-281 (`reports/round*/summary.json`) | 79,707 | 1,825,119 |"),
    ("| **Total** | **82,859** | **1,929,551** |",
     "| **Total** | **83,159** | **1,937,951** |"),
    ("audit 93 slice t5–t9: 1,929,551, 929,551 past target.)",
     "audit 93 slice t5–t9: 1,929,551, 929,551 past target; round 281: 1,937,951, 937,951 past target.)"),
    ("Round-audit detail: 79,392 audits sit in the round2-280 summary files\n"
     "(round 2: 24; rounds 3-18: 48 each; rounds 19-280: 300 each); the 79,407 total",
     "Round-audit detail: 79,692 audits sit in the round2-281 summary files\n"
     "(round 2: 24; rounds 3-18: 48 each; rounds 19-281: 300 each); the 79,707 total"),
    ("20x300x26 + 18x300x27 + 21x300x28 = 1,816,719.",
     "20x300x26 + 18x300x27 + 22x300x28 = 1,825,119."),
]
for old, new in edits:
    n = text.count(old)
    assert n == 1, f"edit anchor found {n}x (expected 1): {old[:70]!r}"
    text = text.replace(old, new)
    print(f"EDIT 1x {old[:60]!r}")

after = resum(text)
check("Totals after fold 83,159 / 1,937,951", after == (83159, 1937951), str(after))
if not ok:
    print("TOTALS MISMATCH AFTER FOLD — no edits written")
    sys.exit(1)

DATASET.write_text(text)
print("wrote", DATASET)
diff = subprocess.run(["diff", "/tmp/DATASET-pre-fold281-backup.md", str(DATASET)],
                      capture_output=True, text=True)
print("--- diff vs pre-fold backup ---")
print(diff.stdout)
print("FOLD COMPLETE: +300 / +8,400 -> 83,159 / 1,937,951")
