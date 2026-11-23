"""Derive run_evals_round309.py from run_evals_round308.py by exact-match replacement.

Every replacement asserts exactly 1 occurrence; the script aborts on any
miss, so a stale reference can never slip through silently (round-5
incident). Round 309: seed 307, 24-attack battery (32 checks/audit),
same 12 agents x 25 tasks. No new attack shipped since round 308
(WrongObjective novelty gate cleared 23:24 Nov 21, not yet built).
"""
import pathlib

EVALS = pathlib.Path("/home/hatch/workspace/hackathons/trustrun/evals")
SRC = EVALS / "run_evals_round308.py"
DST = EVALS / "run_evals_round309.py"

text = SRC.read_text()

replacements = [
    ("run_evals_round308.py", "run_evals_round309.py", 1),
    ("Run Trustrun round 308:", "Run Trustrun round 309:", 1),
    ("except seed=306 for diversity", "except seed=307 for diversity", 1),
    ("round 308 seed 306)", "round 308 seed 306, round 309 seed 307)", 1),
    ("reports/round308/", "reports/round309/", 4),
    ('"round308"', '"round309"', 2),  # os.path.join + endswith assert
    ("point at round308/", "point at round309/", 1),
    ("SEED = 306  # diversity vs rounds 1-307 (seeds 0-305)",
     "SEED = 307  # diversity vs rounds 1-308 (seeds 0-306)", 1),
    ("derived from the round-307 script", "derived from the round-308 script", 1),
]

for old, new, expected in replacements:
    n = text.count(old)
    assert n == expected, f"{old!r}: found {n} occurrences, expected {expected}"
    text = text.replace(old, new)

assert "round308" not in text, "stale round308 reference remains"
assert "306" in text  # seed history list legitimately retains 306
assert text.count("round309") == 8, f"round309 refs: {text.count('round309')}"

DST.write_text(text)
print("wrote", DST)
