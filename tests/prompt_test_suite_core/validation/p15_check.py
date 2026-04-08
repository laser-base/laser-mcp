"""p15: births and deaths — active agent count should decrease over 100 timesteps."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_numbers, strip_progress_bars, ok, fail
import re

stdout = strip_progress_bars(load_stdout(sys.argv[1]))

# Expect lines like "Tick N: M active agents"
tick_lines = [l for l in stdout.splitlines()
              if re.search(r"(tick|step|timestep)\s*\d+", l, re.IGNORECASE)
              and re.search(r"(active|alive|agent)", l, re.IGNORECASE)]

if len(tick_lines) < 2:
    fail(f"expected periodic 'active agents' report lines, got {len(tick_lines)}")

counts = []
for line in tick_lines:
    nums = find_numbers(line)
    if nums:
        # The agent count is typically the largest number on the line (not the tick number)
        counts.append(max(nums))

if not counts:
    fail("no agent counts parsed from tick lines")

# Deaths should reduce population — final count < initial
if counts[-1] >= counts[0]:
    fail(f"active agents did not decrease: start={int(counts[0])}, end={int(counts[-1])}")

ok(f"{len(tick_lines)} tick lines, agents: {int(counts[0])} → {int(counts[-1])}")
