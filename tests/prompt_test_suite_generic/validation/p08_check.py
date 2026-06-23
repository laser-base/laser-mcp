# category: functional-feature
"""p08: periodic importation into an initially-uninfected SIR — imports occur and seed outbreaks."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_first_number, strip_progress_bars, ok, fail

stdout = strip_progress_bars(load_stdout(sys.argv[1]))

imported = find_first_number(stdout, r"total\s+imported")
peak = find_first_number(stdout, r"peak\s+infectious")

if imported is None:
    fail("no 'Total imported' value found in output")
if peak is None:
    fail("no 'Peak infectious' value found in output")
if imported <= 0:
    fail(f"total imported = {imported}, expected > 0 (periodic importation should introduce agents)")
if peak <= 0:
    fail(f"peak infectious = {peak}, expected > 0 (imported infections should seed transmission)")

ok(f"total imported = {int(imported)}, peak infectious = {int(peak)}")
