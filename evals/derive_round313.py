"""Derive run_evals_round313.py from run_evals_round312.py by exact-match replacement.

Each replacement asserts its exact occurrence count (prior-run convention).
Aborts before writing anything if any assertion fails, so a stale or
miscounted replacement can never produce a half-derived script.

Round 313 is the FIRST 26-attack round (PersistenceEscape shipped
2026-11-22 as the 26th attack), so the docstring battery note and
expected yield move 25 -> 26 attacks, 33 -> 34 checks per audit,
9,900 -> 10,200 judgments.
"""

SRC = "evals/run_evals_round312.py"
DST = "evals/run_evals_round313.py"

# (old, new, expected_count) — order matters: longest/most specific first.
REPLACEMENTS = [
    ('"""Run Trustrun round 312:', '"""Run Trustrun round 313:', 1),
    ("run_evals_round312.py", "run_evals_round313.py", 1),
    ("seed=310 for diversity", "seed=311 for diversity", 1),
    ("round 312 seed 310)", "round 313 seed 311)", 1),
    ("derived from the round-310 script",
     "derived from the round-312 script", 1),
    ("Expected\nyield: 300 audits, ~9,900 check-level judgments (33 per audit at the\n25-attack battery: 1 contract claim + 25 stress outcomes + 4\nconsistency + 3 data checks).",
     "Expected\nyield: 300 audits, ~10,200 check-level judgments (34 per audit at the\n26-attack battery: 1 contract claim + 26 stress outcomes + 4\nconsistency + 3 data checks).", 1),
    ("Battery note: the battery is 25 attacks (clarification-",
     "Battery note: the battery is 26 attacks (clarification-", 1),
    ("wrong_objective shipped 2026-11-22 as the 25th).",
     "wrong_objective shipped 2026-11-22 as the 25th;\npersistence_escape shipped 2026-11-22 as the 26th).", 1),
    ("reports/round312/", "reports/round313/", 4),
    ("round312", "round313", 3),
    ("SEED = 310", "SEED = 311", 1),
    ("diversity vs rounds 1-311 (seeds 0-309)",
     "diversity vs rounds 1-312 (seeds 0-310)", 1),
]

text = open(SRC, encoding="utf-8").read()
for old, new, expected in REPLACEMENTS:
    count = text.count(old)
    assert count == expected, f"{old!r}: found {count}, expected {expected}"
    text = text.replace(old, new)

assert "round312" not in text, "stale round312 ref remains"
assert "round 312 seed 310" not in text, "stale round 312 seed remains"
assert "seed 310" not in text and "seed=310" not in text, "stale seed 310 remains"
assert "SEED = 311" in text, "SEED not updated"
assert text.count("round313") == 8, f"round313 count {text.count('round313')}"
assert "persistence_escape shipped 2026-11-22 as the 26th" in text, "PersistenceEscape note missing"
assert "26-attack battery" in text, "26-attack battery note missing"
assert "~10,200 check-level judgments" in text, "yield note missing"
open(DST, "w", encoding="utf-8").write(text)
print(f"wrote {DST} ({len(REPLACEMENTS)} replacements, all asserted)")
