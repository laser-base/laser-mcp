"""p12: 10 communities biweekly, 10 years — fadeout count and timing."""
import re
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, ok, fail

stdout = load_stdout(sys.argv[1])

if not re.search(r"fadeout", stdout, re.IGNORECASE):
    fail("output does not mention 'fadeout'")

# Find "N of 10", "N / 10", or "N communities"
m = re.search(r"(\d+)\s+(?:of\s+10|/\s*10|communities)", stdout, re.IGNORECASE)
if m is None:
    fail("could not find fadeout count (expected 'N of 10', 'N / 10', or 'N communities')")
count = int(m.group(1))
if not (0 <= count <= 10):
    fail(f"fadeout count = {count}, expected 0–10")

ok(f"fadeout count = {count} of 10 communities")
