# category: webapp-launch
"""p04: launch the browser choropleth webapp.

Static check: the response (mixed shell + prose) must
  1. reference `client.html` (the actual webapp entry point)
  2. mention `docker` (for starting the microservices)
  3. reference BOTH gadm-service AND worldpop-service (both need to be up)
  4. mention `laser_config.yaml` (explains how URLs get configured)
  5. describe serving the HTML somehow (python -m http.server / http-server /
     `open` / a `file://` reference)
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from _helpers import load_generated_code, has_any, ok, fail

code = load_generated_code(sys.argv[1])

if not has_any(code, [r"client\.html"]):
    fail("no reference to `client.html` (the webapp entry point)")

if not has_any(code, [r"\bdocker\b"]):
    fail("no `docker` command referenced (needed to start the microservices)")

if not has_any(code, [r"gadm[-_ ]?service", r"gadm"]):
    fail("gadm-service not mentioned")

if not has_any(code, [r"worldpop[-_ ]?service", r"worldpop"]):
    fail("worldpop-service not mentioned")

if not has_any(code, [r"laser_config\.yaml"]):
    fail("no reference to `laser_config.yaml` (config source for microservice URLs)")

serve_signals = [
    r"python\s+-m\s+http\.server",
    r"\bhttp-server\b",
    r"\bopen\s+.*\.html",
    r"file://",
    r"\bwebbrowser\b",
    r"\blocalhost:\d+\b",
    r"\b127\.0\.0\.1:\d+\b",
]
if not has_any(code, serve_signals):
    fail("no way to serve or open the webapp described (http.server / open / browser)")

ok("client.html + docker + gadm + worldpop + laser_config.yaml + serve/open all present")
