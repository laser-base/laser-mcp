# Tests

End-to-end evaluation harness for the `jenner-measles-mcp` server. The suite
measures whether RAG-powered code generation produces laser-measles scripts
that run correctly and produce epidemiologically plausible output — without
any human intervention.

## Quick start

```bash
cd tests/
bash run_test_suite.sh
```

This will:
1. Send each of 20 natural-language prompts through `generate_code`
2. Run the generated script with `python3.11`
3. Validate the output of every passing script
4. Print a combined report and exit non-zero if anything failed

## Files

| File | Purpose |
|------|---------|
| `run_test_suite.sh` | Top-level runner — runs all 20 prompts then validates |
| `run_prompt.py` | Sends one prompt through the MCP server, runs the result, saves `.py` and `.out` files |
| `validate_run.py` | Post-run validator — can also be run standalone against any previous run directory |

## Configuration

`run_test_suite.sh` has two variables at the top:

```bash
SERVER=http://4.155.180.84/mcp   # beta
#SERVER=http://172.179.90.171/mcp  # prod
```

Switch the comment to run against prod instead of beta.

The Python interpreter used to run generated scripts and validators defaults
to `python3.11`. Override via `validate_run.py`'s `--python` flag if needed.

## Output

Each run creates a timestamped directory under `prompt_test_suite/output/`:

```
prompt_test_suite/output/run_2026-03-24_12-53-50/
├── p01.log           # full log: prompt, generated code path, stdout, result
├── p01_generated.py  # generated script (timestamped name in practice)
├── p01.out           # raw stdout/stderr + exit code from the generated script
├── p02.log
...
```

## Report format

The report has two sections. First, a runtime pass/fail per prompt:

```
PASS  p01
PASS  p02
FAIL  p09  |  IndexError: list index out of range
...
```

Then, after the divider, output validation for every prompt that ran:

```
─────────────────────────────────────────
Output validation
─────────────────────────────────────────
PASS       p01   OK: peak infectious = 33604
PASS       p02   OK: recovered = 43396
WRONG      p13   INVALID: all annual peaks are 0 — model likely not seeded correctly
FAIL       p09   IndexError: list index out of range
...
```

Three-tier result:

| Result | Meaning |
|--------|---------|
| `PASS` | Script ran and output is epidemiologically plausible |
| `WRONG` | Script ran without error but output is nonsense (false positive) |
| `FAIL` | Script crashed at runtime |

## Running validation standalone

You can re-validate any previous run without re-generating code:

```bash
cd tests/
python3.11 validate_run.py prompt_test_suite/output/run_2026-03-24_12-53-50/

# Against a different Python interpreter:
python3.11 validate_run.py <run-dir> --python /path/to/python
```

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
