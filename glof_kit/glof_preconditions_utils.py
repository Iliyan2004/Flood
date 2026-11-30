"""Pre-GLOF melt-season preconditions at a glacial lake (screening indicator, not a prediction).

Basis: the 2025 Talidas GLOF (Khan, Johnston & Jacobs 2026, Remote Sensing 18:1329) followed rapid lake growth in the
warmest melt season of the record with early, persistent snow depletion relative to 2000-2024; the authors argue sustained
climatic anomalies can destabilise moraine-dammed lakes without a discrete trigger. This module ranks the current season
at a lake against 2000-present on the same two variables:
  * positive degree-days (sum of daily mean 2 m temperature above 0 C) from 1 April to the as-of date
  * snow depth on the as-of date (lower than usual = earlier depletion)
Data: ERA5-Land daily via the Open-Meteo archive API (free, no key; ~5-day lag). ERA5-Land is ~9 km, so values describe the
lake's surroundings, not the lake surface; only the RANK against the same point's own history is used.
Flag 'elevated' when PDD is in the top 10 % AND snow depth in the bottom 25 % of years; 'watch' when either alone.
These thresholds are screening choices, not fitted to events (too few dated Pakistani GLOFs with lake records).
"""
import datetime as dt, json, os, hashlib
import numpy as np, requests

ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"
CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "glof_precond_cache")
os.makedirs(CACHE, exist_ok=True)


def lake_elevation_m(lat, lon):
    """Ground elevation at the lake from the Pakistan SRTM (None if unavailable)."""
    try:
        import rasterio, glof_config as data_paths
        from pyproj import Transformer
        with rasterio.open(data_paths.get("PAKISTAN_DEM")) as s:
            x, y = Transformer.from_crs("EPSG:4326", s.crs, always_xy=True).transform(lon, lat)
            v = float(next(s.sample([(x, y)]))[0])
            return None if (s.nodata is not None and v == s.nodata) or v < -100 else v
    except Exception:
        return None


def _fetch(lat, lon, start, end, elevation=None):
    key = hashlib.sha1(f"{lat:.3f},{lon:.3f},{start},{end},{elevation}".encode()).hexdigest()[:16]
    p = os.path.join(CACHE, key + ".json")
    if os.path.exists(p):
        return json.load(open(p))
    r = requests.get(ARCHIVE, params={"latitude": lat, "longitude": lon, "start_date": start, "end_date": end,
                                      "daily": "temperature_2m_mean,snow_depth_mean", "models": "era5_land", "timezone": "UTC",
                                      **({"elevation": round(elevation)} if elevation is not None else {})}, timeout=60)
    r.raise_for_status()
    d = r.json()["daily"]
    json.dump(d, open(p, "w"))
    return d


def _rank(value, sample):
    s = np.asarray([x for x in sample if x is not None and np.isfinite(x)])
    return float((s < value).mean() * 100) if len(s) else None


def assess(lat, lon, as_of=None, first_year=2000):
    today = dt.date.today()
    as_of = dt.date.fromisoformat(as_of) if as_of else today - dt.timedelta(days=6)
    if as_of.month < 4:
        return {"status": "outside melt season", "note": "Melt-season indicator runs from 1 April."}
    z = lake_elevation_m(lat, lon)
    d = _fetch(lat, lon, f"{first_year}-01-01", as_of.isoformat(), elevation=z)
    t = np.array([np.nan if v is None else v for v in d["temperature_2m_mean"]], float)
    sn = np.array([np.nan if v is None else v for v in d["snow_depth_mean"]], float)
    days = [dt.date.fromisoformat(x) for x in d["time"]]
    idx = {x: i for i, x in enumerate(days)}
    rows = []
    for y in range(first_year, as_of.year + 1):
        try:
            a, b = idx[dt.date(y, 4, 1)], idx[dt.date(y, as_of.month, as_of.day)]
        except KeyError:
            continue
        seg = t[a:b + 1]
        if np.isnan(seg).mean() > 0.1:
            continue
        rows.append({"year": y, "pdd": float(np.nansum(np.clip(seg, 0, None))), "snow_depth_m": None if np.isnan(sn[b]) else float(sn[b])})
    cur = next((r for r in rows if r["year"] == as_of.year), None)
    hist = [r for r in rows if r["year"] != as_of.year]
    if cur is None or len(hist) < 10:
        return {"status": "insufficient data", "years": len(hist)}
    # snow that never melts out in summer (a glacier cell in ERA5-Land) carries no seasonal signal
    summer_min = [np.nanmin(sn[idx[dt.date(y, 8, 1)]:idx[dt.date(y, 9, 30)] + 1]) for y in range(first_year, as_of.year)
                  if dt.date(y, 9, 30) in idx]
    glacier_cell = len(summer_min) > 0 and np.nanmedian(summer_min) > 0.5
    if glacier_cell:
        cur["snow_depth_m"] = None
    pdd_rank = _rank(cur["pdd"], [r["pdd"] for r in hist])
    snow_rank = _rank(cur["snow_depth_m"], [r["snow_depth_m"] for r in hist]) if cur["snow_depth_m"] is not None else None
    hot = pdd_rank is not None and pdd_rank >= 90
    low_snow = snow_rank is not None and snow_rank <= 25
    level = "elevated" if hot and low_snow else ("watch" if hot or low_snow else "normal")
    return {"as_of": as_of.isoformat(), "level": level, "lake_elevation_m": z, "snow_signal_usable": not glacier_cell, "pdd_since_1_april": round(cur["pdd"], 1), "pdd_percentile": round(pdd_rank, 1),
            "snow_depth_m": cur["snow_depth_m"], "snow_depth_percentile": None if snow_rank is None else round(snow_rank, 1),
            "years_compared": len(hist), "history": rows,
            "basis": "Khan et al. 2026 (Talidas 2025 GLOF): warmest melt season + early snow depletion preceded the outburst.",
            "data": "ERA5-Land daily (Open-Meteo archive), ~9 km; rank against this point's own 2000-present record.",
            "caution": "Screening indicator only; thresholds (top 10 % warmth, bottom 25 % snow) are not fitted to events."}
