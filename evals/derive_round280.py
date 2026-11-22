"""Derive run_evals_round280.py from run_evals_round279.py (fresh file, never sed -i).

Replacements (each asserted to occur at least once):
- "Run Trustrun round 278" -> "Run Trustrun round 280" (docstring title was
  stale in round279; fixed here, 1x)
- "seed=276 for diversity" -> "seed=278 for diversity" (1x; the round279
  docstring carried a stale seed value)
- "round 278 seed 276)." -> "round 278 seed 276, round 279 seed 277, round 280
  seed 278)." (seed list, 1x; round 277 never ran as a round number)
- "reports/round279/" -> "reports/round280/" (4x)
- "run_evals_round279.py" -> "run_evals_round280.py" (1x)
- "rounds 1-277 (seeds 0-275)" -> "rounds 1-279 (seeds 0-277)" (SEED comment, 1x)
- "SEED = 277" -> "SEED = 278" (1x)
- "derived from the round-276 script" -> "derived from the round-279 script"
  (1x; the round279 docstring carried a stale derive line)
- "round279" -> "round280" (catch-all for the REPORTS constant and the
  endswith assertion; the docstring seed-list history legitimately keeps
  "round 279 seed 277" as history)
After writing: py_compile the new script; grep that no "round279" remains
outside the seed-list history and no "SEED = 277" remains.
"""
import pathlib

HERE = pathlib.Path(__file__).parent
SRC = HERE / "run_evals_round279.py"
DST = HERE / "run_evals_round280.py"

text = SRC.read_text()
replacements = [
    ("Run Trustrun round 278", "Run Trustrun round 280"),
    ("seed=276 for diversity", "seed=278 for diversity"),
    ("round 278 seed 276).",
     "round 278 seed 276, round 279 seed 277, round 280 seed 278)."),
    ("reports/round279/", "reports/round280/"),
    ("run_evals_round279.py", "run_evals_round280.py"),
    ("rounds 1-277 (seeds 0-275)", "rounds 1-279 (seeds 0-277)"),
    ("SEED = 277", "SEED = 278"),
    ("derived from the round-276 script",
     "derived from the round-279 script"),
    ("round279", "round280"),
]
for old, new in replacements:
    n = text.count(old)
    assert n >= 1, f"NOT FOUND: {old!r}"
    text = text.replace(old, new)
    print(f"{n}x {old!r} -> {new!r}")

assert "round279" not in text, "stale round279 remains"
assert "SEED = 277" not in text, "stale SEED remains"
assert "round280" in text and "SEED = 278" in text
DST.write_text(text)
print("wrote", DST)
