"""p16: survival distribution lifespans — agents removed when they die, count reported."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_numbers, strip_progress_bars, ok, fail
import re

stdout = strip_progress_bars(load_stdout(sys.argv[1]))

# Expect periodic count lines: "Tick N: M agents alive"
tick_lines = [l for l in stdout.splitlines()
              if re.search(r"(tick|step|day)\s*\d+", l, re.IGNORECASE)
              and re.search(r"(alive|active|agent)", l, re.IGNORECASE)]

if len(tick_lines) < 2:
    fail(f"expected periodic agent count lines, got {len(tick_lines)}")

counts = []
for line in tick_lines:
    nums = find_numbers(line)
    if nums:
        counts.append(max(nums))

if not counts:
    fail("no agent counts found")

# Agents should eventually die off
if counts[-1] >= counts[0]:
    fail(f"agent count never decreased: {int(counts[0])} → {int(counts[-1])}")

ok(f"{len(tick_lines)} tick lines, agents: {int(counts[0])} → {int(counts[-1])}")
