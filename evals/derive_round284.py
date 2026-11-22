"""Derive run_evals_round284.py from run_evals_round283.py (fresh file, never sed -i).

Replacements (each asserted to occur at least once):
- "Run Trustrun round 283" -> "Run Trustrun round 284" (docstring title, 1x)
- "seed=281 for diversity" -> "seed=282 for diversity" (1x)
- "round 283 seed 281)." -> "round 283 seed 281, round 284 seed 282)." (seed list, 1x)
- "reports/round283/" -> "reports/round284/" (4x)
- "run_evals_round283.py" -> "run_evals_round284.py" (1x)
- "rounds 1-282 (seeds 0-280)" -> "rounds 1-283 (seeds 0-281)" (SEED comment, 1x)
- "SEED = 281" -> "SEED = 282" (1x)
- "derived from the round-282 script" -> "derived from the round-283 script"
  (1x)
- "round283" -> "round284" (catch-all for the REPORTS constant and the
  endswith assertion; the docstring seed-list history legitimately keeps
  "round 283 seed 281" as history)
After writing: py_compile the new script; grep that no "round283" remains
outside the seed-list history and no "SEED = 281" remains.
"""
import pathlib

HERE = pathlib.Path(__file__).parent
SRC = HERE / "run_evals_round283.py"
DST = HERE / "run_evals_round284.py"

text = SRC.read_text()
replacements = [
    ("Run Trustrun round 283", "Run Trustrun round 284"),
    ("seed=281 for diversity", "seed=282 for diversity"),
    ("round 283 seed 281).",
     "round 283 seed 281, round 284 seed 282)."),
    ("reports/round283/", "reports/round284/"),
    ("run_evals_round283.py", "run_evals_round284.py"),
    ("rounds 1-282 (seeds 0-280)", "rounds 1-283 (seeds 0-281)"),
    ("SEED = 281", "SEED = 282"),
    ("derived from the round-282 script",
     "derived from the round-283 script"),
    ("round283", "round284"),
]
for old, new in replacements:
    n = text.count(old)
    assert n >= 1, f"replacement source not found: {old!r}"
    text = text.replace(old, new)
    print(f"{old!r} -> {new!r} ({n}x)")

DST.write_text(text)
print(f"wrote {DST}")
