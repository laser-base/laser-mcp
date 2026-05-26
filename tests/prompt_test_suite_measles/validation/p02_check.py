"""p02: biweekly 50K, 1 year — total recovered at end.

Primary: ``summary.final_state_global["R"]`` from results.json.
Fallback: stdout regex for "recovered: N".
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _helpers import fail, load_results_json, load_stdout, ok


def _check(recovered: float) -> None:
    if recovered <= 0:
        fail(f"recovered = {recovered}, expected > 0")
    if recovered >= 50_000:
        fail(f"recovered = {recovered} exceeds population (50,000)")
    ok(f"recovered = {int(recovered)}")


# ── Primary: results.json ────────────────────────────────────────────────────
data = load_results_json(sys.argv[1])
if data is not None:
    final_global = data.get("summary", {}).get("final_state_global")
    if final_global is None or "R" not in final_global:
        fail("results.json present but summary.final_state_global['R'] is missing")
    _check(float(final_global["R"]))

# ── Fallback: regex on stdout ────────────────────────────────────────────────
stdout = load_stdout(sys.argv[1])
m = re.search(r"recover\w*[^:]*:\s*(\d+)", stdout, re.IGNORECASE)
recovered = float(m.group(1)) if m else None
if recovered is None:
    fail("no recovered count found in output")
_check(recovered)
