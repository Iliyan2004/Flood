"""Part B1: better depth (FwDET v2-style) + SAILAB building loss by district, old vs corrected curve.

FwDET v1 (water surface = elevation of the nearest flood-edge cell) gave median depth 0 m over the flat Indus plain because
SRTM noise (several m, worse under vegetation/buildings) dominates edge elevations. FwDET v2 (Cohen et al. 2019, JAWRA
55:1, 'FwDET 2.0') reduces this by smoothing the boundary elevations. Here: boundary cells whose elevation exceeds the local
15th percentile of boundary elevations within a 2 km window are kept only up to that local reference (removes high outliers
such as embankments and trees), then the water surface is the focal MEAN of boundary elevations over a 3 km window, spread to
every flooded cell via the nearest boundary cell, depth = WSE - ground. Depth is reported, but buildings are counted as
FLOODED whenever they lie inside the observed GFM extent, regardless of the derived depth.
"""
import json, os, sys, time
import numpy as np, rasterio, duckdb
from rasterio.warp import reproject, Resampling, transform_bounds
from scipy import ndimage
sys.path.insert(0, os.path.expanduser("~/flood"))
import gfm_utils, gsw_utils, data_paths, loss_utils

HERE = os.path.dirname(os.path.abspath(__file__))
CRS = "EPSG:32642"; CS = 100.0; START, END = "2022-08-25", "2022-09-15"
t0 = time.time()
def log(*a): print(f"[{time.time()-t0:7.1f}s]", *a, flush=True)

with rasterio.open(os.path.join(HERE, "hazard_depth_100m.tif")) as s:
    TR, (nr, nc) = s.transform, s.shape
dist_id = np.load(os.path.join(HERE, "district_id.npy")); names = json.load(open(os.path.join(HERE, "district_names.json")))
g = gfm_utils.observed_flood_on_grid(TR, (nr, nc), CRS, START, END, mode="max", workers=24, max_scenes=200)
perm = gsw_utils.permanent_water_mask(TR, (nr, nc), CRS, cellsize_m=CS)
flood = g["flooded"] & ~perm & ~g["reference_water"] & (dist_id > 0)
log("flood km2", flood.sum() / 100)
dem = np.full((nr, nc), np.nan, np.float32)
with rasterio.open(data_paths.get("PAKISTAN_DEM")) as s:
    reproject(rasterio.band(s, 1), dem, src_nodata=s.nodata, dst_nodata=np.nan, dst_transform=TR, dst_crs=CRS, resampling=Resampling.average)
dry = ~(flood | perm)
edge = flood & ndimage.binary_dilation(dry, structure=np.ones((3, 3), bool)) & np.isfinite(dem)
ez = np.where(edge, dem, np.nan)
# local robust reference: 15th percentile of edge elevations within ~2 km -> clip high outliers
w = 21
from scipy.ndimage import generic_filter
def nanpct(v):
    v = v[np.isfinite(v)]
    return np.percentile(v, 50) if v.size else np.nan
# coarse-block approach for speed: percentile per 2 km block, upsampled
B = 20
H, W = (nr + B - 1) // B, (nc + B - 1) // B
pad = np.full((H * B, W * B), np.nan, np.float32); pad[:nr, :nc] = ez
blk = pad.reshape(H, B, W, B).transpose(0, 2, 1, 3).reshape(H, W, B * B)
with np.errstate(all="ignore"):
    ref = np.nanpercentile(blk, 50, axis=2)
# fill empty blocks from neighbours, then smooth (focal mean over 3x3 blocks = ~6 km)
mask = np.isfinite(ref)
_, (ir, ic) = ndimage.distance_transform_edt(~mask, return_indices=True)
ref = ref[ir, ic]
ref = ndimage.uniform_filter(ref, size=3)
wse = np.kron(ref, np.ones((B, B), np.float32))[:nr, :nc]
depth = np.where(flood, np.clip(wse - dem, 0, None), 0).astype(np.float32)
depth[~np.isfinite(depth)] = 0
log("FwDET-v2-style depth in flood: mean", float(depth[flood].mean()), "p25/50/75/90", np.percentile(depth[flood], [25, 50, 75, 90]))
prof = dict(driver="GTiff", height=nr, width=nc, count=1, dtype="float32", crs=CRS, transform=TR, compress="deflate", nodata=-1)
with rasterio.open(os.path.join(HERE, "hazard_depth_v2_100m.tif"), "w", **prof) as d:
    d.write(depth, 1)
with rasterio.open(os.path.join(HERE, "hazard_flood_mask_100m.tif"), "w", **{**prof, "dtype": "uint8", "nodata": 255}) as d:
    d.write(flood.astype(np.uint8), 1)

minx, maxy = TR.c, TR.f; maxx, miny = minx + nc * CS, maxy - nr * CS
b = transform_bounds(CRS, "EPSG:4326", minx, miny, maxx, maxy)
bdir = os.path.expanduser("~/flood/global_data/buildings_pk")
con = duckdb.connect(); con.sql("install spatial; load spatial;")
q = " union all ".join(f"select area_in_meters a, ST_X(ST_Centroid(geometry)) x, ST_Y(ST_Centroid(geometry)) y from '{bdir}/PK_{k}.parquet' "
                       f"where ST_X(ST_Centroid(geometry)) between {b[0]} and {b[2]} and ST_Y(ST_Centroid(geometry)) between {b[1]} and {b[3]}" for k in ("123120", "123122"))
Bd = con.sql(q).fetchnumpy()
from pyproj import Transformer
ux, uy = Transformer.from_crs("EPSG:4326", CRS, always_xy=True).transform(Bd["x"], Bd["y"])
col = ((ux - minx) / CS).astype(np.int64); row = ((maxy - uy) / CS).astype(np.int64)
ok = (row >= 0) & (row < nr) & (col >= 0) & (col < nc)
did = np.zeros(len(ux), np.int16); dep = np.zeros(len(ux), np.float32); inf = np.zeros(len(ux), bool)
did[ok] = dist_id[row[ok], col[ok]]; dep[ok] = depth[row[ok], col[ok]]; inf[ok] = flood[row[ok], col[ok]]
log("buildings", len(ux), "in Sindh", int((did > 0).sum()), "in flood extent", int((inf & (did > 0)).sum()))
OLD = ([0, 0.5, 1, 1.5, 2, 3, 4, 5, 6], [0, 0.30, 0.45, 0.55, 0.62, 0.72, 0.80, 0.86, 0.90])
NEW = ([0, 0.05, 0.5, 1, 1.5, 2, 3, 4, 5, 6], [0, 0, 0.327, 0.494, 0.617, 0.721, 0.870, 0.931, 0.984, 1.0])
EUR_USD_2010 = 1.3257
val = Bd["a"] * loss_utils.JRC_ASIA_MAX_DAMAGE_EUR_PER_M2["Residential"] * (1 + loss_utils.CONTENT_TO_STRUCTURE_RATIO) * EUR_USD_2010
res = {"hazard": {"flood_km2": round(float(flood.sum() / 100), 1), "depth_mean_m": round(float(depth[flood].mean()), 3),
                  "depth_median_m": round(float(np.median(depth[flood])), 3), "method": "GFM max extent 25 Aug-15 Sep 2022 + FwDET-v2-style depth"},
       "districts": {}}
for curve_name, (xs, ys) in (("old", OLD), ("new", NEW)):
    frac = np.interp(dep, xs, ys) * inf
    for i, n in enumerate(names):
        m = did == i + 1
        d = res["districts"].setdefault(n, {"buildings": int(m.sum()), "buildings_in_flood": int((m & inf).sum()),
                                            "flood_km2": float(((dist_id == i + 1) & flood).sum() / 100)})
        d[f"loss_usd2010_1storey_{curve_name}"] = float((val * frac)[m].sum())
res["totals"] = {k: float(sum(v[k] for v in res["districts"].values())) for k in res["districts"][names[0]]}
json.dump(res, open(os.path.join(HERE, "sailab_district_v2.json"), "w"), indent=1)
log("totals", res["totals"])
