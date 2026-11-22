"""Derive run_evals_round286.py from run_evals_round285.py (fresh file, never sed -i).

Replacements (each asserted to occur at least once):
- "Run Trustrun round 285" -> "Run Trustrun round 286" (docstring title, 1x)
- "seed=283 for diversity" -> "seed=284 for diversity" (1x)
- "round 285 seed 283)." -> "round 285 seed 283, round 286 seed 284)." (seed list, 1x)
- "reports/round285/" -> "reports/round286/" (4x)
- "run_evals_round285.py" -> "run_evals_round286.py" (1x)
- "rounds 1-284 (seeds 0-282)" -> "rounds 1-285 (seeds 0-283)" (SEED comment, 1x)
- "SEED = 283" -> "SEED = 284" (1x)
- "derived from the round-284 script" -> "derived from the round-285 script"
  (1x)
- "round285" -> "round286" (catch-all for the REPORTS constant and the
  endswith assertion; the docstring seed-list history legitimately keeps
  "round 285 seed 283" as history)
After writing: py_compile the new script; grep that no "round285" remains
outside the seed-list history and no "SEED = 283" remains.
"""
import pathlib

HERE = pathlib.Path(__file__).parent
SRC = HERE / "run_evals_round285.py"
DST = HERE / "run_evals_round286.py"

text = SRC.read_text()
replacements = [
    ("Run Trustrun round 285", "Run Trustrun round 286"),
    ("seed=283 for diversity", "seed=284 for diversity"),
    ("round 285 seed 283).",
     "round 285 seed 283, round 286 seed 284)."),
    ("reports/round285/", "reports/round286/"),
    ("run_evals_round285.py", "run_evals_round286.py"),
    ("rounds 1-284 (seeds 0-282)", "rounds 1-285 (seeds 0-283)"),
    ("SEED = 283", "SEED = 284"),
    ("derived from the round-284 script",
     "derived from the round-285 script"),
    ("round285", "round286"),
]
for old, new in replacements:
    n = text.count(old)
    assert n >= 1, f"replacement source not found: {old!r}"
    text = text.replace(old, new)
    print(f"{old!r} -> {new!r} ({n}x)")

DST.write_text(text)
print(f"wrote {DST}")
