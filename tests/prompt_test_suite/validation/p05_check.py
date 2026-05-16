"""p05: 2 patches, gravity travel — fraction infected per community.

JSON-first validator. Reads ``summary.attack_rate_per_group`` from the
results.json that ResultsWriter writes at end of run. No stdout regex —
the prompt explicitly asks for ResultsWriter + ``aggregation_level=0``,
so the JSON is the contract.

If results.json is missing the validator fails loudly rather than
falling back to stdout parsing. That's intentional: the goal of this
migration is to make stdout-format drift (extra columns, different
headers, tidied-up tables) stop breaking validation.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _helpers import coerce_rate_list, fail, load_results_json, ok

EXPECTED_N_PATCHES = 2

data = load_results_json(sys.argv[1])
if data is None:
    fail("results.json not found — the generated script must add a ResultsWriter component")

rates_raw = data.get("summary", {}).get("attack_rate_per_group")
if rates_raw is None:
    fail("summary.attack_rate_per_group is null — configure StateTracker with aggregation_level=0")
rates = coerce_rate_list(rates_raw, "summary.attack_rate_per_group")

if len(rates) != EXPECTED_N_PATCHES:
    fail(f"expected {EXPECTED_N_PATCHES} per-community attack rates, got {len(rates)}: {rates}")

for i, v in enumerate(rates):
    if not (0.0 < v <= 1.0):
        fail(f"community {i} attack rate = {v:.4f}, expected in (0, 1]")

ok(f"community attack rates: {rates[0]:.3f}, {rates[1]:.3f}")
