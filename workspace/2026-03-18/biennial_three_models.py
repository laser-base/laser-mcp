"""
Biennial measles: three-model comparison
=========================================
Compartmental (CMP), Biweekly (BWK), and ABM all run with parameters tuned
to produce endemic biennial cycles.  Goal: bring their infectious time series
as close to each other as possible.

Parameters chosen to drive biennial cycles
-------------------------------------------
  N          = 500 000
  R0         ≈ 8  (InitializeEquilibriumStatesProcess sets S0 = N/R0)
  seasonality = 0.3
  cbr        = 50 / 1 000 / yr   (high birth rate → fast susceptible replenishment)
  cdr        = 30 / 1 000 / yr
  mcv1       = 0.0  (no routine vaccination — simplifies convergence)
  duration   = 20 years

Beta calibration
-----------------
  CMP  (daily ticks)    beta = 0.90  (calibrated to match endemic S/N ≈ 0.117)
  BWK  (14-day ticks)   beta = 0.55  (calibrated to match endemic S/N ≈ 0.119)
  ABM  (daily ticks)    beta = 1.00  (reference; S/N ≈ 0.117)

  Calibration method: ran each model at a trial beta for 10 years, measured mean
  S/N (excluding 2-yr burn-in), then scaled beta ∝ S/N_old / S/N_target to bring
  all three to the same effective R0 ≈ 8.5.

Status: pre-calibration baseline.  All three produce weakly biennial dynamics
  (ratio ≈ 1.3) with default importation (1/1k/yr).  Reducing importation to
  0.1/1k/yr raises BWK ratio to ~2.5 but at the cost of model/model divergence.
  Next step: formal calibration using laser-core calibration tools.
"""

import numpy as np
import polars as pl
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# ---------------------------------------------------------------------------
# Shared parameters
# ---------------------------------------------------------------------------
N          = 500_000
R0_INIT    = 8.0        # used by InitializeEquilibriumStatesProcess
SEASONALITY = 0.3
CBR        = 50.0       # crude birth rate  per 1 000 per year
CDR        = 30.0       # crude death rate  per 1 000 per year
MCV1       = 0.0
YEARS      = 20
SEED       = 42

# Time steps
N_TICKS_DAILY  = YEARS * 365          # 7300
N_TICKS_BIWKLY = YEARS * 26           #  520

# Beta values
# Calibrated so all three models produce the same endemic S/N ≈ 0.117 (eff R0 ≈ 8.5)
# Derived by measuring mean S/N at beta=1.0 (CMP/ABM) and beta=0.70 (BWK) then scaling.
BETA_CMP = 0.90
BETA_BWK = 0.55
BETA_ABM = 1.0

# ---------------------------------------------------------------------------
# Shared scenario DataFrame  (extra cbr/cdr columns consumed by VitalDynamics)
# ---------------------------------------------------------------------------
scenario = pl.DataFrame({
    "id":   ["patch_0"],
    "lat":  [0.0],
    "lon":  [0.0],
    "pop":  [N],
    "mcv1": [MCV1],
    "cbr":  [CBR],
    "cdr":  [CDR],
})

print(f"Scenario:\n{scenario}\n")

# ===========================================================================
# 1. COMPARTMENTAL MODEL
# ===========================================================================
print("=" * 60)
print("Running Compartmental model …")

from laser.measles.compartmental import Model as CmpModel, CompartmentalParams
from laser.measles.compartmental import components as cmp_c
from laser.measles.components import create_component

cmp_params = CompartmentalParams(num_ticks=N_TICKS_DAILY, seed=SEED)
cmp_model  = CmpModel(scenario, cmp_params, name="cmp_biennial")

cmp_model.components = [
    create_component(cmp_c.InitializeEquilibriumStatesProcess,
                     cmp_c.InitializeEquilibriumStatesParams(R0=R0_INIT)),
    cmp_c.ImportationPressureProcess,
    create_component(cmp_c.InfectionProcess,
                     cmp_c.InfectionParams(beta=BETA_CMP, seasonality=SEASONALITY)),
    cmp_c.VitalDynamicsProcess,
    cmp_c.StateTracker,
]

cmp_model.run()

cmp_tracker = cmp_model.get_instance("StateTracker")[0]
cmp_df      = cmp_tracker.get_dataframe()
cmp_results = cmp_df.pivot(index="tick", on="state", values="count")
I_cmp       = cmp_results["I"].to_numpy()
t_cmp       = np.arange(len(I_cmp)) / 365.0

print(f"  CMP: {len(I_cmp)} ticks, peak I = {I_cmp.max():,}")

# ===========================================================================
# 2. BIWEEKLY MODEL
# ===========================================================================
print("Running Biweekly model …")

from laser.measles.biweekly import Model as BwkModel, BiweeklyParams
from laser.measles.biweekly import components as bwk_c

bwk_params = BiweeklyParams(num_ticks=N_TICKS_BIWKLY, seed=SEED)
bwk_model  = BwkModel(scenario, bwk_params, name="bwk_biennial")

bwk_model.components = [
    create_component(bwk_c.InitializeEquilibriumStatesProcess,
                     bwk_c.InitializeEquilibriumStatesParams(R0=R0_INIT)),
    bwk_c.ImportationPressureProcess,
    create_component(bwk_c.InfectionProcess,
                     bwk_c.InfectionParams(beta=BETA_BWK, seasonality=SEASONALITY)),
    bwk_c.VitalDynamicsProcess,
    bwk_c.StateTracker,
]

bwk_model.run()

bwk_tracker = bwk_model.get_instance("StateTracker")[0]
bwk_df      = bwk_tracker.get_dataframe()
bwk_results = bwk_df.pivot(index="tick", on="state", values="count")
I_bwk       = bwk_results["I"].to_numpy()
t_bwk       = np.arange(len(I_bwk)) / 26.0

print(f"  BWK: {len(I_bwk)} ticks, peak I = {I_bwk.max():,}")

# ===========================================================================
# 3. ABM
# ===========================================================================
print("Running ABM …")

from laser.measles.abm import ABMModel, ABMParams
from laser.measles.abm import components as abm_c

abm_params = ABMParams(num_ticks=N_TICKS_DAILY, seed=SEED)
abm_model  = ABMModel(scenario, abm_params)

abm_model.components = [
    # VitalDynamicsProcess MUST be first in ABM
    create_component(abm_c.VitalDynamicsProcess,
                     abm_c.VitalDynamicsParams(crude_birth_rate=CBR,
                                               crude_death_rate=CDR)),
    abm_c.InitializeEquilibriumStatesProcess,
    abm_c.ImportationPressureProcess,
    create_component(abm_c.InfectionProcess,
                     abm_c.InfectionParams(beta=BETA_ABM, seasonality=SEASONALITY)),
    abm_c.StateTracker,
]

abm_model.run()

abm_tracker = abm_model.get_instance("StateTracker")[0]
I_abm       = abm_tracker.I
t_abm       = np.arange(len(I_abm)) / 365.0

print(f"  ABM: {len(I_abm)} ticks, peak I = {I_abm.max():,}")

# ===========================================================================
# Summary statistics
# ===========================================================================
def annual_peak(I, ticks_per_year):
    """Return the peak I value for each year."""
    n_years = len(I) // ticks_per_year
    peaks = []
    for y in range(n_years):
        chunk = I[y * ticks_per_year : (y + 1) * ticks_per_year]
        peaks.append(chunk.max())
    return np.array(peaks)

def biennial_ratio(peaks):
    """Ratio of alternate-year peaks (odd/even), averaged."""
    if len(peaks) < 4:
        return float("nan")
    # skip burn-in (first 2 years)
    p = peaks[2:]
    odd  = p[1::2]
    even = p[0::2]
    n    = min(len(odd), len(even))
    ratios = np.maximum(odd[:n], even[:n]) / (np.minimum(odd[:n], even[:n]) + 1e-9)
    return ratios.mean()

peaks_cmp = annual_peak(I_cmp, 365)
peaks_bwk = annual_peak(I_bwk, 26)
peaks_abm = annual_peak(I_abm, 365)

print("\n--- Summary ---")
print(f"  Mean I:   CMP={I_cmp.mean():.0f}  BWK={I_bwk.mean():.0f}  ABM={I_abm.mean():.0f}")
print(f"  Biennial ratio:  CMP={biennial_ratio(peaks_cmp):.2f}  "
      f"BWK={biennial_ratio(peaks_bwk):.2f}  ABM={biennial_ratio(peaks_abm):.2f}")

# ===========================================================================
# Plot
# ===========================================================================
fig, axes = plt.subplots(3, 1, figsize=(14, 10), sharex=False)
fig.suptitle(
    f"Biennial measles — three-model comparison\n"
    f"N={N:,}, R0={R0_INIT}, seasonality={SEASONALITY}, "
    f"CBR={CBR:.0f}, CDR={CDR:.0f} /1k/yr",
    fontsize=12,
)

for ax, t, I, label, color, br in [
    (axes[0], t_cmp, I_cmp, f"Compartmental  (β={BETA_CMP})",  "steelblue",  biennial_ratio(peaks_cmp)),
    (axes[1], t_bwk, I_bwk, f"Biweekly       (β={BETA_BWK})",  "darkorange", biennial_ratio(peaks_bwk)),
    (axes[2], t_abm, I_abm, f"ABM            (β={BETA_ABM})",  "forestgreen",biennial_ratio(peaks_abm)),
]:
    ax.plot(t, I, color=color, linewidth=0.8, alpha=0.9)
    ax.set_ylabel("Infectious")
    ax.set_title(f"{label}    biennial ratio = {br:.2f}    mean I = {I.mean():.0f}")
    ax.set_xlim(0, YEARS)
    ax.grid(True, alpha=0.3)

axes[-1].set_xlabel("Time (years)")
plt.tight_layout()

outfile = "/home/jbloedow/LASER/laser-mcp/workspace/2026-03-18/biennial_three_models.png"
plt.savefig(outfile, dpi=150)
print(f"\nPlot saved to {outfile}")
