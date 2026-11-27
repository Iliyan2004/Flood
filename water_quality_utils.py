"""Satellite water-quality screening for lakes, reservoirs and rivers (relative indices, not calibrated measurements).

Data: Sentinel-2 L2A surface reflectance (Copernicus, open licence) from the Element 84 Earth Search STAC (AWS, no login),
read only over the area window. Water pixels = Sentinel-2 scene classification 'water' (SCL 6) AND JRC GSW permanent water,
so land, cloud, shadow and dry beds are excluded.
Indices:
  NDCI = (B05 - B04) / (B05 + B04)  -- chlorophyll-a proxy (Mishra & Mishra 2012, Remote Sens. Environ. 117:394)
  NDTI = (B04 - B03) / (B04 + B03)  -- turbidity proxy (Lacaux et al. 2007, Remote Sens. Environ. 106:66)
Indicative chl-a (ug/L) = 14.039 + 86.115 NDCI + 194.325 NDCI^2 (Mishra & Mishra 2012, fitted to turbid productive
waters; reviews show such fits transfer poorly between sites -- Pourmorad et al. 2026 -- so it is shown as indicative only).
No Pakistani in-situ data were available to calibrate; values are best read as change over time at the same water body.
"""
import datetime as dt, io, base64
import numpy as np, requests, rasterio
from concurrent.futures import ThreadPoolExecutor
from rasterio.warp import reproject, Resampling, transform_bounds

STAC = "https://earth-search.aws.element84.com/v1/search"
ENV = dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif", AWS_NO_SIGN_REQUEST="YES",
           GDAL_HTTP_MULTIRANGE="YES", GDAL_HTTP_MERGE_CONSECUTIVE_RANGES="YES", GDAL_HTTP_MAX_RETRY="3")


def _grid(geom, cs=20.0, max_cells=2_000_000):
    from shapely.geometry import shape
    from shapely.ops import transform as tf
    from pyproj import Transformer
    import rasterio.features
    g = shape(geom); lon, lat = g.centroid.x, g.centroid.y
    epsg = 32600 + int((lon + 180) // 6) + 1
    gu = tf(Transformer.from_crs("EPSG:4326", f"EPSG:{epsg}", always_xy=True).transform, g)
    minx, miny, maxx, maxy = gu.bounds
    cs = max(cs, ((maxx - minx) * (maxy - miny) / max_cells) ** 0.5)
    nc, nr = int((maxx - minx) / cs) + 1, int((maxy - miny) / cs) + 1
    tr = rasterio.transform.from_origin(minx, maxy, cs, cs)
    inside = rasterio.features.geometry_mask([gu], (nr, nc), tr, invert=True)
    return tr, (nr, nc), f"EPSG:{epsg}", inside, cs


def _read(href, tr, shp, crs, resampling):
    out = np.full(shp, np.nan, np.float32)
    with rasterio.Env(**ENV):
        with rasterio.open("/vsicurl/" + href) as s:
            reproject(rasterio.band(s, 1), out, src_nodata=0, dst_nodata=np.nan, dst_transform=tr, dst_crs=crs, resampling=resampling)
    return out


def assess(geom, days=90, max_scenes=8, max_cloud=30):
    import gsw_utils
    tr, shp, crs, inside, cs = _grid(geom)
    perm = gsw_utils.permanent_water_mask(tr, shp, crs, cellsize_m=cs) & inside if gsw_utils.available() else inside
    if perm.sum() < 20:
        return {"error": "no permanent lake, reservoir or river water in this area (JRC Global Surface Water)", "water_cells": int(perm.sum())}
    bb = transform_bounds(crs, "EPSG:4326", *rasterio.transform.array_bounds(*shp, tr))
    end = dt.date.today(); start = end - dt.timedelta(days=days)
    r = requests.post(STAC, json={"collections": ["sentinel-2-l2a"], "bbox": list(bb), "limit": 50,
                                  "datetime": f"{start}T00:00:00Z/{end}T23:59:59Z", "query": {"eo:cloud_cover": {"lt": max_cloud}},
                                  "sortby": [{"field": "properties.datetime", "direction": "desc"}]}, timeout=60)
    r.raise_for_status()
    feats = r.json().get("features", [])
    # one scene per date (tiles of the same pass merge onto the grid)
    by_date = {}
    for f in feats:
        by_date.setdefault(f["properties"]["datetime"][:10], []).append(f)
    dates = sorted(by_date, reverse=True)[:max_scenes]
    if not dates:
        return {"error": f"no Sentinel-2 scene under {max_cloud} % cloud in the last {days} days"}

    def one(d):
        acc = {}
        for f in by_date[d]:
            a = f["assets"]
            for k, res in (("green", Resampling.average), ("red", Resampling.average), ("rededge1", Resampling.bilinear), ("scl", Resampling.nearest)):
                v = _read(a[k]["href"], tr, shp, crs, res)
                acc[k] = v if k not in acc else np.where(np.isfinite(acc[k]), acc[k], v)
        w = perm & (acc["scl"] == 6)
        g, rd, re = acc["green"], acc["red"], acc["rededge1"]
        with np.errstate(all="ignore"):
            ndci = (re - rd) / (re + rd); ndti = (rd - g) / (rd + g)
        return d, w, ndci, ndti
    with ThreadPoolExecutor(max_workers=4) as ex:
        res = list(ex.map(one, dates))
    rows, latest = [], None
    for d, w, ndci, ndti in res:
        if w.sum() < 10:
            rows.append({"date": d, "water_cells": int(w.sum()), "note": "too little clear water"}); continue
        n = np.nanmedian(ndci[w]); t = np.nanmedian(ndti[w])
        rows.append({"date": d, "water_cells": int(w.sum()), "ndci_median": round(float(n), 4), "ndti_median": round(float(t), 4),
                     "chla_indicative_ugL": round(float(14.039 + 86.115 * n + 194.325 * n * n), 1)})
        if latest is None:
            latest = (d, w, ndci)
    out = {"scenes": rows, "water_km2": round(float(perm.sum()) * cs * cs / 1e6, 3),
           "method": "Sentinel-2 L2A; NDCI (Mishra & Mishra 2012), NDTI (Lacaux et al. 2007); water = SCL water AND JRC permanent water",
           "caution": "Relative indices for change over time at one water body; not calibrated against field samples (none public for Pakistan)."}
    if latest:
        from PIL import Image
        d, w, ndci = latest
        v = np.clip((ndci + 0.1) / 0.4, 0, 1)  # -0.1 (clear) .. 0.3 (very green)
        rgba = np.zeros(shp + (4,), np.uint8)
        rgba[..., 0] = (v * 120).astype(np.uint8); rgba[..., 1] = (80 + v * 175).astype(np.uint8); rgba[..., 2] = ((1 - v) * 220).astype(np.uint8)
        rgba[..., 3] = np.where(w & np.isfinite(ndci), 210, 0)
        im = Image.fromarray(rgba, "RGBA"); buf = io.BytesIO(); im.save(buf, "PNG", optimize=True)
        out.update({"map_date": d, "overlay_png_b64": base64.b64encode(buf.getvalue()).decode(),
                    "bounds_utm": list(rasterio.transform.array_bounds(*shp, tr)), "crs": crs})
        # lon/lat corners for the map (UTM rectangle -> 4 corners)
        from pyproj import Transformer
        T = Transformer.from_crs(crs, "EPSG:4326", always_xy=True).transform
        x0, y0, x1, y1 = out["bounds_utm"]
        out["corners_wgs84"] = [list(T(x0, y1)), list(T(x1, y1)), list(T(x1, y0)), list(T(x0, y0))]
    return out
