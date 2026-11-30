# How much do radar flood maps agree, and with what? Sentinel-1 change detection, Copernicus GFM and VIIRS optical extents across Pakistan floods, 2022–2025

**Short title:** Radar vs optical flood maps in Pakistan
**Target journal:** Remote Sensing (MDPI) or IEEE JSTARS; alternative: International Journal of Applied Earth Observation and Geoinformation
**Authors:** [to be supplied]
**Status:** Draft v1, 30 Nov 2026.
- **Experiments run on 30 Nov 2026:** `work/run_cases.py` → `work/cases.json`; `work/clamp_test.py` → `work/clamp_test.json`.
- **Figures and tables:** `make_figures.py`.

---

## Abstract

Flood maps from Sentinel-1 radar underpin flood response and model validation in Pakistan. They are rarely checked against an independent, non-radar product. We compared three products at 30 m over twelve 13 km × 13 km cases from the 2022 Sindh, 2022 Khyber Pakhtunkhwa, 2023 and 2025 Punjab floods:
1. **Our own Sentinel-1 map:** a simple, transparent before/after change detection on VV backscatter (median dB; Otsu threshold clamped to −23 to −15 dB; ≥ 3 dB drop; permanent water removed);
2. **Copernicus Global Flood Monitoring (GFM):** an ensemble of three algorithms on the same satellite;
3. **UNOSAT VIIRS optical flood extent** (14–20 November 2022) for the three Sindh areas.

**Results:**
- **Our map vs GFM:** on the six 2022 Sindh cases, CSI ranged 0.44–0.83 (mean 0.65). False alarms were few (FAR 0.004–0.28); misses were the main difference (POD 0.50–0.86).
- **Weak cases:** our map was weakest wherever the Otsu threshold hit the −15 dB cap (7 of 12 cases). Raising the cap to −13 dB improved agreement in four of five such cases, e.g. Jalalpur Pirwala 2025: CSI 0.36 → 0.49 (0.53 at −12 dB); Chenab at Jhang: 0.75 → 0.82.
- **Both radar products vs VIIRS:** in November 2022, VIIRS marked 102–121 km² of each roughly 155 km² box as flooded. The radar products found 15–63 km². Against VIIRS, GFM scored CSI 0.19–0.55 and our map 0.14–0.50, while the trivial "flood everything" map scored 0.66–0.81.

The disagreement is not noise. VIIRS (375 m, a 7-day composite) maps the wet landscape, including saturated fields and flooded vegetation. Radar maps open standing water at the date of each pass. The two "observed flood extents" therefore differ by a factor of 2–7 in area. Validation results for flood models in Pakistan depend heavily on which one is chosen.

**Keywords:** Sentinel-1; SAR; change detection; Copernicus GFM; VIIRS; flood mapping; Pakistan floods; validation reference

---

## 1 Introduction
Flood extent maps from satellites are the usual "truth" for validating flood models and for estimating impacts. Three families are common:
- **Sentinel-1 SAR change detection.** Water is dark (specular reflection); 10–20 m; day and night; through cloud.
- **Ensemble SAR products,** such as Copernicus GFM (Salamon et al., 2021), which combines three algorithms (TU Wien, LIST, DLR).
- **Optical/thermal products,** such as NOAA VIIRS flood maps (Li et al., 2013) used by UNOSAT, at 375 m with daily revisit but blocked by cloud.

In the 2022 Pakistan floods, the UNOSAT VIIRS maps were the most widely used national products. GFM covered the event systematically.

Users often treat these products as interchangeable. We test that assumption. We built a simple, documented radar change-detection method and compared it with GFM and with VIIRS over a set of Pakistani floods.

---

## 2 Data

### 2.1 Sentinel-1
Radiometrically terrain-corrected gamma-nought (RTC), IW mode, VV polarisation, from Microsoft Planetary Computer (collection `sentinel-1-rtc`). Read anonymously with a shared access signature (SAS) token from the public endpoint. Assets are cloud-optimised GeoTIFFs. Each scene was resampled by area-averaging onto a 30 m UTM grid per case.

### 2.2 Copernicus GFM
Daily ensemble flood extent, reference water mask and exclusion mask (20 m), read through the open EODC STAC catalogue. Scenes in each case's post-event window were folded into a maximum extent; cells GFM never observed, excluded cells and reference-water cells were left out of scoring.

### 2.3 UNOSAT VIIRS
FL20221121PAK: VIIRS flood extent composite for 14–20 November 2022, with a cloud-obstruction layer. Cloud-obstructed cells were removed from scoring (0% cloud in all three boxes).

### 2.4 Permanent water
JRC Global Surface Water (Pekel et al., 2016): occurrence ≥ 50% and seasonality ≥ 9 months. Removed from all products.

### 2.5 Cases
Twelve boxes of 0.12° (about 13 km), listed in Table 1. They comprise:
- the three Sindh areas of the companion multi-model study (A: Manchar edge; B: north of Dadu; C: Shikarpur), in two windows: late August 2022 and mid-November 2022, the latter matching the VIIRS dates;
- Charsadda, KP (August 2022);
- the Sutlej at Kasur (August 2023, August 2025);
- the Ravi at Narowal (August 2025);
- Jalalpur Pirwala, at the Sutlej–Chenab confluence (September 2025);
- the Chenab near Jhang (September 2025).

---

## 3 Method

### 3.1 Change detection (our map)
For each case, with pre-event and post-event windows (Table 1):
1. median VV (dB) over all scenes in each window (up to 12 per window);
2. threshold T = Otsu split of the post-event dB histogram (−30 to +5 dB, 140 bins), clamped to [−23, −15] dB;
3. flooded = post < T **and** (post − pre) ≤ −3 dB, outside permanent water.

This is the standard bimodal-threshold change-detection approach (e.g. Martinis et al., 2015; Twele et al., 2016) in its simplest form. It has no trained model and no tuning to the test cases.

### 3.2 Scoring
Over cells observed by both products (and cloud-free for VIIRS): CSI, POD and FAR, plus each product's area. For comparisons with GFM, GFM is the reference; for comparisons with VIIRS, VIIRS is.

### 3.3 Threshold-cap test
For the five non-VIIRS cases where T hit the −15 dB cap, we repeated the classification with the cap at −13 and −12 dB, reusing the same scenes and GFM reference.

---

## 4 Results

### 4.1 Our map against GFM
**Table 1.** Our Sentinel-1 map against Copernicus GFM (30 m cells).

| Case | Pre / post scenes | Post dates | Threshold (dB) | Ours km² | GFM km² | Scored km² | CSI | POD | FAR |
|---|---|---|---|---|---|---|---|---|---|
| Sindh A, Aug 2022 | 10 / 4 | 27 Aug, 30 Aug, 3 Sep | −19.12 | 99.75 | 119.42 | 127.42 | **0.826** | 0.830 | 0.006 |
| Sindh B, Aug 2022 | 5 / 2 | 30 Aug, 3 Sep | −15.0* | 34.67 | 66.70 | 155.75 | 0.492 | 0.501 | 0.036 |
| Sindh C, Aug 2022 | 7 / 3 | 27 Aug, 30 Aug, 3 Sep | −18.88 | 96.64 | 148.80 | 156.50 | 0.646 | 0.647 | 0.004 |
| Sindh A, Nov 2022 | 9 / 3 | 14, 19 Nov | −16.88 | 58.00 | 62.82 | 127.55 | **0.803** | 0.856 | 0.072 |
| Sindh B, Nov 2022 | 4 / 1 | 14 Nov | −15.0* | 14.76 | 19.81 | 155.54 | 0.444 | 0.537 | 0.280 |
| Sindh C, Nov 2022 | 7 / 2 | 14, 19 Nov | −15.0* | 28.59 | 32.79 | 156.42 | 0.685 | 0.761 | 0.128 |
| Charsadda, Aug 2022 | 8 / 3 | 5, 6 Sep | −15.0* | 0.19 | 0.02 | 119.25 | 0.026 | 0.231 | 0.972 |
| Kasur (Sutlej), Aug 2023 | 4 / 2 | 22, 26 Aug | −15.0* | 0.14 | 0.00 | 142.08 | 0.000 | – | 1.000 |
| Kasur (Sutlej), Aug 2025 | 6 / 2 | 27 Aug, 4 Sep | −15.0* | 0.20 | 0.40 | 142.08 | 0.225 | 0.277 | 0.455 |
| Narowal (Ravi), Aug 2025 | 6 / 2 | 27 Aug, 4 Sep | −15.0* | 1.88 | 6.52 | 137.46 | 0.207 | 0.221 | 0.234 |
| Jalalpur Pirwala, Sep 2025 | 12 / 7 | 6, 9, 14, 18 Sep | −15.0* | 32.37 | 88.22 | 143.59 | 0.360 | 0.362 | 0.014 |
| Jhang (Chenab), Sep 2025 | 5 / 2 | 1, 9 Sep | −15.0* | 1.28 | 1.69 | 148.76 | 0.746 | 0.751 | 0.009 |

\* threshold clamped at the −15 dB cap.

- **Large floods (Sindh 2022, Jalalpur 2025):** our map is conservative. It almost never marks water that GFM does not (FAR ≤ 0.04 in August), but it misses part of GFM's extent.
- **Small floods (Charsadda, Kasur):** with < 1 km² flooded in the box, scores are unstable and mean little. The chosen boxes caught little of the flooding; we keep them to show the behaviour.
- **Coverage gap:** the Charsadda window had no Sentinel-1 pass between 26 August and 4 September 2022, a consequence of Sentinel-1B's failure in December 2021.

### 4.2 The threshold cap
**Table 2.** CSI (POD / FAR) against GFM for different caps on the threshold.

| Case | Raw Otsu (dB) | Cap −15 dB | Cap −13 dB | Cap −12 dB |
|---|---|---|---|---|
| Sindh B, Aug 2022 | −13.88 | 0.492 (0.50/0.04) | 0.514 (0.53/0.05) | 0.514 (0.53/0.05) |
| Jalalpur Pirwala 2025 | −12.38 | 0.360 (0.36/0.01) | 0.489 (0.50/0.03) | **0.525** (0.54/0.04) |
| Kasur 2025 | −7.88 | **0.225** (0.28/0.46) | 0.204 (0.39/0.70) | 0.128 (0.41/0.84) |
| Narowal 2025 | −7.88 | 0.207 (0.22/0.23) | 0.340 (0.42/0.36) | **0.380** (0.53/0.43) |
| Jhang 2025 | −8.38 | 0.746 (0.75/0.01) | **0.816** (0.87/0.08) | 0.790 (0.91/0.15) |
| Mean | | 0.406 | **0.473** | 0.467 |

When the window contains little water, the post-event histogram is not bimodal and Otsu returns a value far above water's backscatter (−7.9 to −8.4 dB). The cap then decides the result. A cap of −13 dB raised mean CSI from 0.406 to 0.473. Above that, false alarms grow (Kasur: FAR 0.46 → 0.84).

These caps were chosen on the test cases themselves, so −13 dB is a candidate setting to confirm on further events, not a tuned optimum.

### 4.3 Both radar products against VIIRS
**Table 3.** Against UNOSAT VIIRS, 14–20 November 2022 (cloud-free cells).

| Case | Product | Product km² | VIIRS km² | CSI | POD | FAR |
|---|---|---|---|---|---|---|
| Sindh A | Our S1 | 61.44 | 111.27 | 0.504 | 0.520 | 0.057 |
| Sindh A | GFM | 62.82 | 108.56 | 0.551 | 0.561 | 0.030 |
| Sindh A | Flood everything | 137.31 | 111.27 | **0.810** | 1.000 | 0.190 |
| Sindh B | Our S1 | 15.07 | 104.17 | 0.143 | 0.143 | 0.012 |
| Sindh B | GFM | 19.81 | 102.66 | 0.192 | 0.192 | 0.003 |
| Sindh B | Flood everything | 157.79 | 104.17 | **0.660** | 1.000 | 0.340 |
| Sindh C | Our S1 | 28.83 | 120.71 | 0.237 | 0.237 | 0.007 |
| Sindh C | GFM | 32.79 | 117.81 | 0.277 | 0.277 | 0.003 |
| Sindh C | Flood everything | 160.11 | 120.71 | **0.754** | 1.000 | 0.246 |

- VIIRS marks 66–81% of each box as flooded; GFM 13–46%; our map 10–45%.
- The radar products almost never mark water VIIRS does not (FAR ≤ 0.06), but they find only 14–56% of the VIIRS extent.
- Both radar products are almost a subset of VIIRS, and of each other (Sindh Nov CSI between them 0.44–0.80).

---

## 5 Discussion

### 5.1 Two different things called "flood extent"
VIIRS flood products classify 375 m pixels as water fraction from reflectance and composite them over days, so a pixel partly covered by water or saturated ground counts as flood. Radar classifies 10–20 m pixels as open water at one instant. In mid-November 2022, much of the Sindh water was shallow, fragmented, in fields with standing crops or vegetation, or retreating. Radar misses water under vegetation (where double-bounce brightens it), wind-roughened water and sub-pixel water. VIIRS's coarse pixels and multi-day compositing inflate it.

Neither product is wrong. They measure different quantities, and the ratio between them here was 2–7×.

### 5.2 Consequences for model validation
A flood model scored against VIIRS rewards spreading water everywhere: "flood everything" scored 0.66–0.81. Scored against radar, it rewards confining water to the deepest areas. In the companion multi-model study (rain-only forcing, scored against the UNOSAT 29 November extent), every model scored close to the trivial guess. This analysis shows how strongly that verdict depends on the reference. We recommend that model validation in Pakistan report scores against both a radar and an optical reference, plus the trivial baselines.

### 5.3 A simple method is close to GFM where floods are large
Where the post-event histogram is bimodal (Sindh A and C in August; −19 dB thresholds), our map agrees with GFM at CSI 0.65–0.83 with almost no false alarms. It is therefore a usable, fully transparent fallback, which matters when GFM is delayed or unavailable for a date.

### 5.4 Limits
- Twelve cases, three with an optical reference.
- Boxes chosen by us; the Punjab boxes caught little flooding.
- A single polarisation (VV); no HAND or slope exclusion (flat cases only).
- The threshold cap was tested on the same cases.
- VIIRS is a single composite (14–20 November).

Adding VH, a HAND mask, Sentinel-2 cloud-free optical maps at 10 m and a statistically independent case set would strengthen the conclusions.

## 6 Conclusions
1. A plain Sentinel-1 change detection agrees with Copernicus GFM at CSI 0.65–0.83 where floods are large and the histogram bimodal. It is weaker (0.36–0.49) where the threshold falls back to its cap. Raising the cap from −15 to −13 dB improved four of five such cases.
2. Against the UNOSAT VIIRS extent of November 2022, both radar products found only 14–56% of the mapped flood, while a trivial "everything flooded" map scored best.
3. Radar and optical flood extents differ by factors of 2–7 in area in the same place and week. Validation conclusions should state which reference was used and report both where possible.

## Figures
- Fig. 1 `fig1_s1_vs_gfm.png`: CSI of our map against GFM per case (red = threshold clamped).
- Fig. 2 `fig2_vs_viirs.png`: CSI against VIIRS for our map, GFM and "flood everything".
- Maps: `map_sindh_A_aug22.png`, `map_sindh_A_nov22.png` and `map_sindh_B_nov22.png` (our map, GFM and VIIRS side by side; dark blue = permanent water).

## Data and code
- Code: `s1_flood_utils.py` (method; `/area/s1-flood` in SAILAB), `work/run_cases.py`, `work/clamp_test.py`, `make_figures.py`.
- Sentinel-1 RTC: Microsoft Planetary Computer, Copernicus data.
- GFM: Copernicus EMS.
- VIIRS extent: UNOSAT FL20221121PAK.
- JRC GSW.

## References
- Salamon, P. et al.: The new, systematic global flood monitoring product of the Copernicus Emergency Management Service, IGARSS, 2021.
- Martinis, S., Kersten, J. and Twele, A.: A fully automated TerraSAR-X based flood service, ISPRS J. Photogramm. Remote Sens., 104, 203–212, 2015.
- Twele, A., Cao, W., Plank, S. and Martinis, S.: Sentinel-1-based flood mapping: a fully automated processing chain, Int. J. Remote Sens., 37, 2990–3004, 2016.
- Otsu, N.: A threshold selection method from gray-level histograms, IEEE Trans. Syst. Man Cybern., 9, 62–66, 1979.
- Li, S. et al.: Automatic near real-time flood detection using Suomi-NPP/VIIRS data, Remote Sens. Environ., 2018 [verify year/volume].
- Pekel, J.-F. et al.: High-resolution mapping of global surface water and its long-term changes, Nature, 540, 418–422, 2016.
- Chini, M. et al.: A hierarchical split-based approach for parametric thresholding of SAR images: flood inundation as a test case, IEEE Trans. Geosci. Remote Sens., 55, 6975–6988, 2017.

*(Verify references before submission.)*
