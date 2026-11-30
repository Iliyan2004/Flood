"""Figures/tables for paper 3 (GPU LISFLOOD-FP reliability fixes + multi-model study). Reads the comparison JSON + scaling.json;
numbers from controlled solver experiments (recorded in CLAUDE.md, Oct-Nov 2026) are entered below with their source."""
import json, os, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "figures"); MC = os.path.expanduser("~/sailab-plugin/model_comparison")
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False, "savefig.dpi": 300})
R = json.load(open(f"{MC}/results_all.json")); areas = list(R)
models = ["SAILAB (LISFLOOD-FP ACC)", "ANUGA", "TELEMAC-2D", "SFINCS", "Flood everything", "Lowest terrain (oracle fraction)"]
# table of contingency scores
with open(os.path.join(OUT, "..", "table_scores.md"), "w") as f:
    f.write("| Area | Model | CSI | POD | FAR | F1 | Hits | Misses | False alarms | Correct neg. | Wet/observed ratio | Run time (s) | Max depth (m) |\n|" + "---|" * 13 + "\n")
    for a in areas:
        for m in models:
            r = R[a].get(m)
            if r: f.write(f"| {a} | {m} | {r['CSI']:.3f} | {r['POD']:.3f} | {r['FAR']:.3f} | {r['F1']:.3f} | {r['hits']:,} | {r['misses']:,} | {r['false_alarms']:,} | {r['correct_neg']:,} | {r['area_ratio']:.2f} | {r.get('runtime_s','')} | {r.get('max_depth_m','')} |\n")
# Fig 1 CSI by area
fig, ax = plt.subplots(figsize=(7, 3)); w = 0.13; x = np.arange(len(areas))
for i, m in enumerate(models):
    ax.bar(x + (i - 2.5) * w, [R[a][m]["CSI"] if m in R[a] else np.nan for a in areas], w, label=m.replace(" (oracle fraction)", "*"))
ax.set_xticks(x, [a.replace("_", " ") for a in areas]); ax.set_ylabel("CSI (5 cm cut-off)"); ax.set_ylim(0.3, 0.6); ax.legend(fontsize=6.5, ncol=3, frameon=False)
fig.tight_layout(); fig.savefig(f"{OUT}/fig1_csi_by_area.png"); plt.close()
# Fig 2 CSI vs cut-off (study.py values)
cut = [5, 10, 20, 30, 50]; C = {"SAILAB": [0.504, 0.489, 0.397, 0.299, 0.155], "ANUGA": [0.503, 0.481, 0.382, 0.285, 0.153],
     "SFINCS": [0.500, 0.493, 0.411, 0.296, 0.136], "TELEMAC-2D": [0.497, 0.462, 0.353, 0.263, 0.134], "Flood everything": [0.5] * 5}
fig, ax = plt.subplots(figsize=(4.5, 3))
for k, v in C.items(): ax.plot(cut, v, "-o", ms=3, label=k, ls="--" if k == "Flood everything" else "-")
ax.set_xlabel("Wet cut-off depth (cm)"); ax.set_ylabel("Mean CSI (3 areas)"); ax.legend(fontsize=7, frameon=False); fig.tight_layout(); fig.savefig(f"{OUT}/fig2_csi_cutoff.png"); plt.close()
# Fig 3 overlap matrix
names = ["SAILAB", "ANUGA", "TELEMAC-2D", "SFINCS"]; ov = {("SAILAB", "ANUGA"): .94, ("SAILAB", "TELEMAC-2D"): .90, ("SAILAB", "SFINCS"): .82,
      ("ANUGA", "TELEMAC-2D"): .90, ("ANUGA", "SFINCS"): .79, ("SFINCS", "TELEMAC-2D"): .76}
M = np.eye(4)
for (a, b), v in ov.items(): i, j = names.index(a), names.index(b); M[i, j] = M[j, i] = v
fig, ax = plt.subplots(figsize=(3.6, 3.2)); im = ax.imshow(M, vmin=0.7, vmax=1, cmap="Blues")
ax.set_xticks(range(4), names, rotation=30); ax.set_yticks(range(4), names)
for i in range(4):
    for j in range(4): ax.text(j, i, f"{M[i,j]:.2f}", ha="center", va="center", fontsize=8, color="w" if M[i, j] > .9 else "k")
plt.colorbar(im, ax=ax, shrink=.8, label="Wet-mask overlap (CSI between models)"); fig.tight_layout(); fig.savefig(f"{OUT}/fig3_model_overlap.png"); plt.close()
# Fig 4 scaling GPU vs CPU
S = json.load(open(os.path.expanduser("~/flood/paper/data/scaling.json")))["runs"]
fig, ax = plt.subplots(figsize=(4.5, 3))
for dev, c in (("gpu", "#1f5f8b"), ("cpu", "#c0504d")):
    r = sorted([s for s in S if s["device"] == dev and s["ok"]], key=lambda s: s["cells"])
    ax.loglog([s["cells"] for s in r], [s["solver_wall_s"] for s in r], "-o", ms=3, c=c, label=dev.upper())
ax.set_xlabel("Grid cells"); ax.set_ylabel("Solver wall time (s)"); ax.legend(frameon=False); fig.tight_layout(); fig.savefig(f"{OUT}/fig4_scaling.png"); plt.close()
with open(os.path.join(OUT, "..", "table_scaling.md"), "w") as f:
    f.write("| Domain (km) | Cells | Device | Solver s | Total s | Peak RSS MB | Load at start |\n|---|---|---|---|---|---|---|\n")
    for s in sorted(S, key=lambda s: (s["cells"], s["device"])): f.write(f"| {s['km']} | {s['cells']:,} | {s['device']} | {s.get('solver_wall_s')} | {s.get('total_wall_s')} | {s.get('peak_rss_mb')} | {s.get('load_avg_at_start')} |\n")
# Fig 5 steep-terrain timestep bisection (300x300 synthetic, 40 mm/h 2 h; CLAUDE.md "Root-caused and fixed the real steep-terrain instability")
slope = [15, 50, 100, 200]; d5 = [18, 247, 387, 559]; d02 = [0.5, 0.5, 0.5, 0.5]
fig, ax = plt.subplots(figsize=(4.5, 3)); ax.semilogy(slope, d5, "-o", c="#c0504d", label="initial timestep 5.0 s (old default)")
ax.semilogy(slope, d02, "-o", c="#1f5f8b", label="initial timestep <= 0.2 s"); ax.set_xlabel("Terrain slope (%)"); ax.set_ylabel("Max depth (m)")
ax.legend(frameon=False, fontsize=7); fig.tight_layout(); fig.savefig(f"{OUT}/fig5_timestep_bisection.png"); plt.close()
# Fig 6 solver choice on steep real terrain (400x400 crop of GB basin hybas 4080575700)
fig, ax = plt.subplots(figsize=(4.5, 2.8)); lab = ["DG2", "ACC, dt0 0.2 s", "ACC, dt0 5.0 s"]; v = [4.65, 37.54, 140.43]
ax.bar(lab, v, color=["#1f5f8b", "#8bb8d6", "#c0504d"]); ax.set_ylabel("Max depth (m)")
for i, t in enumerate(v): ax.text(i, t + 2, f"{t:.2f}", ha="center", fontsize=8)
fig.tight_layout(); fig.savefig(f"{OUT}/fig6_dg2_vs_acc_steep.png"); plt.close()
print("ok")
