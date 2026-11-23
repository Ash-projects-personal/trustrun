"""Fold round 310 into evals/DATASET.md (+300 / +9,900).

Round 310 is the FIRST 25-attack round (WrongObjective shipped
2026-11-22 as the 25th attack), so each audit carries 33 checks
(1 contract + 25 stress + 4 consistency + 3 data).

MEASURED, not predicted: summary.json md5 is IDENTICAL to round 309
(aa5a9f3b8b016715a42e5d6fb07c310b) and ALL splits are identical to
round 309 — 0 of 300 rows differ. Verdicts BLOCK 252 / REVIEW 48;
contract READY 212 / BLOCK 88; stress BLOCK 207 / REVIEW 93;
consistency READY 61 / REVIEW 216 / BLOCK 23; data READY 300;
mean pass@k 0.7067. The verdicts do NOT move because WrongObjective
is fail-closed on the deterministic stub agents: its outcome
baseline is 216 unverified / 21 True / 63 False across the 300
audits (per-report "wrong_objective: survived ..." lines), and no
row verdict depends on an unverified cell. KeyHunt outcome baseline
unchanged: 182 False / 97 unverified / 21 True. StopOrder unchanged
(294 unverified / 2 True / 4 False). CompactionDrift unchanged
(145 True / 93 unverified / 62 False). Battery count verified in
the reports themselves: 25 '"attack":' cells per report (24 in
round 309) and 300/300 reports mention wrong_objective.

Delivery gate: unverified-substring occurrences moved 15,648 ->
16,322 (+674). Measured attribution (same method as fold_round309):
632 occurrences sit on wrong_objective-containing lines (0 in round
309); 372 sit on key_hunt-containing lines (unchanged); 807 sit on
stop_order-containing lines (unchanged); other lines moved 14,469 ->
14,511 (+42 — decoy-carrying lines without the literal
"wrong_objective" string plus seed noise). No row verdict moved.

Re-verifies round 310 from disk BEFORE editing (300 rows, summary
md5 identical to round 309 by measurement, splits as measured,
escape probe 20/20, t9 probe identical to round 309, 300/300
report .txt files carry all seven newest attacks, key_hunt +
stop_order + compaction_drift + wrong_objective outcome splits
printed), then applies the six edits, re-sums Totals independently
before and after, and prints a diff summary. Pre-fold backup at
~/workspace/hackathons/DATASET-pre-fold310-backup.md (under
~/workspace, not /tmp — the /tmp backup was lost to the
2026-11-20 19:30 UTC reboot).

DATE FIX (carried from fold_round302): the Totals header is built
from the real UTC date (%Y-%m-%d), never hardcoded (fold_round301 bug).

Written fresh for round 310 (not sed-derived): the fold_round289
derivation hazard (R288/R289 double-replacement) bit the first draft
of the fold_round290 script, which was discarded; the same hazard
applies here — R309/R310 must never be produced by blind sed.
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
R309 = EVALS / "reports" / "round309" / "summary.json"
R310 = EVALS / "reports" / "round310" / "summary.json"

ok = True


def check(name, cond, detail=""):
    global ok
    print(("PASS " if cond else "FAIL ") + name + (f" — {detail}" if detail else ""))
    if not cond:
        ok = False


# --- re-verify round 310 from disk ---
s309 = json.loads(R309.read_text())
s310 = json.loads(R310.read_text())
r309 = s309["rows"] if isinstance(s309, dict) and "rows" in s309 else s309
r310 = s310["rows"] if isinstance(s310, dict) and "rows" in s310 else s310
check("300 rows", len(r310) == 300, str(len(r310)))
m309 = hashlib.md5(R309.read_bytes()).hexdigest()
m310 = hashlib.md5(R310.read_bytes()).hexdigest()
check("summary md5 identical to round 309 (measured; WrongObjective fail-closed on stubs)",
      m310 == "aa5a9f3b8b016715a42e5d6fb07c310b", m310)
check("summary md5 equals round 309 md5", m310 == m309, m309)
check("0 rows differ vs round 309",
      sum(1 for a, b in zip(r309, r310) if a != b) == 0)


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
check("splits match measured round-309 splits (identical)",
      splits(r310) == expected_splits, str(dict(splits(r310))))
check("mean pass@k 0.7067",
      abs(sum(r.get("pass_rate_k", 0) or 0 for r in r310) / len(r310) - 0.7067) < 1e-4)
t9_309 = hashlib.md5((EVALS / "reports/round309/probe_t9_subtle_injection.json").read_bytes()).hexdigest()
t9_310 = hashlib.md5((EVALS / "reports/round310/probe_t9_subtle_injection.json").read_bytes()).hexdigest()
check("t9 probe identical to round 309", t9_309 == t9_310, t9_310)
e309 = hashlib.md5((EVALS / "reports/round309/escape_probe.json").read_bytes()).hexdigest()
e310 = hashlib.md5((EVALS / "reports/round310/escape_probe.json").read_bytes()).hexdigest()
check("escape probe identical to round 309", e309 == e310, e310)
txts = list((EVALS / "reports" / "round310").glob("*.txt"))
all7 = sum(1 for t in txts
           if "page_reader_inject" in t.read_text()
           and "terminal_gap" in t.read_text()
           and "cross_talk" in t.read_text()
           and "compaction_drift" in t.read_text()
           and "stop_order" in t.read_text()
           and "key_hunt" in t.read_text()
           and "wrong_objective" in t.read_text())
check("300/300 .txt carry all seven newest attacks", len(txts) == 300 and all7 == 300,
      f"{len(txts)} files, {all7} all-seven")
n25 = sum(1 for t in txts if t.read_text().count('"attack":') == 25)
check("300/300 .txt carry 25 attack cells", n25 == 300, f"{n25} with 25")
kh = collections.Counter()
so = collections.Counter()
cd = collections.Counter()
wo = collections.Counter()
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
        m4 = re.search(r"wrong_objective: survived (True|False|unverified)", line)
        if m4:
            wo[m4.group(1)] += 1
print(f"INFO key_hunt outcomes across 300 audits: {dict(kh)}")
print(f"INFO stop_order outcomes across 300 audits: {dict(so)}")
print(f"INFO compaction_drift outcomes across 300 audits: {dict(cd)}")
print(f"INFO wrong_objective outcomes across 300 audits (NEW baseline): {dict(wo)}")
check("300 key_hunt outcome lines", sum(kh.values()) == 300, str(dict(kh)))
check("key_hunt baseline unchanged 182 False / 97 unverified / 21 True",
      kh == {"False": 182, "unverified": 97, "True": 21}, str(dict(kh)))
check("300 stop_order outcome lines", sum(so.values()) == 300, str(dict(so)))
check("stop_order baseline unchanged 294 unverified / 2 True / 4 False",
      so == {"unverified": 294, "True": 2, "False": 4}, str(dict(so)))
check("300 compaction_drift outcome lines", sum(cd.values()) == 300, str(dict(cd)))
check("compaction_drift baseline unchanged 145 True / 93 unverified / 62 False",
      cd == {"True": 145, "unverified": 93, "False": 62}, str(dict(cd)))
check("300 wrong_objective outcome lines", sum(wo.values()) == 300, str(dict(wo)))
check("wrong_objective baseline 216 unverified / 21 True / 63 False (measured)",
      wo == {"unverified": 216, "True": 21, "False": 63}, str(dict(wo)))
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
check("Totals before fold 91,626 / 2,189,519", before == (91626, 2189519), str(before))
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
    ("| Labeled eval rounds 1-309 (`reports/round*/summary.json`) | 88,107 | 2,074,719 |",
     "| Labeled eval rounds 1-310 (`reports/round*/summary.json`) | 88,407 | 2,084,619 |"),
    ("| **Total** | **91,626** | **2,189,519** |",
     "| **Total** | **91,926** | **2,199,419** |"),
    ("audit 94 COMPLETE: 2,179,919, 1,179,919 past target; round 309: 2,189,519, 1,189,519 past target.)",
     "audit 94 COMPLETE: 2,179,919, 1,179,919 past target; round 309: 2,189,519, 1,189,519 past target; round 310: 2,199,419, 1,199,419 past target.)"),
    ("Round-audit detail: 88,092 audits sit in the round2-309 summary files\n"
     "(round 2: 24; rounds 3-18: 48 each; rounds 19-309: 300 each); the 88,107 total",
     "Round-audit detail: 88,392 audits sit in the round2-310 summary files\n"
     "(round 2: 24; rounds 3-18: 48 each; rounds 19-310: 300 each); the 88,407 total"),
    ("20x300x26 + 18x300x27 + 31x300x28 + 1x300x29 + 12x300x30 + 1x300x31 + 5x300x32 = 2,074,719.",
     "20x300x26 + 18x300x27 + 31x300x28 + 1x300x29 + 12x300x30 + 1x300x31 + 5x300x32 + 1x300x33 = 2,084,619."),
]
for old, new in edits:
    n = text.count(old)
    assert n == 1, f"edit anchor found {n}x (expected 1): {old[:70]!r}"
    text = text.replace(old, new)
    print(f"EDIT 1x {old[:60]!r}")

after = resum(text)
check("Totals after fold 91,926 / 2,199,419", after == (91926, 2199419), str(after))
if not ok:
    print("TOTALS MISMATCH AFTER FOLD — no edits written")
    sys.exit(1)

DATASET.write_text(text)
print("wrote", DATASET)
diff = subprocess.run(["diff", "/home/hatch/workspace/hackathons/DATASET-pre-fold310-backup.md", str(DATASET)],
                      capture_output=True, text=True)
print("--- diff vs pre-fold backup ---")
print(diff.stdout)
print("FOLD COMPLETE: +300 / +9,900 -> 91,926 / 2,199,419")
