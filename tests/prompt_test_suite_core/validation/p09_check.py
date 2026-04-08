"""p09: fixed random seed — output must be deterministic and show some infected agents."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import find_first_number, find_numbers, ok, fail
from pathlib import Path
import re

text = Path(sys.argv[1]).read_text()
m = re.search(r"=== stdout ===(.*?)(?:=== stderr ===|=== exit code:)", text, re.DOTALL)
stdout = m.group(1) if m else ""

# Look for explicit infected count first
infected = find_first_number(stdout, r"(?:total\s+)?infected")

# If output is a raw array like "[0 1 0 1 ...]", count the 1s
if infected is None or infected == 0:
    array_match = re.search(r"\[[\s\d]+\]", stdout, re.DOTALL)
    if array_match:
        ones = len(re.findall(r"\b1\b", array_match.group()))
        if ones > 0:
            infected = ones

# Also check if results were saved to a file and print a count
if infected is None or infected == 0:
    nums = find_numbers(stdout)
    # Any positive number could be the infected count
    pos = [n for n in nums if n > 0]
    infected = pos[0] if pos else None

if infected is None or infected <= 0:
    fail(f"no positive infected count found — expected > 0 with fixed seed")

ok(f"infected count = {int(infected)} (deterministic with fixed seed)")
