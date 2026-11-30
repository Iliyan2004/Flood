# GLOF kit: glacial lake outburst estimates, from SAILAB

A self-contained copy of SAILAB's lake-outburst (GLOF) code, for adding to another product. It does five things:

1. **Peak discharge** from a lake you describe yourself: a volume, or an area (converted to a volume), or a known event. It also returns the spread seen in real documented outbursts of the same lake type.
2. **An outburst hydrograph** (discharge over time) that delivers exactly the lake volume.
3. **Real past outbursts near a place**, from the High Mountain Asia GLOF database (HMAGLOFDB, 774 events, 151 in Pakistan).
4. **Lakes near a place**, from HydroLAKES or a national glacial-lake inventory. These are optional, as you supply the files.
5. **Releasing the outburst inside a LISFLOOD-FP model** (point sources), including the measured gotchas.

Pure Python. No SAILAB code is needed.

## Files

| File | What it does |
|---|---|
| `glof_utils.py` | Formulas (Popov 1991, Froehlich 1995/2008, Huggel 2002 area→volume), the curated Shishper 2022 preset (`KNOWN_GB_LAKES`), the outburst hydrograph, and HydroLAKES and lake-inventory lookups |
| `glof_events_utils.py` | HMAGLOFDB: events near a point, catalogue summary, Popov validation, empirical band by lake type |
| `glof_preconditions_utils.py` | Melt-season preconditions at a lake: positive degree-days and snow, from the free Open-Meteo archive (needs internet) |
| `lisflood_glof.py` | LISFLOOD-FP point-source release: `lake_release_cells`, `point_source_inputs`, `.bci`/`.bdy` writers |
| `flask_routes.py` | Flask Blueprint with all the HTTP routes (below) |
| `frontend/glof_panel.js` | SAILAB's browser functions for the GLOF panel (vanilla JS, `fetch`); adapt the element ids to your UI |
| `glof_config.py` | Paths to the optional lake files, set by environment variables |
| `data/HMAGLOFDB_events.csv` | Event catalogue (latin-1 encoded) |
| `tests/` | `pytest tests` (tests needing the optional lake files skip themselves) |
| `example.py` | A runnable walk-through |

## Install

```
pip install -r requirements.txt
```

Optional data, set as environment variables:
- `HYDROLAKES_POINTS_SHP`: HydroLAKES pour points, from hydrosheds.org (CC BY 4.0).
- `PMD_LAKES_SHP`: a national glacial-lake inventory. SAILAB uses the Pakistan Meteorological Department's 2024 inventory, which is not included here; ask PMD for it.
- `GLOF_DEM`: a DEM GeoTIFF, used only to give a lake's elevation in the preconditions check.

## Use from Python

```python
import glof_utils, glof_events_utils

v = 5e6                                              # lake volume, m3 (or glof_utils.huggel_volume_from_area_m2(area_m2))
q = glof_utils.popov_peak_discharge_m3s(v)           # 4,825 m3/s
band = glof_events_utils.empirical_band(q, "Moraine dammed")   # what documented events of this type actually did
h = glof_utils.outburst_hydrograph(v, q)             # {'times_hr', 'q_m3s', 'duration_hr', 'time_to_peak_hr', ...}
```

## HTTP routes (`app.register_blueprint(flask_routes.bp)`)

| Route | Body / query | Returns |
|---|---|---|
| `POST /glof/discharge` | One of: `{"lake_key": "shishper_2022"}`, `{"volume_m3": 5e6}`, `{"area_m2": 250000}`, `{"hydrolakes_id": 1370497}`, `{"pmd_lake_id": ...}`. Optional: `lake_type` (`"Moraine dammed"`, `"Ice dammed"`, `"Supraglacial"`), and `trigger: "landslide_breach"` with `breach_height_m` to use Froehlich instead of Popov | peak discharge, volume, method used, `empirical_band` |
| `POST /glof/outburst-hydrograph` | `{"volume_m3", "peak_m3s", "breach_height_m"?}` | volume-exact triangular hydrograph |
| `POST /glof/historical-events` | `{"lon","lat"}` or `{"geometry"}`, `radius_km` (100) | documented events, nearest first, plus a catalogue summary |
| `GET /glof/popov-validation` | – | Popov error by lake type over 32 events with both volume and peak |
| `GET /glof/lakes` | – | curated presets |
| `POST /glof/preconditions` | `{"lon","lat"}` or `{"geometry"}`, `as_of`? | melt-season indicator |
| `POST /area/hydrolakes-nearby` | `{"geometry"}`, `radius_km` | HydroLAKES lakes, nearest first |
| `POST /area/pmd-lakes-nearby` | `{"geometry"}` or `{"lon","lat"}`, `radius_km` | lake-inventory lakes, nearest first |

## What the numbers mean (read before trusting them)

Checked against HMAGLOFDB events with both a volume and a documented peak:

| Lake type | n | Popov ÷ documented peak, median (10th–90th percentile) |
|---|---|---|
| Moraine dammed | 16 | 1.05 (0.11–14.3) |
| Supraglacial | 11 | 2.8 (0.36–54) |
| Ice dammed | 5 | 17.4 (7.7–81) |

- **Popov's scatter.** Popov is unbiased in the median for moraine dams, but individual lakes scatter across two orders of magnitude. Always show `empirical_band`, not a single number.
- **Ice-dammed lakes.** These drain through tunnels, and Popov overestimates them by about 17×. Half of Pakistan's documented outbursts (76 of 151) are ice-dammed.
- **Shishper 2022.** Popov gives 30,388 m³/s against the reported 3,737. Use the documented preset for known events.
- **Area-to-volume (Huggel 2002).** It is order-of-magnitude only.

## Releasing an outburst in LISFLOOD-FP (`lisflood_glof.py`)

```python
bci_lines, bdy_text, info = lisflood_glof.point_source_inputs(dem, header, -9999.0, lake_xy, hydrograph, bdy_name="glof1")
```

Measured on LISFLOOD-FP 8.2, CPU and CUDA:
- **Flux is per metre of cell width.** A `P x y QVAR name` value is read per metre of cell width. `point_source_inputs` divides by (release cells × cell size). Without that, the volume is cell-size times too big.
- **Don't release on a glacier tongue with ACC.** On a steep tongue, the local-inertial (ACC) solver created up to about 200× the released water. DG2 conserved mass but its timestep collapsed. `lake_release_cells` finds the lake's spill point and walks down to the first valley-floor reach (on Shishper this kept the stored ÷ released volume at 1.00–1.08).
- **Check the water balance.** Always compare peak stored volume with released volume, and treat the run as invalid above 1.25. In a bad run nothing fails visibly: the invalid Shishper run reported 45,608 people exposed instead of 125.
- **Coordinates.** `.bci` coordinates must be absolute map coordinates of the DEM (`xllcorner`/`yllcorner` included), not offsets from the corner.

## Licences and sources

- Code: from SAILAB; use as agreed with the SAILAB team.
- HMAGLOFDB: Zheng et al. 2021, Nature Climate Change (cite it).
- Popov, N. (1991); Froehlich, D. C. (1995, 2008); Huggel, C. et al. (2002), Can. Geotech. J.
- The Shishper 2022 preset uses the publicly reported event volume and peak.

The kit is rebuilt from SAILAB's source with `python tools_build_glof_kit.py <folder>`, so fixes in SAILAB can be re-exported.
