"""p10: age + susceptibility properties, infection prob depends on susceptibility."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_first_number, ok, fail
import re

stdout = load_stdout(sys.argv[1])

mean_susc = find_first_number(stdout, r"mean\s+susceptib")
total_inf = find_first_number(stdout, r"(?:total\s+)?infected")

if mean_susc is None:
    fail("'Mean susceptibility' not found in output")
if not (0.0 < mean_susc < 1.0):
    fail(f"mean susceptibility = {mean_susc}, expected between 0 and 1")
if total_inf is None or total_inf <= 0:
    fail(f"total infected = {total_inf}, expected > 0")

ok(f"mean susceptibility = {mean_susc:.3f}, total infected = {int(total_inf)}")
