# category: functional-feature
"""p21: vital-dynamics net growth — births>deaths grow the population measurably (regression
test for the BirthsByCBR / age-pyramid server fix; mirror of p07's mortality-decline)."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_first_number, strip_progress_bars, ok, fail

stdout = strip_progress_bars(load_stdout(sys.argv[1]))

initial = find_first_number(stdout, r"initial\s+population")
final = find_first_number(stdout, r"final\s+population")

if initial is None or final is None:
    fail(f"could not parse populations (initial={initial}, final={final})")
if initial <= 0 or final <= 0:
    fail(f"non-positive population (initial={initial}, final={final})")
# Births clearly outpace deaths, so the population must grow measurably. This is the
# regression guard for BirthsByCBR + age pyramid: if that path breaks again (wrong
# AliasedDistribution import, degenerate pyramid), the script errors or fails to grow.
ratio = final / initial
if ratio < 1.005:
    fail(f"population did not grow measurably: initial={int(initial)} final={int(final)} "
         f"({ratio:.4f}x) — births should outpace deaths (expected ~+2%/yr)")
if ratio > 1.5:
    fail(f"population growth implausible ({ratio:.2f}x) for one year of vital dynamics")

ok(f"population grew {int(initial)} -> {int(final)} ({ratio:.3f}x)")
