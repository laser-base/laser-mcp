"""p07: 3 communities ABM, 6 months — overall peak + fraction infected per community."""
import re
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_first_number, ok, fail

stdout = load_stdout(sys.argv[1])

peak = find_first_number(stdout, r"(?:overall\s+)?(?:epidemic\s+)?peak")
if peak is None:
    fail("no peak infectious count found")
if peak <= 0:
    fail(f"peak = {peak}, expected > 0")

# Find per-community infected fractions.
# Accept any of:
#   - decimal 0–1 fractions:  "patch_0 : 0.980"
#   - percentages > 1:        "community fractions = [49.8, ...]" (divide by 100)
#   - population counts:      "infected 48994 of 50000"  (divide by pop on same line)
#
# Strategy: after a line containing a fraction/infected/attack keyword,
# collect numbers from that line and the following lines until a blank line.
# Also accept any 0.xxx decimal anywhere in the output (clearly a fraction).
vals = []

# Pass 1: 0.xxx decimals anywhere — unambiguously fractions
for m in re.finditer(r"\b0\.\d{2,}\b", stdout):
    v = float(m.group())
    if 0 < v <= 1:
        vals.append(v)

# Pass 2: if no decimals found, look for counts near fraction/infected keywords
if not vals:
    lines = stdout.splitlines()
    in_section = False
    for line in lines:
        ll = line.lower()
        if any(k in ll for k in ("fraction", "infected", "attack", "recover")):
            in_section = True
        if in_section:
            # "X of Y" → X/Y (population count style)
            for m in re.finditer(r"\b(\d+)\s+of\s+(\d+)\b", line, re.IGNORECASE):
                num, denom = float(m.group(1)), float(m.group(2))
                if denom > 0:
                    vals.append(num / denom)
            # "XX.X%" → XX.X/100 (percentage with explicit % sign)
            for m in re.finditer(r"(\d+(?:\.\d+)?)\s*%", line):
                v = float(m.group(1)) / 100
                vals.append(v)
        if in_section and not line.strip():
            break  # blank line ends the section
    # Keep only valid fractions
    vals = [v for v in vals if 0 < v <= 1]

if not vals:
    fail("no per-community infected fractions found")
if all(v == 0 for v in vals):
    fail("all community fractions = 0")

ok(f"peak = {int(peak)}, community fractions = {[round(v, 3) for v in vals[:3]]}")
