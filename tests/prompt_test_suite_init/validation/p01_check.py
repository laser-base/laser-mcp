# category: single-service-http
"""p01: fetch Nigeria admin-1 boundaries from gadm-service.

Static check: the generated code must
  1. reference the country ISO "NGA"
  2. use an HTTP client to hit the microservice (not `geopandas.read_file(<url>)`
     on a raw GADM asset, not `wget` / `curl -O`)
  3. hit a `/boundaries/` path (the gadm-service convention)
  4. print a feature count derived from the response
  5. NOT reference any direct-download hallmark (`.gpkg`, `.zip`, `gadm.org`)
"""
import re
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from _helpers import (
    load_generated_code, load_stdout, exit_code, find_numbers,
    has_any, strip_comments_and_strings, ok, fail,
)

code = load_generated_code(sys.argv[1])
active = strip_comments_and_strings(code)

if not has_any(code, [r"\bNGA\b"]):
    fail("code does not reference ISO 'NGA'")

http_clients = [
    r"\bimport\s+requests\b", r"\bfrom\s+requests\b",
    r"\bimport\s+httpx\b", r"\bfrom\s+httpx\b",
    r"\bimport\s+aiohttp\b", r"\bfrom\s+aiohttp\b",
    r"\bfrom\s+urllib\b", r"\burllib\.request\b", r"\burlopen\b",
]
if not has_any(active, http_clients):
    fail("no HTTP client import found (expected requests / httpx / aiohttp / urllib)")

if not has_any(code, [r"/boundaries/"]):
    fail("code does not call the `/boundaries/` gadm-service endpoint")

if not has_any(code, [
    r"print\s*\([^)]*len\s*\(",
    r"print\s*\([^)]*(features|count|number)",
]):
    fail("feature count not surfaced (no `print(len(...))` or print of features/count)")

forbidden = [r"\.gpkg\b", r"\.zip\b", r"gadm\.org", r"\bwget\s+", r"\bcurl\s+-O\b"]
bad = [p for p in forbidden if re.search(p, code, re.IGNORECASE)]
if bad:
    fail(f"direct-download hallmark(s) present: {bad}")

msg = "HTTP call to /boundaries/ for NGA with feature count printed; no direct-download hallmarks"

# Stdout phase — only when a .out file exists AND execution succeeded.
stdout = load_stdout(sys.argv[1])
rc = exit_code(sys.argv[1])
if stdout is not None and rc == 0:
    nums = find_numbers(stdout)
    # NGA has 37 states (admin level 1). Accept a generous window
    # to tolerate GADM revisions / version drift.
    plausible = [n for n in nums if 20 <= n <= 60]
    if not plausible:
        fail(f"stdout has no plausible admin-1 feature count (expected 20-60): numbers={nums[:10]}")
    msg += f"; stdout feature count = {int(plausible[0])}"
elif stdout is not None and rc != 0:
    fail(f"code exited with code {rc}; stdout could not be validated")

ok(msg)
