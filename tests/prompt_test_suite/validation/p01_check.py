"""p01: ABM single city 100K, 365 days — print peak infectious.

Primary: results.json (schema from `BaseLaserModel.write_results()`) supplies
``summary.peak_infectious_global``. Fallback: stdout regex.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _helpers import fail, find_first_number, load_results_json, load_stdout, ok


def _check(peak: float) -> None:
    if peak <= 0:
        fail(f"peak infectious = {peak}, expected > 0")
    if peak >= 100_000:
        fail(f"peak infectious = {peak} exceeds population (100,000)")
    ok(f"peak infectious = {int(peak)}")


# ── Primary: results.json ────────────────────────────────────────────────────
data = load_results_json(sys.argv[1])
if data is not None:
    peak = data.get("summary", {}).get("peak_infectious_global")
    if peak is None:
        fail("results.json present but summary.peak_infectious_global is null")
    _check(float(peak))

# ── Fallback: regex on stdout ────────────────────────────────────────────────
stdout = load_stdout(sys.argv[1])
peak = find_first_number(stdout, r"peak\s+infectious")
if peak is None:
    fail("no peak infectious count found in output")
_check(peak)
