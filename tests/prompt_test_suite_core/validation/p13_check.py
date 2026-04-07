"""p13: migration between nodes — infected counts reported each timestep."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_numbers, strip_progress_bars, ok, fail
import re

stdout = strip_progress_bars(load_stdout(sys.argv[1]))

# Expect timestep-level reports of infected agents
ts_lines = [l for l in stdout.splitlines()
            if re.search(r"(timestep|tick|step|day)\s*\d+", l, re.IGNORECASE)
            and re.search(r"\d+", l)]

if len(ts_lines) < 2:
    fail(f"expected timestep infection reports, got {len(ts_lines)} lines")

counts = []
for line in ts_lines:
    nums = find_numbers(line)
    if nums:
        counts.append(nums[-1])

if not counts:
    fail("no numeric infected counts found")

ok(f"{len(ts_lines)} timestep lines, first={int(counts[0])}, last={int(counts[-1])}")
