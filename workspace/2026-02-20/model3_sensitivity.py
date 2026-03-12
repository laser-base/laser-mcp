"""
Model 3: Parameter sensitivity analysis (laser.measles 0.9.0-dev1)

Sweeps two parameters independently over a single-patch ABM:
  1. beta  (transmission rate) → peak I, final attack rate, epidemic peak day
  2. seasonality (0..0.5)      → compare peak I distribution

Results printed + two-panel figure saved.
"""
import polars as pl
import numpy as np
import matplotlib.pyplot as plt

from laser.measles.abm import ABMModel, ABMParams, components
from laser.measles import create_component

POP = 100_000
NUM_TICKS = 365
SEED_COUNT = 10

scenario = pl.DataFrame({
    "id":   ["patch_0"],
    "pop":  [POP],
    "lat":  [0.0],
    "lon":  [0.0],
    "mcv1": [0.0],
})

def run_abm(beta, seasonality=0.0, seed=42):
    """Run single-patch ABM and return (time, S, E, I, R) arrays."""
    params = ABMParams(num_ticks=NUM_TICKS, seed=seed, start_time="2000-01")
    model = ABMModel(scenario=scenario, params=params)
    model.components = [
        components.NoBirthsProcess,
        create_component(components.InfectionSeedingProcess,
                         components.InfectionSeedingParams(num_infections=SEED_COUNT)),
        create_component(components.InfectionProcess,
                         components.InfectionParams(beta=beta, seasonality=seasonality)),
        components.StateTracker,
    ]
    model.run()
    tracker = model.get_instance("StateTracker")[0]
    df = tracker.get_dataframe().pivot(index="tick", on="state", values="count").sort("tick")
    t = df["tick"].to_numpy()
    S = df["S"].to_numpy()
    E = df["E"].to_numpy()
    I = df["I"].to_numpy()
    R = df["R"].to_numpy()
    return t, S, E, I, R


# ── Sweep 1: beta ──────────────────────────────────────────────────────────────
betas = [5, 10, 15, 20, 25, 30]
print("=== Sweep 1: beta ===")
print(f"{'beta':>6}  {'peak_I':>8}  {'peak_day':>8}  {'attack_rate%':>13}")

beta_results = {}
for b in betas:
    t, S, E, I, R = run_abm(beta=b)
    N = S + E + I + R
    peak_I    = I.max()
    peak_day  = int(I.argmax())
    final_ar  = R[-1] / N[-1] * 100
    beta_results[b] = (t, I, peak_I, peak_day, final_ar)
    print(f"{b:>6}  {peak_I:>8,}  {peak_day:>8}  {final_ar:>12.1f}%")

# ── Sweep 2: seasonality (fixed beta=20) ──────────────────────────────────────
seasonalities = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5]
print("\n=== Sweep 2: seasonality (beta=20) ===")
print(f"{'seas':>6}  {'peak_I':>8}  {'peak_day':>8}  {'attack_rate%':>13}")

seas_results = {}
for s in seasonalities:
    t, S, E, I, R = run_abm(beta=20.0, seasonality=s)
    N = S + E + I + R
    peak_I   = I.max()
    peak_day = int(I.argmax())
    final_ar = R[-1] / N[-1] * 100
    seas_results[s] = (t, I, peak_I, peak_day, final_ar)
    print(f"{s:>6.1f}  {peak_I:>8,}  {peak_day:>8}  {final_ar:>12.1f}%")

# ── Plots ──────────────────────────────────────────────────────────────────────
fig, axes = plt.subplots(2, 2, figsize=(14, 10))

# Panel A: infectious curves by beta
ax = axes[0, 0]
cmap = plt.cm.plasma
for i, b in enumerate(betas):
    t, I_arr, peak_I, peak_day, ar = beta_results[b]
    color = cmap(i / (len(betas) - 1))
    ax.plot(t, I_arr / POP * 100, color=color, label=f"β={b}")
ax.set_title("(A) Infectious % by transmission rate (β)")
ax.set_xlabel("Day")
ax.set_ylabel("Infectious (%)")
ax.legend(fontsize=8)
ax.grid(alpha=0.3)

# Panel B: peak I vs beta
ax = axes[0, 1]
peak_Is   = [beta_results[b][2] for b in betas]
attack_rs = [beta_results[b][4] for b in betas]
ax2 = ax.twinx()
ax.bar(betas, [p / POP * 100 for p in peak_Is], color="#C44E52", alpha=0.7, label="Peak I%")
ax2.plot(betas, attack_rs, "o-", color="#4C72B0", label="Attack rate%")
ax.set_xlabel("β (transmission rate)")
ax.set_ylabel("Peak infectious (%)", color="#C44E52")
ax2.set_ylabel("Final attack rate (%)", color="#4C72B0")
ax.set_title("(B) Sensitivity to β")
ax.legend(loc="upper left", fontsize=8)
ax2.legend(loc="center right", fontsize=8)

# Panel C: infectious curves by seasonality
ax = axes[1, 0]
cmap2 = plt.cm.cool
for i, s in enumerate(seasonalities):
    t, I_arr, _, _, _ = seas_results[s]
    color = cmap2(i / max(len(seasonalities) - 1, 1))
    ax.plot(t, I_arr / POP * 100, color=color, label=f"seas={s}")
ax.set_title("(C) Infectious % by seasonality (β=20)")
ax.set_xlabel("Day")
ax.set_ylabel("Infectious (%)")
ax.legend(fontsize=8)
ax.grid(alpha=0.3)

# Panel D: peak day vs seasonality
ax = axes[1, 1]
peak_days_s  = [seas_results[s][3] for s in seasonalities]
attack_rs_s  = [seas_results[s][4] for s in seasonalities]
ax.scatter(seasonalities, peak_days_s, color="#DD8452", s=80, zorder=3, label="Peak day")
ax.set_xlabel("Seasonality")
ax.set_ylabel("Day of peak infectious", color="#DD8452")
ax2b = ax.twinx()
ax2b.plot(seasonalities, attack_rs_s, "s--", color="#55A868", label="Attack rate%")
ax2b.set_ylabel("Final attack rate (%)", color="#55A868")
ax.set_title("(D) Sensitivity to seasonality")
ax.legend(loc="upper left", fontsize=8)
ax2b.legend(loc="upper right", fontsize=8)
ax.grid(alpha=0.3)

fig.suptitle(f"Parameter sensitivity — single-patch measles ABM  (N={POP:,})", fontsize=13)
fig.tight_layout()
fig.savefig("model3_sensitivity.png", dpi=150)
print("\nSaved model3_sensitivity.png")
