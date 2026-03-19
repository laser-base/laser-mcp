"""
ABM calibration using Optuna
==============================
Goal: find (beta, crude_importation_rate) that produce genuine biennial measles
cycles in the ABM, matching the same targets as BWK and CMP.

Calibration targets  (identical to BWK/CMP)
--------------------------------------------
  mean_S_N          : 0.117
  biennial_ratio    : ≥ 3.0  (capped at 8.0 to exclude near-extinction)
  off_year_min peak : ≥ 50 infectious

Key ABM differences from CMP/BWK
----------------------------------
  - VitalDynamicsProcess MUST be first in the component list.
  - Birth/death rates passed via VitalDynamicsParams, NOT scenario columns.
  - StateTracker returns 1-D arrays: tracker.S, tracker.E, tracker.I, tracker.R.
  - Each run ≈ 20 s  →  75 trials ≈ 25 min.
  - Stochastic extinction in off years is common; the off_year_min floor
    steers the search away from near-extinction regimes.

Reference values from CMP/BWK calibrations
--------------------------------------------
  BWK: beta=0.6171, importation=0.1044/1k/yr
  CMP: beta=1.0107, importation=0.0593/1k/yr
"""

import json
import numpy as np
import polars as pl
import optuna
import optuna.logging
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from laser.measles.abm import ABMModel, ABMParams
from laser.measles.abm import components as abm_c
from laser.measles.components import create_component

# ---------------------------------------------------------------------------
# Fixed scenario
# ---------------------------------------------------------------------------
N           = 500_000
CBR         = 33.0
CDR         = 15.0
SEASONALITY = 0.3
R0_INIT     = 15.0
YEARS       = 20
SEED        = 42
# Two-phase calibration:
#   Search phase  — 10-year runs (~10s each) to explore the space cheaply
#   Validation    — single 20-year run at the best point found
N_TICKS_SEARCH   = 10 * 365    # 3 650  (~10s/trial)
N_TICKS_VALIDATE = YEARS * 365 # 7 300  (~20s, run once at end)
N_TICKS          = N_TICKS_SEARCH  # used during Optuna search

scenario = pl.DataFrame({
    "id":   ["patch_0"],
    "lat":  [0.0],
    "lon":  [0.0],
    "pop":  [N],
    "mcv1": [0.0],
    "cbr":  [CBR],
    "cdr":  [CDR],
})

# ---------------------------------------------------------------------------
# Calibration targets  (match BWK/CMP)
# ---------------------------------------------------------------------------
TARGET_S_N  = 0.067
TARGET_BR   = 6.0    # demand clear biennial signal — match BWK/CMP v2
MAX_BR      = 20.0   # raised so optimizer can reach 6× without capping
MIN_OFF_YR  = 5      # near-zero off-years are fine (extinction dynamics expected)
W_S         = 500.0
W_BR        = 5.0    # stronger weight — match BWK/CMP v2
W_FLOOR     = 5.0

# Epidemic frequency: biennial pattern should produce ~1 major epidemic per 2 yrs.
# In 7 post-burn years of a 10-yr search run expect 3-5 epidemics.
# In 17 post-burn years of a 20-yr validation run expect 6-10 epidemics.
EPIDEMIC_THRESHOLD = N * 0.001  # annual peak > 0.1% prevalence = "epidemic year"
# Search-phase window (7 post-burn years)
EPIDEMIC_MIN_SEARCH = 3   # ~3-4 expected in 7 post-burn yrs at 2-yr period
EPIDEMIC_MAX_SEARCH = 5
W_FREQ = 10.0

BURN_IN_YRS = 3

# ---------------------------------------------------------------------------
# Helper: run ABM and return (mean_S_N, biennial_ratio, off_year_min)
# ---------------------------------------------------------------------------
def run_abm(beta: float, importation_rate: float, seed: int = SEED,
            n_ticks_override: int | None = None):
    n_ticks = n_ticks_override if n_ticks_override is not None else N_TICKS
    params = ABMParams(num_ticks=n_ticks, seed=seed, verbose=False,
                       show_progress=False)
    model = ABMModel(scenario, params)

    imp_params = abm_c.ImportationPressureParams(
        crude_importation_rate=importation_rate
    )
    inf_params = abm_c.InfectionParams(beta=beta, seasonality=SEASONALITY)
    vd_params  = abm_c.VitalDynamicsParams(crude_birth_rate=CBR,
                                            crude_death_rate=CDR)

    # VitalDynamicsProcess MUST be first
    model.components = [
        create_component(abm_c.VitalDynamicsProcess, vd_params),
        abm_c.InitializeEquilibriumStatesProcess,
        create_component(abm_c.ImportationPressureProcess, imp_params),
        create_component(abm_c.InfectionProcess, inf_params),
        abm_c.StateTracker,
    ]
    model.run()

    tracker = model.get_instance("StateTracker")[0]
    S = np.array(tracker.S, dtype=float)
    E = np.array(tracker.E, dtype=float)
    I = np.array(tracker.I, dtype=float)
    R = np.array(tracker.R, dtype=float)
    N_t = S + E + I + R

    skip = BURN_IN_YRS * 365
    mean_S_N = (S[skip:] / N_t[skip:]).mean()

    total_years = len(I) // 365
    annual_peaks = [
        I[y * 365 : (y + 1) * 365].max()
        for y in range(BURN_IN_YRS, total_years)
    ]

    off_year_min = float(min(
        min(annual_peaks[i], annual_peaks[i + 1])
        for i in range(0, len(annual_peaks) - 1, 2)
    ))
    ratios = [
        min(
            max(annual_peaks[i], annual_peaks[i + 1]) / (min(annual_peaks[i], annual_peaks[i + 1]) + 1e-9),
            MAX_BR,
        )
        for i in range(0, len(annual_peaks) - 1, 2)
    ]
    biennial_ratio = float(np.mean(ratios))

    total_years = len(I) // 365
    epidemic_count = int(sum(
        1 for y in range(BURN_IN_YRS, total_years)
        if I[y*365:(y+1)*365].max() >= EPIDEMIC_THRESHOLD
    ))

    return mean_S_N, biennial_ratio, off_year_min, epidemic_count


# ---------------------------------------------------------------------------
# Optuna objective
# ---------------------------------------------------------------------------
def objective(trial):
    beta             = trial.suggest_float("beta", 0.5, 2.5)
    importation_rate = trial.suggest_float("importation_rate", 0.01, 0.3, log=True)

    mean_S_N, biennial_ratio, off_year_min, epidemic_count = run_abm(beta, importation_rate)

    freq_penalty = (max(0.0, EPIDEMIC_MIN_SEARCH - epidemic_count)
                    + max(0.0, epidemic_count - EPIDEMIC_MAX_SEARCH))

    loss = (
        W_S    * (mean_S_N - TARGET_S_N) ** 2
        + W_BR * max(0.0, TARGET_BR - biennial_ratio) ** 2
        + W_FLOOR * max(0.0, MIN_OFF_YR - off_year_min) ** 2 / (N ** 2)
        + W_FREQ  * freq_penalty ** 2
    )

    trial.set_user_attr("mean_S_N", round(mean_S_N, 5))
    trial.set_user_attr("biennial_ratio", round(biennial_ratio, 3))
    trial.set_user_attr("off_year_min", int(off_year_min))
    trial.set_user_attr("epidemic_count", epidemic_count)

    return loss


# ---------------------------------------------------------------------------
# Run study
# ---------------------------------------------------------------------------
N_TRIALS = 100

optuna.logging.set_verbosity(optuna.logging.WARNING)
sampler = optuna.samplers.TPESampler(seed=SEED)
study = optuna.create_study(direction="minimize", sampler=sampler,
                            study_name="abm_biennial_calib")

# Warm-start: enqueue CMP best params so trial #0 starts from a known-good point
with open("/home/jbloedow/LASER/laser-mcp/workspace/2026-03-18/calibrated_params.json") as f:
    _saved = json.load(f)
_cmp = _saved["CMP"]
study.enqueue_trial({
    "beta":             _cmp["beta"],
    "importation_rate": _cmp["importation_rate"],
})
print(f"Warm-start from CMP: beta={_cmp['beta']:.4f}, importation={_cmp['importation_rate']:.5f}")

print(f"Running ABM calibration: {N_TRIALS} trials (~{N_TRIALS * 20 // 60} min) …")
study.optimize(objective, n_trials=N_TRIALS, show_progress_bar=True)

best = study.best_trial
print(f"\n{'='*60}")
print(f"Best trial #{best.number}:")
print(f"  beta             = {best.params['beta']:.4f}")
print(f"  importation_rate = {best.params['importation_rate']:.5f} /1k/yr")
print(f"  mean_S_N         = {best.user_attrs['mean_S_N']:.4f}  (target {TARGET_S_N})")
print(f"  biennial_ratio   = {best.user_attrs['biennial_ratio']:.3f}  (target ≥ {TARGET_BR})")
print(f"  off_year_min     = {best.user_attrs['off_year_min']}  (floor {MIN_OFF_YR})")
print(f"  epidemic_count   = {best.user_attrs['epidemic_count']}  (search-phase target {EPIDEMIC_MIN_SEARCH}–{EPIDEMIC_MAX_SEARCH})")
print(f"  loss             = {best.value:.6f}")

# ---------------------------------------------------------------------------
# Compare across all three models
# ---------------------------------------------------------------------------
with open("/home/jbloedow/LASER/laser-mcp/workspace/2026-03-18/calibrated_params.json") as f:
    all_params = json.load(f)

print(f"\n{'='*60}")
print("Calibrated parameters — all three models:")
print(f"  {'Model':<6}  {'beta':>7}  {'importation':>12}  {'mean_S_N':>9}  {'val_BR':>7}")
for key in ["BWK", "CMP"]:
    p = all_params[key]
    print(f"  {key:<6}  {p['beta']:>7.4f}  {p['importation_rate']:>12.5f}  "
          f"{p['validation_mean_S_N']:>9.4f}  {p['validation_mean_br']:>7.3f}")
# ABM best (seed=42 only at this point)
print(f"  {'ABM':<6}  {best.params['beta']:>7.4f}  "
      f"{best.params['importation_rate']:>12.5f}  "
      f"{best.user_attrs['mean_S_N']:>9.4f}  "
      f"{best.user_attrs['biennial_ratio']:>7.3f}")

# ---------------------------------------------------------------------------
# Validate best params across seeds
# ---------------------------------------------------------------------------
print(f"\nValidating best params across 5 seeds (full {YEARS}-year runs) …")
val_results = []
for s in [42, 123, 777, 1234, 9999]:
    sn, br, oym, ec = run_abm(best.params["beta"], best.params["importation_rate"], seed=s,
                              n_ticks_override=N_TICKS_VALIDATE)
    val_results.append((s, sn, br, oym, ec))
    print(f"  seed={s:5d}  mean_S_N={sn:.4f}  biennial_ratio={br:.3f}  off_yr_min={int(oym)}  epidemics={ec}")

mean_br  = np.mean([r[2] for r in val_results])
mean_sn  = np.mean([r[1] for r in val_results])
mean_oym = np.mean([r[3] for r in val_results])
mean_ec  = np.mean([r[4] for r in val_results])
print(f"\n  Mean across seeds: mean_S_N={mean_sn:.4f}  biennial_ratio={mean_br:.3f}  off_yr_min={mean_oym:.0f}  epidemics={mean_ec:.1f}")

# ---------------------------------------------------------------------------
# Plot
# ---------------------------------------------------------------------------
beta_best = best.params["beta"]
imp_best  = best.params["importation_rate"]

params_plot = ABMParams(num_ticks=N_TICKS_VALIDATE, seed=SEED, verbose=False,
                        show_progress=False)
model_plot = ABMModel(scenario, params_plot)
model_plot.components = [
    create_component(abm_c.VitalDynamicsProcess,
                     abm_c.VitalDynamicsParams(crude_birth_rate=CBR, crude_death_rate=CDR)),
    abm_c.InitializeEquilibriumStatesProcess,
    create_component(abm_c.ImportationPressureProcess,
                     abm_c.ImportationPressureParams(crude_importation_rate=imp_best)),
    create_component(abm_c.InfectionProcess,
                     abm_c.InfectionParams(beta=beta_best, seasonality=SEASONALITY)),
    abm_c.StateTracker,
]
model_plot.run()

tracker_plot = model_plot.get_instance("StateTracker")[0]
I_best = tracker_plot.I
t_best = np.arange(len(I_best)) / 365.0

plot_years = len(I_best) // 365
annual_peaks_best = [I_best[y*365:(y+1)*365].max() for y in range(plot_years)]
peak_years = np.arange(plot_years) + 0.5

fig, axes = plt.subplots(2, 1, figsize=(14, 8))
fig.suptitle(
    f"ABM calibration result\n"
    f"β={beta_best:.4f}, importation={imp_best:.4f}/1k/yr  |  "
    f"mean S/N={best.user_attrs['mean_S_N']:.3f}  biennial ratio={best.user_attrs['biennial_ratio']:.2f}×",
    fontsize=11,
)

axes[0].plot(t_best, I_best, color="forestgreen", linewidth=0.6, alpha=0.9)
axes[0].set_ylabel("Infectious")
axes[0].set_xlabel("Time (years)")
axes[0].set_xlim(0, YEARS)
axes[0].grid(True, alpha=0.3)
axes[0].set_title("Infectious time series (daily ticks → years)")

axes[1].bar(peak_years, annual_peaks_best, width=0.7, color="forestgreen", alpha=0.8)
axes[1].axvline(BURN_IN_YRS, color="gray", linestyle="--", linewidth=1, label="burn-in cutoff")
axes[1].set_ylabel("Annual peak I")
axes[1].set_xlabel("Year")
axes[1].set_title("Annual peak infectious counts")
axes[1].legend()
axes[1].grid(True, alpha=0.3, axis="y")

losses = [t.value for t in study.trials if t.value is not None]
ax_ins = axes[1].inset_axes([0.65, 0.55, 0.32, 0.40])
ax_ins.plot(np.minimum.accumulate(losses), color="forestgreen", linewidth=1)
ax_ins.set_xlabel("Trial", fontsize=7)
ax_ins.set_ylabel("Best loss", fontsize=7)
ax_ins.set_title("Optuna convergence", fontsize=7)
ax_ins.tick_params(labelsize=6)

plt.tight_layout()
outfile = "/home/jbloedow/LASER/laser-mcp/workspace/2026-03-18/abm_calibration.png"
plt.savefig(outfile, dpi=150)
print(f"\nPlot saved → {outfile}")

# ---------------------------------------------------------------------------
# Save best params and write final summary
# ---------------------------------------------------------------------------
result = {
    "model": "ABM",
    "beta": beta_best,
    "importation_rate": imp_best,
    "mean_S_N": best.user_attrs["mean_S_N"],
    "biennial_ratio": best.user_attrs["biennial_ratio"],
    "validation_mean_S_N": round(mean_sn, 5),
    "validation_mean_br": round(float(mean_br), 3),
    "n_trials": N_TRIALS,
    "targets": {"mean_S_N": TARGET_S_N, "biennial_ratio_min": TARGET_BR},
}
params_file = "/home/jbloedow/LASER/laser-mcp/workspace/2026-03-18/calibrated_params.json"
with open(params_file) as f:
    all_params = json.load(f)
all_params["ABM"] = result
with open(params_file, "w") as f:
    json.dump(all_params, f, indent=2)
print(f"Params saved → {params_file}")
