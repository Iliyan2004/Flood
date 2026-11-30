import json, os, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
H = os.path.dirname(os.path.abspath(__file__)); OUT = f"{H}/figures"; R = json.load(open(f"{H}/work/cases.json"))
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False, "savefig.dpi": 300})
ok = {k: v for k, v in R.items() if "error" not in v}
with open(f"{H}/table_cases.md", "w") as f:
    f.write("| Case | Pre / post scenes | Post dates | Threshold dB | S1 km2 | GFM km2 | Scored km2 | CSI | POD | FAR |\n|" + "---|" * 10 + "\n")
    for k, v in ok.items():
        a = v["s1_vs_gfm"]; f.write(f"| {k} | {v['n_pre']} / {v['n_post']} | {', '.join(v['post_dates'])} | {v['threshold_db']} | {a['model_km2']} | {a['ref_km2']} | {a['scored_km2']} | {a['CSI']} | {a['POD']} | {a['FAR']} |\n")
    f.write("\n**Against UNOSAT VIIRS (14-20 Nov 2022, cloud-free cells)**\n\n| Case | Product | Product km2 | VIIRS km2 | CSI | POD | FAR |\n|---|---|---|---|---|---|---|\n")
    for k, v in ok.items():
        if "s1_vs_viirs" in v:
            for lab, key in (("Own S1", "s1_vs_viirs"), ("GFM", "gfm_vs_viirs"), ("Flood everything", "floodeverything_vs_viirs")):
                a = v[key]; f.write(f"| {k} | {lab} | {a['model_km2']} | {a['ref_km2']} | {a['CSI']} | {a['POD']} | {a['FAR']} |\n")
    for k, v in R.items():
        if "error" in v: f.write(f"\nNot scored: {k}: {v['error']}\n")
names = list(ok); fig, ax = plt.subplots(figsize=(7, 3)); x = np.arange(len(names))
ax.bar(x, [ok[k]["s1_vs_gfm"]["CSI"] for k in names], color=["#c0504d" if ok[k]["threshold_db"] >= -15.0 else "#1f5f8b" for k in names])
ax.set_xticks(x, names, rotation=40, ha="right", fontsize=7); ax.set_ylabel("CSI, own S1 vs GFM"); ax.set_ylim(0, 1)
ax.set_title("red: threshold clamped at -15 dB (Otsu split not found)", fontsize=7); fig.tight_layout(); fig.savefig(f"{OUT}/fig1_s1_vs_gfm.png"); plt.close()
vi = [k for k in names if "s1_vs_viirs" in ok[k]]
fig, ax = plt.subplots(figsize=(5, 3)); x = np.arange(len(vi)); w = .27
for i, (lab, key, c) in enumerate((("Own S1", "s1_vs_viirs", "#1f5f8b"), ("GFM", "gfm_vs_viirs", "#8bb8d6"), ("Flood everything", "floodeverything_vs_viirs", "#999"))):
    ax.bar(x + (i - 1) * w, [ok[k][key]["CSI"] for k in vi], w, label=lab, color=c)
ax.set_xticks(x, vi, fontsize=7); ax.set_ylabel("CSI vs UNOSAT VIIRS"); ax.legend(frameon=False, fontsize=7); fig.tight_layout(); fig.savefig(f"{OUT}/fig2_vs_viirs.png"); plt.close()
for k in ("sindh_A_aug22", "sindh_A_nov22", "sindh_B_nov22"):
    p = f"{H}/work/cases/{k}.npz"
    if not os.path.exists(p): continue
    z = np.load(p); lay = [("Own Sentinel-1", z["s1"]), ("Copernicus GFM", z["gfm"])] + ([("UNOSAT VIIRS", z["viirs"])] if "viirs" in z else [])
    fig, axs = plt.subplots(1, len(lay), figsize=(3 * len(lay), 3.1))
    for ax, (t, a) in zip(axs, lay):
        img = np.ones(a.shape + (3,)); img[z["perm"]] = (.15, .2, .45); img[a] = (.12, .43, 1); ax.imshow(img); ax.set_title(t, fontsize=8); ax.axis("off")
    fig.suptitle(k, fontsize=8); fig.tight_layout(); fig.savefig(f"{OUT}/map_{k}.png"); plt.close()
print(open(f"{H}/table_cases.md").read())
