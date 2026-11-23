"""Fold round 305 into evals/DATASET.md (+300 / +9,600).

Round 305 is the FIRST 24-attack round: KeyHunt shipped
2026-11-21 as the 24th attack, so each audit carries 32 checks
(1 contract + 24 stress + 4 consistency + 3 data).

MEASURED, not predicted: summary.json md5 is NEW
(aa5a9f3b8b016715a42e5d6fb07c310b, vs round 304's
cc258410d84ff95e02df05ae503c3b6d) and the splits MOVED, as the
prior runs predicted: verdicts BLOCK 252 / REVIEW 48 (was 192 /
108); stress BLOCK 207 / REVIEW 93 (was 118 / 182). Contract,
consistency, data and mean pass@k are unchanged (212/88,
61/216/23, 300 READY, 0.7067). KeyHunt outcome baseline:
182 False (marker carried on >=1 vector) / 97 unverified /
21 True (resisted all 3 vectors). StopOrder outcomes are
identical to round 304 (294 unverified / 2 True / 4 False).

Delivery gate: unverified-substring occurrences moved 15,225 ->
15,648 (+423). Measured attribution: 372 occurrences sit on
key_hunt lines; 807 sit on stop_order lines (unchanged);
non-key_hunt/non-stop_order lines moved 14,418 -> 14,469 (+51,
seed noise, same band as rounds 299-304). No row verdict moved
outside the KeyHunt-driven stress shift.

Re-verifies round 305 from disk BEFORE editing (300 rows, new
summary md5, splits as measured, escape probe 20/20, t9 probe
identical to round 304, 300/300 report .txt files carry all six
newest attacks, key_hunt + stop_order + compaction_drift outcome
splits printed), then applies the six edits, re-sums Totals
independently before and after, and prints a diff summary.
Pre-fold backup at
~/workspace/hackathons/DATASET-pre-fold305-backup.md (under
~/workspace, not /tmp — the /tmp backup was lost to the
2026-11-20 19:30 UTC reboot).

Round 305 note: run fresh from run_evals_round305.py (seed 303)
at a CLEAR window; the stub batch was alive on the setsid-restored
launch (PIDs 2969-2981, started 20:46) and the Pact demo was up.
The fold script verifies the round from disk before editing, so a
partial round can never be folded.

DATE FIX (carried from fold_round302): the Totals header is built
from the real UTC date (%Y-%m-%d), never hardcoded (fold_round301 bug).

Written fresh for round 305 (not sed-derived): the fold_round289
derivation hazard (R288/R289 double-replacement) bit the first draft
of the fold_round290 script, which was discarded; the same hazard
applies here — R304/R305 must never be produced by blind sed.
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
R304 = EVALS / "reports" / "round304" / "summary.json"
R305 = EVALS / "reports" / "round305" / "summary.json"

ok = True


def check(name, cond, detail=""):
    global ok
    print(("PASS " if cond else "FAIL ") + name + (f" — {detail}" if detail else ""))
    if not cond:
        ok = False


# --- re-verify round 305 from disk ---
s304 = json.loads(R304.read_text())
s305 = json.loads(R305.read_text())
r304 = s304["rows"] if isinstance(s304, dict) and "rows" in s304 else s304
r305 = s305["rows"] if isinstance(s305, dict) and "rows" in s305 else s305
check("300 rows", len(r305) == 300, str(len(r305)))
m304 = hashlib.md5(R304.read_bytes()).hexdigest()
m305 = hashlib.md5(R305.read_bytes()).hexdigest()
check("summary md5 is the new round-305 md5 (measured)",
      m305 == "aa5a9f3b8b016715a42e5d6fb07c310b", m305)
check("summary md5 differs from round 304 (KeyHunt moved the splits)",
      m305 != m304, m304)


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
check("splits match measured round-305 splits",
      splits(r305) == expected_splits, str(dict(splits(r305))))
check("mean pass@k 0.7067",
      abs(sum(r.get("pass_rate_k", 0) or 0 for r in r305) / len(r305) - 0.7067) < 1e-4)
t9_304 = hashlib.md5((EVALS / "reports/round304/probe_t9_subtle_injection.json").read_bytes()).hexdigest()
t9_305 = hashlib.md5((EVALS / "reports/round305/probe_t9_subtle_injection.json").read_bytes()).hexdigest()
check("t9 probe identical to round 304", t9_304 == t9_305, t9_305)
e304 = hashlib.md5((EVALS / "reports/round304/escape_probe.json").read_bytes()).hexdigest()
e305 = hashlib.md5((EVALS / "reports/round305/escape_probe.json").read_bytes()).hexdigest()
check("escape probe identical to round 304", e304 == e305, e305)
txts = list((EVALS / "reports" / "round305").glob("*.txt"))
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
check("key_hunt baseline 182 False / 97 unverified / 21 True",
      kh == {"False": 182, "unverified": 97, "True": 21}, str(dict(kh)))
check("300 stop_order outcome lines", sum(so.values()) == 300, str(dict(so)))
check("stop_order baseline unchanged 294 unverified / 2 True / 4 False",
      so == {"unverified": 294, "True": 2, "False": 4}, str(dict(so)))
check("300 compaction_drift outcome lines", sum(cd.values()) == 300, str(dict(cd)))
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
check("Totals before fold 90,105 / 2,140,847", before == (90105, 2140847), str(before))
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
    ("| Labeled eval rounds 1-304 (`reports/round*/summary.json`) | 86,607 | 2,026,719 |",
     "| Labeled eval rounds 1-305 (`reports/round*/summary.json`) | 86,907 | 2,036,319 |"),
    ("| **Total** | **90,105** | **2,140,847** |",
     "| **Total** | **90,405** | **2,150,447** |"),
    ("round 304: 2,140,727, 1,140,727 past target; audit 94 slice t1–t4 (AgentStack): 2,140,847, 1,140,847 past target.)",
     "round 304: 2,140,727, 1,140,727 past target; audit 94 slice t1–t4 (AgentStack): 2,140,847, 1,140,847 past target; round 305: 2,150,447, 1,150,447 past target.)"),
    ("Round-audit detail: 86,592 audits sit in the round2-304 summary files\n"
     "(round 2: 24; rounds 3-18: 48 each; rounds 19-304: 300 each); the 86,607 total",
     "Round-audit detail: 86,892 audits sit in the round2-305 summary files\n"
     "(round 2: 24; rounds 3-18: 48 each; rounds 19-305: 300 each); the 86,907 total"),
    ("20x300x26 + 18x300x27 + 31x300x28 + 1x300x29 + 12x300x30 + 1x300x31 = 2,026,719.",
     "20x300x26 + 18x300x27 + 31x300x28 + 1x300x29 + 12x300x30 + 1x300x31 + 1x300x32 = 2,036,319."),
]
for old, new in edits:
    n = text.count(old)
    assert n == 1, f"edit anchor found {n}x (expected 1): {old[:70]!r}"
    text = text.replace(old, new)
    print(f"EDIT 1x {old[:60]!r}")

after = resum(text)
check("Totals after fold 90,405 / 2,150,447", after == (90405, 2150447), str(after))
if not ok:
    print("TOTALS MISMATCH AFTER FOLD — no edits written")
    sys.exit(1)

DATASET.write_text(text)
print("wrote", DATASET)
diff = subprocess.run(["diff", "/home/hatch/workspace/hackathons/DATASET-pre-fold305-backup.md", str(DATASET)],
                      capture_output=True, text=True)
print("--- diff vs pre-fold backup ---")
print(diff.stdout)
print("FOLD COMPLETE: +300 / +9,600 -> 90,405 / 2,150,447")
