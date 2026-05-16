"""p19: WPP vital dynamics ABM, 300K, 5 years — population start and end.

JSON-first where possible, with a stdout fallback for the date-based
LLM-print pattern that's specific to this prompt.

Why the stdout fallback exists at all: results.json's
``final_state_global`` gives us the FINAL population (sum of S+E+I+R at
tick -1), but the schema doesn't include INITIAL population, and the
scenario's declared pop is also outside the JSON. So for the "did the
population change" check we still need the LLM to print both numbers.
The previous validator regex matched the same date-line twice and
declared start == end; this version uses strategy 2 (collect all
date-tagged population values, take first and last) as the primary
path, with explicit label-based strategies only as fallbacks.
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _helpers import fail, find_numbers, load_results_json, load_stdout, ok

stdout = load_stdout(sys.argv[1])

start = end = None

# Strategy 1 (primary): all "Population on/at DATE: NNN" lines. Take first
# (start of run) and last (end of run). This is the format the LLM tends to
# produce when prompted for "size at start and end". `[Pp]opulation` must be
# followed by `on` or `at` and a date-looking token to avoid matching summary
# lines like "Population increased by NNN".
date_pops = re.findall(
    r"[Pp]opulation\s+(?:on|at)\s+[\d\-]+\s*:\s*([\d,]+)",
    stdout,
)
if len(date_pops) >= 2:
    start = int(date_pops[0].replace(",", ""))
    end = int(date_pops[-1].replace(",", ""))

# Strategy 2 (fallback): explicit start/initial and end/final labels.
if start is None or end is None:
    m_start = re.search(
        r"(?:initial|start(?:ing)?)\s+pop(?:ulation)?[^:\n]*:\s*(\d[\d,]+)",
        stdout, re.IGNORECASE,
    )
    m_end = re.search(
        r"(?:final|end(?:ing)?)\s+pop(?:ulation)?[^:\n]*:\s*(\d[\d,]+)",
        stdout, re.IGNORECASE,
    )
    if m_start and m_end:
        start = int(m_start.group(1).replace(",", ""))
        end = int(m_end.group(1).replace(",", ""))

# Strategy 3 (last resort): cross-check against results.json's
# final_state_global for sanity, then fall back to scanning plausible
# population integers out of stdout.
if start is None or end is None:
    data = load_results_json(sys.argv[1])
    json_final = None
    if data:
        fsg = data.get("summary", {}).get("final_state_global") or {}
        if fsg:
            json_final = sum(fsg.values())
    stdout_nocomma = re.sub(r"(\d),(\d{3})", r"\1\2", stdout)
    pops = [int(n) for n in find_numbers(stdout_nocomma) if 50_000 <= n <= 5_000_000]
    if len(pops) < 2:
        fail(
            f"could not find start/end population sizes (found {pops}). "
            "Print lines like 'Population on 2000-01-01: 300000' and "
            "'Population on 2005-01-01: 347000'."
        )
    start, end = pops[0], pops[-1]
    if json_final is not None and abs(end - json_final) / max(json_final, 1) > 0.05:
        # The number we picked as 'end' from stdout disagrees badly with the
        # JSON final-state. Surface this rather than silently passing.
        fail(
            f"stdout-derived end ({end:,}) disagrees with results.json "
            f"final_state_global sum ({json_final:,}) by more than 5%."
        )

if start <= 0 or end <= 0:
    fail(f"start = {start}, end = {end}: both must be > 0")
if start == end:
    fail(f"start == end == {start}: WPP should produce population change over 5 years")

ok(f"WPP population: {start:,} → {end:,} (Δ = {end - start:+,})")
