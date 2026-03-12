"""
Model 1: Single-patch measles ABM (laser.measles 0.9.0-dev1)

Simplest possible ABM: one patch, no births, seed a few infections,
watch SEIR dynamics burn through the population.
"""
import polars as pl
import numpy as np
import matplotlib.pyplot as plt

from laser.measles.abm import ABMModel, ABMParams, components
from laser.measles import create_component
from laser.measles.components.base_tracker_state import BaseStateTrackerParams

PYTHON = "/var/opt/idm/venv_measles_docs/bin/python3.11"

# ── Scenario: single patch, 50k people, fully susceptible ─────────────────────
scenario = pl.DataFrame({
    "id":   ["patch_0"],
    "pop":  [50_000],
    "lat":  [0.0],
    "lon":  [0.0],
    "mcv1": [0.0],   # no routine vaccination
})

params = ABMParams(
    num_ticks=180,
    seed=42,
    start_time="2000-01",
)

model = ABMModel(scenario=scenario, params=params)

infection_params = components.InfectionParams(
    beta=20.0,        # ~measles R0 ≈ 15-20
    seasonality=0.0,
)

seeding_params = components.InfectionSeedingParams(
    num_infections=5,   # seed 5 cases in the largest (only) patch
)

model.components = [
    components.NoBirthsProcess,
    create_component(components.InfectionSeedingProcess, seeding_params),
    create_component(components.InfectionProcess, infection_params),
    components.StateTracker,   # global (aggregation_level=2 default, single patch so same)
]

print("Running single-patch ABM (180 days)...")
model.run()
print("Done.")

# ── Extract results ────────────────────────────────────────────────────────────
tracker = model.get_instance("StateTracker")[0]
df = tracker.get_dataframe().pivot(index="tick", on="state", values="count").sort("tick")

time = df["tick"].to_numpy()
S = df["S"].to_numpy()
E = df["E"].to_numpy()
I = df["I"].to_numpy()
R = df["R"].to_numpy()
N = S + E + I + R

print(f"\nPeak infectious:  {I.max():,} on day {I.argmax()}")
print(f"Final attack rate: {R[-1]/N[-1]*100:.1f}%")

# ── Plot ───────────────────────────────────────────────────────────────────────
fig, ax = plt.subplots(figsize=(9, 5))
ax.stackplot(time, S/N, E/N, I/N, R/N,
             labels=["S", "E", "I", "R"],
             colors=["#4C72B0", "#DD8452", "#C44E52", "#55A868"],
             alpha=0.8)
ax.set_xlabel("Day")
ax.set_ylabel("Fraction of population")
ax.set_title(f"Single-patch measles ABM  |  β={infection_params.beta}, N={N[0]:,}")
ax.legend(loc="center right")
ax.set_xlim(0, params.num_ticks)
ax.set_ylim(0, 1)
ax.grid(alpha=0.3)
fig.tight_layout()
fig.savefig("model1_single_patch.png", dpi=150)
print("Saved model1_single_patch.png")
