# Tests

End-to-end evaluation harness for the MCP RAG servers. The suites measure
whether code generation produces laser scripts that run correctly and produce
plausible output — without human intervention.

Two independent suites share the same runner infrastructure:

| Suite | Server | Suite dir | Default port |
|-------|--------|-----------|--------------|
| `jenner-measles-mcp` | laser-measles | `prompt_test_suite/` | 9766 |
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

The runner automatically checks that the server's documented laser-core version
matches the locally installed version. If they diverge it aborts with a warning:

```
⚠️  VERSION MISMATCH: server docs=1.0.0, local install=1.0.1
   Generated code may use the wrong API. Re-ingest with the correct docs version.
   Use --force to run anyway.
```

To bypass (e.g. investigating a known mismatch): `--force`.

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
#   measles: --server http://localhost:9766/mcp   suite-dir prompt_test_suite/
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
| `run_suite.sh` | Two-phase orchestrator for both measles and core suites (`--suite measles|core`) |
| `iterative_test_runner.py` | Core runner — sends prompt, runs code, validates, retries with error feedback |
| `run_prompt.py` | Standalone: send one prompt, run the code, save `.py` and `.out` |
| `validate_run.py` | Standalone: re-validate a previous `run_prompt.py` output directory |
| `server_info.py` | Print server version/model/chunk-count from a `version_info` call |
| `prompt_test_suite/` | Measles prompts and validators |
| `prompt_test_suite_core/` | laser-core prompts and validators |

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

### `prompt_test_suite/` — laser-measles (jenner-measles-mcp)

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
make ingest-core                    # uses laser-core-v1.0.1.pdf → vectorstore/

# 2. Build Docker image (pass docs version so version_info is accurate)
make build-core LASER_CORE_DOCS_VERSION=1.0.1

# 3. Start server (uses the already-built image — does NOT rebuild)
make run-core
```

The docs version is baked into the image as `LASER_CORE_DOCS_VERSION` and
returned by `version_info`. The runner checks it against the locally installed
`laser-core` before running any prompts.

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

## Iterating on failures

When prompts fail persistently, the fix is usually one of:

1. **Documentation gap** — add a usage note or gotcha to the source docs,
   rebuild the PDF or combined markdown, re-ingest, rebuild the image.
   - laser-core: edit `laser/docs/`, rebuild PDF, `make ingest-core`, `make build-core LASER_CORE_DOCS_VERSION=X.Y.Z`
   - laser-measles: edit `laser-measles/docs/usage.md`, `make docs-jenner`, `make ingest-measles COMBINED_MD=...`, `make build-measles`

2. **Validator bug** — the check script in `*/validation/` rejects valid output.
   Fix the regex/logic and rerun locally (no server redeploy needed).

3. **Retry prompt quality** — the runner feeds the error or validator message
   back to the model on retry. If the model can't self-correct, the prompt
   itself or the error message may need to be more explicit.

The system prompt in `main.py` carries only general API rules (e.g. namespace
package import style, LaserFrame construction patterns) — not fixes for
specific prompt failures.
