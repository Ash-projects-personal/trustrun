"""Derive run_evals_round308.py from run_evals_round307.py by exact-match replacement.

Every replacement asserts exactly 1 occurrence; the script aborts on any
miss, so a stale reference can never slip through silently (round-5
incident). Round 308: seed 306, 24-attack battery (32 checks/audit),
same 12 agents x 25 tasks. No new attack shipped since round 307
(WrongObjective novelty gate cleared 23:24, not yet built).
"""
import pathlib

EVALS = pathlib.Path("/home/hatch/workspace/hackathons/trustrun/evals")
SRC = EVALS / "run_evals_round307.py"
DST = EVALS / "run_evals_round308.py"

text = SRC.read_text()

replacements = [
    ("run_evals_round307.py", "run_evals_round308.py", 1),
    ("Run Trustrun round 307:", "Run Trustrun round 308:", 1),
    ("except seed=305 for diversity", "except seed=306 for diversity", 1),
    ("round 307 seed 305)", "round 307 seed 305, round 308 seed 306)", 1),
    ("reports/round307/", "reports/round308/", 4),
    ('"round307"', '"round308"', 2),  # os.path.join + endswith assert
    ("point at round307/", "point at round308/", 1),
    ("SEED = 305  # diversity vs rounds 1-306 (seeds 0-304)",
     "SEED = 306  # diversity vs rounds 1-307 (seeds 0-305)", 1),
    ("derived from the round-306 script", "derived from the round-307 script", 1),
]

for old, new, expected in replacements:
    n = text.count(old)
    assert n == expected, f"{old!r}: found {n} occurrences, expected {expected}"
    text = text.replace(old, new)

assert "round307" not in text, "stale round307 reference remains"
assert "305" in text  # seed history list legitimately retains 305
assert text.count("round308") == 8, f"round308 refs: {text.count('round308')}"

DST.write_text(text)
print("wrote", DST)
