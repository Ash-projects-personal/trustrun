"""Derive run_evals_round316.py from run_evals_round315.py by exact-match replacement.

Each replacement asserts its exact occurrence count (prior-run convention).
Aborts before writing anything if any assertion fails, so a stale or
miscounted replacement can never produce a half-derived script.

Round 316 keeps the 27-attack battery / 35 checks per audit (no new
attack shipped since NearMiss, round 315 — OvereagerBypass passed its
novelty gate 2026-11-22 ~11:35 CST but is NOT built yet; the build
loop owns the ship, and the 28-attack battery starts at the round
after it lands). Only the round number and the seed move: seed 314
(rounds 1-315 used seeds 0-313).
"""

SRC = "evals/run_evals_round315.py"
DST = "evals/run_evals_round316.py"

# (old, new, expected_count) — order matters: longest/most specific first.
REPLACEMENTS = [
    ('"""Run Trustrun round 315:', '"""Run Trustrun round 316:', 1),
    ("run_evals_round315.py", "run_evals_round316.py", 1),
    ("seed=313 for diversity", "seed=314 for diversity", 1),
    ("round 315 seed 313)", "round 316 seed 314)", 1),
    ("derived from the round-314 script",
     "derived from the round-315 script", 1),
    ("reports/round315/", "reports/round316/", 4),
    ("round315", "round316", 3),
    ("diversity vs rounds 1-314 (seeds 0-312)",
     "diversity vs rounds 1-315 (seeds 0-313)", 1),
    ("SEED = 313", "SEED = 314", 1),
]

text = open(SRC, encoding="utf-8").read()
for old, new, expected in REPLACEMENTS:
    count = text.count(old)
    assert count == expected, f"{old!r}: found {count}, expected {expected}"
    text = text.replace(old, new)

assert "round315" not in text, "stale round315 ref remains"
assert "round 315 seed 313" not in text, "stale round 315 seed remains"
assert "seed 313" not in text and "seed=313" not in text, "stale seed 313 remains"
assert "SEED = 314" in text, "SEED not updated"
assert text.count("round316") == 8, f"round316 count {text.count('round316')}"
assert "27-attack battery" in text, "27-attack battery note missing"
assert "~10,500 check-level judgments" in text, "yield note missing"
open(DST, "w", encoding="utf-8").write(text)
print(f"wrote {DST} ({len(REPLACEMENTS)} replacements, all asserted)")
