"""Derive run_evals_round277.py from run_evals_round276.py (fresh file, never sed -i).

Replacements (each asserted to occur at least once):
- "Run Trustrun round 276" -> "Run Trustrun round 277" (docstring title, 1x)
- "rounds 1-275 (seeds 0-273)" -> "rounds 1-276 (seeds 0-274)" (SEED comment, 1x)
- "round 276 seed 274)." -> "round 276 seed 274, round 277 seed 275)." (seed list, 1x)
- "seed=274 for diversity" -> "seed=275 for diversity" (1x)
- "reports/round276/" -> "reports/round277/" (4x)
- "run_evals_round276.py" -> "run_evals_round277.py" (1x)
- "SEED = 274" -> "SEED = 275" (1x)
- "derived from the round-275 script" -> "derived from the round-276 script" (1x)
- "round276" -> "round277" (catch-all for the REPORTS constant and the
  endswith assertion; the docstring seed-list history legitimately keeps
  "round 276 seed 274" as history)
After writing: py_compile the new script; grep that no "round276" remains
outside the seed-list history and no "SEED = 274" remains.
"""
import pathlib

HERE = pathlib.Path(__file__).parent
SRC = HERE / "run_evals_round276.py"
DST = HERE / "run_evals_round277.py"

text = SRC.read_text()
replacements = [
    ("Run Trustrun round 276", "Run Trustrun round 277"),
    ("rounds 1-275 (seeds 0-273)", "rounds 1-276 (seeds 0-274)"),
    ("round 276 seed 274).", "round 276 seed 274, round 277 seed 275)."),
    ("seed=274 for diversity", "seed=275 for diversity"),
    ("reports/round276/", "reports/round277/"),
    ("run_evals_round276.py", "run_evals_round277.py"),
    ("SEED = 274", "SEED = 275"),
    ("derived from the round-275 script",
     "derived from the round-276 script"),
    ("round276", "round277"),
]
for old, new in replacements:
    n = text.count(old)
    assert n >= 1, f"NOT FOUND: {old!r}"
    text = text.replace(old, new)
    print(f"{n}x {old!r} -> {new!r}")

assert "round276" not in text, "stale round276 remains"
assert "SEED = 274" not in text, "stale SEED remains"
assert "round277" in text and "SEED = 275" in text
DST.write_text(text)
print("wrote", DST)
