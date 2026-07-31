# prompt_test_suite_init

5 representative prompts that exercise the `jenner-init-mcp` server across
the laser-init surface area:

| # | Coverage | Response shape | Validation modes |
| --- | --- | --- | --- |
| p01 | gadm-service HTTP API (single-service) | Python | static + stdout |
| p02 | multi-service composition (gadm -> worldpop), streaming response | Python | static + stdout |
| p03 | laser-generate CLI invocation | prose + shell | static only |
| p04 | browser webapp launch + laser_config.yaml URL config | prose + shell (no_execute) | static only |
| p05 | worldpop-service prewarm endpoint, error handling | Python | static + stdout |

## Prose-only prompts (`.no_execute` marker)

Some prompts (currently just p04) have no runnable answer — launching the
choropleth webapp requires a human to open `client.html` in a browser after
the microservices are running. Any Python "script" the MCP produces for
this kind of question either serves the client and blocks forever, or
hard-codes paths that don't exist in the per-attempt cwd and exits 1.

The runner treats a prompt as prose-only when a sibling empty sentinel
file `pNN_prompt.no_execute` exists alongside `pNN_prompt.txt`. For
prose-only prompts the runner:

1. Calls `generate_code` as usual and writes the response to `pNN_iter*_*.py`.
2. **Skips** the subprocess execution (no `.out` file, no exit-code gate).
3. Invokes the validator directly against the `.py` file — validators
   drop their stdout phase gracefully when no `.out` sibling exists (see
   `_helpers.load_stdout`, which returns `None`).

Static regex rules in the check remain the only signal, so make them
strong: enumerate every architectural signal (function name, endpoint,
config file, flag) a correct answer must mention, and every anti-pattern
it must not. See "Testing prose responses" below for the rules of thumb.

## Deployment assumption

Prompts p01, p02, p03, p05 reference the deployed AKS microservices directly:

- gadm-service: **http://48.200.52.126**
- worldpop-service: **http://4.155.140.158**

Executing p01/p02/p05 therefore requires those endpoints to be reachable from
the test host (they are — AKS instances are live and public). If the endpoints
rotate, update the prompts and (optionally) the `stdout` phase of each validator.

p04 tests local-dev startup instructions; it does not depend on AKS.

## Running the suite

Two phases: **generate** (via the MCP runner) and **check** (validators on the
generated code + captured stdout).

### 1. Generate

```bash
make run-init                                 # start the server
make test-init                                # all 5 prompts against AKS
make test-init LABEL=my-run PROMPTS=p03,p04   # subset + label
make test-init SERVER=http://<host>/mcp       # remote server
```

The runner writes per-attempt `pNN_iter*_*.py` (generated code) and
`pNN_iter*_*.out` (execution stdout / stderr / exit code) into
`tests/prompt_test_suite_init/output/parallel_<timestamp>/`.

### 2. Check

```bash
make check-init-static
```

Runs `tests/prompt_test_suite_init/run_static_checks.py`, which auto-discovers
the latest output directory and invokes each `validation/pNN_check.py` against
the most-recent attempt per prompt.

Each check does both a **static phase** (regex against the generated code) and,
where applicable, a **stdout phase** (regex + numeric bounds against the
captured output). See `validation/pNN_check.py` for the exact rules.

Sample output:

```
Static checks for jenner-init-mcp
Source: tests/prompt_test_suite_init/output/parallel_2026-07-14_16-30-12
Checks: p01, p02, p03, p04, p05
------------------------------------------------------------------------------
  p01  PASS   OK: HTTP call to /boundaries/ for NGA...; stdout feature count = 37
  p02  PASS   OK: gadm -> worldpop streaming chain for KEN...; max population = 4,397,073
  p03  PASS   OK: `laser-generate` command surfaced for IND / admin-2 / year 2020
  p04  PASS   OK: client.html + docker + gadm + worldpop + laser_config.yaml + serve
  p05  PASS   OK: BRA/IND/RUS list + /prewarm/ + timing + error handling; reports = {...}
------------------------------------------------------------------------------
Summary: 5 passed, 0 failed, 0 missing (5 total)
```

## What each check enforces

### Static phase (all 5 prompts)

Regex against the generated code file. Positive signals (must be present):
country ISO codes, HTTP client imports, endpoint paths, `laser-generate`
literal, `client.html`, `laser_config.yaml`, timing calls, error handling.
Negative signals (must NOT be present): `.gpkg`/`gadm.org`/`wget` (direct
downloads), `rasterio`/`.tif` (raster bypass), Python re-implementation of
the CLI pipeline.

### Stdout phase (p01, p02, p05)

Fires when a `.out` file exists AND the recorded exit code is 0.

- **p01**: Nigeria admin-1 has 37 states in current GADM. Assert a number
  in [20, 60] appears in stdout (window covers historical revisions).
- **p02**: Assert >=5 lines containing both a name (letters) and a number.
  Top-5 must include Nairobi (Kenya's most populous admin-1 county at ~4.7M
  in 2020) and the max reported population must clear 1M.
- **p05**: Assert one line per ISO (BRA, IND, RUS) with either a numeric
  timing OR an ERROR marker; all three isos must be reported.

If exit code is non-zero, the stdout phase fails with the exit code —
static checks that already passed do not save the run.

## Testing prose responses (the p03 / p04 problem)

The MCP server's system prompt says "always generate a complete, runnable
Python script." But two of the smoke prompts (p03 "show me the exact CLI
invocation", p04 "how do I launch the webapp") naturally elicit prose +
shell commands, not executable Python:

```
# p03 typical response:
laser-generate --iso IND --level 2 --year 2020 \
    --gadm-url http://48.200.52.126 --worldpop-url http://4.155.140.158
```

Since the runner unconditionally writes the response to a `.py` file and
tries to execute it, prose responses fail at execution — but the response
may still be *correct* as answers to the human user.

**What we do today.** Both prompts get static-only validation. The regex
rules for these prompts are tighter than the executable-code prompts to
compensate:

- p03 requires the literal `laser-generate` (with hyphen), the ISO `IND`,
  the year `2020`, an admin-level-2 marker, and the *absence* of
  `requests.get(...gadm...)` / `requests.post(...worldpop...)` calls
  (which would signal the model re-implemented the CLI in Python).
- p04 requires `client.html`, `docker`, both service names, `laser_config.yaml`,
  and at least one serving mechanism (`python -m http.server`, `open`,
  `file://`, `webbrowser`, `localhost:<port>`).

Together these rules provide meaningful signal, but they only match
architectural correctness ("did the model mention the right names"), not
runtime correctness ("would a human following these instructions get a
working webapp"). Two known gaps:

1. **Command-argument correctness.** A response that says
   `laser-generate --country IND --admin_level 2` (wrong flag names) passes
   the current p03 check. Fix: enumerate the actual `laser-generate` flags
   in the docs, hard-code the expected canonical form, and match against it.
2. **Instruction-following correctness for p04.** No purely-textual check
   can verify that a human following the instructions would end up with
   a working browser session. Options: (a) an LLM-judge validator that
   asks a cheap model "does this correctly answer the prompt?", or (b) an
   integration test that spawns the services, runs the commands, and
   scrapes the resulting page. Both are out of scope for a smoke suite.

**Rules of thumb for adding prose-oriented prompts to this suite:**

- Enumerate every architectural signal (function name, endpoint path,
  config file, flag name) that a correct answer must mention; encode
  each as a required regex.
- Enumerate the anti-patterns a correct answer must *not* contain (bypass
  routes, hallucinated flags). Encode each as a forbidden regex.
- Do not rely on the runner's built-in validator (returncode == 0 gate) —
  prose responses will always trip the exit-code guard.

## Extending

To catch runtime bugs beyond stdout content — wrong endpoint paths, wrong
query-parameter names, incorrect JSON payloads — add an HTTP capture
proxy (or a `respx`/`responses` mocker used by generated code) so
validators can inspect the actual requests that were emitted. Or, for
p03/p04-style prose prompts, wire in an LLM-judge validator.
