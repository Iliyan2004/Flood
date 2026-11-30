# Building footprints versus night-light asset proxies for flood loss estimation: a district-level test on the 2022 Sindh floods

**Short title:** Footprint-based flood loss in Sindh 2022
**Target journal:** Natural Hazards and Earth System Sciences (alternative: International Journal of Disaster Risk Reduction)
**Article type:** Research article
**Authors:** 
**Status:** Draft v1, 30 Nov 2026. All numbers are from `studies/loss_validation/` (scripts and JSON results listed in the Data availability section). Figures: `figures/`; reproduce with `python make_figures.py`.

---

## Abstract

Flood loss models used at national scale usually distribute asset value with proxies built from night-time lights and population (for example LitPop in CLIMADA). These proxies place most value in cities. In the 2022 Pakistan floods, however, most housing damage was to rural mud-brick (kutcha) houses that emit little light at night. We test whether individual building footprints rank flood damage better than a LitPop proxy, using the 2022 floods in Sindh province as a case.

Both models were driven by the same observed hazard. Its extent is the maximum flood extent mapped by the Copernicus Global Flood Monitoring (GFM) system from 105 Sentinel-1 scenes (25 August–15 September 2022), on a 100 m grid. Permanent water was removed, and 1,755 km² of radar-excluded cells were infilled, giving 15,986 km² flooded. Depths were estimated from terrain at the flood edges (FwDET v2 style; mean 0.34 m).

- **Footprint model:** SAILAB intersected 10.2 million Google Open Buildings footprints with this hazard. It valued them with the Joint Research Centre (JRC) Asia residential maximum damage (111 EUR m⁻², 2010) and the published Huizinga et al. (2017) Asia residential depth–damage curve.
- **Night-light model:** CLIMADA 6.2 used LitPop (150 arc-second resolution) with the same JRC Asia residential curve.
- **Reference:** the Sindh Provincial Disaster Management Authority (PDMA) district table: 2,087,131 houses damaged in 23 districts, 1,436,877 of them destroyed.

**Results:**
- **Footprint counts:** the number of footprints in water ranked districts with a Spearman correlation of 0.811 against damaged houses and 0.849 against destroyed houses.
- **Footprint loss:** SAILAB's monetary loss ranked them at 0.750 and 0.791.
- **CLIMADA:** loss ranked them at 0.663 and 0.725 when each LitPop point used the depth at its centre ("nearest"), and at 0.470 and 0.533 when it used the mean depth over its cell. The cell-mean Pearson correlation was −0.03.
- **Significance:** the footprint ranking was better than CLIMADA's in 90% of 10,000 bootstrap resamples of the districts. The 95% interval of the difference in Spearman correlation (−0.08 to +0.40) still includes zero, so with 23 districts the advantage is suggestive, not statistically established.
- **Totals:** both models underestimated total housing loss by a similar factor of 3–5: SAILAB about US$1.0 bn in 2022 dollars, CLIMADA US$0.58–0.84 bn, against about US$3.4 bn reported for Sindh. SAILAB's share of the reported dollars (≈30%) matched its share of reported damaged houses (26%). This points to the hazard layer, not the vulnerability or exposure model, as the main source of the shortfall.

The test also exposed and corrected an error in SAILAB's damage curves: its residential curve was 8–17% too low and its agriculture curve up to 2.2× too high relative to the published values. The correction changed this event's loss by +2.3%.

**Keywords:** flood loss; exposure; building footprints; LitPop; CLIMADA; Pakistan 2022 floods; depth–damage curves; validation

---

## 1 Introduction

### 1.1 The 2022 floods
Between June and September 2022, record monsoon rain flooded about a third of Pakistan. The Post-Disaster Needs Assessment (PDNA; Government of Pakistan et al., 2022) put total damage at US$14.9 bn and losses at US$15.2 bn. Housing was the largest damage category, about US$5.6 bn nationally. Sindh province, on the lower Indus floodplain, accounted for more than 60% of housing damage. Most damaged houses were kutcha (mud brick, thatch or wooden frame) in rural areas.

### 1.2 Exposure in national-scale loss models
Global and national loss models need three components: hazard (depth or extent), exposure (where assets are and what they are worth), and vulnerability (the damage fraction as a function of depth). Exposure is often the weakest link where cadastral or census asset data are missing.

LitPop (Eberenz et al., 2020), the default exposure layer in the open-source CLIMADA platform (Aznar-Siguan and Bresch, 2019), spreads national produced capital in proportion to the product of night-light intensity and population, each raised to a power (exponents (1,1) by default). Night lights are strongly tied to electrification and economic activity, so LitPop concentrates value in cities. In Sindh, Karachi alone holds most of the province's LitPop value; the provincial total is in `climada_result.json`, `total_exposed_value_sindh_usd`.

Open building-footprint datasets have become available at national scale: Google Open Buildings v3 (Sirko et al., 2021), Microsoft Global ML Building Footprints and OpenStreetMap. They record every structure, lit or unlit, rural or urban, and could serve as a direct exposure layer. Their value for loss estimation in data-poor flood plains has rarely been tested against reported damage.

### 1.3 This study
We compare two loss estimates for Sindh 2022 that use the same hazard and the same vulnerability curve and differ only in exposure. One is SAILAB's footprint-based model (SAILAB is a GPU flood modelling platform for Pakistan; this paper uses only its exposure and loss modules). The other is CLIMADA with LitPop. We evaluate both against district-level reported damage. We also report the vulnerability-curve correction that the comparison revealed, and examine why both totals fall short.

The questions:
1. Do footprints rank districts by housing damage better than LitPop?
2. How close are the totals, and what limits them?
3. How sensitive is the comparison to how LitPop points sample the hazard?

---

## 2 Study area and data

### 2.1 Sindh province
Sindh covers about 140,900 km² of the lower Indus basin, with a population of about 55.7 million (2023 census). Elevation falls from about 100 m in the north to sea level at the delta, a gradient of roughly 0.1 m km⁻¹. The 2022 flooding was caused mainly by intense local rain (August 2022 rainfall was about 726% of normal in Sindh; PMD, 2022), combined with drainage blocked by embankments and canals, and in parts by Indus overflow and hill torrents from the Kirthar range. The province has 30 districts (the 2022 administrative set); 23 have damage figures in the PDMA table.

### 2.2 Reference damage data
The reference is the Sindh PDMA district table "Flood 2022 in Sindh" (file `pdma_sindh_2022.pdf`; text extracted to `pdma.txt`). It reports, for each of 23 districts, the number of houses damaged (partially plus fully) and the number fully damaged, totalling 2,087,131 and 1,436,877. It reports counts, not money, so we test agreement in district ranking (Spearman) and linear agreement (Pearson) against counts. Totals are compared with the PDNA's monetary estimate of about US$3.4 bn for Sindh housing (60% of US$5.6 bn).

Known limits of the reference: damage was collected quickly by local surveyors, partial damage is classed inconsistently, and some damage came from rain-induced collapse with no standing water. The last point matters later (Section 5.3).

### 2.3 Hazard: observed extent and derived depth
- **Extent.** The Copernicus GFM product (Salamon et al., 2021) combines three independent Sentinel-1 flood algorithms into an ensemble flood extent at 20 m, together with a reference water mask and an exclusion mask (areas where radar cannot detect flooding: dense urban areas, sand, radar shadow and layover). We read all 105 GFM scenes covering Sindh between 25 August and 15 September 2022 from the open EODC STAC catalogue. We folded them into a maximum extent on a 100 m grid (UTM zone 42N) and removed normal water: GFM reference water plus JRC Global Surface Water (Pekel et al., 2016) permanent water, occurrence ≥ 50%. This leaves **14,232 km²** flooded.
- **Exclusion infill.** GFM's exclusion mask covers **50,765 km² (36%)** of Sindh. Excluded cells hide flooded settlements, which is exactly where buildings are. An excluded cell was marked flooded when at least 25% of the radar-visible cells in its 1 km neighbourhood were flooded, adding **1,755 km²**; it was given the neighbourhood's mean flooded depth. Final wet area: **15,986 km²** (Fig. 1).
- **Depth.** Depth was derived from the extent with a FwDET v2-style method (Cohen et al., 2019). In 2 km blocks, the water-surface elevation is the smoothed median elevation of flood-edge cells, averaged over 3 × 3 blocks; depth is that surface minus the terrain height. The mean depth was **0.34 m**. The simpler FwDET v1 rule (water surface = elevation of the nearest edge cell) gave a median depth of 0 m on this flat plain, because SRTM's 1–3 m vertical noise is larger than the real depth range, so we did not use it.

### 2.4 Exposure
- **SAILAB:** Google Open Buildings v3 footprints with confidence ≥ 0.7 (the threshold used throughout SAILAB): **10,222,256** buildings in Sindh. Each building's floor area is its footprint area (one storey; Section 5.4). Replacement value is 111 EUR m⁻² (JRC Asia residential maximum damage, 2010 prices; Huizinga et al., 2017, Table 3-21) for the structure, plus 50% for contents (the FEMA HAZUS residential content-to-structure ratio). Building depth is the depth at its centroid.
- **CLIMADA:** `LitPop_150arcsec_PAK` v3 from the CLIMADA data API (produced capital, exponents (1,1)), about 4.6 km per point. The LitPop points inside Sindh number `climada_result.json`, `litpop_points_sindh`. Two hazard sampling rules were used:
  - **"nearest":** the depth of the 100 m cell at the point;
  - **"cell mean":** the mean depth of all 100 m cells within the point's 4.6 km cell, including dry cells.

### 2.5 Vulnerability
Both models use the Huizinga et al. (2017) Asia residential depth–damage function, identical in both (in CLIMADA, `ImpfRiverFlood.from_jrc_region_sector('Asia','residential')`). Damage fractions:

| Depth (m) | 0 | 0.5 | 1 | 1.5 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|---|---|---|
| Damage fraction | 0 | 0.327 | 0.494 | 0.617 | 0.721 | 0.870 | 0.931 | 0.984 | 1.000 |

---

## 3 Methods

### 3.1 Loss calculation
For SAILAB, the loss of building *b* is
L_b = A_b × V × (1 + c) × f(d_b),
with footprint area A_b (m²), maximum damage V = 111 EUR m⁻², content ratio c = 0.5, and damage fraction f at centroid depth d_b. District losses are summed. EUR (2010) is converted to US$ (2010) at the annual average rate. The 2022 price-level figure applies a factor of about 1.3 (US CPI 2010→2022). This is an approximate adjustment, used only to compare with the PDNA total.

For CLIMADA, each LitPop point's exposed value is multiplied by f(d) with d from the chosen sampling rule. District values are summed by point-in-district assignment.

### 3.2 Agreement statistics
For the 23 districts we compute the Spearman rank correlation (does the model order districts correctly?) and the Pearson correlation (is it proportional?) between each model output and (a) houses damaged and (b) houses fully damaged.

Four outputs are tested:
1. SAILAB buildings in water (depth > 0);
2. SAILAB loss;
3. CLIMADA loss, nearest sampling;
4. CLIMADA loss, cell-mean sampling.

We include the simple building count because it is free of value assumptions. The uncertainty of the Spearman difference between SAILAB and CLIMADA (nearest) was estimated with 10,000 paired bootstrap resamples of districts (seed 1). Resamples with fewer than five distinct districts were dropped.

### 3.3 Totals
Model totals are compared with the PDNA Sindh housing estimate and with the PDMA house counts. SAILAB reports both buildings and money, so we compare its share of reported houses with its share of reported dollars. When the two shares match, the exposure and vulnerability are proportionate and the shortfall lies in the hazard.

---

## 4 Results

### 4.1 District ranking
Table 1 and Figs. 2–3 summarise agreement.

**Table 1.** Agreement with PDMA district damage (n = 23).

| Estimate | Spearman vs damaged | Spearman vs fully destroyed | Pearson vs damaged |
|---|---|---|---|
| SAILAB buildings in water | **0.811** | **0.849** | 0.672 |
| SAILAB loss | 0.750 | 0.791 | **0.699** |
| CLIMADA loss (nearest) | 0.663 | 0.725 | 0.521 |
| CLIMADA loss (cell mean) | 0.470 | 0.533 | −0.029 |

The footprint-based estimates rank districts best on every measure. Agreement is higher against fully destroyed houses than against all damaged houses for every estimate. That is consistent with destroyed houses being the clearest signal of deep, prolonged inundation, which the hazard layer can capture, while partial damage includes rain-only effects.

SAILAB's building count ranks districts slightly better than its money loss (0.811 vs 0.750). The value step (area × fixed rate) adds no information about kutcha versus pucca (brick and concrete) construction and slightly weights large footprints. With the bootstrap paired on districts, the Spearman advantage of SAILAB over CLIMADA (nearest) is:

| Comparison | Median difference | 95% interval | P(SAILAB better) |
|---|---|---|---|
| Buildings in water − CLIMADA nearest | +0.143 | −0.078 to +0.402 | 0.898 |
| SAILAB loss − CLIMADA nearest | +0.080 | −0.162 to +0.382 | 0.745 |

The advantage is consistent but not significant at 95% with 23 districts.

### 4.2 Sensitivity to hazard sampling in CLIMADA
Changing CLIMADA's sampling rule from nearest to cell mean lowers its Spearman correlation from 0.663 to 0.470 and its Pearson from 0.521 to −0.029. At 4.6 km per point, the cell mean mixes flooded and dry ground; in a district where water covers a minority of each cell, every point gets a small non-zero depth. The nearest rule depends on whether a single 100 m cell is wet. Neither represents where the houses actually are. A footprint model avoids the choice entirely, because each building samples its own cell.

### 4.3 Where the two exposure layers disagree
LitPop places most of Sindh's value in Karachi's districts (for example Central and East Karachi have exposed values of US$28.6 bn and US$47.1 bn in `climada_result.json`). The 2022 hazard barely touched these districts, and both models give them near-zero loss. The disagreement is in the rural interior.

For example, in Dadu (one of the worst-hit districts) LitPop holds US$0.58 bn of exposed value, and CLIMADA gives US$46.2 M (nearest) or US$38.2 M (cell mean). In Badin, CLIMADA gives US$2.7–3.9 M against SAILAB's US$10.1 M, with 111,249 houses reported damaged. Footprints record the dense spread of village houses that LitPop's light signal underweights. The full per-district table is in Appendix A.

### 4.4 Totals
**Table 2.** Sindh housing loss totals.

| | Buildings / houses | Loss |
|---|---|---|
| SAILAB | 547,207 buildings in water | US$0.77 bn (2010) ≈ US$1.0 bn (2022) |
| CLIMADA, nearest | — | US$0.58 bn |
| CLIMADA, cell mean | — | US$0.84 bn |
| Reported (PDMA, PDNA) | 2,087,131 damaged; 1,436,877 fully | ≈ US$3.4 bn |

Both models are 3–5× below the reported figure (Fig. 5). SAILAB counts 26% of the reported damaged houses as standing in water, and its loss is about 30% of the reported dollars. The near-equality of the two shares means the exposure value and the damage curve are not the main problem: the hazard layer misses most of the damaged houses.

### 4.5 Damage-curve correction
Preparing the comparison showed that SAILAB's residential and agriculture curves did not match the published Huizinga et al. (2017) Asia values (Fig. 4). They had been digitised approximately from the report's figures:
- residential damage was 8–17% too low at 0.5–3 m;
- agriculture was up to 2.2× too high at 0.5 m (0.30 vs 0.135).

Both were replaced with the published tabulated values, which are identical to CLIMADA's JRC functions. For this event the correction raised SAILAB's loss by **2.3%** (US$763.2 M → US$768.6 M, 2010).

---

## 5 Discussion

### 5.1 Why footprints rank better
Damage in 2022 Sindh was overwhelmingly to rural houses, so the right exposure layer is one that counts rural houses. LitPop's night-light factor undercounts these: unelectrified or poorly lit villages contribute little light, and the population factor alone is spread at the 1 km scale of its source grid. Footprints are discrete and complete (to the detection limit of the satellite model). They place value where houses are, and each house samples its own depth.

### 5.2 Limits of the ranking test
Twenty-three districts are few, and the PDMA counts have their own errors. Districts differ by an order of magnitude in both reported damage and exposure, so part of every correlation simply reflects district size. A within-district test (tehsil or union council level) would be stronger but requires damage data at that level, which we did not have. The bootstrap shows the advantage is likely but not certain.

### 5.3 Why both totals are low
Three hazard-side causes likely dominate:
1. **Exclusion masks.** GFM cannot see water in built-up areas, and our 25%-neighbourhood infill recovers only 1,755 of 50,765 excluded km². Many villages sit in excluded patches.
2. **Rain-only collapse.** Kutcha houses collapse from prolonged rain and saturation without measurable standing water. The PDMA counts these; no inundation-based hazard can.
3. **Shallow derived depth.** FwDET depths (mean 0.34 m) on a flat plain with noisy SRTM are probably too shallow in ponded basins, which lowers f(d).

A fourth, exposure-side cause is that Google Open Buildings misses some small thatched structures. Because SAILAB's money share matches its count share, the value assumptions (111 EUR m⁻², one storey, 50% contents) are not the main cause of the gap.

### 5.4 Construction type
Kutcha houses are more vulnerable than the generic JRC residential curve assumes (complete collapse at shallow depth is common) and cheaper per m². The two effects work in opposite directions on money loss. Pakistan-specific curves for kutcha and pucca houses (for example from the PDNA housing chapter or the Pakistan Housing Damage Survey) would improve both totals and ranking, provided the footprint data could be classified by construction type. This is an obvious next step.

### 5.5 Implications
For rapid national-scale loss estimates in rural, data-poor flood plains, an open footprint layer is a straightforward replacement for night-light exposure. It costs a one-off download (Google Open Buildings for Pakistan is about 23 million footprints). It ranked affected districts at least as well in this test, probably better. Totals remain limited by the hazard, which should be the priority for improvement.

---

## 6 Conclusions
1. With identical hazard and vulnerability, building footprints ranked 23 Sindh districts by 2022 housing damage with Spearman 0.81–0.85 (counts) and 0.75–0.79 (loss). LitPop gave 0.66–0.73 with nearest sampling and 0.47–0.53 with cell-mean sampling.
2. The footprint advantage was found in 90% of bootstrap resamples, but its 95% interval includes zero.
3. Both models underestimated total housing loss by 3–5×. SAILAB's matching shares of houses (26%) and dollars (≈30%) place the shortfall in the hazard layer.
4. Comparing against an independent framework exposed an error in SAILAB's damage curves (residential up to 17% low, agriculture up to 2.2× high), now corrected.

---

## Figures
- **Fig. 1** `figures/fig1_hazard_map.png`: observed flood depth over Sindh, 25 Aug–15 Sep 2022 (GFM extent, exclusion infill, FwDET-v2 depth; 100 m grid, shown at 500 m).
- **Fig. 2** `figures/fig2_district_scatter.png`: district buildings in water, SAILAB loss and CLIMADA (nearest) loss against PDMA houses damaged (log y-axis), with Spearman correlations.
- **Fig. 3** `figures/fig3_rank_agreement.png`: Spearman correlation of the four estimates against damaged and destroyed houses.
- **Fig. 4** `figures/fig4_damage_curves.png`: previous SAILAB curves against the published Huizinga et al. (2017) Asia residential and agriculture curves.
- **Fig. 5** `figures/fig5_totals.png`: Sindh housing loss totals: SAILAB (2022 US$), CLIMADA (nearest, cell mean) and reported (PDNA).

Suggested additional figure (not yet made): district map of reported damaged houses next to SAILAB buildings-in-water, as two choropleths. It needs a district boundary layer; the study used a rasterised district ID grid (`district_id.npy`), which can be polygonised.

## Tables
- Table 1 (above) and Table 2 (above).
- Appendix A: per-district table, `table_agreement.md` (23 rows: buildings, buildings in water, SAILAB loss, CLIMADA loss by both rules, PDMA damaged and fully damaged).

## Data and code availability
- Scripts: `studies/loss_validation/b1_hazard_v2_sailab.py`, `b1b_hazard_final_and_districts.py`, `b2_climada.py`.
- Results: `sailab_final.json`, `climada_result.json`, `hazard_final_depth_100m.tif`.
- Reference: `pdma_sindh_2022.pdf`.
- Figures: `papers/P2_loss_sindh/make_figures.py`.
- Software: CLIMADA 6.2 (with GDAL Python bindings pinned to 3.8.4; v6.2 could not read the API's v3 LitPop HDF5 directly, so it was read with pandas).
- Data licences:
  - Google Open Buildings: CC BY 4.0 / ODbL;
  - GFM: Copernicus open licence;
  - JRC GSW: CC BY 4.0;
  - LitPop: CC BY 4.0.

## Author contributions, competing interests, funding


## References
- Aznar-Siguan, G. and Bresch, D. N.: CLIMADA v1: a global weather and climate risk assessment platform, Geosci. Model Dev., 12, 3085–3097, 2019.
- Cohen, S. et al.: The Floodwater Depth Estimation Tool (FwDET v2.0) for improved remote sensing analysis of coastal flooding, Nat. Hazards Earth Syst. Sci., 19, 2053–2065, 2019.
- Eberenz, S., Stocker, D., Röösli, T. and Bresch, D. N.: Asset exposure data for global physical risk assessment, Earth Syst. Sci. Data, 12, 817–833, 2020.
- Government of Pakistan, ADB, EU, UNDP, World Bank: Pakistan Floods 2022 Post-Disaster Needs Assessment, 2022.
- Huizinga, J., de Moel, H. and Szewczyk, W.: Global flood depth-damage functions: methodology and the database with guidelines, JRC Technical Report EUR 28552 EN, 2017.
- Pekel, J.-F. et al.: High-resolution mapping of global surface water and its long-term changes, Nature, 540, 418–422, 2016.
- PMD (Pakistan Meteorological Department): Monthly climate summary, August 2022.
- Salamon, P. et al.: The new, systematic global flood monitoring product of the Copernicus Emergency Management Service, IGARSS 2021.
- Sirko, W. et al.: Continental-scale building detection from high resolution satellite imagery, arXiv:2107.12283, 2021.
- Sindh PDMA: Flood 2022 in Sindh, district damage summary, 2022.

*(Check every reference against the source before submission; titles and pages above are from memory, not verified.)*

## Appendix A. Per-district results

| District | Buildings | Buildings in water | SAILAB loss (US$ 2010) | CLIMADA nearest | CLIMADA cell mean | PDMA damaged | PDMA fully |
|---|---|---|---|---|---|---|---|
| Khairpur | 845,898 | 41,721 | 66,449,879 | 50,710,400 | 54,101,476 | 279,166 | 224,346 |
| Dadu | 394,002 | 84,771 | 106,582,925 | 46,170,417 | 38,213,180 | 168,009 | 133,295 |
| Naushahro Feroze | 513,360 | 33,440 | 54,718,228 | 28,357,242 | 36,728,884 | 148,798 | 105,110 |
| Qambar Shahdadkot | 361,044 | 86,961 | 115,638,788 | 33,926,277 | 32,154,258 | 147,610 | 118,132 |
| Larkana | 384,458 | 41,504 | 51,751,842 | 46,835,895 | 81,176,131 | 132,618 | 102,163 |
| Shaheed Benazir Abad | 519,723 | 30,940 | 56,675,146 | 12,724,829 | 21,761,953 | 114,379 | 72,791 |
| Jacobabad | 244,133 | 35,843 | 37,192,166 | 69,384,601 | 39,147,649 | 113,857 | 89,784 |
| Badin | 594,029 | 10,414 | 10,053,625 | 2,662,054 | 3,874,964 | 111,249 | 62,124 |
| Sanghar | 791,097 | 16,497 | 27,437,959 | 74,945,072 | 17,015,554 | 105,907 | 66,464 |
| Shikarpur | 295,037 | 37,222 | 46,654,872 | 87,012,869 | 48,011,699 | 91,259 | 72,212 |
| Mirpur Khas | 500,534 | 12,855 | 19,236,265 | 10,109,351 | 8,796,361 | 86,459 | 49,943 |
| Ghotki | 549,666 | 7,455 | 10,639,127 | 3,151,109 | 7,693,728 | 84,820 | 52,152 |
| Sukkur | 445,041 | 19,061 | 30,852,371 | 55,123,831 | 53,572,076 | 84,292 | 51,334 |
| Kashmore | 276,448 | 11,436 | 11,487,266 | 3,902,499 | 10,577,903 | 76,567 | 44,540 |
| Umer Kot | 453,454 | 3,616 | 5,399,929 | 1,388,885 | 1,545,309 | 68,608 | 31,797 |
| Jamshoro | 359,392 | 37,745 | 55,160,860 | 20,980,272 | 49,945,321 | 61,750 | 43,290 |
| Sujawal | 230,678 | 6,339 | 5,751,076 | 2,729,271 | 2,582,643 | 52,699 | 25,531 |
| Matiari | 231,419 | 7,609 | 13,519,597 | 5,993,974 | 22,975,368 | 46,705 | 26,662 |
| Tando Allahyar | 269,736 | 2,985 | 8,291,900 | 1,309,061 | 5,061,016 | 30,152 | 20,597 |
| Tando Muhammad Khan | 204,431 | 970 | 734,677 | 1,610,227 | 1,873,319 | 28,429 | 18,801 |
| Thatta | 397,992 | 9,711 | 12,531,519 | 623,138 | 2,251,024 | 24,768 | 11,684 |
| Hyderabad | 466,478 | 7,935 | 21,407,387 | 16,335,921 | 296,223,231 | 20,188 | 9,069 |
| Tharparkar | 889,361 | 177 | 430,233 | 16,533 | 307,203 | 8,842 | 5,056 |
