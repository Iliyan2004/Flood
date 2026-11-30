import json, os, numpy as np, matplotlib, datetime as dt
matplotlib.use("Agg"); import matplotlib.pyplot as plt
H = os.path.dirname(os.path.abspath(__file__)); OUT = f"{H}/figures"; R = json.load(open(f"{H}/work/grdc_result.json"))
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False, "savefig.dpi": 300})
days = [dt.date.fromisoformat(d) for d in R["defaults"]["days"]]; o = np.array(R["defaults"]["obs"])
fig, ax = plt.subplots(figsize=(7.5, 3)); ax.plot(days, o, c="k", lw=1, label="GRDC 2335100 Danyor Bridge (observed)")
ax.plot(days, R["defaults"]["sim"], c="#1f5f8b", lw=.9, label="Model, default parameters")
ax.plot(days, R["hunza_calibrated"]["sim"], c="#c0504d", lw=.9, ls="--", label="Model, Hunza-headwater calibration")
ax.set_ylabel("Discharge (m$^3$ s$^{-1}$)"); ax.legend(frameon=False, fontsize=7); fig.tight_layout(); fig.savefig(f"{OUT}/fig1_grdc_hydrograph.png"); plt.close()
fig, axs = plt.subplots(1, 2, figsize=(6.5, 3))
for ax, k, c in zip(axs, ["defaults", "hunza_calibrated"], ["#1f5f8b", "#c0504d"]):
    s = np.array(R[k]["sim"]); ax.scatter(o, s, s=4, c=c, alpha=.5); m = max(o.max(), s.max()); ax.plot([0, m], [0, m], "k--", lw=.7)
    a = R[k]["all"]; ax.set_title(f"{k.replace('_',' ')}: NSE {a['nse']}, KGE {a['kge']}", fontsize=8); ax.set_xlabel("Observed (m$^3$/s)"); ax.set_ylabel("Simulated (m$^3$/s)")
fig.tight_layout(); fig.savefig(f"{OUT}/fig2_grdc_scatter.png"); plt.close()
# monthly climatology
mon = np.array([d.month for d in days])
fig, ax = plt.subplots(figsize=(5, 3)); ms = range(1, 13)
ax.plot(ms, [o[mon == m].mean() for m in ms], "k-o", ms=3, label="Observed")
for k, c in (("defaults", "#1f5f8b"), ("hunza_calibrated", "#c0504d")): s = np.array(R[k]["sim"]); ax.plot(ms, [s[mon == m].mean() for m in ms], "-o", c=c, ms=3, label=k.replace("_", " "))
ax.set_xticks(ms); ax.set_xlabel("Month"); ax.set_ylabel("Mean discharge 1980-82 (m$^3$/s)"); ax.legend(frameon=False, fontsize=7); fig.tight_layout(); fig.savefig(f"{OUT}/fig3_monthly.png"); plt.close()
# GloFAS calibration results (headwater basins; from controlled runs, Oct 2026)
lab = ["Hunza 4080566900\ndefaults", "Hunza\ncalibrated", "4080575700\nbest setting"]; cal = [0.86, 0.95, None]; ho = [0.83, 0.87, 0.14]
fig, ax = plt.subplots(figsize=(5, 2.8)); x = np.arange(3)
ax.bar(x - .2, [c or 0 for c in cal], .4, label="calibration year (Oct24-Oct25)", color="#8bb8d6"); ax.bar(x + .2, ho, .4, label="hold-out year (Oct23-Oct24)", color="#1f5f8b")
ax.set_xticks(x, lab, fontsize=7); ax.set_ylabel("Melt-season KGE vs GloFAS"); ax.axhline(.3, ls=":", c="k", lw=.7); ax.legend(frameon=False, fontsize=7)
fig.tight_layout(); fig.savefig(f"{OUT}/fig4_glofas_calibration.png"); plt.close()
with open(f"{H}/table_grdc.md", "w") as f:
    f.write("| Run | Period | n days | NSE | KGE | r | Bias % | Obs mean | Sim mean | Obs peak | Sim peak | Glacier MB (m w.e./yr) |\n|" + "---|" * 12 + "\n")
    for k in ("defaults", "hunza_calibrated"):
        for per in ("all", "melt_season"):
            a = R[k][per]; f.write(f"| {k} | {per} | {a['n']} | {a['nse']} | {a['kge']} | {a['r']} | {a['bias_pct']} | {a['obs_mean']} | {a['sim_mean']} | {a['obs_peak']} | {a['sim_peak']} | {R[k]['mass_balance']} |\n")
print(open(f"{H}/table_grdc.md").read())
