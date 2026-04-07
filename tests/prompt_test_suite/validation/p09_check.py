"""p09: surveillance 500K, 82% coverage, 30% detection — true vs detected, ratio."""
import re
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_first_number, ok, fail

stdout = load_stdout(sys.argv[1])

true_inf = find_first_number(stdout, r"true\s+infect")
if true_inf is None:
    fail("no 'true infections' count found")
if true_inf <= 0:
    fail(f"true infections = {true_inf}, expected > 0")

detected = find_first_number(stdout, r"detected\s+cases?|reported\s+cases?|notified\s+cases?")
if detected is None:
    fail("no detected/reported/notified cases count found")
if detected <= 0:
    fail(f"detected cases = {detected}, expected > 0")
if detected >= true_inf:
    fail(f"detected ({detected}) >= true ({true_inf}): detection rate >100% impossible")

ratio = find_first_number(stdout, r"under.?report(?:ing)?\s+ratio|ratio")
if ratio is not None and ratio < 1:
    fail(f"under-reporting ratio = {ratio:.2f}, expected >= 1")

ok(f"true = {int(true_inf)}, detected = {int(detected)}, ratio ~ {true_inf/detected:.2f}")
