# prompt_test_suite_init

5 representative prompts that exercise the `jenner-init-mcp` server across
the laser-init surface area:

| # | Coverage | Static check |
| --- | --- | --- |
| p01 | gadm-service HTTP API (single-service) | HTTP client + `/boundaries/` + feature-count print, no direct downloads |
| p02 | multi-service composition (gadm -> worldpop), streaming response | Both services + streaming iterator + top-N ranking, no raster bypass |
| p03 | laser-generate CLI invocation | `laser-generate` command + ISO + year + admin level, no Python re-implementation |
| p04 | browser webapp launch + laser_config.yaml URL config | `client.html` + docker + both services + config file + serve/open command |
| p05 | worldpop-service prewarm endpoint, error handling | BRA/IND/RUS as a list + `/prewarm/` + timing + error handling + year |

## Running the suite

Two phases: **generate** (via the MCP runner) and **check** (static text analysis of the generated code).

### 1. Generate

```bash
# Start the server, then run the parallel runner
make run-init
make test-init                                # all 5 prompts
make test-init LABEL=my-run PROMPTS=p03,p04   # subset + label
make test-init SERVER=http://<host>/mcp       # remote server
```

The runner writes per-attempt `pNN_iter*_*.py` (generated code) and
`pNN_iter*_*.out` (execution stdout/stderr/exit code) into
`tests/prompt_test_suite_init/output/parallel_<timestamp>/`.

**Note on the runner's built-in validator.** `parallel_test_runner.py` skips
validation when `returncode != 0`, so its pass/fail counts in this suite only
tell you whether the generated Python executed. Because init prompts hit HTTP
microservices that usually are not running in CI, expect the runner to report
"execution failed" for most prompts even when the generated code is correct.
That is what the standalone static checker (below) is for.

### 2. Static checks

```bash
make check-init-static                       # auto-discovers the latest output dir
```

Equivalent to:

```bash
python3 tests/prompt_test_suite_init/run_static_checks.py
```

Or point at a specific output dir / arbitrary `.py` files:

```bash
python3 tests/prompt_test_suite_init/run_static_checks.py \
    --output-dir tests/prompt_test_suite_init/output/parallel_2026-07-14_16-30-12

python3 tests/prompt_test_suite_init/run_static_checks.py \
    --code p01=/tmp/hand_p01.py p03=/tmp/hand_p03.py
```

Exit code 0 = every check passed. Exit code 1 = at least one failure or a
missing generated file.

Sample output:

```
Static checks for jenner-init-mcp
Source: tests/prompt_test_suite_init/output/parallel_2026-07-14_16-30-12
Checks: p01, p02, p03, p04, p05
------------------------------------------------------------------------------
  p01  PASS     OK: HTTP call to /boundaries/ for NGA with feature count printed
  p02  PASS     OK: gadm -> worldpop streaming chain for KEN with top-N ranking
  p03  PASS     OK: `laser-generate` command surfaced for IND / admin-2 / year 2020
  p04  PASS     OK: client.html + docker + gadm + worldpop + laser_config.yaml + serve
  p05  PASS     OK: BRA/IND/RUS list + /prewarm/ + timing + error handling + year 2020
------------------------------------------------------------------------------
Summary: 5 passed, 0 failed, 0 missing (5 total)
```

## What the checks look for (and what they don't)

Each `validation/pNN_check.py` runs regex-based text checks against the
generated `.py` file. They enforce **architectural correctness** — the code
uses the microservice-first patterns baked into the server's system prompt —
not runtime correctness. For runtime correctness we would need the
microservices themselves in the test loop (see "Extending" below).

Concretely, the checks catch things like:

- The `NGA` ISO is referenced (p01)
- No direct GADM downloads (`.gpkg`, `gadm.org`, `wget`) (p01)
- The `/aggregate` response is handled as a stream (`stream=True`,
  `iter_lines`, `ndjson`, etc.) rather than buffered whole (p02)
- The `laser-generate` CLI is present as a literal command, not just
  imitated with `requests.get(...)` calls to the underlying microservices (p03)
- The webapp answer mentions `client.html`, both services, and
  `laser_config.yaml` (p04)
- The prewarm loop iterates a `[BRA, IND, RUS]` list, has timing, and has
  some error handling (p05)

## Extending

To catch runtime bugs (e.g. wrong endpoint path, wrong query-parameter name),
add microservice fixtures — either real containers via `docker compose` in
CI, or an HTTP mocker (`responses`, `respx`) that captures request URLs and
JSON bodies. Then a `pNN_stdout_check.py` alongside each static check could
enforce that the generated code did in fact hit the expected endpoints in
the expected order.
