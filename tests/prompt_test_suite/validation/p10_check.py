"""p10: 8 communities, varying coverage — attack rate per community, identify lowest."""
import re
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, ok, fail

stdout = load_stdout(sys.argv[1])

# Attack rates can appear as decimals (0.xx) or percentages (xx.xx%)
pct_matches = re.findall(r"(\d+(?:\.\d+)?)\s*%", stdout)
dec_matches = re.findall(r"attack\s+rate[^\d]*(\d+(?:\.\d+)?)", stdout, re.IGNORECASE)

rates = []
if pct_matches:
    rates = [float(v) / 100 for v in pct_matches]
elif dec_matches:
    rates = [float(v) for v in dec_matches]

if len(rates) < 2:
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
