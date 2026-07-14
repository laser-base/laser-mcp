# category: multi-service-streaming
"""p02: chain gadm-service -> worldpop-service, streamed aggregation.

Static check: the generated code must
  1. reference the country ISO "KEN"
  2. hit BOTH the gadm boundaries endpoint AND the worldpop aggregate endpoint
  3. use an HTTP client
  4. hit `/aggregate` on worldpop (POST) — the streaming endpoint
  5. handle the response as a stream OR iterate rows (any of: stream=True,
     iter_lines, aiter_lines, ndjson, JSONDecoder, json.loads per line)
  6. NOT read a raster raw (rasterio / .tif)
  7. print a top-N result (some indication of ranking / sort / head)
"""
import re
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from _helpers import load_generated_code, has_any, strip_comments_and_strings, ok, fail

code = load_generated_code(sys.argv[1])
active = strip_comments_and_strings(code)

if not has_any(code, [r"\bKEN\b"]):
    fail("code does not reference ISO 'KEN'")

if not has_any(code, [r"/boundaries/"]):
    fail("code does not call the gadm `/boundaries/` endpoint")

if not has_any(code, [r"/aggregate\b"]):
    fail("code does not call the worldpop `/aggregate` endpoint")

http_clients = [
    r"\brequests\.(get|post)\b", r"\bhttpx\.(get|post|AsyncClient|Client)\b",
    r"\baiohttp\b", r"\burlopen\b",
]
if not has_any(active, http_clients):
    fail("no HTTP client call found (requests/httpx/aiohttp/urlopen)")

stream_signals = [
    r"stream\s*=\s*True",
    r"\biter_lines\b", r"\baiter_lines\b",
    r"\biter_content\b",
    r"\bJSONDecoder\b",
    r"ndjson",
    r"for\s+line\s+in\s+",
    r"json\.loads\s*\(\s*line",
]
if not has_any(code, stream_signals):
    fail("no streaming/incremental JSON handling of /aggregate response")

forbidden = [r"\brasterio\b", r"\.tif\b", r"read_file\s*\(.*worldpop", r"\bwget\s+", r"\bcurl\s+-O\b"]
bad = [p for p in forbidden if re.search(p, code, re.IGNORECASE)]
if bad:
    fail(f"direct-raster / bypass hallmark(s) present: {bad}")

top_n_signals = [
    r"\bsorted\s*\(", r"\.sort\s*\(", r"\.nlargest\s*\(",
    r"\bheapq\b", r"\[:5\]", r"top", r"most\W*populous",
]
if not has_any(code, top_n_signals):
    fail("no top-5 ranking / sort visible in code")

ok("gadm -> worldpop streaming chain for KEN with top-N ranking; no raster bypass")
