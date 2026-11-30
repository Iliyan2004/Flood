# Glacial lake outburst floods in the Karakoram: how far empirical peak-discharge formulas and 2D solvers can be trusted

**Short title:** GLOF peak flows and simulation limits in the Karakoram
**Target journal:** Natural Hazards and Earth System Sciences; alternative: Journal of Glaciology (short), Landslides
**Authors:** 
**Status:** Draft v1, 30 Nov 2026.
- **Sources:** `results.json` (written by `make_figures.py` from the HMAGLOFDB event catalogue via `glof_events_utils.py`); `studies/loss_validation/glof_shishper_tests.json`; full-application runs of 27 Nov 2026.
- **Missing:** an observed Shishper 2022 flood extent. This paper therefore does not claim a validated inundation map (Section 5).

---

## Abstract

Pakistan's Karakoram and Hindu Kush hold more than 3,000 glacial lakes. Hazard screening relies on two simplifications: empirical formulas that turn lake volume into peak discharge, and 2D hydrodynamic models that route the release downstream. We test both.

**Popov (1991) formula** (Q = 0.0048 V^0.896), checked against the 32 events in the High Mountain Asia GLOF database (HMAGLOFDB; 774 events) that report both volume and peak discharge:
- **All events:** median ratio of predicted to observed peak 2.1 (10th–90th percentile 0.30–53.5).
- **Moraine-dammed lakes** (n = 16): median 1.05 (0.11–14.3).
- **Supraglacial lakes** (n = 11): 2.8 (0.36–54).
- **Ice-dammed lakes** (n = 5): 17.4 (7.7–81).

Ice-dammed lakes dominate the Pakistan record (76 of 151 documented Pakistani events, 50%; 42 drained through subglacial tunnels). The formula is therefore least reliable for exactly the lakes most likely to burst in Pakistan. For Shishper (2022) it gives 30,388 m³ s⁻¹ against the reported 3,737. Only 9 Pakistani events report a volume and 3 a peak discharge, all of them Shishper.

**2D simulation:** we released a volume-conserving triangular outburst hydrograph (38.99 × 10⁶ m³, peak 3,737 m³ s⁻¹, 5.80 h) in LISFLOOD-FP at the lake.
- **On the steep glacier tongue:** the local-inertial (ACC) solver created water, storing up to about 200× the released volume, on CPU and GPU, with every timestep, CFL and diffusion setting tried. DG2 conserved mass but its timestep collapsed to 2 × 10⁻⁴ s within 42 min.
- **At the valley floor** (Hassanabad), ACC conserved mass (stored/released 1.00–1.08) and produced 2.06 km² flooded with 9.6 m maximum depth. Released at the lake, the same model reported 36.7 km² and 69 m.

We recommend:
- type-specific empirical uncertainty bands, not a single formula;
- releasing outburst hydrographs below steep reaches;
- an automatic water-balance check (stored ÷ released volume) on every run.

**Keywords:** glacial lake outburst flood; GLOF; Popov formula; Shishper; Karakoram; LISFLOOD-FP; peak discharge; ice-dammed lakes

---

## 1 Introduction
Glacial lake outburst floods (GLOFs) are among the most destructive mountain hazards in Pakistan. Notable examples are the repeated Shishper outbursts that damaged the Karakoram Highway at Hassanabad (2019, 2020, 2022) and the historical Shyok and Hunza ice-dam bursts. Screening tools typically estimate peak discharge from lake volume (Popov, 1991; Huggel et al., 2002; Walder and Costa, 1996) and route it with a 2D model. Both steps are poorly constrained for Pakistan: few events are documented quantitatively, and lake release points sit on terrain much steeper than the floodplains 2D solvers are usually tested on.

This study:
1. quantifies the Popov formula's error by lake type using the HMAGLOFDB catalogue;
2. characterises the Pakistan record;
3. tests a 2D GPU solver on a documented Pakistani outburst (Shishper 2022) and identifies where it fails.

---

## 2 Data

### 2.1 HMAGLOFDB
The High Mountain Asia GLOF database (Zheng et al., 2021, updated): **774** events, **151** in Pakistan (47 since 2000), with lake type, mechanism, date, coordinates and, where documented, volume and peak discharge. The file `HMAGLOFDB_events.csv` is latin-1 encoded; non-breaking spaces in numeric fields were cleaned, which recovered one event lost in an earlier quick analysis.
- **Both volume and peak reported:** 32 events (16 moraine-dammed, 11 supraglacial, 5 ice-dammed).
- **Pakistan:** only 9 events report a volume and 3 a peak discharge, all three Shishper.

### 2.2 Shishper 2022
Documented event values: lake volume 38.987 × 10⁶ m³, peak discharge 3,737 m³ s⁻¹ (reported). Lake at about 36.40°N, 74.61°E; downstream community Hassanabad (36.298°N, 74.595°E).

### 2.3 Lake inventories
- **HydroLAKES** (Messager et al., 2016): 953 Pakistani lakes.
- **PMD 2024 glacial lake inventory:** 3,378 lakes, with dam type, glacier relation and nearest village. Shishper is absent (it formed in 2018). Volumes are derived from area with Huggel et al. (2002).

### 2.4 Terrain
National SRTM (30 m) and a 15 m GEM mosaic. The latter has no-data holes (37% of a Hunza box), filled by delta-surface fill from SRTM (Grohman et al., 2006).

---

## 3 Methods

### 3.1 Empirical check
For each of the 32 events: Popov Q = 0.0048 V^0.896 (V in m³), divided by the documented peak. Percentiles (10, 25, 50, 75, 90) were computed by lake type. These distributions are used in SAILAB as an "empirical band": every volume-based discharge estimate is reported with the documented-event range for its lake type.

### 3.2 Outburst hydrograph
A triangle whose area equals the lake volume: duration = 2V/Q_p = 5.796 h for Shishper. Time to peak is the Froehlich (2008) breach time when a dam height is known; otherwise one third of the duration (1.932 h, assumed).

### 3.3 Release location and solver tests
LISFLOOD-FP 8.2 point-source inflow (the boundary value is read per metre of cell width, which we verified, so it is divided by the release width; 25 cells, 375 m on the 15 m grid). The release cell was chosen by:
- finding the lake's spill point;
- following steepest descent;
- optionally walking down to the valley floor.

Each run reports a water-balance ratio: peak stored volume ÷ released volume.

The variants tested:
- **Release point:** the lake point on the glacier tongue, or the valley floor at Hassanabad.
- **Terrain:** GEM 15 m with holes; GEM with holes filled; SRTM 30 m.
- **Solver and settings:** ACC on CUDA and on CPU; CFL 0.3; θ 0.8; DG2.

---

## 4 Results

### 4.1 Popov error by lake type
**Table 1.** Popov estimate ÷ documented peak.

| Type | n | p10 | p25 | Median | p75 | p90 |
|---|---|---|---|---|---|---|
| All | 32 | 0.30 | 0.43 | **2.12** | 11.3 | 53.5 |
| Moraine dammed | 16 | 0.11 | 0.33 | **1.05** | 2.26 | 14.3 |
| Supraglacial | 11 | 0.36 | 0.79 | **2.83** | 11.7 | 54.0 |
| Ice dammed | 5 | 7.68 | 10.5 | **17.4** | 49.5 | 81.3 |

Figure 1 shows each event; Fig. 2 the distributions; the full list is in `table_points.md`.

- **Moraine dams:** central estimates are unbiased, but the 10–90% range spans two orders of magnitude.
- **Ice dams:** these drain through tunnels over days, so peaks are far smaller than volume alone implies (e.g. Kyagar 1998: 133.5 × 10⁶ m³, observed 1,850 against predicted 91,553 m³ s⁻¹).

### 4.2 The Pakistan record
Of 151 documented Pakistani events (1661–2025; Fig. 4):

| Lake type | Ice dammed | Supraglacial | Unknown | Moraine dammed | Water pocket | Landslide dammed | Thermokarst |
|---|---|---|---|---|---|---|---|
| Events | 76 | 29 | 20 | 17 | 5 | 3 | 1 |

- **Mechanism:** 104 unknown; 42 subglacial tunnel; 3 supraglacial drainage; 1 moraine collapse.
- **Events per decade:** 1890s 11, 1900s 18, 1970s 14, 2000s 18, 2010s 17, 2020s 12 (to 2025). The early peaks reflect the historical Karakoram ice-dam period.
- **Shishper 2022:** Popov gives 30,388 m³ s⁻¹, 8.1× the reported 3,737, consistent with the supraglacial / ice-dam behaviour above.

### 4.3 Solver behaviour on Shishper
**Table 2.** Outburst routing variants.

| Release / terrain / solver | Stored ÷ released | Outcome |
|---|---|---|
| Lake point, 1 cell, GEM15 with holes, ACC (CUDA) | 1.10 (water trapped against holes) | invalid: 0.42 km², flow stopped at a terrain hole |
| Lake point, 25 cells, GEM15 holes filled from SRTM, ACC (CUDA) | ~200× by 7.8 h | invalid: solver created water |
| Same, ACC on CPU / CFL 0.3 / θ 0.8 | 120–180× at 2 h | invalid in every variant |
| Lake point, SRTM 30 m only, ACC | 45× at 1 h (stable for 30 min) | invalid |
| Lake point, SRTM 30 m, DG2 | 1.00 at 42 min, then timestep 2 × 10⁻⁴ s | accurate but stalls |
| Valley floor (Hassanabad), SRTM 30 m, ACC | 1.00 at 2 h | valid: 1.14 km² |
| Valley floor (Hassanabad), GEM15 delta-filled, ACC, full application | 1.08 | **valid: 2.06 km², 9.59 m maximum depth** |

The full application run at the valley floor delivered 38,987,015 m³ (to within 0.00004% of the volume). It moved the release 333 m down a steep reach (104 m elevation drop) to the valley floor. Exposure: 125 people (WorldPop 2025); 9,667 buildings in the domain, 6,000 assessed, of which 1 was severely submerged.

The same hydrograph released at the lake reported 36.7 km², 69.2 m maximum depth, 45,608 people exposed and 5,986 buildings severely submerged. That run is numerically invalid (mass created), but nothing in its exit status showed it.

### 4.4 Hydrograph
Shishper: duration 5.796 h, time to peak 1.932 h, volume conserved to rounding (Fig. 3).

---

## 5 Discussion
1. **Use type-specific bands.** A single empirical formula misleads most for ice-dammed lakes, which make up half the Pakistan record. Reporting the documented-event band for each lake type (e.g. moraine median 1.05×, p10–p90 0.11–14.3×) conveys the real uncertainty. Ice-dam outbursts need tunnel-drainage models (e.g. Clague and Mathews, 1973; Ng and Björnsson, 2003), not volume formulas.
2. **Why ACC fails at the lake.** The local-inertial approximation drops the convective acceleration term and is known to be unstable at high Froude numbers and on steep slopes. A concentrated point source on a glacier tongue (local slopes > 30%) combines both. DG2 handles it but at a cost that is impractical for screening.
3. **Practical rule.** Release outburst hydrographs at the first valley-floor reach below the steep section, and treat the steep reach as instantaneous transfer. This loses attenuation in the upper reach, so peaks downstream are conservative (too high).
4. **Silent failure.** The lake-point run would have reported 45,608 people exposed instead of 125, with no error. A water-balance check (flag when stored ÷ released > 1.25) caught it.
5. **Validation gap.** No mapped extent of the 2022 Shishper flood at Hassanabad was available, so the 2.06 km² valley-floor result is not validated. Sentinel-2 or Planet imagery from May 2022, or field mapping of the eroded channel, would make this a validation study.

## 6 Conclusions
- Popov (1991) is unbiased in the median for moraine-dammed lakes (1.05×) but overestimates supraglacial (2.8×) and ice-dammed (17×) outbursts. Ice-dammed lakes are half of Pakistan's 151 documented events.
- Pakistan's quantitative GLOF record is extremely thin: 9 volumes, 3 peaks, all from Shishper.
- On steep glacier tongues, the local-inertial solver silently creates water (up to about 200×) on both CPU and GPU. Released at the valley floor it conserves mass (1.00–1.08).
- Every outburst simulation should report a water-balance ratio.

## Figures
- Fig. 1 `fig1_popov_vs_observed.png`: Popov against documented peaks by lake type (log–log; 1:1 and ×10 lines).
- Fig. 2 `fig2_ratio_by_type.png`: distribution of the Popov ÷ observed ratio by type.
- Fig. 3 `fig3_shishper_hydrograph.png`: Shishper 2022 outburst hydrograph.
- Fig. 4 `fig4_pakistan_catalogue.png`: Pakistan GLOFs per decade, and by lake type.
- To add: maps of the two Shishper runs (lake point against valley floor). Run IDs are `9b8d0ed975731a7b` (lake point) and `5a8c5d8856883f89` (valley floor); their 3D pages and depth rasters are in `fis_cache/`.

## Data and code
- HMAGLOFDB (Zheng et al.).
- Code: `glof_utils.py` (`outburst_hydrograph`, Popov, Froehlich), `glof_events_utils.py` (`popov_validation`, `empirical_band`), `flood_model.py` (`lake_release_cells`, point sources), `make_figures.py`.

## References
- Popov, N.: Assessment of glacial debris flow hazard in the north Tien-Shan, Proc. Soviet–China–Japan Symposium, 1991.
- Huggel, C., Kääb, A., Haeberli, W., Teysseire, P. and Paul, F.: Remote sensing based assessment of hazards from glacier lake outbursts, Can. Geotech. J., 39, 316–330, 2002.
- Froehlich, D. C.: Embankment dam breach parameters and their uncertainties, J. Hydraul. Eng., 134, 1708–1721, 2008.
- Walder, J. S. and Costa, J. E.: Outburst floods from glacier-dammed lakes, Earth Surf. Process. Landforms, 21, 701–723, 1996.
- Zheng, G. et al.: Increasing risk of glacial lake outburst floods from future Third Pole deglaciation, Nat. Clim. Change, 11, 411–417, 2021.
- Messager, M. L. et al.: Estimating the volume and age of water stored in global lakes, Nat. Commun., 7, 13603, 2016.
- Grohman, G., Kroenung, G. and Strebeck, J.: Filling SRTM voids: the delta surface fill method, Photogramm. Eng. Remote Sens., 72, 213–216, 2006.
- Bazai, N. A. et al.: Increasing glacial lake outburst flood hazard in response to surge glaciers in the Karakoram, Earth-Sci. Rev., 212, 103432, 2021.
- Ng, F. and Björnsson, H.: On the Clague–Mathews relation for jökulhlaups, J. Glaciol., 49, 161–172, 2003.

*(Verify references before submission.)*

## Appendix A. All 32 events with volume and documented peak

| Lake | Year | Type | Volume (Mm3) | Documented peak (m3/s) | Popov (m3/s) | Ratio |
|---|---|---|---|---|---|---|
| Unknown | 1929 | Ice dammed | 1350.300 | 7,100 | 727,959 | 102.53 |
| Kyagar | 1998 | Ice dammed | 133.500 | 1,850 | 91,553 | 49.49 |
| Kyagar | 1999 | Ice dammed | 45.780 | 6,070 | 35,092 | 5.78 |
| Kyagar | 2002 | Ice dammed | 115.190 | 4,610 | 80,217 | 17.40 |
| Kyagar | 2009 | Ice dammed | 18.350 | 1,470 | 15,469 | 10.52 |
| Tara Co | 1935 | Moraine dammed | 2.100 | 1,036 | 2,218 | 2.14 |
| Lake number 17 | 1958 | Moraine dammed | 0.200 | 221 | 270 | 1.22 |
| Longda Co | 1964 | Moraine dammed | 3.600 | 3,100 | 3,595 | 1.16 |
| Gelhaip Co | 1964 | Moraine dammed | 7.170 | 6,048 | 6,665 | 1.10 |
| Damenhai Co | 1964 | Moraine dammed | 1.070 | 2,812 | 1,212 | 0.43 |
| Lake number 2 (Tuyuksu) | 1973 | Moraine dammed | 0.224 | 10,000 | 299 | 0.03 |
| Unnamed | 1977 | Moraine dammed | 3.200 | 10,000 | 3,235 | 0.32 |
| Lake number 17 | 1977 | Moraine dammed | 0.040 | 630 | 64 | 0.10 |
| Cirenma Co | 1981 | Moraine dammed | 19.000 | 16,000 | 15,959 | 1.00 |
| Bogatyr | 1985 | Moraine dammed | 9.300 | 100 | 8,414 | 84.14 |
| Guangxie Co | 1988 | Moraine dammed | 3.310 | 1,270 | 3,334 | 2.63 |
| Luggye Tsho | 1994 | Moraine dammed | 18.000 | 2,500 | 15,204 | 6.08 |
| Jialong Co | 2002 | Moraine dammed | 0.100 | 1,242 | 145 | 0.12 |
| Gya | 2014 | Moraine dammed | 0.600 | 32 | 722 | 22.56 |
| Langmale | 2017 | Moraine dammed | 1.300 | 4,400 | 1,443 | 0.33 |
| Tomutse Lake | 2024 | Moraine dammed | 0.340 | 966 | 434 | 0.45 |
| Lake number 6 | 1974 | Supraglacial | 0.026 | 100 | 43 | 0.43 |
| Lake number 17 | 1977 | Supraglacial | 0.460 | 500 | 569 | 1.14 |
| Lake number 7 | 1979 | Supraglacial | 0.082 | 340 | 121 | 0.36 |
| Unnamed | 1980 | Supraglacial | 0.240 | 23 | 318 | 13.81 |
| Unnamed | 1986 | Supraglacial | 0.090 | 16 | 132 | 8.24 |
| Lake number 8 | 1993 | Supraglacial | 0.100 | 15 | 145 | 9.66 |
| Lake number 8 | 2014 | Supraglacial | 0.035 | 20 | 57 | 2.83 |
| Lemthang Tsho | 2015 | Supraglacial | 0.370 | 1,562 | 468 | 0.30 |
| Lake number 1 | 2015 | Supraglacial | 0.325 | 5 | 417 | 83.35 |
| Unknown | 2015 | Supraglacial | 0.345 | 210 | 440 | 2.09 |
| Lake number 1 | 2019 | Supraglacial | 0.200 | 5 | 270 | 53.95 |
