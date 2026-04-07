"""p20: multi-node epidemic — CSV saved, total S/I/R printed."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_first_number, ok, fail
from pathlib import Path
import re

out_path = Path(sys.argv[1])
stdout = load_stdout(sys.argv[1])

# Check CSV was saved
csv_mentioned = bool(re.search(r"epidemic_results\.csv", stdout, re.IGNORECASE))
if not csv_mentioned:
    fail("'epidemic_results.csv' not mentioned in output")

# Check it actually exists (relative to the script's working dir captured in .out)
csv_path = out_path.parent / "epidemic_results.csv"
if not csv_path.exists():
    fail(f"epidemic_results.csv not found at {csv_path}")

# Check total S/I/R printed
s = find_first_number(stdout, r"total\s+S\b")
i = find_first_number(stdout, r"total.*\bI\b")
r = find_first_number(stdout, r"total.*\bR\b")

if s is None or i is None or r is None:
    fail(f"could not parse Total S/I/R from output (S={s}, I={i}, R={r})")

total = s + i + r
if total <= 0:
    fail(f"S+I+R = {total}")

ok(f"CSV saved, Total S={int(s)}  I={int(i)}  R={int(r)}")
