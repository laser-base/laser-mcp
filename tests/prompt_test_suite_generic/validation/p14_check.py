# category: reproducibility
"""p14: reproducibility — two same-seed runs produce identical peak infectious."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_first_number, strip_progress_bars, ok, fail

stdout = strip_progress_bars(load_stdout(sys.argv[1]))

run1 = find_first_number(stdout, r"run\s*1\s*peak")
run2 = find_first_number(stdout, r"run\s*2\s*peak")

if run1 is None or run2 is None:
    fail(f"could not parse both peaks (Run 1 peak={run1}, Run 2 peak={run2})")
if run1 <= 0 or run2 <= 0:
    fail(f"peak <= 0 (run1={run1}, run2={run2}); outbreak should occur")
if run1 != run2:
    fail(f"runs differ: Run 1 peak={run1} vs Run 2 peak={run2} — same seed must be reproducible")

ok(f"reproducible: both runs peak = {int(run1)}")
