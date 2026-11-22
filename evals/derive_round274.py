"""Derive run_evals_round274.py from run_evals_round273.py (fresh file, never sed -i).

Replacements (each asserted to occur at least once):
- "round 273:" -> "round 274:" (docstring title, 1x)
- "run_evals_round273.py" -> "run_evals_round274.py" (1x)
- "except seed=271 for diversity" -> "except seed=272 for diversity" (1x)
- "reports/round273/" -> "reports/round274/" (4x)
- "point at round273/ before the run" -> "point at round274/ before the run" (1x)
- "round 273 seed 271)" -> "round 273 seed 271, round 274 seed 272)" (seed list, 1x)
- "derived from the round-272 script" -> "derived from the round-273 script" (1x)
- '"reports", "round273"' -> '"reports", "round274"' (1x)
- "SEED = 271  # diversity vs rounds 1-272 (seeds 0-270)" -> "SEED = 272  # diversity vs rounds 1-273 (seeds 0-271)" (1x)
- 'REPORTS.endswith("round273")' -> 'REPORTS.endswith("round274")' (1x)
After writing: py_compile the new script; grep that no "round273" remains
outside the seed-list history and no "SEED = 271" remains.
"""
import pathlib

HERE = pathlib.Path(__file__).parent
SRC = HERE / "run_evals_round273.py"
DST = HERE / "run_evals_round274.py"

text = SRC.read_text()
replacements = [
    ("Run Trustrun round 273:", "Run Trustrun round 274:"),
    ("run_evals_round273.py", "run_evals_round274.py"),
    ("except seed=271 for diversity", "except seed=272 for diversity"),
    ("reports/round273/", "reports/round274/"),
    ("point at round273/ before the run", "point at round274/ before the run"),
    ("round 273 seed 271)", "round 273 seed 271, round 274 seed 272)"),
    ("derived from the round-272 script", "derived from the round-273 script"),
    ('"reports", "round273"', '"reports", "round274"'),
    ("SEED = 271  # diversity vs rounds 1-272 (seeds 0-270)",
     "SEED = 272  # diversity vs rounds 1-273 (seeds 0-271)"),
    ('REPORTS.endswith("round273")', 'REPORTS.endswith("round274")'),
]
for old, new in replacements:
    n = text.count(old)
    assert n >= 1, f"NOT FOUND: {old!r}"
    text = text.replace(old, new)
    print(f"{n}x {old!r} -> {new!r}")

assert "round273" not in text.replace("round 272 seed 270, round 273 seed 271", ""), "stale round273 remains"
assert "SEED = 271" not in text, "stale SEED remains"
assert "round274" in text and "SEED = 272" in text
DST.write_text(text)
print("wrote", DST)
