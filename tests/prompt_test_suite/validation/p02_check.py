"""p02: biweekly 50K, 1 year — total recovered at end."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _helpers import load_stdout, find_first_number, ok, fail

import re as _re
stdout = load_stdout(sys.argv[1])
# Match "recovered" followed by optional text then a number >= 100 (avoids matching tick counts)
m = _re.search(r"recover\w*[^:]*:\s*(\d+)", stdout, _re.IGNORECASE)
recovered = float(m.group(1)) if m else None
if recovered is None:
    fail("no recovered count found in output")
if recovered <= 0:
    fail(f"recovered = {recovered}, expected > 0")
if recovered >= 50_000:
    fail(f"recovered = {recovered} exceeds population (50,000)")
ok(f"recovered = {int(recovered)}")
