# category: functional-feature
"""p10: ConstantPopVitalDynamics — total population conserved while an epidemic runs."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_first_number, strip_progress_bars, ok, fail

stdout = strip_progress_bars(load_stdout(sys.argv[1]))

initial = find_first_number(stdout, r"initial\s+population")
final = find_first_number(stdout, r"final\s+population")
peak = find_first_number(stdout, r"peak\s+infectious")

if initial is None or final is None:
    fail(f"could not parse populations (initial={initial}, final={final})")
if peak is None:
    fail("no 'Peak infectious' value found in output")
if initial <= 0 or final <= 0:
    fail(f"non-positive population (initial={initial}, final={final})")
# Constant-population vital dynamics: births balance deaths, so the total should
# stay within a few percent over the run.
drift = abs(final - initial) / initial
if drift > 0.05:
    fail(f"population not conserved: initial={int(initial)} final={int(final)} "
         f"(drift {drift:.1%} > 5%) — ConstantPopVitalDynamics should hold it constant")
if peak <= 0:
    fail(f"peak infectious = {peak}, expected > 0 (an epidemic should occur)")

ok(f"population conserved: {int(initial)} -> {int(final)} (drift {drift:.2%}); peak infectious = {int(peak)}")
