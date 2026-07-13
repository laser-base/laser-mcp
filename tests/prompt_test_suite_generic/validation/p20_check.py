# category: integration-spatial
"""p20: full spatial scenario — per-patch CSV + multi-panel PNG on disk, total infected > 0."""
import re
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import attempt_cwd_for, load_stdout, find_first_number, png_exists, strip_progress_bars, ok, fail

stdout = strip_progress_bars(load_stdout(sys.argv[1]))
cwd = attempt_cwd_for(sys.argv[1])

if not re.search(r"generic_spatial_results\.csv", stdout, re.IGNORECASE):
    fail("'generic_spatial_results.csv' not mentioned in output")
csv_path = cwd / "generic_spatial_results.csv"
if not csv_path.exists():
    fail(f"generic_spatial_results.csv not found at {csv_path}")

# Multi-panel figure on disk (prompt names generic_spatial_panels.png); fall back to any .png.
png_path = cwd / "generic_spatial_panels.png"
if not png_path.exists():
    png_ok, png_msg = png_exists(stdout, cwd)
    if not png_ok:
        fail(f"generic_spatial_panels.png not found at {png_path}; also {png_msg}")

total = find_first_number(stdout, r"total\s+infected")
if total is None:
    fail("no 'Total infected' value found in output")
if total <= 0:
    fail(f"total infected = {total}, expected > 0")

ok(f"CSV + multi-panel PNG saved; total infected = {int(total)}")
