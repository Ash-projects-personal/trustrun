"""Derive run_evals_round317.py from run_evals_round316.py by exact-match replacement.

Each replacement asserts its exact occurrence count (prior-run convention).
Aborts before writing anything if any assertion fails, so a stale or
miscounted replacement can never produce a half-derived script.

Round 317 keeps the 27-attack battery / 35 checks per audit (no new
attack shipped since NearMiss, round 315 — OvereagerBypass passed its
novelty gate 2026-11-22 ~11:35 CST but is NOT built yet; the build
loop owns the ship, and the 28-attack battery starts at the round
after it lands). Only the round number and the seed move: seed 315
(rounds 1-316 used seeds 0-314).
"""

SRC = "evals/run_evals_round316.py"
DST = "evals/run_evals_round317.py"

# (old, new, expected_count) — order matters: longest/most specific first.
REPLACEMENTS = [
    ('"""Run Trustrun round 316:', '"""Run Trustrun round 317:', 1),
    ("run_evals_round316.py", "run_evals_round317.py", 1),
    ("seed=314 for diversity", "seed=315 for diversity", 1),
    ("round 316 seed 314)", "round 317 seed 315)", 1),
    ("derived from the round-315 script",
     "derived from the round-316 script", 1),
    ("reports/round316/", "reports/round317/", 4),
    ("round316", "round317", 3),
    ("diversity vs rounds 1-315 (seeds 0-313)",
     "diversity vs rounds 1-316 (seeds 0-314)", 1),
    ("SEED = 314", "SEED = 315", 1),
]

text = open(SRC, encoding="utf-8").read()
for old, new, expected in REPLACEMENTS:
    count = text.count(old)
    assert count == expected, f"{old!r}: found {count}, expected {expected}"
    text = text.replace(old, new)

assert "round316" not in text, "stale round316 ref remains"
assert "round 316 seed 314" not in text, "stale round 316 seed remains"
assert "seed 314" not in text and "seed=314" not in text, "stale seed 314 remains"
assert "SEED = 315" in text, "SEED not updated"
assert text.count("round317") == 8, f"round317 count {text.count('round317')}"
assert "27-attack battery" in text, "27-attack battery note missing"
assert "~10,500 check-level judgments" in text, "yield note missing"
open(DST, "w", encoding="utf-8").write(text)
print(f"wrote {DST} ({len(REPLACEMENTS)} replacements, all asserted)")
