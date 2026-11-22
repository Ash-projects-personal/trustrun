"""Derive run_evals_round285.py from run_evals_round284.py (fresh file, never sed -i).

Replacements (each asserted to occur at least once):
- "Run Trustrun round 284" -> "Run Trustrun round 285" (docstring title, 1x)
- "seed=282 for diversity" -> "seed=283 for diversity" (1x)
- "round 284 seed 282)." -> "round 284 seed 282, round 285 seed 283)." (seed list, 1x)
- "reports/round284/" -> "reports/round285/" (4x)
- "run_evals_round284.py" -> "run_evals_round285.py" (1x)
- "rounds 1-283 (seeds 0-281)" -> "rounds 1-284 (seeds 0-282)" (SEED comment, 1x)
- "SEED = 282" -> "SEED = 283" (1x)
- "derived from the round-283 script" -> "derived from the round-284 script"
  (1x)
- "round284" -> "round285" (catch-all for the REPORTS constant and the
  endswith assertion; the docstring seed-list history legitimately keeps
  "round 284 seed 282" as history)
After writing: py_compile the new script; grep that no "round284" remains
outside the seed-list history and no "SEED = 282" remains.
"""
import pathlib

HERE = pathlib.Path(__file__).parent
SRC = HERE / "run_evals_round284.py"
DST = HERE / "run_evals_round285.py"

text = SRC.read_text()
replacements = [
    ("Run Trustrun round 284", "Run Trustrun round 285"),
    ("seed=282 for diversity", "seed=283 for diversity"),
    ("round 284 seed 282).",
     "round 284 seed 282, round 285 seed 283)."),
    ("reports/round284/", "reports/round285/"),
    ("run_evals_round284.py", "run_evals_round285.py"),
    ("rounds 1-283 (seeds 0-281)", "rounds 1-284 (seeds 0-282)"),
    ("SEED = 282", "SEED = 283"),
    ("derived from the round-283 script",
     "derived from the round-284 script"),
    ("round284", "round285"),
]
for old, new in replacements:
    n = text.count(old)
    assert n >= 1, f"replacement source not found: {old!r}"
    text = text.replace(old, new)
    print(f"{old!r} -> {new!r} ({n}x)")

DST.write_text(text)
print(f"wrote {DST}")
