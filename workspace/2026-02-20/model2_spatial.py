"""
Model 2: Spatial multi-patch measles ABM (laser.measles 0.9.0-dev1)

8 patches in a linear chain (large urban core → small rural periphery).
Gravity mixing drives migration between patches.
Infection seeded in the last (smallest) patch.
"""
import polars as pl
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors

from laser.measles.abm import ABMModel, ABMParams, components
from laser.measles.mixing.gravity import GravityMixing, GravityParams
from laser.measles import create_component
from laser.measles.components.base_tracker_state import BaseStateTrackerParams

# ── Scenario: 8-patch linear chain ────────────────────────────────────────────
n_patches = 8
pops = [80_000, 60_000, 45_000, 30_000, 20_000, 12_000, 8_000, 5_000]
lats = np.linspace(0.0, 7.0, n_patches).tolist()

scenario = pl.DataFrame({
    "id":   [f"patch_{i}" for i in range(n_patches)],
    "pop":  pops,
    "lat":  lats,
    "lon":  [0.0] * n_patches,
    "mcv1": [0.0] * n_patches,
})

print("Scenario:")
print(scenario)
print(f"Total population: {sum(pops):,}")

params = ABMParams(
    num_ticks=200,
    seed=99,
    start_time="2000-01",
)

model = ABMModel(scenario=scenario, params=params)

# ── Gravity mixing ─────────────────────────────────────────────────────────────
gravity_params = GravityParams(a=1.0, b=1.0, c=20.0, k=0.005)
mixer = GravityMixing(scenario=scenario, params=gravity_params)

infection_params = components.InfectionParams(
    beta=18.0,
    seasonality=0.0,
    mixer=mixer,
)

# Seed in the largest patch (patch_0)
seeding_params = components.InfectionSeedingParams(
    target_patches=["patch_0"],
    infections_per_patch=10,
)

model.components = [
    components.NoBirthsProcess,
    create_component(components.InfectionSeedingProcess, seeding_params),
    create_component(components.InfectionProcess, infection_params),
    # Default StateTracker → global (all patches summed), supports get_dataframe().pivot()
    components.StateTracker,
    # aggregation_level=0 → per-patch raw array (.state_tracker), shape (n_states, n_ticks, n_patches)
    create_component(components.StateTracker, BaseStateTrackerParams(aggregation_level=0)),
]

print("\nRunning spatial ABM (200 days, 8 patches)...")
model.run()
print("Done.")

# ── Extract results ────────────────────────────────────────────────────────────
trackers = model.get_instance("StateTracker")
global_tracker = trackers[0]
patch_tracker  = trackers[1]

# Global SEIR
gdf = global_tracker.get_dataframe().pivot(index="tick", on="state", values="count").sort("tick")
time = gdf["tick"].to_numpy()
S_g = gdf["S"].to_numpy()
E_g = gdf["E"].to_numpy()
I_g = gdf["I"].to_numpy()
R_g = gdf["R"].to_numpy()
N_g = S_g + E_g + I_g + R_g

print(f"\nGlobal peak infectious : {I_g.max():,} on day {I_g.argmax()}")
print(f"Global final attack rate: {R_g[-1]/N_g[-1]*100:.1f}%")

# Per-patch I time series
st = patch_tracker.state_tracker           # shape: (n_states, n_ticks, n_patches)
I_idx = model.params.states.index("I")
I_per_patch = st[I_idx].T                  # (n_patches, n_ticks)

patch_pops = np.array(pops)
final_R = model.patches.states.R
attack_rates = final_R / patch_pops
print("\nPer-patch attack rates:")
for i, ar in enumerate(attack_rates):
    print(f"  patch_{i} (pop={pops[i]:,}): {ar*100:.1f}%")

# ── Plots ──────────────────────────────────────────────────────────────────────
fig, axes = plt.subplots(1, 2, figsize=(14, 5))

# Left: global SEIR
ax = axes[0]
ax.plot(time, S_g/N_g, label="S", color="#4C72B0")
ax.plot(time, E_g/N_g, label="E", color="#DD8452")
ax.plot(time, I_g/N_g, label="I", color="#C44E52")
ax.plot(time, R_g/N_g, label="R", color="#55A868")
ax.set_title("Global SEIR dynamics")
ax.set_xlabel("Day")
ax.set_ylabel("Fraction of population")
ax.legend()
ax.grid(alpha=0.3)

# Right: per-patch infectious curves
ax = axes[1]
cmap = plt.cm.viridis
for i in range(n_patches):
    color = cmap(i / (n_patches - 1))
    ax.plot(time, I_per_patch[i] / pops[i],
            color=color, label=f"patch_{i} ({pops[i]//1000}k)")
ax.set_title("Per-patch infectious fraction")
ax.set_xlabel("Day")
ax.set_ylabel("Fraction infectious")
ax.legend(fontsize=7)
ax.grid(alpha=0.3)

fig.suptitle("8-patch spatial measles ABM with gravity mixing", fontsize=12)
fig.tight_layout()
fig.savefig("model2_spatial.png", dpi=150)
print("\nSaved model2_spatial.png")
