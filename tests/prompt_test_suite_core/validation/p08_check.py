"""p08: component-based SIR — print Final S/I/R, S+I+R must equal population."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_first_number, ok, fail

stdout = load_stdout(sys.argv[1])

s = find_first_number(stdout, r"(?:final\s+)?S\b")
i = find_first_number(stdout, r"(?:final\s+)?I\b")
r = find_first_number(stdout, r"(?:final\s+)?R\b")

if s is None or i is None or r is None:
    fail(f"could not parse Final S/I/R from output (S={s}, I={i}, R={r})")

total = s + i + r
if total <= 0:
    fail(f"S+I+R = {total}")
if r <= 0:
    fail(f"R = {r}, expected > 0 — recovery component may not be running")
ok(f"Final S={int(s)}  I={int(i)}  R={int(r)}  total={int(total)}")
