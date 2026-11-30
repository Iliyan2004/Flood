"""Our own Sentinel-1 flood map: before/after change detection on radar backscatter (no trained model, no login).

Source: Sentinel-1 radiometrically terrain-corrected (RTC) gamma0 from Microsoft Planetary Computer (STAC collection
"sentinel-1-rtc", read as cloud-optimised GeoTIFFs; the anonymous SAS token endpoint needs no account).
Method (standard change detection, e.g. Twele et al. 2016; Martinis et al. 2015):
  pre  = per-pixel median VV (dB) over scenes in [event - pre_days, event - 1]
  post = per-pixel median VV (dB) over scenes in [event, event + post_days]
  threshold = Otsu split of post-event VV over the area, clamped to [-23, -15] dB (open water is about -20 dB or lower)
  flooded = post < threshold AND post - pre <= -3 dB, outside permanent water (JRC GSW) when available.
Limits: radar cannot see water under dense vegetation or between tall buildings (double bounce), radar shadow on
steep slopes looks like water (slope > 5 deg is excluded when a DEM is given), and wind-roughened water can be missed.
This is an independent check on Copernicus GFM (an ensemble of three algorithms on the same satellite), not a better one.
"""
import datetime as dt, json, time
import numpy as np, requests, rasterio
from rasterio.warp import reproject, Resampling

STAC = "https://planetarycomputer.microsoft.com/api/stac/v1/search"
TOKEN = "https://planetarycomputer.microsoft.com/api/sas/v1/token/sentinel-1-rtc"
ENV = dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif,.tiff", GDAL_HTTP_MAX_RETRY="3",
           GDAL_HTTP_RETRY_DELAY="2")
THR_MIN, THR_MAX, CHANGE_DB = -23.0, -15.0, -3.0
_tok = {"t": None, "exp": 0}


def _token():
    if _tok["t"] is None or time.time() > _tok["exp"]:
        _tok["t"] = requests.get(TOKEN, timeout=30).json()["token"]
        _tok["exp"] = time.time() + 1800
    return _tok["t"]


def search(bbox, start, end, limit=60):
    r = requests.post(STAC, json={"collections": ["sentinel-1-rtc"], "bbox": list(bbox), "datetime": f"{start}/{end}",
                                  "limit": limit}, timeout=60)
    r.raise_for_status()
    return [{"id": f["id"], "datetime": f["properties"]["datetime"], "orbit": f["properties"].get("sat:orbit_state"),
             "vv": f["assets"]["vv"]["href"]} for f in r.json()["features"] if "vv" in f["assets"]]


def _read_db(href, transform, shape, crs):
    out = np.full(shape, np.nan, np.float32)
    with rasterio.Env(**ENV):
        with rasterio.open(f"/vsicurl/{href}?{_token()}") as s:
            reproject(rasterio.band(s, 1), out, src_nodata=s.nodata if s.nodata is not None else 0, dst_nodata=np.nan,
                      dst_transform=transform, dst_crs=crs, resampling=Resampling.average)
    out[~(out > 0)] = np.nan
    return 10 * np.log10(out)


def _median_db(scenes, transform, shape, crs, max_scenes=12):
    stack = []
    for s in scenes[:max_scenes]:
        try:
            a = _read_db(s["vv"], transform, shape, crs)
        except Exception:
            continue
        if np.isfinite(a).any():
            stack.append(a)
    if not stack:
        return None, 0
    with np.errstate(all="ignore"):
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            return np.nanmedian(np.stack(stack), axis=0), len(stack)


def otsu_db(values, lo=-30.0, hi=5.0, bins=140):
    v = values[np.isfinite(values)]
    v = v[(v > lo) & (v < hi)]
    if v.size < 100:
        return None
    h, e = np.histogram(v, bins=bins, range=(lo, hi))
    c = (e[:-1] + e[1:]) / 2
    w0 = np.cumsum(h); w1 = w0[-1] - w0
    m0 = np.cumsum(h * c) / np.maximum(w0, 1); m1 = (np.sum(h * c) - np.cumsum(h * c)) / np.maximum(w1, 1)
    return float(c[np.argmax(w0 * w1 * (m0 - m1) ** 2)])


def classify(pre, post, perm_water=None, steep=None):
    thr_raw = otsu_db(post)
    thr = float(np.clip(thr_raw if thr_raw is not None else -18.0, THR_MIN, THR_MAX))
    seen = np.isfinite(pre) & np.isfinite(post)
    flooded = seen & (post < thr) & ((post - pre) <= CHANGE_DB)
    if perm_water is not None:
        flooded &= ~perm_water
    if steep is not None:
        flooded &= ~steep; seen &= ~steep
    return flooded, seen, thr, thr_raw


def flood_map(transform, shape, crs, bbox_wgs84, event_date, pre_days=30, post_days=12, perm_water=None, steep=None,
              pre_window=None, post_window=None):
    """pre_window / post_window: optional explicit (start, end) ISO dates overriding the event_date-based windows."""
    d = dt.date.fromisoformat(str(event_date))
    pw = pre_window or ((d - dt.timedelta(days=pre_days)).isoformat(), (d - dt.timedelta(days=1)).isoformat())
    qw = post_window or (d.isoformat(), (d + dt.timedelta(days=post_days)).isoformat())
    pre_sc = search(bbox_wgs84, *pw)
    post_sc = search(bbox_wgs84, *qw)
    if not pre_sc or not post_sc:
        return {"error": f"no Sentinel-1 scenes {'before' if not pre_sc else 'after'} the date for this area; widen the window",
                "n_pre": len(pre_sc), "n_post": len(post_sc)}
    pre, npre = _median_db(pre_sc, transform, shape, crs)
    post, npost = _median_db(post_sc, transform, shape, crs)
    if pre is None or post is None:
        return {"error": "Sentinel-1 scenes found but none could be read", "n_pre": npre, "n_post": npost}
    flooded, seen, thr, thr_raw = classify(pre, post, perm_water, steep)
    return {"flooded": flooded, "seen": seen, "pre_db": pre, "post_db": post, "threshold_db": round(thr, 2),
            "otsu_db": None if thr_raw is None else round(thr_raw, 2), "n_pre": npre, "n_post": npost,
            "pre_dates": sorted({s["datetime"][:10] for s in pre_sc}), "post_dates": sorted({s["datetime"][:10] for s in post_sc})}


def for_geometry(geom, event_date, pre_days=30, post_days=12):
    """Runs flood_map on a UTM grid over the drawn area; returns km2, dates, a PNG overlay and its corners."""
    import base64, io
    import rasterio.features, rasterio.transform
    from PIL import Image
    from pyproj import Transformer
    from shapely.geometry import shape
    from shapely.ops import transform as tf
    g = shape(geom); lon, lat = g.centroid.x, g.centroid.y
    crs = f"EPSG:{32600 + int((lon + 180) // 6) + 1}"
    to = Transformer.from_crs("EPSG:4326", crs, always_xy=True).transform
    back = Transformer.from_crs(crs, "EPSG:4326", always_xy=True).transform
    gu = tf(to, g); x0, y0, x1, y1 = gu.bounds
    cs = max(20.0, ((x1 - x0) * (y1 - y0) / 1.5e6) ** 0.5)      # <= ~1.5 M cells keeps a scene read to seconds
    nc, nr = int((x1 - x0) / cs) + 1, int((y1 - y0) / cs) + 1
    tr = rasterio.transform.from_origin(x0, y1, cs, cs)
    inside = rasterio.features.geometry_mask([gu], (nr, nc), tr, invert=True)
    perm = None
    try:
        import gsw_utils
        if gsw_utils.available():
            perm = gsw_utils.permanent_water_mask(tr, (nr, nc), crs)
    except Exception:
        perm = None
    r = flood_map(tr, (nr, nc), crs, g.bounds, event_date, pre_days, post_days, perm_water=perm)
    if r.get("error"):
        return r
    fl = r["flooded"] & inside; seen = r["seen"] & inside
    a = cs * cs / 1e6
    rgba = np.zeros((nr, nc, 4), np.uint8)
    rgba[fl] = (30, 110, 255, 200)
    if perm is not None:
        rgba[perm & inside] = (20, 40, 110, 170)
    buf = io.BytesIO(); Image.fromarray(rgba).save(buf, "PNG")
    xe, ye = x0 + nc * cs, y1 - nr * cs
    return {"flooded_km2": round(float(fl.sum() * a), 3), "observed_km2": round(float(seen.sum() * a), 3),
            "area_km2": round(float(inside.sum() * a), 3), "observed_fraction": round(float(seen.sum() / max(1, inside.sum())), 3),
            "permanent_water_km2": None if perm is None else round(float((perm & inside).sum() * a), 3),
            "threshold_db": r["threshold_db"], "otsu_db": r["otsu_db"], "n_pre_scenes": r["n_pre"], "n_post_scenes": r["n_post"],
            "pre_dates": r["pre_dates"], "post_dates": r["post_dates"], "cellsize_m": round(cs, 1),
            "overlay_png_b64": base64.b64encode(buf.getvalue()).decode(),
            "corners_wgs84": [list(back(x0, y1)), list(back(xe, y1)), list(back(xe, ye)), list(back(x0, ye))],
            "method": "Sentinel-1 VV before/after change detection (median dB; Otsu threshold clamped to -23..-15 dB; >=3 dB drop)",
            "source": "Sentinel-1 RTC, Microsoft Planetary Computer (Copernicus data)",
            "caution": "Radar misses water under dense crops/trees and in built-up streets, and wind can hide open water; an independent check on GFM, not ground truth."}
