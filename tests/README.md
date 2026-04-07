# Tests

End-to-end evaluation harness for the `jenner-measles-mcp` server. The suite
measures whether RAG-powered code generation produces laser-measles scripts
that run correctly and produce epidemiologically plausible output — without
any human intervention.

## Quick start

```bash
cd tests/
bash run_suite.sh --server http://4.155.180.84/mcp --max-iter 3
```

This runs the **two-phase iterative suite**:

1. **Smoke phase** (p01, p02, p04, p07, p08, p13) — 6 representative prompts with up
   to `--max-iter` attempts each, feeding errors back to the model on retry.
   If fewer than 5/6 pass, the suite stops and reports failure.
2. **Full phase** (remaining 14 prompts) — same iterative retry logic.

Combined report is printed at the end. Exits 0 if ≥ 18/20 passed total.

## Files

| File | Purpose |
|------|---------|
| `run_suite.sh` | Two-phase orchestrator: smoke gate → full suite → combined report |
| `iterative_test_runner.py` | Core runner — sends a prompt, runs the code, validates, retries with error feedback |
| `run_prompt.py` | Standalone: send one prompt, run the code, save `.py` and `.out` |
| `validate_run.py` | Standalone: re-validate any previous run directory |
| `server_info.py` | Print server version/chunk-count from a `version_info` tool call |

## Options

```bash
bash run_suite.sh [--server URL] [--python PATH] [--max-iter N] [--smoke-threshold N]

# Defaults:
#   --server           http://localhost:9766/mcp
#   --python           /usr/bin/python3.11
#   --max-iter         3
#   --smoke-threshold  5
```

## Output

Each run creates a timestamped directory under `prompt_test_suite/output/`:

```
prompt_test_suite/output/suite_2026-04-07_07-56-43/
├── smoke.log                    # smoke phase full output
├── full.log                     # full phase full output
├── smoke/
│   ├── p01_iter1_<ts>.py        # generated script (attempt 1)
│   ├── p01_iter1_<ts>.out       # stdout/stderr/exit code from that script
│   └── iterative_summary.json   # machine-readable results for smoke prompts
└── full/
    ├── p03_iter1_<ts>.py
    └── iterative_summary.json   # machine-readable results for full prompts
```

## Combined report format

```
Prompt   Result   Attempts   Error sequence
────────────────────────────────────────────────────────────────────
p01      PASS     1/3        ✅
p07      PASS     2/3        AttributeError → ✅
p11      FAIL     -/3        ImportError → polars.InvalidOperationError → ValueError
...

Pass on attempt 1:   11 / 20
Pass after retry:     7 / 20
Never passed:         2 / 20
Total passed:        18 / 20
```

The error sequence shows the error type at each attempt, ending with ✅ if it
eventually passed. This makes it easy to see which errors the model can
self-correct vs. which require documentation or validator fixes.

## Prompt test suite

The 20 prompts live in `prompt_test_suite/prompts/p01_prompt.txt` through
`p20_prompt.txt`. They cover:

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

Per-prompt validators in `prompt_test_suite/validation/` check that outputs
are within epidemiologically plausible ranges (e.g. peak infectious > 0,
fractions in [0, 1], PNG files actually saved to disk).

## Running tools standalone

```bash
# Run a single prompt (one attempt, no retry):
python3.11 run_prompt.py prompt_test_suite/prompts/p01_prompt.txt \
    --server http://4.155.180.84/mcp

# Re-validate a previous single-attempt run (run_prompt.py output only —
# validate_run.py expects p##.log files; it does not support iterative suite output):
python3.11 validate_run.py prompt_test_suite/output/run_2026-04-07_07-56-43/

# Check server identity (version, model, chunk count):
python3.11 server_info.py http://4.155.180.84/mcp
```

## Iterating on failures

When prompts fail persistently, the fix is usually one of:

1. **Documentation gap** — add a gotcha to `laser-measles/docs/usage.md`,
   rebuild docs (`make docs-jenner` in laser-measles), reingest
   (`make ingest-measles COMBINED_MD=...`), rebuild and redeploy the image.
2. **Validator bug** — the check script in `prompt_test_suite/validation/`
   rejects valid output. Fix the regex/logic and rerun locally (no redeploy needed).
3. **Retry prompt quality** — `iterative_test_runner.py` feeds the validator
   message back on retry; if the model can't self-correct, the prompt or
   error message needs to be more explicit.
