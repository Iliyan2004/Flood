"""Flask Blueprint with SAILAB's GLOF routes. Register with: app.register_blueprint(bp)
Routes: /glof/discharge, /glof/outburst-hydrograph, /glof/historical-events, /glof/popov-validation, /glof/lakes,
/glof/preconditions, /area/hydrolakes-nearby, /area/pmd-lakes-nearby (all JSON; POST bodies take a GeoJSON
"geometry" or lon/lat as documented in each function)."""
from flask import Blueprint, jsonify, request
from shapely.geometry import shape as shapely_shape
import glof_utils, glof_events_utils

bp = Blueprint("glof", __name__)


@bp.route("/area/hydrolakes-nearby", methods=["POST"])
def area_hydrolakes_nearby():
    """Real nearby HydroLAKES lakes (Messager et al. 2016) for the drawn
    AOI's own centroid -- broadens GLOF scenarios beyond the small
    curated KNOWN_GB_LAKES list to any real lake in Pakistan with a real
    reported volume. See glof_utils.find_hydrolakes_near's own docstring
    for why this is additive to, not a replacement for, the curated list
    (HydroLAKES' static snapshot predates newly-formed lakes like
    Shishper)."""
    body = request.json
    geom = body.get("geometry")
    if not geom:
        return jsonify({"error": "no area selected"}), 400
    poly = shapely_shape(geom)
    lon_c, lat_c = poly.centroid.x, poly.centroid.y
    radius_km = float(body.get("radius_km", 100.0))
    lakes = glof_utils.find_hydrolakes_near(lon_c, lat_c, radius_km=radius_km)
    return jsonify({"lakes": lakes, "search_center": [lon_c, lat_c], "radius_km": radius_km})


@bp.route("/area/pmd-lakes-nearby", methods=["POST"])
def area_pmd_lakes_nearby():
    """PMD 2024 glacial-lake inventory lakes near the AOI centroid (or a given lon/lat) with dam type, glacier
    relation and nearest village -- see glof_utils.find_pmd_lakes_near for the volume basis and its limits."""
    body = request.json
    if body.get("lon") is not None and body.get("lat") is not None:
        lon_c, lat_c = float(body["lon"]), float(body["lat"])
    elif body.get("geometry"):
        c = shapely_shape(body["geometry"]).centroid
        lon_c, lat_c = c.x, c.y
    else:
        return jsonify({"error": "no area selected"}), 400
    radius_km = float(body.get("radius_km", 40.0))
    lakes = glof_utils.find_pmd_lakes_near(lon_c, lat_c, radius_km=radius_km, max_results=int(body.get("max_results", 12)))
    return jsonify({"lakes": lakes, "search_center": [lon_c, lat_c], "radius_km": radius_km})


@bp.route("/glof/outburst-hydrograph", methods=["POST"])
def glof_outburst_hydrograph():
    """Volume-conserving breach hydrograph for a lake (released at the lake as a point source by /run)."""
    body = request.get_json(silent=True) or {}
    try:
        v = float(body["volume_m3"]); q = float(body["peak_m3s"])
        hb = body.get("breach_height_m")
        return jsonify(glof_utils.outburst_hydrograph(v, q, breach_height_m=float(hb) if hb else None))
    except (KeyError, TypeError, ValueError) as e:
        return jsonify({"error": f"could not build the outburst hydrograph: {e}"}), 400


@bp.route("/glof/preconditions", methods=["POST"])
def glof_preconditions():
    """Melt-season pre-GLOF screening at the area centroid (or a given lon/lat)."""
    import glof_preconditions_utils as gp
    from shapely.geometry import shape as _shape
    body = request.get_json(silent=True) or {}
    try:
        if body.get("lat") is not None and body.get("lon") is not None:
            lat, lon = float(body["lat"]), float(body["lon"])
        elif body.get("geometry"):
            c = _shape(body["geometry"]).centroid; lat, lon = c.y, c.x
        else:
            return jsonify({"error": "no geometry or lat/lon"}), 400
        r = gp.assess(lat, lon, as_of=body.get("as_of"))
        r.pop("history", None) if not body.get("history") else None
        return jsonify(r)
    except Exception as e:
        return jsonify({"error": f"could not assess melt season: {e}"}), 400


@bp.route("/glof/historical-events", methods=["POST"])
def glof_historical_events():
    """Documented outburst events (HMAGLOFDB) near the AOI centroid / a lon-lat, plus the Popov-vs-observed check."""
    if not glof_events_utils.events_available():
        return jsonify({"error": "the GLOF event catalogue is not installed on this server"}), 400
    body = request.json
    if body.get("lon") is not None and body.get("lat") is not None:
        lon_c, lat_c = float(body["lon"]), float(body["lat"])
    elif body.get("geometry"):
        c = shapely_shape(body["geometry"]).centroid
        lon_c, lat_c = c.x, c.y
    else:
        return jsonify({"error": "no area selected"}), 400
    radius_km = float(body.get("radius_km", 100.0))
    events = glof_events_utils.events_near(lon_c, lat_c, radius_km=radius_km, max_results=int(body.get("max_results", 25)))
    return jsonify({"events": events, "search_center": [lon_c, lat_c], "radius_km": radius_km,
                    "catalogue": glof_events_utils.catalogue_summary(),
                    "source": "HMAGLOFDB (High Mountain Asia GLOF database) -- a compilation, not a complete census."})


@bp.route("/glof/popov-validation")
def glof_popov_validation():
    v = glof_events_utils.popov_validation()
    if v is None:
        return jsonify({"error": "the GLOF event catalogue is not installed on this server"}), 400
    return jsonify(v)


@bp.route("/glof/lakes")
def glof_lakes():
    """Real, curated Gilgit-Baltistan glacial lakes with documented GLOF
    event data -- see glof_utils.py for why this is a short curated list
    rather than an automated ICIMOD inventory lookup (that inventory's
    2005 imagery predates Shishper Lake's own 2018 formation)."""
    return jsonify({k: v for k, v in glof_utils.KNOWN_GB_LAKES.items()})


@bp.route("/glof/discharge", methods=["POST"])
def glof_discharge():
    """Real GLOF peak-discharge computation -- see glof_utils.py for the
    cited formulas (Popov 1991 for volume->discharge, Huggel et al. 2002
    for the optional area->volume fallback) and their real, stated
    uncertainty. A pure, fast calculation -- no async job needed."""
    body = request.json
    lake_key = body.get("lake_key")
    hydrolakes_id = body.get("hydrolakes_id")
    volume_m3 = body.get("volume_m3")
    area_m2 = body.get("area_m2")
    # "moraine_breach" (default, Popov 1991 -- volume only) or
    # "landslide_breach" (Froehlich 1995 -- needs a real breach/dam height
    # too; the right real choice when a landslide/rock-ice avalanche
    # impacting the lake is what actually triggers or accelerates the
    # breach). See glof_utils.froehlich_breach_discharge_m3s's own
    # docstring for the real, stated scope (breach discharge only, not
    # the landslide's own impulse-wave height).
    trigger = body.get("trigger", "moraine_breach")
    breach_height_m = body.get("breach_height_m")
    if trigger == "landslide_breach" and not breach_height_m:
        return jsonify({"error": "landslide/breach trigger needs a real breach (dam) height in metres"}), 400

    def _band_for(peak_m3s, lake_type=None):
        """Empirical spread of the Popov estimate from documented events (only meaningful for the Popov branch)."""
        if trigger == "landslide_breach":
            return None
        try:
            return glof_events_utils.empirical_band(peak_m3s, lake_type)
        except Exception:
            return None

    def _discharge_from_volume(v_m3):
        if trigger == "landslide_breach":
            return (glof_utils.froehlich_breach_discharge_m3s(v_m3, float(breach_height_m)),
                    f"Froehlich (1995) landslide/breach discharge regression: "
                    f"Qmax = 0.607 * V^0.295 * h^1.24 (h = {float(breach_height_m):.1f} m real breach height) "
                    f"-- estimates peak BREACH discharge only, not the landslide's own impulse-wave height.")
        return (glof_utils.popov_peak_discharge_m3s(v_m3),
                "Popov (1991) empirical moraine-dam-breach regression: Qmax = 0.0048 * V^0.896")

    pmd_lake_id = body.get("pmd_lake_id")
    if pmd_lake_id is not None:
        lake = glof_utils.pmd_lake_by_id(pmd_lake_id)
        if not lake:
            return jsonify({"error": f"PMD lake id {pmd_lake_id} not found"}), 400
        peak_m3s, method = _discharge_from_volume(lake["volume_m3"])
        return jsonify({
            "peak_discharge_m3s": round(peak_m3s, 1), "volume_m3": lake["volume_m3"],
            "method": f"PMD 2024 lake inventory polygon ({lake['area_m2']:,.0f} m2) -> volume by {lake['volume_basis']} -> {method}",
            "note": f"PMD lake #{pmd_lake_id}: dam type {lake['dam_type']}, glacier relation {lake['glacier_relation']}, "
                    f"lake kind {lake['lake_kind']}" + (f", nearest village {lake['nearest_village']}" if lake["nearest_village"] else "") +
                    ". Volume is area-derived (Cook & Quincey 2015 found order-of-magnitude differences against surveyed volumes); "
                    "not validated against a documented event for this lake.",
            "lake_lat": lake["lake_lat"], "lake_lon": lake["lake_lon"], "lake_info": lake,
            "downstream_lat": None, "downstream_lon": None,
            "empirical_band": _band_for(peak_m3s, lake["dam_type"]),
            "suggested_duration_hr": glof_utils.GLOF_DEFAULT_DURATION_HR,
            "suggested_rise_frac": glof_utils.GLOF_RISE_FRAC,
        })

    if hydrolakes_id is not None:
        lake = glof_utils.hydrolakes_lake_by_id(hydrolakes_id)
        if not lake:
            return jsonify({"error": f"HydroLAKES lake id {hydrolakes_id} not found or has no usable "
                                      f"real reported volume"}), 400
        peak_m3s, method = _discharge_from_volume(lake["volume_m3"])
        return jsonify({
            "peak_discharge_m3s": round(peak_m3s, 1), "volume_m3": lake["volume_m3"],
            "method": f"Real HydroLAKES-reported lake volume (Messager et al. 2016) -> {method}",
            "note": f"HydroLAKES lake #{hydrolakes_id}" + (f" ({lake['name']})" if lake["name"] else "") +
                    " -- a real lake, not individually validated against a documented GLOF event the way "
                    "the curated Shishper preset is.",
            "lake_lat": lake["lake_lat"], "lake_lon": lake["lake_lon"],
            "downstream_lat": None, "downstream_lon": None,
            "empirical_band": _band_for(peak_m3s, body.get("lake_type")),
            "suggested_duration_hr": glof_utils.GLOF_DEFAULT_DURATION_HR,
            "suggested_rise_frac": glof_utils.GLOF_RISE_FRAC,
        })

    if lake_key:
        lake = glof_utils.KNOWN_GB_LAKES.get(lake_key)
        if not lake:
            return jsonify({"error": f"unknown lake '{lake_key}'"}), 400
        peak_m3s = lake["documented_peak_discharge_m3s"]
        volume_used = lake["documented_volume_m3"]
        method = f"Real documented event data for {lake['name']} -- not a formula estimate."
        return jsonify({
            "peak_discharge_m3s": round(peak_m3s, 1), "volume_m3": volume_used, "method": method,
            "note": lake["note"], "lake_lat": lake["lake_lat"], "lake_lon": lake["lake_lon"],
            "downstream_lat": lake["downstream_lat"], "downstream_lon": lake["downstream_lon"],
            "suggested_duration_hr": glof_utils.GLOF_DEFAULT_DURATION_HR,
            "suggested_rise_frac": glof_utils.GLOF_RISE_FRAC,
        })

    uncertainty_note = None
    if volume_m3 is None and area_m2 is not None:
        volume_m3 = glof_utils.huggel_volume_from_area_m2(float(area_m2))
        uncertainty_note = ("Volume estimated from area via Huggel et al. (2002) -- a REAL published "
                             "relationship, but genuinely uncertain: Cook & Quincey (2015) found "
                             "order-of-magnitude differences between this formula's estimate and real "
                             "surveyed lake volume for lakes of similar area. Use a real volume estimate "
                             "instead whenever one is available.")
    if volume_m3 is None:
        return jsonify({"error": "provide either lake_key, volume_m3, or area_m2"}), 400

    volume_m3 = float(volume_m3)
    peak_m3s, method = _discharge_from_volume(volume_m3)
    return jsonify({
        "peak_discharge_m3s": round(peak_m3s, 1), "volume_m3": round(volume_m3, 0),
        "method": method,
        "note": uncertainty_note,
        "empirical_band": _band_for(peak_m3s, body.get("lake_type")),
        "suggested_duration_hr": glof_utils.GLOF_DEFAULT_DURATION_HR,
        "suggested_rise_frac": glof_utils.GLOF_RISE_FRAC,
    })
