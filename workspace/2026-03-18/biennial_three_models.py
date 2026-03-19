"""
Biennial measles: three-model comparison (calibrated)
======================================================
Uses calibrated (beta, importation_rate) from calibrated_params.json.
All three models hit mean S/N ≈ 0.117 (eff R0 ≈ 8.5) and biennial ratio >= 3x.
"""

import json
import numpy as np
import polars as pl
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# ---------------------------------------------------------------------------
# Load calibrated parameters
# ---------------------------------------------------------------------------
PARAMS_FILE = "/home/jbloedow/LASER/laser-mcp/workspace/2026-03-18/calibrated_params.json"
with open(PARAMS_FILE) as f:
    cal = json.load(f)

BETA_BWK       = cal["BWK"]["beta"]
IMP_BWK        = cal["BWK"]["importation_rate"]
VAL_BR_BWK     = cal["BWK"]["validation_mean_br"]
BETA_CMP       = cal["CMP"]["beta"]
IMP_CMP        = cal["CMP"]["importation_rate"]
VAL_BR_CMP     = cal["CMP"]["validation_mean_br"]
BETA_ABM       = cal["ABM"]["beta"]
IMP_ABM        = cal["ABM"]["importation_rate"]
VAL_BR_ABM     = cal["ABM"]["validation_mean_br"]

# ---------------------------------------------------------------------------
# Shared parameters
# ---------------------------------------------------------------------------
N           = 500_000
R0_INIT     = 15.0
SEASONALITY = 0.3
CBR         = 33.0
CDR         = 15.0
MCV1        = 0.0
YEARS       = 20
SEED        = 42

N_TICKS_DAILY  = YEARS * 365
N_TICKS_BIWKLY = YEARS * 26

scenario = pl.DataFrame({
    "id":   ["patch_0"],
    "lat":  [0.0],
    "lon":  [0.0],
    "pop":  [N],
    "mcv1": [MCV1],
    "cbr":  [CBR],
    "cdr":  [CDR],
})

print(f"Calibrated parameters loaded:")
print(f"  BWK  beta={BETA_BWK:.4f}  importation={IMP_BWK:.4f}/1k/yr")
print(f"  CMP  beta={BETA_CMP:.4f}  importation={IMP_CMP:.4f}/1k/yr")
print(f"  ABM  beta={BETA_ABM:.4f}  importation={IMP_ABM:.4f}/1k/yr")
print()

# ===========================================================================
# 1. COMPARTMENTAL MODEL
# ===========================================================================
print("=" * 60)
print("Running Compartmental model ...")

from laser.measles.compartmental import Model as CmpModel, CompartmentalParams
from laser.measles.compartmental import components as cmp_c
from laser.measles.components import create_component

cmp_params = CompartmentalParams(num_ticks=N_TICKS_DAILY, seed=SEED)
cmp_model  = CmpModel(scenario, cmp_params, name="cmp_biennial")

cmp_model.components = [
    create_component(cmp_c.InitializeEquilibriumStatesProcess,
                     cmp_c.InitializeEquilibriumStatesParams(R0=R0_INIT)),
    create_component(cmp_c.ImportationPressureProcess,
                     cmp_c.ImportationPressureParams(crude_importation_rate=IMP_CMP)),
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
S_cmp       = cmp_results["S"].to_numpy()
t_cmp       = np.arange(len(I_cmp)) / 365.0

print(f"  CMP: {len(I_cmp)} ticks, peak I = {I_cmp.max():,}, mean S/N = {S_cmp[730:].mean()/N:.4f}")

# ===========================================================================
# 2. BIWEEKLY MODEL
# ===========================================================================
print("Running Biweekly model ...")

from laser.measles.biweekly import Model as BwkModel, BiweeklyParams
from laser.measles.biweekly import components as bwk_c

bwk_params = BiweeklyParams(num_ticks=N_TICKS_BIWKLY, seed=SEED)
bwk_model  = BwkModel(scenario, bwk_params, name="bwk_biennial")

bwk_model.components = [
    create_component(bwk_c.InitializeEquilibriumStatesProcess,
                     bwk_c.InitializeEquilibriumStatesParams(R0=R0_INIT)),
    create_component(bwk_c.ImportationPressureProcess,
                     bwk_c.ImportationPressureParams(crude_importation_rate=IMP_BWK)),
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
S_bwk       = bwk_results["S"].to_numpy()
t_bwk       = np.arange(len(I_bwk)) / 26.0

print(f"  BWK: {len(I_bwk)} ticks, peak I = {I_bwk.max():,}, mean S/N = {S_bwk[52:].mean()/N:.4f}")

# ===========================================================================
# 3. ABM
# ===========================================================================
print("Running ABM ...")

from laser.measles.abm import ABMModel, ABMParams
from laser.measles.abm import components as abm_c

abm_params = ABMParams(num_ticks=N_TICKS_DAILY, seed=SEED)
abm_model  = ABMModel(scenario, abm_params)

abm_model.components = [
    create_component(abm_c.VitalDynamicsProcess,
                     abm_c.VitalDynamicsParams(crude_birth_rate=CBR,
                                               crude_death_rate=CDR)),
    abm_c.InitializeEquilibriumStatesProcess,
    create_component(abm_c.ImportationPressureProcess,
                     abm_c.ImportationPressureParams(crude_importation_rate=IMP_ABM)),
    create_component(abm_c.InfectionProcess,
                     abm_c.InfectionParams(beta=BETA_ABM, seasonality=SEASONALITY)),
    abm_c.StateTracker,
]

abm_model.run()

abm_tracker = abm_model.get_instance("StateTracker")[0]
I_abm       = np.array(abm_tracker.I, dtype=float)
t_abm       = np.arange(len(I_abm)) / 365.0

print(f"  ABM: {len(I_abm)} ticks, peak I = {I_abm.max():,}")

# ===========================================================================
# Summary statistics
# ===========================================================================
def annual_peaks(I, ticks_per_year):
    n_years = len(I) // ticks_per_year
    return np.array([I[y*ticks_per_year:(y+1)*ticks_per_year].max() for y in range(n_years)])

def biennial_ratio(peaks, burn_in_years=2, cap=50):
    """Ratio of alternating-year peaks, capped to avoid blow-up from near-zero troughs."""
    p = peaks[burn_in_years:]
    if len(p) < 4:
        return float("nan")
    odd  = p[1::2]
    even = p[0::2]
    n    = min(len(odd), len(even))
    ratios = np.maximum(odd[:n], even[:n]) / (np.minimum(odd[:n], even[:n]) + 1e-9)
    return min(float(ratios.mean()), cap)

peaks_cmp = annual_peaks(I_cmp, 365)
peaks_bwk = annual_peaks(I_bwk, 26)
peaks_abm = annual_peaks(I_abm, 365)

br_cmp = biennial_ratio(peaks_cmp)
br_bwk = biennial_ratio(peaks_bwk)
br_abm = biennial_ratio(peaks_abm)

print("\n--- Summary ---")
print(f"  Mean I:          CMP={I_cmp.mean():.0f}   BWK={I_bwk.mean():.0f}   ABM={I_abm.mean():.0f}")
print(f"  Biennial ratio:  CMP={br_cmp:.2f}   BWK={br_bwk:.2f}   ABM={br_abm:.2f}")

# ===========================================================================
# Plot — skip first 2 years (burn-in)
# ===========================================================================
BURN = 2  # years to trim from left of plot

fig, axes = plt.subplots(3, 1, figsize=(14, 10), sharex=False)
fig.suptitle(
    f"Biennial measles — calibrated three-model comparison\n"
    f"N={N:,}, R0_eff≈8.5, seasonality={SEASONALITY}, CBR={CBR:.0f}, CDR={CDR:.0f} /1k/yr",
    fontsize=12,
)

for ax, t, I, label, color, br_val, beta, imp in [
    (axes[0], t_cmp, I_cmp,
     "Compartmental (CMP)", "steelblue",   VAL_BR_CMP, BETA_CMP, IMP_CMP),
    (axes[1], t_bwk, I_bwk,
     "Biweekly (BWK)",      "darkorange",  VAL_BR_BWK, BETA_BWK, IMP_BWK),
    (axes[2], t_abm, I_abm,
     "Agent-Based (ABM)",   "forestgreen", VAL_BR_ABM, BETA_ABM, IMP_ABM),
]:
    mask = t >= BURN
    ax.plot(t[mask], I[mask], color=color, linewidth=0.9, alpha=0.9)
    ax.set_ylabel("Infectious")
    ax.set_title(
        f"{label}   "
        f"beta={beta:.3f}, importation={imp:.3f}/1k/yr   "
        f"biennial ratio = {br_val:.1f}x  (mean across 5 seeds)",
        fontsize=10,
    )
    ax.set_xlim(BURN, YEARS)
    ax.grid(True, alpha=0.3)

axes[-1].set_xlabel("Time (years)")
plt.tight_layout()

outfile = "/home/jbloedow/LASER/laser-mcp/workspace/2026-03-18/biennial_three_models.png"
plt.savefig(outfile, dpi=150)
print(f"\nPlot saved to {outfile}")
