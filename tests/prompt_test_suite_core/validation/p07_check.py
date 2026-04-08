"""p07: per-agent recovery timer — infected count reported each day, must eventually decline."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_numbers, strip_progress_bars, ok, fail
import re

stdout = strip_progress_bars(load_stdout(sys.argv[1]))

# Collect lines with infection counts: "Day N: M infected" or similar
count_lines = [l for l in stdout.splitlines()
               if re.search(r"(day|tick|step|time)\s*\d+", l, re.IGNORECASE)
               and re.search(r"\d+", l)]

if len(count_lines) < 2:
    fail(f"expected daily infected report lines, got {len(count_lines)}")

# Extract the counts
counts = []
for line in count_lines:
    nums = find_numbers(line)
    # Last number on the line is typically the agent count
    if nums:
        counts.append(nums[-1])

if not counts:
    fail("no numeric infected counts found in day-by-day output")

# Counts should decrease at some point (recovery happening)
ever_decreased = any(counts[i] > counts[i+1] for i in range(len(counts)-1))
if not ever_decreased and counts[-1] > 0:
    fail(f"infected count never decreased (final={int(counts[-1])}) — recovery may not be working")

ok(f"{len(count_lines)} daily reports, peak={int(max(counts))}, final={int(counts[-1])}")
