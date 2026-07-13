# category: functional-dynamics
"""p06: single-patch SEIRS — exposed + waning; parse S/E/I/R, sustained infection."""
import re
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, strip_progress_bars, ok, fail

stdout = strip_progress_bars(load_stdout(sys.argv[1]))

m = re.search(
    r"Final\s+S:\s*(-?[\d,]+).*?E:\s*(-?[\d,]+).*?I:\s*(-?[\d,]+).*?R:\s*(-?[\d,]+)",
    stdout, re.IGNORECASE | re.DOTALL,
)
if not m:
    fail("could not parse 'Final S: <n> E: <n> I: <n> R: <n>' from output")

S, E, I, R = (int(g.replace(",", "")) for g in m.groups())
if min(S, E, I, R) < 0:
    fail(f"negative compartment: S={S} E={E} I={I} R={R}")
if S + E + I + R <= 0:
    fail(f"all compartments zero: S={S} E={E} I={I} R={R}")
# SEIRS should sustain circulation (waning replenishes susceptibles) and have recovered agents.
if I <= 0:
    fail(f"final infectious I={I}, expected > 0 (SEIRS should sustain endemic circulation)")
if R <= 0:
    fail(f"final recovered R={R}, expected > 0")

ok(f"final S={S} E={E} I={I} R={R} (endemic SEIRS)")
