"""p03: ABM 100K, 180 days, 10 seeds — peak infectious + day of peak."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_first_number, ok, fail

stdout = load_stdout(sys.argv[1])

peak = find_first_number(stdout, r"peak\s+infectious")
if peak is None:
    fail("no peak infectious count found")
if peak <= 0:
    fail(f"peak infectious = {peak}, expected > 0")
if peak >= 100_000:
    fail(f"peak infectious = {peak} exceeds population (100,000)")

day = find_first_number(stdout, r"day\s+(?:of\s+)?peak")
if day is None:
    day = find_first_number(stdout, r"peak.*?day")
if day is None:
    fail("no day of peak found in output")
if not (1 <= day <= 180):
    fail(f"day of peak = {int(day)}, expected 1–180")

ok(f"peak = {int(peak)} on day {int(day)}")
