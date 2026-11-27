# SAILAB vs CLIMADA loss estimation: 2022 Sindh floods (validation, 27 Nov 2026)

## Setup (identical hazard for both)
- Observed extent: Copernicus GFM (Sentinel-1 ensemble) maximum flood extent, 25 Aug - 15 Sep 2022, 105 scenes, on a 100 m UTM-42N grid over Sindh; normal water removed (GFM reference water + JRC GSW permanent water). 14,232 km2 flooded.
- GFM excludes 50,765 km2 of Sindh (36 %; settlements, sand, radar shadow). Excluded cells whose 1 km neighbourhood is >= 25 % flooded (among radar-visible cells) were infilled (1,755 km2) with the neighbourhood's mean flooded depth. Final wet area 15,986 km2.
- Depth: FwDET v2-style (water surface = smoothed median of flood-edge elevations in 2 km blocks, 3x3 block mean), mean 0.34 m. FwDET v1 (nearest edge cell) gave median 0 m on the flat plain because SRTM noise dominates; not used.
- SAILAB: 10.2 M Google Open Buildings footprints in Sindh x 111 EUR/m2 (JRC Asia residential, 2010) x 1.5 (content) x Huizinga Asia residential curve, 1 storey.
- CLIMADA 6.2 standard: LitPop_150arcsec_PAK v3 (CLIMADA data API; produced capital, exponents (1,1)) x ImpfRiverFlood.from_jrc_region_sector('Asia','residential'). Depth per LitPop point = mean of the 100 m cells in its 4.6 km cell ("cell mean"), or the centre cell ("nearest").
- Truth: Sindh PDMA "Flood 2022 in Sindh" district table (23 districts; 2,087,131 houses damaged, 1,436,877 fully); PDNA (2022): national housing damage US$5.6 bn, Sindh > 60 % of housing losses (~US$3.4 bn).

## Results
| | Spearman vs damaged houses | vs fully destroyed | Pearson | Sindh total |
|---|---|---|---|---|
| SAILAB buildings in water | **0.811** | **0.849** | 0.672 | 547,207 buildings (26 % of reported houses) |
| SAILAB loss | 0.750 | 0.791 | **0.699** | US$0.77 bn (2010) ~ US$1.0 bn (2022) |
| CLIMADA loss, nearest | 0.663 | 0.725 | 0.521 | US$0.58 bn |
| CLIMADA loss, cell mean | 0.470 | 0.533 | -0.029 | US$0.84 bn |

- Spatial pattern: SAILAB is clearly better. LitPop concentrates asset value in cities (Karachi, Hyderabad); the 2022 damage was mostly rural kutcha housing, which building footprints capture and night lights do not.
- Totals: both are 3-5x below the reported damage, by about the same factor; SAILAB's share of dollars (~30 %) matches its share of houses (26 %). The shortfall is the shared hazard (GFM exclusions, shallow derived depths, houses that collapsed from rain alone without inundation), not the loss model.

## Fixes made as a result
- SAILAB's residential and agriculture depth-damage curves were not the published Huizinga (2017) Asia curves (residential 8-17 % too low; agriculture up to 2.2x too high). Replaced with the published values (identical to CLIMADA's JRC functions). Effect on this event: SAILAB loss +2.3 %.

## Files
build_hazard_and_sailab.py (part A, superseded depth), b1_hazard_v2_sailab.py, b1b_hazard_final_and_districts.py, b2_climada.py;
sailab_final.json, climada_result.json, hazard_final_depth_100m.tif, pdma_sindh_2022.pdf.
