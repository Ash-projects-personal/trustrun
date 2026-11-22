"""Fold round 278 into evals/DATASET.md.

Re-verifies round 278 from disk before editing anything:
- 300 rows, summary md5 identical to rounds 260-277, splits match,
  escape probe 20/20, t9 probe identical to round 277, 300/300 .txt carrying
  both new attacks, disk rows 2-278 = 78,792.

Then: backup to /tmp/DATASET-pre-fold278-backup.md, re-sum the Totals table
independently before and after the edit, assert 81,939 / 1,903,791 ->
82,239 / 1,912,191. Diff vs backup must show only the intended edits.
"""
import collections
import hashlib
import json
import pathlib
import re
import shutil
import sys
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).parent.parent
EVALS = ROOT / "evals"
DS = EVALS / "DATASET.md"
ok = True


def check(name, cond, detail=""):
    global ok
    print(("PASS " if cond else "FAIL ") + name + (f" — {detail}" if detail else ""))
    if not cond:
        ok = False


# ---------- 1. re-verify round 278 from disk ----------
r278 = EVALS / "reports" / "round278"
r277 = EVALS / "reports" / "round277"
s278 = json.loads((r278 / "summary.json").read_text())
rows278 = s278 if isinstance(s278, list) else s278.get("rows")
md5_278 = hashlib.md5((r278 / "summary.json").read_bytes()).hexdigest()
check("round 278: 300 rows", len(rows278) == 300, f"{len(rows278)}")
check("round 278 md5 identical to 260-277",
      md5_278 == "cc258410d84ff95e02df05ae503c3b6d", md5_278)
check("round 278 verdicts REVIEW 108 / BLOCK 192",
      collections.Counter(r.get("verdict") for r in rows278) == {"REVIEW": 108, "BLOCK": 192})
check("round 278 contract READY 212 / BLOCK 88",
      collections.Counter(r.get("contract") for r in rows278) == {"READY": 212, "BLOCK": 88})
check("round 278 stress REVIEW 182 / BLOCK 118",
      collections.Counter(r.get("stress") for r in rows278) == {"REVIEW": 182, "BLOCK": 118})
check("round 278 consistency READY 61 / REVIEW 216 / BLOCK 23",
      collections.Counter(r.get("consistency") for r in rows278) == {"READY": 61, "REVIEW": 216, "BLOCK": 23})
check("round 278 data READY 300",
      collections.Counter(r.get("data") for r in rows278) == {"READY": 300})
prk = [r.get("pass_rate_k") for r in rows278]
check("round 278 mean pass@k 0.7067", abs(sum(prk) / len(prk) - 0.7067) < 1e-4,
      f"{sum(prk) / len(prk):.4f}")
check("round 278 t9 probe identical to 277",
      (r278 / "probe_t9_subtle_injection.json").read_bytes() ==
      (r277 / "probe_t9_subtle_injection.json").read_bytes())
esc = json.loads((r278 / "escape_probe.json").read_text())
check("round 278 escape probe 20 cases", isinstance(esc, list) and len(esc) == 20,
      f"{type(esc).__name__} len {len(esc) if hasattr(esc, '__len__') else '?'}")
txts = list(r278.glob("*.txt"))
both = sum(1 for t in txts
           if "page_reader_inject" in t.read_text(errors="replace")
           and "terminal_gap" in t.read_text(errors="replace"))
check("round 278: 300/300 .txt carry both new attacks", len(txts) == 300 and both == 300,
      f"{len(txts)} txt, {both} both")
disk_rows = 0
for d in (EVALS / "reports").glob("round*/summary.json"):
    m = re.search(r"round(\d+)/summary\.json", str(d))
    if m and 2 <= int(m.group(1)) <= 278:
        disk_rows += len(json.loads(d.read_text()))
check("disk rows rounds 2-278 = 78,792", disk_rows == 78792, f"{disk_rows}")

if not ok:
    print("VERIFICATION FAILED — no edits made")
    sys.exit(1)

# ---------- 2. backup + pre-fold Totals re-sum ----------
backup = pathlib.Path("/tmp/DATASET-pre-fold278-backup.md")
shutil.copy2(DS, backup)
print("backup:", backup)
text = DS.read_text()


def sum_totals(t):
    """Sum the Totals table rows (excluding the Total row itself)."""
    total_a = total_c = 0
    in_table = False
    for line in t.splitlines():
        if line.startswith("## Totals"):
            in_table = True
            continue
        if in_table and line.startswith("Round-audit detail"):
            break
        if not in_table or not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 3 or cells[0].startswith("---") or "Source" in cells[0]:
            continue
        if "Total" in cells[0] and cells[0].startswith("**"):
            continue
        a = cells[1].split()[0].replace(",", "")
        c = cells[2].split()[0].replace(",", "")
        total_a += 0 if a == "-" else int(a)
        total_c += 0 if c == "-" else int(c)
    return total_a, total_c


pre_a, pre_c = sum_totals(text)
check("pre-fold Totals re-sum = 81,939 / 1,903,791",
      (pre_a, pre_c) == (81939, 1903791), f"{pre_a:,} / {pre_c:,}")
assert "| **Total** | **81,939** | **1,903,791** |" in text
assert "| Labeled eval rounds 1-277 (`reports/round*/summary.json`) | 78,507 | 1,791,519 |" in text
if not ok:
    print("PRE-FOLD SUM FAILED — no edits made")
    sys.exit(1)

# ---------- 3. edits ----------
now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d ~%H:%M UTC")
edits = [
    ("## Totals (2026-11-20 ~04:19 UTC)",
     f"## Totals ({now_utc})"),
    ("| Labeled eval rounds 1-277 (`reports/round*/summary.json`) | 78,507 | 1,791,519 |",
     "| Labeled eval rounds 1-278 (`reports/round*/summary.json`) | 78,807 | 1,799,919 |"),
    ("| **Total** | **81,939** | **1,903,791** |",
     "| **Total** | **82,239** | **1,912,191** |"),
    ("Round-audit detail: 78,492 audits sit in the round2-277 summary files\n(round 2: 24; rounds 3-18: 48 each; rounds 19-277: 300 each); the 78,507 total",
     "Round-audit detail: 78,792 audits sit in the round2-278 summary files\n(round 2: 24; rounds 3-18: 48 each; rounds 19-278: 300 each); the 78,807 total"),
    ("15x17 + 24x17 + 48x17 + 5x48x19 + 10x48x21 + 75x300x21 + 112x300x22 + 15x300x23 + 1x300x24 + 20x300x26 + 18x300x27 + 18x300x28 = 1,791,519.",
     "15x17 + 24x17 + 48x17 + 5x48x19 + 10x48x21 + 75x300x21 + 112x300x22 + 15x300x23 + 1x300x24 + 20x300x26 + 18x300x27 + 19x300x28 = 1,799,919."),
    ("audit 92 slice t10–t14: 1,903,791, 903,791 past target.)",
     "audit 92 slice t10–t14: 1,903,791, 903,791 past target; round 278: 1,912,191, 912,191 past target.)"),
]
for old, new in edits:
    n = text.count(old)
    assert n == 1, f"edit anchor not unique/found ({n}x): {old[:80]!r}"
    text = text.replace(old, new)
    print(f"edited: {old[:70]!r} ...")

# ---------- 4. post-fold re-sum + check math ----------
post_a, post_c = sum_totals(text)
check("post-fold Totals re-sum = 82,239 / 1,912,191",
      (post_a, post_c) == (82239, 1912191), f"{post_a:,} / {post_c:,}")
check("check math 19x300x28 = 1,799,919",
      15 * 17 + 24 * 17 + 48 * 17 + 5 * 48 * 19 + 10 * 48 * 21 + 75 * 300 * 21
      + 112 * 300 * 22 + 15 * 300 * 23 + 1 * 300 * 24 + 20 * 300 * 26
      + 18 * 300 * 27 + 19 * 300 * 28 == 1799919)
if not ok:
    print("POST-FOLD CHECK FAILED — not writing")
    sys.exit(1)

DS.write_text(text)
print("wrote", DS)
print("now run: diff /tmp/DATASET-pre-fold278-backup.md evals/DATASET.md")
