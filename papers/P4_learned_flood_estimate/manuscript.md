# A learned emulator of a 2D flood solver for instant screening in Pakistan: does it beat terrain-index methods on unseen terrain?

**Short title:** A U-Net flood emulator vs HAND for instant screening
**Target journal:** Environmental Modelling & Software; alternative: Journal of Hydrology, Water Resources Research (technical note)
**Authors:** 
**Status:** Draft v1, 30 Nov 2026.
- **Results:** `surrogate/pilot2_report.json` (470 samples: 356 training and 114 held-out windows; the earlier 303-sample result is kept as `pilot2_report_303samples.json`). `results.json` and figures are produced by `make_figures.py`.

---

## Abstract

Instant flood screening tools usually rely on terrain indices such as Height Above Nearest Drainage (HAND), combined with a rating curve or depression filling. These are fast but ignore roughness, infiltration and the dynamics of a storm. We trained a small U-Net (844,449 parameters, 10 input channels) to emulate the maximum depth computed by a GPU 2D solver (LISFLOOD-FP ACC). Samples were 128 × 128 windows of 29 m SRTM terrain across Pakistan, drawn by Latin hypercube over location, rain intensity (8–120 mm h⁻¹), duration (1–6 h), Manning's n (0.02–0.15) and infiltration (0–20 mm h⁻¹).

The emulator was evaluated on 114 windows from whole 58 km blocks of terrain never seen in training. It was compared with SAILAB's terrain-based Instant estimate (a HAND channel flood plus depression ponding).

| Metric (mean) | U-Net | Instant |
|---|---|---|
| CSI (5 cm cut-off) | 0.461 | 0.334 |
| POD | 0.711 | 0.691 |
| FAR | 0.463 | 0.563 |
| Depth error where either is wet (median) | 0.074 m | 1.257 m |

- **CSI gain:** +0.127, 95% bootstrap interval +0.102 to +0.153. The U-Net was better on 85% of windows.
- **Where it gains:** almost entirely in windows with more flooding: +0.213 in the wetter half, against +0.042 in the drier half (median truth flooded share 6.6%).
- **Area bias:** both methods overstate flooded area. The U-Net's mean ratio is 1.44 (median 1.34), against 3.14 (1.85) for Instant.

Inference covers a 49 km² area in about 6 s, through tiled prediction with Hann blending. The emulator is useful as an optional "beta" layer, but it does not replace a physical run, and it carries no buildings or river inflow.

**Keywords:** flood emulator; surrogate model; U-Net; deep learning; HAND; LISFLOOD-FP; rapid flood mapping; Pakistan

---

## 1 Introduction
A full 2D simulation of a user-drawn area takes from about a minute to hours. Screening tools therefore offer an "instant" estimate first. The common choice is HAND (Rennó et al., 2008; Nobre et al., 2011): cells below a stage height relative to their nearest drainage are flooded, with the stage from a rating curve (Zheng et al., 2018). Depression filling covers ponding. Both methods ignore roughness, infiltration and storm timing, and they tend to overstate extent.

Deep-learning emulators of hydrodynamic models (e.g. Guo et al., 2021; Löwe et al., 2021; Bentivoglio et al., 2022) can learn the solver's response to terrain and forcing. But they are usually trained and tested on the same city or catchment. A screening tool must work anywhere in a country.

We ask whether an emulator trained on random windows across Pakistan beats the terrain-index method on terrain it has never seen, and by how much.

---

## 2 Data generation

### 2.1 Sampling design
A Latin hypercube over five variables (seed 2026), with one stratum of each variable per sample:

| Variable | Range | Scale |
|---|---|---|
| Location | rank among valid 128 × 128 windows of the national SRTM | uniform |
| Rain intensity | 8–120 mm h⁻¹ | log |
| Duration | 1–6 h | linear |
| Manning's n | 0.02–0.15 | log |
| Infiltration | 0–20 mm h⁻¹ | linear |

If a design window was unusable (NODATA, sea), the nearest usable window within about 45 km was taken. In an earlier pilot, 55% of design points had appeared as "failures". These turned out to be design points outside Pakistan's terrain, not solver failures; restricting the design to valid windows removed them.

### 2.2 Solver runs (truth)
- **Run setup:** LISFLOOD-FP 8.2 ACC on the GPU, 128 × 128 cells at 29 m (3.7 km × 3.7 km), triangular hyetograph, CFL 0.7, closed boundaries.
- **Physics left out:** no buildings and no river inflow.
- **Recorded per sample:** maximum depth, plus the inputs needed by the Instant method (filled DEM, HAND, flow accumulation) and the Instant estimate itself.
- **Speed:** 1–2 min per sample on a lightly loaded machine, about 20 min when the GPU is shared.

### 2.3 Split
Training and test are split by whole 58 km terrain blocks (a deterministic hash of the block index; one block in four held out). Held-out terrain is therefore never seen in training, not even as neighbouring windows. Final set: 470 samples, 356 training and 114 held out (an earlier round with 303 samples, 233/70, gave CSI 0.435 against 0.341).

---

## 3 Model

### 3.1 Inputs (10 channels per cell)
1. DEM minus window mean, ÷ 50 m (clipped ±3)
2. Filled DEM, same scaling
3. Slope (m/m, clipped to 2, ÷ 2)
4. HAND, ÷ 20 m (clipped to 0–20)
5. log(1 + flow accumulation) ÷ 10
6. log(1 + rain × duration) ÷ 6
7. log(rain) ÷ 5
8. duration ÷ 6
9. log(n ÷ 0.05) ÷ 1.5
10. infiltration ÷ 20

Channels 6–10 are constant over the window.

### 3.2 Architecture
- **Structure:** U-Net with three encoder levels (32, 64 and 128 filters), a 128-filter bottleneck and a symmetric decoder with skip connections.
- **Blocks:** each block is two 3 × 3 convolutions with GroupNorm(8) and GELU.
- **Output:** one 1 × 1 output channel, 844,449 parameters in total.
- **Target:** log(1 + depth ÷ 0.05 m), so shallow ponds and deep channels both matter.
- **Loss:** smooth-L1, weighted towards wet cells.

### 3.3 Training
AdamW (learning rate 2 × 10⁻³, weight decay 10⁻⁴), one-cycle schedule, batch size 8, 200 epochs, on the GPU.

### 3.4 Inference over an arbitrary area
The area is split into 128 × 128 tiles with stride 96. HAND and accumulation are recomputed per tile (as in training), and tile outputs are blended with a Hann window. Limits: at most 150 tiles and at least 128 × 128 cells. An area of 49 km² takes 6 s.

---

## 4 Evaluation
On each held-out window, wet = depth > 0.05 m. Metrics:
- CSI, POD and FAR;
- flooded-area ratio (predicted ÷ true);
- depth mean absolute error over cells wet in either the prediction or the truth.

The CSI gain was bootstrapped over windows (95% interval). As baseline we used SAILAB's Instant estimate: a HAND channel flood driven by rational-method discharge Q = 0.5 × i × A ÷ 3.6, combined with depression ponding (each depression filled from its outlet's accumulated effective rain up to its spill level), taking the larger depth of the two.

---

## 5 Results

### 5.1 Skill on unseen terrain
**Table 1.** Mean / median over 114 held-out windows.

| Metric | U-Net | Instant (HAND + ponding) |
|---|---|---|
| CSI | **0.461** / 0.450 | 0.334 / 0.349 |
| POD | **0.711** / 0.742 | 0.691 / 0.729 |
| FAR | **0.463** / 0.442 | 0.563 / 0.572 |
| Flooded-area ratio (1 = exact) | **1.44** / 1.34 | 3.14 / 1.85 |
| Depth MAE where either is wet (m) | **0.342** / 0.074 | 1.743 / 1.257 |

CSI gain +0.127 (95% CI +0.102 to +0.153); the U-Net is better on 85.1% of windows (Fig. 1). The mean depth error of the U-Net (0.342 m) is dominated by two mostly flooded windows (82% and 73% wet) with errors of about 14 m; without them it is about 0.10 m, and the 90th percentile is 0.18 m.

### 5.2 Where the gain comes from
- **By flood size:** split at the median truth flooded share (6.6%), the gain is +0.213 in the wetter half and +0.042 in the drier half (Fig. 2). In windows with little flooding, both methods mostly mark a few channel cells and score similarly. Where floods spread, the U-Net reproduces the effect of roughness and infiltration on extent, which the terrain index cannot.
- **Depth:** typical (median) depth error is 17 times smaller (0.074 against 1.257 m), because HAND rating-curve depths in steep channels are unconstrained (they reach many metres).

### 5.3 Area bias
Both methods overstate flooded area (Fig. 3). The U-Net's median ratio is 1.34, its mean 1.44. Instant's are 1.85 and 3.14.

### 5.4 Inputs and ranges sampled
Held-out windows cover rain intensities of 8.1–117.2 mm h⁻¹ and durations of 1.0–6.0 h.

---

## 6 Discussion
1. **Generalisation.** Holding out whole 58 km blocks is a strict spatial test. The gain survives it, so the network learned general terrain–forcing behaviour rather than memorising places.
2. **What the emulator cannot do:**
   - buildings, river or lake inflow, coastal boundaries;
   - areas larger than 150 tiles;
   - storms outside the trained ranges;
   - its truth is the solver, not observed floods. On real floods it inherits the solver's errors (see the companion multi-model study, where rain-only simulations showed no skill against an observed flood).
3. **Overstated extent.** Both instant methods overstate. This should be stated to users, as SAILAB does, and the extent treated as an upper estimate.
4. **Next steps:**
   - adding buildings as an input channel;
   - evaluating against observed flood maps (e.g. Copernicus GFM extents), not only against the solver.

## 7 Conclusions
On unseen Pakistani terrain, an 844,449-parameter U-Net emulating a GPU flood solver beat a HAND-plus-ponding screening estimate:
- CSI 0.461 against 0.334 (+0.127, 95% CI 0.102–0.153), better on 85% of windows;
- median depth error 0.07 m against 1.26 m;
- the gain concentrated in larger floods.

It runs in seconds and serves as an optional screening layer. It does not replace a physical run.

## Figures
- Fig. 1 `fig1_csi_scatter.png`: per-window CSI, U-Net against Instant (colour = log truth flooded share).
- Fig. 2 `fig2_gain_vs_storm.png`: CSI gain against storm total and against truth flooded share.
- Fig. 3 `fig3_area_ratio.png`: distribution of predicted ÷ true flooded area.
- To add: three example windows (terrain, truth, U-Net, Instant). The samples are in `surrogate/data2/*.npz`; predictions come from `unet_pilot2.pt`.

## Data and code
`surrogate/gen_data2.py` (design and solver runs), `surrogate/train_eval2.py` (training and evaluation), `surrogate_utils.py` (tiled inference), `papers/P4_learned_flood_estimate/make_figures.py`. Weights and samples are not in git (they can be regenerated).

## References
- Bentivoglio, R., Isufi, E., Jonkman, S. N. and Taormina, R.: Deep learning methods for flood mapping: a review of existing applications and future research directions, Hydrol. Earth Syst. Sci., 26, 4345–4378, 2022.
- Guo, Z., Leitão, J. P., Simões, N. E. and Moosavi, V.: Data-driven flood emulation: speeding up urban flood predictions by deep convolutional neural networks, J. Flood Risk Manag., 14, e12684, 2021.
- Löwe, R., Böhm, J., Jensen, D. G., Leandro, J. and Rasmussen, S. H.: U-FLOOD — topographic deep learning for predicting urban pluvial flood water depth, J. Hydrol., 603, 126898, 2021.
- Nobre, A. D. et al.: Height Above the Nearest Drainage — a hydrologically relevant new terrain model, J. Hydrol., 404, 13–29, 2011.
- Rennó, C. D. et al.: HAND, a new terrain descriptor using SRTM-DEM, Remote Sens. Environ., 112, 3469–3481, 2008.
- Ronneberger, O., Fischer, P. and Brox, T.: U-Net: convolutional networks for biomedical image segmentation, MICCAI, 2015.
- Zheng, X., Tarboton, D. G., Maidment, D. R., Liu, Y. Y. and Passalacqua, P.: River channel geometry and rating curve estimation using height above the nearest drainage, J. Am. Water Resour. Assoc., 54, 785–806, 2018.
- Bates, P. D., Horritt, M. S. and Fewtrell, T. J.: A simple inertial formulation of the shallow water equations, J. Hydrol., 387, 33–45, 2010.

*(Verify references before submission.)*
