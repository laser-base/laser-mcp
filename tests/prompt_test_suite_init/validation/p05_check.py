# category: prewarm-error-handling
"""p05: prewarm worldpop cache for BRA, IND, RUS at year 2020.

Static check: the generated code must
  1. reference ALL three ISO codes (BRA, IND, RUS)
  2. call the `/prewarm/` endpoint
  3. iterate the three ISOs (a list/tuple with BRA + IND + RUS visible together)
  4. include timing (time.perf_counter / time.time / time.monotonic /
     datetime.now — anything measurable)
  5. include error handling (try/except OR a status_code check)
  6. reference year 2020
"""
import re
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from _helpers import load_generated_code, has_any, missing, ok, fail

code = load_generated_code(sys.argv[1])

isos = [r"\bBRA\b", r"\bIND\b", r"\bRUS\b"]
absent = missing(code, isos)
if absent:
    fail(f"missing ISO code(s): {absent}")

# All three must appear inside a single list/tuple literal to establish that
# the code iterates over them (not e.g. hard-codes three separate calls).
list_regex = r"[\[(][^\]\)]{0,200}?BRA[^\]\)]{0,200}?IND[^\]\)]{0,200}?RUS[^\]\)]{0,200}?[\])]"
if not re.search(list_regex, code, re.IGNORECASE | re.DOTALL):
    # allow the reverse orderings too
    perms = [
        r"[\[(][^\]\)]*?BRA[^\]\)]*?RUS[^\]\)]*?IND[^\]\)]*?[\])]",
        r"[\[(][^\]\)]*?IND[^\]\)]*?BRA[^\]\)]*?RUS[^\]\)]*?[\])]",
        r"[\[(][^\]\)]*?IND[^\]\)]*?RUS[^\]\)]*?BRA[^\]\)]*?[\])]",
        r"[\[(][^\]\)]*?RUS[^\]\)]*?BRA[^\]\)]*?IND[^\]\)]*?[\])]",
        r"[\[(][^\]\)]*?RUS[^\]\)]*?IND[^\]\)]*?BRA[^\]\)]*?[\])]",
    ]
    if not any(re.search(p, code, re.IGNORECASE | re.DOTALL) for p in perms):
        fail("BRA/IND/RUS not grouped in a single list/tuple literal")

if not has_any(code, [r"/prewarm/", r"/prewarm\b"]):
    fail("code does not call the `/prewarm/` endpoint")

if not has_any(code, [
    r"time\.perf_counter\s*\(", r"time\.time\s*\(",
    r"time\.monotonic\s*\(", r"datetime\.now\s*\(",
    r"timeit\.default_timer\s*\(",
]):
    fail("no timing call (time.perf_counter / time.time / time.monotonic / datetime.now)")

if not has_any(code, [r"\btry\s*:", r"\.status_code\b", r"raise_for_status\s*\("]):
    fail("no error handling (try/except / status_code / raise_for_status)")

if not has_any(code, [r"\b2020\b"]):
    fail("code does not reference year 2020")

ok("BRA/IND/RUS list + /prewarm/ + timing + error handling + year 2020 all present")
