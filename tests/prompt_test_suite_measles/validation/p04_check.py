"""p04: ABM 200K, vital dynamics + importation, 85% MCV1 — avg and max infectious.

Primary path: results.json supplies the maximum (peak_infectious_global).
The average is not in the standard schema, so we still regex-parse it from
stdout — but only the average; max comes from JSON when available.

Fallback: full regex on stdout when results.json isn't present (legacy
prompts that don't call `model.write_results()`).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _helpers import fail, find_first_number, load_results_json, load_stdout, ok

stdout = load_stdout(sys.argv[1])

# Average is always read from stdout — not in the JSON schema.
avg = find_first_number(stdout, r"average\s+(?:\w+\s+)*infectious|mean\s+(?:\w+\s+)*infectious")
if avg is None:
    fail("no average infectious count found")
if avg <= 0:
    fail(f"average infectious = {avg}, expected > 0")

# Max: prefer JSON, fall back to stdout regex.
data = load_results_json(sys.argv[1])
if data is not None:
    max_val = data.get("summary", {}).get("peak_infectious_global")
    if max_val is None:
        fail("results.json present but summary.peak_infectious_global is missing/null")
    max_val = float(max_val)
else:
    max_val = find_first_number(stdout, r"max(?:imum)?(?:\s+\w+)*\s+infectious")
    if max_val is None:
        fail("no maximum infectious count found")

if max_val <= 0:
    fail(f"maximum infectious = {max_val}, expected > 0")
if max_val < avg:
    fail(f"maximum ({max_val}) < average ({avg}), impossible")
if max_val >= 200_000:
    fail(f"maximum infectious = {max_val} exceeds population (200,000)")

ok(f"avg = {avg:.1f}, max = {int(max_val)}")
