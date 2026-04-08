"""p14: distance-based migration matrix — should mention distances or matrix in output."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_numbers, ok, fail
import re

stdout = load_stdout(sys.argv[1])

has_matrix = bool(re.search(r"(distance|matrix|migrat)", stdout, re.IGNORECASE))
if not has_matrix:
    fail("no mention of distance/matrix/migration in output")

# Should also report some infection activity
all_nums = find_numbers(stdout)
if len(all_nums) < 2:
    fail("too few numbers in output — expected infection counts or matrix values")

ok(f"distance-based migration mentioned; {len(all_nums)} numeric values in output")
