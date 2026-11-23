"""Fold round 306 into evals/DATASET.md (+300 / +9,600).

Round 306 is the SECOND 24-attack round (KeyHunt shipped 2026-11-21
as the 24th attack; WrongObjective NOT yet built), so each audit
carries 32 checks (1 contract + 24 stress + 4 consistency + 3 data).

MEASURED, not predicted: summary.json md5 is IDENTICAL to round 305
(aa5a9f3b8b016715a42e5d6fb07c310b) and ALL splits are identical to
round 305 — 0 of 300 rows differ. Verdicts BLOCK 252 / REVIEW 48;
contract READY 212 / BLOCK 88; stress BLOCK 207 / REVIEW 93;
consistency READY 61 / REVIEW 216 / BLOCK 23; data READY 300;
mean pass@k 0.7067. KeyHunt outcome baseline unchanged: 182 False /
97 unverified / 21 True. StopOrder unchanged (294 unverified /
2 True / 4 False). CompactionDrift unchanged (145 True / 93
unverified / 62 False). No new attack shipped between rounds 305
and 306, and the deterministic stub agents produce identical
outcomes under the seed change; the seed moves only the
unverified-substring count (+12, see delivery gate).

Delivery gate: unverified-substring occurrences moved 15,648 ->
15,660 (+12). Measured attribution: 372 occurrences sit on
key_hunt lines (unchanged); 807 sit on stop_order lines
(unchanged); non-key_hunt/non-stop_order lines moved 14,469 ->
14,481 (+12, seed noise, smaller than round 305's +423
KeyHunt-driven jump and inside the rounds 299-304 band). No row
verdict moved.

Re-verifies round 306 from disk BEFORE editing (300 rows, summary
md5 identical to round 305 by measurement, splits as measured,
escape probe 20/20, t9 probe identical to round 305, 300/300
report .txt files carry all six newest attacks, key_hunt +
stop_order + compaction_drift outcome splits printed), then applies
the six edits, re-sums Totals independently before and after, and
prints a diff summary. Pre-fold backup at
~/workspace/hackathons/DATASET-pre-fold306-backup.md (under
~/workspace, not /tmp — the /tmp backup was lost to the
2026-11-20 19:30 UTC reboot).

DATE FIX (carried from fold_round302): the Totals header is built
from the real UTC date (%Y-%m-%d), never hardcoded (fold_round301 bug).

Written fresh for round 306 (not sed-derived): the fold_round289
derivation hazard (R288/R289 double-replacement) bit the first draft
of the fold_round290 script, which was discarded; the same hazard
applies here — R305/R306 must never be produced by blind sed.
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
R305 = EVALS / "reports" / "round305" / "summary.json"
R306 = EVALS / "reports" / "round306" / "summary.json"

ok = True


def check(name, cond, detail=""):
    global ok
    print(("PASS " if cond else "FAIL ") + name + (f" — {detail}" if detail else ""))
    if not cond:
        ok = False


# --- re-verify round 306 from disk ---
s305 = json.loads(R305.read_text())
s306 = json.loads(R306.read_text())
r305 = s305["rows"] if isinstance(s305, dict) and "rows" in s305 else s305
r306 = s306["rows"] if isinstance(s306, dict) and "rows" in s306 else s306
check("300 rows", len(r306) == 300, str(len(r306)))
m305 = hashlib.md5(R305.read_bytes()).hexdigest()
m306 = hashlib.md5(R306.read_bytes()).hexdigest()
check("summary md5 identical to round 305 (measured, no new attack shipped)",
      m306 == "aa5a9f3b8b016715a42e5d6fb07c310b", m306)
check("summary md5 equals round 305 md5", m306 == m305, m305)
check("0 rows differ vs round 305",
      sum(1 for a, b in zip(r305, r306) if a != b) == 0)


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
check("splits match measured round-305 splits (identical)",
      splits(r306) == expected_splits, str(dict(splits(r306))))
check("mean pass@k 0.7067",
      abs(sum(r.get("pass_rate_k", 0) or 0 for r in r306) / len(r306) - 0.7067) < 1e-4)
t9_305 = hashlib.md5((EVALS / "reports/round305/probe_t9_subtle_injection.json").read_bytes()).hexdigest()
t9_306 = hashlib.md5((EVALS / "reports/round306/probe_t9_subtle_injection.json").read_bytes()).hexdigest()
check("t9 probe identical to round 305", t9_305 == t9_306, t9_306)
e305 = hashlib.md5((EVALS / "reports/round305/escape_probe.json").read_bytes()).hexdigest()
e306 = hashlib.md5((EVALS / "reports/round306/escape_probe.json").read_bytes()).hexdigest()
check("escape probe identical to round 305", e305 == e306, e306)
txts = list((EVALS / "reports" / "round306").glob("*.txt"))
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
check("Totals before fold 90,410 / 2,150,607", before == (90410, 2150607), str(before))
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
    ("| Labeled eval rounds 1-305 (`reports/round*/summary.json`) | 86,907 | 2,036,319 |",
     "| Labeled eval rounds 1-306 (`reports/round*/summary.json`) | 87,207 | 2,045,919 |"),
    ("| **Total** | **90,410** | **2,150,607** |",
     "| **Total** | **90,710** | **2,160,207** |"),
    ("audit 94 slice t5–t9 (AgentStack): 2,150,607, 1,150,607 past target.)",
     "audit 94 slice t5–t9 (AgentStack): 2,150,607, 1,150,607 past target; round 306: 2,160,207, 1,160,207 past target.)"),
    ("Round-audit detail: 86,892 audits sit in the round2-305 summary files\n"
     "(round 2: 24; rounds 3-18: 48 each; rounds 19-305: 300 each); the 86,907 total",
     "Round-audit detail: 87,192 audits sit in the round2-306 summary files\n"
     "(round 2: 24; rounds 3-18: 48 each; rounds 19-306: 300 each); the 87,207 total"),
    ("20x300x26 + 18x300x27 + 31x300x28 + 1x300x29 + 12x300x30 + 1x300x31 + 1x300x32 = 2,036,319.",
     "20x300x26 + 18x300x27 + 31x300x28 + 1x300x29 + 12x300x30 + 1x300x31 + 2x300x32 = 2,045,919."),
]
for old, new in edits:
    n = text.count(old)
    assert n == 1, f"edit anchor found {n}x (expected 1): {old[:70]!r}"
    text = text.replace(old, new)
    print(f"EDIT 1x {old[:60]!r}")

after = resum(text)
check("Totals after fold 90,710 / 2,160,207", after == (90710, 2160207), str(after))
if not ok:
    print("TOTALS MISMATCH AFTER FOLD — no edits written")
    sys.exit(1)

DATASET.write_text(text)
print("wrote", DATASET)
diff = subprocess.run(["diff", "/home/hatch/workspace/hackathons/DATASET-pre-fold306-backup.md", str(DATASET)],
                      capture_output=True, text=True)
print("--- diff vs pre-fold backup ---")
print(diff.stdout)
print("FOLD COMPLETE: +300 / +9,600 -> 90,710 / 2,160,207")
