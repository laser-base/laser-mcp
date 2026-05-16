"""p14: radiation model, 5 communities ABM — mixing matrix + fraction infected.

JSON-first validator. The per-community attack rates come from
``summary.attack_rate_per_group`` in results.json (written by
ResultsWriter), not regex-parsing whatever format the LLM chose for
stdout. The mixing matrix print is still checked via stdout regex —
it's not part of the JSON schema, just an explicit ask in the prompt.

If results.json is missing the validator fails loudly rather than
falling back to stdout parsing. That's the point of the migration:
stop chasing stdout format drift.
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _helpers import fail, load_results_json, load_stdout, ok

EXPECTED_N_PATCHES = 5

stdout = load_stdout(sys.argv[1])

# Mixing matrix: still a stdout-side requirement (not in the JSON schema).
# Look for rows of bracketed numbers — at least one row constitutes evidence
# that the matrix was printed.
matrix_rows = re.findall(r"\[[\d\s.,eE+\-]+\]", stdout)
if not matrix_rows:
    fail("no mixing matrix rows found in stdout (the prompt asks to print it)")

# Attack rates: JSON only. No stdout fallback.
data = load_results_json(sys.argv[1])
if data is None:
    fail("results.json not found — the generated script must add a ResultsWriter component")

rates = data.get("summary", {}).get("attack_rate_per_group")
if rates is None:
    fail("summary.attack_rate_per_group is null — configure StateTracker with aggregation_level=0")
if not isinstance(rates, list):
    fail(
        "summary.attack_rate_per_group must be a list of numbers, "
        f"got {type(rates).__name__}: {rates!r}"
    )
try:
    rates = [float(v) for v in rates]
except (TypeError, ValueError) as exc:
    fail(
        "summary.attack_rate_per_group must be a list of numbers; "
        f"could not convert all elements to float: {rates!r} ({exc})"
    )
if len(rates) != EXPECTED_N_PATCHES:
    fail(f"expected {EXPECTED_N_PATCHES} per-community attack rates, got {len(rates)}: {rates}")
if all(v == 0 for v in rates):
    fail(f"all per-community attack rates are 0: {rates}")
for i, v in enumerate(rates):
    if not (0.0 <= v <= 1.0):
        fail(f"community {i} attack rate = {v:.4f}, expected in [0, 1]")

ok(f"matrix rows = {len(matrix_rows)}, attack rates = {[round(v, 3) for v in rates]}")
