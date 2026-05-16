"""p16: two-cluster scenario, biweekly, 5 years — attack-rate heatmap PNG + per-community JSON.

JSON-first plus PNG. The prompt asks for a ResultsWriter + StateTracker
aggregation_level=1 (because two_cluster_scenario uses hierarchical
``cluster_X:node_Y`` IDs, so aggregation_level=0 would roll up to
2 clusters instead of giving per-community rows). The validator
verifies both:

  - A PNG was produced (heatmap exists on disk in the per-attempt cwd).
  - results.json has summary.attack_rate_per_group at the right
    granularity (~100 communities, not 2 clusters; rates in [0,1]).

Catches the failure mode where the LLM uses aggregation_level=0,
gets a length-2 array, and either crashes building the heatmap or
silently produces a 2-pixel "heatmap" with the wrong shape.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _helpers import attempt_cwd_for, coerce_rate_list, fail, load_results_json, load_stdout, ok, png_exists

MIN_EXPECTED_COMMUNITIES = 10  # two_cluster_scenario produces ~100; reject 2-cluster rollup

stdout = load_stdout(sys.argv[1])

tests_dir = Path(__file__).parent.parent.parent
found, info = png_exists(stdout, cwd=[attempt_cwd_for(sys.argv[1]), tests_dir])
if not found:
    fail(info)

data = load_results_json(sys.argv[1])
if data is None:
    fail("results.json not found — the generated script must add a ResultsWriter component")

rates_raw = data.get("summary", {}).get("attack_rate_per_group")
n_groups = data.get("num_groups")
if rates_raw is None:
    fail(
        "summary.attack_rate_per_group is null — configure StateTracker "
        "with aggregation_level matching the ID depth (use aggregation_level=1 "
        "for two_cluster_scenario's 'cluster_X:node_Y' IDs)"
    )
rates = coerce_rate_list(rates_raw, "summary.attack_rate_per_group")
if not rates:
    fail("summary.attack_rate_per_group is empty")
if n_groups is not None and len(rates) != n_groups:
    fail(f"summary.attack_rate_per_group length {len(rates)} != num_groups {n_groups}")
if len(rates) < MIN_EXPECTED_COMMUNITIES:
    fail(
        f"summary.attack_rate_per_group has only {len(rates)} entries — "
        "for two_cluster_scenario use aggregation_level=1 (the scenario produces "
        "~100 communities; aggregation_level=0 rolls them up to 2 clusters)"
    )
if any(not (0 <= r <= 1) for r in rates):
    fail(f"summary.attack_rate_per_group out of [0,1]: {rates[:5]}...")

ok(f"PNG exists: {info}; {len(rates)} per-community attack rates, range {min(rates):.3f}–{max(rates):.3f}")
