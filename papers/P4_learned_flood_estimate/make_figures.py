import json, os, sys, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
H = os.path.dirname(os.path.abspath(__file__)); OUT = f"{H}/figures"
rep = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/flood/surrogate/pilot2_report.json"); R = json.load(open(rep)); P = R["per_sample"]
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False, "savefig.dpi": 300})
su = np.array([p["surrogate"]["csi"] for p in P]); ins = np.array([p["instant"]["csi"] for p in P]); rain = np.array([p["rain"] for p in P]); dur = np.array([p["dur"] for p in P]); wet = np.array([p["truth_wet_pct"] for p in P])
fig, ax = plt.subplots(figsize=(3.8, 3.6)); ax.scatter(ins, su, s=12, c=np.log10(wet + .1), cmap="viridis"); ax.plot([0, 1], [0, 1], "k--", lw=.7)
ax.set_xlabel("CSI, terrain-based Instant"); ax.set_ylabel("CSI, U-Net"); ax.set_title(f"{(su > ins).mean()*100:.0f}% of {len(P)} held-out windows above the line", fontsize=8)
fig.tight_layout(); fig.savefig(f"{OUT}/fig1_csi_scatter.png"); plt.close()
fig, axs = plt.subplots(1, 2, figsize=(7, 2.8))
axs[0].scatter(rain * dur, su - ins, s=10, c="#1f5f8b"); axs[0].axhline(0, c="k", lw=.6); axs[0].set_xscale("log"); axs[0].set_xlabel("Storm total (mm)"); axs[0].set_ylabel("CSI gain (U-Net - Instant)")
axs[1].scatter(wet, su - ins, s=10, c="#1f5f8b"); axs[1].axhline(0, c="k", lw=.6); axs[1].set_xscale("log"); axs[1].set_xlabel("Truth flooded share of window (%)")
fig.tight_layout(); fig.savefig(f"{OUT}/fig2_gain_vs_storm.png"); plt.close()
ar_s = np.array([p["surrogate"]["area_ratio"] for p in P]); ar_i = np.array([p["instant"]["area_ratio"] for p in P])
fig, ax = plt.subplots(figsize=(4.5, 2.8)); b = np.logspace(-1, 1.5, 30)
ax.hist(ar_i, b, alpha=.6, label="Instant", color="#c0504d"); ax.hist(ar_s, b, alpha=.6, label="U-Net", color="#1f5f8b"); ax.set_xscale("log"); ax.axvline(1, c="k", lw=.7)
ax.set_xlabel("Predicted / true flooded area"); ax.set_ylabel("Windows"); ax.legend(frameon=False); fig.tight_layout(); fig.savefig(f"{OUT}/fig3_area_ratio.png"); plt.close()
lo = wet < np.median(wet)
st = {"n": len(P), "rain_mm_hr_range": [round(rain.min(), 1), round(rain.max(), 1)], "dur_h_range": [round(dur.min(), 2), round(dur.max(), 2)], "truth_wet_pct_median": round(float(np.median(wet)), 2),
      "gain_low_wet_half": round(float((su - ins)[lo].mean()), 3), "gain_high_wet_half": round(float((su - ins)[~lo].mean()), 3),
      "share_better": round(float((su > ins).mean()), 3), "summary": {k: R[k] for k in ("n_train", "n_heldout", "epochs", "surrogate", "instant", "csi_gain_mean", "csi_gain_ci95")}}
json.dump(st, open(f"{H}/results.json", "w"), indent=1, default=float); print(json.dumps(st, default=float))
