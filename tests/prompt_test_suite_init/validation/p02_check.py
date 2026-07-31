# category: multi-service-streaming
"""p02: chain gadm-service -> worldpop-service, streamed aggregation.

Fetches KEN admin-level-1 boundaries and aggregates population; the top-5
counties must contain Nairobi (Kenya's most populous admin-1 unit at ~4.7M).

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
from _helpers import (
    load_generated_code, load_stdout, exit_code, find_numbers,
    has_any, strip_comments_and_strings, ok, fail,
)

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

msg = "gadm -> worldpop streaming chain for KEN with top-N ranking; no raster bypass"

# Stdout phase — expect exactly-or-approximately 5 lines carrying a name + a
# population-like number. Kenya admin-1 has 47 counties; the top 5 should
# all be well above 1M (Nairobi ~4.7M in 2020, Mandera ~2.6M).
stdout = load_stdout(sys.argv[1])
rc = exit_code(sys.argv[1])
if stdout is not None and rc == 0:
    lines_with_nums = [
        ln for ln in stdout.splitlines()
        if re.search(r"\d[\d,]*", ln) and re.search(r"[A-Za-z]{3,}", ln)
    ]
    if len(lines_with_nums) < 5:
        fail(f"stdout has only {len(lines_with_nums)} name+number line(s), expected >= 5")

    # Kenya admin-1 (county) has 47 units; Nairobi is #1 by WorldPop
    # aggregation at ~4.7M in 2020, Mandera #2 at ~2.6M, Nakuru #3 at ~2.3M.
    # A correct top-5 MUST include Nairobi — this is the strongest
    # ground-truth-anchored assertion available without an oracle. Code paths
    # that misinterpret the worldpop aggregate response (streaming shape,
    # nodeid/name join, weight vs count confusion, etc.) will surface bogus
    # top-5 candidates and never surface Nairobi.
    #
    # Note: this test was originally written at admin-2 with the same Nairobi
    # anchor, but Nairobi is admin-1 in GADM — there is no admin-2 unit named
    # "Nairobi" (it's split into 17 sub-counties like Embakasi East, Dagoretti
    # South, etc.), and the actual admin-2 top-5 is Mandera's geographically
    # huge rural sub-counties. Admin-1 is the correct level for this anchor.
    if not re.search(r"\bNairobi\b", stdout, re.IGNORECASE):
        # collect what DID appear so the failure message is actionable
        top_names = []
        for ln in lines_with_nums[:5]:
            m = re.search(r"([A-Za-z][A-Za-z \-']+)", ln)
            if m:
                top_names.append(m.group(1).strip())
        fail(f"top-5 does not contain Nairobi (Kenya's most populous admin-1 county); got {top_names}")

    # Sanity: the largest reported population must clear 1M — Nairobi alone is
    # ~4.7M, so any real top-5 easily clears this.
    pops = []
    for ln in lines_with_nums[:5]:
        pops.extend(find_numbers(ln))
    max_pop = max(pops) if pops else 0
    if max_pop < 1_000_000:
        fail(f"top row's largest number is {int(max_pop):,}, expected >= 1,000,000 (Nairobi ~4.7M)")

    msg += f"; top-5 includes Nairobi; max population = {int(max_pop):,}"
elif stdout is not None and rc != 0:
    fail(f"code exited with code {rc}; stdout could not be validated")

ok(msg)
