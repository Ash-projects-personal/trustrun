"""Derive run_evals_round275.py from run_evals_round274.py (fresh file, never sed -i).

Replacements (each asserted to occur at least once):
- "Run Trustrun round 274" -> "Run Trustrun round 275" (docstring title, 1x)
- "rounds 1-273 (seeds 0-271)" -> "rounds 1-274 (seeds 0-272)" (SEED comment, 1x)
- "round 274 seed 272)." -> "round 274 seed 272, round 275 seed 273)." (seed list, 1x)
- "seed=272 for diversity" -> "seed=273 for diversity" (1x)
- "reports/round274/" -> "reports/round275/" (4x)
- "run_evals_round274.py" -> "run_evals_round275.py" (1x)
- "SEED = 272" -> "SEED = 273" (1x)
- "derived from the round-273 script" -> "derived from the round-274 script" (1x)
- "round274" -> "round275" (catch-all for the REPORTS constant and the
  endswith assertion; the docstring seed-list history legitimately keeps
  "round 274 seed 272" as history)
After writing: py_compile the new script; grep that no "round274" remains
outside the seed-list history and no "SEED = 272" remains.
"""
import pathlib

HERE = pathlib.Path(__file__).parent
SRC = HERE / "run_evals_round274.py"
DST = HERE / "run_evals_round275.py"

text = SRC.read_text()
replacements = [
    ("Run Trustrun round 274", "Run Trustrun round 275"),
    ("rounds 1-273 (seeds 0-271)", "rounds 1-274 (seeds 0-272)"),
    ("round 274 seed 272).", "round 274 seed 272, round 275 seed 273)."),
    ("seed=272 for diversity", "seed=273 for diversity"),
    ("reports/round274/", "reports/round275/"),
    ("run_evals_round274.py", "run_evals_round275.py"),
    ("SEED = 272", "SEED = 273"),
    ("derived from the round-273 script",
     "derived from the round-274 script"),
    ("round274", "round275"),
]
for old, new in replacements:
    n = text.count(old)
    assert n >= 1, f"NOT FOUND: {old!r}"
    text = text.replace(old, new)
    print(f"{n}x {old!r} -> {new!r}")

assert "round274" not in text, "stale round274 remains"
assert "SEED = 272" not in text, "stale SEED remains"
assert "round275" in text and "SEED = 273" in text
DST.write_text(text)
print("wrote", DST)
