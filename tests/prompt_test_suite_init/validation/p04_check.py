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
import re
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from _helpers import load_generated_code, load_stdout, exit_code, has_any, ok, fail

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

msg = "client.html + docker + gadm + worldpop + laser_config.yaml + serve/open all present"

# The runner writes prose+shell responses to a .py file and executes them.
# Executing shell-in-comments as Python usually produces empty stdout and
# rc=0 (no-op). Executing a script that hard-codes a path relative to the
# repo root prints an "Error: ..." message and exits 0 gracefully — which
# is what happened on the first live-AKS run and slipped past the static
# checks. Reject that failure mode explicitly.
stdout = load_stdout(sys.argv[1])
rc = exit_code(sys.argv[1])
if stdout is not None and rc == 0:
    stdout_stripped = stdout.strip()
    # "Error:" with a capital E at the start of a line is the classic
    # sad-path print from a script that tried to launch and gave up. Also
    # catch phrasings like "expected directory ... to exist" and
    # "Run this from the repository root" which the current MCP output
    # produces when it hard-codes services/worldpop as SERVE_DIR.
    sad_signals = [
        r"^Error:\b",
        r"expected\s+directory\b.*to\s+exist",
        r"Run\s+this\s+from\s+the\s+repository\s+root",
        r"FileNotFoundError\b",
        r"does\s+not\s+exist\b",
    ]
    for pat in sad_signals:
        if re.search(pat, stdout, re.IGNORECASE | re.MULTILINE):
            fail(f"stdout contains failure-path signal /{pat}/ — code exited cleanly but did nothing useful")
    # Positive signal is optional (the response may be pure prose that
    # produces empty stdout, which is fine). Just record what we saw.
    if stdout_stripped:
        first_line = stdout_stripped.splitlines()[0][:80]
        msg += f"; stdout head: {first_line!r}"
elif stdout is not None and rc != 0:
    fail(f"code exited with code {rc}; stdout could not be validated")

ok(msg)
