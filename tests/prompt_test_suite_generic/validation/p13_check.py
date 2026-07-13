# category: behavioral
"""p13: R0 x coverage sweep — results parse, in [0,1], and vaccination reduces attack rate."""
import re
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, strip_progress_bars, ok, fail

stdout = strip_progress_bars(load_stdout(sys.argv[1]))

# Parse lines like "R0 2.5 coverage 0.5: 0.41" (allow ':' or '=' separators, % or fraction).
rows = []
for r0, cov, ar in re.findall(
    r"R0\s*([0-9.]+)\s*coverage\s*([0-9.]+)\s*[:=]\s*([0-9.]+)", stdout, re.IGNORECASE
):
    a = float(ar)
    if a > 1.0:
        a /= 100.0
    rows.append((float(r0), float(cov), a))

if len(rows) < 6:
    fail(f"parsed only {len(rows)} sweep results (expected ~9 R0xcoverage combinations)")
for r0, cov, a in rows:
    if not (0.0 <= a <= 1.0):
        fail(f"attack rate {a} for R0={r0} coverage={cov} not in [0,1]")

# At the highest R0, higher coverage must reduce the attack rate (herd immunity).
max_r0 = max(r for r, _, _ in rows)
at_max = {cov: a for r, cov, a in rows if r == max_r0}
lo, hi = min(at_max), max(at_max)
if not (at_max[hi] < at_max[lo]):
    fail(f"at R0={max_r0}, coverage {hi} attack {at_max[hi]:.3f} not < coverage {lo} attack {at_max[lo]:.3f}")

ok(f"{len(rows)} sweep results; at R0={max_r0}, attack {at_max[lo]:.3f} (cov {lo}) -> {at_max[hi]:.3f} (cov {hi})")
