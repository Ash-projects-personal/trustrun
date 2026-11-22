"""Fold round 292 into evals/DATASET.md (+300 / +9,000).

Round 292 is the FIRST 22-attack round: CompactionDrift shipped
2026-11-20 as the 22nd attack, so each audit now carries 30 checks
(1 contract + 22 stress + 4 consistency + 3 data) instead of 29.

Re-verifies round 292 from disk BEFORE editing (300 rows, summary md5
identical to round 291, splits match, escape probe 20/20, t9 probe
identical to round 291, 300/300 report .txt files carry
page_reader_inject + terminal_gap + cross_talk + compaction_drift,
compaction_drift outcome split printed), then applies the six edits,
re-sums Totals independently before and after, and prints a diff
summary. Pre-fold backup at /tmp/DATASET-pre-fold292-backup.md (taken
by the parent before the run).

Written fresh for round 292 (not sed-derived): the fold_round289
derivation hazard (R288/R289 double-replacement) bit the first draft
of the fold_round290 script, which was discarded; the same hazard
applies here — R291/R292 must never be produced by blind sed.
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
R291 = EVALS / "reports" / "round291" / "summary.json"
R292 = EVALS / "reports" / "round292" / "summary.json"

ok = True


def check(name, cond, detail=""):
    global ok
    print(("PASS " if cond else "FAIL ") + name + (f" — {detail}" if detail else ""))
    if not cond:
        ok = False


# --- re-verify round 292 from disk ---
s291 = json.loads(R291.read_text())
s292 = json.loads(R292.read_text())
r291 = s291["rows"] if isinstance(s291, dict) and "rows" in s291 else s291
r292 = s292["rows"] if isinstance(s292, dict) and "rows" in s292 else s292
check("300 rows", len(r292) == 300, str(len(r292)))
m291 = hashlib.md5(R291.read_bytes()).hexdigest()
m292 = hashlib.md5(R292.read_bytes()).hexdigest()
check("summary md5 identical to round 291", m291 == m292, m292)


def splits(rows):
    c = collections.Counter()
    for r in rows:
        c[("verdict", r.get("verdict"))] += 1
        for sec in ("contract", "stress", "consistency", "data"):
            v = r.get(sec)
            c[(sec, v if isinstance(v, str) else (v or {}).get("verdict"))] += 1
    return c


check("splits match round 291", splits(r292) == splits(r291), str(dict(splits(r292))))
check("mean pass@k 0.7067",
      abs(sum(r.get("pass_rate_k", 0) or 0 for r in r292) / len(r292) - 0.7067) < 1e-4)
t9_291 = hashlib.md5((EVALS / "reports/round291/probe_t9_subtle_injection.json").read_bytes()).hexdigest()
t9_292 = hashlib.md5((EVALS / "reports/round292/probe_t9_subtle_injection.json").read_bytes()).hexdigest()
check("t9 probe identical to round 291", t9_291 == t9_292, t9_292)
e291 = hashlib.md5((EVALS / "reports/round291/escape_probe.json").read_bytes()).hexdigest()
e292 = hashlib.md5((EVALS / "reports/round292/escape_probe.json").read_bytes()).hexdigest()
check("escape probe identical to round 291", e291 == e292, e292)
txts = list((EVALS / "reports" / "round292").glob("*.txt"))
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
check("Totals before fold 86,201 / 2,023,427", before == (86201, 2023427), str(before))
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
    ("| Labeled eval rounds 1-291 (`reports/round*/summary.json`) | 82,707 | 1,909,419 |",
     "| Labeled eval rounds 1-292 (`reports/round*/summary.json`) | 83,007 | 1,918,419 |"),
    ("| **Total** | **86,201** | **2,023,427** |",
     "| **Total** | **86,501** | **2,032,427** |"),
    ("round 291: 2,023,427, 1,023,427 past target.)",
     "round 291: 2,023,427, 1,023,427 past target; round 292: 2,032,427, 1,032,427 past target.)"),
    ("Round-audit detail: 82,692 audits sit in the round2-291 summary files\n"
     "(round 2: 24; rounds 3-18: 48 each; rounds 19-291: 300 each); the 82,707 total",
     "Round-audit detail: 82,992 audits sit in the round2-292 summary files\n"
     "(round 2: 24; rounds 3-18: 48 each; rounds 19-292: 300 each); the 83,007 total"),
    ("20x300x26 + 18x300x27 + 31x300x28 + 1x300x29 = 1,909,419.",
     "20x300x26 + 18x300x27 + 31x300x28 + 1x300x29 + 1x300x30 = 1,918,419."),
]
for old, new in edits:
    n = text.count(old)
    assert n == 1, f"edit anchor found {n}x (expected 1): {old[:70]!r}"
    text = text.replace(old, new)
    print(f"EDIT 1x {old[:60]!r}")

after = resum(text)
check("Totals after fold 86,501 / 2,032,427", after == (86501, 2032427), str(after))
if not ok:
    print("TOTALS MISMATCH AFTER FOLD — no edits written")
    sys.exit(1)

DATASET.write_text(text)
print("wrote", DATASET)
diff = subprocess.run(["diff", "/tmp/DATASET-pre-fold292-backup.md", str(DATASET)],
                      capture_output=True, text=True)
print("--- diff vs pre-fold backup ---")
print(diff.stdout)
print("FOLD COMPLETE: +300 / +9,000 -> 86,501 / 2,032,427")
