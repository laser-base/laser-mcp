# category: functional-feature
"""p07: vital dynamics — initial & final population present, positive, and plausible."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_first_number, strip_progress_bars, ok, fail

stdout = strip_progress_bars(load_stdout(sys.argv[1]))

initial = find_first_number(stdout, r"initial\s+population")
final = find_first_number(stdout, r"final\s+population")

if initial is None or final is None:
    fail(f"could not parse populations (initial={initial}, final={final})")
if initial <= 0 or final <= 0:
    fail(f"non-positive population (initial={initial}, final={final})")
# A year of births/deaths should not move the total by more than ~2x in either
# direction; anything outside that band signals a broken vital-dynamics setup.
if not (0.5 * initial <= final <= 2.0 * initial):
    fail(f"final population {final} implausible vs initial {initial} (expected within 0.5x-2x)")

ok(f"initial population = {int(initial)}, final population = {int(final)}")
