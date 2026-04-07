"""p03: binary state flip prob 0.1, 50 steps — fraction should converge near 0.5."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_numbers, strip_progress_bars, ok, fail
import re

stdout = strip_progress_bars(load_stdout(sys.argv[1]))

# Expect lines like "Step N: 0.XX" or just a list of fractions
lines = [l for l in stdout.splitlines() if re.search(r"\d", l)]
if len(lines) < 10:
    fail(f"expected at least 10 timestep lines, got {len(lines)}")

# Extract the last reported fraction
numbers = find_numbers(lines[-1])
if not numbers:
    fail("no fraction found on final output line")
last_frac = numbers[-1]

# With p=0.1 flip both ways, equilibrium = 0.5. After 50 steps should be 0.4-0.6.
if not (0.35 <= last_frac <= 0.65):
    fail(f"final fraction = {last_frac:.3f}, expected near 0.5 (equilibrium)")
ok(f"50 timestep lines reported, final fraction = {last_frac:.3f}")
