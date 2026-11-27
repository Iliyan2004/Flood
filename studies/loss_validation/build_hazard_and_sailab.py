"""2022 Sindh flood loss validation, part A: one shared hazard + SAILAB's loss.

Hazard (same for SAILAB and CLIMADA): Copernicus GFM maximum observed flood extent, 15 Aug - 31 Oct 2022 (Sentinel-1,
ensemble of 3 algorithms), on a 100 m UTM-42N grid over Sindh; normal water removed (GFM reference water + JRC GSW).
Depth from extent + SRTM with the FwDET method (Cohen et al. 2018, NHESS 18:2451; Cohen et al. 2019 FwDET v2):
water surface = elevation of the nearest flood-boundary cell, depth = WSE - ground, then a 3x3 median (v2.0 smoothing).

SAILAB loss: every Google Open Buildings footprint in Sindh (local parquet), depth at its centroid, SAILAB's own curve and
max damage (loss_utils): area x storeys x 111 EUR/m2 (JRC Asia) x curve(depth) x 1.5 (content = 50 % of structure).
Two storey assumptions are reported: SAILAB default (6 m -> 2 storeys) and single storey.
Outputs: hazard_depth_100m.tif, sailab_district.json, buildings_flooded.parquet.
"""
import json, os, sys, time
import numpy as np, rasterio, duckdb
from rasterio.warp import reproject, Resampling, transform_bounds
from rasterio.features import rasterize
from scipy import ndimage
from shapely.geometry import shape, mapping
from shapely.ops import unary_union
sys.path.insert(0, os.path.expanduser("~/flood"))
import gfm_utils, gsw_utils, data_paths, loss_utils, damage_utils

HERE = os.path.dirname(os.path.abspath(__file__))
CRS = "EPSG:32642"; CS = 100.0
START, END = "2022-08-25", "2022-09-15"
t0 = time.time()
def log(*a): print(f"[{time.time()-t0:7.1f}s]", *a, flush=True)

# --- Sindh districts (project tehsils, dissolved) -----------------------------------------------------------------------
teh = json.load(open(os.path.expanduser("~/flood/global_data/rainfall_idf/tehsils.geojson")))["features"]
sindh = [f for f in teh if "Sindh" in str(f["properties"].get("province"))]
dist = {}
for f in sindh:
    dist.setdefault(f["properties"]["district"], []).append(shape(f["geometry"]))
dist = {k: unary_union(v) for k, v in dist.items()}
sindh_all = unary_union(list(dist.values()))
from pyproj import Transformer
from shapely.ops import transform as tf
to_utm = Transformer.from_crs("EPSG:4326", CRS, always_xy=True).transform
minx, miny, maxx, maxy = tf(to_utm, sindh_all).bounds
nc, nr = int((maxx - minx) / CS) + 1, int((maxy - miny) / CS) + 1
TR = rasterio.transform.from_origin(minx, maxy, CS, CS)
log("grid", nr, nc, nr * nc / 1e6, "M cells")
names = sorted(dist)
dist_id = rasterize([(tf(to_utm, dist[n]), i + 1) for i, n in enumerate(names)], out_shape=(nr, nc), transform=TR, fill=0, dtype="int16")

# --- GFM observed flood -----------------------------------------------------------------------------------------------
g = gfm_utils.observed_flood_on_grid(TR, (nr, nc), CRS, START, END, mode="max", workers=24, max_scenes=200)
log("GFM scenes", g["n_scenes"], "flooded km2", g["flooded"].sum() * CS * CS / 1e6)
perm = gsw_utils.permanent_water_mask(TR, (nr, nc), CRS, cellsize_m=CS)
flood = g["flooded"] & ~perm & ~g["reference_water"] & (dist_id > 0)
log("flood excl normal water km2", flood.sum() * CS * CS / 1e6)

# --- terrain + FwDET depth --------------------------------------------------------------------------------------------
dem = np.full((nr, nc), np.nan, np.float32)
with rasterio.open(data_paths.get("PAKISTAN_DEM")) as s:
    reproject(rasterio.band(s, 1), dem, src_nodata=s.nodata, dst_nodata=np.nan, dst_transform=TR, dst_crs=CRS, resampling=Resampling.average)
log("dem done")
water = flood | perm  # boundary of flooded area against dry land only (not against rivers, which have their own surface)
dry = ~water
edge = flood & ndimage.binary_dilation(dry, structure=np.ones((3, 3), bool))
edge &= np.isfinite(dem)
_, (ir, ic) = ndimage.distance_transform_edt(~edge, return_indices=True)
wse = dem[ir, ic]
depth = np.where(flood, np.clip(wse - dem, 0, None), 0).astype(np.float32)
depth = np.where(flood, ndimage.median_filter(depth, size=3), 0).astype(np.float32)
depth[~np.isfinite(depth)] = 0
log("depth: mean in flood", float(depth[flood].mean()), "p50/p90/p99", np.percentile(depth[flood], [50, 90, 99]))
prof = dict(driver="GTiff", height=nr, width=nc, count=1, dtype="float32", crs=CRS, transform=TR, compress="deflate", nodata=-1)
with rasterio.open(os.path.join(HERE, "hazard_depth_100m.tif"), "w", **prof) as d:
    d.write(depth, 1)
np.save(os.path.join(HERE, "district_id.npy"), dist_id); json.dump(names, open(os.path.join(HERE, "district_names.json"), "w"))

# --- buildings -------------------------------------------------------------------------------------------------------
b = transform_bounds(CRS, "EPSG:4326", minx, miny, maxx, maxy)
bdir = os.path.expanduser("~/flood/global_data/buildings_pk")
files = [os.path.join(bdir, f"PK_{q}.parquet") for q in ("123120", "123122")]
con = duckdb.connect(); con.sql("install spatial; load spatial;")
q = " union all ".join(f"select area_in_meters a, confidence c, ST_X(ST_Centroid(geometry)) x, ST_Y(ST_Centroid(geometry)) y from '{f}' "
                       f"where ST_X(ST_Centroid(geometry)) between {b[0]} and {b[2]} and ST_Y(ST_Centroid(geometry)) between {b[1]} and {b[3]}" for f in files)
B = con.sql(q).fetchnumpy()
log("buildings read", len(B["a"]))
ux, uy = Transformer.from_crs("EPSG:4326", CRS, always_xy=True).transform(B["x"], B["y"])
col = ((ux - minx) / CS).astype(np.int64); row = ((maxy - uy) / CS).astype(np.int64)
ok = (row >= 0) & (row < nr) & (col >= 0) & (col < nc)
did = np.zeros(len(ux), np.int16); dep = np.zeros(len(ux), np.float32)
did[ok] = dist_id[row[ok], col[ok]]; dep[ok] = depth[row[ok], col[ok]]
inS = did > 0
curve = damage_utils.DEPTH_DAMAGE_CURVES_ASIA["Built-up"]
frac = np.interp(dep, curve["depths"], curve["damage"], left=0, right=curve["damage"][-1])
maxd = loss_utils.JRC_ASIA_MAX_DAMAGE_EUR_PER_M2["Residential"]
EUR_USD_2010 = 1.3257  # ECB 2010 annual average EUR/USD
loss_eur_1s = B["a"] * maxd * frac * (1 + loss_utils.CONTENT_TO_STRUCTURE_RATIO)
out = {"hazard": {"start": START, "end": END, "gfm_scenes": g["n_scenes"], "flooded_km2": round(float(flood.sum() * CS * CS / 1e6), 1),
                  "depth_mean_m": round(float(depth[flood].mean()), 3)},
       "buildings_total_sindh": int(inS.sum()), "districts": {}}
for i, n in enumerate(names):
    m = did == i + 1
    wet = m & (dep > 0)
    out["districts"][n] = {"buildings": int(m.sum()), "buildings_flooded": int(wet.sum()),
                           "loss_usd2010_1storey": float(loss_eur_1s[m].sum() * EUR_USD_2010),
                           "loss_usd2010_sailab_default_2storey": float(2 * loss_eur_1s[m].sum() * EUR_USD_2010),
                           "flooded_km2": float(((dist_id == i + 1) & flood).sum() * CS * CS / 1e6)}
tot = lambda k: sum(v[k] for v in out["districts"].values())
out["totals"] = {k: tot(k) for k in ("buildings", "buildings_flooded", "loss_usd2010_1storey", "loss_usd2010_sailab_default_2storey", "flooded_km2")}
json.dump(out, open(os.path.join(HERE, "sailab_district.json"), "w"), indent=1)
log("totals", out["totals"])
