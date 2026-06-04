# laser-generic prompt suite (`jenner-generic-mcp`)

End-to-end evaluation prompts for the laser-generic MCP server. Each prompt is
sent to `generate_code`; the returned script is run, and a per-prompt validator
checks the output is plausible.

- **Server:** `jenner-generic-mcp` (default port 9767)
- **Package under test:** `laser-generic` (imports as `laser.generic`)

## Status: smoke-first (6 prompts)

This suite currently ships the **6 smoke prompts** below. The full 20-prompt
suite is planned — see the roadmap at the bottom.

**Last local run (2026-06-04, jenner-generic-mcp @ laser-generic 1.1.0): 6/6 passing**
(within the 3-attempt retry budget). Getting there required three corrections to the
generic server's system prompt (`main_generic.py`), all grounded in the docs/package:
node-level results access (`model.nodes.S/I/R`), per-model component args
(`infdurdist` for SIR/SEIR, none for SI), and the spatial/migration pattern
(`gravity(pops, distances, …)`, custom components use `self.model`, `model.params`
is a `PropertySet` not a dict, patch count is `model.nodes.count`).

| Prompt | Topic | Validator checks |
|--------|-------|------------------|
| p01 | Single-patch SIR outbreak | peak infectious in (0, pop]; final recovered > 0 |
| p02 | Single-patch SI spread | infected grows beyond initial 1% |
| p03 | Single-patch SEIR | final S/E/I/R parse, valid, R > 0 |
| p04 | Reproducibility (same seed) | two runs' peak infectious identical |
| p05 | Vital dynamics (births/deaths) | initial & final population positive and plausible |
| p06 | Spatial 5-patch + CSV/PNG | `generic_results.csv` + `.png` on disk; total infected > 0 |

## Running

```bash
# Parallel runner (recommended for this suite — discovers the 6 prompts):
make test-generic
# or directly:
python tests/parallel_test_runner.py \
    --python <abs path to venv python> \
    --server http://localhost:9767/mcp \
    --suite-dir tests/prompt_test_suite_generic --label generic-smoke

# Two-phase smoke gate (run_suite.sh splits the 6 into smoke=p01-p03, full=p04-p06):
bash tests/run_suite.sh --suite generic --server http://localhost:9767/mcp \
    --python <abs path to venv python>
```

On Windows + uv: set `PYTHONUTF8=1` and pass an **absolute** `--python` path to
the venv interpreter (the runner cds into a per-attempt subdir before launching
generated scripts). Install the package under test with
`uv pip install laser-generic`.

## Validators

Each `validation/pNN_check.py` is invoked with the run's `.out` path and exits
0 (`ok`) / 1 (`fail`). They parse labeled stdout lines (e.g. `Peak infectious: <n>`)
and, for p06, confirm the CSV/PNG exist in the attempt's working directory via
`attempt_cwd_for()`. See `validation/_helpers.py`.

---

## Roadmap: full 20-prompt suite (TODO)

Planned coverage, mirroring the depth of the core/measles suites:

- p01–p04 — basics: SIR/SI/SEIR single patch, reproducibility *(done as smoke)*
- p05 — vital dynamics *(done as smoke)*
- p06 — spatial multi-patch + CSV/PNG *(done as smoke)*
- p07–p09 — SIS / SIRS / SEIRS dynamics and re-susceptibility
- p10–p11 — importation/seeding patterns (`Infect_Random_Agents`, `seed_infections_randomly`)
- p12–p13 — immunization (`RoutineImmunization`, `ImmunizationCampaign`) and coverage sweeps
- p14–p15 — gravity vs. distance migration; `get_centroids`-based networks
- p16 — parameter sweep (e.g. R0 × coverage) with summary table
- p17 — custom component composition
- p18 — age / demographic structure if supported by laser-generic
- p19 — snapshot/save-reload or multi-run aggregation
- p20 — full spatial scenario → CSV + multi-panel plot

**Open dependency before authoring p07–p20:** pin down how laser-generic surfaces
results (it has **no `StateTracker`** like laser-measles, and no `ResultsWriter`
JSON). Validators must read whatever laser-generic exposes (model/patch arrays,
printed summaries, or written CSVs). Step 1 of that effort: write one reference
model, inspect its result objects, and document the canonical results access here
so all p07–p20 validators target a stable shape.
