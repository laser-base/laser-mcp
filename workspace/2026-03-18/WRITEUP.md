# Building a Calibrated Biennial Measles Model in Three Flavours

## The Setup

We have three measles model types in `laser-measles`: **Biweekly (BWK)**, a fast SIR model stepping in 14-day ticks; **Compartmental (CMP)**, a daily SEIR; and **Agent-Based (ABM)**, a stochastic daily SEIR. The goal was to get all three to produce the same endemic biennial dynamics -- a classic feature of measles in large populations -- so we could honestly compare their outputs.

## Discovering the API via MCP

Rather than reading source code, we used the `jenner-measles-mcp-beta` MCP service to look up component signatures, parameter names, and scenario schema requirements interactively, combined with trial and error. This surfaces the things docs alone often miss: that `VitalDynamicsProcess` must be the *first* component in an ABM component list or you get a numba crash; that `ABMModel` accepts a raw polars DataFrame directly; that `StateTracker` returns a `StateArray` object that needs an explicit `np.array(..., dtype=float)` cast before any arithmetic. These are the kinds of sharp edges that only emerge from running code.

## The Biennial Surprise

Our first three-model runs all produced **annual** cycles, not biennial. The culprit: the default importation rate (~1.0 cases/1k/yr) re-seeds infections every year, preventing the two-year susceptible accumulation that drives biennial cycling. Lowering importation to ~0.1/1k/yr allowed the signal to emerge -- but now we had two free parameters (beta and importation rate) that needed joint calibration.

## Calibration with Optuna

We set up an Optuna study for each model targeting:

- **Mean S/N ~= 0.117** (equivalent to effective R0 ~= 8.5, matched across all three models so they're comparing the same epidemic regime)
- **Biennial ratio >= 3x** (on-year peak at least 3x the off-year peak, post burn-in)
- **Off-year floor** penalty to stop the optimiser exploiting near-extinction

We calibrated in order -- BWK first (200 trials), then CMP (200 trials), then ABM. For ABM we warm-started from the CMP best parameters and used a two-phase approach: 10-year search runs (~10s/trial) to explore the space, then a 20-year validation run for the best candidate to get stable statistics.

## What Converged and What Didn't

All three models converged tightly on the S/N target (within +/- 0.002), confirming we're genuinely comparing the same effective reproduction number. But the biennial ratios told a different story: BWK 3.6x, CMP 4.9x, ABM 7.1x.

That gap in the ABM isn't a calibration failure -- it's the model doing something the other two *can't*. With low importation, individual agents actually go extinct in off-years. The off-year trough drops to near-zero infectious individuals, then importation re-seeds the next epidemic. This **extinction-recolonisation** dynamic produces higher peak-to-trough ratios than a deterministic system can ever achieve, because the floor isn't "small but continuous infectious" -- it's genuinely zero. This is an emergent stochastic behaviour that's invisible in the compartmental or biweekly models.

## Why This Matters

This is the core value proposition of having all three model types: use the fast biweekly model for parameter sweeps, the compartmental model for deterministic outbreak timing, and the ABM when you care about stochastic fadeout, critical community size, or extinction-recolonisation dynamics. The calibration framework here gives you a principled way to set the same baseline across all three before you start asking the comparative questions.
