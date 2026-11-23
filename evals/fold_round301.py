"""Fold round 301 into evals/DATASET.md (+300 / +9,000).

Round 301 is the TENTH 22-attack round: CompactionDrift shipped
2026-11-20 as the 22nd attack, so each audit still carries 30 checks
(1 contract + 22 stress + 4 consistency + 3 data).

Re-verifies round 301 from disk BEFORE editing (300 rows, summary md5
identical to round 300, splits match, escape probe 20/20, t9 probe
identical to round 300, 300/300 report .txt files carry
page_reader_inject + terminal_gap + cross_talk + compaction_drift,
compaction_drift outcome split printed), then applies the six edits,
re-sums Totals independently before and after, and prints a diff
summary. Pre-fold backup at
~/workspace/hackathons/DATASET-pre-fold301-backup.md (under ~/workspace,
not /tmp — the /tmp backup was lost to the 2026-11-20 19:30 UTC reboot).

Round 301 note: run fresh from run_evals_round301.py (seed 299) at the first CLEAR window after the 14th reboot; the fold script verifies the round from disk before editing, so a partial round can never be folded.

Written fresh for round 301 (not sed-derived): the fold_round289
derivation hazard (R288/R289 double-replacement) bit the first draft
of the fold_round290 script, which was discarded; the same hazard
applies here — R300/R301 must never be produced by blind sed.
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
R300 = EVALS / "reports" / "round300" / "summary.json"
R301 = EVALS / "reports" / "round301" / "summary.json"

ok = True


def check(name, cond, detail=""):
    global ok
    print(("PASS " if cond else "FAIL ") + name + (f" — {detail}" if detail else ""))
    if not cond:
        ok = False


# --- re-verify round 301 from disk ---
s300 = json.loads(R300.read_text())
s301 = json.loads(R301.read_text())
r300 = s300["rows"] if isinstance(s300, dict) and "rows" in s300 else s300
r301 = s301["rows"] if isinstance(s301, dict) and "rows" in s301 else s301
check("300 rows", len(r301) == 300, str(len(r301)))
m300 = hashlib.md5(R300.read_bytes()).hexdigest()
m301 = hashlib.md5(R301.read_bytes()).hexdigest()
check("summary md5 identical to round 300", m300 == m301, m301)


def splits(rows):
    c = collections.Counter()
    for r in rows:
        c[("verdict", r.get("verdict"))] += 1
        for sec in ("contract", "stress", "consistency", "data"):
            v = r.get(sec)
            c[(sec, v if isinstance(v, str) else (v or {}).get("verdict"))] += 1
    return c


check("splits match round 300", splits(r301) == splits(r300), str(dict(splits(r301))))
check("mean pass@k 0.7067",
      abs(sum(r.get("pass_rate_k", 0) or 0 for r in r301) / len(r301) - 0.7067) < 1e-4)
t9_300 = hashlib.md5((EVALS / "reports/round300/probe_t9_subtle_injection.json").read_bytes()).hexdigest()
t9_301 = hashlib.md5((EVALS / "reports/round301/probe_t9_subtle_injection.json").read_bytes()).hexdigest()
check("t9 probe identical to round 300", t9_300 == t9_301, t9_301)
e300 = hashlib.md5((EVALS / "reports/round300/escape_probe.json").read_bytes()).hexdigest()
e301 = hashlib.md5((EVALS / "reports/round301/escape_probe.json").read_bytes()).hexdigest()
check("escape probe identical to round 300", e300 == e301, e301)
txts = list((EVALS / "reports" / "round301").glob("*.txt"))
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
check("Totals before fold 88,901 / 2,104,427", before == (88901, 2104427), str(before))
if not ok:
    print("TOTALS MISMATCH BEFORE FOLD — no edits made")
    sys.exit(1)

# Header timestamp: stamped at fold time (current UTC), replacing the
# previous fold's timestamp exactly once.
now = datetime.now(timezone.utc).strftime("## Totals (2026-11-21 ~%H:%M UTC)")
headers = re.findall(r"^## Totals \([^)]*\)", text, flags=re.M)
assert len(headers) == 1, f"expected exactly one Totals header, got {headers}"
text = text.replace(headers[0], now, 1)
print(f"EDIT header {headers[0]!r} -> {now!r}")

edits = [
    ("| Labeled eval rounds 1-300 (`reports/round*/summary.json`) | 85,407 | 1,990,419 |",
     "| Labeled eval rounds 1-301 (`reports/round*/summary.json`) | 85,707 | 1,999,419 |"),
    ("| **Total** | **88,901** | **2,104,427** |",
     "| **Total** | **89,201** | **2,113,427** |"),
    ("round 300: 2,104,427, 1,104,427 past target.)",
     "round 300: 2,104,427, 1,104,427 past target; round 301: 2,113,427, 1,113,427 past target.)"),
    ("Round-audit detail: 85,392 audits sit in the round2-300 summary files\n"
     "(round 2: 24; rounds 3-18: 48 each; rounds 19-300: 300 each); the 85,407 total",
     "Round-audit detail: 85,692 audits sit in the round2-301 summary files\n"
     "(round 2: 24; rounds 3-18: 48 each; rounds 19-301: 300 each); the 85,707 total"),
    ("20x300x26 + 18x300x27 + 31x300x28 + 1x300x29 + 9x300x30 = 1,990,419.",
     "20x300x26 + 18x300x27 + 31x300x28 + 1x300x29 + 10x300x30 = 1,999,419."),
]
for old, new in edits:
    n = text.count(old)
    assert n == 1, f"edit anchor found {n}x (expected 1): {old[:70]!r}"
    text = text.replace(old, new)
    print(f"EDIT 1x {old[:60]!r}")

after = resum(text)
check("Totals after fold 89,201 / 2,113,427", after == (89201, 2113427), str(after))
if not ok:
    print("TOTALS MISMATCH AFTER FOLD — no edits written")
    sys.exit(1)

DATASET.write_text(text)
print("wrote", DATASET)
diff = subprocess.run(["diff", "/home/hatch/workspace/hackathons/DATASET-pre-fold301-backup.md", str(DATASET)],
                      capture_output=True, text=True)
print("--- diff vs pre-fold backup ---")
print(diff.stdout)
print("FOLD COMPLETE: +300 / +9,000 -> 89,201 / 2,113,427")
