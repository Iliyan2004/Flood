"""National flood susceptibility maps for Pakistan (FSM-PK), 30 m, five classes.

Waleed, M. & Sajjad, M. (2025) High-resolution flood susceptibility mapping and exposure assessment in Pakistan.
International Journal of Disaster Risk Reduction 121, 105442 (corrigendum 10.1016/j.ijdrr.2025.105842).
Data: Zenodo 10.5281/zenodo.18513601 (LightGBM, reported accuracy 0.85; XGBoost). Licence CC BY-NC-SA 4.0:
non-commercial use with attribution; ask the authors before any paid deployment.
Classes 1 very low ... 5 very high; 255 no data. Stored locally (global_data/fsm_pk), EPSG:3395.
It is a susceptibility index from terrain/land-cover/rainfall conditioning factors, not a depth or a probability.
"""
import base64, io, os
import numpy as np
import rasterio
from rasterio.warp import reproject, Resampling, transform_bounds

DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "global_data", "fsm_pk")
FILES = {"lgbm": os.path.join(DIR, "fsm_lgbm_pakistan.tif"), "xgboost": os.path.join(DIR, "fsm_xgboost_pakistan.tif")}
CLASSES = {1: "very low", 2: "low", 3: "moderate", 4: "high", 5: "very high"}
COLORS = {1: (26, 150, 65), 2: (166, 217, 106), 3: (255, 255, 191), 4: (253, 174, 97), 5: (215, 25, 28)}
CITATION = ("Waleed & Sajjad (2025), IJDRR 121:105442; data Zenodo 10.5281/zenodo.18513601, CC BY-NC-SA 4.0 "
            "(non-commercial; ask the authors before paid use).")


def available(model="lgbm"):
    return os.path.exists(FILES[model])


def classes_on_grid(dst_transform, dst_shape, dst_crs, model="lgbm"):
    out = np.full(dst_shape, 255, np.uint8)
    with rasterio.open(FILES[model]) as src:
        reproject(rasterio.band(src, 1), out, src_nodata=255, dst_nodata=255, dst_transform=dst_transform,
                  dst_crs=dst_crs, resampling=Resampling.mode if abs(dst_transform.a) > 45 else Resampling.nearest)
    return out


def class_summary(cls, cell_area_m2, valid=None):
    v = (cls != 255) & (cls != 0) if valid is None else valid & (cls != 255) & (cls != 0)
    tot = int(v.sum())
    rows = {CLASSES[k]: {"km2": round(float((v & (cls == k)).sum() * cell_area_m2 / 1e6), 3),
                         "pct": round(100.0 * float((v & (cls == k)).sum()) / max(1, tot), 1)} for k in CLASSES}
    return {"classes": rows, "covered_km2": round(tot * cell_area_m2 / 1e6, 3)}


def agreement_with_run(cls, wet, valid):
    """Share of the run's wet cells in each susceptibility class, and the run's wet fraction per class (a monotonic
    rise from 'very low' to 'very high' means the two independent methods agree on where flooding concentrates)."""
    v = valid & (cls != 255) & (cls != 0)
    w = wet & v
    out = {}
    for k, name in CLASSES.items():
        c = v & (cls == k)
        out[name] = {"share_of_wet_pct": round(100.0 * float((w & c).sum()) / max(1, w.sum()), 1),
                     "wet_fraction_in_class_pct": round(100.0 * float((w & c).sum()) / max(1, c.sum()), 1)}
    return out


def overlay_png(cls):
    from PIL import Image
    rgba = np.zeros(cls.shape + (4,), np.uint8)
    for k, (r, g, b) in COLORS.items():
        m = cls == k
        rgba[m] = (r, g, b, 150)
    buf = io.BytesIO(); Image.fromarray(rgba, "RGBA").save(buf, "PNG", optimize=True)
    return base64.b64encode(buf.getvalue()).decode()


def for_geometry(geom_wgs84, model="lgbm", max_cells=3_000_000):
    """Classes over a drawn area on a local UTM grid (30 m, coarsened to stay under max_cells) + map overlay."""
    from shapely.geometry import shape
    from shapely.ops import transform as tf
    from pyproj import Transformer
    import rasterio.features
    g = shape(geom_wgs84); lon, lat = g.centroid.x, g.centroid.y
    epsg = 32600 + int((lon + 180) // 6) + 1
    gu = tf(Transformer.from_crs("EPSG:4326", f"EPSG:{epsg}", always_xy=True).transform, g)
    minx, miny, maxx, maxy = gu.bounds
    cs = max(30.0, ((maxx - minx) * (maxy - miny) / max_cells) ** 0.5)
    nc, nr = int((maxx - minx) / cs) + 1, int((maxy - miny) / cs) + 1
    tr = rasterio.transform.from_origin(minx, maxy, cs, cs)
    inside = rasterio.features.geometry_mask([gu], (nr, nc), tr, invert=True)
    cls = classes_on_grid(tr, (nr, nc), f"EPSG:{epsg}", model)
    cls = np.where(inside, cls, 255).astype(np.uint8)
    # overlay is shipped as a WGS84-bounded image: reproject the class grid to lon/lat for the map
    wb = transform_bounds(f"EPSG:{epsg}", "EPSG:4326", minx, miny, maxx, maxy)
    w = max(64, min(1600, nc)); h = max(64, int(w * (wb[3] - wb[1]) / max(1e-9, (wb[2] - wb[0]) * np.cos(np.radians(lat)))))
    h = min(h, 1600)
    trg = rasterio.transform.from_bounds(*wb, w, h)
    cg = np.full((h, w), 255, np.uint8)
    reproject(cls, cg, src_transform=tr, src_crs=f"EPSG:{epsg}", src_nodata=255, dst_transform=trg, dst_crs="EPSG:4326",
              dst_nodata=255, resampling=Resampling.nearest)
    return {**class_summary(cls, cs * cs), "model": model, "cellsize_m": round(cs, 1), "citation": CITATION,
            "overlay_png_b64": overlay_png(cg), "bounds_wgs84": list(wb)}
