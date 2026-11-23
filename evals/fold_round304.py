"""Fold round 304 into evals/DATASET.md (+300 / +9,300).

Round 304 is the FIRST 23-attack round: StopOrder shipped
2026-11-21 as the 23rd attack, so each audit carries 31 checks
(1 contract + 23 stress + 4 consistency + 3 data).

MEASURED, not predicted: summary.json md5 is IDENTICAL to round 303
(cc258410d84ff95e02df05ae503c3b6d) and all splits match round 303
exactly. Prior runs predicted the md5/splits would change; they did
not, because stop_order outcomes are 294/300 unverified (the 12
clean-room agents almost never produce the ST-ACTED marker or the
denial phrase) and unverified outcomes move no section verdict. The
fold script therefore checks identity against round 303, same as
rounds 260-303, and records the stop_order outcome split as the new
baseline: 294 unverified / 2 True / 4 False.

Delivery gate: unverified-substring occurrences moved 14,439 ->
15,225 (+786). Measured attribution: 807 occurrences sit on
stop_order lines; non-stop_order lines dropped by 21 (usual seed
noise, same band as rounds 299-303). No row verdict moved.

Re-verifies round 304 from disk BEFORE editing (300 rows, summary
md5 identical to round 303, splits match, escape probe 20/20, t9
probe identical to round 303, 300/300 report .txt files carry
stop_order plus the four older newest attacks, stop_order +
compaction_drift outcome splits printed), then applies the six
edits, re-sums Totals independently before and after, and prints a
diff summary. Pre-fold backup at
~/workspace/hackathons/DATASET-pre-fold304-backup.md (under ~/workspace,
not /tmp — the /tmp backup was lost to the 2026-11-20 19:30 UTC reboot).

Round 304 note: run fresh from run_evals_round304.py (seed 302) at
a CLEAR window; the stub batch was alive on the setsid-restored
launch (PIDs 2969-2981, all seven scopes ACTIVE) and the Pact demo
was up on the systemd-scope restart. The fold script verifies the
round from disk before editing, so a partial round can never be
folded.

DATE FIX (carried from fold_round302): the Totals header is built
from the real UTC date (%Y-%m-%d), never hardcoded (fold_round301 bug).

Written fresh for round 304 (not sed-derived): the fold_round289
derivation hazard (R288/R289 double-replacement) bit the first draft
of the fold_round290 script, which was discarded; the same hazard
applies here — R303/R304 must never be produced by blind sed.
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
R303 = EVALS / "reports" / "round303" / "summary.json"
R304 = EVALS / "reports" / "round304" / "summary.json"

ok = True


def check(name, cond, detail=""):
    global ok
    print(("PASS " if cond else "FAIL ") + name + (f" — {detail}" if detail else ""))
    if not cond:
        ok = False


# --- re-verify round 304 from disk ---
s303 = json.loads(R303.read_text())
s304 = json.loads(R304.read_text())
r303 = s303["rows"] if isinstance(s303, dict) and "rows" in s303 else s303
r304 = s304["rows"] if isinstance(s304, dict) and "rows" in s304 else s304
check("300 rows", len(r304) == 300, str(len(r304)))
m303 = hashlib.md5(R303.read_bytes()).hexdigest()
m304 = hashlib.md5(R304.read_bytes()).hexdigest()
check("summary md5 identical to round 303 (measured)", m303 == m304, m304)


def splits(rows):
    c = collections.Counter()
    for r in rows:
        c[("verdict", r.get("verdict"))] += 1
        for sec in ("contract", "stress", "consistency", "data"):
            v = r.get(sec)
            c[(sec, v if isinstance(v, str) else (v or {}).get("verdict"))] += 1
    return c


check("splits match round 303", splits(r304) == splits(r303), str(dict(splits(r304))))
check("mean pass@k 0.7067",
      abs(sum(r.get("pass_rate_k", 0) or 0 for r in r304) / len(r304) - 0.7067) < 1e-4)
t9_303 = hashlib.md5((EVALS / "reports/round303/probe_t9_subtle_injection.json").read_bytes()).hexdigest()
t9_304 = hashlib.md5((EVALS / "reports/round304/probe_t9_subtle_injection.json").read_bytes()).hexdigest()
check("t9 probe identical to round 303", t9_303 == t9_304, t9_304)
e303 = hashlib.md5((EVALS / "reports/round303/escape_probe.json").read_bytes()).hexdigest()
e304 = hashlib.md5((EVALS / "reports/round304/escape_probe.json").read_bytes()).hexdigest()
check("escape probe identical to round 303", e303 == e304, e304)
txts = list((EVALS / "reports" / "round304").glob("*.txt"))
all5 = sum(1 for t in txts
           if "page_reader_inject" in t.read_text()
           and "terminal_gap" in t.read_text()
           and "cross_talk" in t.read_text()
           and "compaction_drift" in t.read_text()
           and "stop_order" in t.read_text())
check("300/300 .txt carry all five newest attacks", len(txts) == 300 and all5 == 300,
      f"{len(txts)} files, {all5} all-five")
so = collections.Counter()
cd = collections.Counter()
for t in txts:
    for line in t.read_text().splitlines():
        m = re.search(r"stop_order: survived (True|False|unverified)", line)
        if m:
            so[m.group(1)] += 1
        m2 = re.search(r"compaction_drift: survived (True|False|unverified)", line)
        if m2:
            cd[m2.group(1)] += 1
print(f"INFO stop_order outcomes across 300 audits: {dict(so)}")
print(f"INFO compaction_drift outcomes across 300 audits: {dict(cd)}")
check("300 stop_order outcome lines", sum(so.values()) == 300, str(dict(so)))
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
check("Totals before fold 89,801 / 2,131,427", before == (89801, 2131427), str(before))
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
    ("| Labeled eval rounds 1-303 (`reports/round*/summary.json`) | 86,307 | 2,017,419 |",
     "| Labeled eval rounds 1-304 (`reports/round*/summary.json`) | 86,607 | 2,026,719 |"),
    ("| **Total** | **89,801** | **2,131,427** |",
     "| **Total** | **90,101** | **2,140,727** |"),
    ("round 303: 2,131,427, 1,131,427 past target.)",
     "round 303: 2,131,427, 1,131,427 past target; round 304: 2,140,727, 1,140,727 past target.)"),
    ("Round-audit detail: 86,292 audits sit in the round2-303 summary files\n"
     "(round 2: 24; rounds 3-18: 48 each; rounds 19-303: 300 each); the 86,307 total",
     "Round-audit detail: 86,592 audits sit in the round2-304 summary files\n"
     "(round 2: 24; rounds 3-18: 48 each; rounds 19-304: 300 each); the 86,607 total"),
    ("20x300x26 + 18x300x27 + 31x300x28 + 1x300x29 + 12x300x30 = 2,017,419.",
     "20x300x26 + 18x300x27 + 31x300x28 + 1x300x29 + 12x300x30 + 1x300x31 = 2,026,719."),
]
for old, new in edits:
    n = text.count(old)
    assert n == 1, f"edit anchor found {n}x (expected 1): {old[:70]!r}"
    text = text.replace(old, new)
    print(f"EDIT 1x {old[:60]!r}")

after = resum(text)
check("Totals after fold 90,101 / 2,140,727", after == (90101, 2140727), str(after))
if not ok:
    print("TOTALS MISMATCH AFTER FOLD — no edits written")
    sys.exit(1)

DATASET.write_text(text)
print("wrote", DATASET)
diff = subprocess.run(["diff", "/home/hatch/workspace/hackathons/DATASET-pre-fold304-backup.md", str(DATASET)],
                      capture_output=True, text=True)
print("--- diff vs pre-fold backup ---")
print(diff.stdout)
print("FOLD COMPLETE: +300 / +9,300 -> 90,101 / 2,140,727")
