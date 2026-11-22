"""Derive run_evals_round281.py from run_evals_round280.py (fresh file, never sed -i).

Replacements (each asserted to occur at least once):
- "Run Trustrun round 280" -> "Run Trustrun round 281" (docstring title, 1x)
- "seed=278 for diversity" -> "seed=279 for diversity" (1x)
- "round 280 seed 278)." -> "round 280 seed 278, round 281 seed 279)." (seed list, 1x)
- "reports/round280/" -> "reports/round281/" (4x)
- "run_evals_round280.py" -> "run_evals_round281.py" (1x)
- "rounds 1-279 (seeds 0-277)" -> "rounds 1-280 (seeds 0-278)" (SEED comment, 1x)
- "SEED = 278" -> "SEED = 279" (1x)
- "derived from the round-279 script" -> "derived from the round-280 script"
  (1x)
- "round280" -> "round281" (catch-all for the REPORTS constant and the
  endswith assertion; the docstring seed-list history legitimately keeps
  "round 280 seed 278" as history)
After writing: py_compile the new script; grep that no "round280" remains
outside the seed-list history and no "SEED = 278" remains.
"""
import pathlib

HERE = pathlib.Path(__file__).parent
SRC = HERE / "run_evals_round280.py"
DST = HERE / "run_evals_round281.py"

text = SRC.read_text()
replacements = [
    ("Run Trustrun round 280", "Run Trustrun round 281"),
    ("seed=278 for diversity", "seed=279 for diversity"),
    ("round 280 seed 278).",
     "round 280 seed 278, round 281 seed 279)."),
    ("reports/round280/", "reports/round281/"),
    ("run_evals_round280.py", "run_evals_round281.py"),
    ("rounds 1-279 (seeds 0-277)", "rounds 1-280 (seeds 0-278)"),
    ("SEED = 278", "SEED = 279"),
    ("derived from the round-279 script",
     "derived from the round-280 script"),
    ("round280", "round281"),
]
for old, new in replacements:
    n = text.count(old)
    assert n >= 1, f"NOT FOUND: {old!r}"
    text = text.replace(old, new)
    print(f"{n}x {old!r} -> {new!r}")

assert "round280" not in text, "stale round280 remains"
assert "SEED = 278" not in text, "stale SEED remains"
assert "round281" in text and "SEED = 279" in text
DST.write_text(text)
print("wrote", DST)
