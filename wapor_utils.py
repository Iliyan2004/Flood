"""FAO WaPOR v3 (Level 1, global, 300 m): crop biomass and water use, read as cloud-optimised GeoTIFFs from FAO's public
bucket (no login). Used to put a physical quantity on flooded cropland: tonnes of above-ground dry biomass produced per year in
the flooded crop cells (a year's production, so an upper bound on the standing crop at any one date), and the crops' actual
evapotranspiration (water use).
Layers: L1-TBP-A Total Biomass Production (kg/ha/yr, scale 1), L1-AETI-A actual evapotranspiration + interception
(mm/yr, scale 0.1). FAO WaPOR, https://data.apps.fao.org/wapor ; free and open access (FAO terms, attribute FAO WaPOR).
"""
import numpy as np, rasterio
from rasterio.warp import reproject, Resampling

BASE = "https://storage.googleapis.com/fao-gismgr-wapor-3-data/DATA/WAPOR-3/MAPSET"
LAYERS = {"TBP": ("L1-TBP-A", 1.0, "kg/ha/yr"), "AETI": ("L1-AETI-A", 0.1, "mm/yr")}
ENV = dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif", GDAL_HTTP_MAX_RETRY="3")
LATEST_YEAR = 2025


def layer_on_grid(layer, year, dst_transform, dst_shape, dst_crs):
    code, scale, _ = LAYERS[layer]
    out = np.full(dst_shape, np.nan, np.float32)
    url = f"/vsicurl/{BASE}/{code}/WAPOR-3.{code}.{year}.tif"
    with rasterio.Env(**ENV):
        with rasterio.open(url) as s:
            reproject(rasterio.band(s, 1), out, src_nodata=s.nodata, dst_nodata=np.nan, dst_transform=dst_transform,
                      dst_crs=dst_crs, resampling=Resampling.bilinear)
    out[out < 0] = np.nan
    return out * scale


def flooded_cropland(dst_transform, dst_shape, dst_crs, cropland, wet, year=LATEST_YEAR):
    """Biomass (t/yr) and water use in flooded cropland cells; falls back one year if the latest is unreadable."""
    for y in (year, year - 1):
        try:
            tbp = layer_on_grid("TBP", y, dst_transform, dst_shape, dst_crs)
            aeti = layer_on_grid("AETI", y, dst_transform, dst_shape, dst_crs)
            break
        except Exception as e:
            last = e
    else:
        raise last
    cell_ha = abs(dst_transform.a * dst_transform.e) / 1e4
    fc = cropland & wet & np.isfinite(tbp)
    return {"year": y, "flooded_cropland_km2": round(float(fc.sum()) * cell_ha / 100, 3),
            "biomass_t_per_yr_in_flooded_cropland": round(float(np.nansum(tbp[fc]) * cell_ha / 1000), 1),
            "mean_biomass_kg_ha": round(float(np.nanmean(tbp[fc])), 0) if fc.any() else None,
            "mean_crop_water_use_mm_yr": round(float(np.nanmean(aeti[fc])), 0) if fc.any() else None,
            "source": "FAO WaPOR v3 L1 (300 m): Total Biomass Production and AETI",
            "note": "A year's biomass production in the flooded crop cells: an upper bound on the standing crop at the flood date."}
