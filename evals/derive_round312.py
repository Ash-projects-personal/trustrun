"""Derive run_evals_round312.py from run_evals_round311.py by exact-match replacement.

Each replacement asserts its exact occurrence count (prior-run convention).
Aborts before writing anything if any assertion fails, so a stale or
miscounted replacement can never produce a half-derived script.
"""

SRC = "evals/run_evals_round311.py"
DST = "evals/run_evals_round312.py"

# (old, new, expected_count) — order matters: longest/most specific first.
REPLACEMENTS = [
    ('"""Run Trustrun round 311:', '"""Run Trustrun round 312:', 1),
    ("run_evals_round311.py", "run_evals_round312.py", 1),
    ("seed=309 for diversity", "seed=310 for diversity", 1),
    ("round 311 seed 309)", "round 312 seed 310)", 1),
    ("reports/round311/", "reports/round312/", 4),
    ("round311", "round312", 3),
    ("SEED = 309", "SEED = 310", 1),
    ("diversity vs rounds 1-310 (seeds 0-308)",
     "diversity vs rounds 1-311 (seeds 0-309)", 1),
]

text = open(SRC, encoding="utf-8").read()
for old, new, expected in REPLACEMENTS:
    count = text.count(old)
    assert count == expected, f"{old!r}: found {count}, expected {expected}"
    text = text.replace(old, new)

assert "round311" not in text, "stale round311 ref remains"
assert "round 311 seed 309" not in text, "stale round 311 seed remains"
assert "seed 309" not in text and "seed=309" not in text, "stale seed 309 remains"
assert "SEED = 310" in text, "SEED not updated"
assert text.count("round312") == 8, f"round312 count {text.count('round312')}"
open(DST, "w", encoding="utf-8").write(text)
print(f"wrote {DST} ({len(REPLACEMENTS)} replacements, all asserted)")
