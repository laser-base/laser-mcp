"""p11: 3 communities ABM, SIA at 3 months — peak infectious."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_first_number, ok, fail

stdout = load_stdout(sys.argv[1])

peak = find_first_number(stdout, r"peak\s+(?:number\s+of\s+)?infectious|peak\s+infect")
if peak is None:
    fail("no peak infectious count found")
if peak <= 0:
    fail(f"peak infectious = {peak}, expected > 0")

ok(f"peak infectious = {int(peak)}")
