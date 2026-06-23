# category: integration-spatial
"""p17: 2-patch gravity migration — infection spreads from patch 0 to patch 1."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_first_number, strip_progress_bars, ok, fail

stdout = strip_progress_bars(load_stdout(sys.argv[1]))

p0 = find_first_number(stdout, r"patch\s*0\s*peak")
p1 = find_first_number(stdout, r"patch\s*1\s*peak")

if p0 is None or p1 is None:
    fail(f"could not parse both patch peaks (patch0={p0}, patch1={p1})")
if p0 <= 0:
    fail(f"patch 0 peak = {p0}, expected > 0 (seeded patch should have an outbreak)")
if p1 <= 0:
    fail(f"patch 1 peak = {p1}, expected > 0 (infection should spread there via migration)")

ok(f"patch 0 peak = {int(p0)}, patch 1 peak = {int(p1)} (spread via migration)")
