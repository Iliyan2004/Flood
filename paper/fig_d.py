import sys, os, json, numpy as np
sys.path.insert(0, os.path.expanduser("~/flood/paper"))
from figstyle import *
import content4 as c4
D = os.path.expanduser("~/flood/paper/data")
def fig_sens():
    raw = json.load(open(f"{D}/sensitivity.json")); t = c4.sens_table(raw)
    names = list(t); vals = [t[k]["csi"] for k in names]
    fig, ax = plt.subplots(figsize=(6.6, 3.1))
    cols = [C["sailab"] if k == "base" else ("#6b8fb8" if not k.startswith(("dem", "open", "window")) else "#8a5a9e") for k in names]
    y = np.arange(len(names))[::-1]
    ax.barh(y, vals, color=cols, height=0.66)
    for yy, v in zip(y, vals): ax.text(v + 0.004, yy, f"{v:.3f}", va="center", fontsize=7)
    ax.axvline(0.5, color=C["soft"], ls=":", lw=1); ax.axvline(t["base"]["csi"], color=C["sailab"], ls="--", lw=0.8)
    ax.set_yticks(y); ax.set_yticklabels([c4.LABELS[k].split(" (")[0] for k in names], fontsize=7.4)
    ax.set_xlim(0.2, max(0.62, max(vals) + 0.05)); ax.set_xlabel("mean CSI over the areas (wet above 5 cm)"); ax.tick_params(axis="y", length=0)
    fig.savefig(f"{FIG}/fig_sens.png"); plt.close(fig)
def fig_case():
    c = json.load(open(f"{D}/case_study.json")); rps = c["rps"]
    names = ["baseline"] + list(c["options"]); labels = ["Baseline"] + [c["options"][k]["label"] for k in c["options"]]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.2, 3.0))
    w = 0.8 / len(names); x = np.arange(len(rps))
    for i, k in enumerate(names):
        vals = [(c["baseline"] if k == "baseline" else c["options"][k]["by_rp"])[str(r)]["loss_pkr"] / 1e9 for r in rps]
        a1.bar(x + (i - (len(names) - 1) / 2) * w, vals, w, label=labels[i])
    a1.set_xticks(x, [f"{r}-yr" for r in rps]); a1.set_ylabel("Building loss (Rs bn)"); a1.set_ylim(0, a1.get_ylim()[1] * 1.5); a1.legend(fontsize=6.5, frameon=False, ncol=2, loc="upper left")
    d = [(c["aal"]["baseline"] - c["aal"][k]) / 1e6 for k in c["options"]]
    a2.barh(range(len(d))[::-1], d, color=["#2f7d5b" if v > 0 else "#b5473a" for v in d])
    a2.set_yticks(range(len(d))[::-1], labels[1:], fontsize=7); a2.axvline(0, color="k", lw=0.6); a2.set_xlabel("AAL reduction (Rs M/yr)")
    fig.tight_layout(); fig.savefig(f"{FIG}/fig_case.png"); plt.close(fig)
if __name__ == "__main__":
    fig_case()
    fig_sens(); print("ok")
