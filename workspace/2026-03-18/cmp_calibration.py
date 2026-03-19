"""
CMP (Compartmental) model calibration using Optuna
====================================================
Goal: find (beta, crude_importation_rate) that produce clear biennial measles
cycles in the Compartmental (daily-timestep SEIR) model, matching the same
targets as BWK calibration.

Calibration targets  (identical to BWK)
-----------------------------------------
  mean_S_N          : 0.117
  biennial_ratio    : ≥ 3.0  (capped at 8.0 to exclude near-extinction)
  off_year_min peak : ≥ 50 infectious

BWK reference result
---------------------
  beta=0.6171, importation=0.1044/1k/yr → S/N=0.117, BR=3.57

Notes on CMP vs BWK
--------------------
  - CMP is SEIR (has exposed compartment); BWK is SIR.
    Total N = S + E + I + R.
  - CMP runs at 365 ticks/yr (vs 26 for BWK), so each trial takes ~2s.
    200 trials ≈ 7 minutes.
  - Importation search space centred near BWK best (0.104/1k/yr).
"""

import json
import numpy as np
import polars as pl
import optuna
import optuna.logging
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from laser.measles.compartmental import Model as CmpModel, CompartmentalParams
from laser.measles.compartmental import components as cmp_c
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
N_TICKS     = YEARS * 365   # 7 300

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
# Calibration targets  (match BWK)
# ---------------------------------------------------------------------------
TARGET_S_N  = 0.067
TARGET_BR   = 6.0    # demand clear biennial signal
MAX_BR      = 20.0   # raised so optimizer can reach 6× without capping
MIN_OFF_YR  = 5      # near-zero off-years are fine (and desirable)
W_S         = 500.0
W_BR        = 5.0    # stronger penalty for being below TARGET_BR
W_FLOOR     = 5.0

# Epidemic frequency: biennial pattern should produce ~1 major epidemic per 2 yrs.
# In 17 post-burn years expect 7-10 epidemics. Penalise outside this window.
EPIDEMIC_THRESHOLD = N * 0.001  # annual peak > 0.1% prevalence = "epidemic year"
EPIDEMIC_MIN = 7   # ~8-9 expected in 17 post-burn yrs at 2-yr period
EPIDEMIC_MAX = 11  # allow some flexibility
W_FREQ = 10.0      # heavy penalty for wrong cycle frequency

BURN_IN_YRS = 3

# ---------------------------------------------------------------------------
# Helper: run CMP and return (mean_S_N, biennial_ratio, off_year_min)
# ---------------------------------------------------------------------------
def run_cmp(beta: float, importation_rate: float, seed: int = SEED):
    params = CompartmentalParams(num_ticks=N_TICKS, seed=seed, verbose=False,
                                 show_progress=False)
    model = CmpModel(scenario, params, name="cmp_calib")

    imp_params = cmp_c.ImportationPressureParams(
        crude_importation_rate=importation_rate
    )
    inf_params = cmp_c.InfectionParams(beta=beta, seasonality=SEASONALITY)

    model.components = [
        create_component(cmp_c.InitializeEquilibriumStatesProcess,
                         cmp_c.InitializeEquilibriumStatesParams(R0=R0_INIT)),
        create_component(cmp_c.ImportationPressureProcess, imp_params),
        create_component(cmp_c.InfectionProcess, inf_params),
        cmp_c.VitalDynamicsProcess,
        cmp_c.StateTracker,
    ]
    model.run()

    tracker = model.get_instance("StateTracker")[0]
    piv = tracker.get_dataframe().pivot(index="tick", on="state", values="count")

    S = piv["S"].to_numpy()
    E = piv["E"].to_numpy()
    I = piv["I"].to_numpy()
    R = piv["R"].to_numpy()
    N_t = S + E + I + R

    skip = BURN_IN_YRS * 365
    mean_S_N = (S[skip:] / N_t[skip:]).mean()

    annual_peaks = [
        I[y * 365 : (y + 1) * 365].max()
        for y in range(BURN_IN_YRS, YEARS)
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

    epidemic_count = int(sum(1 for p in annual_peaks if p >= EPIDEMIC_THRESHOLD))

    return mean_S_N, biennial_ratio, off_year_min, epidemic_count


# ---------------------------------------------------------------------------
# Optuna objective
# ---------------------------------------------------------------------------
def objective(trial):
    beta             = trial.suggest_float("beta", 0.5, 2.5)
    importation_rate = trial.suggest_float("importation_rate", 0.01, 0.3, log=True)

    mean_S_N, biennial_ratio, off_year_min, epidemic_count = run_cmp(beta, importation_rate)

    freq_penalty = max(0.0, EPIDEMIC_MIN - epidemic_count) + max(0.0, epidemic_count - EPIDEMIC_MAX)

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
N_TRIALS = 300

optuna.logging.set_verbosity(optuna.logging.WARNING)
sampler = optuna.samplers.TPESampler(seed=SEED)
study = optuna.create_study(direction="minimize", sampler=sampler,
                            study_name="cmp_biennial_calib")

print(f"Running CMP calibration: {N_TRIALS} trials (~{N_TRIALS * 2 // 60} min) …")
study.optimize(objective, n_trials=N_TRIALS, show_progress_bar=True)

best = study.best_trial
print(f"\n{'='*60}")
print(f"Best trial #{best.number}:")
print(f"  beta             = {best.params['beta']:.4f}")
print(f"  importation_rate = {best.params['importation_rate']:.5f} /1k/yr")
print(f"  mean_S_N         = {best.user_attrs['mean_S_N']:.4f}  (target {TARGET_S_N})")
print(f"  biennial_ratio   = {best.user_attrs['biennial_ratio']:.3f}  (target ≥ {TARGET_BR})")
print(f"  off_year_min     = {best.user_attrs['off_year_min']}  (floor {MIN_OFF_YR})")
print(f"  loss             = {best.value:.6f}")

# ---------------------------------------------------------------------------
# Compare to BWK reference
# ---------------------------------------------------------------------------
with open("/home/jbloedow/LASER/laser-mcp/workspace/2026-03-18/calibrated_params.json") as f:
    all_params = json.load(f)
bwk = all_params["BWK"]
print(f"\nBWK reference:  beta={bwk['beta']:.4f}  importation={bwk['importation_rate']:.5f}")
print(f"CMP best:       beta={best.params['beta']:.4f}  importation={best.params['importation_rate']:.5f}")

# ---------------------------------------------------------------------------
# Validate best params across seeds
# ---------------------------------------------------------------------------
print(f"\nValidating best params across 5 seeds …")
val_results = []
for s in [42, 123, 777, 1234, 9999]:
    sn, br, oym, ec = run_cmp(best.params["beta"], best.params["importation_rate"], seed=s)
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

params_plot = CompartmentalParams(num_ticks=N_TICKS, seed=SEED, verbose=False,
                                   show_progress=False)
model_plot = CmpModel(scenario, params_plot, name="cmp_best")
model_plot.components = [
    create_component(cmp_c.InitializeEquilibriumStatesProcess,
                     cmp_c.InitializeEquilibriumStatesParams(R0=R0_INIT)),
    create_component(cmp_c.ImportationPressureProcess,
                     cmp_c.ImportationPressureParams(crude_importation_rate=imp_best)),
    create_component(cmp_c.InfectionProcess,
                     cmp_c.InfectionParams(beta=beta_best, seasonality=SEASONALITY)),
    cmp_c.VitalDynamicsProcess,
    cmp_c.StateTracker,
]
model_plot.run()

piv_best = model_plot.get_instance("StateTracker")[0].get_dataframe() \
               .pivot(index="tick", on="state", values="count")
I_best = piv_best["I"].to_numpy()
t_best = np.arange(len(I_best)) / 365.0

annual_peaks_best = [I_best[y*365:(y+1)*365].max() for y in range(YEARS)]
peak_years = np.arange(YEARS) + 0.5

fig, axes = plt.subplots(2, 1, figsize=(14, 8))
fig.suptitle(
    f"CMP calibration result\n"
    f"β={beta_best:.4f}, importation={imp_best:.4f}/1k/yr  |  "
    f"mean S/N={best.user_attrs['mean_S_N']:.3f}  biennial ratio={best.user_attrs['biennial_ratio']:.2f}×",
    fontsize=11,
)

axes[0].plot(t_best, I_best, color="steelblue", linewidth=0.8)
axes[0].set_ylabel("Infectious")
axes[0].set_xlabel("Time (years)")
axes[0].set_xlim(0, YEARS)
axes[0].grid(True, alpha=0.3)
axes[0].set_title("Infectious time series (daily ticks → years)")

axes[1].bar(peak_years, annual_peaks_best, width=0.7, color="steelblue", alpha=0.8)
axes[1].axvline(BURN_IN_YRS, color="gray", linestyle="--", linewidth=1, label="burn-in cutoff")
axes[1].set_ylabel("Annual peak I")
axes[1].set_xlabel("Year")
axes[1].set_title("Annual peak infectious counts")
axes[1].legend()
axes[1].grid(True, alpha=0.3, axis="y")

losses = [t.value for t in study.trials if t.value is not None]
ax_ins = axes[1].inset_axes([0.65, 0.55, 0.32, 0.40])
ax_ins.plot(np.minimum.accumulate(losses), color="steelblue", linewidth=1)
ax_ins.set_xlabel("Trial", fontsize=7)
ax_ins.set_ylabel("Best loss", fontsize=7)
ax_ins.set_title("Optuna convergence", fontsize=7)
ax_ins.tick_params(labelsize=6)

plt.tight_layout()
outfile = "/home/jbloedow/LASER/laser-mcp/workspace/2026-03-18/cmp_calibration.png"
plt.savefig(outfile, dpi=150)
print(f"\nPlot saved → {outfile}")

# ---------------------------------------------------------------------------
# Save best params
# ---------------------------------------------------------------------------
result = {
    "model": "CMP",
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
all_params["CMP"] = result
with open(params_file, "w") as f:
    json.dump(all_params, f, indent=2)
print(f"Params saved → {params_file}")
