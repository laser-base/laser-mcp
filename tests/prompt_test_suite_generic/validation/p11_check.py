# category: behavioral
"""p11: SIR outbreak final size — attack rate plausible for R0=2.5 (final-size ~0.89)."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_first_number, strip_progress_bars, ok, fail

stdout = strip_progress_bars(load_stdout(sys.argv[1]))

ar = find_first_number(stdout, r"attack\s+rate")
if ar is None:
    fail("no 'Attack rate' value found in output")
# Accept a fraction in [0,1] or a percentage; normalize percentages.
if ar > 1.0:
    ar = ar / 100.0
if not (0.0 < ar <= 1.0):
    fail(f"attack rate = {ar}, expected a fraction in (0, 1]")
# Final-size theory gives ~0.89 for R0=2.5; allow generous stochastic margin.
if ar < 0.6:
    fail(f"attack rate = {ar:.3f}, too low for R0=2.5 (expected ~0.85–0.92; outbreak may not have spread)")

ok(f"attack rate = {ar:.3f}")
