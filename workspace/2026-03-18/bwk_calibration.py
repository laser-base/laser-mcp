"""
BWK (Biweekly) model calibration using Optuna
===============================================
Goal: find (beta, crude_importation_rate) that produce clear biennial measles
cycles in the Biweekly model.

Calibration targets
--------------------
  mean_S_N    : 0.117   (endemic susceptible fraction → effective R0 ≈ 8.5)
  biennial_ratio : ≥ 3.0 (alternating-year peak ratio; 3 = meaningful biennial signal)

Loss function
-------------
  loss = w_S * (mean_S_N - TARGET_S_N)^2
       + w_br * max(0, TARGET_BR - biennial_ratio)^2

  High weight on S/N to keep effective R0 stable across models.
  Biennial ratio term only penalises values BELOW the target (we want at least 3×).

Search space
------------
  beta               : [0.3, 1.5]
  importation_rate   : [0.005, 2.0]  (log-uniform — spans 3 orders of magnitude)

Fixed parameters (match pre-calibration baseline)
---------------------------------------------------
  N=500_000, CBR=50, CDR=30 /1k/yr, seasonality=0.3, R0_init=8.0
  Duration: 20 years (520 biweekly ticks)
  Seed: 42
"""

import numpy as np
import polars as pl
import optuna
import optuna.logging
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from laser.measles.biweekly import Model as BwkModel, BiweeklyParams
from laser.measles.biweekly import components as bwk_c
from laser.measles.components import create_component

# ---------------------------------------------------------------------------
# Fixed scenario
# ---------------------------------------------------------------------------
N          = 500_000
CBR        = 33.0
CDR        = 15.0
SEASONALITY = 0.3
R0_INIT    = 15.0
YEARS      = 20
SEED       = 42
N_TICKS    = YEARS * 26   # 520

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
# Calibration targets and weights
# ---------------------------------------------------------------------------
TARGET_S_N  = 0.067
TARGET_BR   = 6.0    # want at least this biennial ratio — demand clear cycling
MAX_BR      = 20.0   # raised so optimizer can reach 6× without capping
MIN_OFF_YR  = 5      # near-zero off-years are fine (and desirable)
W_S         = 500.0  # strong pull on S/N
W_BR        = 5.0    # stronger penalty for being below TARGET_BR
W_FLOOR     = 5.0    # penalty for off-year dropping below MIN_OFF_YR

# Epidemic frequency: biennial pattern should produce ~1 major epidemic per 2 yrs.
# In 17 post-burn years expect 7-10 epidemics. Penalise outside this window.
EPIDEMIC_THRESHOLD = N * 0.001  # annual peak > 0.1% prevalence = "epidemic year"
EPIDEMIC_MIN = 7   # ~8-9 expected in 17 post-burn yrs at 2-yr period
EPIDEMIC_MAX = 11  # allow some flexibility
W_FREQ = 10.0      # heavy penalty for wrong cycle frequency

BURN_IN_YRS = 3   # skip first 3 years when computing statistics

# ---------------------------------------------------------------------------
# Helper: run BWK and return (mean_S_N, biennial_ratio)
# ---------------------------------------------------------------------------
def run_bwk(beta: float, importation_rate: float, seed: int = SEED):
    params = BiweeklyParams(num_ticks=N_TICKS, seed=seed, verbose=False,
                            show_progress=False)
    model = BwkModel(scenario, params, name="bwk_calib")

    imp_params = bwk_c.ImportationPressureParams(
        crude_importation_rate=importation_rate
    )
    inf_params = bwk_c.InfectionParams(beta=beta, seasonality=SEASONALITY)

    model.components = [
        create_component(bwk_c.InitializeEquilibriumStatesProcess,
                         bwk_c.InitializeEquilibriumStatesParams(R0=R0_INIT)),
        create_component(bwk_c.ImportationPressureProcess, imp_params),
        create_component(bwk_c.InfectionProcess, inf_params),
        bwk_c.VitalDynamicsProcess,
        bwk_c.StateTracker,
    ]
    model.run()

    tracker = model.get_instance("StateTracker")[0]
    piv = tracker.get_dataframe().pivot(index="tick", on="state", values="count")

    I = piv["I"].to_numpy()
    S = piv["S"].to_numpy()
    R = piv["R"].to_numpy()
    N_t = S + I + R   # BWK is SIR (no E)

    skip = BURN_IN_YRS * 26

    mean_S_N = (S[skip:] / N_t[skip:]).mean()

    # Annual peaks (skip burn-in years)
    annual_peaks = [
        I[y * 26 : (y + 1) * 26].max()
        for y in range(BURN_IN_YRS, YEARS)
    ]
    # Biennial ratio: alternating pair ratio, capped at MAX_BR to exclude near-extinction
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

    mean_S_N, biennial_ratio, off_year_min, epidemic_count = run_bwk(beta, importation_rate)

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
                            study_name="bwk_biennial_calib")

print(f"Running BWK calibration: {N_TRIALS} trials …")
study.optimize(objective, n_trials=N_TRIALS, show_progress_bar=True)

best = study.best_trial
print(f"\n{'='*60}")
print(f"Best trial #{best.number}:")
print(f"  beta             = {best.params['beta']:.4f}")
print(f"  importation_rate = {best.params['importation_rate']:.5f} /1k/yr")
print(f"  mean_S_N         = {best.user_attrs['mean_S_N']:.4f}  (target {TARGET_S_N})")
print(f"  biennial_ratio   = {best.user_attrs['biennial_ratio']:.3f}  (target ≥ {TARGET_BR})")
print(f"  loss             = {best.value:.6f}")

# ---------------------------------------------------------------------------
# Validate best params with multiple seeds
# ---------------------------------------------------------------------------
print(f"\nValidating best params across 5 seeds …")
val_results = []
for s in [42, 123, 777, 1234, 9999]:
    sn, br, oym, ec = run_bwk(best.params["beta"], best.params["importation_rate"], seed=s)
    val_results.append((s, sn, br, oym, ec))
    print(f"  seed={s:5d}  mean_S_N={sn:.4f}  biennial_ratio={br:.3f}  off_yr_min={int(oym)}  epidemics={ec}")

mean_br  = np.mean([r[2] for r in val_results])
mean_sn  = np.mean([r[1] for r in val_results])
mean_oym = np.mean([r[3] for r in val_results])
mean_ec  = np.mean([r[4] for r in val_results])
print(f"\n  Mean across seeds: mean_S_N={mean_sn:.4f}  biennial_ratio={mean_br:.3f}  off_yr_min={mean_oym:.0f}  epidemics={mean_ec:.1f}")

# ---------------------------------------------------------------------------
# Plot: best-fit run + annual peaks
# ---------------------------------------------------------------------------
beta_best = best.params["beta"]
imp_best  = best.params["importation_rate"]

params_plot = BiweeklyParams(num_ticks=N_TICKS, seed=SEED, verbose=False,
                              show_progress=False)
model_plot = BwkModel(scenario, params_plot, name="bwk_best")
model_plot.components = [
    create_component(bwk_c.InitializeEquilibriumStatesProcess,
                     bwk_c.InitializeEquilibriumStatesParams(R0=R0_INIT)),
    create_component(bwk_c.ImportationPressureProcess,
                     bwk_c.ImportationPressureParams(crude_importation_rate=imp_best)),
    create_component(bwk_c.InfectionProcess,
                     bwk_c.InfectionParams(beta=beta_best, seasonality=SEASONALITY)),
    bwk_c.VitalDynamicsProcess,
    bwk_c.StateTracker,
]
model_plot.run()

piv_best = model_plot.get_instance("StateTracker")[0].get_dataframe() \
               .pivot(index="tick", on="state", values="count")
I_best = piv_best["I"].to_numpy()
t_best = np.arange(len(I_best)) / 26.0

annual_peaks_best = [I_best[y*26:(y+1)*26].max() for y in range(YEARS)]
peak_years = np.arange(YEARS) + 0.5

fig, axes = plt.subplots(2, 1, figsize=(14, 8))
fig.suptitle(
    f"BWK calibration result\n"
    f"β={beta_best:.4f}, importation={imp_best:.4f}/1k/yr  |  "
    f"mean S/N={best.user_attrs['mean_S_N']:.3f}  biennial ratio={best.user_attrs['biennial_ratio']:.2f}×",
    fontsize=11,
)

axes[0].plot(t_best, I_best, color="darkorange", linewidth=0.8)
axes[0].set_ylabel("Infectious")
axes[0].set_xlabel("Time (years)")
axes[0].set_xlim(0, YEARS)
axes[0].grid(True, alpha=0.3)
axes[0].set_title("Infectious time series (biweekly ticks → years)")

axes[1].bar(peak_years, annual_peaks_best, width=0.7, color="darkorange", alpha=0.8)
axes[1].axvline(BURN_IN_YRS, color="gray", linestyle="--", linewidth=1, label="burn-in cutoff")
axes[1].set_ylabel("Annual peak I")
axes[1].set_xlabel("Year")
axes[1].set_title("Annual peak infectious counts")
axes[1].legend()
axes[1].grid(True, alpha=0.3, axis="y")

# Optuna optimization history (inset)
losses = [t.value for t in study.trials if t.value is not None]
ax_ins = axes[1].inset_axes([0.65, 0.55, 0.32, 0.40])
ax_ins.plot(np.minimum.accumulate(losses), color="steelblue", linewidth=1)
ax_ins.set_xlabel("Trial", fontsize=7)
ax_ins.set_ylabel("Best loss", fontsize=7)
ax_ins.set_title("Optuna convergence", fontsize=7)
ax_ins.tick_params(labelsize=6)

plt.tight_layout()
outfile = "/home/jbloedow/LASER/laser-mcp/workspace/2026-03-18/bwk_calibration.png"
plt.savefig(outfile, dpi=150)
print(f"\nPlot saved → {outfile}")

# ---------------------------------------------------------------------------
# Save best params for use by CMP and ABM calibrations
# ---------------------------------------------------------------------------
import json
result = {
    "model": "BWK",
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
try:
    with open(params_file) as f:
        all_params = json.load(f)
except FileNotFoundError:
    all_params = {}
all_params["BWK"] = result
with open(params_file, "w") as f:
    json.dump(all_params, f, indent=2)
print(f"Params saved → {params_file}")
