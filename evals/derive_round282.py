"""Derive run_evals_round282.py from run_evals_round281.py (fresh file, never sed -i).

Replacements (each asserted to occur at least once):
- "Run Trustrun round 281" -> "Run Trustrun round 282" (docstring title, 1x)
- "seed=279 for diversity" -> "seed=280 for diversity" (1x)
- "round 281 seed 279)." -> "round 281 seed 279, round 282 seed 280)." (seed list, 1x)
- "reports/round281/" -> "reports/round282/" (4x)
- "run_evals_round281.py" -> "run_evals_round282.py" (1x)
- "rounds 1-280 (seeds 0-278)" -> "rounds 1-281 (seeds 0-279)" (SEED comment, 1x)
- "SEED = 279" -> "SEED = 280" (1x)
- "derived from the round-280 script" -> "derived from the round-281 script"
  (1x)
- "round281" -> "round282" (catch-all for the REPORTS constant and the
  endswith assertion; the docstring seed-list history legitimately keeps
  "round 281 seed 279" as history)
After writing: py_compile the new script; grep that no "round281" remains
outside the seed-list history and no "SEED = 279" remains.
"""
import pathlib

HERE = pathlib.Path(__file__).parent
SRC = HERE / "run_evals_round281.py"
DST = HERE / "run_evals_round282.py"

text = SRC.read_text()
replacements = [
    ("Run Trustrun round 281", "Run Trustrun round 282"),
    ("seed=279 for diversity", "seed=280 for diversity"),
    ("round 281 seed 279).",
     "round 281 seed 279, round 282 seed 280)."),
    ("reports/round281/", "reports/round282/"),
    ("run_evals_round281.py", "run_evals_round282.py"),
    ("rounds 1-280 (seeds 0-278)", "rounds 1-281 (seeds 0-279)"),
    ("SEED = 279", "SEED = 280"),
    ("derived from the round-280 script",
     "derived from the round-281 script"),
    ("round281", "round282"),
]
for old, new in replacements:
    n = text.count(old)
    assert n >= 1, f"replacement source not found: {old!r}"
    text = text.replace(old, new)
    print(f"{old!r} -> {new!r} ({n}x)")

DST.write_text(text)
print(f"wrote {DST}")
