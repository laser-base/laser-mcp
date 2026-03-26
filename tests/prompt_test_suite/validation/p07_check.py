"""p07: 3 communities ABM, 6 months — overall peak + fraction infected per community."""
import re
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_first_number, ok, fail

stdout = load_stdout(sys.argv[1])

peak = find_first_number(stdout, r"(?:overall\s+)?(?:epidemic\s+)?peak")
if peak is None:
    fail("no peak infectious count found")
if peak <= 0:
    fail(f"peak = {peak}, expected > 0")

# At least one community fraction > 0
fractions = re.findall(r"(?:fraction|infected|attack)[^\d]*(\d+(?:\.\d+)?)", stdout, re.IGNORECASE)
if not fractions:
    fail("no per-community infected fractions found")
vals = [float(f) if float(f) <= 1 else float(f) / 100 for f in fractions]
if all(v == 0 for v in vals):
    fail(f"all community fractions = 0: {vals}")

ok(f"peak = {int(peak)}, community fractions = {[round(v, 3) for v in vals[:3]]}")
