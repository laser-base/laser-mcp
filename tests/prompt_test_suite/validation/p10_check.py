"""p10: 8 communities, varying coverage — attack rate per community, identify lowest."""
import re
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, ok, fail

stdout = load_stdout(sys.argv[1])

# Attack rates can appear as:
#   a) inline "attack rate = 0.199" (one value per line, possibly in a summary)
#   b) a table column "attack_rate" with values on subsequent rows
#   c) percentages "19.9%"
# Exclude progress-bar percentages (e.g. "100%").

# Strategy: collect all candidate rate values and filter to plausible range.
rates = []

# Pass A1 — explicit "attack_rate=X.XXX" labels (most reliable; includes 0.0 rates)
dec_matches = re.findall(r"attack[_\s]rate\s*[=:→\->\s]*(\d+\.\d+)", stdout, re.IGNORECASE)
if dec_matches:
    rates = [float(v) for v in dec_matches if 0 <= float(v) <= 1]

# Pass A2 — whitespace-delimited table: "patch_N  0.xxx  N  N"
if len(rates) < 8:
    table_rows = re.findall(r"patch_\w+\s+[\d.]+\s+\d[\d,]*\s+(0\.\d{3,})", stdout)
    if table_rows:
        rates = [float(v) for v in table_rows if 0 <= float(v) <= 1]

# Pass A3 — polars box-drawing table: last-column value (attack_rate) before closing │
if len(rates) < 8 and re.search(r"attack[_\s]rate", stdout, re.IGNORECASE):
    polars_vals = re.findall(r"[┆│]\s*(0\.\d{3,})\s*│\s*$", stdout, re.MULTILINE)
    if polars_vals:
        rates = [float(v) for v in polars_vals if 0 <= float(v) <= 1]

# Pass B — percentages anchored to attack-rate context (avoids conflating progress-bar "100%" with
# a real 100% attack rate by only looking on lines that mention "attack rate" or "patch")
if len(rates) < 8:
    pct_rates = []
    for line in stdout.splitlines():
        if re.search(r"attack[_\s]rate|patch_\w+", line, re.IGNORECASE):
            for m in re.finditer(r"(\d+(?:\.\d+)?)\s*%", line):
                v = float(m.group(1)) / 100
                if 0 <= v <= 1:
                    pct_rates.append(v)
    if len(pct_rates) >= 4:
        rates = pct_rates

if len(rates) < 8:
    fail(f"expected attack rates for 8 communities, found {len(rates)}")

for i, r in enumerate(rates):
    if not (0 <= r <= 1):
        fail(f"community {i} attack rate = {r:.4f}, expected 0–1")

if all(r == 0 for r in rates):
    fail("all attack rates are 0")

# Should mention which community had lowest transmission
if not re.search(r"lowest|minimum|least", stdout, re.IGNORECASE):
    fail("output does not identify the community with lowest transmission")

ok(f"{len(rates)} attack rates found, range {min(rates):.3f}–{max(rates):.3f}")
