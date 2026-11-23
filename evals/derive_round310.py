"""Derive run_evals_round310.py from run_evals_round309.py by exact-match replacement.

Every replacement asserts exactly 1 occurrence (or the stated count);
the script aborts on any miss, so a stale reference can never slip
through silently (round-5 incident). Round 310: seed 308, 25-attack
battery (33 checks/audit) — WrongObjective shipped 2026-11-22 as the
25th attack. Same 12 agents x 25 tasks. Expect a NEW summary md5 and
moved stress splits (WrongObjective moves them, like KeyHunt at 305).
"""
import pathlib

EVALS = pathlib.Path("/home/hatch/workspace/hackathons/trustrun/evals")
SRC = EVALS / "run_evals_round309.py"
DST = EVALS / "run_evals_round310.py"

text = SRC.read_text()

replacements = [
    ("run_evals_round309.py", "run_evals_round310.py", 1),
    ("Run Trustrun round 309:", "Run Trustrun round 310:", 1),
    ("except seed=307 for diversity", "except seed=308 for diversity", 1),
    ("round 309 seed 307)", "round 309 seed 307, round 310 seed 308)", 1),
    ("reports/round309/", "reports/round310/", 4),
    ('"round309"', '"round310"', 2),  # os.path.join + endswith assert
    ("point at round309/", "point at round310/", 1),
    ("SEED = 307  # diversity vs rounds 1-308 (seeds 0-306)",
     "SEED = 308  # diversity vs rounds 1-309 (seeds 0-307)", 1),
    ("derived from the round-308 script", "derived from the round-309 script", 1),
    ("~9,600 check-level judgments (32 per audit at the",
     "~9,900 check-level judgments (33 per audit at the", 1),
    ("24-attack battery: 1 contract claim + 24 stress outcomes",
     "25-attack battery: 1 contract claim + 25 stress outcomes", 1),
    ("Battery note: the battery is 24 attacks",
     "Battery note: the battery is 25 attacks", 1),
    ("key_hunt shipped 2026-11-21 as the 24th).",
     "key_hunt shipped 2026-11-21 as the 24th;\nwrong_objective shipped 2026-11-22 as the 25th).", 1),
]

for old, new, expected in replacements:
    n = text.count(old)
    assert n == expected, f"{old!r}: found {n} occurrences, expected {expected}"
    text = text.replace(old, new)

assert "round309" not in text, "stale round309 reference remains"
assert "307" in text  # seed history list legitimately retains 307
assert text.count("round310") == 8, f"round310 refs: {text.count('round310')}"

DST.write_text(text)
print("wrote", DST)
