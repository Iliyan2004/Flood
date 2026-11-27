"""Observed flood extent from the Copernicus Global Flood Monitoring (GFM) product.

GFM maps flooding automatically from every Sentinel-1 image (20 m, Equi7 grid, archive 2015-present, usually < 8 h after
acquisition). A pixel is flooded when at least two of three independent algorithms (TU Wien, DLR, LIST) agree. Each scene also
carries a reference (normal) water mask and an exclusion mask (radar shadow/layover, dense urban, sand, where SAR cannot see water).
References: Wagner et al. 2026, Remote Sensing of Environment 333, 115108; JRC131351 (GFM quality report, 2023).

Access: the open EODC STAC catalogue (no account). Files are cloud-optimised GeoTIFFs, so only the window covering the area is
read over HTTP. Results are cached on disk keyed by the target grid and date range.

Raster values (checked on real files): flood/water masks 1 = yes, 0 = no, 255 = outside the scene swath (not observed).
"""
import hashlib, json, os, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import requests
import rasterio
from rasterio.warp import reproject, Resampling, transform_bounds

STAC_SEARCH = "https://stac.eodc.eu/api/v1/search"
COLLECTION = "GFM"
CACHE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gfm_cache")
os.makedirs(CACHE_DIR, exist_ok=True)
NODATA = 255
ASSETS = ("ensemble_flood_extent", "reference_water_mask", "exclusion_mask")
GDAL_ENV = dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif", GDAL_HTTP_MULTIRANGE="YES",
                GDAL_HTTP_MERGE_CONSECUTIVE_RANGES="YES", VSI_CACHE="TRUE", GDAL_HTTP_MAX_RETRY="3", GDAL_HTTP_RETRY_DELAY="1")


def search_scenes(bbox_wgs84, start, end, max_items=400, timeout=30):
    """STAC search. bbox (minlon, minlat, maxlon, maxlat); start/end ISO dates. Returns list of {id, datetime, hrefs}."""
    body = {"collections": [COLLECTION], "bbox": list(bbox_wgs84), "datetime": f"{start}T00:00:00Z/{end}T23:59:59Z", "limit": 100}
    out, url = [], STAC_SEARCH
    while url and len(out) < max_items:
        for attempt in range(3):
            try:
                r = requests.post(url, json=body, timeout=timeout); r.raise_for_status(); d = r.json(); break
            except requests.RequestException:
                if attempt == 2: raise
                time.sleep(2 * (attempt + 1))
        for f in d.get("features", []):
            a = f.get("assets", {})
            if "ensemble_flood_extent" not in a: continue
            out.append({"id": f["id"], "datetime": f["properties"].get("datetime"),
                        "hrefs": {k: a[k]["href"] for k in ASSETS if k in a}})
        nxt = [l for l in d.get("links", []) if l.get("rel") == "next"]
        if not nxt: break
        url = nxt[0]["href"]; body = nxt[0].get("body", body) if nxt[0].get("method", "GET") == "POST" else None
        if body is None:  # GET-style pagination
            r = requests.get(url, timeout=timeout); r.raise_for_status(); d = r.json()
            break
    return sorted(out, key=lambda s: s["datetime"] or "")


def _read_onto(href, dst_transform, dst_shape, dst_crs, tries=3):
    """Read one GFM file onto the target grid; retries transient HTTP read errors, returns None if it keeps failing."""
    for k in range(tries):
        try:
            return _read_onto_once(href, dst_transform, dst_shape, dst_crs)
        except Exception as e:
            last = e
            time.sleep(1.5 * (k + 1))
    print(f"[gfm] skipped unreadable file {href.rsplit('/', 1)[-1]}: {last}")
    return None


def _read_onto_once(href, dst_transform, dst_shape, dst_crs):
    dst = np.full(dst_shape, NODATA, dtype=np.uint8)
    with rasterio.Env(**GDAL_ENV):
        with rasterio.open("/vsicurl/" + href) as src:
            # skip scenes that do not overlap the target at all (cheap header check)
            l, b, r_, t = transform_bounds(dst_crs, src.crs, *rasterio.transform.array_bounds(*dst_shape, dst_transform))
            sb = src.bounds
            if r_ < sb.left or l > sb.right or t < sb.bottom or b > sb.top:
                return dst
            reproject(rasterio.band(src, 1), dst, src_nodata=NODATA, dst_nodata=NODATA, dst_transform=dst_transform,
                      dst_crs=dst_crs, resampling=Resampling.nearest)
    return dst


def _cache_key(dst_transform, dst_shape, dst_crs, start, end, mode):
    s = json.dumps([list(dst_transform)[:6], list(dst_shape), str(dst_crs), start, end, mode, "v1"])
    return hashlib.sha1(s.encode()).hexdigest()[:20]


def observed_flood_on_grid(dst_transform, dst_shape, dst_crs, start, end, mode="max", workers=12, max_scenes=60):
    """Observed GFM flooding resampled onto a target grid (e.g. a run's DEM grid).

    mode="max": flooded if flooded in ANY scene in the window (GFM's own 'maximum flood extent' idea).
    mode="latest": per pixel, the most recent scene that observed it.
    Returns dict: flooded (bool), observed (bool: seen by at least one scene), reference_water (bool),
    exclusion (bool), n_scenes, scenes (ids/dates), cached (bool).
    """
    key = _cache_key(dst_transform, dst_shape, dst_crs, start, end, mode)
    cp = os.path.join(CACHE_DIR, key + ".npz")
    if os.path.exists(cp):
        z = np.load(cp, allow_pickle=False)
        meta = json.load(open(cp.replace(".npz", ".json")))
        return {"flooded": z["flooded"], "observed": z["observed"], "reference_water": z["reference_water"],
                "exclusion": z["exclusion"], **meta, "cached": True}
    bounds = rasterio.transform.array_bounds(*dst_shape, dst_transform)
    bbox = transform_bounds(dst_crs, "EPSG:4326", *bounds)
    scenes = search_scenes(bbox, start, end)
    if mode == "latest":
        scenes = scenes[::-1]
    scenes = scenes[:max_scenes] if mode == "latest" else scenes[-max_scenes:]
    flooded = np.zeros(dst_shape, bool); observed = np.zeros(dst_shape, bool)
    refw = np.zeros(dst_shape, bool); excl = np.zeros(dst_shape, bool); decided = np.zeros(dst_shape, bool)
    print(f"[gfm] {len(scenes)} scenes to read", flush=True)
    used, failed = [], []

    def _scene(sc):
        """Read one scene's three files and reduce them to small boolean masks at once (bounded memory)."""
        out = {}
        for a in ASSETS:
            if a not in sc["hrefs"]:
                continue
            arr = _read_onto(sc["hrefs"][a], dst_transform, dst_shape, dst_crs)
            if arr is None:
                failed.append(f"{sc['id']}:{a}")
                continue
            if a == "ensemble_flood_extent":
                seen = arr != NODATA
                if not seen.any():
                    return None
                out["seen"] = seen; out["flood"] = arr == 1
            else:
                out[a] = arr == 1
            del arr
        return out if "seen" in out else None

    # chunks of `workers` scenes: at most ~workers scenes of masks in memory, applied in date order
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for k in range(0, len(scenes), workers):
            chunk = scenes[k:k + workers]
            for sc, d in zip(chunk, ex.map(_scene, chunk)):
                if d is None:
                    continue
                seen = d["seen"]
                used.append({"id": sc["id"], "datetime": sc["datetime"], "observed_fraction": round(float(seen.mean()), 3)})
                if mode == "latest":
                    take = seen & ~decided
                    flooded[take] = d["flood"][take]; decided |= seen
                else:
                    flooded |= d["flood"]
                observed |= seen
                if "reference_water_mask" in d: refw |= d["reference_water_mask"]
                if "exclusion_mask" in d: excl |= d["exclusion_mask"]
            print(f"[gfm] {min(k + workers, len(scenes))}/{len(scenes)} scenes", flush=True)
    # GFM's own flood layer already excludes reference water; keep it that way and never call excluded pixels flooded
    flooded &= ~excl
    meta = {"n_scenes": len(used), "scenes": used, "files_unreadable": failed, "start": start, "end": end, "mode": mode}
    np.savez_compressed(cp, flooded=flooded, observed=observed, reference_water=refw, exclusion=excl)
    json.dump(meta, open(cp.replace(".npz", ".json"), "w"))
    return {"flooded": flooded, "observed": observed, "reference_water": refw, "exclusion": excl, **meta, "cached": False}


def summary_stats(res, cell_area_m2, valid=None):
    v = np.ones_like(res["flooded"]) if valid is None else valid
    return {"flooded_km2": round(float((res["flooded"] & v).sum() * cell_area_m2 / 1e6), 4),
            "observed_km2": round(float((res["observed"] & v).sum() * cell_area_m2 / 1e6), 4),
            "observed_fraction": round(float((res["observed"] & v).sum() / max(1, v.sum())), 3),
            "reference_water_km2": round(float((res["reference_water"] & v).sum() * cell_area_m2 / 1e6), 4),
            "excluded_km2": round(float((res["exclusion"] & v).sum() * cell_area_m2 / 1e6), 4),
            "n_scenes": res["n_scenes"]}
