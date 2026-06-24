# category: functional-feature
"""p07: mortality — deaths (no births) make the population decline measurably (not a no-op)."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_first_number, strip_progress_bars, ok, fail

stdout = strip_progress_bars(load_stdout(sys.argv[1]))

initial = find_first_number(stdout, r"initial\s+population")
final = find_first_number(stdout, r"final\s+population")

if initial is None or final is None:
    fail(f"could not parse populations (initial={initial}, final={final})")
if initial <= 0 or final <= 0:
    fail(f"non-positive population (initial={initial}, final={final})")
# Deaths with no births must shrink the population measurably. This closes the
# "no-op vital dynamics" gap: an implementation that ignored mortality (or added
# births) would leave the population unchanged/growing and fail here.
ratio = final / initial
if ratio > 0.995:
    fail(f"population did not decline measurably: initial={int(initial)} final={int(final)} "
         f"({ratio:.4f}x) — mortality with no births should reduce it (~-5%/yr expected)")
if ratio < 0.5:
    fail(f"population decline implausible ({ratio:.2f}x) for one year of mortality")

ok(f"population declined {int(initial)} -> {int(final)} ({ratio:.3f}x)")
