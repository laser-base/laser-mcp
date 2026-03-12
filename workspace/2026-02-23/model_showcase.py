#!/usr/bin/env /var/opt/idm/venv_measles_docs/bin/python3.11
"""
Model Showcase: When Each Model Shines
========================================
Three laser-measles models each have a unique home court.  This script designs
three experiments to demonstrate the scenarios where only *one* model is really
the right tool.

EXP 1 — ABM shines:           Stochastic interdemic extinction
  Only ABM can represent true extinction of measles between epidemic waves.
  The compartmental model never reaches I=0 because it tracks fractional counts.
  This reveals the Critical Community Size (CCS) — populations below ~200-500K
  experience genuine fadeout; above it measles burns endemically.

EXP 2 — COMPARTMENTAL shines: Outbreak timing precision (daily resolution)
  Daily SEIR resolution lets epidemiologists estimate R₀ from a growing
  outbreak in real time. Biweekly resolution gives only 3–4 data points in the
  first month — far too few to fit an exponential growth rate reliably.
  A 14-day uncertainty on "when will the epidemic peak?" can mean the difference
  between adequate surge preparation and being caught off-guard.

EXP 3 — BIWEEKLY shines:     Large-scale parameter space exploration
  The biweekly model is ~20-50× faster per scenario than the compartmental
  model.  This enables full sweeps of R₀ × vaccination space (49 scenarios)
  in the time compartmental can afford only a handful.  The resulting heatmap
  reveals the herd immunity threshold contour across the entire parameter space.
"""

import time
import warnings
warnings.filterwarnings("ignore")
import sys, io

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
from matplotlib.lines import Line2D
import numpy as np

from laser.measles.scenarios import synthetic
from laser.measles.components import create_component
from laser.measles.compartmental import (
    CompartmentalParams, Model as CmpModel, components as cmp,
)
from laser.measles.abm import (
    ABMParams, Model as ABMModel, components as abm,
)
from laser.measles.biweekly import (
    BiweeklyParams, Model as BwkModel, components as bwk,
)

# ── Shared parameters (same as convergence script — proven calibration) ───────
SEED        = 42
START_TIME  = "2000-01"
CBR         = 50.0        # crude birth rate /1k/yr  ─┐ drives biennial cycles
CDR         = 30.0        # crude death rate /1k/yr  ─┘
BETA_DAILY  = 1.0         # R₀ ≈ 8 for compartmental + ABM
BETA_BIWKLY = 0.70        # same endemic S/N for biweekly (empirically calibrated)
SEASONALITY = 0.3         # moderate seasonal forcing (school terms etc.)
R0_INIT     = 8.0         # used by InitializeEquilibriumStatesProcess

C  = {"abm": "#3A86D4", "cmp": "#E07B39", "bwk": "#2CA02C"}
LW = {"abm": 1.5,       "cmp": 2.0,       "bwk": 2.5}


def run_quiet(fn):
    """Run fn() with stdout suppressed (hides progress bars)."""
    old = sys.stdout
    sys.stdout = io.StringIO()
    try:
        result = fn()
    finally:
        sys.stdout = old
    return result


def extract_states(model):
    """Return (I, E, S) numpy arrays from the model's first StateTracker."""
    t = model.get_instance("StateTracker")[0]
    I = np.asarray(t.I, dtype=float)
    S = np.asarray(t.S, dtype=float)
    try:
        E = np.asarray(t.E, dtype=float)
    except AttributeError:
        E = np.zeros_like(I)
    return I, E, S


def biennial_ratio(I_series, ticks_per_year):
    """Annual-max biennial ratio: max(high year) / max(low year) over 2nd half."""
    half = len(I_series) // 2
    I_half = I_series[half:]
    n_full = len(I_half) // ticks_per_year
    if n_full < 4:
        return np.nan
    annual_max = [I_half[y*ticks_per_year:(y+1)*ticks_per_year].max()
                  for y in range(n_full)]
    # take every other year
    even = annual_max[0::2]
    odd  = annual_max[1::2]
    # Return ratio of mean-high to mean-low year
    high_mean = max(np.mean(even), np.mean(odd))
    low_mean  = min(np.mean(even), np.mean(odd))
    return high_mean / (low_mean + 1e-9)


# ══════════════════════════════════════════════════════════════════════════════
# EXPERIMENT 1  —  ABM shines: Stochastic Interdemic Extinction
# ══════════════════════════════════════════════════════════════════════════════
print("\n" + "="*70)
print("EXP 1 — ABM: Stochastic Interdemic Extinction (Critical Community Size)")
print("="*70)

EXP1_POPS   = [10_000, 50_000, 200_000]   # below / near / above CCS
EXP1_SEEDS  = 2
EXP1_YEARS  = 12
EXP1_BURNIN = 2    # discard first 2 years of transient

VD_ABM_1 = abm.VitalDynamicsParams(crude_birth_rate=CBR, crude_death_rate=CDR)
VD_CMP_1 = cmp.VitalDynamicsParams(crude_birth_rate=CBR, crude_death_rate=CDR)

abm_fo      = {N: [] for N in EXP1_POPS}   # fadeout rate across seeds
cmp_fo      = {N: [] for N in EXP1_POPS}   # should stay 0
abm_br      = {N: [] for N in EXP1_POPS}   # biennial ratio
cmp_br      = {N: [] for N in EXP1_POPS}
abm_traces  = {}   # representative I series {N: array}
cmp_traces  = {}

for N in EXP1_POPS:
    n_ticks  = EXP1_YEARS * 365
    burnin_t = EXP1_BURNIN * 365
    sc = synthetic.single_patch_scenario(population=N, mcv1_coverage=0.0)

    for s in range(EXP1_SEEDS):
        print(f"  N={N:>7,}  seed={s}", end="  ", flush=True)

        # ── ABM ───────────────────────────────────────────────────────────────
        def _run_abm():
            p = ABMParams(num_ticks=n_ticks, seed=s, start_time=START_TIME)
            m = ABMModel(sc, p, name=f"abm_{N}_{s}")
            m.components = [
                create_component(abm.VitalDynamicsProcess, params=VD_ABM_1),   # MUST be first
                create_component(abm.InitializeEquilibriumStatesProcess,
                                 params=abm.InitializeEquilibriumStatesParams(R0=R0_INIT)),
                abm.ImportationPressureProcess,
                create_component(abm.InfectionProcess,
                                 params=abm.InfectionParams(beta=BETA_DAILY, seasonality=SEASONALITY)),
                abm.StateTracker,
            ]
            m.run()
            return m

        t0 = time.time()
        m  = run_quiet(_run_abm)
        I_a, _, _ = extract_states(m)
        t_abm = time.time() - t0

        fo_a = np.mean(I_a[burnin_t:] == 0)
        br_a = biennial_ratio(I_a, 365)
        abm_fo[N].append(fo_a)
        abm_br[N].append(br_a)
        if s == 0:
            abm_traces[N] = I_a
        print(f"ABM fo={fo_a:.3f} br={br_a:.1f} ({t_abm:.0f}s)", end="  ", flush=True)

        # ── Compartmental ─────────────────────────────────────────────────────
        def _run_cmp():
            p = CompartmentalParams(num_ticks=n_ticks, seed=s, start_time=START_TIME, verbose=False)
            m = CmpModel(sc, p, name=f"cmp_{N}_{s}")
            m.components = [
                create_component(cmp.InitializeEquilibriumStatesProcess,
                                 params=cmp.InitializeEquilibriumStatesParams(R0=R0_INIT)),
                cmp.ImportationPressureProcess,
                create_component(cmp.InfectionProcess,
                                 params=cmp.InfectionParams(beta=BETA_DAILY, seasonality=SEASONALITY)),
                create_component(cmp.VitalDynamicsProcess, params=VD_CMP_1),
                cmp.StateTracker,
            ]
            m.run()
            return m

        t0 = time.time()
        m  = run_quiet(_run_cmp)
        I_c, _, _ = extract_states(m)
        t_cmp = time.time() - t0

        fo_c = np.mean(I_c[burnin_t:] == 0)
        br_c = biennial_ratio(I_c[burnin_t:], 365)
        cmp_fo[N].append(fo_c)
        cmp_br[N].append(br_c)
        if s == 0:
            cmp_traces[N] = I_c
        print(f"CMP fo={fo_c:.3f} br={br_c:.1f} ({t_cmp:.0f}s)")

print("\n  Experiment 1 complete.")


# ══════════════════════════════════════════════════════════════════════════════
# EXPERIMENT 2  —  COMPARTMENTAL shines: Outbreak Timing Precision
# ══════════════════════════════════════════════════════════════════════════════
print("\n" + "="*70)
print("EXP 2 — COMPARTMENTAL: Outbreak Timing Precision (daily vs 14-day)")
print("="*70)

# Setup: N=50K, almost fully susceptible (small pre-existing immunity),
#        infection seeded from default importation, R0≈5, run 90 days.
# R0≈5 → beta_daily = 0.625 (using D_infectious=8 days as embedded in the model)
# biweekly beta: scale from calibrated BETA_BIWKLY=0.70 at R0=8
N_OB       = 50_000
DAYS_OB    = 100
R0_OB      = 5.0
# beta scaling: ratio of target R0 to calibrated R0
BETA_OB_D  = BETA_DAILY  * (R0_OB / R0_INIT)     # ~0.625
BETA_OB_BW = BETA_BIWKLY * (R0_OB / R0_INIT)     # ~0.4375

sc_ob = synthetic.single_patch_scenario(population=N_OB, mcv1_coverage=0.0)
# Near-fully-susceptible start: InitEquil with R0=1.05 → only ~5% immune
R0_OB_INIT = 1.05

print(f"  N={N_OB:,}  R0≈{R0_OB}  {DAYS_OB}-day fresh outbreak")
print(f"  beta_daily={BETA_OB_D:.3f}  beta_biweekly={BETA_OB_BW:.3f}")

# ── Compartmental: 100 daily ticks ───────────────────────────────────────────
def _run_cmp_ob():
    p = CompartmentalParams(num_ticks=DAYS_OB, seed=SEED,
                            start_time="2010-01", verbose=False)
    m = CmpModel(sc_ob, p, name="cmp_outbreak")
    m.components = [
        create_component(cmp.InitializeEquilibriumStatesProcess,
                         params=cmp.InitializeEquilibriumStatesParams(R0=R0_OB_INIT)),
        cmp.ImportationPressureProcess,
        create_component(cmp.InfectionProcess,
                         params=cmp.InfectionParams(beta=BETA_OB_D)),
        cmp.StateTracker,
    ]
    m.run()
    return m

m = run_quiet(_run_cmp_ob)
cmp_I_ob, cmp_E_ob, _ = extract_states(m)
cmp_EpI_ob   = cmp_E_ob + cmp_I_ob
cmp_ob_days  = np.arange(DAYS_OB)

peak_day_cmp = int(np.argmax(cmp_EpI_ob))
peak_val_cmp = cmp_EpI_ob[peak_day_cmp]
print(f"  Compartmental: peak E+I = {peak_val_cmp:.0f} at day {peak_day_cmp} (exact)")

# ── Biweekly: same period in 14-day ticks ────────────────────────────────────
N_BW_OB = DAYS_OB // 14 + 1   # 8 ticks covers 112 days

def _run_bwk_ob():
    p = BiweeklyParams(num_ticks=N_BW_OB, seed=SEED,
                       start_time="2010-01", verbose=False)
    m = BwkModel(sc_ob, p, name="bwk_outbreak")
    m.components = [
        create_component(bwk.InitializeEquilibriumStatesProcess,
                         params=bwk.InitializeEquilibriumStatesParams(R0=R0_OB_INIT)),
        bwk.ImportationPressureProcess,
        create_component(bwk.InfectionProcess,
                         params=bwk.InfectionParams(beta=BETA_OB_BW)),
        bwk.StateTracker,
    ]
    m.run()
    return m

m = run_quiet(_run_bwk_ob)
bwk_I_ob, _, _ = extract_states(m)
bwk_ob_days = np.arange(N_BW_OB) * 14   # convert ticks to days

peak_tick_bwk = int(np.argmax(bwk_I_ob))
peak_day_lo   = peak_tick_bwk * 14
peak_day_hi   = peak_day_lo + 13
print(f"  Biweekly:      peak I   = {bwk_I_ob[peak_tick_bwk]:.0f}"
      f" somewhere in days {peak_day_lo}–{peak_day_hi} (±14-day window)")

# ── Fit early exponential growth rate ────────────────────────────────────────
# Compartmental: use days 5-40 where epidemic is growing
mask_cmp = (cmp_EpI_ob > 5) & (cmp_ob_days < 50)
if mask_cmp.sum() >= 5:
    fit_x = cmp_ob_days[mask_cmp].astype(float)
    fit_y = np.log(cmp_EpI_ob[mask_cmp])
    coeffs_cmp = np.polyfit(fit_x, fit_y, 1)
    r_cmp    = coeffs_cmp[0]   # per-day growth rate
    R0_est_cmp = np.exp(r_cmp * 8) + 1   # approximate; T_generation ~ 8 days
    n_pts_cmp = mask_cmp.sum()
else:
    r_cmp, R0_est_cmp, n_pts_cmp = np.nan, np.nan, 0

# Biweekly: use ticks 1-4 where epidemic is growing
mask_bwk = (bwk_I_ob > 5) & (np.arange(N_BW_OB) < 6)
if mask_bwk.sum() >= 2:
    fit_x = np.arange(N_BW_OB)[mask_bwk].astype(float) * 14
    fit_y = np.log(bwk_I_ob[mask_bwk])
    coeffs_bwk = np.polyfit(fit_x, fit_y, 1)
    r_bwk    = coeffs_bwk[0]
    R0_est_bwk = np.exp(r_bwk * 8) + 1
    n_pts_bwk = mask_bwk.sum()
else:
    r_bwk, R0_est_bwk, n_pts_bwk = np.nan, np.nan, 0

print(f"  Growth rate r: CMP={r_cmp:.4f}/day ({n_pts_cmp} pts)"
      f" → R₀≈{R0_est_cmp:.1f}")
print(f"  Growth rate r: BWK={r_bwk:.4f}/day ({n_pts_bwk} pts)"
      f" → R₀≈{R0_est_bwk:.1f}  (fewer data points = higher uncertainty)")

print("\n  Experiment 2 complete.")


# ══════════════════════════════════════════════════════════════════════════════
# EXPERIMENT 3  —  BIWEEKLY shines: Parameter Space at Scale
# ══════════════════════════════════════════════════════════════════════════════
print("\n" + "="*70)
print("EXP 3 — BIWEEKLY: Parameter Space Exploration at Scale")
print("="*70)

R0_VALS   = [4, 6, 8, 10, 12, 14, 16]            # 7 R0 values
MCV1_VALS = [0.0, 0.15, 0.30, 0.45, 0.60, 0.75, 0.90]  # 7 MCV1 values
NR, NM    = len(R0_VALS), len(MCV1_VALS)
N_3       = 100_000
YEARS_3   = 15
VD_BWK_3  = bwk.VitalDynamicsParams(crude_birth_rate=CBR, crude_death_rate=CDR)
VD_CMP_3  = cmp.VitalDynamicsParams(crude_birth_rate=CBR, crude_death_rate=CDR)

# ── BIWEEKLY: full 7×7 sweep ──────────────────────────────────────────────────
print(f"\n  Biweekly: sweeping {NR}×{NM}={NR*NM} scenarios  "
      f"({YEARS_3} years, N={N_3:,} each) ...", flush=True)

bwk_mean_I   = np.full((NR, NM), np.nan)
bwk_fo_frac  = np.full((NR, NM), np.nan)
t_bwk_start  = time.time()

for i, r0 in enumerate(R0_VALS):
    beta_bwk_i = BETA_BIWKLY * (r0 / R0_INIT)
    for j, mcv1 in enumerate(MCV1_VALS):
        sc = synthetic.single_patch_scenario(population=N_3, mcv1_coverage=mcv1)

        def _run_bwk_sweep():
            p = BiweeklyParams(num_ticks=YEARS_3 * 26, seed=SEED,
                               start_time=START_TIME, verbose=False)
            m = BwkModel(sc, p, name=f"bwk_r{r0}_m{mcv1:.2f}")
            m.components = [
                create_component(bwk.InitializeEquilibriumStatesProcess,
                                 params=bwk.InitializeEquilibriumStatesParams(R0=r0)),
                bwk.ImportationPressureProcess,
                create_component(bwk.InfectionProcess,
                                 params=bwk.InfectionParams(beta=beta_bwk_i,
                                                            seasonality=SEASONALITY)),
                create_component(bwk.VitalDynamicsProcess, params=VD_BWK_3),
                bwk.StateTracker,
            ]
            m.run()
            return m

        m = run_quiet(_run_bwk_sweep)
        I_bwk, _, _ = extract_states(m)
        half_b = (YEARS_3 * 26) // 2
        bwk_mean_I[i, j]  = I_bwk[half_b:].mean()
        bwk_fo_frac[i, j] = np.mean(I_bwk[half_b:] == 0)

bwk_total_s   = time.time() - t_bwk_start
bwk_per_scen  = bwk_total_s / (NR * NM)
print(f"  Biweekly done: {NR*NM} scenarios in {bwk_total_s:.1f}s "
      f"({bwk_per_scen:.3f}s each)")

# ── COMPARTMENTAL: 3×3 timing sample ─────────────────────────────────────────
R0_SUB   = [4, 8, 16]
MCV1_SUB = [0.0, 0.45, 0.90]
print(f"\n  Compartmental: {len(R0_SUB)*len(MCV1_SUB)}-scenario timing sample ...",
      flush=True)

t_cmp_start = time.time()
for r0 in R0_SUB:
    beta_cmp_i = BETA_DAILY * (r0 / R0_INIT)
    for mcv1 in MCV1_SUB:
        sc = synthetic.single_patch_scenario(population=N_3, mcv1_coverage=mcv1)

        def _run_cmp_sweep():
            p = CompartmentalParams(num_ticks=YEARS_3 * 365, seed=SEED,
                                    start_time=START_TIME, verbose=False)
            m = CmpModel(sc, p, name=f"cmp_r{r0}_m{mcv1:.2f}")
            m.components = [
                create_component(cmp.InitializeEquilibriumStatesProcess,
                                 params=cmp.InitializeEquilibriumStatesParams(R0=r0)),
                cmp.ImportationPressureProcess,
                create_component(cmp.InfectionProcess,
                                 params=cmp.InfectionParams(beta=beta_cmp_i,
                                                            seasonality=SEASONALITY)),
                create_component(cmp.VitalDynamicsProcess, params=VD_CMP_3),
                cmp.StateTracker,
            ]
            m.run()
            return m

        run_quiet(_run_cmp_sweep)

cmp_sample_s  = time.time() - t_cmp_start
cmp_per_scen  = cmp_sample_s / (len(R0_SUB) * len(MCV1_SUB))
cmp_projected = cmp_per_scen * (NR * NM)
speedup       = cmp_projected / bwk_total_s

print(f"  Compartmental done: 9 scenarios in {cmp_sample_s:.1f}s "
      f"({cmp_per_scen:.2f}s each)")
print(f"  Projected time for {NR*NM} compartmental: {cmp_projected:.0f}s")
print(f"  Biweekly speedup: {speedup:.0f}×")

print("\n  Experiment 3 complete.")


# ══════════════════════════════════════════════════════════════════════════════
# PLOTTING
# ══════════════════════════════════════════════════════════════════════════════
print("\nBuilding figure ...")

fig = plt.figure(figsize=(18, 18))
fig.suptitle(
    "When Each Model Shines: Scenarios Where One Model Is Uniquely the Right Tool\n"
    "(laser-measles: ABM · Compartmental · Biweekly)",
    fontsize=16, fontweight="bold", y=0.995,
)
gs = gridspec.GridSpec(3, 2, figure=fig, hspace=0.55, wspace=0.38,
                       left=0.09, right=0.96, top=0.97, bottom=0.05)

years_ax1 = np.arange(EXP1_YEARS * 365) / 365.0


# ── Panel 1A: Representative time series — small N (N=10K) ───────────────────
ax1a = fig.add_subplot(gs[0, 0])

N_demo = EXP1_POPS[0]    # 10 000
I_a = abm_traces[N_demo]
I_c = cmp_traces[N_demo]

ax1a.fill_between(years_ax1, I_a / N_demo,
                  alpha=0.20, color=C["abm"])
ax1a.plot(years_ax1, I_a / N_demo,
          lw=LW["abm"], alpha=0.90, color=C["abm"],
          label=f"ABM  (N={N_demo:,})")
ax1a.plot(years_ax1, I_c / N_demo,
          lw=LW["cmp"], alpha=0.85, color=C["cmp"], ls="--",
          label=f"Compartmental  (N={N_demo:,})")

# shade the fadeout periods where ABM I=0
in_fo = False
fo_start = 0
for tick in range(EXP1_BURNIN * 365, EXP1_YEARS * 365):
    if I_a[tick] == 0 and not in_fo:
        fo_start = tick / 365
        in_fo = True
    elif I_a[tick] > 0 and in_fo:
        ax1a.axvspan(fo_start, tick / 365, alpha=0.12, color=C["abm"],
                     label="_nolegend_")
        in_fo = False
if in_fo:
    ax1a.axvspan(fo_start, EXP1_YEARS, alpha=0.12, color=C["abm"])

ax1a.axvline(EXP1_BURNIN, color="gray", ls=":", lw=1.2)
ax1a.text(EXP1_BURNIN + 0.1, ax1a.get_ylim()[1] * 0.05 if ax1a.get_ylim()[1] > 0 else 0.001,
          "← burn-in", fontsize=8, color="gray")

abm_fo_mean  = np.mean(abm_fo[N_demo])
ax1a.set_title(
    f"ABM shines — True Stochastic Interdemic Extinction\n"
    f"N={N_demo:,}:  ABM fades out {abm_fo_mean*100:.0f}% of the time"
    f" (blue shading = I=0).  Compartmental never reaches zero.",
    fontsize=9,
)
ax1a.set_xlabel("Time (years)")
ax1a.set_ylabel("Infectious fraction  I / N")
ax1a.legend(fontsize=8, loc="upper right")
ax1a.set_xlim(0, EXP1_YEARS)
ax1a.set_ylim(bottom=0)


# ── Panel 1B: Fadeout rate vs. population size ────────────────────────────────
ax1b = fig.add_subplot(gs[0, 1])

mean_fo_abm = [np.mean(abm_fo[N]) for N in EXP1_POPS]
std_fo_abm  = [np.std(abm_fo[N])  for N in EXP1_POPS]
mean_fo_cmp = [np.mean(cmp_fo[N]) for N in EXP1_POPS]   # should all be ~0
mean_br_abm = [np.mean(abm_br[N]) for N in EXP1_POPS]
mean_br_cmp = [np.mean(cmp_br[N]) for N in EXP1_POPS]

x_pos  = np.arange(len(EXP1_POPS))
width  = 0.35
labels = [f"{N//1000}K" for N in EXP1_POPS]

bars_abm = ax1b.bar(x_pos - width/2, mean_fo_abm, width,
                    color=C["abm"], alpha=0.80, edgecolor="k", lw=0.8,
                    label="ABM fadeout rate")
bars_cmp = ax1b.bar(x_pos + width/2, mean_fo_cmp, width,
                    color=C["cmp"], alpha=0.80, edgecolor="k", lw=0.8,
                    label="Compartmental fadeout rate (much lower)")

# Annotate biennial ratio on top of ABM bars
for xi, br_val in zip(x_pos - width/2, mean_br_abm):
    ax1b.text(xi, mean_fo_abm[list(x_pos - width/2).index(xi)] + 0.02,
              f"BR={br_val:.0f}×", ha="center", va="bottom", fontsize=8,
              color=C["abm"], fontweight="bold")

for xi, br_val in zip(x_pos + width/2, mean_br_cmp):
    ax1b.text(xi + 0.01, 0.01, f"BR={br_val:.0f}×",
              ha="center", va="bottom", fontsize=8, color=C["cmp"])

ax1b.set_xticks(x_pos)
ax1b.set_xticklabels(labels)
ax1b.set_xlabel("Community size N")
ax1b.set_ylabel("Fraction of time  I = 0  (true fadeout)")
ax1b.set_ylim(0, 1.05)
ax1b.set_title(
    "Critical Community Size revealed by fadeout rate\n"
    "BR = biennial ratio  (high-year peak / low-year peak)",
    fontsize=9,
)
ax1b.legend(fontsize=8)
ax1b.axhline(0, color="black", lw=0.5)


# ── Panel 2A: Epidemic curves at native resolution ───────────────────────────
ax2a = fig.add_subplot(gs[1, 0])

# Compartmental: smooth daily curve
ax2a.plot(cmp_ob_days, cmp_EpI_ob,
          lw=LW["cmp"], color=C["cmp"], alpha=0.95,
          label=f"Compartmental  ({DAYS_OB} daily data pts)")

# Biweekly: step-function at 14-day resolution
# Extend each tick as a horizontal step
bwk_step_x = []
bwk_step_y = []
for ti, (d, v) in enumerate(zip(bwk_ob_days, bwk_I_ob)):
    bwk_step_x += [d, min(d + 14, DAYS_OB)]
    bwk_step_y += [v, v]
ax2a.plot(bwk_step_x, bwk_step_y,
          lw=LW["bwk"], color=C["bwk"], alpha=0.90, ls="--",
          label=f"Biweekly  ({N_BW_OB} data pts ≈ {N_BW_OB*14}-day window)")

# Mark exact peak (compartmental)
ax2a.axvline(peak_day_cmp, color=C["cmp"], ls=":", lw=1.5, alpha=0.7)
ax2a.annotate(f"CMP peak\nday {peak_day_cmp} ± 1 day",
              xy=(peak_day_cmp, peak_val_cmp),
              xytext=(peak_day_cmp - 25, peak_val_cmp * 0.85),
              fontsize=8, color=C["cmp"],
              arrowprops=dict(arrowstyle="->", color=C["cmp"], lw=1.2))

# Mark biweekly peak uncertainty window
ax2a.axvspan(peak_day_lo, peak_day_hi, alpha=0.15, color=C["bwk"],
             label=f"BWK peak window: days {peak_day_lo}–{peak_day_hi}")

ax2a.set_xlabel("Day since outbreak start")
ax2a.set_ylabel("Infectious  (E+I for CMP,  I for BWK)")
ax2a.set_title(
    "Compartmental shines — Precise Outbreak Timing\n"
    f"Peak identified to day {peak_day_cmp} ± 1 (CMP) vs. days {peak_day_lo}–{peak_day_hi} (BWK)",
    fontsize=9,
)
ax2a.legend(fontsize=8)
ax2a.set_xlim(0, DAYS_OB)
ax2a.set_ylim(bottom=0)


# ── Panel 2B: Log-scale early growth — data density ──────────────────────────
ax2b = fig.add_subplot(gs[1, 1])

# Compartmental log curve
cmp_log = np.where(cmp_EpI_ob > 1, np.log10(cmp_EpI_ob), np.nan)
valid_c = ~np.isnan(cmp_log)
ax2b.plot(cmp_ob_days[valid_c], cmp_log[valid_c],
          lw=LW["cmp"], color=C["cmp"], alpha=0.90,
          label=f"Compartmental: {valid_c[:50].sum()} pts in first 50 days")

# Fit line for compartmental
if n_pts_cmp >= 5 and not np.isnan(r_cmp):
    fit_x_plot = np.linspace(cmp_ob_days[mask_cmp].min(), cmp_ob_days[mask_cmp].max(), 50)
    # coeffs_cmp fit in ln-space; convert slope+intercept to log10 for overlay
    fit_y_plot = (coeffs_cmp[0] * fit_x_plot + coeffs_cmp[1]) / np.log(10)
    ax2b.plot(fit_x_plot, fit_y_plot,
              ls=":", lw=2.0, color=C["cmp"],
              label=f"CMP fit: r={r_cmp:.4f}/day → R₀≈{R0_est_cmp:.1f}")

# Biweekly scatter (only a handful of points)
bwk_log = np.where(bwk_I_ob > 1, np.log10(bwk_I_ob), np.nan)
valid_b = ~np.isnan(bwk_log)
ax2b.scatter(bwk_ob_days[valid_b], bwk_log[valid_b],
             s=120, zorder=6, color=C["bwk"], edgecolors="k", lw=1.0,
             label=f"Biweekly: only {valid_b[:6].sum()} pts in same window")

if n_pts_bwk >= 2 and not np.isnan(r_bwk):
    fit_bx = np.linspace(bwk_ob_days[mask_bwk].min(), bwk_ob_days[mask_bwk].max(), 30)
    # Convert ln-space fit to log10 for overlay
    fit_by = (coeffs_bwk[0] * fit_bx + coeffs_bwk[1]) / np.log(10)
    ax2b.plot(fit_bx, fit_by,
              ls=":", lw=2.0, color=C["bwk"],
              label=f"BWK fit: r={r_bwk:.4f}/day → R₀≈{R0_est_bwk:.1f}")

ax2b.set_xlabel("Day since outbreak start")
ax2b.set_ylabel("log₁₀(I)  — epidemic curve")
ax2b.set_title(
    "Estimating R₀ from early growth:  daily data vs 14-day blocks\n"
    f"CMP: {n_pts_cmp} pts for tight R₀ estimate · BWK: {n_pts_bwk} pts → wide uncertainty",
    fontsize=9,
)
ax2b.legend(fontsize=8)
ax2b.set_xlim(0, min(DAYS_OB, 80))
ax2b.set_ylim(bottom=0)

# Add a callout box
ax2b.text(0.97, 0.05,
          f"More data points = tighter\nconfidence on R₀ and\n"
          f"surge timing prediction",
          transform=ax2b.transAxes, ha="right", va="bottom",
          fontsize=8, style="italic",
          bbox=dict(boxstyle="round,pad=0.3", fc="lightyellow", ec="gray"))


# ── Panel 3A: Heatmap — endemic prevalence in R₀ × MCV1 space ───────────────
ax3a = fig.add_subplot(gs[2, 0])

bwk_prev_frac = bwk_mean_I / N_3
im = ax3a.imshow(bwk_prev_frac, origin="lower", aspect="auto",
                 cmap="YlOrRd",
                 extent=[-0.5, NM - 0.5, -0.5, NR - 0.5])
cbar = plt.colorbar(im, ax=ax3a, fraction=0.046, pad=0.04)
cbar.set_label("Mean endemic  I / N  (yrs 8–15)", fontsize=8)

ax3a.set_xticks(range(NM))
ax3a.set_xticklabels([f"{int(m*100)}%" for m in MCV1_VALS], fontsize=8)
ax3a.set_yticks(range(NR))
ax3a.set_yticklabels([f"R₀={r}" for r in R0_VALS], fontsize=8)
ax3a.set_xlabel("MCV1 routine coverage")
ax3a.set_ylabel("Basic reproduction number  R₀")

# Draw herd immunity threshold line: mcv1_crit = 1 - 1/R0
# In image coordinates: x = index into MCV1_VALS
for r0_idx, r0 in enumerate(R0_VALS):
    hit_mcv1 = 1.0 - 1.0 / r0
    if MCV1_VALS[0] <= hit_mcv1 <= MCV1_VALS[-1]:
        # Interpolate to index
        hit_idx = (hit_mcv1 - MCV1_VALS[0]) / (MCV1_VALS[-1] - MCV1_VALS[0]) * (NM - 1)
        ax3a.plot(hit_idx, r0_idx, "w^", ms=8, zorder=5)

# Draw the HIT contour as a line
hi_x, hi_y = [], []
for r0_idx, r0 in enumerate(R0_VALS):
    hit_mcv1 = 1.0 - 1.0 / r0
    if MCV1_VALS[0] <= hit_mcv1 <= MCV1_VALS[-1]:
        hit_idx = (hit_mcv1 - MCV1_VALS[0]) / (MCV1_VALS[-1] - MCV1_VALS[0]) * (NM - 1)
        hi_x.append(hit_idx)
        hi_y.append(r0_idx)
if hi_x:
    ax3a.plot(hi_x, hi_y, "w--", lw=2.5,
              label="Herd immunity threshold  (mcv1 = 1 − 1/R₀)")
    ax3a.legend(fontsize=8, loc="lower right",
                facecolor="white", framealpha=0.8)

ax3a.set_title(
    f"Biweekly shines — Full Parameter Space in {bwk_total_s:.0f}s\n"
    f"{NR}×{NM}={NR*NM} scenarios · herd immunity threshold (▲) visible",
    fontsize=9,
)


# ── Panel 3B: Speed comparison ───────────────────────────────────────────────
ax3b = fig.add_subplot(gs[2, 1])

time_labels = [f"Biweekly\n({NR*NM} scenarios\nactual)",
               f"Compartmental\n({NR*NM} scenarios\nprojected)"]
time_vals   = [bwk_total_s, cmp_projected]
bar_colors  = [C["bwk"], C["cmp"]]

bars = ax3b.bar(time_labels, time_vals, color=bar_colors,
                alpha=0.82, edgecolor="k", lw=1.2, width=0.55)
for bar, tv in zip(bars, time_vals):
    ax3b.text(bar.get_x() + bar.get_width() / 2,
              bar.get_height() + max(time_vals) * 0.02,
              f"{tv:.0f}s", ha="center", va="bottom",
              fontsize=13, fontweight="bold")

ax3b.set_ylabel(f"Total runtime for {NR*NM} scenarios (seconds)")
ax3b.set_title(
    f"Speed: Biweekly is ~{speedup:.0f}× faster per scenario\n"
    f"Enables full parameter sweeps that are prohibitive with daily models",
    fontsize=9,
)
ax3b.set_ylim(0, max(time_vals) * 1.30)

# Add annotation explaining the speedup
ax3b.text(0.97, 0.60,
          f"Speedup source:\n"
          f"• Biweekly: {YEARS_3*26} ticks ({YEARS_3} yrs)\n"
          f"• Compartmental: {YEARS_3*365} ticks\n"
          f"  = {365//26:.0f}× more ticks per year\n"
          f"• Each tick also faster\n"
          f"  (SIR vs SEIR, Polars)\n\n"
          f"Biweekly: best tool for\n"
          f"sensitivity analysis,\n"
          f"Monte Carlo, and\n"
          f"policy optimization",
          transform=ax3b.transAxes, ha="right", va="center",
          fontsize=8, style="italic",
          bbox=dict(boxstyle="round,pad=0.4", fc="lightyellow", ec="gray"))


# ── Section labels ────────────────────────────────────────────────────────────
label_y_positions = [0.967, 0.645, 0.324]
section_labels    = ["EXP 1 — ABM SHINES",
                     "EXP 2 — COMPARTMENTAL SHINES",
                     "EXP 3 — BIWEEKLY SHINES"]
label_colors      = [C["abm"], C["cmp"], C["bwk"]]

for y, lbl, col in zip(label_y_positions, section_labels, label_colors):
    fig.text(0.01, y, lbl, fontsize=11, fontweight="bold", color=col,
             va="top", transform=fig.transFigure)

OUT_PNG = "model_showcase.png"
plt.savefig(OUT_PNG, dpi=150, bbox_inches="tight")
print(f"\nSaved: {OUT_PNG}")
print("\nDone!")
