"""
Single-page write-up: Biennial Measles — Three-Model Calibration with laser-measles
=====================================================================================
Emphasises:
  1. MCP-assisted API discovery (jenner-measles-mcp-beta)
  2. Optuna calibration process
  3. Model convergence on shared epidemiological targets
  4. Valid model divergence (ABM extinction–recolonisation vs. deterministic biennial)
"""

import json
import numpy as np
import polars as pl
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
from matplotlib.patches import FancyBboxPatch
import matplotlib.ticker as mticker

from laser.measles.biweekly      import Model as BwkModel, BiweeklyParams
from laser.measles.biweekly      import components as bwk_c
from laser.measles.compartmental import Model as CmpModel, CompartmentalParams
from laser.measles.compartmental import components as cmp_c
from laser.measles.abm           import ABMModel, ABMParams
from laser.measles.abm           import components as abm_c
from laser.measles.components    import create_component

# ---------------------------------------------------------------------------
# Load calibrated parameters
# ---------------------------------------------------------------------------
PARAMS_FILE = "/home/jbloedow/LASER/laser-mcp/workspace/2026-03-18/calibrated_params.json"
with open(PARAMS_FILE) as f:
    cal = json.load(f)

OPTUNA_TRIALS = {"BWK": 200, "CMP": 200, "ABM": 75}

# ---------------------------------------------------------------------------
# Shared scenario
# ---------------------------------------------------------------------------
N           = 500_000
CBR         = 50.0
CDR         = 30.0
SEASONALITY = 0.3
R0_INIT     = 8.0
YEARS       = 20
SEED        = 42

scenario = pl.DataFrame({
    "id": ["patch_0"], "lat": [0.0], "lon": [0.0],
    "pop": [N], "mcv1": [0.0], "cbr": [CBR], "cdr": [CDR],
})

COLORS = {"BWK": "#E07B1F", "CMP": "#2A6EBB", "ABM": "#2E8B45"}
MODELS = ["BWK", "CMP", "ABM"]

# ---------------------------------------------------------------------------
# Run all three models
# ---------------------------------------------------------------------------
results = {}

print("Running BWK …")
p = cal["BWK"]
bwk_params = BiweeklyParams(num_ticks=YEARS*26, seed=SEED, verbose=False, show_progress=False)
bwk_model  = BwkModel(scenario, bwk_params, name="bwk")
bwk_model.components = [
    create_component(bwk_c.InitializeEquilibriumStatesProcess,
                     bwk_c.InitializeEquilibriumStatesParams(R0=R0_INIT)),
    create_component(bwk_c.ImportationPressureProcess,
                     bwk_c.ImportationPressureParams(crude_importation_rate=p["importation_rate"])),
    create_component(bwk_c.InfectionProcess,
                     bwk_c.InfectionParams(beta=p["beta"], seasonality=SEASONALITY)),
    bwk_c.VitalDynamicsProcess, bwk_c.StateTracker,
]
bwk_model.run()
piv = bwk_model.get_instance("StateTracker")[0].get_dataframe().pivot(
    index="tick", on="state", values="count")
I_bwk = piv["I"].to_numpy()
t_bwk = np.arange(len(I_bwk)) / 26.0
results["BWK"] = {"I": I_bwk, "t": t_bwk, "tpy": 26}

print("Running CMP …")
p = cal["CMP"]
cmp_params = CompartmentalParams(num_ticks=YEARS*365, seed=SEED, verbose=False, show_progress=False)
cmp_model  = CmpModel(scenario, cmp_params, name="cmp")
cmp_model.components = [
    create_component(cmp_c.InitializeEquilibriumStatesProcess,
                     cmp_c.InitializeEquilibriumStatesParams(R0=R0_INIT)),
    create_component(cmp_c.ImportationPressureProcess,
                     cmp_c.ImportationPressureParams(crude_importation_rate=p["importation_rate"])),
    create_component(cmp_c.InfectionProcess,
                     cmp_c.InfectionParams(beta=p["beta"], seasonality=SEASONALITY)),
    cmp_c.VitalDynamicsProcess, cmp_c.StateTracker,
]
cmp_model.run()
piv = cmp_model.get_instance("StateTracker")[0].get_dataframe().pivot(
    index="tick", on="state", values="count")
I_cmp = piv["I"].to_numpy()
t_cmp = np.arange(len(I_cmp)) / 365.0
results["CMP"] = {"I": I_cmp, "t": t_cmp, "tpy": 365}

print("Running ABM …")
p = cal["ABM"]
abm_params = ABMParams(num_ticks=YEARS*365, seed=SEED, verbose=False, show_progress=False)
abm_model  = ABMModel(scenario, abm_params)
abm_model.components = [
    create_component(abm_c.VitalDynamicsProcess,
                     abm_c.VitalDynamicsParams(crude_birth_rate=CBR, crude_death_rate=CDR)),
    abm_c.InitializeEquilibriumStatesProcess,
    create_component(abm_c.ImportationPressureProcess,
                     abm_c.ImportationPressureParams(crude_importation_rate=p["importation_rate"])),
    create_component(abm_c.InfectionProcess,
                     abm_c.InfectionParams(beta=p["beta"], seasonality=SEASONALITY)),
    abm_c.StateTracker,
]
abm_model.run()
tracker = abm_model.get_instance("StateTracker")[0]
I_abm = np.array(tracker.I, dtype=float)
t_abm = np.arange(len(I_abm)) / 365.0
results["ABM"] = {"I": I_abm, "t": t_abm, "tpy": 365}

# ---------------------------------------------------------------------------
# Derived statistics
# ---------------------------------------------------------------------------
def annual_peaks(I, tpy):
    return np.array([I[y*tpy:(y+1)*tpy].max() for y in range(len(I)//tpy)])

def biennial_ratio_series(peaks, burn=3):
    p = peaks[burn:]
    pairs = [(max(p[i], p[i+1]), min(p[i], p[i+1])) for i in range(0, len(p)-1, 2)]
    return [hi / (lo + 1e-9) for hi, lo in pairs]

for key, r in results.items():
    r["peaks"] = annual_peaks(r["I"], r["tpy"])
    r["br_series"] = biennial_ratio_series(r["peaks"])
    r["mean_br"] = np.mean(r["br_series"])

# ---------------------------------------------------------------------------
# Figure layout: 5 rows × 3 cols
#   Row 0: infectious time series
#   Row 1: annual peak bars
#   Row 2: biennial ratio per pair
#   Row 3: convergence | divergence | Optuna calibration summary
#   Row 4: parameter table
# ---------------------------------------------------------------------------
fig = plt.figure(figsize=(16, 19), facecolor="#FAFAFA")

gs = gridspec.GridSpec(
    5, 3,
    figure=fig,
    height_ratios=[1, 1, 1, 0.95, 0.65],
    hspace=0.54, wspace=0.33,
    top=0.908, bottom=0.038, left=0.075, right=0.975,
)

ax_ts  = [fig.add_subplot(gs[0, i]) for i in range(3)]
ax_pk  = [fig.add_subplot(gs[1, i]) for i in range(3)]
ax_br  = [fig.add_subplot(gs[2, i]) for i in range(3)]
ax_conv = fig.add_subplot(gs[3, 0])
ax_div  = fig.add_subplot(gs[3, 1])
ax_cal  = fig.add_subplot(gs[3, 2])
ax_tbl  = fig.add_subplot(gs[4, :])

# =========================================================================
# Title block
# =========================================================================
fig.text(0.5, 0.955,
         "Endemic Biennial Measles — Three-Model Calibration with laser-measles",
         ha="center", va="center", fontsize=17, fontweight="bold", color="#1a1a2e")
fig.text(0.5, 0.932,
         r"N = 500 000 · R$_0$$_{,init}$ = 8 · seasonality = 0.30 · CBR/CDR = 50/30 /1k/yr · 20 years",
         ha="center", va="center", fontsize=10.5, color="#444")

# MCP badge — top-right corner
fig.text(0.975, 0.948,
         "API discovery via\njenner-measles-mcp-beta",
         ha="right", va="center", fontsize=7.5, color="white", fontweight="bold",
         transform=fig.transFigure,
         bbox=dict(boxstyle="round,pad=0.35", facecolor="#2A6EBB",
                   edgecolor="#1a4a88", alpha=0.92))

# =========================================================================
# Row 0 — Infectious time series
# =========================================================================
ts_titles = [
    "Biweekly (SIR, 14-day ticks)",
    "Compartmental (SEIR, daily ticks)",
    "Agent-Based Model (SEIR, daily ticks)",
]
for i, key in enumerate(MODELS):
    r, col, ax = results[key], COLORS[key], ax_ts[i]
    ax.plot(r["t"], r["I"], color=col, lw=0.7, alpha=0.88)
    ax.set_xlim(0, YEARS)
    ax.set_ylim(bottom=0)
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{int(x):,}"))
    ax.set_xlabel("Year", fontsize=8)
    ax.set_ylabel("Infectious", fontsize=8)
    ax.tick_params(labelsize=7.5)
    ax.grid(True, alpha=0.25, lw=0.5)
    ax.set_facecolor("#F5F5F5")
    ax.set_title(ts_titles[i], fontsize=8.5, fontweight="bold", color=col, pad=4)
    ax.axvspan(0, 3, alpha=0.08, color="gray")
    ylim_top = ax.get_ylim()[1]
    ax.text(1.5, ylim_top * 0.90, "burn-in", ha="center", fontsize=6.5, color="gray")
    # mean line
    mean_I = np.mean(r["I"][3 * r["tpy"]:])
    ax.axhline(mean_I, color=col, lw=0.9, ls=":", alpha=0.65)
    ax.text(YEARS * 0.97, mean_I * 1.04, f"μ={mean_I:.0f}",
            ha="right", fontsize=6.5, color=col, alpha=0.85)

# =========================================================================
# Row 1 — Annual peak bars
# =========================================================================
for i, key in enumerate(MODELS):
    r, col, ax = results[key], COLORS[key], ax_pk[i]
    pk  = r["peaks"]
    yrs = np.arange(len(pk)) + 0.5
    bars = ax.bar(yrs, pk, width=0.7, color=col, alpha=0.75, edgecolor="none")
    for b in bars[:3]:
        b.set_alpha(0.22)
    ax.axvline(3, color="gray", lw=0.8, ls="--")
    ax.set_xlim(0, YEARS)
    ax.set_ylim(bottom=0)
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{int(x):,}"))
    ax.set_xlabel("Year", fontsize=8)
    ax.set_ylabel("Peak infectious", fontsize=8)
    ax.tick_params(labelsize=7.5)
    ax.grid(True, alpha=0.25, lw=0.5, axis="y")
    ax.set_facecolor("#F5F5F5")
    for y in range(3, YEARS, 2):
        ax.axvspan(y, y + 1, alpha=0.06, color=col)

# =========================================================================
# Row 2 — Biennial ratio per pair
# =========================================================================
for i, key in enumerate(MODELS):
    r, col, ax = results[key], COLORS[key], ax_br[i]
    brs = r["br_series"]
    pair_centres = np.arange(len(brs)) * 2 + 4.0
    ax.bar(pair_centres, brs, width=1.4, color=col, alpha=0.75, edgecolor="none")
    ax.axhline(3.0, color="crimson", lw=1.0, ls="--", label="target (3×)")
    ax.axhline(np.mean(brs), color=col, lw=1.2, ls=":",
               label=f"mean ({np.mean(brs):.1f}×)")
    ax.set_xlim(0, YEARS)
    ax.set_ylim(0, max(10, max(brs) * 1.15))
    ax.set_xlabel("Year (pair centre)", fontsize=8)
    ax.set_ylabel("Biennial ratio", fontsize=8)
    ax.tick_params(labelsize=7.5)
    ax.grid(True, alpha=0.25, lw=0.5, axis="y")
    ax.set_facecolor("#F5F5F5")
    ax.legend(fontsize=6.5, loc="upper right", framealpha=0.7)

# =========================================================================
# Row 3 left — Convergence: mean S/N across models
# =========================================================================
ax_conv.set_facecolor("#F5F5F5")
ax_conv.set_title("Calibration Convergence\n(mean susceptible fraction S/N)",
                  fontsize=8.5, fontweight="bold", color="#333", pad=5)
sn_vals = [cal[k]["mean_S_N"] for k in MODELS]
bars_sn = ax_conv.bar(MODELS, sn_vals,
                      color=[COLORS[k] for k in MODELS],
                      alpha=0.82, edgecolor="none", width=0.5)
ax_conv.axhline(0.117, color="crimson", lw=1.3, ls="--", label="target S/N = 0.117", zorder=3)
ax_conv.set_ylim(0.100, 0.135)
ax_conv.set_ylabel("Mean S/N  (post burn-in)", fontsize=8)
ax_conv.tick_params(labelsize=8.5)
ax_conv.grid(True, alpha=0.25, lw=0.5, axis="y")
for bar, val in zip(bars_sn, sn_vals):
    ax_conv.text(bar.get_x() + bar.get_width() / 2, val + 0.0008,
                 f"{val:.4f}", ha="center", fontsize=8, fontweight="bold")
ax_conv.legend(fontsize=7.5, framealpha=0.8)
# Convergence annotation
ax_conv.text(0.5, 0.08, "All three models converge\nto within ±0.002 of target",
             ha="center", va="bottom", fontsize=7, color="#333", style="italic",
             transform=ax_conv.transAxes,
             bbox=dict(boxstyle="round,pad=0.25", facecolor="white",
                       edgecolor="#ccc", alpha=0.85))

# =========================================================================
# Row 3 centre — Divergence: biennial ratio comparison
# =========================================================================
ax_div.set_facecolor("#F5F5F5")
ax_div.set_title("Valid Model Divergence\n(validation biennial ratio)",
                 fontsize=8.5, fontweight="bold", color="#333", pad=5)
br_vals = [cal[k]["validation_mean_br"] for k in MODELS]
bars_br = ax_div.bar(MODELS, br_vals,
                     color=[COLORS[k] for k in MODELS],
                     alpha=0.82, edgecolor="none", width=0.5)
ax_div.axhline(3.0, color="crimson", lw=1.3, ls="--", label="min target (3×)", zorder=3)
ax_div.set_ylim(0, max(br_vals) * 1.30)
ax_div.set_ylabel("Mean biennial ratio  (20-yr run)", fontsize=8)
ax_div.tick_params(labelsize=8.5)
ax_div.grid(True, alpha=0.25, lw=0.5, axis="y")
for bar, val in zip(bars_br, br_vals):
    ax_div.text(bar.get_x() + bar.get_width() / 2, val + 0.12,
                f"{val:.1f}×", ha="center", fontsize=8.5, fontweight="bold")
# ABM divergence annotation arrow
abm_xc = bars_br[2].get_x() + bars_br[2].get_width() / 2
ax_div.annotate(
    "Extinction–\nrecolonisation\n(stochastic)",
    xy=(abm_xc, br_vals[2]),
    xytext=(abm_xc + 0.42, br_vals[2] * 0.68),
    fontsize=6.8, color=COLORS["ABM"], fontweight="bold",
    arrowprops=dict(arrowstyle="->", color=COLORS["ABM"], lw=1.0),
    ha="left",
)
ax_div.legend(fontsize=7.5, framealpha=0.8)

# =========================================================================
# Row 3 right — Optuna calibration summary
# =========================================================================
ax_cal.set_axis_off()
ax_cal.set_title("Optuna Calibration\nSummary", fontsize=8.5, fontweight="bold",
                 color="#333", pad=5)
# background
ax_cal.add_patch(FancyBboxPatch((0.0, 0.0), 1.0, 1.0,
                                boxstyle="round,pad=0.02",
                                facecolor="#EEF3FA", edgecolor="#B0C4DE",
                                linewidth=0.8,
                                transform=ax_cal.transAxes, zorder=0))

cal_content = [
    ("Optimizer",        "Optuna — TPE sampler"),
    ("Loss",             "S/N error  +  biennial-ratio\npenalty  +  off-yr floor"),
    ("Target S/N",       "0.117   (eff. R₀ ≈ 8.5)"),
    ("Target BR",        "≥ 3.0×"),
    (None, None),
    ("Model", "Trials   β search       imp. search"),
    ("BWK",  "200      [0.3, 1.5]    [0.05, 2.0]"),
    ("CMP",  "200      [0.5, 1.5]    [0.05, 2.0]"),
    ("ABM",  " 75      [0.5, 1.5]    [0.05, 2.0]"),
    (None, None),
    ("Warm-start",  "ABM seeded from CMP best params"),
    ("Two-phase",   "ABM: 10-yr search → 20-yr validate"),
]

y = 0.95
dy_normal = 0.083
dy_gap    = 0.030

for label, val in cal_content:
    if label is None:
        y -= dy_gap
        continue
    is_header_row = (label == "Model")
    is_model_row  = (label in MODELS)
    col = COLORS.get(label, "#555")
    if is_header_row:
        ax_cal.text(0.04, y, val, transform=ax_cal.transAxes,
                    fontsize=6.8, va="top", color="#333", fontweight="bold",
                    family="monospace")
        y -= dy_normal
        continue
    if is_model_row:
        ax_cal.text(0.04, y, label, transform=ax_cal.transAxes,
                    fontsize=7.2, va="top", color=col, fontweight="bold",
                    family="monospace")
        ax_cal.text(0.22, y, val, transform=ax_cal.transAxes,
                    fontsize=6.8, va="top", color="#333", family="monospace")
    else:
        ax_cal.text(0.04, y, f"{label}:", transform=ax_cal.transAxes,
                    fontsize=7.2, va="top", color="#555", fontweight="bold")
        ax_cal.text(0.04, y - 0.042, val, transform=ax_cal.transAxes,
                    fontsize=6.8, va="top", color="#222", linespacing=1.4)
        y -= dy_normal * 0.55
    y -= dy_normal

# =========================================================================
# Row 4 — Parameter table
# =========================================================================
ax_tbl.set_axis_off()

headers = ["Model", "Time step", "β (calibrated)", "Importation\n(/1k/yr)",
           "Mean S/N", "Val. biennial\nratio", "Epidemiological character"]
rows = [
    ["Biweekly (BWK)", "14 days (SIR)",
     f"{cal['BWK']['beta']:.3f}",
     f"{cal['BWK']['importation_rate']:.3f}",
     f"{cal['BWK']['mean_S_N']:.4f}",
     f"{cal['BWK']['validation_mean_br']:.1f}×",
     "Regular alternating-year cycles"],
    ["Compartmental (CMP)", "1 day (SEIR)",
     f"{cal['CMP']['beta']:.3f}",
     f"{cal['CMP']['importation_rate']:.3f}",
     f"{cal['CMP']['mean_S_N']:.4f}",
     f"{cal['CMP']['validation_mean_br']:.1f}×",
     "Regular alternating-year cycles"],
    ["Agent-Based (ABM)", "1 day (SEIR)",
     f"{cal['ABM']['beta']:.3f}",
     f"{cal['ABM']['importation_rate']:.3f}",
     f"{cal['ABM']['mean_S_N']:.4f}",
     f"{cal['ABM']['validation_mean_br']:.1f}×",
     "Extinction–recolonisation  ✦"],
]

col_widths = [0.175, 0.130, 0.110, 0.115, 0.090, 0.110, 0.255]
col_x  = np.cumsum([0.0] + col_widths[:-1]) + 0.01
row_y  = [0.74, 0.46, 0.18]
header_y = 0.96
model_colors = [COLORS["BWK"], COLORS["CMP"], COLORS["ABM"]]

for j, (h, x) in enumerate(zip(headers, col_x)):
    ax_tbl.text(x, header_y, h, fontsize=7.5, fontweight="bold", color="#222",
                va="top", ha="left", transform=ax_tbl.transAxes)
ax_tbl.axhline(0.88, color="#aaa", lw=0.8)

for ri, (row, y, mc) in enumerate(zip(rows, row_y, model_colors)):
    ax_tbl.add_patch(FancyBboxPatch(
        (0.005, y - 0.175), 0.99, 0.255,
        boxstyle="round,pad=0.01",
        facecolor=mc, alpha=0.07, edgecolor="none",
        transform=ax_tbl.transAxes, zorder=0))
    for j, (val, x) in enumerate(zip(row, col_x)):
        ax_tbl.text(x, y, val,
                    fontsize=7.5, va="top", ha="left",
                    color=mc if j == 0 else "#222",
                    fontweight="bold" if j == 0 else "normal",
                    transform=ax_tbl.transAxes)

ax_tbl.axhline(0.0, color="#ddd", lw=0.5)
ax_tbl.text(0.5, -0.10,
            "✦  ABM off-year troughs approach zero — stochastic local extinction then importation-seeded recolonisation.",
            ha="center", va="top", fontsize=7, color=COLORS["ABM"], style="italic",
            transform=ax_tbl.transAxes)

# =========================================================================
# Row labels (rotated, left margin)
# =========================================================================
for y_pos, label in [(0.840, "Infectious\ntime series"),
                     (0.675, "Annual\npeak I"),
                     (0.510, "Biennial\nratio")]:
    fig.text(0.006, y_pos, label, va="center", ha="left",
             fontsize=8, color="#555", rotation=90,
             bbox=dict(boxstyle="round,pad=0.3", facecolor="#eee", edgecolor="none"))

# =========================================================================
# Caption
# =========================================================================
caption = (
    "Three laser-measles model types independently calibrated with Optuna (200/200/75 trials for BWK/CMP/ABM) "
    "to shared targets: mean S/N ≈ 0.117 (eff. R₀ ≈ 8.5) and biennial ratio ≥ 3×. "
    "API patterns were discovered interactively via the jenner-measles-mcp-beta MCP service. "
    "Convergence panel (row 4, left): all three models land within ±0.002 of the S/N target — validating the calibration. "
    "Divergence panel (row 4, centre): BWK and CMP exhibit regular deterministic biennial cycling driven by "
    "susceptible replenishment; the ABM produces qualitatively different extinction–recolonisation dynamics "
    "where stochastic effects drive off-year troughs to near-zero, with re-seeding from low importation pressure. "
    "This divergence is scientifically meaningful, not a calibration failure."
)
fig.text(0.5, 0.014, caption,
         ha="center", va="bottom", fontsize=7.3, color="#444",
         transform=fig.transFigure, linespacing=1.5,
         bbox=dict(boxstyle="round,pad=0.4", facecolor="#eee",
                   edgecolor="#ccc", alpha=0.7))

# =========================================================================
# Save
# =========================================================================
plt.savefig(
    "/home/jbloedow/LASER/laser-mcp/workspace/2026-03-18/biennial_writeup.png",
    dpi=180, bbox_inches="tight", facecolor=fig.get_facecolor(),
)
print("Saved → workspace/2026-03-18/biennial_writeup.png")
