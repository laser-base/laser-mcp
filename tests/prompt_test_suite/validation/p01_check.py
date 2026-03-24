"""p01: ABM single city 100K, 365 days — print peak infectious."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_first_number, ok, fail

stdout = load_stdout(sys.argv[1])
peak = find_first_number(stdout, r"peak\s+infectious")
if peak is None:
    fail("no peak infectious count found in output")
if peak <= 0:
    fail(f"peak infectious = {peak}, expected > 0")
if peak >= 100_000:
    fail(f"peak infectious = {peak} exceeds population (100,000)")
ok(f"peak infectious = {int(peak)}")
