"""Permanent / seasonal surface water from the JRC Global Surface Water dataset v1.4 (Pekel et al. 2016, Nature 540:418;
30 m Landsat, 1984-2021; free, no restriction of use; attribution 'Source: EC JRC/Google').

Local tiles (10 deg, EPSG:4326) covering Pakistan live in global_data/gsw/ (occurrence, seasonality, transitions).
  occurrence  : % of valid observations that were water, 0-100 (255 = no data)
  seasonality : number of months water is present in a typical year, 0-12
  transitions : 1 permanent, 2 new permanent, 3 lost permanent, 4 seasonal, 5 new seasonal, 6 lost seasonal,
                7 seasonal->permanent, 8 permanent->seasonal, 9 ephemeral permanent, 10 ephemeral seasonal

Used to separate "normal" water (rivers, lakes, reservoirs) from flood water, so flooded area does not count the river itself.
Default rule for "permanent water": occurrence >= 50 % AND seasonality >= 9 months (water in most observations and most of the
year), matching the usual JRC definition of permanent water (water all 12 months) relaxed for the 30 m mixed-pixel edges.
"""
import os, glob
import numpy as np
import rasterio
from rasterio.warp import reproject, Resampling
import rasterio.warp

GSW_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "global_data", "gsw")
_VRT = {}


def _tiles(layer):
    if layer not in _VRT:
        _VRT[layer] = sorted(glob.glob(os.path.join(GSW_DIR, f"{layer}_*.tif")))
        if not _VRT[layer]: raise FileNotFoundError(f"GSW {layer} tiles missing in {GSW_DIR}")
    return _VRT[layer]


def available():
    return bool(glob.glob(os.path.join(GSW_DIR, "occurrence_*.tif")))


def layer_on_grid(layer, dst_transform, dst_shape, dst_crs, resampling=Resampling.nearest):
    dst = np.full(dst_shape, 255, dtype=np.uint8)
    wb = rasterio.warp.transform_bounds(dst_crs, "EPSG:4326", *rasterio.transform.array_bounds(*dst_shape, dst_transform))
    for f in _tiles(layer):
        with rasterio.open(f) as src:
            b = src.bounds
            if wb[2] < b.left or wb[0] > b.right or wb[3] < b.bottom or wb[1] > b.top: continue
            tmp = np.full(dst_shape, 255, dtype=np.uint8)
            reproject(rasterio.band(src, 1), tmp, src_nodata=255, dst_nodata=255, dst_transform=dst_transform,
                      dst_crs=dst_crs, resampling=resampling)
            m = tmp != 255; dst[m] = tmp[m]
    return dst


def permanent_water_mask(dst_transform, dst_shape, dst_crs, occ_min=50, season_min=9, cellsize_m=None):
    """Bool mask of normal water on the target grid. When the target cell is coarser than 30 m, occurrence is averaged
    (so a 29 m+ cell is water if its average occurrence passes the threshold), else nearest."""
    res = Resampling.average if (cellsize_m or 0) > 45 else Resampling.nearest
    occ = layer_on_grid("occurrence", dst_transform, dst_shape, dst_crs, res)
    sea = layer_on_grid("seasonality", dst_transform, dst_shape, dst_crs, res)
    occ_v = np.where(occ == 255, 0, occ); sea_v = np.where(sea == 255, 0, sea)
    return (occ_v >= occ_min) & (sea_v >= season_min)


def water_summary(dst_transform, dst_shape, dst_crs, cell_area_m2, valid=None):
    occ = layer_on_grid("occurrence", dst_transform, dst_shape, dst_crs)
    v = np.ones(dst_shape, bool) if valid is None else valid
    o = np.where(occ == 255, 0, occ)
    perm = permanent_water_mask(dst_transform, dst_shape, dst_crs)
    return {"permanent_water_km2": round(float((perm & v).sum() * cell_area_m2 / 1e6), 4),
            "ever_water_km2": round(float(((o > 0) & v).sum() * cell_area_m2 / 1e6), 4)}
