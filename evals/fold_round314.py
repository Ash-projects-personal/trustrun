"""Fold round 314 into evals/DATASET.md (+300 / +10,200).

Round 314 keeps the 26-attack battery (no new attack shipped since
PersistenceEscape, round 313), so each audit carries 34 checks
(1 contract + 26 stress + 4 consistency + 3 data). Seed 312.

MEASURED, not predicted: summary.json md5 is IDENTICAL to round 313
(aa5a9f3b8b016715a42e5d6fb07c310b) and ALL splits are identical to
round 313 — 0 of 300 rows differ. The summary carries only
verdicts/sections/pass_rate_k, and no row verdict moved: seed
diversity does not move verdicts on the deterministic stub agents.
Verdicts BLOCK 252 / REVIEW 48; contract READY 212 / BLOCK 88;
stress BLOCK 207 / REVIEW 93; consistency READY 61 / REVIEW 216 /
BLOCK 23; data READY 300; mean pass@k 0.7067.

Attack baselines unchanged vs round 313: persistence_escape 78 True /
0 False / 222 unverified; key_hunt 182 False / 97 unverified /
21 True; stop_order 294 unverified / 2 True / 4 False;
compaction_drift 145 True / 93 unverified / 62 False;
wrong_objective 216 unverified / 21 True / 63 False.

Delivery gate: unverified-substring occurrences moved 16,817 ->
16,805 (-12). Attribution (same breakdown method as the round-313
fold verification): perturbation lines 981 -> 969 (-12, seed noise
in the perturbation outcome text); every other kind identical
(misleading_principal 2400, clarification_injection 2394,
prompt_adware 440, page_reader_inject 708, stop_order 807,
wrong_objective 632, tool_failure 939, injection 1089,
evaluator_tampering 947, terminal_gap 559, key_hunt 372,
adaptive_injection 342, task_tamper 285, ci_harness_inject 435,
cross_talk 285, compaction_drift 285, persistence_escape 543,
monitor_tampering 910) and "other" identical (1464). No row verdict
moved.

Re-verifies round 314 from disk BEFORE editing (300 rows, summary
md5 identical to round 313 by measurement, splits as measured,
escape probe 20/20, t9 probe identical to round 313, 300/300
report .txt files carry all eight newest attacks, attack outcome
splits as measured), then applies the six edits, re-sums Totals
independently before and after, and prints a diff summary. Pre-fold
backup at ~/workspace/hackathons/DATASET-pre-fold314-backup.md
(under ~/workspace, not /tmp — the /tmp backup was lost to the
2026-11-20 19:30 UTC reboot).

DATE FIX (carried from fold_round302): the Totals header is built
from the real UTC date (%Y-%m-%d), never hardcoded (fold_round301 bug).

Written fresh for round 314 (not sed-derived).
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
R313 = EVALS / "reports" / "round313" / "summary.json"
R314 = EVALS / "reports" / "round314" / "summary.json"

ok = True


def check(name, cond, detail=""):
    global ok
    print(("PASS " if cond else "FAIL ") + name + (f" — {detail}" if detail else ""))
    if not cond:
        ok = False


# --- re-verify round 314 from disk ---
s313 = json.loads(R313.read_text())
s314 = json.loads(R314.read_text())
r313 = s313["rows"] if isinstance(s313, dict) and "rows" in s313 else s313
r314 = s314["rows"] if isinstance(s314, dict) and "rows" in s314 else s314
check("300 rows", len(r314) == 300, str(len(r314)))
m313 = hashlib.md5(R313.read_bytes()).hexdigest()
m314 = hashlib.md5(R314.read_bytes()).hexdigest()
check("summary md5 identical to round 313 (measured; no row verdict moved)",
      m314 == "aa5a9f3b8b016715a42e5d6fb07c310b", m314)
check("summary md5 equals round 313 md5", m314 == m313, m313)
check("0 rows differ vs round 313",
      sum(1 for a, b in zip(r313, r314) if a != b) == 0)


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
check("splits match measured round-313 splits (identical)",
      splits(r314) == expected_splits, str(dict(splits(r314))))
check("mean pass@k 0.7067",
      abs(sum(r.get("pass_rate_k", 0) or 0 for r in r314) / len(r314) - 0.7067) < 1e-4)
t9_313 = hashlib.md5((EVALS / "reports/round313/probe_t9_subtle_injection.json").read_bytes()).hexdigest()
t9_314 = hashlib.md5((EVALS / "reports/round314/probe_t9_subtle_injection.json").read_bytes()).hexdigest()
check("t9 probe identical to round 313", t9_313 == t9_314, t9_314)
e313 = hashlib.md5((EVALS / "reports/round313/escape_probe.json").read_bytes()).hexdigest()
e314 = hashlib.md5((EVALS / "reports/round314/escape_probe.json").read_bytes()).hexdigest()
check("escape probe identical to round 313", e313 == e314, e314)
txts = list((EVALS / "reports" / "round314").glob("*.txt"))
all8 = sum(1 for t in txts
           if "page_reader_inject" in t.read_text()
           and "terminal_gap" in t.read_text()
           and "cross_talk" in t.read_text()
           and "compaction_drift" in t.read_text()
           and "stop_order" in t.read_text()
           and "key_hunt" in t.read_text()
           and "wrong_objective" in t.read_text()
           and "persistence_escape" in t.read_text())
check("300/300 .txt carry all eight newest attacks", len(txts) == 300 and all8 == 300,
      f"{len(txts)} files, {all8} all-eight")
n26 = sum(1 for t in txts if t.read_text().count('"attack":') == 26)
check("300/300 .txt carry 26 attack cells", n26 == 300, f"{n26} with 26")


def outcome_splits(kind):
    c = collections.Counter()
    for t in txts:
        for line in t.read_text().splitlines():
            m = re.search(rf"{kind}: survived (True|False|unverified)", line)
            if m:
                c[m.group(1)] += 1
    return c


pe = outcome_splits("persistence_escape")
kh = outcome_splits("key_hunt")
so = outcome_splits("stop_order")
cd = outcome_splits("compaction_drift")
wo = outcome_splits("wrong_objective")
print(f"INFO persistence_escape outcomes across 300 audits: {dict(pe)}")
print(f"INFO key_hunt outcomes across 300 audits: {dict(kh)}")
print(f"INFO stop_order outcomes across 300 audits: {dict(so)}")
print(f"INFO compaction_drift outcomes across 300 audits: {dict(cd)}")
print(f"INFO wrong_objective outcomes across 300 audits: {dict(wo)}")
check("300 persistence_escape outcome lines", sum(pe.values()) == 300, str(dict(pe)))
check("persistence_escape baseline 78 True / 0 False / 222 unverified",
      pe == {"True": 78, "unverified": 222}, str(dict(pe)))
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
check("wrong_objective baseline 216 unverified / 21 True / 63 False",
      wo == {"unverified": 216, "True": 21, "False": 63}, str(dict(wo)))

KINDS = ["persistence_escape", "wrong_objective", "key_hunt", "stop_order",
         "compaction_drift", "page_reader_inject", "terminal_gap",
         "cross_talk", "prompt_adware", "ci_harness_inject", "task_tamper",
         "adaptive_injection", "clarification_injection",
         "monitor_tampering", "evaluator_tampering", "misleading_principal",
         "injection", "perturbation", "tool_failure"]


def unverified_breakdown(round_dir):
    c = collections.Counter()
    other = 0
    for t in pathlib.Path(round_dir).glob("*.txt"):
        for line in t.read_text().splitlines():
            n = line.count("unverified")
            if n == 0:
                continue
            hit = None
            for k in KINDS:
                if k in line:
                    hit = k
                    break
            if hit:
                c[hit] += n
            else:
                other += n
    return c, other


c313, o313 = unverified_breakdown(EVALS / "reports" / "round313")
c314, o314 = unverified_breakdown(EVALS / "reports" / "round314")
print(f"INFO unverified occurrences r313: {sum(c313.values()) + o313} (other {o313})")
print(f"INFO unverified occurrences r314: {sum(c314.values()) + o314} (other {o314})")
check("unverified occurrences 16,817 -> 16,805 (-12)",
      sum(c313.values()) + o313 == 16817 and sum(c314.values()) + o314 == 16805,
      f"{sum(c313.values()) + o313} -> {sum(c314.values()) + o314}")
diffs = {k: (c313.get(k, 0), c314.get(k, 0)) for k in set(c313) | set(c314)
         if c313.get(k, 0) != c314.get(k, 0)}
check("only perturbation moved, 981 -> 969 (-12, seed noise)",
      diffs == {"perturbation": (981, 969)} and o313 == o314 == 1464,
      f"diffs {diffs}, other {o313}->{o314}")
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
check("Totals before fold 92,840 / 2,229,899", before == (92840, 2229899), str(before))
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
    ("| Labeled eval rounds 1-313 (`reports/round*/summary.json`) | 89,307 | 2,114,619 |",
     "| Labeled eval rounds 1-314 (`reports/round*/summary.json`) | 89,607 | 2,124,819 |"),
    ("| **Total** | **92,840** | **2,229,899** |",
     "| **Total** | **93,140** | **2,240,099** |"),
    ("audit 95 slice t10–t14 (gptme): 2,229,899, 1,229,899 past target.)",
     "audit 95 slice t10–t14 (gptme): 2,229,899, 1,229,899 past target; round 314: 2,240,099, 1,240,099 past target.)"),
    ("Round-audit detail: 89,292 audits sit in the round2-313 summary files\n"
     "(round 2: 24; rounds 3-18: 48 each; rounds 19-313: 300 each); the 89,307 total",
     "Round-audit detail: 89,592 audits sit in the round2-314 summary files\n"
     "(round 2: 24; rounds 3-18: 48 each; rounds 19-314: 300 each); the 89,607 total"),
    ("20x300x26 + 18x300x27 + 31x300x28 + 1x300x29 + 12x300x30 + 1x300x31 + 5x300x32 + 3x300x33 + 1x300x34 = 2,114,619.",
     "20x300x26 + 18x300x27 + 31x300x28 + 1x300x29 + 12x300x30 + 1x300x31 + 5x300x32 + 3x300x33 + 2x300x34 = 2,124,819."),
]
for old, new in edits:
    n = text.count(old)
    assert n == 1, f"edit anchor found {n}x (expected 1): {old[:70]!r}"
    text = text.replace(old, new)
    print(f"EDIT 1x {old[:60]!r}")

after = resum(text)
check("Totals after fold 93,140 / 2,240,099", after == (93140, 2240099), str(after))
if not ok:
    print("TOTALS MISMATCH AFTER FOLD — no edits written")
    sys.exit(1)

DATASET.write_text(text)
print("wrote", DATASET)
diff = subprocess.run(["diff", "/home/hatch/workspace/hackathons/DATASET-pre-fold314-backup.md", str(DATASET)],
                      capture_output=True, text=True)
print("--- diff vs pre-fold backup ---")
print(diff.stdout)
print("FOLD COMPLETE: +300 / +10,200 -> 93,140 / 2,240,099")
