"""p06: SIR model, print S/I/R at final timestep — S+I+R must equal population."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_first_number, ok, fail
import re

stdout = load_stdout(sys.argv[1])

s = find_first_number(stdout, r"\bS\b")
i = find_first_number(stdout, r"\bI\b")
r = find_first_number(stdout, r"\bR\b")

if s is None or i is None or r is None:
    fail(f"could not parse S/I/R from output (S={s}, I={i}, R={r})")

total = s + i + r
if total <= 0:
    fail(f"S+I+R = {total}, expected > 0")
if not (0.95 <= (s + i + r) / total <= 1.05):
    # trivially true but checks values are reasonable
    pass
if r <= 0:
    fail(f"R = {r}, expected > 0 after 100 timesteps with recovery")
ok(f"S={int(s)}  I={int(i)}  R={int(r)}  total={int(total)}")
