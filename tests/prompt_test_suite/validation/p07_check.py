"""p07: 3 communities ABM, 6 months — overall peak + fraction infected per community.

Primary path: results.json (schema from `BaseLaserModel.write_results()`).
  - peak                  ← summary.peak_infectious_global
  - per-community vals    ← summary.attack_rate_per_group

Fallback: regex parse of stdout for legacy prompts that don't call
`model.write_results()`.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _helpers import fail, find_first_number, load_results_json, load_stdout, ok

EXPECTED_N = 3


def _check(peak: float, vals: list[float]) -> None:
    if peak <= 0:
        fail(f"peak = {peak}, expected > 0")
    if not vals:
        fail("no per-community infected fractions found")
    if all(v == 0 for v in vals):
        fail("all community fractions = 0")
    if any(v < 0 or v > 1 for v in vals):
        fail(f"community fractions out of range [0,1]: {vals}")
    ok(f"peak = {int(peak)}, community fractions = {[round(v, 3) for v in vals[:EXPECTED_N]]}")


# ── Primary: results.json ────────────────────────────────────────────────────
data = load_results_json(sys.argv[1])
if data is not None:
    summary = data.get("summary", {})
    peak = summary.get("peak_infectious_global")
    if peak is None:
        fail("results.json present but summary.peak_infectious_global is null")
    rates = summary.get("attack_rate_per_group")
    if rates is None:
        fail("results.json present but summary.attack_rate_per_group is null; "
             "use StateTracker with aggregation_level=0 for per-community output")
    _check(float(peak), [float(r) for r in rates])

# ── Fallback: regex on stdout (legacy path) ──────────────────────────────────
stdout = load_stdout(sys.argv[1])

peak = find_first_number(stdout, r"(?:overall\s+)?(?:epidemic\s+)?peak")
if peak is None:
    fail("no peak infectious count found")

# Find per-community infected fractions.
vals: list[float] = []

# Pass 1: 0.xxx decimals anywhere — unambiguously fractions
for m in re.finditer(r"\b0\.\d{2,}\b", stdout):
    v = float(m.group())
    if 0 < v <= 1:
        vals.append(v)

# Pass 2: counts near fraction/infected keywords
if not vals:
    lines = stdout.splitlines()
    in_section = False
    for line in lines:
        ll = line.lower()
        if any(k in ll for k in ("fraction", "infected", "attack", "recover")):
            in_section = True
        if in_section:
            for m in re.finditer(r"\b(\d+)\s+of\s+(\d+)\b", line, re.IGNORECASE):
                num, denom = float(m.group(1)), float(m.group(2))
                if denom > 0:
                    vals.append(num / denom)
            for m in re.finditer(r"(\d+(?:\.\d+)?)\s*%", line):
                v = float(m.group(1)) / 100
                vals.append(v)
        if in_section and not line.strip():
            break
    vals = [v for v in vals if 0 < v <= 1]

_check(float(peak), vals)
