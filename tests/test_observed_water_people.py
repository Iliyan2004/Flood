"""Tests for the satellite / water / population / flood-history modules (no network: GFM fetch is monkeypatched)."""
import json, os
import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin

import gfm_utils, gsw_utils, population_utils, flood_history_utils

# 3 km box near Manchar Lake (Sindh), UTM 42N, 30 m
TR = from_origin(600000, 3040000, 30, 30)
SHAPE = (100, 100)
CRS = "EPSG:32642"


@pytest.mark.skipif(not gsw_utils.available(), reason="JRC GSW tiles not downloaded")
def test_permanent_water_mask_is_boolean_and_bounded():
    m = gsw_utils.permanent_water_mask(TR, SHAPE, CRS)
    assert m.dtype == bool and m.shape == SHAPE
    occ = gsw_utils.layer_on_grid("occurrence", TR, SHAPE, CRS)
    o = np.where(occ == 255, 0, occ)
    assert not (m & (o < 50)).any()  # never water where occurrence < 50 %


@pytest.mark.skipif(not population_utils.available(), reason="WorldPop not downloaded")
def test_population_conserves_total_against_direct_sum():
    """People moved onto a UTM grid must match a direct sum of the WorldPop pixels over the same ground (within 10 %)."""
    tr = from_origin(400000, 3500000, 100, 100)  # ~Lahore-ish? keep inside Pakistan: 42N 400 km E, 3500 km N
    shp = (100, 100)
    pop = population_utils.population_on_grid(tr, shp, CRS)
    from rasterio.warp import transform_bounds
    b = transform_bounds(CRS, "EPSG:4326", *rasterio.transform.array_bounds(*shp, tr))
    with rasterio.open(population_utils.WORLDPOP_TIF) as s:
        a = s.read(1, window=s.window(*b))
    a = a[(a > 0) & np.isfinite(a)].sum()
    if a < 100:
        pytest.skip("too few people in test box")
    assert abs(pop.sum() - a) / a < 0.10


def test_exposure_counts_only_wet_valid_cells():
    depth = np.array([[0.0, 0.2], [1.5, 3.0]])
    pop = np.array([[10.0, 20.0], [30.0, 40.0]])
    valid = np.array([[True, True], [True, False]])
    e = population_utils.exposure(depth, pop, valid, wet=0.15)
    assert e["population_total"] == 60 and e["population_exposed"] == 50
    assert e["by_depth"]["0.15-0.5 m"] == 20 and e["by_depth"]["1-2 m"] == 30 and e["by_depth"]["over 2 m"] == 0


def test_gfm_combines_scenes_max_and_latest(monkeypatch, tmp_path):
    monkeypatch.setattr(gfm_utils, "CACHE_DIR", str(tmp_path))
    scenes = [{"id": "a", "datetime": "2022-09-01T00:00:00Z", "hrefs": {k: f"a/{k}" for k in gfm_utils.ASSETS}},
              {"id": "b", "datetime": "2022-09-05T00:00:00Z", "hrefs": {k: f"b/{k}" for k in gfm_utils.ASSETS}}]
    monkeypatch.setattr(gfm_utils, "search_scenes", lambda *a, **k: scenes)
    A = np.array([[1, 0], [255, 1]], np.uint8); Bv = np.array([[0, 0], [1, 255]], np.uint8)
    def fake(href, tr, shp, crs):
        sc, asset = href.split("/")
        if asset == "ensemble_flood_extent": return A if sc == "a" else Bv
        return np.zeros(shp, np.uint8)
    monkeypatch.setattr(gfm_utils, "_read_onto", fake)
    tr = from_origin(0, 2, 1, 1)
    r = gfm_utils.observed_flood_on_grid(tr, (2, 2), CRS, "2022-09-01", "2022-09-06", mode="max")
    assert r["flooded"].tolist() == [[True, False], [True, True]] and r["observed"].all() and r["n_scenes"] == 2
    r2 = gfm_utils.observed_flood_on_grid(tr, (2, 2), CRS, "2022-09-01", "2022-09-06", mode="latest")
    # latest scene (b) wins where it saw the ground; a only where b did not observe
    assert r2["flooded"].tolist() == [[False, False], [True, True]]
    r3 = gfm_utils.observed_flood_on_grid(tr, (2, 2), CRS, "2022-09-01", "2022-09-06", mode="max")
    assert r3["cached"]


def test_dfo_events_filter_by_geometry():
    if not os.path.exists(flood_history_utils.DFO_PATH):
        pytest.skip("DFO archive not downloaded")
    sindh = {"type": "Polygon", "coordinates": [[[67.5, 27.2], [67.9, 27.2], [67.9, 27.6], [67.5, 27.6], [67.5, 27.2]]]}
    ev = flood_history_utils.dfo_events_for(sindh)
    assert len(ev) > 0 and all("began" in e for e in ev)
    sea = {"type": "Polygon", "coordinates": [[[60.0, 15.0], [60.1, 15.0], [60.1, 15.1], [60.0, 15.1], [60.0, 15.0]]]}
    assert flood_history_utils.dfo_events_for(sea) == []
