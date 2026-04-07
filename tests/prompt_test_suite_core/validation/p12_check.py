"""p12: multiple nodes with different sizes — track infections per node over time."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_numbers, ok, fail
import re

stdout = load_stdout(sys.argv[1])

# Should mention nodes and infection counts
node_lines = [l for l in stdout.splitlines()
              if re.search(r"node\s*\d+", l, re.IGNORECASE)]

if len(node_lines) < 2:
    fail(f"expected per-node infection tracking lines, got {len(node_lines)}")

# Check some numeric data exists
all_nums = find_numbers(stdout)
if len(all_nums) < 4:
    fail("too few numbers in output — expected multi-node infection time series")

ok(f"{len(node_lines)} node lines found in output")
