"""p19: WPP vital dynamics ABM 300K, 5 years — population start and end."""
import re
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_numbers, ok, fail

stdout = load_stdout(sys.argv[1])

m_start = re.search(r"(?:initial\s+population[^:\n]*|start(?:ing)?\s+pop(?:ulation)?[^:\n]*|pop(?:ulation)?\s+at\s+start)[^:\n]*:\s*(\d[\d,]+)", stdout, re.IGNORECASE)
m_end = re.search(r"(?:final\s+pop(?:ulation)?[^:\n]*|end(?:ing)?\s+pop(?:ulation)?[^:\n]*|pop(?:ulation)?\s+at\s+(?:end|\S+-\S+-\S+))[^:\n]*:\s*(\d[\d,]+)", stdout, re.IGNORECASE)

start = int(m_start.group(1).replace(",", "")) if m_start else None
end = int(m_end.group(1).replace(",", "")) if m_end else None

if start is None or end is None:
    # Only accept plausible population sizes (exclude years like 2010)
    pops = [int(n) for n in find_numbers(stdout) if 50_000 <= n <= 5_000_000]
    if len(pops) < 2:
        fail(
            f"could not find start/end population sizes (found {pops}). "
            f"Print lines like: 'Initial population: 300000' and 'Final population: 333000'"
        )
    start, end = pops[0], pops[-1]

if start <= 0 or end <= 0:
    fail(f"start = {start}, end = {end}: both must be > 0")
if start == end:
    fail(f"start == end == {start}: WPP should produce population change over 5 years")

ok(f"WPP population: {int(start):,} → {int(end):,} (Δ = {end - start:+,})")
