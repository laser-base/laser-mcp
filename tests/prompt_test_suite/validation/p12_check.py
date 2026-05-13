"""p12: 10 communities biweekly, 10 years — fadeout count.

Primary: derive fadeout count from ``summary.final_state_per_patch["I"]`` —
a community has faded out iff its final I compartment is 0.
Fallback: stdout regex for "N of 10" / "N / 10" / "N communities".
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _helpers import fail, load_results_json, load_stdout, ok


def _check(count: int) -> None:
    if not (0 <= count <= 10):
        fail(f"fadeout count = {count}, expected 0–10")
    ok(f"fadeout count = {count} of 10 communities")


# ── Primary: results.json ────────────────────────────────────────────────────
data = load_results_json(sys.argv[1])
if data is not None:
    final_per_patch = data.get("summary", {}).get("final_state_per_patch")
    if final_per_patch is None or "I" not in final_per_patch:
        fail("results.json present but summary.final_state_per_patch['I'] is missing; "
             "use StateTracker with aggregation_level=0 for per-community final state")
    i_per_patch = final_per_patch["I"]
    fadeouts = sum(1 for i in i_per_patch if i == 0)
    _check(fadeouts)

# ── Fallback: regex on stdout ────────────────────────────────────────────────
stdout = load_stdout(sys.argv[1])
if not re.search(r"fadeout", stdout, re.IGNORECASE):
    fail("output does not mention 'fadeout'")

m = re.search(r"(\d+)\s+(?:of\s+10|/\s*10|communities)", stdout, re.IGNORECASE)
if m is None:
    fail("could not find fadeout count (expected 'N of 10', 'N / 10', or 'N communities')")
_check(int(m.group(1)))
