"""Lake-outburst hydrograph and point-source release; national susceptibility, WaPOR, GRACE helpers (offline parts)."""
import os
import numpy as np
import pytest

import glof_utils, flood_model, damage_utils


def test_outburst_hydrograph_conserves_volume_and_peak():
    h = glof_utils.outburst_hydrograph(38.987e6, 3737)
    t = np.array(h["times_hr"]) * 3600; q = np.array(h["q_m3s"])
    assert abs(np.trapezoid(q, t) - 38.987e6) / 38.987e6 < 1e-3
    assert abs(q.max() - 3737) < 1 and q[0] == 0 and q[-1] == 0
    assert abs(h["duration_hr"] - 2 * 38.987e6 / 3737 / 3600) < 1e-3


def test_outburst_rise_uses_froehlich_breach_time_when_height_given():
    v, hb = 5e6, 30.0
    h = glof_utils.outburst_hydrograph(v, glof_utils.froehlich_breach_discharge_m3s(v, hb), breach_height_m=hb)
    tf = glof_utils.froehlich_breach_time_hr(v, hb)
    assert abs(h["time_to_peak_hr"] - min(tf, 0.8 * h["duration_hr"])) < 1e-3 and "Froehlich" in h["rise_basis"]


def test_lake_release_finds_spill_of_closed_basin():
    # bowl (lake basin) at the centre of a plane sloping to the south edge; rim lowest on its south side
    n = 60
    yy, xx = np.mgrid[0:n, 0:n].astype(float)
    dem = 100 - 0.5 * yy                               # slopes down towards the south (row n)
    bowl = np.hypot(yy - 30, xx - 30) < 8
    dem[bowl] = dem[bowl] - 10                          # a closed hollow
    cells, info = flood_model.lake_release_cells(dem, -9999.0, 30, 30, 15.0, breach_width_m=15)
    r0, c0 = info["release_rc"]
    assert info["release"].startswith("spill point")
    assert r0 > 30 and np.hypot(r0 - 30, c0 - 30) >= 7   # on the downhill rim, outside the hollow


def test_lake_release_on_slope_stays_at_point():
    dem = np.tile(np.linspace(200, 100, 40)[:, None], (1, 40))
    cells, info = flood_model.lake_release_cells(dem, -9999.0, 10, 20, 15.0, breach_width_m=45)
    assert info["release"] == "lake point" and info["n_release_cells"] == 9


def test_damage_curves_are_published_huizinga_asia():
    bu = damage_utils.DEPTH_DAMAGE_CURVES_ASIA["Built-up"]; cr = damage_utils.DEPTH_DAMAGE_CURVES_ASIA["Cropland"]
    f = lambda c, d: float(np.interp(d, c["depths"], c["damage"]))
    assert abs(f(bu, 0.5) - 0.327) < 1e-9 and abs(f(bu, 3) - 0.870) < 1e-9 and abs(f(bu, 6) - 1.0) < 1e-9
    assert abs(f(cr, 1) - 0.370) < 1e-9 and abs(f(cr, 4) - 0.834) < 1e-9


def test_point_source_written_to_bci(tmp_path):
    hdr = dict(ncols=10, nrows=10, cellsize=15.0, xllcorner=1000.0, yllcorner=2000.0)
    p = tmp_path / "x.bci"
    flood_model.write_bci_file(str(p), hdr, [], inflows=[{"edge": "P", "point_xy": (1007.5, 2007.5),
                                                          "point_xys": [(1007.5, 2007.5), (1022.5, 2007.5)], "bdy_name": "river1",
                                                          "start_m": 0, "end_m": 30}])
    lines = [l for l in p.read_text().splitlines() if l.startswith("P ")]
    assert len(lines) == 2 and all("QVAR" in l and "river1" in l for l in lines)


@pytest.mark.skipif(not os.path.exists(os.path.join(os.path.dirname(__file__), "..", "global_data", "fsm_pk", "fsm_lgbm_pakistan.tif")),
                    reason="FSM-PK not downloaded")
def test_fsm_pk_classes_over_known_flood_plain():
    import fsm_pk_utils
    g = {"type": "Polygon", "coordinates": [[[67.6, 27.3], [67.8, 27.3], [67.8, 27.5], [67.6, 27.5], [67.6, 27.3]]]}
    r = fsm_pk_utils.for_geometry(g)
    pct = {k: v["pct"] for k, v in r["classes"].items()}
    assert abs(sum(pct.values()) - 100) < 1 and pct["very high"] > 50 and r["overlay_png_b64"]
