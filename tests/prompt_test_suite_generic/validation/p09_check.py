# category: functional-feature
"""p09: mass immunization campaign — vaccinates susceptibles; model runs and outbreaks."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_first_number, strip_progress_bars, ok, fail

POP = 200_000
# A "mass" campaign immunizes a large fraction of susceptibles, not a token few.
# Real solutions vaccinate ~112k-160k; 10% of pop is a safe floor that still rejects
# no-op / token campaigns.
MIN_MASS = POP // 10  # 20,000
stdout = strip_progress_bars(load_stdout(sys.argv[1]))

vaccinated = find_first_number(stdout, r"vaccinated\s+in\s+campaign")
peak = find_first_number(stdout, r"peak\s+infectious")

if vaccinated is None:
    fail("no 'Vaccinated in campaign' value found in output")
if peak is None:
    fail("no 'Peak infectious' value found in output")
if not (MIN_MASS <= vaccinated <= POP):
    fail(f"vaccinated in campaign = {vaccinated}, expected in [{MIN_MASS}, {POP}] "
         f"(a mass campaign should immunize a large fraction of susceptibles)")
if peak <= 0:
    fail(f"peak infectious = {peak}, expected > 0")

ok(f"vaccinated in campaign = {int(vaccinated)}, peak infectious = {int(peak)}")
