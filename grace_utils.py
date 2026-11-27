"""Water storage and groundwater trend from GRACE / GRACE-FO (screening, basin scale).

Data: CSR GRACE/GRACE-FO RL06.3 mascons, all corrections applied (Save, Bettadpur & Tapley 2016, JGR 121; UT Austin CSR,
free download, no login). Monthly terrestrial water storage anomaly (TWSA, cm equivalent water height) on a 0.25 deg grid,
but the true resolution is the ~1 deg (about 120 km) mascon size and the signal is only meaningful over areas of roughly
>= 100,000 km2 -- so for a small drawn area this describes its surrounding region, and is labelled as such.
Groundwater: GWSA = TWSA - soil moisture anomaly (0-289 cm) - snow water anomaly, both from ERA5-Land via the Open-Meteo
archive at the area centroid (the standard disaggregation, e.g. Rodell et al. 2009 Nature 460:999; Ohio State Indus study
2025; GLDAS is the usual source but needs a NASA login, ERA5-Land is the free substitute here).
Trend: Theil-Sen slope (robust to GRACE/GRACE-FO gap and outliers) with a 95 % interval; anomalies relative to the record mean.
"""
import datetime as dt, hashlib, json, os
import numpy as np

DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "global_data", "grace")
MASCON = os.path.join(DIR, "CSR_mascons_all.nc")
CACHE = os.path.join(DIR, "cache"); os.makedirs(CACHE, exist_ok=True)


def available():
    return os.path.exists(MASCON) and os.path.getsize(MASCON) > 100_000_000


def _open():
    import xarray as xr
    return xr.open_dataset(MASCON, decode_times=False)


def tws_series(geom_wgs84, pad_deg=0.5):
    """Monthly TWSA (cm) averaged (cos-lat weighted) over 0.25 deg cells within the area's bounds padded by pad_deg."""
    from shapely.geometry import shape
    g = shape(geom_wgs84); x0, y0, x1, y1 = g.bounds
    ds = _open()
    lat = ds["lat"].values; lon = ds["lon"].values
    lon_q = np.mod(np.array([x0 - pad_deg, x1 + pad_deg]), 360)
    li = np.where((lat >= y0 - pad_deg) & (lat <= y1 + pad_deg))[0]
    lj = np.where((lon >= lon_q[0]) & (lon <= lon_q[1]))[0]
    v = ds["lwe_thickness"].values[:, li[0]:li[-1] + 1, lj[0]:lj[-1] + 1]
    w = np.cos(np.radians(lat[li[0]:li[-1] + 1]))[:, None] * np.ones((1, lj[-1] - lj[0] + 1))
    tws = np.nansum(v * w, axis=(1, 2)) / np.nansum(w * np.isfinite(v), axis=(1, 2))
    units = ds["time"].attrs.get("units", "days since 2002-01-01")
    base = dt.date.fromisoformat(units.split("since")[1].strip()[:10])
    dates = [base + dt.timedelta(days=float(t)) for t in ds["time"].values]
    return dates, tws


def _theil_sen(t_yr, y):
    from scipy import stats
    m = np.isfinite(y)
    s, ic, lo, hi = stats.theilslopes(y[m], t_yr[m], 0.95)
    return float(s), float(lo), float(hi)


def _era5_storage_monthly(lat, lon, start, end):
    """Monthly ERA5-Land soil moisture (0-289 cm, m3/m3 x layer thickness -> cm water) + snow water (cm), Open-Meteo archive."""
    import requests
    key = hashlib.sha1(f"{lat:.2f},{lon:.2f},{start},{end}".encode()).hexdigest()[:16]
    p = os.path.join(CACHE, key + ".json")
    if os.path.exists(p):
        d = json.load(open(p))
    else:
        r = requests.get("https://archive-api.open-meteo.com/v1/archive", timeout=120, params={
            "latitude": lat, "longitude": lon, "start_date": start, "end_date": end, "models": "era5_land", "timezone": "UTC",
            "hourly": "soil_moisture_0_to_7cm,soil_moisture_7_to_28cm,soil_moisture_28_to_100cm,"
                      "soil_moisture_100_to_255cm,snow_depth_water_equivalent"})
        r.raise_for_status(); h = r.json()["hourly"]
        # reduce hourly -> daily means before caching (keeps the cache small)
        days, acc = [], {}
        for i, tstr in enumerate(h["time"]):
            k = tstr[:10]
            if k not in acc: acc[k] = {v: [] for v in h if v != "time"}; days.append(k)
            for v in acc[k]: acc[k][v].append(h[v][i])
        d = {"time": days}
        for v in [x for x in h if x != "time"]:
            d[v + "_mean"] = [float(np.nanmean([np.nan if q is None else q for q in acc[k][v]])) if any(q is not None for q in acc[k][v]) else None for k in days]
        json.dump(d, open(p, "w"))
    thick = {"soil_moisture_0_to_7cm_mean": 7, "soil_moisture_7_to_28cm_mean": 21, "soil_moisture_28_to_100cm_mean": 72,
             "soil_moisture_100_to_255cm_mean": 155}
    days = [dt.date.fromisoformat(x) for x in d["time"]]
    sm = np.zeros(len(days))
    for k, th in thick.items():
        a = np.array([np.nan if v is None else v for v in d.get(k, [None] * len(days))], float)
        sm += a * th
    swe = np.array([np.nan if v is None else v for v in d.get("snow_depth_water_equivalent_mean", [None] * len(days))], float) * 100  # m -> cm
    out = {}
    for day, a, b in zip(days, sm, swe):
        out.setdefault((day.year, day.month), []).append(a + (0 if np.isnan(b) else b))
    return {k: float(np.nanmean(v)) for k, v in out.items()}


def assess(geom_wgs84, with_groundwater=True):
    from shapely.geometry import shape
    dates, tws = tws_series(geom_wgs84)
    t_yr = np.array([d.year + (d.timetuple().tm_yday - 0.5) / 365.25 for d in dates])
    s, lo, hi = _theil_sen(t_yr, tws)
    out = {"period": [dates[0].isoformat(), dates[-1].isoformat()], "months": int(np.isfinite(tws).sum()),
           "tws_trend_cm_per_yr": round(s, 3), "tws_trend_95ci": [round(lo, 3), round(hi, 3)],
           "series": [{"date": d.isoformat(), "tws_cm": None if not np.isfinite(v) else round(float(v), 2)} for d, v in zip(dates, tws)],
           "source": "CSR GRACE/GRACE-FO RL06.3 mascons (Save et al. 2016); Theil-Sen trend",
           "caution": ("GRACE resolves regions of roughly 100,000 km2 or more; for a smaller area this is the surrounding region's signal. "
                       "In glacierised basins the storage loss includes glacier ice, which is not removed here, so the groundwater "
                       "figure overstates groundwater loss there. Not downscaled: published downscaled studies give stronger local trends "
                       "(e.g. Panjnad -1.70 cm/yr, Dharpure et al. 2025, vs about -0.8 here for central Punjab).")}
    for split in (2015,):
        a = t_yr < split; b = t_yr >= split
        if a.sum() > 24 and b.sum() > 24:
            out[f"tws_trend_before_{split}"] = round(_theil_sen(t_yr[a], tws[a])[0], 3)
            out[f"tws_trend_from_{split}"] = round(_theil_sen(t_yr[b], tws[b])[0], 3)
    if with_groundwater:
        try:
            c = shape(geom_wgs84).centroid
            st = _era5_storage_monthly(c.y, c.x, dates[0].isoformat(), min(dates[-1], dt.date.today() - dt.timedelta(days=7)).isoformat())
            other = np.array([st.get((d.year, d.month), np.nan) for d in dates])
            m = np.isfinite(other) & np.isfinite(tws)
            other_a = other - np.nanmean(other[m]); tws_a = tws - np.nanmean(tws[m])
            gws = np.where(m, tws_a - other_a, np.nan)
            g_s, g_lo, g_hi = _theil_sen(t_yr, gws)
            out.update({"gws_trend_cm_per_yr": round(g_s, 3), "gws_trend_95ci": [round(g_lo, 3), round(g_hi, 3)],
                        "gws_method": "GWSA = TWSA - ERA5-Land soil moisture (0-255 cm) - snow water, at the area centroid (Open-Meteo)"})
            for i, row in enumerate(out["series"]):
                row["gws_cm"] = None if not np.isfinite(gws[i]) else round(float(gws[i]), 2)
        except Exception as e:
            out["gws_error"] = str(e)[:200]
    return out
