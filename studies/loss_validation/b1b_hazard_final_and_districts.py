"""Part B1b: final shared hazard + SAILAB per-district results vs PDMA Sindh reported houses damaged.

Final hazard H (depth, m, 100 m grid), used by BOTH SAILAB and CLIMADA:
  * observed GFM flood cells: FwDET-v2-style depth (b1);
  * GFM-excluded cells (radar cannot see water: settlements, sand) whose 1 km neighbourhood is >= 25 % flooded among the
    cells the radar could see: the neighbourhood's mean flooded depth (an infill, stated as such);
  * elsewhere 0.
SAILAB loss: every Google Open Buildings footprint x 111 EUR/m2 (JRC Asia, 2010) x 1.5 (content) x curve(H), 1 storey.
Truth: Sindh PDMA 'Flood 2022 in Sindh' district table (fully + partially damaged houses).
"""
import json, os, sys
import numpy as np, rasterio, duckdb
from scipy import ndimage, stats
from rasterio.warp import transform_bounds
sys.path.insert(0, os.path.expanduser("~/flood")); import loss_utils
HERE = os.path.dirname(os.path.abspath(__file__))
with rasterio.open(os.path.join(HERE, "hazard_depth_v2_100m.tif")) as s:
    dep = s.read(1); TR = s.transform; nr, nc = s.shape; prof = s.profile
with rasterio.open(os.path.join(HERE, "hazard_flood_mask_100m.tif")) as s:
    fl = s.read(1) == 1
excl = np.load(os.path.join(HERE, "gfm_excl.npy")); frac = np.load(os.path.join(HERE, "flood_nbhd_frac_1km.npy"))
did = np.load(os.path.join(HERE, "district_id.npy")); names = json.load(open(os.path.join(HERE, "district_names.json")))
k = 11
mean_dep = ndimage.uniform_filter(np.where(fl, dep, 0).astype(np.float32), k) / np.maximum(ndimage.uniform_filter(fl.astype(np.float32), k), 1e-6)
infill = excl & ~fl & (frac >= 0.25) & (did > 0)
H = np.where(fl, dep, np.where(infill, mean_dep, 0)).astype(np.float32)
wet = fl | infill
with rasterio.open(os.path.join(HERE, "hazard_final_depth_100m.tif"), "w", **prof) as d:
    d.write(H, 1)
print("final hazard: wet km2", wet.sum() / 100, "of which infill", infill.sum() / 100, "mean depth", float(H[wet].mean()))

minx, maxy = TR.c, TR.f
b = transform_bounds("EPSG:32642", "EPSG:4326", minx, maxy - nr * 100, minx + nc * 100, maxy)
con = duckdb.connect(); con.sql("install spatial; load spatial;")
bd = os.path.expanduser("~/flood/global_data/buildings_pk")
q = " union all ".join(f"select area_in_meters a, ST_X(ST_Centroid(geometry)) x, ST_Y(ST_Centroid(geometry)) y from '{bd}/PK_{q}.parquet' "
                       f"where ST_X(ST_Centroid(geometry)) between {b[0]} and {b[2]} and ST_Y(ST_Centroid(geometry)) between {b[1]} and {b[3]}" for q in ("123120", "123122"))
B = con.sql(q).fetchnumpy()
from pyproj import Transformer
ux, uy = Transformer.from_crs("EPSG:4326", "EPSG:32642", always_xy=True).transform(B["x"], B["y"])
c = ((ux - minx) / 100).astype(int); r = ((maxy - uy) / 100).astype(int)
ok = (r >= 0) & (r < nr) & (c >= 0) & (c < nc)
r, c, a = r[ok], c[ok], B["a"][ok]
bd_id = did[r, c]; bh = H[r, c]; bw = wet[r, c]
NEW = ([0, 0.05, 0.5, 1, 1.5, 2, 3, 4, 5, 6], [0, 0, 0.327, 0.494, 0.617, 0.721, 0.870, 0.931, 0.984, 1.0])
OLD = ([0, 0.5, 1, 1.5, 2, 3, 4, 5, 6], [0, 0.30, 0.45, 0.55, 0.62, 0.72, 0.80, 0.86, 0.90])
EURUSD = 1.3257
val = a * loss_utils.JRC_ASIA_MAX_DAMAGE_EUR_PER_M2["Residential"] * 1.5 * EURUSD
loss_new = val * np.interp(bh, *NEW); loss_old = val * np.interp(bh, *OLD)

# PDMA district table: partially, fully damaged houses
PDMA = {"Larkana": (30455, 102163), "Qambar Shahdadkot": (29478, 118132), "Kashmore": (32027, 44540), "Shikarpur": (19047, 72212),
        "Jacobabad": (24073, 89784), "Hyderabad": (11119, 9069), "Jamshoro": (18460, 43290), "Dadu": (34714, 133295),
        "Tando Allahyar": (9555, 20597), "Tando Muhammad Khan": (9628, 18801), "Badin": (49125, 62124), "Matiari": (20043, 26662),
        "Thatta": (13084, 11684), "Sujawal": (27168, 25531), "Sukkur": (32958, 51334), "Khairpur": (54820, 224346),
        "Ghotki": (32668, 52152), "Shaheed Benazir Abad": (41588, 72791), "Naushahro Feroze": (43688, 105110),
        "Sanghar": (39443, 66464), "Mirpur Khas": (36516, 49943), "Umer Kot": (36811, 31797), "Tharparkar": (3786, 5056)}
rows = {}
for i, n in enumerate(names):
    m = bd_id == i + 1
    rows[n] = {"buildings": int(m.sum()), "buildings_wet": int((m & bw).sum()), "buildings_depth_gt_0p5": int((m & (bh > 0.5)).sum()),
               "loss_usd_new": float(loss_new[m].sum()), "loss_usd_old": float(loss_old[m].sum()),
               "pdma_houses_damaged": sum(PDMA[n]) if n in PDMA else None, "pdma_fully": PDMA[n][1] if n in PDMA else None}
x = [v["buildings_wet"] for v in rows.values() if v["pdma_houses_damaged"]]
y = [v["pdma_houses_damaged"] for v in rows.values() if v["pdma_houses_damaged"]]
yf = [v["pdma_fully"] for v in rows.values() if v["pdma_houses_damaged"]]
out = {"hazard": {"wet_km2": float(wet.sum() / 100), "infill_km2": float(infill.sum() / 100), "mean_depth_m": float(H[wet].mean())},
       "districts": rows,
       "district_agreement": {"n": len(x), "spearman_wet_vs_damaged": float(stats.spearmanr(x, y)[0]),
                              "pearson_wet_vs_damaged": float(stats.pearsonr(x, y)[0]),
                              "spearman_wet_vs_fully": float(stats.spearmanr(x, yf)[0]),
                              "sum_buildings_wet": int(sum(x)), "sum_pdma_damaged": int(sum(y)), "sum_pdma_fully": int(sum(yf))},
       "totals": {"buildings_wet": int(bw.sum()), "loss_usd2010_new": float(loss_new.sum()), "loss_usd2010_old": float(loss_old.sum())}}
json.dump(out, open(os.path.join(HERE, "sailab_final.json"), "w"), indent=1)
print(json.dumps(out["district_agreement"], indent=1)); print(json.dumps(out["totals"], indent=1))
