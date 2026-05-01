"""p14: radiation model, 5 communities ABM — mixing matrix + fraction infected."""
import re
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, ok, fail

stdout = load_stdout(sys.argv[1])

# Mixing matrix should be present — look for rows of numbers
matrix_rows = re.findall(r"\[[\d\s.,eE+\-]+\]", stdout)
if not matrix_rows:
    fail("no mixing matrix found in output")

# At least one fraction > 0 across communities.
# Primary: look for decimal values on patch/community label lines (e.g. "patch_0: 0.0015").
# The naive r"[^\d]*" pattern stops at the digit in "patch_0" and captures "0" — wrong.
fractions = re.findall(
    r"(?:patch|community|node|comm)[_\s]?\d+[^\d\n]*(\d+\.\d+)",
    stdout, re.IGNORECASE
)
if not fractions:
    # Fallback: value on same line as fraction/infected/attack keyword after a colon
    fractions = re.findall(
        r"(?:fraction|infected|attack)[^:\n]*:\s*([\d.]+)",
        stdout, re.IGNORECASE
    )
if not fractions:
    fail("no infected fractions found")
vals = [float(f) if float(f) <= 1 else float(f) / 100 for f in fractions]
if all(v == 0 for v in vals):
    fail(f"all infected fractions are 0: {vals}")

ok(f"matrix rows = {len(matrix_rows)}, fractions = {[round(v, 3) for v in vals[:5]]}")
