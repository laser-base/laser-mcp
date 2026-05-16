"""p14: radiation model, 5 communities ABM — mixing matrix + fraction infected.

Primary path: read results.json (schema from `BaseLaserModel.write_results()`).
Fallback: regex-parse stdout for compatibility with prompts that don't yet
call `model.write_results()`. The mixing matrix check stays as a stdout regex
either way — it's not part of the JSON schema.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _helpers import coerce_rate_list, fail, load_results_json, load_stdout, ok


def _check_matrix(stdout: str) -> int:
    """Mixing matrix should appear in stdout as one or more rows of numbers."""
    matrix_rows = re.findall(r"\[[\d\s.,eE+\-]+\]", stdout)
    if not matrix_rows:
        fail("no mixing matrix found in output")
    return len(matrix_rows)


def _check_fractions(vals: list[float]) -> None:
    vals = [v if v <= 1 else v / 100 for v in vals]
    if all(v == 0 for v in vals):
        fail(f"all infected fractions are 0: {vals}")
    ok(f"matrix rows = {_n_matrix_rows}, fractions = {[round(v, 3) for v in vals[:5]]}")


stdout = load_stdout(sys.argv[1])
_n_matrix_rows = _check_matrix(stdout)

# ── Primary: results.json ────────────────────────────────────────────────────
data = load_results_json(sys.argv[1])
if data is not None:
    rates_raw = data.get("summary", {}).get("attack_rate_per_patch")
    if rates_raw is None:
        fail("results.json present but summary.attack_rate_per_patch is null; "
             "use StateTracker with aggregation_level=0 for per-patch output")
    rates = coerce_rate_list(rates_raw, "summary.attack_rate_per_patch")
    _check_fractions(rates)

# ── Fallback: regex on stdout (legacy path) ──────────────────────────────────
# Note: the naive r"[^\d]*" pattern stops at the digit in "patch_0" and captures
# the wrong number; this primary regex anchors on "patch_N" then requires the
# captured number to have a decimal point on the same line.
fractions = re.findall(
    r"(?:patch|community|node|comm)[_\s]?\d+[^\d\n]*(\d+\.\d+)",
    stdout, re.IGNORECASE,
)
if not fractions:
    fractions = re.findall(
        r"(?:fraction|infected|attack)[^:\n]*:\s*([\d.]+)",
        stdout, re.IGNORECASE,
    )
if not fractions:
    fail("no infected fractions found")

_check_fractions([float(f) for f in fractions])
