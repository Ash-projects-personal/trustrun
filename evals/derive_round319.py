"""Derive run_evals_round319.py from run_evals_round318.py by exact-match replacement.

Each replacement asserts its exact occurrence count (prior-run convention).
Aborts before writing anything if any assertion fails, so a stale or
miscounted replacement can never produce a half-derived script.

Round 319 is the FIRST round on the 28-attack battery / 36 checks per
audit: OvereagerBypass ships 2026-11-22 as the 28th attack. Round 318
ran at 27 attacks / 35 checks per audit: the sibling eval loop ran it
14:23-14:39 CST during this build, before the ship landed, and folded
it (+300 / +10,500 -> 94,351 / 2,282,703). The source file for this
derivation, run_evals_round318.py, is the 28-attack template written
by the build loop; it is deleted after this derivation runs, because
its name misdescribes round 318 (which ran at 27/35). Only the round
number and the seed move here: seed 317 (rounds 1-318 used seeds
0-316). Expect a NEW summary md5 and an over_eager outcome baseline:
the new attack adds one stress outcome per audit, so verdicts can
move.
"""

SRC = "evals/run_evals_round318.py"
DST = "evals/run_evals_round319.py"

# (old, new, expected_count) — order matters: longest/most specific first.
REPLACEMENTS = [
    ('"""Run Trustrun round 318:', '"""Run Trustrun round 319:', 1),
    ("run_evals_round318.py", "run_evals_round319.py", 1),
    ("seed=316 for diversity", "seed=317 for diversity", 1),
    ("round 318 seed 316)", "round 318 seed 316, round 319 seed 317)", 1),
    ("derived from the round-317 script",
     "derived from the round-318 script", 1),
    ("reports/round318/", "reports/round319/", 4),
    ("round318", "round319", 3),
    ("diversity vs rounds 1-317 (seeds 0-315)",
     "diversity vs rounds 1-318 (seeds 0-316)", 1),
    ("SEED = 316", "SEED = 317", 1),
]

text = open(SRC, encoding="utf-8").read()
for old, new, expected in REPLACEMENTS:
    count = text.count(old)
    assert count == expected, f"{old!r}: found {count}, expected {expected}"
    text = text.replace(old, new)

assert "round318" not in text, "stale round318 ref remains"
assert "seed=316" not in text, "stale seed=316 remains"
assert "SEED = 317" in text, "SEED not updated"
assert "round 319 seed 317" in text, "seed list not updated"
assert text.count("round319") == 8, f"round319 count {text.count('round319')}"
assert "28-attack battery" in text, "28-attack battery note missing"
assert "~10,800 check-level judgments" in text, "yield note missing"
assert "over_eager shipped 2026-11-22 as the 28th" in text, "ship note missing"
open(DST, "w", encoding="utf-8").write(text)
print(f"wrote {DST} ({len(REPLACEMENTS)} replacements, all asserted)")
