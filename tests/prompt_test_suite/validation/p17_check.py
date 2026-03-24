"""p17: wavefront tracker, 5 communities ABM — day of first infection per community."""
import re
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, ok, fail

stdout = load_stdout(sys.argv[1])

# Look for lines like "community 0: day X" or "patch_0: X"
day_matches = re.findall(
    r"(?:community|patch|node|comm)[_\s]?\d+[^\d]*(\d+)",
    stdout, re.IGNORECASE
)
if len(day_matches) < 2:
    fail(f"expected first-infection days for 5 communities, found {len(day_matches)}")

days = [int(d) for d in day_matches]
if any(d < 0 for d in days):
    fail(f"negative first-infection day: {days}")

# Seeded community should have an early infection day (< 30)
if min(days) > 30:
    fail(f"minimum first-infection day = {min(days)}, expected seeded community < 30")

ok(f"first-infection days for {len(days)} communities: {days}")
