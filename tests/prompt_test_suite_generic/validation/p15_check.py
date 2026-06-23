# category: reproducibility
"""p15: multi-run aggregation — several seeded runs, mean peak summarized."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_first_number, strip_progress_bars, ok, fail

stdout = strip_progress_bars(load_stdout(sys.argv[1]))

runs = find_first_number(stdout, r"\bruns\b")
mean_peak = find_first_number(stdout, r"mean\s+peak")
std_peak = find_first_number(stdout, r"std\s+peak")

if runs is None or mean_peak is None or std_peak is None:
    fail(f"could not parse runs/mean/std (runs={runs}, mean={mean_peak}, std={std_peak})")
if runs < 3:
    fail(f"runs = {runs}; expected several independent runs (>= 3)")
if mean_peak <= 0:
    fail(f"mean peak = {mean_peak}, expected > 0")
if std_peak < 0:
    fail(f"std peak = {std_peak}, expected >= 0")

ok(f"runs = {int(runs)}, mean peak = {mean_peak}, std peak = {std_peak}")
