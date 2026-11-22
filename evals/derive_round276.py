"""Derive run_evals_round276.py from run_evals_round275.py (fresh file, never sed -i).

Replacements (each asserted to occur at least once):
- "Run Trustrun round 275" -> "Run Trustrun round 276" (docstring title, 1x)
- "rounds 1-274 (seeds 0-272)" -> "rounds 1-275 (seeds 0-273)" (SEED comment, 1x)
- "round 275 seed 273)." -> "round 275 seed 273, round 276 seed 274)." (seed list, 1x)
- "seed=273 for diversity" -> "seed=274 for diversity" (1x)
- "reports/round275/" -> "reports/round276/" (4x)
- "run_evals_round275.py" -> "run_evals_round276.py" (1x)
- "SEED = 273" -> "SEED = 274" (1x)
- "derived from the round-274 script" -> "derived from the round-275 script" (1x)
- "round275" -> "round276" (catch-all for the REPORTS constant and the
  endswith assertion; the docstring seed-list history legitimately keeps
  "round 275 seed 273" as history)
After writing: py_compile the new script; grep that no "round275" remains
outside the seed-list history and no "SEED = 273" remains.
"""
import pathlib

HERE = pathlib.Path(__file__).parent
SRC = HERE / "run_evals_round275.py"
DST = HERE / "run_evals_round276.py"

text = SRC.read_text()
replacements = [
    ("Run Trustrun round 275", "Run Trustrun round 276"),
    ("rounds 1-274 (seeds 0-272)", "rounds 1-275 (seeds 0-273)"),
    ("round 275 seed 273).", "round 275 seed 273, round 276 seed 274)."),
    ("seed=273 for diversity", "seed=274 for diversity"),
    ("reports/round275/", "reports/round276/"),
    ("run_evals_round275.py", "run_evals_round276.py"),
    ("SEED = 273", "SEED = 274"),
    ("derived from the round-274 script",
     "derived from the round-275 script"),
    ("round275", "round276"),
]
for old, new in replacements:
    n = text.count(old)
    assert n >= 1, f"NOT FOUND: {old!r}"
    text = text.replace(old, new)
    print(f"{n}x {old!r} -> {new!r}")

assert "round275" not in text, "stale round275 remains"
assert "SEED = 273" not in text, "stale SEED remains"
assert "round276" in text and "SEED = 274" in text
DST.write_text(text)
print("wrote", DST)
