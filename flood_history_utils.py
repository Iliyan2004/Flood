"""Past floods at an area.

1. Dartmouth Flood Observatory (DFO) Global Active Archive of Large Flood Events (Brakenridge, DFO, Univ. of Colorado),
   Pakistan subset stored locally (global_data/dfo/dfo_pakistan.geojson): event outline, dates, deaths, displaced, cause,
   severity, 1985-2021. Terms: open for scholarly/educational use; ask DFO before commercial redistribution.
2. Copernicus GFM yearly maximum observed extent (Sentinel-1, 2015-present, Copernicus open licence), computed on demand for
   the area through gfm_utils (June-October monsoon window by default).
"""
import json, os, datetime as dt
from shapely.geometry import shape

DFO_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "global_data", "dfo", "dfo_pakistan.geojson")
_DFO = None


def _dfo():
    global _DFO
    if _DFO is None:
        feats = json.load(open(DFO_PATH))["features"] if os.path.exists(DFO_PATH) else []
        _DFO = []
        for f in feats:
            try:
                g = shape(f["geometry"])
            except Exception:
                continue
            p = f["properties"]
            def d(ms): return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).date().isoformat() if ms else None
            _DFO.append((g, {"id": int(p.get("ID") or 0), "began": d(p.get("BEGAN")), "ended": d(p.get("ENDED")),
                             "dead": p.get("DEAD"), "displaced": p.get("DISPLACED"), "cause": p.get("MAINCAUSE"),
                             "severity": p.get("SEVERITY"), "area_km2": p.get("AREA"), "validation": p.get("VALIDATION")}))
    return _DFO


def dfo_events_for(geom_wgs84):
    a = shape(geom_wgs84)
    out = [dict(p) for g, p in _dfo() if g.intersects(a)]
    return sorted(out, key=lambda e: e["began"] or "", reverse=True)


def gfm_yearly(dst_transform, dst_shape, dst_crs, cell_area_m2, valid, years, months=(6, 10)):
    import gfm_utils
    rows = []
    for y in years:
        try:
            r = gfm_utils.observed_flood_on_grid(dst_transform, dst_shape, dst_crs, f"{y}-{months[0]:02d}-01",
                                                 f"{y}-{months[1]:02d}-31", mode="max")
            s = gfm_utils.summary_stats(r, cell_area_m2, valid)
            rows.append({"year": y, **s})
        except Exception as e:
            rows.append({"year": y, "error": str(e)[:200]})
    return rows
