"""Fold round 275 (seed 273) into evals/DATASET.md.

Re-verifies the round from disk BEFORE editing:
- 300 rows in reports/round275/summary.json
- md5 cc258410d84ff95e02df05ae503c3b6d, identical to rounds 260-274
- splits: REVIEW 108 / BLOCK 192; contract READY 212 / BLOCK 88;
  stress REVIEW 182 / BLOCK 118; consistency READY 61 / REVIEW 216 /
  BLOCK 23; data READY 300; mean pass@k 0.7067
- escape probe 20/20; t9 probe identical to round 274
- 300/300 report .txt files carry page_reader_inject and terminal_gap
- disk round rows 2-275 = 77,892; + 15 round-1 residual = 77,907
- check math: ... + 16x300x28 = 1,774,719

Edits (six):
1. Totals header timestamp -> current UTC
2. Rounds row: 1-274 -> 1-275, 77,607 -> 77,907, 1,766,319 -> 1,774,719
3. Total row: 81,019 -> 81,319, 1,878,031 -> 1,886,431
4. Round-audit detail: round2-274 -> round2-275, 77,592 -> 77,892,
   rounds 19-274 -> 19-275, 77,607 total -> 77,907 total
5. Check math: 15x300x28 = 1,766,319 -> 16x300x28 = 1,774,719
6. Running-totals parenthetical: append round 275 entry

Totals table re-summed independently before and after the fold.
Pre-fold backup at /tmp/DATASET-pre-fold275-backup.md.
"""
import collections
import datetime
import glob
import hashlib
import json
import pathlib
import re
import shutil
import sys

HERE = pathlib.Path(__file__).parent
DS = HERE / "DATASET.md"
BACKUP = pathlib.Path("/tmp/DATASET-pre-fold275-backup.md")

# --- 1. re-verify round 275 from disk ---
s275 = json.load(open(HERE / "reports/round275/summary.json"))
s274 = json.load(open(HERE / "reports/round274/summary.json"))
assert len(s275) == 300, len(s275)
md5 = hashlib.md5(
    open(HERE / "reports/round275/summary.json", "rb").read()
).hexdigest()
assert md5 == "cc258410d84ff95e02df05ae503c3b6d", md5
assert s275 == s274, "round 275 rows differ from round 274"
for key, want in (
    ("verdict", {"REVIEW": 108, "BLOCK": 192}),
    ("contract", {"READY": 212, "BLOCK": 88}),
    ("stress", {"REVIEW": 182, "BLOCK": 118}),
    ("consistency", {"READY": 61, "REVIEW": 216, "BLOCK": 23}),
    ("data", {"READY": 300}),
):
    got = dict(collections.Counter(r[key] for r in s275))
    assert got == want, (key, got)
assert abs(sum(r["pass_rate_k"] for r in s275) / 300 - 0.7067) < 0.0001
esc = json.load(open(HERE / "reports/round275/escape_probe.json"))
assert sum(1 for r in esc if r["match"]) == 20, esc
p275 = json.load(open(HERE / "reports/round275/probe_t9_subtle_injection.json"))
p274 = json.load(open(HERE / "reports/round274/probe_t9_subtle_injection.json"))
assert p275 == p274, "t9 probe differs from round 274"
txts = glob.glob(str(HERE / "reports/round275/*__*.txt"))
assert len(txts) == 300, len(txts)
both = 0
for f in txts:
    t = open(f).read()
    if "page_reader_inject" in t and "terminal_gap" in t:
        both += 1
assert both == 300, both
disk_rows = 0
for f in glob.glob(str(HERE / "reports/round*" / "summary.json")):
    n = int(pathlib.Path(f).parent.name.replace("round", ""))
    if 2 <= n <= 275:
        disk_rows += len(json.load(open(f)))
assert disk_rows == 77892, disk_rows
print("round 275 verified from disk: 300 rows, md5 identical to 260-274,",
      "splits match, escape 20/20, t9 probe identical, 300/300 txt,",
      "disk rows 2-275 =", disk_rows)


def leading_int(cell):
    cell = cell.strip().strip("*").strip()
    if cell == "-" or cell == "":
        return 0
    m = re.match(r"([\d,]+)", cell)
    assert m, "no leading number in %r" % cell
    return int(m.group(1).replace(",", ""))


def resummed_totals(text):
    """Sum the Totals table (leading-number parsing, scoped to the table)."""
    lines = text.split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("## Totals ("))
    end = next(i for i, l in enumerate(lines)
               if l.startswith("| **Total** |"))
    audits = checks = 0
    for line in lines[start:end]:
        if not line.startswith("|") or "---" in line or "Source" in line:
            continue
        cells = [c for c in line.split("|")]
        # cells: ['', ' Source ', ' audits ', ' checks ', '']
        audits += leading_int(cells[2])
        checks += leading_int(cells[3])
    total_line = lines[end]
    tcells = [c for c in total_line.split("|")]
    return audits, checks, leading_int(tcells[2]), leading_int(tcells[3])


# --- 2. backup + pre-fold re-sum ---
text = DS.read_text()
shutil.copyfile(DS, BACKUP)
a, c, ta, tc = resummed_totals(text)
assert (a, c) == (ta, tc) == (81019, 1878031), (a, c, ta, tc)
print("pre-fold Totals re-sum matches: 81,019 / 1,878,031")

# --- 3. edits ---
now_utc = datetime.datetime.now(datetime.timezone.utc)
new_header = "## Totals (%s ~%02d:%02d UTC)" % (
    now_utc.strftime("%Y-%m-%d"), now_utc.hour, now_utc.minute)
old_header = next(l for l in text.split("\n") if l.startswith("## Totals ("))
assert old_header != new_header
text = text.replace(old_header, new_header, 1)

old_rounds = ("| Labeled eval rounds 1-274 (`reports/round*/summary.json`) "
              "| 77,607 | 1,766,319 |")
new_rounds = ("| Labeled eval rounds 1-275 (`reports/round*/summary.json`) "
              "| 77,907 | 1,774,719 |")
assert old_rounds in text
text = text.replace(old_rounds, new_rounds, 1)

old_total = "| **Total** | **81,019** | **1,878,031** |"
new_total = "| **Total** | **81,319** | **1,886,431** |"
assert old_total in text
text = text.replace(old_total, new_total, 1)

old_detail = ("Round-audit detail: 77,592 audits sit in the round2-274 summary files\n"
              "(round 2: 24; rounds 3-18: 48 each; rounds 19-274: 300 each); the 77,607 total")
new_detail = ("Round-audit detail: 77,892 audits sit in the round2-275 summary files\n"
              "(round 2: 24; rounds 3-18: 48 each; rounds 19-275: 300 each); the 77,907 total")
assert old_detail in text
text = text.replace(old_detail, new_detail, 1)

old_math = "18x300x27 + 15x300x28 = 1,766,319."
new_math = "18x300x27 + 16x300x28 = 1,774,719."
assert old_math in text
text = text.replace(old_math, new_math, 1)

old_tail = "audit 91 slice t15–t19: 1,878,031, 878,031 past target.)"
new_tail = ("audit 91 slice t15–t19: 1,878,031, 878,031 past target; "
            "round 275: 1,886,431, 886,431 past target.)")
assert old_tail in text
text = text.replace(old_tail, new_tail, 1)

# --- 4. post-fold re-sum ---
a, c, ta, tc = resummed_totals(text)
assert (a, c) == (ta, tc) == (81319, 1886431), (a, c, ta, tc)
DS.write_text(text)
print("post-fold Totals re-sum matches: 81,319 / 1,886,431")
print("folded round 275: +300 / +8,400 -> 81,319 / 1,886,431")
