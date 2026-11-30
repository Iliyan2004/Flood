"""Melt model on the Danyor upstream basin, 1980-1982, defaults and Hunza-calibrated; compare to GRDC 2335100."""
import json, os, sys, numpy as np
sys.path.insert(0, os.path.expanduser("~/flood")); import melt_hydrograph_utils as m
W = os.path.dirname(os.path.abspath(__file__)); g = json.load(open(f"{W}/danyor_basin.geojson"))
obs = {}
for l in open(os.path.expanduser("~/flood/global_data/grdc/2335100_Q_Day.Cmd.txt"), encoding="latin-1"):
    if l[:2] in ("19", "20"):
        d, _, v = l.split(";"); v = float(v)
        if v >= 0: obs[d] = v
out = {}
for lab, ex in [("defaults", {}), ("hunza_calibrated", {"temp_bias_c": -2.0, "precip_correction": 0.5, "ddf_snow": 7.0, "ddf_ice": 16.0})]:
    r = m.run_for_geometry(g, "1979-10-01", "1982-12-31", params_extra=ex or None)
    sim = dict(zip(r["dates"], r["q_m3s"])); days = sorted(d for d in obs if d in sim and d >= "1980-01-01")
    o = np.array([obs[d] for d in days]); s = np.array([sim[d] for d in days]); ms = np.array([d[5:7] in ("04","05","06","07","08","09") for d in days])
    def sk(o, s):
        r_ = np.corrcoef(o, s)[0, 1]; a = s.std() / o.std(); b = s.mean() / o.mean()
        return {"n": int(len(o)), "nse": round(float(1 - ((s-o)**2).sum() / ((o-o.mean())**2).sum()), 3), "kge": round(float(1 - np.sqrt((r_-1)**2 + (a-1)**2 + (b-1)**2)), 3),
                "r": round(float(r_), 3), "bias_pct": round(float((b-1)*100), 1), "obs_mean": round(float(o.mean()), 1), "sim_mean": round(float(s.mean()), 1),
                "obs_peak": round(float(o.max()), 0), "sim_peak": round(float(s.max()), 0)}
    out[lab] = {"all": sk(o, s), "melt_season": sk(o[ms], s[ms]), "mass_balance": r.get("glacier_mass_balance_m_we_yr"), "meta": r.get("meta", {}).get("grid") if isinstance(r.get("meta"), dict) else None,
                "days": days, "obs": o.tolist(), "sim": s.tolist()}
    print(lab, out[lab]["all"], out[lab]["melt_season"], out[lab]["mass_balance"], flush=True)
json.dump(out, open(f"{W}/grdc_result.json", "w"))
