import json, os, sys, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
sys.path.insert(0, os.path.expanduser("~/flood")); import glof_events_utils as ge, glof_utils as gu
H = os.path.dirname(os.path.abspath(__file__)); OUT = f"{H}/figures"; RES = {}
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False, "savefig.dpi": 300})
V = ge.popov_validation(); RES["popov_validation"] = {k: V[k] for k in ("all", "by_type")}; RES["catalogue"] = ge.catalogue_summary()
P = V["points"]; cols = {"Moraine dammed": "#1f5f8b", "Ice dammed": "#c0504d", "Supraglacial": "#e3a33b"}
fig, ax = plt.subplots(figsize=(4.4, 4))
for t, c in cols.items():
    q = [p for p in P if p["type"] == t]; ax.scatter([p["observed_m3s"] for p in q], [p["popov_m3s"] for p in q], s=16, c=c, label=f"{t} (n={len(q)})")
ax.set_xscale("log"); ax.set_yscale("log"); lim = [50, 2e5]; ax.plot(lim, lim, "k--", lw=.7)
for f in (0.1, 10): ax.plot(lim, [l * f for l in lim], "k:", lw=.5)
ax.set_xlabel("Documented peak discharge (m$^3$/s)"); ax.set_ylabel("Popov (1991) estimate (m$^3$/s)"); ax.legend(frameon=False, fontsize=7)
fig.tight_layout(); fig.savefig(f"{OUT}/fig1_popov_vs_observed.png"); plt.close()
fig, ax = plt.subplots(figsize=(4.5, 3))
data = [[p["popov_m3s"] / p["observed_m3s"] for p in P if p["type"] == t] for t in cols]
ax.boxplot(data, tick_labels=[f"{t}\n(n={len(d)})" for t, d in zip(cols, data)]); ax.set_yscale("log"); ax.axhline(1, c="k", lw=.6)
ax.set_ylabel("Popov / documented peak"); fig.tight_layout(); fig.savefig(f"{OUT}/fig2_ratio_by_type.png"); plt.close()
h = gu.outburst_hydrograph(38.987e6, 3737); RES["shishper_hydrograph"] = {k: h[k] for k in h if not isinstance(h[k], list)}
fig, ax = plt.subplots(figsize=(4.5, 2.6)); ax.plot(h["times_hr"], h["q_m3s"], c="#1f5f8b"); ax.set_xlabel("Hours from breach start"); ax.set_ylabel("Release (m$^3$/s)")
ax.set_title("Shishper 2022: 38.99 Mm$^3$, peak 3,737 m$^3$/s", fontsize=8); fig.tight_layout(); fig.savefig(f"{OUT}/fig3_shishper_hydrograph.png"); plt.close()
S = json.load(open(os.path.expanduser("~/flood/studies/loss_validation/glof_shishper_tests.json"))); RES["shishper_tests"] = S
with open(f"{H}/table_points.md", "w") as f:
    f.write("| Lake | Year | Type | Volume (Mm3) | Documented peak (m3/s) | Popov (m3/s) | Ratio |\n|---|---|---|---|---|---|---|\n")
    for p in sorted(P, key=lambda p: (p["type"], p["year"] or 0)):
        f.write(f"| {p['lake']} | {int(p['year']) if p['year'] else ''} | {p['type']} | {p['volume_m3']/1e6:.3f} | {p['observed_m3s']:,.0f} | {p['popov_m3s']:,.0f} | {p['popov_m3s']/p['observed_m3s']:.2f} |\n")
json.dump(RES, open(f"{H}/results.json", "w"), indent=1, default=str); print(json.dumps(RES["catalogue"], default=str)[:800]); print(RES["shishper_hydrograph"])
E = ge.load_events(); pk = E[E.country.astype(str).str.contains("PK|Pakistan", case=False, na=False)].copy()
pk["decade"] = (pk.year // 10 * 10); dec = pk.groupby("decade").size(); typ = pk.lake_type.fillna("unknown").value_counts(); mech = pk.mechanism.fillna("unknown").value_counts().head(8)
RES["pakistan"] = {"n": int(len(pk)), "by_decade": {int(k): int(v) for k, v in dec.items() if k == k}, "by_type": typ.to_dict(), "by_mechanism": mech.to_dict(),
                   "lives_total": float(pk.lives.apply(lambda x: float(x) if str(x).replace('.', '', 1).isdigit() else 0).sum()), "first_year": float(pk.year.min()), "last_year": float(pk.year.max())}
fig, axs = plt.subplots(1, 2, figsize=(7.5, 2.8))
axs[0].bar(dec.index.astype(int).astype(str), dec.values, color="#1f5f8b"); axs[0].set_ylabel("Documented GLOFs, Pakistan"); axs[0].tick_params(axis="x", rotation=60, labelsize=7)
axs[1].barh(typ.index[::-1], typ.values[::-1], color="#8bb8d6"); axs[1].set_xlabel("Events")
fig.tight_layout(); fig.savefig(f"{OUT}/fig4_pakistan_catalogue.png"); plt.close()
json.dump(RES, open(f"{H}/results.json", "w"), indent=1, default=str); print(json.dumps(RES["pakistan"], default=str))
