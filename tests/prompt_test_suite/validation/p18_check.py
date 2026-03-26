"""p18: age pyramid tracker, ABM 200K — population size at start and end."""
import re
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_numbers, ok, fail

stdout = load_stdout(sys.argv[1])

# Look for two large population-sized numbers
start = None
end = None

m_start = re.search(r"(?:start|initial|begin)[^\d]*(\d[\d,]+)", stdout, re.IGNORECASE)
m_end = re.search(r"(?:end|final)[^\d]*(\d[\d,]+)", stdout, re.IGNORECASE)

if m_start:
    start = int(m_start.group(1).replace(",", ""))
if m_end:
    end = int(m_end.group(1).replace(",", ""))

if start is None or end is None:
    # Fallback: any two numbers in the range of a plausible population
    pops = [n for n in find_numbers(stdout) if 10_000 <= n <= 500_000]
    if len(pops) < 2:
        fail(f"could not find start/end population sizes (found {pops})")
    start, end = pops[0], pops[-1]

if start <= 0 or end <= 0:
    fail(f"start = {start}, end = {end}: both must be > 0")

ok(f"population: start = {int(start):,}, end = {int(end):,}, change = {end - start:+,}")
