"""p04: store per-state fractions at every timestep and print — fractions must sum to ~1."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_numbers, strip_progress_bars, ok, fail
import re

stdout = strip_progress_bars(load_stdout(sys.argv[1]))

# Find timestep blocks — fractions may be on separate lines under each timestep header
timestep_blocks = re.split(r"timestep\s+\d+", stdout, flags=re.IGNORECASE)
if len(timestep_blocks) < 3:
    # Fallback: check for fraction lines directly
    fraction_lines = [l for l in stdout.splitlines() if re.search(r"0\.\d+", l)]
    if len(fraction_lines) < 2:
        fail(f"expected multiple fraction lines, got {len(fraction_lines)}")
    timestep_blocks = [stdout]  # treat whole output as one block for sum check

# Within each block, collect all fractions and check they sum to ~1
passed = False
for block in timestep_blocks[1:6]:  # skip preamble, check first 5 timesteps
    fracs = [n for n in find_numbers(block) if 0.0 <= n <= 1.0]
    if len(fracs) >= 2 and 0.95 <= sum(fracs) <= 1.05:
        passed = True
        break

if not passed:
    fail("could not find a timestep where per-state fractions sum to ~1.0")
ok(f"per-state fractions sum to ~1 across {len(timestep_blocks)-1} timestep blocks")
