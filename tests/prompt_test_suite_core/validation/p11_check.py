"""p11: per-node infection dynamics — print infected count per node."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_numbers, ok, fail
import re

stdout = load_stdout(sys.argv[1])

# Expect lines like "Node 0: N infected" (5 nodes)
node_lines = [l for l in stdout.splitlines()
              if re.search(r"node\s*\d+", l, re.IGNORECASE)]

if len(node_lines) < 2:
    fail(f"expected per-node infection report (at least 2 nodes), got {len(node_lines)} matching lines")

# Each node line should have a non-negative count
counts = []
for line in node_lines:
    nums = find_numbers(line)
    if nums:
        counts.append(nums[-1])

if not counts:
    fail("no numeric counts found in node report lines")
if all(c == 0 for c in counts):
    fail("all nodes report 0 infected — infection dynamics may not be running")

ok(f"{len(node_lines)} node lines, counts: {[int(c) for c in counts[:5]]}")
