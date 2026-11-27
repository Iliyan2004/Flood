"""
Polygon-to-DEM utilities for the Flood Information System.

LISFLOOD-FP only ever simulates a rectangle. An arbitrary user-drawn or
uploaded polygon is handled by: (1) cropping the source DEM to the
polygon's bounding box, (2) rasterizing the polygon as a mask and setting
NODATA outside it within that bounding box -- LISFLOOD-FP excludes NODATA
cells from computation, so this correctly simulates only the drawn shape
while still handing the solver a rectangular array.
"""
import hashlib
import json
import os

import numpy as np
import rasterio
from rasterio.mask import mask as rio_mask
from rasterio.warp import transform_geom
import geopandas as gpd
from shapely.geometry import shape, mapping


def polygon_geometry_hash(geojson_geom):
    """Cache key = hash of the actual geometry, not just a bbox/lat-lon+size,
    since arbitrary polygons (not just boxes) are now allowed."""
    canonical = json.dumps(geojson_geom, sort_keys=True)
    return hashlib.sha256(canonical.encode()).hexdigest()[:16]


def load_polygon_from_upload(file_path):
    """Accepts a .geojson or a zipped shapefile (.zip containing .shp/.dbf/...).
    Returns (geojson_geometry_in_wgs84, area_km2).

    Real, live-caught bug: a real, common zip layout -- many GIS tools
    (confirmed directly: a real "Islamabad Shapefile.zip" export) put the
    .shp/.dbf/... inside a named SUBFOLDER within the zip, not at the zip
    root. GDAL's plain `zip://<path>` form only finds a shapefile sitting
    at the zip's own top level; a nested one fails outright with
    "not recognized as being in a supported file format" even though the
    real .shp is genuinely right there. Fixed by trying the plain form
    first (the common/fast case), and on failure, scanning the zip's own
    real entry list for a real `.shp` member and retrying with GDAL's
    `zip://<path>!<internal path>` form, which does locate a nested
    file correctly -- confirmed directly against the real failing file."""
    if file_path.lower().endswith(".zip"):
        try:
            gdf = gpd.read_file(f"zip://{file_path}")
        except Exception:
            import zipfile
            with zipfile.ZipFile(file_path) as z:
                shp_entries = [n for n in z.namelist() if n.lower().endswith(".shp")]
            if not shp_entries:
                raise ValueError("This zip file doesn't contain a real .shp shapefile "
                                  "(checked every entry, including inside subfolders).")
            # A real zip could in principle bundle more than one shapefile
            # -- the first found is used, same "don't fail, use the real
            # first match" resilience pattern already established
            # elsewhere in this app for real-world messy inputs.
            gdf = gpd.read_file(f"zip://{file_path}!{shp_entries[0]}")
    else:
        gdf = gpd.read_file(file_path)
    if gdf.crs is None:
        gdf = gdf.set_crs("EPSG:4326")
    gdf = gdf.to_crs("EPSG:4326")
    geom = gdf.geometry.unary_union  # dissolve multiple features into one AOI
    area_km2 = _geodesic_area_km2(geom)
    return mapping(geom), area_km2


def _geodesic_area_km2(geom_wgs84):
    gdf = gpd.GeoDataFrame(geometry=[geom_wgs84], crs="EPSG:4326")
    # equal-area projection for Pakistan's latitude band, good enough for a UI area readout
    area_m2 = gdf.to_crs("EPSG:6933").geometry.area.iloc[0]
    return area_m2 / 1e6


def polygon_area_km2(geojson_geom):
    return _geodesic_area_km2(shape(geojson_geom))


def crop_dem_to_polygon(src_dem_path, geojson_geom_wgs84, out_ascii_path, target_cellsize_m=None,
                         fallback_src_crs=None):
    """Crops src_dem_path (any CRS rasterio can read) to the polygon's bounding
    box, masks cells outside the polygon to NODATA, and writes an ARC ASCII
    file at out_ascii_path (the format flood_model.py expects). Returns the
    header dict and the number of active (non-NODATA) cells.

    fallback_src_crs: ARC ASCII grids carry no CRS metadata (unlike GeoTIFF,
    which embeds it) -- used only when src.crs is None."""
    with rasterio.open(src_dem_path) as src:
        src_crs = src.crs or fallback_src_crs
        if src_crs is None:
            raise ValueError(f"{src_dem_path} has no embedded CRS and no fallback_src_crs was given")
        geom_in_src_crs = transform_geom("EPSG:4326", src_crs, geojson_geom_wgs84)
        out_image, out_transform = rio_mask(src, [geom_in_src_crs], crop=True, nodata=-9999, filled=True)
        data = out_image[0].astype("float64")
        nrows, ncols = data.shape
        cellsize = out_transform.a
        xll = out_transform.c
        yll = out_transform.f + nrows * out_transform.e  # e is negative
        # cells inside the polygon (rio_mask fills OUTSIDE with -9999; source voids keep the source's nodata, often NaN)
        from rasterio.features import geometry_mask
        inside = geometry_mask([geom_in_src_crs], (nrows, ncols), out_transform, invert=True)
        src_nod = src.nodata
    voids = inside & (~np.isfinite(data) | (data == -9999) | ((src_nod is not None) & np.isfinite(src_nod or 0) & (data == (src_nod if src_nod is not None else -1e30))))
    fill_info = {"voids_filled": int(voids.sum())}
    if voids.any():
        # the primary DEM's own cells bordering a void are unreliable (interpolation/edge artefacts: measured on GEM 15 m,
        # half of all >72-degree cells sit within 4 cells of a void), so a 4-cell band around each void is refilled too
        from scipy import ndimage as _nd
        band = inside & _nd.binary_dilation(voids, iterations=4) & ~voids
        fill_info["edge_band_cells"] = int(band.sum())
        voids = voids | band
        # 1) the 30 m SRTM where the primary DEM (e.g. GEM 15 m) has holes over glaciers / steep terrain
        try:
            import data_paths
            from rasterio.warp import reproject, Resampling
            alt = data_paths.get("PAKISTAN_DEM_SRTM30")
            if alt and os.path.abspath(alt) != os.path.abspath(src_dem_path) and os.path.exists(alt):
                tmp = np.full((nrows, ncols), np.nan, np.float64)
                with rasterio.open(alt) as a:
                    reproject(rasterio.band(a, 1), tmp, src_nodata=a.nodata, dst_nodata=np.nan, dst_transform=out_transform,
                              dst_crs=src_crs, resampling=Resampling.bilinear)
                ok = voids & np.isfinite(tmp) & (tmp > -500)
                # Delta-surface fill (Grohman, Kroenung & Strebeck 2006, PE&RS 72:3): the primary DEM and SRTM differ by
                # tens to hundreds of metres around glacier voids (bare-earth DTM vs ice-surface DSM); pasting raw SRTM left
                # cliffs at every seam that made the solver create water. The difference (primary - SRTM) measured on the
                # void edges is spread smoothly across each void and added to SRTM, so the fill meets the primary DEM.
                from scipy import ndimage
                good = inside & np.isfinite(data) & (data != -9999) & np.isfinite(tmp)
                edge = good & ndimage.binary_dilation(voids, iterations=2)
                if edge.sum() >= 3:
                    diff = np.where(edge, data - tmp, np.nan)
                    _, (ir, ic) = ndimage.distance_transform_edt(~edge, return_indices=True)
                    dfill = diff[ir, ic]
                    # smooth the nearest-edge delta inside voids (normalised Gaussian over edge samples)
                    sig = max(3.0, 300.0 / max(cellsize, 1.0))
                    num = ndimage.gaussian_filter(np.where(edge, diff, 0.0), sig)
                    den = ndimage.gaussian_filter(edge.astype(float), sig)
                    dsm = np.where(den > 1e-3, num / np.maximum(den, 1e-9), dfill)
                    delta = np.where(np.isfinite(dsm), dsm, dfill)
                    fill_info["delta_median_m"] = round(float(np.nanmedian(diff[edge])), 2)
                else:
                    delta = np.zeros_like(tmp)
                data[ok] = tmp[ok] + delta[ok]; voids &= ~ok
                fill_info["filled_from_srtm30"] = int(ok.sum())
        except Exception as e:
            fill_info["srtm_fill_error"] = str(e)[:200]
        # 2) anything left: nearest valid elevation
        if voids.any():
            from scipy import ndimage
            good = inside & np.isfinite(data) & (data != -9999)
            if good.any():
                _, (ir, ic) = ndimage.distance_transform_edt(~good, return_indices=True)
                data[voids] = data[ir[voids], ic[voids]]
                fill_info["filled_nearest"] = int(voids.sum())
    data[~inside | ~np.isfinite(data)] = -9999
    if fill_info["voids_filled"]:
        print(f"[dem] filled {fill_info} void cells inside the area", flush=True)

    active_cells = int((data != -9999).sum())

    header = dict(ncols=ncols, nrows=nrows, xllcorner=xll, yllcorner=yll, cellsize=cellsize,
                  src_crs=str(src_crs))
    with open(out_ascii_path, "w") as f:
        f.write(f"ncols         {ncols}\n")
        f.write(f"nrows         {nrows}\n")
        f.write(f"xllcorner     {xll}\n")
        f.write(f"yllcorner     {yll}\n")
        f.write(f"cellsize      {cellsize}\n")
        f.write(f"NODATA_value  -9999\n")
        np.savetxt(f, data, fmt="%.4f")

    return header, active_cells, ncols * nrows
