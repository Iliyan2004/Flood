"""Paper 6 figures: Karachi gauge datum, harmonic tide, return levels, flooded area vs level."""
import json, os, sys, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
sys.path.insert(0, os.path.expanduser("~/flood"))
import tide_utils as tu, coastal_utils as cu, coastal_layers_utils as cl
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "figures"); RES = {}
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False, "savefig.dpi": 300})
C = tu.load_constants(); t, v = tu.read_gauge(); msl = C["msl_above_gauge_zero_m"]
RES["gauge"] = {"hours": int(len(t)), "missing": int(np.isnan(v).sum()), "start": str(t[0]), "end": str(t[-1]), "msl_above_zero_m": msl,
                "mean_daily_range_m": C["mean_daily_range_m"], "observed_max_above_msl_m": C["observed_max_above_msl_m"], "annual_max": C["annual_max_above_gauge_zero_m"]}
# held-out refit for the figure
hrs = (t - t[0]).astype("timedelta64[h]").astype(float); ok = ~np.isnan(v); X = tu._design(hrs)
cut = t[-1] - np.timedelta64(int(2 * 365.25 * 24), "h"); tr, te = ok & (t < cut), ok & (t >= cut)
b = np.linalg.lstsq(X[tr], v[tr], rcond=None)[0]; pred = X @ b
RES["holdout"] = {"rmse_m": round(float(np.sqrt(np.mean((v[te]-pred[te])**2))), 4), "corr": round(float(np.corrcoef(v[te], pred[te])[0,1]), 4), "n_hours": int(te.sum()), "from": str(cut)}
i0 = np.where(te)[0][0] + 24 * 200; sl = slice(i0, i0 + 24 * 30)
fig, ax = plt.subplots(2, 1, figsize=(7, 4.2), gridspec_kw={"height_ratios": [2, 1]}, sharex=True)
ax[0].plot(t[sl], v[sl] - msl, lw=.8, c="k", label="Observed (gauge, minus MSL)"); ax[0].plot(t[sl], pred[sl] - msl, lw=.8, c="#1f5f8b", label="Predicted (fit on earlier years)")
ax[0].set_ylabel("Level above MSL (m)"); ax[0].legend(frameon=False, fontsize=7); ax[1].plot(t[sl], v[sl] - pred[sl], lw=.7, c="#c0504d"); ax[1].set_ylabel("Residual (m)")
fig.autofmt_xdate(); fig.tight_layout(); fig.savefig(f"{OUT}/fig1_holdout_tide.png"); plt.close()
# constituents
amp = {k: float(np.hypot(*ab)) for k, ab in C["constants_cos_sin_m"].items()}; top = sorted(amp, key=amp.get, reverse=True)[:12]
RES["amplitudes_m"] = {k: round(amp[k], 3) for k in sorted(amp, key=amp.get, reverse=True)}
fig, ax = plt.subplots(figsize=(5.5, 2.6)); ax.bar(top, [amp[k] for k in top], color="#1f5f8b"); ax.set_ylabel("Amplitude (m)"); fig.tight_layout(); fig.savefig(f"{OUT}/fig2_constituents.png"); plt.close()
# return levels in three framings
anc_msl, off = cu.karachi_anchors_above_msl(); st = cl.nearest_gtsm_station(67.0, 24.8)
T = [2, 5, 10, 25, 50, 100]; gt = [cl.gtsm_return_level(st, x)[0] for x in T]
RES["return_levels"] = {"khan_as_published_gauge_zero": cu.KARACHI_RETURN_PERIOD_ANCHORS_M, "khan_above_msl": anc_msl, "gtsm": dict(zip(T, gt)), "gtsm_station": str(st)[:200]}
fig, ax = plt.subplots(figsize=(4.8, 3))
ax.semilogx(T, gt, "-o", ms=3, c="#555", label="GTSM-ERA5 (modelled, nearest station)")
ks = sorted(cu.KARACHI_RETURN_PERIOD_ANCHORS_M); ax.semilogx(ks, [cu.KARACHI_RETURN_PERIOD_ANCHORS_M[k] for k in ks], "--s", c="#c0504d", label="Khan et al. 2020, used as if above MSL")
ax.semilogx(ks, [anc_msl[k] for k in ks], "-s", c="#1f5f8b", label="Khan et al. 2020, converted to MSL")
ax.set_xlabel("Return period (years)"); ax.set_ylabel("Total water level above MSL (m)"); ax.legend(frameon=False, fontsize=7); fig.tight_layout(); fig.savefig(f"{OUT}/fig3_return_levels.png"); plt.close()
# flooded area vs still-water level, Karachi coastal box (66.95-67.20E, 24.78-24.92N; Lyari-Korangi coast)
import polygon_utils as pu, data_paths as dp
box = {"type": "Polygon", "coordinates": [[[66.95, 24.78], [67.20, 24.78], [67.20, 24.92], [66.95, 24.92], [66.95, 24.78]]]}
asc = os.path.join(OUT, "..", "karachi_box.dem.ascii"); hdr = pu.crop_dem_to_polygon(dp.get("PAKISTAN_DEM_SRTM30"), box, asc)[0]
dem = np.loadtxt(asc, skiprows=6); valid = dem != -9999; sea = cl.sea_mask_for_grid(hdr) if cl.sea_mask_available() else None
lev = np.round(np.arange(0, 6.01, 0.25), 2); lib = cl.level_library(dem, valid, lev, sea_mask=sea, cellsize=hdr["cellsize"])
RES["karachi_box"] = {"bbox": [66.95, 24.78, 67.20, 24.92], "cellsize_m": hdr["cellsize"], "valid_km2": round(valid.sum() * hdr["cellsize"]**2 / 1e6, 2), "library": lib}
mark = {"Khan 100 yr, gauge datum (wrong, 3.76 m)": 3.76, "Khan 100 yr, MSL (1.91 m)": anc_msl[100], "GTSM 100 yr (1.79 m)": gt[-1]}
RES["karachi_box"]["areas_at_marks"] = {k: float(np.interp(x, [r["level_m"] for r in lib], [r["area_km2"] for r in lib])) for k, x in mark.items()}
fig, ax = plt.subplots(figsize=(4.8, 3)); ax.plot([r["level_m"] for r in lib], [r["area_km2"] for r in lib], "-o", ms=3, c="#1f5f8b")
for (k, x), c in zip(mark.items(), ["#c0504d", "#1f5f8b", "#555"]): ax.axvline(x, ls="--", c=c, lw=.9, label=k)
ax.set_xlabel("Still-water level above MSL (m)"); ax.set_ylabel("Connected flooded area (km$^2$)"); ax.legend(frameon=False, fontsize=6.5); fig.tight_layout(); fig.savefig(f"{OUT}/fig4_area_vs_level.png"); plt.close()
# tide + surge example series
try:
    ix = cu.nearest_gtsr_station(67.0, 24.8)
    for ph in ("spring_high", "low"):
        sr = cu.build_tide_surge_series(ix["index"], window_days=5, phase=ph, total_peak_target_m=anc_msl[100])
        RES.setdefault("tide_surge", {})[ph] = {k: sr[k] for k in sr if not isinstance(sr[k], (list, np.ndarray))}
        plt.plot(np.array(sr["times_hr"]) / 24 if "times_hr" in sr else range(len(sr["levels_m"])), sr.get("levels_m", sr.get("level_m")), label=ph.replace("_", " "))
    plt.xlabel("Days"); plt.ylabel("Water level above MSL (m)"); plt.legend(frameon=False); plt.tight_layout(); plt.savefig(f"{OUT}/fig5_tide_surge.png"); plt.close()
except Exception as e:
    RES["tide_surge_error"] = repr(e)
json.dump(RES, open(os.path.join(OUT, "..", "results.json"), "w"), indent=1, default=str); print(json.dumps(RES.get("karachi_box",{}).get("areas_at_marks")), RES.get("tide_surge_error"), json.dumps(RES.get("tide_surge"), default=str)[:600])
