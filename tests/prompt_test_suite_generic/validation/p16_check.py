# category: extensibility
"""p16: custom tracking component — recorded a peak and counted high-incidence ticks."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_first_number, strip_progress_bars, ok, fail

stdout = strip_progress_bars(load_stdout(sys.argv[1]))

peak = find_first_number(stdout, r"tracked\s+peak\s+infectious")
above = find_first_number(stdout, r"ticks\s+above\s+1000")

if peak is None:
    fail("no 'Tracked peak infectious' value found in output")
if above is None:
    fail("no 'Ticks above 1000' value found in output")
if peak <= 0:
    fail(f"tracked peak infectious = {peak}, expected > 0 (custom component recorded nothing)")
if above < 1:
    fail(f"ticks above 1000 = {above}; expected >= 1 (a real outbreak in this population exceeds 1000)")

ok(f"tracked peak infectious = {int(peak)}, ticks above 1000 = {int(above)}")
