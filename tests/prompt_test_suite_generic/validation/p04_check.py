# category: functional-dynamics
"""p04: single-patch SEIR — final S/E/I/R parse; counts valid; epidemic progressed (R>0)."""
import re
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, strip_progress_bars, ok, fail

stdout = strip_progress_bars(load_stdout(sys.argv[1]))

# Match the one-line "Final S: <n> E: <n> I: <n> R: <n>" format (commas allowed).
m = re.search(
    r"Final\s+S:\s*(-?[\d,]+).*?E:\s*(-?[\d,]+).*?I:\s*(-?[\d,]+).*?R:\s*(-?[\d,]+)",
    stdout, re.IGNORECASE | re.DOTALL,
)
if not m:
    fail("could not parse 'Final S: <n> E: <n> I: <n> R: <n>' from output")

S, E, I, R = (int(g.replace(",", "")) for g in m.groups())
if min(S, E, I, R) < 0:
    fail(f"negative compartment count: S={S} E={E} I={I} R={R}")
if S + E + I + R <= 0:
    fail(f"all compartments zero: S={S} E={E} I={I} R={R}")
if R <= 0:
    fail(f"final recovered R={R}, expected > 0 (SEIR epidemic should progress to recovery)")

ok(f"final S={S} E={E} I={I} R={R}")
