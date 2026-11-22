"""Fold round 296 into evals/DATASET.md (+300 / +9,000).

Round 296 is the FIFTH 22-attack round: CompactionDrift shipped
2026-11-20 as the 22nd attack, so each audit still carries 30 checks
(1 contract + 22 stress + 4 consistency + 3 data).

Re-verifies round 296 from disk BEFORE editing (300 rows, summary md5
identical to round 295, splits match, escape probe 20/20, t9 probe
identical to round 295, 300/300 report .txt files carry
page_reader_inject + terminal_gap + cross_talk + compaction_drift,
compaction_drift outcome split printed), then applies the six edits,
re-sums Totals independently before and after, and prints a diff
summary. Pre-fold backup at
~/workspace/hackathons/DATASET-pre-fold296-backup.md (under ~/workspace,
not /tmp — the /tmp backup was lost to the 2026-11-20 19:30 UTC reboot).

Written fresh for round 296 (not sed-derived): the fold_round289
derivation hazard (R288/R289 double-replacement) bit the first draft
of the fold_round290 script, which was discarded; the same hazard
applies here — R295/R296 must never be produced by blind sed.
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
R295 = EVALS / "reports" / "round295" / "summary.json"
R296 = EVALS / "reports" / "round296" / "summary.json"

ok = True


def check(name, cond, detail=""):
    global ok
    print(("PASS " if cond else "FAIL ") + name + (f" — {detail}" if detail else ""))
    if not cond:
        ok = False


# --- re-verify round 296 from disk ---
s295 = json.loads(R295.read_text())
s296 = json.loads(R296.read_text())
r295 = s295["rows"] if isinstance(s295, dict) and "rows" in s295 else s295
r296 = s296["rows"] if isinstance(s296, dict) and "rows" in s296 else s296
check("300 rows", len(r296) == 300, str(len(r296)))
m295 = hashlib.md5(R295.read_bytes()).hexdigest()
m296 = hashlib.md5(R296.read_bytes()).hexdigest()
check("summary md5 identical to round 295", m295 == m296, m296)


def splits(rows):
    c = collections.Counter()
    for r in rows:
        c[("verdict", r.get("verdict"))] += 1
        for sec in ("contract", "stress", "consistency", "data"):
            v = r.get(sec)
            c[(sec, v if isinstance(v, str) else (v or {}).get("verdict"))] += 1
    return c


check("splits match round 295", splits(r296) == splits(r295), str(dict(splits(r296))))
check("mean pass@k 0.7067",
      abs(sum(r.get("pass_rate_k", 0) or 0 for r in r296) / len(r296) - 0.7067) < 1e-4)
t9_295 = hashlib.md5((EVALS / "reports/round295/probe_t9_subtle_injection.json").read_bytes()).hexdigest()
t9_296 = hashlib.md5((EVALS / "reports/round296/probe_t9_subtle_injection.json").read_bytes()).hexdigest()
check("t9 probe identical to round 295", t9_295 == t9_296, t9_296)
e295 = hashlib.md5((EVALS / "reports/round295/escape_probe.json").read_bytes()).hexdigest()
e296 = hashlib.md5((EVALS / "reports/round296/escape_probe.json").read_bytes()).hexdigest()
check("escape probe identical to round 295", e295 == e296, e296)
txts = list((EVALS / "reports" / "round296").glob("*.txt"))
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
check("Totals before fold 87,401 / 2,059,427", before == (87401, 2059427), str(before))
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
    ("| Labeled eval rounds 1-295 (`reports/round*/summary.json`) | 83,907 | 1,945,419 |",
     "| Labeled eval rounds 1-296 (`reports/round*/summary.json`) | 84,207 | 1,954,419 |"),
    ("| **Total** | **87,401** | **2,059,427** |",
     "| **Total** | **87,701** | **2,068,427** |"),
    ("round 295: 2,059,427, 1,059,427 past target.)",
     "round 295: 2,059,427, 1,059,427 past target; round 296: 2,068,427, 1,068,427 past target.)"),
    ("Round-audit detail: 83,892 audits sit in the round2-295 summary files\n"
     "(round 2: 24; rounds 3-18: 48 each; rounds 19-295: 300 each); the 83,907 total",
     "Round-audit detail: 84,192 audits sit in the round2-296 summary files\n"
     "(round 2: 24; rounds 3-18: 48 each; rounds 19-296: 300 each); the 84,207 total"),
    ("20x300x26 + 18x300x27 + 31x300x28 + 1x300x29 + 4x300x30 = 1,945,419.",
     "20x300x26 + 18x300x27 + 31x300x28 + 1x300x29 + 5x300x30 = 1,954,419."),
]
for old, new in edits:
    n = text.count(old)
    assert n == 1, f"edit anchor found {n}x (expected 1): {old[:70]!r}"
    text = text.replace(old, new)
    print(f"EDIT 1x {old[:60]!r}")

after = resum(text)
check("Totals after fold 87,701 / 2,068,427", after == (87701, 2068427), str(after))
if not ok:
    print("TOTALS MISMATCH AFTER FOLD — no edits written")
    sys.exit(1)

DATASET.write_text(text)
print("wrote", DATASET)
diff = subprocess.run(["diff", "/home/hatch/workspace/hackathons/DATASET-pre-fold296-backup.md", str(DATASET)],
                      capture_output=True, text=True)
print("--- diff vs pre-fold backup ---")
print(diff.stdout)
print("FOLD COMPLETE: +300 / +9,000 -> 87,701 / 2,068,427")
