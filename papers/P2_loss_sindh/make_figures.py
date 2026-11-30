"""Figures and tables for paper 2 (building-footprint vs LitPop loss estimation, Sindh 2022). Reads studies/loss_validation."""
import json, os, numpy as np, rasterio, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
from scipy.stats import spearmanr, pearsonr
S = os.path.expanduser("~/flood/studies/loss_validation"); OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "figures")
plt.rcParams.update({"font.size": 9, "font.family": "DejaVu Sans", "axes.spines.top": False, "axes.spines.right": False, "savefig.dpi": 300})
sf = json.load(open(f"{S}/sailab_final.json")); cl = json.load(open(f"{S}/climada_result.json"))
D = sf["districts"]; names = [n for n in D if D[n]["pdma_houses_damaged"] is not None and n in cl["district"]]
pd_ = np.array([D[n]["pdma_houses_damaged"] for n in names], float); pf = np.array([D[n]["pdma_fully"] for n in names], float)
wet = np.array([D[n]["buildings_wet"] for n in names], float); sl = np.array([D[n]["loss_usd_new"] for n in names])
cn = np.array([cl["district"][n]["loss_usd_nearest"] for n in names]); cm = np.array([cl["district"][n]["loss_usd_cell_mean"] for n in names])
rows = []
for lab, v in [("SAILAB buildings in water", wet), ("SAILAB loss", sl), ("CLIMADA loss (nearest)", cn), ("CLIMADA loss (cell mean)", cm)]:
    rows.append((lab, spearmanr(v, pd_)[0], spearmanr(v, pf)[0], pearsonr(v, pd_)[0]))
with open(os.path.join(OUT, "..", "table_agreement.md"), "w") as f:
    f.write(f"n = {len(names)} districts\n\n| Estimate | Spearman vs damaged | Spearman vs fully destroyed | Pearson vs damaged |\n|---|---|---|---|\n")
    for r in rows: f.write(f"| {r[0]} | {r[1]:.3f} | {r[2]:.3f} | {r[3]:.3f} |\n")
    f.write("\n| District | Buildings | Buildings in water | SAILAB loss (US$ 2010) | CLIMADA nearest | CLIMADA cell mean | PDMA damaged | PDMA fully |\n|---|---|---|---|---|---|---|---|\n")
    for n in sorted(names, key=lambda n: -D[n]["pdma_houses_damaged"]):
        f.write(f"| {n} | {D[n]['buildings']:,} | {D[n]['buildings_wet']:,} | {D[n]['loss_usd_new']:,.0f} | {cl['district'][n]['loss_usd_nearest']:,.0f} | {cl['district'][n]['loss_usd_cell_mean']:,.0f} | {D[n]['pdma_houses_damaged']:,} | {D[n]['pdma_fully']:,} |\n")
# Fig 1: hazard map
with rasterio.open(f"{S}/hazard_final_depth_100m.tif") as s:
    dep = s.read(1, out_shape=(s.height // 5, s.width // 5)).astype(float); b = s.bounds
dep[dep <= 0] = np.nan
fig, ax = plt.subplots(figsize=(5.2, 5.6))
im = ax.imshow(dep, extent=(b.left/1e3, b.right/1e3, b.bottom/1e3, b.top/1e3), cmap="Blues", vmin=0, vmax=1.5)
ax.set_xlabel("Easting (km, UTM 42N)"); ax.set_ylabel("Northing (km)"); ax.set_title("Observed flood depth, 25 Aug-15 Sep 2022")
plt.colorbar(im, ax=ax, shrink=0.7, label="Depth (m)"); fig.tight_layout(); fig.savefig(f"{OUT}/fig1_hazard_map.png"); plt.close()
# Fig 2: scatter
fig, axs = plt.subplots(1, 3, figsize=(10, 3.4))
for ax, v, lab, r in zip(axs, [wet, sl / 1e6, cn / 1e6], ["Buildings in water (SAILAB)", "SAILAB loss (US$ M, 2010)", "CLIMADA loss, nearest (US$ M)"], rows[:3]):
    ax.scatter(pd_ / 1e3, np.maximum(v, 1e-3), s=18, c="#1f5f8b"); ax.set_yscale("log")
    ax.set_xlabel("PDMA houses damaged (thousand)"); ax.set_ylabel(lab); ax.set_title(f"Spearman {r[1]:.2f}", fontsize=9)
fig.tight_layout(); fig.savefig(f"{OUT}/fig2_district_scatter.png"); plt.close()
# Fig 3: rank agreement bars
fig, ax = plt.subplots(figsize=(5.5, 2.8)); y = np.arange(len(rows))
ax.barh(y - 0.2, [r[1] for r in rows], 0.4, label="vs damaged", color="#1f5f8b"); ax.barh(y + 0.2, [r[2] for r in rows], 0.4, label="vs fully destroyed", color="#8bb8d6")
ax.set_yticks(y, [r[0] for r in rows]); ax.invert_yaxis(); ax.set_xlabel("Spearman rank correlation (23 districts)"); ax.set_xlim(0, 1); ax.legend(frameon=False, fontsize=8)
fig.tight_layout(); fig.savefig(f"{OUT}/fig3_rank_agreement.png"); plt.close()
# Fig 4: damage curves old vs published
old = {"Residential": ([0,.5,1,1.5,2,3,4,5,6], [0,.30,.45,.55,.62,.72,.80,.86,.90]), "Agriculture": ([0,.5,1,1.5,2,3], [0,.30,.55,.70,.80,.95])}
new = {"Residential": ([0,.05,.5,1,1.5,2,3,4,5,6], [0,0,.327,.494,.617,.721,.870,.931,.984,1]), "Agriculture": ([0,.05,.5,1,1.5,2,3,4,5,6], [0,0,.135,.370,.524,.558,.660,.834,.988,1])}
fig, axs = plt.subplots(1, 2, figsize=(7, 2.8))
for ax, k in zip(axs, old):
    ax.plot(*new[k], "-o", ms=3, c="#1f5f8b", label="Huizinga et al. (2017), Asia"); ax.plot(*old[k], "--s", ms=3, c="#c0504d", label="Previous SAILAB values")
    ax.set_title(k); ax.set_xlabel("Water depth (m)"); ax.set_ylabel("Damage fraction"); ax.set_ylim(0, 1.05)
axs[0].legend(frameon=False, fontsize=7); fig.tight_layout(); fig.savefig(f"{OUT}/fig4_damage_curves.png"); plt.close()
# Fig 5: totals
fig, ax = plt.subplots(figsize=(5, 2.6))
lab = ["SAILAB\n(2022 US$)", "CLIMADA\nnearest", "CLIMADA\ncell mean", "Reported\n(PDNA, Sindh)"]
val = [sf["totals"]["loss_usd2010_new"] * 1.3 / 1e9, cl["total_loss_usd_nearest"] / 1e9, cl["total_loss_usd_cell_mean"] / 1e9, 3.4]
ax.bar(lab, val, color=["#1f5f8b", "#8bb8d6", "#8bb8d6", "#555"]); ax.set_ylabel("Housing loss (US$ bn)")
for i, v in enumerate(val): ax.text(i, v + 0.05, f"{v:.2f}", ha="center", fontsize=8)
fig.tight_layout(); fig.savefig(f"{OUT}/fig5_totals.png"); plt.close()
print(rows, len(names))
