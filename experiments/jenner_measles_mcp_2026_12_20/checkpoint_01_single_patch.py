#!/usr/bin/env python3.11
"""
Checkpoint 1: Single-patch compartmental SEIR with importation pressure
========================================================================
Demonstrates:
  - Endemic equilibrium initialization (pre-existing immunity)
  - Importation pressure driving ongoing transmission
  - Seasonality in transmission
  - Beautiful 4-panel epidemic curve

Run with:
  /var/opt/idm/venv_measles_docs/bin/python3.11 checkpoint_01_single_patch.py
"""

import sys
import numpy as np
import polars as pl
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
from matplotlib.patches import FancyArrowPatch

# ── laser-measles imports ────────────────────────────────────────────────────
from laser.measles.compartmental import CompartmentalParams, Model, components
from laser.measles.components import create_component
from laser.measles.scenarios import synthetic

# ── Simulation parameters ────────────────────────────────────────────────────
SEED       = 42
POP        = 500_000
YEARS      = 5
NUM_TICKS  = YEARS * 365
R0         = 15.0          # Measles R0 range 12–18
MCV1       = 0.80          # 80% routine immunization coverage
SEASONALITY = 0.20         # 20% seasonal forcing
IMPORT_RATE = 2.0          # Cases per 1k/year

print("=" * 60)
print("Checkpoint 1: Single-patch compartmental SEIR")
print(f"  Population  : {POP:,}")
print(f"  Duration    : {YEARS} years ({NUM_TICKS} ticks)")
print(f"  R0          : {R0}")
print(f"  MCV1        : {MCV1*100:.0f}%")
print(f"  Seasonality : {SEASONALITY*100:.0f}%")
print(f"  Import rate : {IMPORT_RATE} / 1k / yr")
print("=" * 60)

# ── Scenario ─────────────────────────────────────────────────────────────────
scenario = synthetic.single_patch_scenario(population=POP, mcv1_coverage=MCV1)

# ── Model params ──────────────────────────────────────────────────────────────
params = CompartmentalParams(
    num_ticks=NUM_TICKS,
    seed=SEED,
    start_time="2020-01",
)

# ── Assemble components ──────────────────────────────────────────────────────
model = Model(scenario, params, name="single_patch_seir")

init_params = components.InitializeEquilibriumStatesParams(R0=R0)
import_params = components.ImportationPressureParams(
    crude_importation_rate=IMPORT_RATE,
    importation_start=0,
    importation_end=NUM_TICKS,
)
infection_params = components.InfectionParams(
    beta=R0 / 8.0,   # beta ~ R0 / infectious_period
    seasonality=SEASONALITY,
    season_start=13, # peak transmission in late summer (week 13 ~ July)
)

model.components = [
    create_component(components.InitializeEquilibriumStatesProcess, params=init_params),
    create_component(components.ImportationPressureProcess, params=import_params),
    create_component(components.InfectionProcess, params=infection_params),
    components.VitalDynamicsProcess,
    components.StateTracker,
]

# ── Run ──────────────────────────────────────────────────────────────────────
print("\nRunning simulation...")
model.run()
print("Done.\n")

# ── Extract results ───────────────────────────────────────────────────────────
tracker = model.get_instance("StateTracker")[0]
df = tracker.get_dataframe()
# pivot to (tick, S, E, I, R)
wide = df.pivot(index="tick", on="state", values="count")
ticks = wide["tick"].to_numpy()
S = wide["S"].to_numpy()
E = wide["E"].to_numpy()
I = wide["I"].to_numpy()
R = wide["R"].to_numpy()
N = S + E + I + R

# Convert ticks → approximate date (days from Jan 2020)
years_x = ticks / 365 + 2020

# Compute incidence proxy: new infections ≈ daily ΔR + ΔI (discrete diff of R)
new_cases = np.diff(R + I, prepend=R[0] + I[0])
new_cases = np.clip(new_cases, 0, None)
weekly_cases = np.convolve(new_cases, np.ones(7), mode="same")

# Effective reproduction number proxy: R_eff ≈ R0 * S/N * (1 + seas*sin)
week = (ticks % 365) / 7.0
seas = 1 + SEASONALITY * np.sin(2 * np.pi * (week - 13 * 4) / 52)
R_eff = R0 * (S / N) * seas

print("Summary statistics:")
print(f"  Mean susceptible fraction : {(S/N).mean():.3f}")
print(f"  Mean infectious           : {I.mean():.0f}")
print(f"  Peak infectious           : {I.max():.0f} on day {I.argmax()}")
print(f"  Total recovered at end    : {R[-1]:,}")

# ── Beautiful 4-panel figure ──────────────────────────────────────────────────
PALETTE = {
    "S": "#4C72B0",
    "E": "#DD8452",
    "I": "#C44E52",
    "R": "#55A868",
    "Reff": "#9467BD",
    "cases": "#8C7EA0",
    "bg": "#F8F9FA",
    "grid": "#DDDDDD",
}

fig = plt.figure(figsize=(14, 10), facecolor=PALETTE["bg"])
fig.suptitle(
    "Checkpoint 1 — Single-patch Measles SEIR with Importation & Seasonality\n"
    f"Population: {POP:,} · R₀={R0} · MCV1={MCV1*100:.0f}% · Seasonality={SEASONALITY*100:.0f}%",
    fontsize=14, fontweight="bold", y=0.98,
)

gs = gridspec.GridSpec(2, 2, figure=fig, hspace=0.40, wspace=0.35)
ax_seir  = fig.add_subplot(gs[0, :])   # full top row: SEIR fractions
ax_inf   = fig.add_subplot(gs[1, 0])   # bottom-left: infectious count
ax_reff  = fig.add_subplot(gs[1, 1])   # bottom-right: R_effective

for ax in [ax_seir, ax_inf, ax_reff]:
    ax.set_facecolor(PALETTE["bg"])
    ax.grid(True, color=PALETTE["grid"], linewidth=0.7, alpha=0.8)
    ax.spines[["top", "right"]].set_visible(False)

# Panel 1: SEIR fractions
ax_seir.stackplot(
    years_x,
    S / N, E / N, I / N, R / N,
    labels=["Susceptible (S)", "Exposed (E)", "Infectious (I)", "Recovered (R)"],
    colors=[PALETTE["S"], PALETTE["E"], PALETTE["I"], PALETTE["R"]],
    alpha=0.80,
)
ax_seir.set_ylabel("Fraction of population", fontsize=11)
ax_seir.set_xlabel("Year", fontsize=11)
ax_seir.set_title("SEIR State Fractions Over Time", fontsize=12, fontweight="bold")
ax_seir.legend(loc="upper right", fontsize=9, framealpha=0.85)
ax_seir.set_xlim(years_x[0], years_x[-1])
ax_seir.set_ylim(0, 1)
# Theoretical susceptible fraction at equilibrium: S* = 1/R0
s_star = 1.0 / R0
ax_seir.axhline(s_star, color=PALETTE["S"], linestyle="--", linewidth=1.5, alpha=0.6,
                label=f"S* = 1/R₀ = {s_star:.3f}")
ax_seir.text(years_x[-1] - 0.1, s_star + 0.01, f"S*={s_star:.3f}",
             ha="right", color=PALETTE["S"], fontsize=9)

# Panel 2: Weekly infectious
ax_inf.fill_between(years_x, I, color=PALETTE["I"], alpha=0.55, linewidth=0)
ax_inf.plot(years_x, I, color=PALETTE["I"], linewidth=1.0)
ax_inf.set_ylabel("Infectious individuals", fontsize=10)
ax_inf.set_xlabel("Year", fontsize=10)
ax_inf.set_title("Infectious Count", fontsize=11, fontweight="bold")
ax_inf.set_xlim(years_x[0], years_x[-1])
# Mark peak
pk_i = I.argmax()
ax_inf.annotate(
    f"Peak: {I[pk_i]:,.0f}",
    xy=(years_x[pk_i], I[pk_i]),
    xytext=(years_x[pk_i] + 0.3, I[pk_i] * 0.90),
    fontsize=8,
    arrowprops=dict(arrowstyle="->", color="gray"),
)

# Panel 3: R_effective with threshold line
ax_reff.plot(years_x, R_eff, color=PALETTE["Reff"], linewidth=1.2, alpha=0.85)
ax_reff.axhline(1.0, color="crimson", linestyle="--", linewidth=1.5, alpha=0.8)
ax_reff.fill_between(years_x, R_eff, 1.0, where=(R_eff >= 1.0),
                     color=PALETTE["Reff"], alpha=0.20, label="Growth phase (Reff>1)")
ax_reff.fill_between(years_x, R_eff, 1.0, where=(R_eff < 1.0),
                     color=PALETTE["cases"], alpha=0.20, label="Decline phase (Reff<1)")
ax_reff.set_ylabel("Effective reproduction number", fontsize=10)
ax_reff.set_xlabel("Year", fontsize=10)
ax_reff.set_title("R_effective Over Time", fontsize=11, fontweight="bold")
ax_reff.set_xlim(years_x[0], years_x[-1])
ax_reff.legend(fontsize=8, framealpha=0.85)
ax_reff.text(years_x[-1] - 0.1, 1.05, "R=1 threshold", ha="right",
             color="crimson", fontsize=8)

out_path = "outputs/checkpoint_01_single_patch.png"
import os; os.makedirs("outputs", exist_ok=True)
fig.savefig(out_path, dpi=150, bbox_inches="tight", facecolor=PALETTE["bg"])
print(f"Saved: {out_path}")
plt.close(fig)

print("\nCheckpoint 1 complete.")
