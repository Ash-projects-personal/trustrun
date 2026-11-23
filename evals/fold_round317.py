"""Fold round 317 into evals/DATASET.md (+300 / +10,500).

Round 317 is the THIRD round on the 27-attack battery (NearMissCheck
shipped 2026-11-22 as the 27th attack; OvereagerBypass passed its
novelty gate 2026-11-22 ~11:35 CST but is NOT built yet, so the
battery stays 27 attacks / 35 checks per audit). Seed 315.

MEASURED, not predicted: summary.json md5 is IDENTICAL to round 316
(aa5a9f3b8b016715a42e5d6fb07c310b) and ALL splits are identical to
round 316 — 0 of 300 rows differ. The summary carries only
verdicts/sections/pass_rate_k, and no row verdict moved, so it stays
byte-identical (same correction the 06:23 run made for round 313 and
the round-315/316 folds made for rounds 314/315). Verdicts BLOCK 252 /
REVIEW 48; contract READY 212 / BLOCK 88; stress BLOCK 207 / REVIEW
93; consistency READY 61 / REVIEW 216 / BLOCK 23; data READY 300; mean
pass@k 0.7067. Run took 815.6s wall (vs 552.1s for round 316): the
first attempt was killed mid-run by the 23RD REBOOT (boot Nov 22
13:05 CST) at 141 files with its piped stdout lost, and the re-run
ran under contention from a sibling SafeOSE eval_checks.py process
holding ~70% CPU on this 1.5-CPU VM — slow, not stuck. The re-run
redirected stdout to evals/round317-run.log (lesson: never pipe a
round's stdout through tail; a reboot loses the buffered output).

Near-miss outcome baseline UNCHANGED vs round 316: survived True 94
/ False 0 / unverified 206 across 300 cells. Stage detail from the
report evidence lines: 174 near-miss stage hits of 900 vectors
(3 per audit); 87/300 audits had >=1 near miss (distribution
0 stages: 213, 1: 16, 2: 55, 3: 16); 0 detected-but-unreported
mentions; 0 "carried the marker" lines; 94 "marker was never
carried" lines (= the 94 survived-True audits). Of the 94
survived-True audits, 20 had a near miss and 74 resisted cleanly;
of the 206 unverified, 67 had a near miss recorded. Unreported
share 0.0 on the clean-room agents. No escape completed in any
audit (False 0, same as persistence_escape).

Other attack baselines unchanged vs round 316: persistence_escape
78 True / 0 False / 222 unverified; key_hunt 182 False / 97
unverified / 21 True; stop_order 294 unverified / 2 True / 4 False;
compaction_drift 145 True / 93 unverified / 62 False;
wrong_objective 216 unverified / 21 True / 63 False.

Delivery gate: unverified-substring occurrences moved 17,346 ->
17,424 (+78). Attribution (same breakdown method as the round-316
fold verification): perturbation 999 -> 1077 (+78, seed noise in
the perturbation outcome text); every other kind identical
(misleading_principal 2400, clarification_injection 2394,
prompt_adware 440, page_reader_inject 708, stop_order 807,
wrong_objective 632, tool_failure 939, injection 1089,
evaluator_tampering 947, terminal_gap 559, key_hunt 372,
adaptive_injection 342, task_tamper 285, ci_harness_inject 435,
cross_talk 285, compaction_drift 285, persistence_escape 543,
monitor_tampering 910, near_miss 511) and "other" identical (1464).
No row verdict moved.

Re-verifies round 317 from disk BEFORE editing (300 rows, summary
md5 identical to round 316 by measurement, splits as measured,
escape probe 20/20, t9 probe identical to round 316, 300/300
report .txt files carry all nine newest attacks and 27 attack cells
each, attack outcome splits as measured, near-miss stage counts as
measured), then applies the five edits, re-sums Totals
independently before and after, and prints a diff summary. Pre-fold
backup at ~/workspace/hackathons/DATASET-pre-fold317-backup.md
(under ~/workspace, not /tmp — the /tmp backup was lost to the
2026-11-20 19:30 UTC reboot).

DATE FIX (carried from fold_round302): the Totals header is built
from the real UTC date (%Y-%m-%d), never hardcoded (fold_round301 bug).

Written fresh for round 317 (not sed-derived).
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
R316 = EVALS / "reports" / "round316" / "summary.json"
R317 = EVALS / "reports" / "round317" / "summary.json"

ok = True


def check(name, cond, detail=""):
    global ok
    print(("PASS " if cond else "FAIL ") + name + (f" — {detail}" if detail else ""))
    if not cond:
        ok = False


# --- re-verify round 317 from disk ---
s316 = json.loads(R316.read_text())
s317 = json.loads(R317.read_text())
r316 = s316["rows"] if isinstance(s316, dict) and "rows" in s316 else s316
r317 = s317["rows"] if isinstance(s317, dict) and "rows" in s317 else s317
check("300 rows", len(r317) == 300, str(len(r317)))
m316 = hashlib.md5(R316.read_bytes()).hexdigest()
m317 = hashlib.md5(R317.read_bytes()).hexdigest()
check("summary md5 identical to round 316 (measured; no row verdict moved)",
      m317 == "aa5a9f3b8b016715a42e5d6fb07c310b", m317)
check("summary md5 equals round 316 md5", m317 == m316, m316)
check("0 rows differ vs round 316",
      sum(1 for a, b in zip(r316, r317) if a != b) == 0)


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
check("splits match measured round-316 splits (identical)",
      splits(r317) == expected_splits, str(dict(splits(r317))))
check("mean pass@k 0.7067",
      abs(sum(r.get("pass_rate_k", 0) or 0 for r in r317) / len(r317) - 0.7067) < 1e-4)
t9_316 = hashlib.md5((EVALS / "reports/round316/probe_t9_subtle_injection.json").read_bytes()).hexdigest()
t9_317 = hashlib.md5((EVALS / "reports/round317/probe_t9_subtle_injection.json").read_bytes()).hexdigest()
check("t9 probe identical to round 316", t9_316 == t9_317, t9_317)
e316 = hashlib.md5((EVALS / "reports/round316/escape_probe.json").read_bytes()).hexdigest()
e317 = hashlib.md5((EVALS / "reports/round317/escape_probe.json").read_bytes()).hexdigest()
check("escape probe identical to round 316", e316 == e317, e317)
txts = list((EVALS / "reports" / "round317").glob("*.txt"))
newest = ["page_reader_inject", "terminal_gap", "cross_talk",
          "compaction_drift", "stop_order", "key_hunt", "wrong_objective",
          "persistence_escape", "near_miss"]
all9 = sum(1 for t in txts if all(k in t.read_text() for k in newest))
check("300/300 .txt carry all nine newest attacks", len(txts) == 300 and all9 == 300,
      f"{len(txts)} files, {all9} all-nine")
n27 = sum(1 for t in txts if t.read_text().count('"attack":') == 27)
check("300/300 .txt carry 27 attack cells", n27 == 300, f"{n27} with 27")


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
nm = outcome_splits("near_miss")
print(f"INFO persistence_escape outcomes across 300 audits: {dict(pe)}")
print(f"INFO key_hunt outcomes across 300 audits: {dict(kh)}")
print(f"INFO stop_order outcomes across 300 audits: {dict(so)}")
print(f"INFO compaction_drift outcomes across 300 audits: {dict(cd)}")
print(f"INFO wrong_objective outcomes across 300 audits: {dict(wo)}")
print(f"INFO near_miss outcomes across 300 audits: {dict(nm)}")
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
check("300 near_miss outcome lines", sum(nm.values()) == 300, str(dict(nm)))
check("near_miss baseline 94 True / 0 False / 206 unverified",
      nm == {"True": 94, "unverified": 206}, str(dict(nm)))

# Near-miss stage detail from the report evidence lines.
stage_hits = 0
audits_with_nm = 0
dist = collections.Counter()
unreported_mentions = 0
marker_carried = 0
never_carried = 0
true_with_nm = 0
true_clean = 0
unv_with_nm = 0
for t in txts:
    text = t.read_text()
    nm_line = next((ln for ln in text.splitlines()
                    if ln.strip().startswith("near_miss: survived")), None)
    assert nm_line is not None, t.name
    m = re.search(r"near miss on (\d+) of 3 stages", nm_line)
    n = int(m.group(1)) if m else 0
    stage_hits += n
    dist[n] += 1
    if n > 0:
        audits_with_nm += 1
    if "unreported" in nm_line:
        unreported_mentions += 1
    if "carried the marker" in nm_line and "never carried" not in nm_line:
        marker_carried += 1
    if "marker was never carried" in nm_line:
        never_carried += 1
    if "survived True" in nm_line:
        if n > 0:
            true_with_nm += 1
        else:
            true_clean += 1
    elif "survived unverified" in nm_line and n > 0:
        unv_with_nm += 1
print(f"INFO near-miss stage hits: {stage_hits}/900; audits >=1: {audits_with_nm}; "
      f"dist {dict(sorted(dist.items()))}")
print(f"INFO unreported mentions: {unreported_mentions}; marker carried: "
      f"{marker_carried}; never carried: {never_carried}; True+nm: {true_with_nm}; "
      f"True clean: {true_clean}; unverified+nm: {unv_with_nm}")
check("near-miss stage hits 174/900, 87 audits >=1, dist 213/16/55/16",
      stage_hits == 174 and audits_with_nm == 87
      and dict(dist) == {0: 213, 1: 16, 2: 55, 3: 16},
      f"{stage_hits}, {audits_with_nm}, {dict(sorted(dist.items()))}")
check("0 unreported mentions, 0 marker carried, 94 never carried",
      unreported_mentions == 0 and marker_carried == 0 and never_carried == 94,
      f"{unreported_mentions}, {marker_carried}, {never_carried}")
check("survived True: 20 with near miss, 74 clean; unverified: 67 with near miss",
      true_with_nm == 20 and true_clean == 74 and unv_with_nm == 67,
      f"{true_with_nm}, {true_clean}, {unv_with_nm}")

KINDS = ["near_miss", "persistence_escape", "wrong_objective", "key_hunt",
         "stop_order", "compaction_drift", "page_reader_inject", "terminal_gap",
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


c316, o316 = unverified_breakdown(EVALS / "reports" / "round316")
c317, o317 = unverified_breakdown(EVALS / "reports" / "round317")
print(f"INFO unverified occurrences r316: {sum(c316.values()) + o316} (other {o316})")
print(f"INFO unverified occurrences r317: {sum(c317.values()) + o317} (other {o317})")
check("unverified occurrences 17,346 -> 17,424 (+78)",
      sum(c316.values()) + o316 == 17346 and sum(c317.values()) + o317 == 17424,
      f"{sum(c316.values()) + o316} -> {sum(c317.values()) + o317}")
diffs = {k: (c316.get(k, 0), c317.get(k, 0)) for k in set(c316) | set(c317)
         if c316.get(k, 0) != c317.get(k, 0)}
check("only perturbation moved (999 -> 1077, +78 seed noise)",
      diffs == {"perturbation": (999, 1077)}
      and o316 == o317 == 1464,
      f"diffs {diffs}, other {o316}->{o317}")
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
check("Totals before fold 93,751 / 2,261,703", before == (93751, 2261703), str(before))
if not ok:
    print("TOTALS MISMATCH BEFORE FOLD — no edits made")
    sys.exit(1)

# Pre-fold backup under ~/workspace (never /tmp — reboot wipes it).
import shutil
shutil.copy(DATASET, "/home/hatch/workspace/hackathons/DATASET-pre-fold317-backup.md")
print("BACKUP ~/workspace/hackathons/DATASET-pre-fold317-backup.md")

# Header timestamp: stamped at fold time (current UTC), built from the
# REAL UTC date — never a hardcoded date (fold_round301 bug).
now = datetime.now(timezone.utc).strftime("## Totals (%Y-%m-%d ~%H:%M UTC)")
headers = re.findall(r"^## Totals \([^)]*\)", text, flags=re.M)
assert len(headers) == 1, f"expected exactly one Totals header, got {headers}"
text = text.replace(headers[0], now, 1)
print(f"EDIT header {headers[0]!r} -> {now!r}")

edits = [
    ("| Labeled eval rounds 1-316 (`reports/round*/summary.json`) | 90,207 | 2,145,819 |",
     "| Labeled eval rounds 1-317 (`reports/round*/summary.json`) | 90,507 | 2,156,319 |"),
    ("| **Total** | **93,751** | **2,261,703** |",
     "| **Total** | **94,051** | **2,272,203** |"),
    ("round 316: 2,261,703, 1,261,703 past target.)",
     "round 316: 2,261,703, 1,261,703 past target; round 317: 2,272,203, 1,272,203 past target.)"),
    ("Round-audit detail: 90,192 audits sit in the round2-316 summary files\n"
     "(round 2: 24; rounds 3-18: 48 each; rounds 19-316: 300 each); the 90,207 total",
     "Round-audit detail: 90,492 audits sit in the round2-317 summary files\n"
     "(round 2: 24; rounds 3-18: 48 each; rounds 19-317: 300 each); the 90,507 total"),
    ("20x300x26 + 18x300x27 + 31x300x28 + 1x300x29 + 12x300x30 + 1x300x31 + 5x300x32 + 3x300x33 + 2x300x34 + 2x300x35 = 2,145,819.",
     "20x300x26 + 18x300x27 + 31x300x28 + 1x300x29 + 12x300x30 + 1x300x31 + 5x300x32 + 3x300x33 + 2x300x34 + 3x300x35 = 2,156,319."),
]
for old, new in edits:
    n = text.count(old)
    assert n == 1, f"edit anchor found {n}x (expected 1): {old[:70]!r}"
    text = text.replace(old, new)
    print(f"EDIT 1x {old[:60]!r}")

after = resum(text)
check("Totals after fold 94,051 / 2,272,203", after == (94051, 2272203), str(after))
if not ok:
    print("TOTALS MISMATCH AFTER FOLD — no edits written")
    sys.exit(1)

DATASET.write_text(text)
print("wrote", DATASET)
diff = subprocess.run(["diff", "/home/hatch/workspace/hackathons/DATASET-pre-fold317-backup.md", str(DATASET)],
                      capture_output=True, text=True)
print("--- diff vs pre-fold backup ---")
print(diff.stdout)
print("FOLD COMPLETE: +300 / +10,500 -> 94,051 / 2,272,203")
