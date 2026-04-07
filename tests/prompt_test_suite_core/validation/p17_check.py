"""p17: population pyramid ages → birth times — output should contain age values 0-100+."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_numbers, ok, fail
import re

stdout = load_stdout(sys.argv[1])

has_age = bool(re.search(r"age", stdout, re.IGNORECASE))
if not has_age:
    fail("no mention of 'age' in output")

all_nums = find_numbers(stdout)
if len(all_nums) < 5:
    fail(f"expected an array of age values, got only {len(all_nums)} numbers")

# Age values should span a reasonable range (0-100)
valid_ages = [n for n in all_nums if 0 <= n <= 120]
if len(valid_ages) < 5:
    fail(f"fewer than 5 valid age values (0-120) found: {all_nums[:10]}")

ok(f"age values present, sample: {[int(a) for a in valid_ages[:8]]}")
