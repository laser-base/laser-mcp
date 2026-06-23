# laser-generic prompt suite (`jenner-generic-mcp`)

End-to-end evaluation prompts for the laser-generic MCP server. Each prompt is
sent to `generate_code`; the returned script is run, and a per-prompt validator
checks the output is plausible.

- **Server:** `jenner-generic-mcp` (default port 9767)
- **Package under test:** `laser-generic` (imports as `laser.generic`)

## Status: 20 / 20 — full suite passing

A full parallel run of p01–p20 against jenner-generic-mcp @ laser-generic 1.1.0 passes
**20/20** within the 3-attempt retry budget (most recent: 13 on attempt 1, 7 on retry).

Prompts are **ordered by category** (sanity → functional → behavioral → reproducibility →
extensibility → integration). Each validator carries a `# category:` tag on its first line
(`grep -h '# category' validation/*.py` for the full list).

| # | Category | Topic | Validator checks |
|---|----------|-------|------------------|
| p01 | sanity | Single-patch SIR outbreak | peak in (0, pop]; final recovered > 0 |
| p02 | functional-dynamics | Single-patch SI spread | infected grows beyond initial 1% |
| p03 | functional-dynamics | Single-patch SIS endemic | peak > 0; final infectious > 0 (no burnout) |
| p04 | functional-dynamics | Single-patch SEIR | final S/E/I/R valid; R > 0 |
| p05 | functional-dynamics | SIRS waning immunity | final I > 0 and R > 0 (endemic) |
| p06 | functional-dynamics | SEIRS (exposed + waning) | final S/E/I/R; I > 0; R > 0 |
| p07 | functional-feature | Vital dynamics (births/deaths) | initial & final population positive/plausible |
| p08 | functional-feature | Periodic importation into uninfected pop | total imported > 0; peak > 0 |
| p09 | functional-feature | Mass immunization campaign | vaccinated in (0, pop]; peak > 0 |
| p10 | functional-feature | ConstantPopVitalDynamics | population conserved (drift < 5%); peak > 0 |
| p11 | behavioral | Outbreak final size vs R0=2.5 | attack rate in [0.6, 1.0] |
| p12 | behavioral | Pre-outbreak herd immunity (~80%) | no-vax > 0.5; with-vax < no-vax and < 0.6 |
| p13 | behavioral | R0 × coverage sweep | ≥6 results in [0,1]; higher coverage lowers attack rate |
| p14 | reproducibility | Same-seed determinism | two runs' peak infectious identical |
| p15 | reproducibility | Multi-run aggregation (5 seeds) | runs ≥ 3; mean peak > 0; std ≥ 0 |
| p16 | extensibility | Custom tracking component | tracked peak > 0; ticks above 1000 ≥ 1 |
| p17 | integration-spatial | 2-patch gravity migration | both patch peaks > 0 (spread) |
| p18 | integration-spatial | 8-patch distance-gravity network | ≥ 2 patches infected (spread beyond seed) |
| p19 | integration-spatial | Spatial 5-patch → CSV + PNG | `generic_results.csv` + `.png` on disk; total infected > 0 |
| p20 | integration-spatial | 9-patch spatial → CSV + multi-panel PNG | both files on disk; total infected > 0 |

Getting to 20/20 required several corrections to the generic server's system prompt
(`main_generic.py`), all grounded in the docs/installed package:
- node-level results access (`model.nodes.S/I/E/R`), never per-agent `people.state == 1`
- per-model component signatures (SIS needs `infdurdist`; `*RS` add a waning `wandurdist`;
  `SE*` `Transmission` takes `expdurdist`)
- required params: `PropertySet` must include `beta`, `nticks`, `seed` (and `inf_mean` when seeding)
- **importation (p08):** mid-run `seed_infections_randomly` doesn't update node counts, so imports
  never transmit (peak 0) — use the docs' Importation pattern (set agent `state`+`itimer` AND
  update `nodes.S[tick+1]`/`nodes.I[tick+1]`)
- **custom tracker (p16):** `model.nodes.I[tick]` isn't written yet inside a component's `step`;
  count agents by `state == State.INFECTIOUS.value`
- **distance network (p18):** never `get_centroids(scenario)` — define `lats`/`lons` arrays and
  call `distance(lats, lons)`

**Run-to-run variance still exists** (generation is stochastic; ~7/20 rely on a retry, and an
intermittent OpenAI **HTTP 431** "headers too large" — an apparent corporate-proxy artifact,
surfaced as `MCPError` — can occasionally consume retry budget). Re-run affected prompts or
raise `--max-iter` to recover.

## Running

```bash
# Parallel runner (recommended for this suite — discovers the 6 prompts):
make test-generic
# or directly:
python tests/parallel_test_runner.py \
    --python <abs path to venv python> \
    --server http://localhost:9767/mcp \
    --suite-dir tests/prompt_test_suite_generic --label generic-smoke

# Two-phase smoke gate (run_suite.sh: smoke=p01,p04,p08,p12,p16,p19 — one per category;
# full=the remaining 14; passes if >=18/20):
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
and, for the spatial-output prompts (p19, p20), confirm the CSV/PNG exist in the
attempt's working directory via `attempt_cwd_for()`. See `validation/_helpers.py`.
Each validator's first line is a `# category:` tag.

---

## Categories

| Category | Prompts | Count |
|----------|---------|-------|
| sanity | p01 | 1 |
| functional-dynamics | p02–p06 | 5 |
| functional-feature | p07–p10 | 4 |
| behavioral | p11–p13 | 3 |
| reproducibility | p14–p15 | 2 |
| extensibility | p16 | 1 |
| integration-spatial | p17–p20 | 4 |

Two scenarios were redesigned for robustness rather than testing a fragile epidemiological
claim:
- **p12 (herd immunity)** uses pre-outbreak immunization (not routine infant immunization,
  which cannot move the *initial* attack rate).
- **p10 (ConstantPopVitalDynamics)** tests population conservation (an endemic-equilibrium
  test was fragile: stochastic fade-out at low R0, and `model.nodes.I` drifted negative under
  separate births/deaths over a 10-year run — a laser.generic accounting issue, not a
  generation problem).
