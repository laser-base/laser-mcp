# category: functional-dynamics
"""p05: single-patch SIRS — waning immunity keeps all compartments populated at endemicity."""
import re
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, strip_progress_bars, ok, fail

stdout = strip_progress_bars(load_stdout(sys.argv[1]))

m = re.search(r"Final\s+S:\s*(-?[\d,]+).*?I:\s*(-?[\d,]+).*?R:\s*(-?[\d,]+)", stdout, re.IGNORECASE | re.DOTALL)
if not m:
    fail("could not parse 'Final S: <n> I: <n> R: <n>' from output")

S, I, R = (int(g.replace(",", "")) for g in m.groups())
if min(S, I, R) < 0:
    fail(f"negative compartment: S={S} I={I} R={R}")
if S + I + R <= 0:
    fail(f"all compartments zero: S={S} I={I} R={R}")
# With waning immunity the system settles to an endemic state: infection persists (I>0)
# and some agents have recovered (R>0); susceptibles are continually replenished (S>0).
if I <= 0:
    fail(f"final infectious I={I}, expected > 0 (SIRS should sustain endemic circulation)")
if R <= 0:
    fail(f"final recovered R={R}, expected > 0 (no one recovered?)")

ok(f"final S={S} I={I} R={R} (endemic, waning immunity)")
