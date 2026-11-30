"""Paths to the optional lake datasets. Set environment variables or edit the defaults below.
Every function that needs a missing file returns an empty result instead of failing."""
import os
PATHS = {
    "HYDROLAKES_POINTS_SHP": os.environ.get("HYDROLAKES_POINTS_SHP", ""),  # HydroLAKES points (pour points) for your region
    "PMD_LAKES_SHP": os.environ.get("PMD_LAKES_SHP", ""),                  # a national glacial-lake inventory (polygons)
    "PAKISTAN_DEM": os.environ.get("GLOF_DEM", ""),                        # any DEM GeoTIFF, for lake elevation in preconditions
}


def get(name):
    return PATHS.get(name, "")
