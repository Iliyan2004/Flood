"""People exposed to flooding, from WorldPop 2025 constrained 100 m population (R2025A; Bondarenko et al., WorldPop,
University of Southampton; CC BY 4.0). 'Constrained' = people placed only in cells with mapped buildings.

Population is moved onto the flood grid with a mass-conserving sum (each 100 m cell's people are split over the finer grid by
area, or summed into a coarser grid), then counted where peak depth exceeds a threshold. Total people in the AOI are reported
alongside so the share can be judged. Depth bands follow the app's building bands (0.15 / 0.5 / 1.0 / 2.0 m).
"""
import os
import numpy as np
import rasterio
from rasterio.warp import reproject, Resampling

WORLDPOP_TIF = os.path.join(os.path.dirname(os.path.abspath(__file__)), "global_data", "worldpop", "pak_pop_2025_CN_100m.tif")
BANDS = [(0.15, 0.5, "0.15-0.5 m"), (0.5, 1.0, "0.5-1 m"), (1.0, 2.0, "1-2 m"), (2.0, 1e9, "over 2 m")]


def available():
    return os.path.exists(WORLDPOP_TIF)


def population_on_grid(dst_transform, dst_shape, dst_crs):
    """People per target cell (float32). Area-weighted: reproject density then multiply by target cell area."""
    with rasterio.open(WORLDPOP_TIF) as src:
        nod = src.nodata
        # people per m2 on the target grid via bilinear-free 'average' of density, then x cell area -> conserves totals
        dens = np.zeros(dst_shape, np.float32)
        src_cell_m2 = None
        # source is EPSG:4326 at 3 arc-second; per-pixel area varies with latitude -> convert to density first
        b = rasterio.warp.transform_bounds(dst_crs, src.crs, *rasterio.transform.array_bounds(*dst_shape, dst_transform))
        win = src.window(*b).round_offsets().round_lengths()
        win = win.intersection(rasterio.windows.Window(0, 0, src.width, src.height))
        a = src.read(1, window=win, boundless=False).astype(np.float64)
        if nod is not None: a[a == nod] = 0
        a[~np.isfinite(a)] = 0; a[a < 0] = 0
        wt = src.window_transform(win)
        rows = np.arange(a.shape[0]) + 0.5
        lat = wt.f + rows * wt.e
        px_m2 = (abs(wt.a) * 111320.0 * np.cos(np.radians(lat))) * (abs(wt.e) * 110574.0)
        d = (a / px_m2[:, None]).astype(np.float32)
        reproject(d, dens, src_transform=wt, src_crs=src.crs, src_nodata=None, dst_transform=dst_transform, dst_crs=dst_crs,
                  resampling=Resampling.average)
    cell_m2 = abs(dst_transform.a * dst_transform.e)
    return dens * cell_m2


def exposure(depth, pop, valid=None, wet=0.15):
    v = np.ones(depth.shape, bool) if valid is None else valid
    d = np.where(v, depth, 0)
    total = float(pop[v].sum())
    exposed = float(pop[(d > wet) & v].sum())
    bands = {lab: round(float(pop[(d > lo) & (d <= hi) & v].sum())) for lo, hi, lab in BANDS}
    return {"population_total": round(total), "population_exposed": round(exposed),
            "exposed_pct": round(100 * exposed / total, 2) if total else 0.0, "by_depth": bands, "wet_threshold_m": wet,
            "source": "WorldPop 2025 constrained 100 m (R2025A), CC BY 4.0"}
