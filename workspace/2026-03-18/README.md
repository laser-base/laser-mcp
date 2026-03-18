# 2026-03-18 — Biennial Measles: Three-Model Comparison

## Goal
Run all three laser-measles model types (Compartmental, Biweekly, ABM) with
parameters targeting endemic biennial cycles, and bring their epidemic curves
as close together as possible.

## Files
| File | Description |
|------|-------------|
| `biennial_three_models.py` | Main script — runs CMP, BWK, ABM and produces the plot |
| `biennial_three_models.png` | Output: infectious time series for all three models |

## Parameters
| Parameter | Value | Notes |
|-----------|-------|-------|
| N | 500 000 | Single patch |
| R0_init | 8.0 | Used by `InitializeEquilibriumStatesProcess` (S₀ = N/R0) |
| seasonality | 0.3 | Sinusoidal forcing |
| CBR | 50 /1k/yr | High birth rate → fast susceptible replenishment |
| CDR | 30 /1k/yr | |
| MCV1 | 0.0 | No routine vaccination |
| Duration | 20 years | |
| Importation | 1.0 /1k/yr (default) | Constant throughout simulation |

## Beta calibration
Calibrated by running each model for 10 years, measuring mean S/N (skipping
2-yr burn-in), then scaling beta to bring all three to the same endemic S/N ≈ 0.117
(effective R0 ≈ 8.5):

| Model | Beta | Mean S/N | Eff R0 |
|-------|------|----------|--------|
| CMP (daily) | 0.90 | 0.118 | 8.5 |
| BWK (biweekly) | 0.55 | 0.119 | 8.4 |
| ABM (daily) | 1.00 | 0.117 | 8.5 |

## Results (pre-calibration baseline)

| Model | Mean I | Peak I | Biennial ratio |
|-------|--------|--------|----------------|
| CMP | 233 | 764 | 1.28 |
| BWK | 363 | 1 173 | 1.31 |
| ABM | 588 | 6 804 | 72.82 |

**CMP and BWK** are showing annual cycles with weak biennial modulation, not
true biennial oscillations.

**ABM** biennial ratio of 72.82 reflects stochastic extinction between peaks
(not a true biennial cycle) — this is expected for individual-level models at
this population size.

## Key findings from exploration

1. **Default importation (1/1k/yr) suppresses biennial cycling** — it re-seeds
   annual epidemics and prevents the susceptible pool from accumulating over 2 years.
   Reducing to 0.1/1k/yr raises BWK biennial ratio to ~2.5.

2. **R0 ≈ 8.5 with CBR=50/1k/yr produces roughly annual cycles**, not biennial.
   The interepidemic interval is too short for the susceptible pool to rebuild
   over 2 years at this birth rate.

3. **CMP and BWK converge well on mean S/N** once betas are calibrated, but
   their absolute mean-I values differ (233 vs 363) because CMP is SEIR (has
   an exposed compartment) while BWK is SIR.

## Next step: formal calibration
Use laser-core calibration tools (via `jenner-mcp`) to properly fit each model
to a biennial target:
- Calibrate BWK first (fastest: 0.1s per 20-year run)
- Then CMP, then ABM
- Target: peak I in big year ≈ 2 000–5 000; off-year peak ≈ 200–500; biennial ratio ≥ 3

## How to run
```bash
cd /home/jbloedow/LASER/laser-mcp/workspace/2026-03-18
/usr/bin/python3.11 biennial_three_models.py
# Runtime: ~25 seconds (ABM dominates)
```
