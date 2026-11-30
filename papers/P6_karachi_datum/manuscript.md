# A vertical-datum error in published Karachi extreme sea levels and its effect on coastal flood mapping, with a validated harmonic tide model for surge–tide timing

**Short title:** Karachi sea-level datum and coastal flood extent
**Target journal:** Natural Hazards and Earth System Sciences (brief communication) or Ocean Engineering; alternative: Journal of Coastal Research
**Authors:** 
**Status:** Draft v1, 30 Nov 2026. All numbers from `results.json` (written by `make_figures.py`) and `global_data/tide/karachi_tide_constants.json`.

---

## Abstract

Extreme sea levels estimated from a tide gauge are measured from the gauge's own zero, usually chart datum. Flood maps, however, are built on digital elevation models (DEMs) referenced to mean sea level (MSL). Applying gauge-zero levels directly to an MSL-referenced DEM inflates every flood level by the height of MSL above the gauge zero.

We show this for Karachi using 9.9 years of hourly sea level from the Karachi tide gauge (UHSLC h147b; 31 January 2007–15 December 2016; 86,547 hours, 541 missing). On this gauge, MSL lies **1.849 m** above the gauge zero. The published 50-, 100- and 1000-year total water levels for Karachi (3.73, 3.76 and 3.92 m; Khan et al., 2020) are therefore **1.88, 1.91 and 2.07 m above MSL**. The 100-year level of 1.91 m agrees with an independent model estimate, the GTSM-ERA5 100-year level at the nearest station 3.7 km away (1.79 m), to within 0.12 m. The two estimates had appeared to disagree by a factor of two until the datum was corrected.

On a 25 km × 15 km box of the Karachi coast (SRTM, about 30 m, connected bathtub), where 47.9 km² of the box is sea, the uncorrected 100-year level floods **120.2 km²**, the corrected level **63.7 km²** and the GTSM level **59.4 km²** (sea included). Counting land only, that is 72.3, 15.7 and 11.5 km²: the datum error alone multiplies the flooded land area by 4.6.

We also fitted a 23-constituent harmonic tide model to the same record. On the final two years, withheld from the fit (17,508 hours), it predicts sea level with RMSE **0.118 m** and correlation **0.987**. We use it to place a historical surge shape (Global Tide and Surge Reanalysis, GTSR) at chosen tidal phases. To reach the corrected 100-year level, a surge needs to peak at only **0.31 m** if it coincides with spring high water (tide +1.60 m at that hour). If it peaks at low water (tide −0.87 m), it needs **0.72 m**, and the total still reaches 1.91 m only because the surge carries into the next high tide.

We recommend that every application of gauge-derived extreme levels to DEMs state and apply the datum offset. For Karachi that offset is 1.849 m.

**Keywords:** extreme sea level; vertical datum; tide gauge; Karachi; coastal flooding; harmonic analysis; storm surge; SRTM

---

## 1 Introduction
Coastal flood maps combine an extreme still-water level (tide + surge, sometimes plus waves and sea-level rise) with a DEM, usually through a connected "bathtub" fill or a hydrodynamic model.

The two inputs come from different worlds. Extreme levels are usually derived from tide-gauge records, which are measured from a local gauge zero (often chart datum or a historical benchmark). DEMs such as SRTM are referenced to a geoid (EGM96), close to local MSL. If the datum gap is not removed, flood levels are biased upward by the full offset, which in macrotidal settings can be metres.

Karachi is Pakistan's largest city (about 20 million people) and main port. Its coast is exposed to Arabian Sea cyclones (e.g. Biparjoy, June 2023) and monsoon surges. Khan et al. (2020) analysed the Karachi Port record and published return levels of total water level. These are natural inputs for flood mapping, but they are expressed relative to the gauge zero. We quantify the effect of that datum on mapped flooding. We also check the corrected levels against an independent global model (GTSM-ERA5; Muis et al., 2020), and build a validated tide model for placing surges at realistic tidal phases.

---

## 2 Data

### 2.1 Karachi hourly tide gauge
The University of Hawaii Sea Level Center fast-delivery/research-quality record h147b (Karachi): hourly sea level in mm above the gauge zero, 2007-01-31 10:00 to 2016-12-15 12:00 (gauge clock, taken as UTC). Of **86,547** hours, **541** are flagged missing (−32767). The file is in `global_data/tide/karachi_hourly_h147b.csv`.

Statistics of the record:
- **MSL:** mean level 1.849 m above the gauge zero (the record mean; we did not apply a nodal correction).
- **Tidal range:** mean daily range 2.295 m, consistent with the 2.3 m reported for Karachi Port by Khan et al. (2020).
- **Highest hourly level:** +1.791 m above MSL (3.64 m on the gauge scale).
- **Annual maxima above the gauge zero (m):**

| 2007 | 2008 | 2009 | 2010 | 2011 | 2012 | 2013 | 2014 | 2015 | 2016 |
|---|---|---|---|---|---|---|---|---|---|
| 3.493 | 3.637 | 3.416 | 3.538 | 3.488 | 3.450 | 3.493 | 3.640 | 3.496 | 3.536 |

### 2.2 Published extreme levels
Khan et al. (2020), Karachi Port total water levels: 50-year 3.73 m, 100-year 3.76 m, 1000-year 3.92 m, from the same gauge's record. Their annual-maximum series is consistent with the 3.42–3.64 m maxima above, which supports reading these levels as above the gauge zero.

### 2.3 GTSM-ERA5 return levels
The Global Tide and Surge Model forced by ERA5 (Muis et al., 2020) provides return levels of total water level relative to MSL at coastal output points. Nearest point to Karachi: index 16942 at 67.017°E, 24.771°N, 3.7 km away. Its levels (m above MSL):

| 2 yr | 5 yr | 10 yr | 25 yr | 50 yr | 100 yr |
|---|---|---|---|---|---|
| 1.681 | 1.719 | 1.741 | 1.764 | 1.777 | 1.787 |

### 2.4 Surge shape
The Global Tide and Surge Reanalysis (GTSR; Muis et al., 2016), daily maxima 1979–2014. Nearest station `diva_id__2670`, 6.0 km away. Its largest recorded surge window (5 days) was 0.265, 0.405, **0.600**, 0.428 and 0.275 m.

### 2.5 Terrain
SRTM (about 30 m, EGM96 heights, reprojected to UTM 42N), cropped to the box 66.95–67.20°E, 24.78–24.92°N (Lyari–Korangi coast). Sea cells without data (31,941 cells) were filled from neighbours before the bathtub analysis. Sea and land were separated with a 30 m sea mask of the Pakistan coast.

---

## 3 Methods

### 3.1 Datum conversion
Level above MSL = published level − 1.849 m.

### 3.2 Connected bathtub
For each still-water level L from 0 to 6 m in 0.25 m steps, cells with elevation below L that connect to the sea (4-connectivity, seeded from sea-mask cells) are flooded with depth L − z. Area, maximum and mean depth, and volume are recorded. Areas at the three candidate 100-year levels are interpolated from this curve.

### 3.3 Harmonic tide model
We fitted 23 constituents by least squares:
- semidiurnal: M2, S2, N2, K2, 2N2, MU2, NU2, L2, T2;
- diurnal: K1, O1, P1, Q1, J1, OO1;
- shallow-water: M4, MS4, MN4, M6;
- long-period: SA, SSA, MF, MM.

No nodal corrections were applied. To test it, we fitted on data before 2014-12-16 and predicted the final 17,508 valid hours. The operational constants (`karachi_tide_constants.json`) use the full record.

### 3.4 Surge–tide combination
An hourly series is built as (scaled GTSR surge shape) + (predicted tide), with the surge peak placed at a chosen tidal phase:
- **spring high:** the highest predicted high water in a two-year span;
- **ordinary high:** a typical high water;
- **low:** a low water.

For a return-period target, the surge scale is solved (by bisection) so that the series maximum equals the target total water level. This is a linear superposition and ignores tide–surge interaction.

---

## 4 Results

### 4.1 Datum offset and return levels
**Table 1.** 100-year and other levels on two datums.

| Source | 50 yr | 100 yr | 1000 yr | Datum |
|---|---|---|---|---|
| Khan et al. (2020), as published | 3.73 | 3.76 | 3.92 | gauge zero |
| Khan et al. (2020), converted | **1.881** | **1.911** | **2.071** | MSL |
| GTSM-ERA5, nearest point | 1.777 | 1.787 | – | MSL |

Converted, the gauge-based and model-based 100-year levels differ by 0.124 m (Fig. 3). Before conversion they appeared to differ by 1.97 m (a factor of 2.1). The highest observed hourly level (+1.79 m above MSL) lies between the two 100-year estimates, as expected for a 10-year record.

### 4.2 Flooded area
**Table 2.** Connected flooded area in the Karachi box (SRTM) at the three candidate 100-year levels.

| Level | Above MSL | Flooded area |
|---|---|---|
| Khan 100 yr applied at gauge datum (incorrect) | 3.76 m | **120.2 km²** |
| Khan 100 yr converted to MSL | 1.91 m | **63.7 km²** |
| GTSM 100 yr | 1.79 m | **59.4 km²** |

The full area–level curve, with depth and volume statistics for every level from 0 to 6 m, is in `results.json` (`karachi_box.library`) and Fig. 4. The box includes 47.9 km² of sea (wet at 0 m). Counting land only, the three levels flood 72.3, 15.7 and 11.5 km²: the datum error multiplies the flooded land area by 4.6.

### 4.3 Tide model accuracy
Held-out test (Fig. 1): RMSE 0.118 m, correlation 0.987 over 17,508 hours. Over the full record, the fit RMSE is 0.096 m; the 99th percentile of residuals is 0.239 m and the largest residual 0.877 m (surge or meteorological events).

Largest amplitudes (Fig. 2):

| Constituent | M2 | K1 | S2 | O1 | N2 |
|---|---|---|---|---|---|
| Amplitude (m) | 0.81 | 0.39 | 0.31 | 0.20 | 0.19 |

The full list is in `results.json`. The mixed, mainly semidiurnal regime matches published descriptions of the Karachi tide. Predicted tide ranges from −2.059 to +1.614 m about MSL.

### 4.4 Surge–tide timing
With the 2014 GTSR shape (peak 0.60 m) scaled to reach the corrected 100-year total of 1.911 m (Fig. 5):
- **Spring high water:** tide +1.604 m at the surge peak; the surge needed is 0.307 m.
- **Low water:** tide −0.871 m at the surge peak; the surge needed is 0.720 m, and the 1.911 m total is reached later, when the surge tail meets the next high water.

At Karachi, tidal phase decides whether a modest surge becomes a 100-year event. The tide alone reaches 1.61 m above MSL, 84% of the 100-year total.

---

## 5 Discussion
1. **How common is the error?** Return levels in gauge-based studies are often tabulated without an explicit datum, and the step to a DEM is left to users. In macrotidal or mesotidal settings the offset is of the order of half the tidal range: here 1.85 m against a 2.3 m mean range. Any user applying such levels directly will overstate flooding by a large margin.
2. **Residual datum uncertainty.** SRTM heights are referenced to EGM96, not to local MSL. The two can differ by decimetres along a coast. Without levelling between the gauge benchmark and the geoid we cannot resolve this, so the corrected levels carry an uncertainty of perhaps ±0.3 m. That uncertainty is small next to the 1.85 m error removed.
3. **Bathtub limits.** A connected bathtub overstates flooding for short surges, because water cannot fill low areas within a few hours. Defences, drains and buildings are ignored, and SRTM in the city includes buildings and vegetation. A dynamic simulation (stage boundary in a 2D model) is more realistic; our earlier work shows it can give less flooding than the bathtub when the domain edge is high ground. Neither method changes the datum conclusion.
4. **Not modelled.** Wave set-up and run-up, tide–surge interaction, spatial variation of tide along the coast (smaller range toward Gwadar), and sea-level rise (the Karachi trend is about 3.6 mm yr⁻¹).
5. **Validation gap.** No mapped observed coastal flood of Karachi was available, so the flood areas are not validated against an event. The tide model is validated against the gauge.

## 6 Conclusions
- MSL is 1.849 m above the Karachi gauge zero. Published Karachi extreme levels must be lowered by this amount before use with MSL-referenced DEMs: 100-year 3.76 → 1.91 m.
- After correction, gauge-based and model-based (GTSM) 100-year levels agree within 0.12 m.
- Applying the uncorrected level floods 4.6× more land on a Karachi coastal box (72.3 against 15.7 km²).
- A 23-constituent tide model predicts withheld years with RMSE 0.118 m. At Karachi, tidal phase determines how large a surge must be to reach a given total level: 0.31 m at spring high water against 0.72 m at low water.

## Figures
- Fig. 1 `fig1_holdout_tide.png`: 30 days of held-out observed and predicted sea level, with residuals.
- Fig. 2 `fig2_constituents.png`: the 12 largest constituent amplitudes.
- Fig. 3 `fig3_return_levels.png`: return levels: GTSM against Khan et al. (2020) as published and converted to MSL.
- Fig. 4 `fig4_area_vs_level.png`: connected flooded area against still-water level, with the three 100-year levels marked.
- Fig. 5 `fig5_tide_surge.png`: hourly tide + surge series with the surge peak at spring high water and at low water, both scaled to the corrected 100-year total.
- To add: a map of the box with the flood extent at 3.76 m against 1.91 m (both rasters can be made from the level library).

## Data and code
- Gauge: UHSLC h147b.
- GTSM-ERA5 return levels and GTSR: Deltares/VU, 4TU.ResearchData.
- SRTM: NASA.
- Code: `tide_utils.py`, `coastal_utils.py` (`karachi_anchors_above_msl`, `build_tide_surge_series`), `coastal_layers_utils.py` (`level_library`), `papers/P6_karachi_datum/make_figures.py`.

## References
- Khan, M. S. et al.: Extreme sea level analysis for Karachi coast, [journal and details to verify], 2020.
- Muis, S., Verlaan, M., Winsemius, H. C., Aerts, J. C. J. H. and Ward, P. J.: A global reanalysis of storm surges and extreme sea levels, Nat. Commun., 7, 11969, 2016.
- Muis, S. et al.: A high-resolution global dataset of extreme sea levels, tides, and storm surges, including future projections, Front. Mar. Sci., 7, 263, 2020.
- Caldwell, P. C., Merrifield, M. A. and Thompson, P. R.: Sea level measured by tide gauges from global oceans – the Joint Archive for Sea Level holdings, NOAA NCEI, 2015.
- Pawlowicz, R., Beardsley, B. and Lentz, S.: Classical tidal harmonic analysis including error estimates in MATLAB using T_TIDE, Comput. Geosci., 28, 929–937, 2002.
- Farr, T. G. et al.: The Shuttle Radar Topography Mission, Rev. Geophys., 45, RG2004, 2007.

*(Verify every reference, especially the full citation of Khan et al. 2020.)*

## Appendix A. Area-level curve, Karachi box

| Level (m above MSL) | Area incl. 47.9 km2 sea (km2) | Max depth (m) | Mean depth (m) | Volume (10^6 m3) |
|---|---|---|---|---|
| 0.0 | 47.9 | 0.94 | 0.0 | 0.0 |
| 0.25 | 48.1 | 1.19 | 0.25 | 12.0 |
| 0.5 | 48.2 | 1.44 | 0.499 | 24.0 |
| 0.75 | 48.7 | 1.69 | 0.742 | 36.1 |
| 1.0 | 49.4 | 1.94 | 0.98 | 48.4 |
| 1.25 | 51.1 | 2.19 | 1.192 | 61.0 |
| 1.5 | 53.4 | 2.44 | 1.386 | 74.0 |
| 1.75 | 58.1 | 2.69 | 1.51 | 87.8 |
| 2.0 | 66.7 | 2.94 | 1.551 | 103.4 |
| 2.25 | 73.5 | 3.19 | 1.648 | 121.1 |
| 2.5 | 82.1 | 3.44 | 1.708 | 140.3 |
| 2.75 | 89.3 | 3.69 | 1.811 | 161.8 |
| 3.0 | 96.4 | 3.94 | 1.919 | 185.0 |
| 3.25 | 104.3 | 4.19 | 2.018 | 210.4 |
| 3.5 | 113.0 | 4.44 | 2.107 | 238.1 |
| 3.75 | 120.0 | 4.69 | 2.228 | 267.3 |
| 4.0 | 126.1 | 4.94 | 2.365 | 298.2 |
| 4.25 | 131.2 | 5.19 | 2.519 | 330.4 |
| 4.5 | 135.6 | 5.44 | 2.682 | 363.8 |
| 4.75 | 139.9 | 5.69 | 2.846 | 398.3 |
| 5.0 | 145.9 | 5.94 | 2.976 | 434.3 |
| 5.25 | 150.3 | 6.19 | 3.136 | 471.3 |
| 5.5 | 154.1 | 6.44 | 3.305 | 509.4 |
| 5.75 | 157.4 | 6.69 | 3.485 | 548.4 |
| 6.0 | 160.5 | 6.94 | 3.664 | 588.2 |
