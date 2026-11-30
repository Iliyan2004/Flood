"""Sensitivity of threshold-clamped cases to the upper limit THR_MAX (-15 default, -13, -12 dB). GFM reference reused from cases/*.npz."""
import json, os, sys, numpy as np, rasterio.transform
sys.path.insert(0, os.path.expanduser("~/flood")); import s1_flood_utils as s1, gsw_utils
from pyproj import Transformer
W = os.path.dirname(os.path.abspath(__file__)); C = json.load(open(f"{W}/cases.json")); H = 0.06
def grid(lon, lat, cs=30.0):
    crs = f"EPSG:{32600 + int((lon + 180) // 6) + 1}"; to = Transformer.from_crs("EPSG:4326", crs, always_xy=True).transform
    xs, ys = zip(*[to(x, y) for x, y in [(lon-H, lat-H), (lon+H, lat-H), (lon+H, lat+H), (lon-H, lat+H)]])
    x0, y1 = min(xs), max(ys); return rasterio.transform.from_origin(x0, y1, cs, cs), (int((y1-min(ys))/cs), int((max(xs)-x0)/cs)), crs
out = {}
for k in ("sindh_B_aug22", "jalalpur_pirwala_sep25", "kasur_sutlej_aug25", "ravi_narowal_aug25", "jhang_chenab_sep25"):
    v = C[k]; bb = v["bbox"]; lon, lat = (bb[0]+bb[2])/2, (bb[1]+bb[3])/2; tr, shp, crs = grid(lon, lat); z = np.load(f"{W}/cases/{k}.npz")
    perm = z["perm"]; g = z["gfm"]; ok = z["gfm_ok"]
    a = s1.flood_map(tr, shp, crs, bb, v["post"][0], perm_water=perm, pre_window=tuple(v["pre"]), post_window=tuple(v["post"]))
    pre, post = a["pre_db"], a["post_db"]; out[k] = {"otsu_raw_db": a["otsu_db"]}
    for tmax in (-15.0, -13.0, -12.0):
        s1.THR_MAX = tmax; f, seen, thr, _ = s1.classify(pre, post, perm); m = ok & seen
        tp = (f & g & m).sum(); fp = (f & ~g & m).sum(); fn = (~f & g & m).sum()
        out[k][str(tmax)] = {"thr": round(thr, 2), "CSI": round(tp / max(1, tp+fp+fn), 3), "POD": round(tp / max(1, tp+fn), 3), "FAR": round(fp / max(1, tp+fp), 3)}
    s1.THR_MAX = -15.0; print(k, out[k], flush=True)
json.dump(out, open(f"{W}/clamp_test.json", "w"), indent=1)
