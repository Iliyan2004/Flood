# Checking a distributed glacier-melt model in the Karakoram against GloFAS and a historical gauge: why the comparison cell matters and how far calibration transfers

**Short title:** Karakoram melt model: GloFAS checks and a gauge test
**Target journal:** Journal of Hydrology: Regional Studies; alternative: Hydrology and Earth System Sciences
**Authors:** [to be supplied]
**Status:** Draft v1, 30 Nov 2026.
- **Gauge test:** run on 30 Nov 2026 (`work/run_grdc.py` → `work/grdc_result.json`).
- **GloFAS calibration experiments:** run in October 2026 with `calibrate_melt_basin.py` (numbers from the project's run records).
- **Figures:** `make_figures.py`.

---

## Abstract

Flood forecasting in the Upper Indus needs daily river discharge from basins fed by snow and glaciers, most of which have no public gauges. We evaluate a daily, pixel-distributed snow–glacier–soil model (degree-day melt) driven by ERA5 and ERA5-Land. Its inputs are glacier outlines from the Pakistan Meteorological Department (PMD) inventory, IceBoost v2 ice thickness and a debris factor. We test it two ways.

**1. Against GloFAS reanalysis discharge** in two Karakoram headwater basins (HydroSHEDS level 8, about 2,750 km² each).
- **Comparison-cell error.** Taking the highest-flow GloFAS cell inside the basin selected a neighbouring river: 78 m³ s⁻¹ against the 20 m³ s⁻¹ of runoff GloFAS itself generates within the basin. That error made an extreme precipitation factor (×3–4) look necessary. We now choose the cell whose 2003–2012 mean discharge matches the basin's own GloFAS runoff within 1.5×.
- **Hunza headwater (4080566900).** With the matched cell, default parameters already agree (melt-season KGE 0.86 in the calibration year, 0.83 in a hold-out year). A grid search (temperature offset, precipitation factor, degree-day factors) with a glacier mass-balance constraint (≥ −1.5 m w.e. yr⁻¹) raised this to 0.95 and 0.87.
- **Ghizar-side basin (4080575700).** It could not be reconciled: every setting overshot, with bias +157 to +209%.

**2. Against a historical gauge: GRDC 2335100, Hunza River at Danyor Bridge (12,950 km²), 1980–1982.** We ran the model over the 23 HydroSHEDS sub-basins upstream of the gauge (13,748 km², 6% larger than GRDC's stated area).
- **Default parameters (730 days):** NSE 0.702, KGE 0.709, r 0.902, bias +17.0% (+10% after scaling to the gauge area). Melt season: NSE 0.587, KGE 0.637, bias +4.4%.
- **Hunza-headwater calibration transferred to the whole basin:** overall bias improved to −3.8% (KGE 0.760), but melt-season NSE fell to 0.514. The simulated peak overshot (2,979 against an observed 2,019 m³ s⁻¹), and modelled glacier mass balance changed from +0.09 to −0.54 m w.e. yr⁻¹.

A generic degree-day model on ERA5 thus reproduces the seasonal flow of a large Karakoram basin to within about 10–17% without calibration. Calibration against GloFAS can mislead unless the comparison cell is checked against a water balance, and parameters do not transfer between neighbouring basins.

**Keywords:** glacier melt; degree-day model; Karakoram; Hunza; GloFAS; GRDC; ERA5; calibration transferability; ice thickness

---

## 1 Introduction
The Upper Indus gets much of its summer flow from snow and glacier melt. Glacial-lake outbursts, rain-on-snow and heat waves produce floods downstream, as in Hunza and Gilgit in 2022. Operational flood tools need discharge where there are no gauges. Global systems such as GloFAS (Harrigan et al., 2020) are tempting benchmarks, but GloFAS has no explicit glacier model and runs on a 0.05° river network that differs from basin delineations such as HydroSHEDS. Public gauge data in Pakistan are scarce; GRDC holds a few records, mostly from the 1978–1982 FGGE period.

We ask:
1. How well does a simple distributed melt model reproduce discharge in Karakoram basins?
2. Is GloFAS a safe calibration target?
3. Do calibrated parameters transfer?

---

## 2 Model and data

### 2.1 Melt model
A daily grid model (`hydro_model.py`) on a UTM grid at the basin's resolution (capped number of pixels). Processes:
- **Snow:** precipitation becomes snow below a threshold temperature; melt = DDF_snow × (T − T₀)⁺.
- **Ice:** where the snowpack is gone over glacier pixels, melt = DDF_ice × (T − T₀)⁺ × debris factor; ice-free where IceBoost thickness is 0.
- **Soil and lake storage:** a bucket with linear reservoirs.
- **Routing:** D8 flow (pysheds; pits and depressions filled), with outlet discharge summed over exit cells.
- **Temperature:** ERA5 2 m temperature, lapse-rate adjusted (−6.5 °C km⁻¹) from ERA5 cell elevation to pixel elevation, plus an optional bias offset.
- **Precipitation:** ERA5 total precipitation × an optional correction factor.

Defaults: DDF_snow 4 and DDF_ice 8 mm °C⁻¹ d⁻¹, precipitation factor 1, temperature offset 0. Glacier mass balance is reported for each run.

Two bugs were corrected before this study:
- The D8 pointer derivation had swapped slices, so every pointer pointed uphill (a cyclic graph).
- Subbasin outlet discharge used the maximum over exit cells instead of their sum.

### 2.2 Inputs
- **Terrain:** national SRTM (about 29 m), aggregated to the model grid.
- **Glaciers:** PMD glacier inventory polygons.
- **Ice thickness:** IceBoost v2.0 (RGI v7, region 14), 26.6 m, averaged over ice pixels.
- **Debris factor:** a supplied raster; about 1.0 on more than 99% of ice pixels in the test basins, so it has little effect here.
- **Meteorology:** local ERA5 / ERA5-Land zarr archive (hourly, aggregated to daily), 1980–2026.

### 2.3 Benchmarks
- **GloFAS v4 reanalysis** daily discharge (dis24) on a 0.05° grid. A 2003–2012 mean discharge field (`global_data/glofas_clim/glofas_mean_2003_2012.npz`) supports the water-balance cell selection.
- **GRDC 2335100**, Hunza River at Danyor Bridge (35.92°N, 74.38°E; catchment 12,950 km²): mean daily discharge, 1978-01 to 1982-12 (1,826 lines, a few missing; owner FGGE). We use 1980–1982, the overlap with ERA5: 730 valid days.

### 2.4 Basins
- **4080566900:** Hunza headwater, 2,747 km², 353 glaciers.
- **4080575700:** Ghizar side (73.7°E), 2,870 km².
- **Danyor upstream:** the union of 23 level-8 sub-basins tracing upstream (via NEXT_DOWN) from the basin containing the gauge (ID 4080585600, UP_AREA 13,747.9 km²).

---

## 3 Methods

### 3.1 Skill
Nash–Sutcliffe efficiency (NSE), Kling–Gupta efficiency (KGE; Gupta et al., 2009), Pearson r and volume bias, computed on daily values, for the whole period and for April–September (melt season).

### 3.2 Choice of GloFAS comparison cell
- **Old rule:** the highest-mean-flow GloFAS cell inside the basin polygon.
- **New rule:** among cells within the basin, the one whose 2003–2012 mean dis24 is within 1.5× of the basin's own GloFAS runoff (runoff × area). If none qualifies, no comparison is made.

### 3.3 Calibration
For each basin, a grid search over:
- temperature offset: −3, −2, −1, 0, +1 °C;
- precipitation factor: 0.5–4;
- degree-day pairs: (4, 8) and (7, 16).

That is 50 runs, scored by melt-season KGE in the calibration year (Oct 2024–Oct 2025). A trial is accepted only if glacier mass balance is ≥ −1.5 m w.e. yr⁻¹ (the regional geodetic range is −0.1 to −0.5; Hugonnet et al., 2021). The best accepted trial and the defaults are then run on a hold-out year (Oct 2023–Oct 2024). A basin is called "transferable" when hold-out KGE ≥ 0.3 and |bias| ≤ 40%.

### 3.4 Gauge test
Defaults and the Hunza-headwater calibration (offset −2 °C, precipitation × 0.5, DDF 7/16) were run on the Danyor upstream basin from 1979-10-01 (three months of spin-up) to 1982-12-31, and compared with GRDC on 730 days.

---

## 4 Results

### 4.1 The comparison cell
For Hunza 4080566900, the old rule picked a cell averaging 78 m³ s⁻¹ (2010–2012). GloFAS's own runoff inside the basin implies about 20 m³ s⁻¹. The cell was on a neighbouring, larger river, because GloFAS's network and HydroSHEDS disagree at this scale. Both test basins are headwaters (UP_AREA = SUB_AREA), so there is no upstream inflow to explain the gap.

Against that cell, the defaults looked very poor (melt-season KGE 0.08, bias −66%). A 36-run grid suggested precipitation ×3–4 and DDF 7/16 (KGE 0.73–0.77), and those settings made basin 4080575700 far worse (+687%). With the water-balance rule, the defaults already agree (Section 4.2): the ×3–4 factor had been compensating for the wrong cell.

### 4.2 GloFAS calibration (headwater basins)
**Table 1.** Melt-season skill against GloFAS (matched cell; IceBoost thickness included).

| Basin | Setting | Calibration KGE / bias | Hold-out KGE / bias | Glacier MB (m w.e. yr⁻¹) | Transferable |
|---|---|---|---|---|---|
| Hunza 4080566900 | defaults | 0.86 / +9% | 0.83 / +13% | – | – |
| Hunza 4080566900 | T −2 °C, P × 0.5, DDF 7/16 | 0.95 / −2% | 0.87 / +3% | −0.40 | yes |
| 4080575700 | every setting | – | best 0.14 (bias ≥ +55%) | defaults −3.9 | no |

Basin 4080575700 has a verified comparison cell (ratio 1.00, 49.5 m³ s⁻¹). Every setting overshoots: even T −3 °C with P × 0.5 gives a mean of 90 against about 50 m³ s⁻¹, with mass balance −2.4. At defaults its glacier tongues (3,500–4,500 m) melt 7–10 m w.e. yr⁻¹.

Possible causes, none confirmed:
- PMD outlines including debris-covered tongues that the debris raster does not represent;
- too little modelled accumulation;
- GloFAS (no glacier physics) under-representing ice melt.

### 4.3 Gauge test, Danyor Bridge 1980–1982
**Table 2.** Skill against GRDC 2335100 (n = 730 days; 366 in April–September).

| Run | Period | NSE | KGE | r | Bias | Obs mean | Sim mean | Obs peak | Sim peak | Glacier MB |
|---|---|---|---|---|---|---|---|---|---|---|
| defaults | all | **0.702** | 0.709 | **0.902** | +17.0% | 323.4 | 378.4 | 2,019 | 2,701 | +0.085 |
| defaults | melt season | 0.587 | 0.637 | 0.891 | +4.4% | 580.2 | 605.8 | 2,019 | 2,701 | |
| Hunza calibration | all | 0.667 | **0.760** | 0.879 | −3.8% | 323.4 | 311.1 | 2,019 | 2,979 | −0.535 |
| Hunza calibration | melt season | 0.514 | 0.606 | 0.873 | −11.1% | 580.2 | 515.8 | 2,019 | 2,979 | |

(Discharge in m³ s⁻¹; mass balance in m w.e. yr⁻¹.)

- **Timing:** both runs reproduce the seasonal cycle (r ≈ 0.88–0.90; Figs. 1 and 3).
- **Defaults:** the model domain is 6% larger than the gauge catchment. Scaling the simulated mean by 12,950/13,748 lowers the overall bias from +17% to about +10%. The defaults over-predict winter low flow (whole-year bias +17% against +4.4% in the melt season) and the peak (2,701 against 2,019).
- **Calibration:** the headwater settings remove the overall bias but cut melt-season volume by 11% and raise the peak further (2,979), because a higher ice degree-day factor sharpens the melt response while the colder offset trims the shoulders.
- **Mass balance:** the defaults give a slightly positive glacier mass balance (+0.09) over 1980–82; the calibration gives −0.54, close to the geodetic range of later decades.

### 4.4 Transferability
Headwater-calibrated parameters raised whole-basin KGE (0.709 → 0.760) but lowered NSE (0.702 → 0.667) and melt-season skill. Between the two headwater basins, parameters did not transfer at all (Section 4.2).

---

## 5 Discussion
1. **Why defaults work in Hunza.** ERA5 precipitation is known to be biased low at high elevation in the Karakoram, so a precipitation factor > 1 is often assumed. Our matched-cell results suggest that, at least for Hunza and against both benchmarks, ERA5 with standard degree-day factors already gives a near-unbiased seasonal volume. This may involve compensating errors, for example accumulation that is too low offset by melt that is too high.
2. **GloFAS as a benchmark.** GloFAS is a model, not observations, and its network can place the "inside the basin" cell on another river. The water-balance check is cheap and should be standard in any calibration against gridded discharge.
3. **Time-period caveat.** The gauge test covers 1980–82, the only available overlap. Climate and glacier extent have changed since then. The model uses present-day glacier outlines and thickness, so 1980s ice area is under-represented, which would bias melt low, not high.
4. **Limits:**
   - one gauge, 2 years;
   - a level-8 basin union 6% larger than the catchment;
   - no observations of snow cover or mass balance in the test;
   - degree-day melt ignores radiation and debris insulation;
   - only one supplied debris factor.

## 6 Conclusions
- With default parameters and no calibration, a distributed degree-day model on ERA5 reproduced 1980–82 Hunza discharge at Danyor with NSE 0.70, KGE 0.71 and r 0.90, within about 10–17% in volume.
- Calibration against GloFAS can give badly wrong parameters if the comparison cell is not checked against a water balance. Here, a ×3–4 precipitation factor was an artefact of the wrong cell.
- Parameters calibrated on one headwater improved whole-basin bias but not daily skill, and did not transfer to a neighbouring basin.

## Figures
- Fig. 1 `fig1_grdc_hydrograph.png`: daily discharge at Danyor 1980–82, observed against both model runs.
- Fig. 2 `fig2_grdc_scatter.png`: simulated against observed daily discharge.
- Fig. 3 `fig3_monthly.png`: mean monthly discharge 1980–82.
- Fig. 4 `fig4_glofas_calibration.png`: melt-season KGE against GloFAS in the calibration and hold-out years for the headwater basins.
- To add: a map of the Danyor upstream basin (`work/danyor_basin.geojson`) with glaciers and the two headwater basins; GloFAS cell selection (old against new cell) on that map.

## Data and code
- Model: `hydro_model.py`, `melt_hydrograph_utils.py`, `calibrate_melt_basin.py`.
- Gauge: GRDC 2335100 (GRDC data policy).
- GloFAS: Copernicus CEMS.
- IceBoost v2.0; PMD glacier inventory; HydroSHEDS.
- Experiment scripts: `work/danyor_basin.py`, `work/run_grdc.py`.

## References
- Gupta, H. V., Kling, H., Yilmaz, K. K. and Martinez, G. F.: Decomposition of the mean squared error and NSE performance criteria, J. Hydrol., 377, 80–91, 2009.
- Harrigan, S. et al.: GloFAS-ERA5 operational global river discharge reanalysis 1979–present, Earth Syst. Sci. Data, 12, 2043–2060, 2020.
- Hersbach, H. et al.: The ERA5 global reanalysis, Q. J. R. Meteorol. Soc., 146, 1999–2049, 2020.
- Hugonnet, R. et al.: Accelerated global glacier mass loss in the early twenty-first century, Nature, 592, 726–731, 2021.
- Hock, R.: Temperature index melt modelling in mountain areas, J. Hydrol., 282, 104–115, 2003.
- Lehner, B. and Grill, G.: Global river hydrography and network routing: HydroSHEDS, Hydrol. Process., 27, 2171–2186, 2013.
- Martinec, J.: Snowmelt-runoff model for stream flow forecasts, Nordic Hydrol., 6, 145–154, 1975.
- [IceBoost v2.0 reference — to supply]

*(Verify references before submission.)*
