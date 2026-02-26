#!/usr/bin/env python3.11
"""
Checkpoint 3: Vital dynamics + routine immunization — 10-year endemic dynamics
==============================================================================
Demonstrates:
  - VitalDynamicsProcess (births, deaths, MCV1 routine vaccination of newborns)
  - InitializeEquilibriumStatesProcess to set realistic initial S/R split
  - ImportationPressure to sustain transmission long-term
  - Seasonal forcing → periodic epidemic waves
  - Compare three MCV1 coverage scenarios side by side:
      * Low coverage  (MCV1=0.50) → large sustained epidemics
      * Medium        (MCV1=0.80) → dampened irregular waves
      * High          (MCV1=0.95) → near-elimination, rare small outbreaks

Run with:
  /var/opt/idm/venv_measles_docs/bin/python3.11 checkpoint_03_vital_dynamics.py
"""

import os
import numpy as np
import polars as pl
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec

from laser.measles.compartmental import CompartmentalParams, Model, components
from laser.measles.components import create_component
from laser.measles.scenarios import synthetic

os.makedirs("outputs", exist_ok=True)

# ── Parameters ────────────────────────────────────────────────────────────────
SEED        = 42
POP         = 1_000_000
YEARS       = 10
NUM_TICKS   = YEARS * 365
R0          = 15.0
BETA        = R0 / 8.0
SEASONALITY = 0.25   # strong seasonality → clear annual waves
IMPORT_RATE = 1.0    # per 1k/yr, sustains endemic chain
SEASON_START = 0     # peak transmission in January (mid-winter)

# MCV1 coverage scenarios to compare
SCENARIOS = {
    "Low MCV1 (50%)":    0.50,
    "Medium MCV1 (80%)": 0.80,
    "High MCV1 (95%)":   0.95,
}

PALETTE = {
    "S": "#4C72B0", "E": "#DD8452", "I": "#C44E52", "R": "#55A868",
    "bg": "#F8F9FA", "grid": "#DDDDDD",
}
COVERAGE_COLORS = ["#E74C3C", "#F39C12", "#27AE60"]

print("=" * 60)
print("Checkpoint 3: Vital dynamics + routine MCV1 (10-year run)")
print(f"  Population  : {POP:,}")
print(f"  Duration    : {YEARS} years")
print(f"  R0          : {R0}")
print(f"  Seasonality : {SEASONALITY*100:.0f}%")
print(f"  Scenarios   : {list(SCENARIOS.keys())}")
print("=" * 60)


def run_scenario(label, mcv1_coverage, seed=SEED):
    """Run a single MCV1 coverage scenario and return state time series."""
    scenario = synthetic.single_patch_scenario(
        population=POP, mcv1_coverage=mcv1_coverage
    )
    params = CompartmentalParams(
        num_ticks=NUM_TICKS,
        seed=seed,
        start_time="2015-01",
    )
    model = Model(scenario, params, name=f"vital_{label}")

    init_params = components.InitializeEquilibriumStatesParams(R0=R0)
    import_params = components.ImportationPressureParams(
        crude_importation_rate=IMPORT_RATE,
        importation_start=0,
        importation_end=NUM_TICKS,
    )
    infection_params = components.InfectionParams(
        beta=BETA,
        seasonality=SEASONALITY,
        season_start=SEASON_START,
    )

    model.components = [
        create_component(components.InitializeEquilibriumStatesProcess, params=init_params),
        create_component(components.ImportationPressureProcess, params=import_params),
        create_component(components.InfectionProcess, params=infection_params),
        components.VitalDynamicsProcess,
        components.StateTracker,
    ]

    model.run()

    tracker = model.get_instance("StateTracker")[0]
    df = tracker.get_dataframe()
    wide = df.pivot(index="tick", on="state", values="count")
    ticks = wide["tick"].to_numpy()
    S = wide["S"].to_numpy()
    E = wide["E"].to_numpy()
    I = wide["I"].to_numpy()
    R = wide["R"].to_numpy()
    N = S + E + I + R

    return ticks, S, E, I, R, N


# ── Run all three scenarios ────────────────────────────────────────────────────
results = {}
for i, (label, mcv1) in enumerate(SCENARIOS.items()):
    print(f"\nRunning: {label} ...")
    ticks, S, E, I, R, N = run_scenario(label, mcv1)
    results[label] = {
        "mcv1": mcv1, "ticks": ticks,
        "S": S, "E": E, "I": I, "R": R, "N": N,
    }
    print(f"  Peak infectious : {I.max():,.0f}")
    print(f"  Mean S fraction : {(S/N).mean():.4f}  (1/R0={1/R0:.4f})")

# ── Beautiful 4-panel comparison figure ──────────────────────────────────────
fig = plt.figure(figsize=(16, 14), facecolor=PALETTE["bg"])
fig.suptitle(
    "Checkpoint 3 — Vital Dynamics & Routine MCV1: Endemic Measles Over 10 Years\n"
    f"Single patch · Pop={POP:,} · R₀={R0} · Seasonality={SEASONALITY*100:.0f}%",
    fontsize=14, fontweight="bold", y=0.99,
)

gs = gridspec.GridSpec(3, 2, figure=fig, hspace=0.55, wspace=0.38)

years_x = results[list(SCENARIOS.keys())[0]]["ticks"] / 365 + 2015

# ── Panel row 1-3: Per-scenario epidemic curves ────────────────────────────────
panel_axes = []
for row, (label, color) in enumerate(zip(SCENARIOS.keys(), COVERAGE_COLORS)):
    ax = fig.add_subplot(gs[row, 0])
    panel_axes.append(ax)
    r = results[label]
    ax.set_facecolor(PALETTE["bg"])
    ax.grid(True, color=PALETTE["grid"], linewidth=0.7, alpha=0.8)
    ax.spines[["top", "right"]].set_visible(False)

    # Shade infectious cases
    ax.fill_between(years_x, r["I"] / r["N"] * 100,
                    color=color, alpha=0.40, linewidth=0)
    ax.plot(years_x, r["I"] / r["N"] * 100,
            color=color, linewidth=1.2, label="Infectious %")

    # Plot susceptible fraction
    ax2 = ax.twinx()
    ax2.plot(years_x, r["S"] / r["N"] * 100,
             color=PALETTE["S"], linewidth=1.0, linestyle="--", alpha=0.7,
             label="Susceptible %")
    ax2.set_ylabel("Susceptible (%)", fontsize=9, color=PALETTE["S"])
    ax2.tick_params(axis="y", labelcolor=PALETTE["S"], labelsize=8)
    ax2.spines[["top", "left"]].set_visible(False)
    # 1/R0 threshold
    s_star = 1.0 / R0 * 100
    ax2.axhline(s_star, color=PALETTE["S"], linestyle=":", linewidth=1.0, alpha=0.5)
    ax2.text(years_x[-1] - 0.1, s_star + 0.2, f"S*={s_star:.1f}%",
             ha="right", color=PALETTE["S"], fontsize=7.5)

    mcv1_pct = r["mcv1"] * 100
    ax.set_title(f"{label}  —  MCV1={mcv1_pct:.0f}%", fontsize=11,
                 fontweight="bold", color=color)
    ax.set_ylabel("Infectious (%)", fontsize=9, color=color)
    ax.tick_params(axis="y", labelcolor=color, labelsize=8)
    if row == 2:
        ax.set_xlabel("Year", fontsize=10)
    ax.set_xlim(years_x[0], years_x[-1])

    # Stats annotation
    n_outbreaks = np.sum(np.diff((r["I"] > r["I"].max() * 0.1).astype(int)) == 1)
    ax.text(0.02, 0.92,
            f"Peak I: {r['I'].max()/r['N'].max()*100:.2f}%  |  ~{n_outbreaks} peaks",
            transform=ax.transAxes, fontsize=8.5,
            bbox=dict(boxstyle="round,pad=0.3", facecolor="white", alpha=0.75))

# ── Panel col 2, rows 1-2: Overlaid annual wave comparison ────────────────────
ax_overlay = fig.add_subplot(gs[0:2, 1])
ax_overlay.set_facecolor(PALETTE["bg"])
ax_overlay.grid(True, color=PALETTE["grid"], linewidth=0.7, alpha=0.8)
ax_overlay.spines[["top", "right"]].set_visible(False)

for (label, color) in zip(SCENARIOS.keys(), COVERAGE_COLORS):
    r = results[label]
    ax_overlay.plot(years_x, r["I"] / r["N"] * 1000,
                    color=color, linewidth=1.3, alpha=0.85, label=label)

ax_overlay.set_xlabel("Year", fontsize=10)
ax_overlay.set_ylabel("Infectious per 1,000", fontsize=10)
ax_overlay.set_title("Overlay: All Scenarios\n(Infectious per 1,000 population)", fontsize=11, fontweight="bold")
ax_overlay.legend(fontsize=9, framealpha=0.85, loc="upper right")
ax_overlay.set_xlim(years_x[0], years_x[-1])

# ── Panel col 2, row 3: Summary statistics bar chart ──────────────────────────
ax_sum = fig.add_subplot(gs[2, 1])
ax_sum.set_facecolor(PALETTE["bg"])
ax_sum.grid(True, color=PALETTE["grid"], linewidth=0.7, alpha=0.8, axis="y")
ax_sum.spines[["top", "right"]].set_visible(False)

metrics = ["Peak I/1k", "Mean S%", "Epidemic years"]
x = np.arange(len(SCENARIOS))
width = 0.25

for mi, metric in enumerate(metrics):
    vals = []
    for label in SCENARIOS.keys():
        r = results[label]
        if metric == "Peak I/1k":
            vals.append(r["I"].max() / r["N"].max() * 1000)
        elif metric == "Mean S%":
            vals.append(r["S"].mean() / r["N"].mean() * 100)
        else:
            # Fraction of time with I > threshold (1 per million)
            epidemic_ticks = np.sum(r["I"] / r["N"] > 1e-4)
            vals.append(epidemic_ticks / 365.0)
    offset = (mi - 1) * width
    bars = ax_sum.bar(x + offset, vals, width * 0.9,
                      color=COVERAGE_COLORS, alpha=0.75, label=metric,
                      edgecolor="white", linewidth=0.5)
    for bar, val in zip(bars, vals):
        ax_sum.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.1,
                    f"{val:.1f}", ha="center", va="bottom", fontsize=7.5)

ax_sum.set_xticks(x)
ax_sum.set_xticklabels([f"MCV1={v*100:.0f}%" for v in SCENARIOS.values()], fontsize=9)
ax_sum.set_title("Summary Statistics by Coverage", fontsize=11, fontweight="bold")
ax_sum.legend(metrics, fontsize=8, framealpha=0.85, loc="upper right")

# Theoretical herd immunity threshold annotation
hit = (1 - 1/R0) * 100
ax_sum.text(0.5, 0.05,
            f"Herd Immunity Threshold = {hit:.0f}%\n(requires MCV1 × efficacy ≥ {hit:.0f}%)",
            transform=ax_sum.transAxes, fontsize=8.5, ha="center",
            bbox=dict(boxstyle="round,pad=0.3", facecolor="#FFF3CD", alpha=0.9))

out_path = "outputs/checkpoint_03_vital_dynamics.png"
fig.savefig(out_path, dpi=150, bbox_inches="tight", facecolor=PALETTE["bg"])
print(f"\nSaved: {out_path}")
plt.close(fig)
print("Checkpoint 3 complete.")
