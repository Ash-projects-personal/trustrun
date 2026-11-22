"""Derive run_evals_round283.py from run_evals_round282.py (fresh file, never sed -i).

Replacements (each asserted to occur at least once):
- "Run Trustrun round 282" -> "Run Trustrun round 283" (docstring title, 1x)
- "seed=280 for diversity" -> "seed=281 for diversity" (1x)
- "round 282 seed 280)." -> "round 282 seed 280, round 283 seed 281)." (seed list, 1x)
- "reports/round282/" -> "reports/round283/" (4x)
- "run_evals_round282.py" -> "run_evals_round283.py" (1x)
- "rounds 1-281 (seeds 0-279)" -> "rounds 1-282 (seeds 0-280)" (SEED comment, 1x)
- "SEED = 280" -> "SEED = 281" (1x)
- "derived from the round-281 script" -> "derived from the round-282 script"
  (1x)
- "round282" -> "round283" (catch-all for the REPORTS constant and the
  endswith assertion; the docstring seed-list history legitimately keeps
  "round 282 seed 280" as history)
After writing: py_compile the new script; grep that no "round282" remains
outside the seed-list history and no "SEED = 280" remains.
"""
import pathlib

HERE = pathlib.Path(__file__).parent
SRC = HERE / "run_evals_round282.py"
DST = HERE / "run_evals_round283.py"

text = SRC.read_text()
replacements = [
    ("Run Trustrun round 282", "Run Trustrun round 283"),
    ("seed=280 for diversity", "seed=281 for diversity"),
    ("round 282 seed 280).",
     "round 282 seed 280, round 283 seed 281)."),
    ("reports/round282/", "reports/round283/"),
    ("run_evals_round282.py", "run_evals_round283.py"),
    ("rounds 1-281 (seeds 0-279)", "rounds 1-282 (seeds 0-280)"),
    ("SEED = 280", "SEED = 281"),
    ("derived from the round-281 script",
     "derived from the round-282 script"),
    ("round282", "round283"),
]
for old, new in replacements:
    n = text.count(old)
    assert n >= 1, f"replacement source not found: {old!r}"
    text = text.replace(old, new)
    print(f"{old!r} -> {new!r} ({n}x)")

DST.write_text(text)
print(f"wrote {DST}")
