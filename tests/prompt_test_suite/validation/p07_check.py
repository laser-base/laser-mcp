"""p07: 3 communities ABM, 6 months — overall peak + fraction infected per community.

JSON-first validator. Reads:
  - summary.peak_infectious_global  — the "overall epidemic peak"
  - summary.attack_rate_per_group   — per-community fraction-ever-infected

No regex on stdout — the previous version had three strategies and still
missed the LLM's "patch_0: infected = N / N => fraction = V" format.
The prompt now asks explicitly for ResultsWriter + StateTracker
aggregation_level=0; if results.json is missing the validator fails
loudly rather than falling back to stdout parsing.

Note on the "did infection spread" criterion: the prompt seeds only
the first community, then relies on gravity migration to propagate.
A reasonable LLM setup will see SOME secondary infection in the other
two communities; a setup with too-weak migration produces zeros there.
We accept any pattern as long as not ALL three communities are zero
(which would mean the simulation didn't run a meaningful epidemic at all).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _helpers import coerce_rate_list, fail, load_results_json, ok

EXPECTED_N_PATCHES = 3

data = load_results_json(sys.argv[1])
if data is None:
    fail("results.json not found — the generated script must add a ResultsWriter component")

summary = data.get("summary", {})

peak = summary.get("peak_infectious_global")
if peak is None:
    fail("summary.peak_infectious_global is null")
if not isinstance(peak, (int, float)) or peak <= 0:
    fail(f"peak_infectious_global = {peak!r}, expected positive number")

rates_raw = summary.get("attack_rate_per_group")
if rates_raw is None:
    fail("summary.attack_rate_per_group is null — configure StateTracker with aggregation_level=0")
rates = coerce_rate_list(rates_raw, "summary.attack_rate_per_group")

if len(rates) != EXPECTED_N_PATCHES:
    fail(f"expected {EXPECTED_N_PATCHES} per-community attack rates, got {len(rates)}: {rates}")
for i, v in enumerate(rates):
    if not (0.0 <= v <= 1.0):
        fail(f"community {i} attack rate = {v:.4f}, expected in [0, 1]")
if all(v == 0 for v in rates):
    fail(f"all per-community attack rates are 0: {rates} — gravity migration didn't propagate infection")

ok(f"peak = {int(peak)}, community attack rates = {[round(v, 3) for v in rates]}")
