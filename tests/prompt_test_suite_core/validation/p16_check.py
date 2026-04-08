"""p16: survival distribution lifespans — agents removed over time, count should decrease."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_numbers, strip_progress_bars, ok, fail
from pathlib import Path
import re

text = Path(sys.argv[1]).read_text()
m = re.search(r"=== stdout ===(.*?)(?:=== stderr ===|=== exit code:)", text, re.DOTALL)
stdout = strip_progress_bars(m.group(1) if m else "")

# Accept "Alive at tick N: M" or "Tick N: M alive/active/agents" or similar
count_lines = [l for l in stdout.splitlines()
               if re.search(r"\d+", l)
               and re.search(r"(alive|active|agent|remain|tick|step)", l, re.IGNORECASE)]

if len(count_lines) < 2:
    fail(f"expected periodic alive-count lines, got {len(count_lines)}")

counts = []
for line in count_lines:
    nums = find_numbers(line)
    large = [n for n in nums if n > 1]
    if large:
        counts.append(max(large))

if len(counts) < 2:
    fail(f"could not extract agent counts from output lines")

if counts[-1] >= counts[0]:
    fail(f"agent count never decreased: {int(counts[0])} → {int(counts[-1])} — squash may not be applied")

ok(f"{len(count_lines)} count lines, agents: {int(counts[0])} → {int(counts[-1])}")
