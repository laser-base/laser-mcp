# category: sanity
"""p01: single-patch SIR — peak infectious in (0, pop) and final recovered > 0."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_first_number, strip_progress_bars, ok, fail

POP = 100_000
stdout = strip_progress_bars(load_stdout(sys.argv[1]))

peak = find_first_number(stdout, r"peak\s+infectious")
recovered = find_first_number(stdout, r"final\s+recovered")

if peak is None:
    fail("no 'Peak infectious' value found in output")
if recovered is None:
    fail("no 'Final recovered' value found in output")
if not (0 < peak <= POP):
    fail(f"peak infectious = {peak}, expected in (0, {POP}]")
if recovered <= 0:
    fail(f"final recovered = {recovered}, expected > 0 (outbreak should occur)")

ok(f"peak infectious = {int(peak)}, final recovered = {int(recovered)}")
