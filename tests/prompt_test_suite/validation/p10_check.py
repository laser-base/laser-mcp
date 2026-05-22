"""p10: 8 communities, varying coverage — attack rate per community, identify lowest.

Primary path: read results.json (schema from `BaseLaserModel.write_results()`).
Fallback: regex-parse stdout for compatibility with prompts that don't yet
call `model.write_results()`.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _helpers import fail, load_results_json, load_stdout, ok

EXPECTED_N = 8


def _check_rates(rates: list[float], stdout: str) -> None:
    if len(rates) < EXPECTED_N:
        fail(f"expected attack rates for {EXPECTED_N} communities, found {len(rates)}")
    for i, r in enumerate(rates):
        if not (0 <= r <= 1):
            fail(f"community {i} attack rate = {r:.4f}, expected 0–1")
    if all(r == 0 for r in rates):
        fail("all attack rates are 0")
    if not re.search(r"lowest|minimum|least", stdout, re.IGNORECASE):
        fail("output does not identify the community with lowest transmission")
    ok(f"{len(rates)} attack rates found, range {min(rates):.3f}–{max(rates):.3f}")


# ── Primary: results.json ────────────────────────────────────────────────────
data = load_results_json(sys.argv[1])
if data is not None:
    rates = data.get("summary", {}).get("attack_rate_per_group")
    if rates is None:
        fail("results.json present but summary.attack_rate_per_group is null; "
             "use StateTracker with aggregation_level=0 for per-group/per-community output")
    _check_rates(list(rates), load_stdout(sys.argv[1]))

# ── Fallback: regex on stdout (legacy path) ──────────────────────────────────
stdout = load_stdout(sys.argv[1])
rates: list[float] = []

dec_matches = re.findall(r"attack[_\s]rate\s*[=:→\->\s]*(\d+\.\d+)", stdout, re.IGNORECASE)
if dec_matches:
    rates = [float(v) for v in dec_matches if 0 <= float(v) <= 1]

if len(rates) < EXPECTED_N:
    table_rows = re.findall(r"patch_\w+\s+[\d.]+\s+\d[\d,]*\s+(0\.\d{3,})", stdout)
    if table_rows:
        rates = [float(v) for v in table_rows if 0 <= float(v) <= 1]

if len(rates) < EXPECTED_N and re.search(r"attack[_\s]rate", stdout, re.IGNORECASE):
    polars_vals = re.findall(r"[┆│]\s*(0\.\d{3,})\s*│\s*$", stdout, re.MULTILINE)
    if polars_vals:
        rates = [float(v) for v in polars_vals if 0 <= float(v) <= 1]

if len(rates) < EXPECTED_N:
    pct_rates = []
    for line in stdout.splitlines():
        if re.search(r"attack[_\s]rate|patch_\w+", line, re.IGNORECASE):
            for m in re.finditer(r"(\d+(?:\.\d+)?)\s*%", line):
                v = float(m.group(1)) / 100
                if 0 <= v <= 1:
                    pct_rates.append(v)
    if len(pct_rates) >= 4:
        rates = pct_rates

_check_rates(rates, stdout)
