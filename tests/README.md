# Tests

End-to-end evaluation harness for the MCP RAG servers. The suites measure
whether code generation produces laser scripts that run correctly and produce
plausible output — without human intervention.

Two independent suites share the same runner infrastructure:

| Suite | Server | Suite dir | Default port |
|-------|--------|-----------|--------------|
| `jenner-measles-mcp` | laser-measles | `prompt_test_suite_measles/` | 9766 |
| `jenner-mcp` | laser-core | `prompt_test_suite_core/` | 9765 |

---

## Quick start

```bash
cd tests/

# Measles suite (jenner-measles-mcp)
bash run_suite.sh --suite measles --server http://localhost:9766/mcp

# Core suite (jenner-mcp)
bash run_suite.sh --suite core --server http://localhost:9765/mcp
```

### Before running: check server versions

The runner checks the server's documented `laser-core` version against the
locally installed one. Behaviour depends on how far they diverge:

- **Exact match** — proceed silently.
- **Patch or minor mismatch** (e.g. 1.0.1 server vs 1.0.2 install) — warn and
  proceed. Semver promises backward compatibility within a major release, so
  the generated code is very likely to still run.
- **Major mismatch** (e.g. 1.x.x vs 2.x.x) — abort. Pass `--force` to run
  anyway (e.g. to confirm what specifically broke).

```
⚠️  VERSION MISMATCH: server docs=1.0.1, local install=1.0.2
   Same major version — proceeding (semver promises backward compatibility).
```

You can also check manually:

```bash
python3.11 server_info.py http://localhost:9765/mcp
```

---

## Two-phase suite (`run_suite.sh`)

Both suites use the same script. Each suite runs in two phases:

1. **Smoke phase** — 6 representative prompts, up to `--max-iter` attempts each.
   Stops if fewer than `--smoke-threshold` (default 5/6) pass.
2. **Full phase** — remaining 14 prompts with the same iterative retry logic.

Combined report printed at the end. Exits 0 if ≥ 18/20 passed total.

```bash
bash run_suite.sh [--suite measles|core] [--phase smoke|full|both]
                  [--continue <suite-dir>]
                  [--server URL] [--python PATH]
                  [--max-iter N] [--smoke-threshold N] [--force]

# Suite defaults:
#   measles: --server http://localhost:9766/mcp   suite-dir prompt_test_suite_measles/
#   core:    --server http://localhost:9765/mcp   suite-dir prompt_test_suite_core/

# --phase smoke   runs only smoke prompts; exits 0 if ≥ threshold, 1 otherwise
# --phase full    runs only full prompts (all 20 if no --continue, else 14)
# --phase both    (default) smoke gate → full → combined report
# --continue DIR  with --phase full: pull prior smoke results from DIR/smoke/
# --force         skip version-mismatch abort in iterative_test_runner.py
```

---

## Files

| File | Purpose |
|------|---------|
| `run_suite.sh` | Two-phase orchestrator for both measles and core suites (`--suite measles|core`) — wraps `iterative_test_runner.py` |
| `iterative_test_runner.py` | Serial runner — sends prompt, runs code, validates, retries with error feedback |
| `parallel_test_runner.py` | Same retry behavior as iterative, but fans prompts out concurrently over one MCP session. Faster wall-clock for the full 20-prompt suite. Used directly (not via `run_suite.sh`) — see below. |
| `run_prompt.py` | Standalone: send one prompt, run the code, save `.py` and `.out` |
| `validate_run.py` | Standalone: re-validate a previous `run_prompt.py` output directory |
| `server_info.py` | Print server version/model/chunk-count from a `version_info` call |
| `prompt_test_suite_measles/` | Measles prompts and validators |
| `prompt_test_suite_core/` | laser-core prompts and validators |

---

## Parallel runner (`parallel_test_runner.py`)

For faster iteration on the full suite, run all 20 prompts concurrently against
the same MCP session. Retries within a prompt remain sequential (each retry
depends on the previous error).

```bash
# Measles suite against local alpha server
python3.11 parallel_test_runner.py \
    --server http://localhost:9766/mcp \
    --suite-dir prompt_test_suite_measles \
    --label my-label

# Core suite
python3.11 parallel_test_runner.py \
    --server http://localhost:9765/mcp \
    --suite-dir prompt_test_suite_core \
    --label my-label \
    [--force]   # bypass the version check (e.g. server has 1.0.1 docs, local 1.0.2 install)
```

Output lands in `<suite-dir>/output/parallel_<ts>/`. Same per-attempt subdir
layout as `iterative_test_runner.py` — `parallel_<ts>/p07_iter1_<ts>/` is the
generated script's cwd, with any CSV/PNG/etc. it writes landing there.

Use `iterative_test_runner.py` (or `run_suite.sh`) when you want serialized,
deterministic ordering or the two-phase smoke gate; use `parallel_test_runner.py`
when you want the fastest possible end-to-end signal.

---

## Output structure

Each run creates a timestamped directory under the suite's `output/` folder
(excluded from git via `.gitignore`).

**`run_suite.sh`** (both suites, two-phase):
```
{suite_dir}/output/suite_<ts>/
├── smoke.log
├── full.log
├── smoke/
│   ├── p01_iter1_<ts>.py        # generated script
│   ├── p01_iter1_<ts>.out       # stdout/stderr/exit code
│   └── iterative_summary.json
└── full/
    └── iterative_summary.json
```

---

## Report format

```
Prompt   Result   Attempts   Error sequence
────────────────────────────────────────────────────────────────────
p01      PASS     1/3        ✅
p07      PASS     2/3        RuntimeError → ✅
p12      FAIL     -/3        TypeError → TypeError → ValueError
...

Pass on attempt 1:    7 / 20
Pass after retry:    10 / 20
Never passed:         3 / 20
Total passed:        17 / 20
```

The error sequence shows the error type at each attempt, ending with ✅ if the
model eventually self-corrected. This makes it easy to distinguish transient
errors (model self-corrects on retry) from persistent failures (documentation
or API gap).

---

## Prompt suites

### `prompt_test_suite_measles/` — laser-measles (jenner-measles-mcp)

| Prompts | Topic |
|---------|-------|
| p01–p03 | Single-patch ABM and biweekly basics |
| p04 | ABM with vital dynamics and importation |
| p05–p07 | Multi-patch spatial models (gravity mixing) |
| p08 | Saving plots to disk |
| p09–p10 | Case surveillance and varying vaccination coverage |
| p11 | Supplemental immunization activities (SIA) |
| p12–p13 | Fadeout detection and biennial cycles |
| p14 | Radiation mixing model |
| p15 | Parameter grid sweep (R0 × MCV1) |
| p16 | Two-cluster scenario with heatmap |
| p17 | Custom tracking component |
| p18 | Age-structured demographics with AgePyramidTracker |
| p19 | WPP vital dynamics |
| p20 | Three-model comparison with multiprocessing |

### `prompt_test_suite_core/` — laser-core (jenner-mcp)

| Prompts | Topic |
|---------|-------|
| p01–p04 | LaserFrame basics: properties, state tracking, per-timestep fractions |
| p05–p08 | SI/SIR disease models, components, recovery timers |
| p09–p10 | Reproducibility, age + susceptibility properties |
| p11–p14 | Multi-node models, random and gravity migration |
| p15–p16 | Births/deaths, survival distributions |
| p17 | Population pyramid initialization |
| p18 | Snapshot save/reload |
| p19 | Squashing inactive agents |
| p20 | Full spatial epidemic model → CSV + plot |

Per-prompt validators in `*/validation/` check that outputs are within
plausible ranges (e.g. peak infectious > 0, fractions in [0,1], CSV written).

---

## Building and deploying servers

### laser-core (jenner-mcp)

```bash
# 1. Ingest docs into vectorstore (run when PDF changes)
make ingest-core                    # uses laser.pdf → vectorstore/

# 2. Build Docker image
make build-core

# 3. Start server (uses the already-built image — does NOT rebuild)
make run-core
```

The docs version is extracted automatically from the PDF cover page (`Release X.Y.Z`)
during ingestion and written to `vectorstore/ingest_metadata.json`. It is returned
by `version_info` as `laser_core_docs_version` and checked by the runner against
the locally installed `laser-core` before running any prompts.

### laser-measles (jenner-measles-mcp)

```bash
# 1. Build combined mkdocs markdown in laser-measles repo
make docs-jenner   # → dist/combined_mkdocs.md

# 2. Ingest
make ingest-measles COMBINED_MD=/path/to/dist/combined_mkdocs.md

# 3. Build and run
make build-measles
make run-measles
```

---

## Writing or modifying a validator

A validator is a small Python script in `<suite-dir>/validation/p<NN>_check.py`
that's invoked with one argument — the path to the run's `.out` file — and
must exit 0 (`ok()`) or 1 (`fail()`). Two patterns are easy to get wrong:

**1. Reading files the generated script wrote.** The runners do **not**
currently use identical working-directory layouts: the parallel runner places
each attempt in its own subdirectory and `cd`s there before launching the
script, while the iterative runner launches with `cwd=<out_dir>`. Do not
assume generated files live next to the `.out` file; use the helper to resolve
the effective attempt working directory for a given run:

```python
from _helpers import attempt_cwd_for, load_stdout, ok, fail

csv_path = attempt_cwd_for(sys.argv[1]) / "epidemic_results.csv"
if not csv_path.exists():
    fail(f"epidemic_results.csv not found at {csv_path}")
```

The same applies to PNGs (see `png_exists()` in the measles `_helpers.py`,
which takes a list of candidate cwds).

**2. Reading `results.json` written by laser-measles `ResultsWriter`.** Prefer
the JSON path over stdout regex parsing — the JSON schema is fixed and the
LLM's print format varies. Use `load_results_json(sys.argv[1])` which returns
the parsed dict or `None`. The summary fields you'll most often read are:

| Field | Shape | Notes |
|-------|-------|-------|
| `summary.peak_infectious_global` | scalar | Across all patches |
| `summary.peak_tick` | scalar (0-indexed) | NOT `peak_day` — that was the old name |
| `summary.attack_rate_global` | scalar in [0,1] | |
| `summary.final_state_global` | dict `{S,E,I,R}` | Global compartment counts |
| `summary.attack_rate_per_group` | list[float] | NOT `attack_rate_per_patch` — pre-0.13.2 name |
| `summary.peak_infectious_per_group` | list[int] | |
| `summary.final_state_per_group` | dict `{S,E,I,R}` of list[int] | |

The `_per_group` shape depends on `StateTracker`'s `aggregation_level`: at
`aggregation_level=0` you get one entry per leaf patch; at higher levels the
groups are rolled up (e.g. for hierarchical `cluster_X:node_Y` IDs).

When the value is a list that downstream math expects (`len(rates)`, `min`,
`max`, `0 <= r <= 1`), coerce it through `coerce_rate_list()` first so a
malformed JSON value (scalar, dict, list of strings) produces a clean
`INVALID:` line instead of an uncaught `TypeError`:

```python
rates_raw = data.get("summary", {}).get("attack_rate_per_group")
if rates_raw is None:
    fail("summary.attack_rate_per_group is null — configure StateTracker "
         "with aggregation_level=0 for per-group/per-community output")
rates = coerce_rate_list(rates_raw, "summary.attack_rate_per_group")
```

When laser-measles renames a schema field again, the validators that read it
will silently return INVALID until updated — search for the old key across
`*/validation/*.py` and rename in lock-step with the docs version bump.

---

## Iterating on failures

When prompts fail persistently, the fix is usually one of:

1. **Documentation gap** — add a usage note or gotcha to the source docs,
   rebuild the PDF or combined markdown, re-ingest, rebuild the image.
   - laser-core: edit `laser/docs/`, rebuild PDF, `make ingest-core`, `make build-core`
   - laser-measles: edit `laser-measles/docs/usage.md`, `make docs-jenner`, `make ingest-measles COMBINED_MD=...`, `make build-measles`

2. **Validator bug** — the check script in `*/validation/` rejects valid output.
   Fix the regex/logic and rerun locally (no server redeploy needed).

3. **Retry prompt quality** — the runner feeds the error or validator message
   back to the model on retry. If the model can't self-correct, the prompt
   itself or the error message may need to be more explicit.

The system prompt in `main.py` carries only general API rules (e.g. namespace
package import style, LaserFrame construction patterns) — not fixes for
specific prompt failures.
