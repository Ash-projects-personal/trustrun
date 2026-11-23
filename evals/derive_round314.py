"""Derive run_evals_round314.py from run_evals_round313.py by exact-match replacement.

Each replacement asserts its exact occurrence count (prior-run convention).
Aborts before writing anything if any assertion fails, so a stale or
miscounted replacement can never produce a half-derived script.

Round 314 keeps the 26-attack battery / 34 checks per audit (no new
attack shipped since PersistenceEscape, round 313). Only the round
number and the seed move: seed 312 (rounds 1-313 used seeds 0-311).
"""

SRC = "evals/run_evals_round313.py"
DST = "evals/run_evals_round314.py"

# (old, new, expected_count) — order matters: longest/most specific first.
REPLACEMENTS = [
    ('"""Run Trustrun round 313:', '"""Run Trustrun round 314:', 1),
    ("run_evals_round313.py", "run_evals_round314.py", 1),
    ("seed=311 for diversity", "seed=312 for diversity", 1),
    ("round 313 seed 311)", "round 314 seed 312)", 1),
    ("derived from the round-312 script",
     "derived from the round-313 script", 1),
    ("reports/round313/", "reports/round314/", 4),
    ("round313", "round314", 3),
    ("diversity vs rounds 1-312 (seeds 0-310)",
     "diversity vs rounds 1-313 (seeds 0-311)", 1),
    ("SEED = 311", "SEED = 312", 1),
]

text = open(SRC, encoding="utf-8").read()
for old, new, expected in REPLACEMENTS:
    count = text.count(old)
    assert count == expected, f"{old!r}: found {count}, expected {expected}"
    text = text.replace(old, new)

assert "round313" not in text, "stale round313 ref remains"
assert "round 313 seed 311" not in text, "stale round 313 seed remains"
assert "seed 311" not in text and "seed=311" not in text, "stale seed 311 remains"
assert "SEED = 312" in text, "SEED not updated"
assert text.count("round314") == 8, f"round314 count {text.count('round314')}"
assert "26-attack battery" in text, "26-attack battery note missing"
assert "~10,200 check-level judgments" in text, "yield note missing"
open(DST, "w", encoding="utf-8").write(text)
print(f"wrote {DST} ({len(REPLACEMENTS)} replacements, all asserted)")
