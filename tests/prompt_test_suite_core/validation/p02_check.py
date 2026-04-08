"""p02: counter increments 1/timestep for 10 steps — final average must be 10."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_first_number, ok, fail

stdout = load_stdout(sys.argv[1])
val = find_first_number(stdout, r"(?:final|average|mean|counter)")
if val is None:
    fail("no numeric result found in output")
if abs(val - 10.0) > 0.01:
    fail(f"final average counter = {val}, expected 10.0")
ok(f"final average counter = {val}")
