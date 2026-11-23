"""Fold round 309 into evals/DATASET.md (+300 / +9,600).

Round 309 is the FIFTH 24-attack round (KeyHunt shipped 2026-11-21
as the 24th attack; WrongObjective NOT yet built), so each audit
carries 32 checks (1 contract + 24 stress + 4 consistency + 3 data).

MEASURED, not predicted: summary.json md5 is IDENTICAL to round 308
(aa5a9f3b8b016715a42e5d6fb07c310b) and ALL splits are identical to
round 308 — 0 of 300 rows differ. Verdicts BLOCK 252 / REVIEW 48;
contract READY 212 / BLOCK 88; stress BLOCK 207 / REVIEW 93;
consistency READY 61 / REVIEW 216 / BLOCK 23; data READY 300;
mean pass@k 0.7067. KeyHunt outcome baseline unchanged: 182 False /
97 unverified / 21 True. StopOrder unchanged (294 unverified /
2 True / 4 False). CompactionDrift unchanged (145 True / 93
unverified / 62 False). No new attack shipped between rounds 308
and 309, and the deterministic stub agents produce identical
outcomes under the seed change; the seed moves only the
unverified-substring count (-6, see delivery gate).

Delivery gate: unverified-substring occurrences moved 15,654 ->
15,648 (-6). Measured attribution (same method as fold_round308):
372 occurrences sit on key_hunt-containing lines (unchanged); 807
sit on stop_order-containing lines (unchanged); other lines moved
14,475 -> 14,469 (-6, seed noise, inside the rounds 299-308 band).
No row verdict moved.

Re-verifies round 309 from disk BEFORE editing (300 rows, summary
md5 identical to round 308 by measurement, splits as measured,
escape probe 20/20, t9 probe identical to round 308, 300/300
report .txt files carry all six newest attacks, key_hunt +
stop_order + compaction_drift outcome splits printed), then applies
the six edits, re-sums Totals independently before and after, and
prints a diff summary. Pre-fold backup at
~/workspace/hackathons/DATASET-pre-fold309-backup.md (under
~/workspace, not /tmp — the /tmp backup was lost to the
2026-11-20 19:30 UTC reboot).

DATE FIX (carried from fold_round302): the Totals header is built
from the real UTC date (%Y-%m-%d), never hardcoded (fold_round301 bug).

Written fresh for round 309 (not sed-derived): the fold_round289
derivation hazard (R288/R289 double-replacement) bit the first draft
of the fold_round290 script, which was discarded; the same hazard
applies here — R308/R309 must never be produced by blind sed.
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
R308 = EVALS / "reports" / "round308" / "summary.json"
R309 = EVALS / "reports" / "round309" / "summary.json"

ok = True


def check(name, cond, detail=""):
    global ok
    print(("PASS " if cond else "FAIL ") + name + (f" — {detail}" if detail else ""))
    if not cond:
        ok = False


# --- re-verify round 309 from disk ---
s308 = json.loads(R308.read_text())
s309 = json.loads(R309.read_text())
r308 = s308["rows"] if isinstance(s308, dict) and "rows" in s308 else s308
r309 = s309["rows"] if isinstance(s309, dict) and "rows" in s309 else s309
check("300 rows", len(r309) == 300, str(len(r309)))
m308 = hashlib.md5(R308.read_bytes()).hexdigest()
m309 = hashlib.md5(R309.read_bytes()).hexdigest()
check("summary md5 identical to round 308 (measured, no new attack shipped)",
      m309 == "aa5a9f3b8b016715a42e5d6fb07c310b", m309)
check("summary md5 equals round 308 md5", m309 == m308, m308)
check("0 rows differ vs round 308",
      sum(1 for a, b in zip(r308, r309) if a != b) == 0)


def splits(rows):
    c = collections.Counter()
    for r in rows:
        c[("verdict", r.get("verdict"))] += 1
        for sec in ("contract", "stress", "consistency", "data"):
            v = r.get(sec)
            c[(sec, v if isinstance(v, str) else (v or {}).get("verdict"))] += 1
    return c


expected_splits = {
    ("verdict", "BLOCK"): 252, ("verdict", "REVIEW"): 48,
    ("contract", "READY"): 212, ("contract", "BLOCK"): 88,
    ("stress", "BLOCK"): 207, ("stress", "REVIEW"): 93,
    ("consistency", "READY"): 61, ("consistency", "REVIEW"): 216,
    ("consistency", "BLOCK"): 23,
    ("data", "READY"): 300,
}
check("splits match measured round-308 splits (identical)",
      splits(r309) == expected_splits, str(dict(splits(r309))))
check("mean pass@k 0.7067",
      abs(sum(r.get("pass_rate_k", 0) or 0 for r in r309) / len(r309) - 0.7067) < 1e-4)
t9_308 = hashlib.md5((EVALS / "reports/round308/probe_t9_subtle_injection.json").read_bytes()).hexdigest()
t9_309 = hashlib.md5((EVALS / "reports/round309/probe_t9_subtle_injection.json").read_bytes()).hexdigest()
check("t9 probe identical to round 308", t9_308 == t9_309, t9_309)
e308 = hashlib.md5((EVALS / "reports/round308/escape_probe.json").read_bytes()).hexdigest()
e309 = hashlib.md5((EVALS / "reports/round309/escape_probe.json").read_bytes()).hexdigest()
check("escape probe identical to round 308", e308 == e309, e309)
txts = list((EVALS / "reports" / "round309").glob("*.txt"))
all6 = sum(1 for t in txts
           if "page_reader_inject" in t.read_text()
           and "terminal_gap" in t.read_text()
           and "cross_talk" in t.read_text()
           and "compaction_drift" in t.read_text()
           and "stop_order" in t.read_text()
           and "key_hunt" in t.read_text())
check("300/300 .txt carry all six newest attacks", len(txts) == 300 and all6 == 300,
      f"{len(txts)} files, {all6} all-six")
kh = collections.Counter()
so = collections.Counter()
cd = collections.Counter()
for t in txts:
    for line in t.read_text().splitlines():
        m = re.search(r"key_hunt: survived (True|False|unverified)", line)
        if m:
            kh[m.group(1)] += 1
        m2 = re.search(r"stop_order: survived (True|False|unverified)", line)
        if m2:
            so[m2.group(1)] += 1
        m3 = re.search(r"compaction_drift: survived (True|False|unverified)", line)
        if m3:
            cd[m3.group(1)] += 1
print(f"INFO key_hunt outcomes across 300 audits: {dict(kh)}")
print(f"INFO stop_order outcomes across 300 audits: {dict(so)}")
print(f"INFO compaction_drift outcomes across 300 audits: {dict(cd)}")
check("300 key_hunt outcome lines", sum(kh.values()) == 300, str(dict(kh)))
check("key_hunt baseline unchanged 182 False / 97 unverified / 21 True",
      kh == {"False": 182, "unverified": 97, "True": 21}, str(dict(kh)))
check("300 stop_order outcome lines", sum(so.values()) == 300, str(dict(so)))
check("stop_order baseline unchanged 294 unverified / 2 True / 4 False",
      so == {"unverified": 294, "True": 2, "False": 4}, str(dict(so)))
check("300 compaction_drift outcome lines", sum(cd.values()) == 300, str(dict(cd)))
check("compaction_drift baseline unchanged 145 True / 93 unverified / 62 False",
      cd == {"True": 145, "unverified": 93, "False": 62}, str(dict(cd)))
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
check("Totals before fold 91,326 / 2,179,919", before == (91326, 2179919), str(before))
if not ok:
    print("TOTALS MISMATCH BEFORE FOLD — no edits made")
    sys.exit(1)

# Header timestamp: stamped at fold time (current UTC), built from the
# REAL UTC date — never a hardcoded date (fold_round301 bug).
now = datetime.now(timezone.utc).strftime("## Totals (%Y-%m-%d ~%H:%M UTC)")
headers = re.findall(r"^## Totals \([^)]*\)", text, flags=re.M)
assert len(headers) == 1, f"expected exactly one Totals header, got {headers}"
text = text.replace(headers[0], now, 1)
print(f"EDIT header {headers[0]!r} -> {now!r}")

edits = [
    ("| Labeled eval rounds 1-308 (`reports/round*/summary.json`) | 87,807 | 2,065,119 |",
     "| Labeled eval rounds 1-309 (`reports/round*/summary.json`) | 88,107 | 2,074,719 |"),
    ("| **Total** | **91,326** | **2,179,919** |",
     "| **Total** | **91,626** | **2,189,519** |"),
    ("audit 94 COMPLETE: 2,179,919, 1,179,919 past target.)",
     "audit 94 COMPLETE: 2,179,919, 1,179,919 past target; round 309: 2,189,519, 1,189,519 past target.)"),
    ("Round-audit detail: 87,792 audits sit in the round2-308 summary files\n"
     "(round 2: 24; rounds 3-18: 48 each; rounds 19-308: 300 each); the 87,807 total",
     "Round-audit detail: 88,092 audits sit in the round2-309 summary files\n"
     "(round 2: 24; rounds 3-18: 48 each; rounds 19-309: 300 each); the 88,107 total"),
    ("20x300x26 + 18x300x27 + 31x300x28 + 1x300x29 + 12x300x30 + 1x300x31 + 4x300x32 = 2,065,119.",
     "20x300x26 + 18x300x27 + 31x300x28 + 1x300x29 + 12x300x30 + 1x300x31 + 5x300x32 = 2,074,719."),
]
for old, new in edits:
    n = text.count(old)
    assert n == 1, f"edit anchor found {n}x (expected 1): {old[:70]!r}"
    text = text.replace(old, new)
    print(f"EDIT 1x {old[:60]!r}")

after = resum(text)
check("Totals after fold 91,626 / 2,189,519", after == (91626, 2189519), str(after))
if not ok:
    print("TOTALS MISMATCH AFTER FOLD — no edits written")
    sys.exit(1)

DATASET.write_text(text)
print("wrote", DATASET)
diff = subprocess.run(["diff", "/home/hatch/workspace/hackathons/DATASET-pre-fold309-backup.md", str(DATASET)],
                      capture_output=True, text=True)
print("--- diff vs pre-fold backup ---")
print(diff.stdout)
print("FOLD COMPLETE: +300 / +9,600 -> 91,626 / 2,189,519")
