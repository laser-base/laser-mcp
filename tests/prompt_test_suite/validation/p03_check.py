"""p03: ABM 100K, 180 days, 10 seeds — peak infectious + day of peak.

Primary: ``summary.peak_infectious_global`` and ``summary.peak_tick`` from
results.json. Fallback: stdout regex.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _helpers import fail, find_first_number, load_results_json, load_stdout, ok


def _check(peak: float, day: float) -> None:
    if peak <= 0:
        fail(f"peak infectious = {peak}, expected > 0")
    if peak >= 100_000:
        fail(f"peak infectious = {peak} exceeds population (100,000)")
    # peak_tick is 0-indexed in the JSON schema, validator's bound is 0..180
    if not (0 <= day <= 180):
        fail(f"day of peak = {int(day)}, expected 0–180")
    ok(f"peak = {int(peak)} on day {int(day)}")


# ── Primary: results.json ────────────────────────────────────────────────────
data = load_results_json(sys.argv[1])
if data is not None:
    summary = data.get("summary", {})
    peak = summary.get("peak_infectious_global")
    day = summary.get("peak_tick")
    if peak is None:
        fail("results.json present but summary.peak_infectious_global is null")
    if day is None:
        fail("results.json present but summary.peak_tick is null")
    _check(float(peak), float(day))

# ── Fallback: regex on stdout ────────────────────────────────────────────────
stdout = load_stdout(sys.argv[1])
peak = find_first_number(stdout, r"peak\s+infectious")
if peak is None:
    fail("no peak infectious count found")
day = find_first_number(stdout, r"day\s+(?:of\s+)?peak")
if day is None:
    day = find_first_number(stdout, r"peak.*?day")
if day is None:
    fail("no day of peak found in output")
_check(peak, day)
