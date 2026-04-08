"""p01: 1,000 agents, state=0, print mean value — expect 0.0."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_first_number, ok, fail

stdout = load_stdout(sys.argv[1])
val = find_first_number(stdout, r"mean")
if val is None:
    fail("no mean value found in output")
if val != 0.0:
    fail(f"mean = {val}, expected 0.0 (all states initialized to 0)")
ok(f"mean state = {val}")
