"""Paper 8 experiment: own Sentinel-1 change detection vs Copernicus GFM, and both vs UNOSAT VIIRS (optical) where available."""
import json, os, sys, time, numpy as np, rasterio, rasterio.features, rasterio.transform
sys.path.insert(0, os.path.expanduser("~/flood"))
import geopandas as gpd
from shapely.geometry import box, mapping
import s1_flood_utils as s1, gfm_utils, gsw_utils
W = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(W, "cases"); os.makedirs(OUT, exist_ok=True)
VI = os.path.expanduser("~/flood/validation_2022/FL20221121PAK_SHP/FL20221121PAK_SHP/VIIRS_20221114_20221120_")
H = 0.06
CASES = [  # name, centre lon, lat, pre window, post window, viirs?
 ("sindh_A_aug22", 67.70, 27.40, ("2022-07-26", "2022-08-25"), ("2022-08-26", "2022-09-07"), False),
 ("sindh_B_aug22", 68.36, 28.18, ("2022-07-26", "2022-08-25"), ("2022-08-26", "2022-09-07"), False),
 ("sindh_C_aug22", 67.64, 27.94, ("2022-07-26", "2022-08-25"), ("2022-08-26", "2022-09-07"), False),
 ("sindh_A_nov22", 67.70, 27.40, ("2022-06-01", "2022-06-30"), ("2022-11-12", "2022-11-22"), True),
 ("sindh_B_nov22", 68.36, 28.18, ("2022-06-01", "2022-06-30"), ("2022-11-12", "2022-11-22"), True),
 ("sindh_C_nov22", 67.64, 27.94, ("2022-06-01", "2022-06-30"), ("2022-11-12", "2022-11-22"), True),
 ("charsadda_aug22", 71.75, 34.17, ("2022-07-20", "2022-08-25"), ("2022-08-26", "2022-09-15"), False),
 ("jalalpur_pirwala_sep25", 71.25, 29.50, ("2025-07-15", "2025-08-15"), ("2025-09-03", "2025-09-20"), False),
 ("jhang_chenab_sep25", 72.35, 31.20, ("2025-07-15", "2025-08-15"), ("2025-08-29", "2025-09-12"), False),
 ("kasur_sutlej_aug23", 74.35, 31.05, ("2023-07-10", "2023-08-10"), ("2023-08-15", "2023-08-30"), False),
 ("kasur_sutlej_aug25", 74.35, 31.05, ("2025-07-15", "2025-08-20"), ("2025-08-24", "2025-09-08"), False),
 ("ravi_narowal_aug25", 74.85, 32.15, ("2025-07-15", "2025-08-20"), ("2025-08-24", "2025-09-08"), False),
]
def grid(lon, lat, cs=30.0):
    from pyproj import Transformer
    crs = f"EPSG:{32600 + int((lon + 180) // 6) + 1}"; to = Transformer.from_crs("EPSG:4326", crs, always_xy=True).transform
    xs, ys = zip(*[to(x, y) for x, y in [(lon-H, lat-H), (lon+H, lat-H), (lon+H, lat+H), (lon-H, lat+H)]])
    x0, y1 = min(xs), max(ys); nc, nr = int((max(xs)-x0)/cs), int((y1-min(ys))/cs)
    return rasterio.transform.from_origin(x0, y1, cs, cs), (nr, nc), crs
def score(m, r, ok):
    tp = (m & r & ok).sum(); fp = (m & ~r & ok).sum(); fn = (~m & r & ok).sum()
    return {"CSI": round(tp / max(1, tp+fp+fn), 3), "POD": round(tp / max(1, tp+fn), 3), "FAR": round(fp / max(1, tp+fp), 3),
            "model_km2": round(float((m & ok).sum()) * 9e-4, 2), "ref_km2": round(float((r & ok).sum()) * 9e-4, 2), "scored_km2": round(float(ok.sum()) * 9e-4, 2)}
res = json.load(open(f"{W}/cases.json")) if os.path.exists(f"{W}/cases.json") else {}
if len(sys.argv) > 1: CASES = [c for c in CASES if c[0] in sys.argv[1:]]
for name, lon, lat, pre, post, viirs in CASES:
    if name in res and "error" not in res[name]: continue
    t0 = time.time(); tr, shp, crs = grid(lon, lat); bb = (lon-H, lat-H, lon+H, lat+H)
    try:
        perm = gsw_utils.permanent_water_mask(tr, shp, crs) if gsw_utils.available() else np.zeros(shp, bool)
        a = s1.flood_map(tr, shp, crs, bb, post[0], perm_water=perm, pre_window=pre, post_window=post)
        if a.get("error"): res[name] = {"error": a["error"]}; print(name, a["error"], flush=True); continue
        g = gfm_utils.observed_flood_on_grid(tr, shp, crs, post[0], post[1])
        gok = g["observed"] & ~g["exclusion"] & ~g["reference_water"] & ~perm & a["seen"]
        r = {"bbox": bb, "pre": pre, "post": post, "n_pre": a["n_pre"], "n_post": a["n_post"], "post_dates": a["post_dates"], "threshold_db": a["threshold_db"],
             "gfm_scenes": g["n_scenes"], "s1_vs_gfm": score(a["flooded"], g["flooded"], gok)}
        if viirs:
            fl = gpd.read_file(VI + "FloodExtent_PAK.shp", bbox=bb).to_crs(crs); cld = gpd.read_file(VI + "CloudObstruction_PAK.shp", bbox=bb).to_crs(crs)
            vf = rasterio.features.geometry_mask(fl.geometry, shp, tr, invert=True) if len(fl) else np.zeros(shp, bool)
            vc = rasterio.features.geometry_mask(cld.geometry, shp, tr, invert=True) if len(cld) else np.zeros(shp, bool)
            vok = ~vc & ~perm & a["seen"]
            r["viirs_cloud_frac"] = round(float(vc.mean()), 3)
            r["s1_vs_viirs"] = score(a["flooded"], vf, vok); r["gfm_vs_viirs"] = score(g["flooded"], vf, vok & g["observed"] & ~g["exclusion"])
            r["floodeverything_vs_viirs"] = score(np.ones(shp, bool), vf, vok)
            np.savez_compressed(f"{OUT}/{name}.npz", s1=a["flooded"], gfm=g["flooded"], viirs=vf, cloud=vc, perm=perm)
        else:
            np.savez_compressed(f"{OUT}/{name}.npz", s1=a["flooded"], gfm=g["flooded"], perm=perm, gfm_ok=gok)
        r["seconds"] = round(time.time() - t0); res[name] = r; print(name, json.dumps(r)[:400], flush=True)
    except Exception as e:
        res[name] = {"error": repr(e)}; print(name, "ERROR", repr(e), flush=True)
    json.dump(res, open(f"{W}/cases.json", "w"), indent=1, default=str)
