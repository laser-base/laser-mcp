"""p05: 2 patches, gravity travel — fraction infected per community."""
import re
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, ok, fail

from _helpers import strip_progress_bars
stdout = strip_progress_bars(load_stdout(sys.argv[1]))

# Accept fractions (0.xx) or percentages (xx.xx%)
fractions = re.findall(r"(\d+(?:\.\d+)?)\s*%", stdout)
if not fractions:
    # Try bare decimals near "infected" or "fraction"
    fractions = re.findall(r"(?:infected|fraction)[^\d]*(\d+(?:\.\d+)?)", stdout, re.IGNORECASE)
if len(fractions) < 2:
    fail(f"expected 2 infected fractions/percentages, found {len(fractions)}: {fractions}")

vals = [float(f) for f in fractions[:2]]
# Normalise: percentages > 1 are already %, bare decimals <= 1 convert
for i, v in enumerate(vals):
    if v > 1:
        vals[i] = v / 100.0

for i, v in enumerate(vals):
    if v <= 0:
        fail(f"community {i} fraction infected = {v:.4f}, expected > 0")
    if v > 1.0:
        fail(f"community {i} fraction infected = {v:.4f}, expected <= 1.0")

ok(f"community fractions infected: {vals[0]:.3f}, {vals[1]:.3f}")
