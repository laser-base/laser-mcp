"""p05: 2 patches, gravity travel — fraction infected per community.

Primary: ``summary.attack_rate_per_group`` from results.json (2 values).
Fallback: stdout regex.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _helpers import coerce_rate_list, fail, load_results_json, load_stdout, ok, strip_progress_bars

EXPECTED_N = 2


def _check(vals: list[float]) -> None:
    for i, v in enumerate(vals):
        if v <= 0:
            fail(f"community {i} fraction infected = {v:.4f}, expected > 0")
        if v > 1.0:
            fail(f"community {i} fraction infected = {v:.4f}, expected <= 1.0")
    ok(f"community fractions infected: {', '.join(f'{v:.3f}' for v in vals)}")


# ── Primary: results.json ────────────────────────────────────────────────────
data = load_results_json(sys.argv[1])
if data is not None:
    rates_raw = data.get("summary", {}).get("attack_rate_per_group")
    if rates_raw is None:
        fail("results.json present but summary.attack_rate_per_group is null; "
             "use StateTracker with aggregation_level=0 for per-community output")
    rates = coerce_rate_list(rates_raw, "summary.attack_rate_per_group")
    if len(rates) < EXPECTED_N:
        fail(f"expected {EXPECTED_N} per-community attack rates, found {len(rates)}: {rates}")
    _check(rates[:EXPECTED_N])

# ── Fallback: regex on stdout ────────────────────────────────────────────────
stdout = strip_progress_bars(load_stdout(sys.argv[1]))
fractions = re.findall(r"(\d+(?:\.\d+)?)\s*%", stdout)
if not fractions:
    fractions = re.findall(r"(?:infected|fraction)[^\d]*(\d+(?:\.\d+)?)", stdout, re.IGNORECASE)
if len(fractions) < EXPECTED_N:
    fail(f"expected {EXPECTED_N} infected fractions/percentages, found {len(fractions)}: {fractions}")

vals = [float(f) for f in fractions[:EXPECTED_N]]
vals = [v / 100.0 if v > 1 else v for v in vals]
_check(vals)
