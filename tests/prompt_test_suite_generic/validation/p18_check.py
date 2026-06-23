# category: integration-spatial
"""p18: distance-based gravity network — infection spreads beyond the seeded patch."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_first_number, strip_progress_bars, ok, fail

stdout = strip_progress_bars(load_stdout(sys.argv[1]))

infected = find_first_number(stdout, r"patches\s+infected")
total = find_first_number(stdout, r"total\s+patches")

if infected is None:
    fail("no 'Patches infected' value found in output")
if total is None or total <= 0:
    fail(f"no valid 'Total patches' value found (got {total})")
if infected < 2:
    fail(f"patches infected = {infected}; expected >= 2 (migration should spread beyond the seeded patch)")
if infected > total:
    fail(f"patches infected ({infected}) exceeds total patches ({total})")

ok(f"patches infected = {int(infected)} / {int(total)}")
