#!/usr/bin/env python3.11
"""
Checkpoint 4: SIA mass vaccination campaigns — timing and efficacy
==================================================================
Demonstrates:
  - SIACalendarProcess: discrete mass vaccination events
  - Compare four strategies over 10 years of endemic transmission:
      1. No SIA (baseline)
      2. Pre-season SIA (well-timed, every 2 years, before peak season)
      3. Post-peak SIA (poorly timed, after epidemic peaks)
      4. High-frequency SIA (every 18 months, pre-season)
  - Shows: how SIA timing relative to epidemic seasonality matters
  - Scientific insight: well-timed SIAs prevent buildup toward epidemic threshold

Run with:
  /var/opt/idm/venv_measles_docs/bin/python3.11 checkpoint_04_sia_campaigns.py
"""

import os
import numpy as np
import polars as pl
from datetime import date
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
from matplotlib.patches import FancyArrowPatch
import matplotlib.lines as mlines

from laser.measles.compartmental import CompartmentalParams, Model, components
from laser.measles.components import create_component
from laser.measles.scenarios import synthetic

os.makedirs("outputs", exist_ok=True)

# ── Shared parameters ─────────────────────────────────────────────────────────
SEED        = 42
POP         = 500_000
YEARS       = 10
NUM_TICKS   = YEARS * 365
R0          = 15.0
BETA        = R0 / 8.0
MCV1        = 0.60           # Low routine coverage → substantial S buildup
SEASONALITY = 0.25           # Strong seasonality → clear annual waves
IMPORT_RATE = 1.0            # Sustained importation
START_TIME  = "2015-01"
SIA_EFFICACY = 0.90          # 90% efficacy per campaign

PALETTE = {
    "S": "#4C72B0", "I": "#C44E52", "R": "#55A868",
    "bg": "#F8F9FA", "grid": "#DDDDDD",
}
STRATEGY_COLORS = ["#7F7F7F", "#1F77B4", "#FF7F0E", "#2CA02C"]

# ── Helper: create base components (shared across strategies) ─────────────────
def make_base_components(model):
    init_params = components.InitializeEquilibriumStatesParams(R0=R0)
    import_params = components.ImportationPressureParams(
        crude_importation_rate=IMPORT_RATE,
        importation_start=0,
        importation_end=NUM_TICKS,
    )
    infection_params = components.InfectionParams(
        beta=BETA,
        seasonality=SEASONALITY,
        season_start=0,   # peak in Jan
    )
    return [
        create_component(components.InitializeEquilibriumStatesProcess, params=init_params),
        create_component(components.ImportationPressureProcess, params=import_params),
        create_component(components.InfectionProcess, params=infection_params),
        components.VitalDynamicsProcess,
    ]


def run_strategy(label, sia_schedule_df, seed=SEED):
    """Run the model with a given SIA schedule (or None for no SIA)."""
    scenario = synthetic.single_patch_scenario(population=POP, mcv1_coverage=MCV1)
    patch_id = scenario["id"][0]   # Get actual patch id from scenario

    params = CompartmentalParams(
        num_ticks=NUM_TICKS,
        seed=seed,
        start_time=START_TIME,
    )
    model = Model(scenario, params, name=label)

    comps = make_base_components(model)
    comps.append(components.StateTracker)

    if sia_schedule_df is not None:
        # Fix the patch id in the SIA schedule to match the scenario
        sia_schedule = sia_schedule_df.with_columns(
            pl.lit(patch_id).alias("id")
        )
        sia_params = components.SIACalendarParams(
            sia_schedule=sia_schedule,
            date_column="date",
            group_column="id",
            sia_efficacy=SIA_EFFICACY,
        )
        comps.insert(-1, create_component(components.SIACalendarProcess, params=sia_params))

    model.components = comps
    model.run()

    tracker = model.get_instance("StateTracker")[0]
    df = tracker.get_dataframe()
    wide = df.pivot(index="tick", on="state", values="count")
    ticks = wide["tick"].to_numpy()
    S = wide["S"].to_numpy()
    I = wide["I"].to_numpy()
    R = wide["R"].to_numpy()
    N = S + I + R

    return ticks, S, I, R, N


# ── Build SIA schedules ────────────────────────────────────────────────────────
def make_sia_dates(start_year, end_year, interval_months, month_of_year, day=15):
    """Generate SIA dates at a given interval and month."""
    dates = []
    year = start_year
    month = month_of_year
    while True:
        d = f"{year:04d}-{month:02d}-{day:02d}"
        if int(d[:4]) > end_year:
            break
        dates.append(d)
        month += interval_months
        while month > 12:
            month -= 12
            year += 1
    return dates

END_YEAR = int(START_TIME[:4]) + YEARS - 1
START_YEAR = int(START_TIME[:4]) + 1  # first campaign after first year

# Strategy 2: Pre-season SIA every 2 years (Jan = peak, SIA in December)
pre_dates = make_sia_dates(START_YEAR, END_YEAR, interval_months=24, month_of_year=11)  # Nov pre-season
# Strategy 3: Post-peak SIA every 2 years (Feb/March = after peak)
post_dates = make_sia_dates(START_YEAR, END_YEAR, interval_months=24, month_of_year=3)  # March post-peak
# Strategy 4: High-frequency SIA every 18 months, pre-season
hf_dates = make_sia_dates(START_YEAR, END_YEAR, interval_months=18, month_of_year=11)

strategies = {
    "No SIA (baseline)":            (None,          None),
    "Pre-season SIA (2yr interval)": (pre_dates,    "pre"),
    "Post-peak SIA (2yr interval)":  (post_dates,   "post"),
    "High-frequency SIA (18 mo)":    (hf_dates,     "hf"),
}

print("=" * 65)
print("Checkpoint 4: SIA Campaigns — Timing & Frequency")
print(f"  Population   : {POP:,}")
print(f"  Duration     : {YEARS} years")
print(f"  R0 / MCV1    : {R0} / {MCV1*100:.0f}%")
print(f"  SIA efficacy : {SIA_EFFICACY*100:.0f}%")
print("=" * 65)
for label, (dates, _) in strategies.items():
    n = len(dates) if dates else 0
    print(f"  {label}: {n} campaigns")

# ── Run all strategies ────────────────────────────────────────────────────────
all_results = {}
for label, (dates, tag) in strategies.items():
    print(f"\nRunning: {label}...")
    if dates is None:
        sia_df = None
        sia_dates_list = []
    else:
        sia_df = pl.DataFrame({"id": ["placeholder"] * len(dates), "date": dates})
        sia_dates_list = dates

    ticks, S, I, R, N = run_strategy(label, sia_df)
    all_results[label] = {
        "ticks": ticks, "S": S, "I": I, "R": R, "N": N,
        "sia_dates": sia_dates_list,
    }
    total_cases = int(np.trapz(I, ticks))
    print(f"  Peak I      : {I.max():,.0f}  ({I.max()/N.max()*1000:.1f}/1k)")
    print(f"  Total cases : ~{total_cases:,} (integral of I)")
    print(f"  Campaigns   : {len(sia_dates_list)}")

# ── Beautiful figure ──────────────────────────────────────────────────────────
years_x = all_results[list(strategies.keys())[0]]["ticks"] / 365 + int(START_TIME[:4])

fig = plt.figure(figsize=(16, 14), facecolor=PALETTE["bg"])
fig.suptitle(
    "Checkpoint 4 — SIA Campaign Timing: When You Vaccinate Matters\n"
    f"Pop={POP:,} · R₀={R0} · MCV1={MCV1*100:.0f}% · SIA efficacy={SIA_EFFICACY*100:.0f}%",
    fontsize=14, fontweight="bold", y=0.99,
)

gs = gridspec.GridSpec(4, 2, figure=fig, hspace=0.55, wspace=0.40)

# ── Per-strategy time series panels ──────────────────────────────────────────
strategy_labels = list(strategies.keys())
for row, (label, color) in enumerate(zip(strategy_labels, STRATEGY_COLORS)):
    ax = fig.add_subplot(gs[row, 0])
    ax.set_facecolor(PALETTE["bg"])
    ax.grid(True, color=PALETTE["grid"], linewidth=0.7, alpha=0.8)
    ax.spines[["top", "right"]].set_visible(False)

    r = all_results[label]
    # Susceptible (right axis)
    ax2 = ax.twinx()
    ax2.fill_between(years_x, r["S"] / r["N"] * 100,
                     color=PALETTE["S"], alpha=0.15, linewidth=0)
    ax2.plot(years_x, r["S"] / r["N"] * 100,
             color=PALETTE["S"], linewidth=0.9, alpha=0.7, linestyle="--")
    s_star = 1.0 / R0 * 100
    ax2.axhline(s_star, color=PALETTE["S"], linestyle=":", linewidth=1.0, alpha=0.4)
    ax2.set_ylabel("S%", fontsize=8.5, color=PALETTE["S"])
    ax2.tick_params(axis="y", labelcolor=PALETTE["S"], labelsize=8)
    ax2.spines[["top", "left"]].set_visible(False)
    ax2.set_ylim(0, max(15, r["S"].max() / r["N"].max() * 110))

    # Infectious (left axis)
    ax.fill_between(years_x, r["I"] / r["N"] * 1000,
                    color=color, alpha=0.40, linewidth=0)
    ax.plot(years_x, r["I"] / r["N"] * 1000,
            color=color, linewidth=1.3, label="Infectious/1k")

    # Mark SIA campaign dates
    for sia_date in r["sia_dates"]:
        yr = float(sia_date[:4]) + (int(sia_date[5:7]) - 1) / 12.0
        ax.axvline(yr, color="gold", linewidth=1.0, alpha=0.85, linestyle="-")

    ax.set_title(
        f"{label}  ({len(r['sia_dates'])} campaigns)",
        fontsize=10.5, fontweight="bold", color=color,
    )
    ax.set_ylabel("I / 1,000", fontsize=9, color=color)
    ax.tick_params(axis="y", labelcolor=color, labelsize=8)
    ax.set_xlim(years_x[0], years_x[-1])
    if row == 3:
        ax.set_xlabel("Year", fontsize=10)

    peak_per_k = r["I"].max() / r["N"].max() * 1000
    reduction = 0 if label == strategy_labels[0] else \
        (1 - peak_per_k / (all_results[strategy_labels[0]]["I"].max() /
                           all_results[strategy_labels[0]]["N"].max() * 1000)) * 100
    ax.text(0.02, 0.88,
            f"Peak: {peak_per_k:.2f}/1k" + (f" (−{reduction:.0f}%)" if reduction > 0 else ""),
            transform=ax.transAxes, fontsize=9,
            bbox=dict(boxstyle="round,pad=0.3", facecolor="white", alpha=0.75))

    if r["sia_dates"]:
        sia_line = mlines.Line2D([], [], color="gold", linewidth=1.5, label="SIA campaign")
        ax.legend(handles=[sia_line], fontsize=8, loc="upper right")

# ── Right column: Overlay comparison + summary ────────────────────────────────
ax_ov = fig.add_subplot(gs[0:2, 1])
ax_ov.set_facecolor(PALETTE["bg"])
ax_ov.grid(True, color=PALETTE["grid"], linewidth=0.7, alpha=0.8)
ax_ov.spines[["top", "right"]].set_visible(False)

for label, color in zip(strategy_labels, STRATEGY_COLORS):
    r = all_results[label]
    lw = 2.0 if label == strategy_labels[0] else 1.3
    ax_ov.plot(years_x, r["I"] / r["N"] * 1000,
               color=color, linewidth=lw, alpha=0.85, label=label)

ax_ov.set_xlabel("Year", fontsize=10)
ax_ov.set_ylabel("Infectious per 1,000", fontsize=10)
ax_ov.set_title("All Strategies Overlay", fontsize=11, fontweight="bold")
ax_ov.legend(fontsize=8.5, framealpha=0.90, loc="upper right")
ax_ov.set_xlim(years_x[0], years_x[-1])

# ── Susceptible trajectory overlay ───────────────────────────────────────────
ax_s = fig.add_subplot(gs[2:4, 1])
ax_s.set_facecolor(PALETTE["bg"])
ax_s.grid(True, color=PALETTE["grid"], linewidth=0.7, alpha=0.8)
ax_s.spines[["top", "right"]].set_visible(False)

for label, color in zip(strategy_labels, STRATEGY_COLORS):
    r = all_results[label]
    lw = 2.0 if label == strategy_labels[0] else 1.3
    ax_s.plot(years_x, r["S"] / r["N"] * 100,
              color=color, linewidth=lw, alpha=0.85, label=label)

# Herd immunity threshold
hit = (1 - 1 / R0) * 100
ax_s.axhline(hit, color="crimson", linestyle="--", linewidth=1.5, alpha=0.8)
ax_s.text(years_x[-1] - 0.1, hit + 0.2,
          f"HIT = {hit:.0f}%", color="crimson", fontsize=9, ha="right")
ax_s.fill_between(years_x,
                  all_results[strategy_labels[0]]["S"] / all_results[strategy_labels[0]]["N"] * 100,
                  hit, where=(all_results[strategy_labels[0]]["S"] / all_results[strategy_labels[0]]["N"] * 100 >= hit),
                  color="crimson", alpha=0.08, label="Epidemic-risk zone (S>HIT)")

ax_s.set_xlabel("Year", fontsize=10)
ax_s.set_ylabel("Susceptible fraction (%)", fontsize=10)
ax_s.set_title("Susceptible Pool: SIA Depletion vs Buildup\n"
               "(Outbreaks ignite when S% crosses red threshold)",
               fontsize=11, fontweight="bold")
ax_s.legend(fontsize=8.5, framealpha=0.90, loc="upper right")
ax_s.set_xlim(years_x[0], years_x[-1])
ax_s.set_ylim(0, max(hit * 1.5, 20))

out_path = "outputs/checkpoint_04_sia_campaigns.png"
fig.savefig(out_path, dpi=150, bbox_inches="tight", facecolor=PALETTE["bg"])
print(f"\nSaved: {out_path}")
plt.close(fig)
print("Checkpoint 4 complete.")
