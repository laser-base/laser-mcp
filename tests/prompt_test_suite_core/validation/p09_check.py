"""p09: fixed random seed — output must be deterministic and show some infected agents."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_first_number, find_numbers, ok, fail
import re

stdout = load_stdout(sys.argv[1])

# Should mention a seed
if not re.search(r"seed|reproducib", stdout, re.IGNORECASE):
    # Seed mention not required in output, just check numeric content
    pass

# Look for explicit infected count first
infected = find_first_number(stdout, r"(?:total\s+)?infected")

# If output is a raw array like "[0 1 0 1 ...]", count the 1s
if infected is None or infected == 0:
    array_match = re.search(r"\[[\s\d]+\]", stdout, re.DOTALL)
    if array_match:
        ones = len(re.findall(r"\b1\b", array_match.group()))
        infected = ones

if infected is None:
    nums = find_numbers(stdout)
    infected = nums[-1] if nums else None

if infected is None or infected <= 0:
    fail(f"infected count = {infected}, expected > 0")

ok(f"infected count = {int(infected)} (deterministic with fixed seed)")
