"""p04: ABM 200K, vital dynamics + importation, 85% MCV1 — avg and max infectious."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_first_number, ok, fail

stdout = load_stdout(sys.argv[1])

avg = find_first_number(stdout, r"average\s+(?:\w+\s+)*infectious|mean\s+(?:\w+\s+)*infectious")
if avg is None:
    fail("no average infectious count found")
if avg <= 0:
    fail(f"average infectious = {avg}, expected > 0")

max_val = find_first_number(stdout, r"max(?:imum)?(?:\s+\w+)*\s+infectious")
if max_val is None:
    fail("no maximum infectious count found")
if max_val <= 0:
    fail(f"maximum infectious = {max_val}, expected > 0")
if max_val < avg:
    fail(f"maximum ({max_val}) < average ({avg}), impossible")
if max_val >= 200_000:
    fail(f"maximum infectious = {max_val} exceeds population (200,000)")

ok(f"avg = {avg:.1f}, max = {int(max_val)}")
