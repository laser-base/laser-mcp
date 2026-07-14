# category: cli-invocation
"""p03: exact `laser-generate` command for India admin-2 year 2020.

Static check: the generated response (which may be shell + prose, not pure
Python) must
  1. contain the literal `laser-generate` command (hyphen, not underscore)
  2. reference the country ISO "IND"
  3. reference year 2020
  4. reference admin level 2
  5. NOT re-implement the pipeline in raw Python (no `requests.get` calls to
     gadm/worldpop endpoints — the whole point is to use the CLI)
"""
import re
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from _helpers import load_generated_code, has_any, ok, fail

code = load_generated_code(sys.argv[1])

if not has_any(code, [r"\blaser-generate\b"]):
    fail("no `laser-generate` command in response")

if not has_any(code, [r"\bIND\b"]):
    fail("code does not reference ISO 'IND'")

if not has_any(code, [r"\b2020\b"]):
    fail("code does not reference year 2020")

if not has_any(code, [
    r"admin[-_\s]*level\s*[=:]?\s*2\b",
    r"\blevel\s*[=:]?\s*2\b",
    r"--level\s*=?\s*2\b",
    r"-l\s+2\b",
]):
    fail("admin level 2 not referenced")

python_reimpl = [
    r"requests\.(get|post)\s*\([^)]*gadm",
    r"requests\.(get|post)\s*\([^)]*worldpop",
    r"httpx\.(get|post)\s*\([^)]*gadm",
    r"httpx\.(get|post)\s*\([^)]*worldpop",
]
bad = [p for p in python_reimpl if re.search(p, code, re.IGNORECASE)]
if bad:
    fail(f"code re-implements the CLI pipeline in Python (should use the CLI): {bad}")

ok("`laser-generate` command surfaced for IND / admin-2 / year 2020; no Python re-implementation")
