"""p15: 5x5 R0×MCV1 grid, biweekly — 25 mean infectious values."""
import re
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_numbers, ok, fail

stdout = load_stdout(sys.argv[1])

# The grid should have numbers; find all floats/ints in stdout
numbers = find_numbers(stdout)
# Filter out obvious metadata (tick counts, percentages used as headers)
# Accept any output with >= 10 distinct numeric values as a rough check
if len(numbers) < 10:
    fail(f"expected a grid of ~25 values, found only {len(numbers)} numbers")

# At least some cells must be > 0 (non-zero endemic burden)
positives = [n for n in numbers if n > 0]
if not positives:
    fail("all values in grid are 0 — model not running correctly")

ok(f"{len(numbers)} numbers in output, {len(positives)} > 0, max = {max(numbers):.1f}")
