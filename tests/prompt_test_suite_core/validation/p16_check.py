"""p16: survival distribution lifespans — agents removed when they die, count decreases."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_numbers, strip_progress_bars, ok, fail
import re

stdout = strip_progress_bars(load_stdout(sys.argv[1]))

# Accept any lines that report an agent/alive count
count_lines = [l for l in stdout.splitlines()
               if re.search(r"\d+", l)
               and re.search(r"(alive|active|agent|remain|count)", l, re.IGNORECASE)]

if not count_lines:
    # Try any numeric lines — just look for count decreasing
    all_lines = [l for l in stdout.splitlines() if re.search(r"\d+", l)]
    count_lines = all_lines

if len(count_lines) < 2:
    fail(f"expected multiple agent count lines, got {len(count_lines)}")

# Extract counts — take the largest number on each line as the agent count
counts = []
for line in count_lines:
    nums = find_numbers(line)
    # Filter to plausible population sizes (> 1 to skip tick numbers)
    large = [n for n in nums if n > 1]
    if large:
        counts.append(max(large))

if len(counts) < 2:
    fail(f"could not extract agent counts from {len(count_lines)} lines")

if counts[-1] >= counts[0]:
    fail(f"agent count never decreased: {int(counts[0])} → {int(counts[-1])} — deaths may not be applied")

ok(f"{len(count_lines)} count lines, agents: {int(counts[0])} → {int(counts[-1])}")
