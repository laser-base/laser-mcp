#!/usr/bin/env python3.11
"""
Checkpoint 2: Multi-patch spatial SEIR with gravity mixing
===========================================================
Demonstrates:
  - 8-patch urban → rural gradient (varying populations & distances)
  - Gravity mixing model (transmission decays with distance)
  - Infection seed in the urban core, spreading outward
  - Spatial wave propagation: epidemic arrives later in rural patches
  - 3-panel dashboard: global SEIR, per-patch attack rates, spatial spread

Run with:
  /var/opt/idm/venv_measles_docs/bin/python3.11 checkpoint_02_spatial_gravity.py
"""

import os
import numpy as np
import polars as pl
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import matplotlib.colors as mcolors

from laser.measles.compartmental import CompartmentalParams, Model, components
from laser.measles.components import create_component
from laser.measles.components.base_tracker_state import BaseStateTrackerParams
from laser.measles.mixing.gravity import GravityMixing, GravityParams

os.makedirs("outputs", exist_ok=True)

# ── Scenario: urban → rural gradient ─────────────────────────────────────────
# 8 patches along a transect; patch_0 = large urban core, rest shrink outward
patch_pops = [500_000, 250_000, 180_000, 120_000, 80_000, 50_000, 30_000, 15_000]
SEED   = 42
YEARS  = 3
NUM_TICKS = YEARS * 365
R0     = 15.0
MCV1   = 0.0          # No routine vaccination – raw epidemic dynamics
BETA   = R0 / 8.0    # Daily transmission rate (infectious period ~8 days)
SEASONALITY = 0.10
IMPORT_RATE = 0.5    # Cases per 1k/year into patch 0 only

n_patches = len(patch_pops)

scenario = pl.DataFrame({
    "id":   [f"patch_{i}" for i in range(n_patches)],
    "lat":  [0.0] * n_patches,
    "lon":  [float(i) for i in range(n_patches)],   # 1-unit spacing along x
    "pop":  patch_pops,
    "mcv1": [MCV1] * n_patches,
})

print("=" * 65)
print("Checkpoint 2: Spatial SEIR — urban→rural gravity mixing")
print(f"  Patches      : {n_patches}")
print(f"  Total pop    : {sum(patch_pops):,}")
print(f"  Duration     : {YEARS} years")
print(f"  R0 / beta    : {R0} / {BETA:.2f}")
print(f"  Seasonality  : {SEASONALITY*100:.0f}%")
print("=" * 65)
print(f"\nScenario:\n{scenario}")

# ── Model params ──────────────────────────────────────────────────────────────
params = CompartmentalParams(
    num_ticks=NUM_TICKS,
    seed=SEED,
    start_time="2020-01",
)

# ── Gravity mixing — local-heavy with some long-range spread ─────────────────
gravity_params = GravityParams(
    a=1.0,   # source population exponent
    b=1.0,   # destination population exponent
    c=2.0,   # distance decay (higher = more local)
    k=0.005, # overall coupling scale
)
gravity_mixer = GravityMixing(params=gravity_params)

infection_params = components.InfectionParams(
    beta=BETA,
    seasonality=SEASONALITY,
    season_start=13,
    mixer=gravity_mixer,
)

# Importation only into patch_0 (urban hub), brief seed window
import_params = components.ImportationPressureParams(
    crude_importation_rate=IMPORT_RATE,
    importation_start=0,
    importation_end=60,   # seed for first 60 days only
)

# ── Assemble model ────────────────────────────────────────────────────────────
model = Model(scenario, params, name="spatial_gravity")

patch_tracker_params = BaseStateTrackerParams(aggregation_level=0)

model.components = [
    components.InitializeEquilibriumStatesProcess,   # All S (R0-based, but MCV1=0 → pure S)
    create_component(components.ImportationPressureProcess, params=import_params),
    create_component(components.InfectionProcess, params=infection_params),
    components.VitalDynamicsProcess,
    components.StateTracker,                          # Global tracker [0]
    create_component(components.StateTracker, params=patch_tracker_params),  # Patch [1]
]

print("\nRunning simulation...")
model.run()
print("Done.\n")

# ── Extract global time series ────────────────────────────────────────────────
global_tracker = model.get_instance("StateTracker")[0]
patch_tracker  = model.get_instance("StateTracker")[1]

df_global = global_tracker.get_dataframe()
wide = df_global.pivot(index="tick", on="state", values="count")
ticks = wide["tick"].to_numpy()
S_g = wide["S"].to_numpy()
E_g = wide["E"].to_numpy()
I_g = wide["I"].to_numpy()
R_g = wide["R"].to_numpy()
N_g = S_g + E_g + I_g + R_g
years_x = ticks / 365 + 2020

# ── Extract per-patch time series from raw array ───────────────────────────────
# shape: (n_states, n_ticks, n_patches)  — S=0, E=1, I=2, R=3
st = patch_tracker.state_tracker
n_states, n_ticks_st, n_p = st.shape
print(f"Patch tracker shape: {st.shape}  → (states, ticks, patches)")

pops = np.array(patch_pops)
# Attack rate per patch: fraction of initial population ever infected
# At end: total R per patch / initial pop
final_R = st[3, -1, :]   # R index=3 at last tick, all patches
attack_rates = final_R / pops * 100.0

# Per-patch infectious time series
I_by_patch = st[2, :, :]  # shape (n_ticks, n_patches)

# Epidemic arrival day: first tick where I_p > 1
arrival_days = []
for p in range(n_patches):
    idx = np.where(I_by_patch[:, p] > 1)[0]
    arrival_days.append(idx[0] if len(idx) else n_ticks_st)

print("\nPer-patch summary:")
for p in range(n_patches):
    print(f"  patch_{p}: pop={pops[p]:>7,}  attack={attack_rates[p]:.1f}%  arrival_day={arrival_days[p]}")

# ── Mixing matrix ─────────────────────────────────────────────────────────────
mixing_matrix = gravity_mixer.mixing_matrix.copy()

# ── Beautiful 3-panel figure ──────────────────────────────────────────────────
PALETTE = {
    "S": "#4C72B0", "E": "#DD8452", "I": "#C44E52", "R": "#55A868",
    "bg": "#F8F9FA", "grid": "#DDDDDD",
}
patch_colors = plt.cm.plasma(np.linspace(0.1, 0.9, n_patches))

fig = plt.figure(figsize=(16, 12), facecolor=PALETTE["bg"])
fig.suptitle(
    "Checkpoint 2 — Spatial SEIR with Gravity Mixing (Urban → Rural)\n"
    f"{n_patches} patches · Total pop {sum(patch_pops):,} · R₀={R0} · No vaccination",
    fontsize=14, fontweight="bold", y=0.98,
)

gs = gridspec.GridSpec(2, 3, figure=fig, hspace=0.45, wspace=0.40)
ax_seir   = fig.add_subplot(gs[0, :2])   # global SEIR
ax_mix    = fig.add_subplot(gs[0, 2])    # mixing matrix
ax_spread = fig.add_subplot(gs[1, :2])   # per-patch infectious
ax_bar    = fig.add_subplot(gs[1, 2])    # attack rate bar chart

for ax in [ax_seir, ax_spread, ax_bar]:
    ax.set_facecolor(PALETTE["bg"])
    ax.grid(True, color=PALETTE["grid"], linewidth=0.7, alpha=0.8)
    ax.spines[["top", "right"]].set_visible(False)
ax_mix.set_facecolor(PALETTE["bg"])

# ── Panel 1: Global SEIR fractions ───────────────────────────────────────────
ax_seir.stackplot(
    years_x, S_g/N_g, E_g/N_g, I_g/N_g, R_g/N_g,
    labels=["S", "E", "I", "R"],
    colors=[PALETTE["S"], PALETTE["E"], PALETTE["I"], PALETTE["R"]],
    alpha=0.80,
)
ax_seir.set_xlabel("Year", fontsize=10)
ax_seir.set_ylabel("Fraction of population", fontsize=10)
ax_seir.set_title("Global SEIR — All Patches Combined", fontsize=11, fontweight="bold")
ax_seir.legend(loc="upper right", fontsize=9, framealpha=0.85)
ax_seir.set_xlim(years_x[0], years_x[-1])
ax_seir.set_ylim(0, 1)
total_ar = R_g[-1] / N_g[-1] * 100
ax_seir.text(0.02, 0.05, f"Final attack rate: {total_ar:.1f}%",
             transform=ax_seir.transAxes, fontsize=9,
             bbox=dict(boxstyle="round,pad=0.3", facecolor="white", alpha=0.7))

# ── Panel 2: Gravity mixing matrix ───────────────────────────────────────────
im = ax_mix.imshow(mixing_matrix, cmap="YlOrRd", aspect="auto",
                   norm=mcolors.LogNorm(vmin=max(mixing_matrix.min(), 1e-6),
                                        vmax=mixing_matrix.max()))
ax_mix.set_title("Gravity Mixing Matrix\n(log scale)", fontsize=11, fontweight="bold")
ax_mix.set_xlabel("Destination patch", fontsize=9)
ax_mix.set_ylabel("Source patch", fontsize=9)
ax_mix.set_xticks(range(n_patches))
ax_mix.set_yticks(range(n_patches))
ax_mix.set_xticklabels([f"p{i}" for i in range(n_patches)], fontsize=7)
ax_mix.set_yticklabels([f"p{i}" for i in range(n_patches)], fontsize=7)
plt.colorbar(im, ax=ax_mix, shrink=0.85, label="Mixing weight")

# ── Panel 3: Per-patch infectious over time ───────────────────────────────────
ticks_plot = np.arange(n_ticks_st)
years_p = ticks_plot / 365 + 2020
for p in range(n_patches):
    lw = 2.0 if p == 0 else 1.2
    alpha = 0.95 if p == 0 else 0.75
    label = f"patch_{p} (pop={pops[p]//1000}k)"
    ax_spread.plot(years_p, I_by_patch[:, p], color=patch_colors[p],
                   linewidth=lw, alpha=alpha, label=label)
    # Mark epidemic peak
    pk = I_by_patch[:, p].argmax()
    if I_by_patch[pk, p] > 5:
        ax_spread.scatter([years_p[pk]], [I_by_patch[pk, p]], color=patch_colors[p],
                          s=30, zorder=5)

ax_spread.set_xlabel("Year", fontsize=10)
ax_spread.set_ylabel("Infectious individuals", fontsize=10)
ax_spread.set_title("Infectious Count by Patch — Spatial Wave", fontsize=11, fontweight="bold")
ax_spread.legend(loc="upper right", fontsize=7.5, framealpha=0.85, ncol=2)
ax_spread.set_xlim(years_p[0], years_p[-1])

# Annotate arrival delay
for p in range(1, n_patches):
    delay = arrival_days[p] - arrival_days[0]
    if delay > 0 and I_by_patch[:, p].max() > 5:
        ax_spread.annotate(
            f"+{delay}d",
            xy=(years_p[arrival_days[p]], I_by_patch[arrival_days[p], p]),
            fontsize=6.5, color=patch_colors[p], ha="center",
        )

# ── Panel 4: Attack rate bar chart ───────────────────────────────────────────
bar_x = range(n_patches)
bars = ax_bar.bar(bar_x, attack_rates, color=patch_colors, edgecolor="white", linewidth=0.5)
ax_bar.set_xlabel("Patch (urban → rural)", fontsize=10)
ax_bar.set_ylabel("Attack rate (%)", fontsize=10)
ax_bar.set_title("Final Attack Rate by Patch", fontsize=11, fontweight="bold")
ax_bar.set_xticks(bar_x)
ax_bar.set_xticklabels([f"p{i}\n{pops[i]//1000}k" for i in range(n_patches)], fontsize=8)
ax_bar.set_ylim(0, 105)
for bar, ar in zip(bars, attack_rates):
    ax_bar.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 1,
                f"{ar:.1f}%", ha="center", va="bottom", fontsize=8, fontweight="bold")
# Herd immunity threshold line
hit = (1 - 1/R0) * 100
ax_bar.axhline(hit, color="crimson", linestyle="--", linewidth=1.5, alpha=0.8)
ax_bar.text(n_patches - 0.5, hit + 1, f"HIT={hit:.0f}%", color="crimson",
            fontsize=8, ha="right")

out_path = "outputs/checkpoint_02_spatial_gravity.png"
fig.savefig(out_path, dpi=150, bbox_inches="tight", facecolor=PALETTE["bg"])
print(f"Saved: {out_path}")
plt.close(fig)
print("Checkpoint 2 complete.")
