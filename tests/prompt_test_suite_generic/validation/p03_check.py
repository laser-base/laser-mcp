# category: functional-dynamics
"""p03: single-patch SIS — endemic, so infection persists (final infectious > 0)."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_first_number, strip_progress_bars, ok, fail

POP = 100_000
stdout = strip_progress_bars(load_stdout(sys.argv[1]))

peak = find_first_number(stdout, r"peak\s+infectious")
final = find_first_number(stdout, r"final\s+infectious")

if peak is None:
    fail("no 'Peak infectious' value found in output")
if final is None:
    fail("no 'Final infectious' value found in output")
if not (0 < peak <= POP):
    fail(f"peak infectious = {peak}, expected in (0, {POP}]")
# SIS distinguishes itself from SIR by NOT burning out — infection should persist.
if final <= 0:
    fail(f"final infectious = {final}, expected > 0 for an endemic SIS model (it burned out)")

ok(f"peak infectious = {int(peak)}, final infectious = {int(final)} (endemic)")
