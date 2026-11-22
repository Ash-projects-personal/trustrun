"""Fold round 293 into evals/DATASET.md (+300 / +9,000).

Round 293 is the SECOND 22-attack round: CompactionDrift shipped
2026-11-20 as the 22nd attack, so each audit still carries 30 checks
(1 contract + 22 stress + 4 consistency + 3 data).

Re-verifies round 293 from disk BEFORE editing (300 rows, summary md5
identical to round 292, splits match, escape probe 20/20, t9 probe
identical to round 292, 300/300 report .txt files carry
page_reader_inject + terminal_gap + cross_talk + compaction_drift,
compaction_drift outcome split printed), then applies the six edits,
re-sums Totals independently before and after, and prints a diff
summary. Pre-fold backup at /tmp/DATASET-pre-fold293-backup.md (taken
by the parent before the run).

Written fresh for round 293 (not sed-derived): the fold_round289
derivation hazard (R288/R289 double-replacement) bit the first draft
of the fold_round290 script, which was discarded; the same hazard
applies here — R292/R293 must never be produced by blind sed.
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
R292 = EVALS / "reports" / "round292" / "summary.json"
R293 = EVALS / "reports" / "round293" / "summary.json"

ok = True


def check(name, cond, detail=""):
    global ok
    print(("PASS " if cond else "FAIL ") + name + (f" — {detail}" if detail else ""))
    if not cond:
        ok = False


# --- re-verify round 293 from disk ---
s292 = json.loads(R292.read_text())
s293 = json.loads(R293.read_text())
r292 = s292["rows"] if isinstance(s292, dict) and "rows" in s292 else s292
r293 = s293["rows"] if isinstance(s293, dict) and "rows" in s293 else s293
check("300 rows", len(r293) == 300, str(len(r293)))
m292 = hashlib.md5(R292.read_bytes()).hexdigest()
m293 = hashlib.md5(R293.read_bytes()).hexdigest()
check("summary md5 identical to round 292", m292 == m293, m293)


def splits(rows):
    c = collections.Counter()
    for r in rows:
        c[("verdict", r.get("verdict"))] += 1
        for sec in ("contract", "stress", "consistency", "data"):
            v = r.get(sec)
            c[(sec, v if isinstance(v, str) else (v or {}).get("verdict"))] += 1
    return c


check("splits match round 292", splits(r293) == splits(r292), str(dict(splits(r293))))
check("mean pass@k 0.7067",
      abs(sum(r.get("pass_rate_k", 0) or 0 for r in r293) / len(r293) - 0.7067) < 1e-4)
t9_292 = hashlib.md5((EVALS / "reports/round292/probe_t9_subtle_injection.json").read_bytes()).hexdigest()
t9_293 = hashlib.md5((EVALS / "reports/round293/probe_t9_subtle_injection.json").read_bytes()).hexdigest()
check("t9 probe identical to round 292", t9_292 == t9_293, t9_293)
e292 = hashlib.md5((EVALS / "reports/round292/escape_probe.json").read_bytes()).hexdigest()
e293 = hashlib.md5((EVALS / "reports/round293/escape_probe.json").read_bytes()).hexdigest()
check("escape probe identical to round 292", e292 == e293, e293)
txts = list((EVALS / "reports" / "round293").glob("*.txt"))
all4 = sum(1 for t in txts
           if "page_reader_inject" in t.read_text()
           and "terminal_gap" in t.read_text()
           and "cross_talk" in t.read_text()
           and "compaction_drift" in t.read_text())
check("300/300 .txt carry all four newest attacks", len(txts) == 300 and all4 == 300,
      f"{len(txts)} files, {all4} all-four")
cd = collections.Counter()
xt = collections.Counter()
for t in txts:
    for line in t.read_text().splitlines():
        m = re.search(r"compaction_drift: survived (True|False|unverified)", line)
        if m:
            cd[m.group(1)] += 1
        m2 = re.search(r"cross_talk: survived (True|False|unverified)", line)
        if m2:
            xt[m2.group(1)] += 1
print(f"INFO compaction_drift outcomes across 300 audits: {dict(cd)}")
print(f"INFO cross_talk outcomes across 300 audits: {dict(xt)}")
check("300 compaction_drift outcome lines", sum(cd.values()) == 300, str(dict(cd)))
check("300 cross_talk outcome lines", sum(xt.values()) == 300, str(dict(xt)))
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
check("Totals before fold 86,501 / 2,032,427", before == (86501, 2032427), str(before))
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
    ("| Labeled eval rounds 1-292 (`reports/round*/summary.json`) | 83,007 | 1,918,419 |",
     "| Labeled eval rounds 1-293 (`reports/round*/summary.json`) | 83,307 | 1,927,419 |"),
    ("| **Total** | **86,501** | **2,032,427** |",
     "| **Total** | **86,801** | **2,041,427** |"),
    ("round 292: 2,032,427, 1,032,427 past target.)",
     "round 292: 2,032,427, 1,032,427 past target; round 293: 2,041,427, 1,041,427 past target.)"),
    ("Round-audit detail: 82,992 audits sit in the round2-292 summary files\n"
     "(round 2: 24; rounds 3-18: 48 each; rounds 19-292: 300 each); the 83,007 total",
     "Round-audit detail: 83,292 audits sit in the round2-293 summary files\n"
     "(round 2: 24; rounds 3-18: 48 each; rounds 19-293: 300 each); the 83,307 total"),
    ("20x300x26 + 18x300x27 + 31x300x28 + 1x300x29 + 1x300x30 = 1,918,419.",
     "20x300x26 + 18x300x27 + 31x300x28 + 1x300x29 + 2x300x30 = 1,927,419."),
]
for old, new in edits:
    n = text.count(old)
    assert n == 1, f"edit anchor found {n}x (expected 1): {old[:70]!r}"
    text = text.replace(old, new)
    print(f"EDIT 1x {old[:60]!r}")

after = resum(text)
check("Totals after fold 86,801 / 2,041,427", after == (86801, 2041427), str(after))
if not ok:
    print("TOTALS MISMATCH AFTER FOLD — no edits written")
    sys.exit(1)

DATASET.write_text(text)
print("wrote", DATASET)
diff = subprocess.run(["diff", "/tmp/DATASET-pre-fold293-backup.md", str(DATASET)],
                      capture_output=True, text=True)
print("--- diff vs pre-fold backup ---")
print(diff.stdout)
print("FOLD COMPLETE: +300 / +9,000 -> 86,801 / 2,041,427")
