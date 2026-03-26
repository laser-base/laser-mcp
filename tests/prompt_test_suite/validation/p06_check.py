"""p06: 5 communities biweekly, 5 years — average infectious per community at end."""
import re
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_numbers, ok, fail

stdout = load_stdout(sys.argv[1])

# Find lines that look like "patch_N: X.XX" or "community N: X"
community_lines = re.findall(
    r"(?:patch|community|node|comm)[_\s]?\d+.*?(\d+(?:\.\d+)?)",
    stdout, re.IGNORECASE
)
if not community_lines:
    fail("no per-community averages found in output")

vals = [float(v) for v in community_lines]
if all(v == 0 for v in vals):
    fail(f"all community averages are 0: {vals}")
if any(v < 0 for v in vals):
    fail(f"negative community average: {vals}")

ok(f"{len(vals)} community averages, max = {max(vals):.1f}")
