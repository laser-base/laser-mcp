# category: functional-dynamics
"""p02: single-patch SI — infection grows beyond the initial 1%."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_first_number, strip_progress_bars, ok, fail

stdout = strip_progress_bars(load_stdout(sys.argv[1]))

infected = find_first_number(stdout, r"final\s+infected")
pop = find_first_number(stdout, r"total\s+population")

if infected is None:
    fail("no 'Final infected' value found in output")
if pop is None or pop <= 0:
    fail(f"no valid 'Total population' value found (got {pop})")

frac = infected / pop
if frac < 0.02:
    fail(f"infected fraction = {frac:.3f} — disease did not spread beyond the initial 1%")
if infected > pop:
    fail(f"infected ({infected}) exceeds population ({pop})")

ok(f"infected = {int(infected)} / {int(pop)} = {frac:.1%}")
