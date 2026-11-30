# Making a GPU flood solver dependable for national-scale use: defects found in LISFLOOD-FP 8.2 and a controlled four-model comparison on the 2022 Sindh floods

**Short title:** Dependable GPU flood modelling: defects, fixes and a four-model test
**Target journal:** Geoscientific Model Development (model evaluation paper); alternative: Environmental Modelling & Software
**Authors:** 
**Status:** Draft v1, 30 Nov 2026.
- **Sources:** `model_comparison/results_*.json` (multi-model study, 31 Oct 2026), `paper/data/scaling.json` (scaling benchmark) and controlled solver experiments run on the project machine (recorded in the project log).
- **Figures and tables:** `figures/` and `table_*.md`, produced by `python make_figures.py`.
- **Evidence:** every number marked † comes from a single controlled run, not a repeated sample.

---

## Abstract

GPU shallow-water solvers make flood simulation over hundreds of square kilometres possible in minutes. Their reliability outside the test cases they were published with is rarely documented, however. We report what was needed to make LISFLOOD-FP 8.2 (Shaw et al., 2021) dependable inside SAILAB, an operational flood screening platform for Pakistan. SAILAB runs arbitrary user-drawn areas on a 29 m national SRTM grid, on an NVIDIA GB10 (Blackwell, compute capability 12.1) under CUDA 13.

Six defects or hazards were found by controlled experiments:

1. **Missing constructor argument.** In the DG2, FV2 and FV1 CUDA drivers it caused the maximum-depth buffer to be allocated without padding, so any domain above roughly 300,000 cells crashed with an illegal memory access at t = 0. After the fix, a 4,000,000-cell DG2 run completed in 606.5 s.
2. **Coastal stage boundary (HVAR).** The CUDA kernel applied it only to already-wet edge cells, so it never wetted dry coastal land (0 wet cells). After a one-condition patch, the GPU matched the CPU build exactly: 41.4370 km², 4.00 m (Karachi coast, 24 h).
3. **Constant inflow (QFIX).** It has no CUDA implementation at all: exactly zero volume entered.
4. **Inflow on NODATA cells.** An inflow placed on NODATA cells blows up under CUDA (496 m depth after 4 h) but not on the CPU. This had been misdiagnosed as a CUDA flux bug.
5. **Default initial timestep.** The default of 5.0 s produces unphysical depths on steep terrain that grow with slope: 18, 247, 387 and 559 m at slopes of 15, 50, 100 and 200%, against about 0.5 m for every slope at 0.2 s.
6. **Solver choice on steep terrain.** The local-inertial ACC solver gives 140 m (37.5 m even at 0.2 s) where DG2 gives 4.65 m.

We describe the fixes and the automatic rules (solver selection, timestep tiers, CPU fallback, a water-balance check on every run) that now prevent them.

We then ran a controlled comparison against ANUGA, SFINCS and TELEMAC-2D: three 13 km areas on the edge of the 2022 Sindh flood, each about 50% flooded in the UNOSAT 29 November VIIRS map, identical terrain, 253.5 mm of rain in 48 h, Manning n 0.05 and no calibration. Mean critical success index (CSI) was 0.504 for SAILAB, 0.503 for ANUGA, 0.497 for TELEMAC-2D and 0.500 for SFINCS. The trivial "flood everything" guess scored 0.500. The models agree closely with each other (wet-mask overlap 0.90–0.94 between SAILAB, ANUGA and TELEMAC-2D), which supports the correctness of the fixed solver. None shows skill over the trivial guess, which we attribute to the forcing (rain only, no river overflow), not to the solvers. SAILAB was the fastest: 51–71 s on the GPU against 89–243 s for TELEMAC-2D, about 680 s for ANUGA and 397–767 s for SFINCS. Hardware and meshes differed, so this is not a like-for-like speed claim.

**Keywords:** LISFLOOD-FP; GPU; CUDA; shallow-water equations; model evaluation; boundary conditions; numerical stability; Pakistan floods

---

## 1 Introduction

LISFLOOD-FP 8.x provides a local-inertial ("ACC") solver and second-order discontinuous Galerkin (DG2) and finite-volume (FV1, FV2) shallow-water solvers, all ported to CUDA (Shaw et al., 2021; Sharifian et al., 2023). Published benchmarks show large GPU speed-ups on standard test cases. In an operational tool, the solver must instead handle any area a user draws:
- steep mountain catchments as well as flat plains;
- domains with NODATA holes (non-rectangular areas masked inside their bounding box);
- river, glacial-lake and coastal boundary conditions;
- domains far larger than the test cases.

Silent failures are the main risk. A run that finishes with exit code 0 and plausible-looking but wrong output is worse than a crash.

This paper documents, for the first time as far as we know, the defects found while putting LISFLOOD-FP 8.2 into such service. It describes the fixes and safeguards, and tests the fixed solver against three independent hydrodynamic models on a real event. Our aim is practical: tell other users of this widely used open code what to check before trusting a GPU run.

---

## 2 System and test environment

- **Hardware:** NVIDIA GB10 (DGX Spark), ARM64, unified memory (121 GB), 20 CPU cores, shared by about 30 users (load average 17–30 during most experiments).
- **Software:** LISFLOOD-FP 8.2 built from the official Zenodo source (10.5281/zenodo.13121102, MD5 verified) with CUDA 13.0.
- **Build fixes needed for this toolchain** (none affect the physics):
  - C++17 instead of C++14, because CUDA 13 requires it;
  - the `cbrt` macro gated to MSVC only, because it corrupted CUDA's own `cbrt` declarations;
  - `cudaDeviceProp.computeMode` and `.clockRate` replaced with `cudaDeviceGetAttribute`, because those fields were removed in CUDA 13;
  - `sync()` renamed in `cuda_utils.cuh` (a name collision with POSIX);
  - NetCDF disabled;
  - a NUMA stub (its only use is a diagnostic print).
- **Port check:** the new CPU build was bit-identical to the previous v5.9 binary on the Bahawalpur benchmark (104 km²; identical maximum depth and flooded-cell count). GPU against CPU: 2.816 vs 2.818 m maximum depth; 31,896 vs 31,924 flooded cells.
- **Terrain:** national SRTM (EPSG:32642, about 29 m), cropped to each drawn polygon with NODATA outside the shape.

---

## 3 Defects, diagnosis and fixes

### 3.1 DG2/FV2/FV1 CUDA crash on large domains (missing argument)
- **Symptom.** DG2 runs above about 300,000 cells crashed at the first timestep with `cudaErrorIllegalAddress`. Bisection on a real steep crop: 150 × 150 cells ran (45 s); 500 × 500 was still computing when stopped; 700 × 700 (490,000 cells) crashed. The CPU DG2 build ran the same input without error.
- **Diagnosis.** `compute-sanitizer` reported an invalid 8-byte global read in `update_max_field` (`cuda_max_field.cu:26`), just past an allocation of 3,920,000 bytes: exactly 490,000 doubles, the unpadded size. DG2 indexes this buffer with the padded pitch (x + 2). The `MaxField` constructor signature is `(resrootname, geometry, pitch, offset, grid_size, acceleration, precision = default)`. The DG2 driver passed six arguments, so `pars.output_precision` landed in the `acceleration` slot (true in a double-precision build). That selected the ACC (unpadded) allocation path. The original, correct call, passing `states.acceleration`, survives commented out in `cuda_acc_simulate.cu`. The same six-argument call is present in the FV2 and FV1 drivers.
- **Fix.** Pass `states.acceleration` in all three drivers. No numerics change.
- **Verification.** The 490,000-cell case ran the full 4 h (maximum depth 0.239 m)†. A 4,000,000-cell (3,600 km²) DG2 run completed in 606.5 s†. LISFLOOD-FP 8.3 (released 13 October 2026) contains an equivalent correction.

### 3.2 Coastal stage boundary never wets dry land under CUDA
- **Symptom.** Real HVAR runs gave 0.0 m depth and 0 wet cells on the GPU against 6.18 km² on the CPU, with exit code 0.
- **Cause.** In `cuda_acc_solver.cu`, the HVAR branch for each edge required `U.H[p0] > DepthThresh`, i.e. the edge cell had to be wet already. The CPU code (`boundary.cpp`) has no such condition.
- **Fix.** The condition is now also true when (stage − bed elevation) > DepthThresh, on all four edges.
- **Verification.** On a Karachi-coast SRTM crop (stage 0 → 4 m on the south edge, 24 h), GPU = CPU: 41.4370 km², 4.00 m. GPU 34 s against CPU 97 s†.

### 3.3 Constant river inflow (QFIX) not implemented under CUDA
The CUDA ACC boundary switch has no QFIX case, so a constant inflow delivers exactly 0 m³. SAILAB now writes a constant inflow as a two-point time-varying (QVAR) series with equal values, which both builds handle.

### 3.4 Inflow on NODATA cells and a misdiagnosis
- **Symptom.** On one real DEM, CUDA QVAR appeared to over-inject, with error scaling with the timestep. Stored volume at 1 h was 0.71 × 10⁶ m³ at dt₀ = 0.05 s, 1.05 × 10⁶ at 0.2 s and 7.8 × 10⁶ at 2.0 s, against 0.58 × 10⁶ m³ on the CPU†.
- **Diagnosis.** The inflow segment lay on columns 0–5, which were NODATA. CUDA resets NODATA water every step and treats the −9999 m bed as a deep pit. Depth jumped from 0.3 to 8.7 m at about 400 s and reached 496 m by 4 h. The CPU build tolerates this. With the inlet on valid terrain, CUDA and CPU agree: stored volume 1.9672 × 10⁵ / 1.5746 × 10⁶ m³ at 1 h / 4 h on both; full runs agree to the displayed digit (2.4701 km², 2.38 m; with a hydrograph, 2.8298 km², 2.57 m; with rain and free outlets, 6.6365 km², 2.62 m)†.
- **Safeguard.** SAILAB checks whether any inflow segment touches NODATA and, if so, runs that case on the CPU build.

### 3.5 Inflow width snapped to whole cells
On both builds an inflow segment is applied to whole cells. A requested 40 m channel on a 29 m grid covers 2 cells (58 m), so with flux computed per requested width it delivers 1.46× the requested discharge. Segments are now snapped to whole cells before the per-metre flux is computed. Delivered 2.160047 × 10⁶ m³ against 2.16 × 10⁶ analytic.

### 3.6 Boundary coordinates silently clamped to a zero-width segment
`.bci` coordinates must be absolute map coordinates (LISFLOOD-FP's `LoadBCs` reads `xllcorner`/`yllcorner` from the DEM header). Coordinates written relative to the domain origin were clamped to a single point, so every boundary line in every real-DEM run was silently a no-op. Synthetic test DEMs with origin 0 hid the problem. Fixed by adding the header origin.

### 3.7 Default timestep on steep terrain
On a 300 × 300 synthetic domain (40 mm h⁻¹ for 2 h), ACC on CUDA with the default dt₀ = 5.0 s gave maximum depths that rose with slope alone: 18, 247, 387 and 559 m at 15, 50, 100 and 200% (Fig. 5)†. Steeper terrain should drain faster, not pond deeper. At dt₀ ≤ 0.2 s every slope converged to about 0.5 m and 0.25 km². The reported mass-balance error shrank as the blow-up worsened, so it is not a usable indicator.

On a real crop of a Karakoram basin (92.5% mean slope; 2,768–5,948 m elevation), the fix lowered maximum depth from 75.14 to 13.33 m, at 3.6× the wall time (8.2 → 29.8 s).

SAILAB now uses dt₀ = 0.2 s when mean slope exceeds 10%, and for runs with boundary inflow. Pure coastal stage runs use 5.0 s: tested at 0.2, 2.0 and 5.0 s, they gave the same volume (31.41 × 10⁶ m³) and maximum depth (7.83–7.86 m) at 537 s, 42 s and 31 s.

At the extreme of a whole 6.6 M-cell basin (851.8% maximum slope), even the graduated fix left an implausible 255 m. We report that as a residual limitation (Section 3.8).

### 3.8 ACC is the wrong solver for steep terrain
On a 400 × 400 crop of the same basin with the same storm, DG2 gave 4.65 m, ACC 140.43 m at dt₀ 5.0 s and ACC 37.54 m even at 0.2 s (Fig. 6)†. A coarsened full-basin DG2 run (116 m, 412,224 cells) gave 0.83 m in 553.6 s. This confirms that the 255 m was an ACC instability, not hydrology.

SAILAB chooses DG2 when mean slope exceeds 10% and the domain is at most 4 M cells (the largest size tested after the fix in Section 3.1). DG2 costs far more: 450.8 s for a 136 km² crop, extrapolating to about 5 h for the full basin, roughly 60× ACC. GPU utilisation during DG2 was 90–96% at 2,483 MHz, so the slowness is real computation, not under-use of the GPU.

A single-precision DG2 build was 2.73× faster (165.0 vs 450.8 s) but changed maximum depth by 44% (2.59 vs 4.65 m). At 2,000–5,500 m elevation, float32 loses the centimetre-scale depth in the subtraction of surface minus bed elevation. It was not adopted.

### 3.9 Mass conservation on CPU and GPU
Closed-boundary, rain-only synthetic domains of 300 m, 2 km and 6 km conserve water on both builds. Stored volume divided by analytic rain volume was 1.000 on the CPU and 0.997–0.998 on the GPU; reported rain divided by analytic was 1.000. A real-terrain case (the 2022 Sindh area) showed the CPU storing 4.9% more water than its own rain column (14.59 × 10⁶ vs 13.91 × 10⁶ m³, confirmed by summing the depth raster), concentrated in a few sink cells. It remains unexplained. Wet area agreed between builds (55,483 of about 55,500 cells), so comparisons should use wet area, not maximum depth.

Separately, the `res.mass` rainfall column on the CPU path is in m³, not the 10³ m³ the manual states. An earlier ×1000 correction had inflated reported cumulative rainfall 1000-fold on every CPU run. The analytic value was 14.3 × 10⁶ m³; the corrected CPU value is 13.9 × 10⁶.

### 3.10 Other CUDA-path reporting gaps
Under CUDA, `res.maxHaz` is never written, and the rainfall and inflow columns of `res.mass` read 0.0. SAILAB recomputes peak hazard from the per-timestep depth and velocity rasters (de-staggering the Arakawa-C velocity faces), and computes delivered rain and inflow volumes analytically from the hyetograph and hydrograph it wrote.

### 3.11 Safeguards now in force
Each run records:
- the chosen solver and the reason;
- dt₀;
- whether it fell back to the CPU, and why;
- a water-balance ratio (peak stored volume ÷ total input); above 1.25 the run is flagged red.

An automatic quality check also flags non-finite results, depths above 100 m (above 40 m from rain alone), more than 95% of the domain flooded, and solver warnings in the log.

Table 3 lists each defect with its trigger, symptom, fix and status.

**Table 3.** Defects and safeguards.

| # | Defect | Trigger | Silent? | Fix / safeguard | Status |
|---|---|---|---|---|---|
| 1 | MaxField missing argument (DG2/FV2/FV1 CUDA) | > ~300k cells | No (crash) | Pass `states.acceleration` | Fixed; also in 8.3 |
| 2 | HVAR wet-cell gate (CUDA) | Coastal stage on dry edge | Yes | Gate also on stage − bed | Patched kernel |
| 3 | No QFIX in CUDA | Constant inflow | Yes | Write as flat QVAR | Workaround |
| 4 | Inflow on NODATA (CUDA) | Irregular AOI edge | Yes (blow-up) | NODATA check → CPU | Safeguard |
| 5 | Inflow width not cell-snapped | Any inflow | Yes (+46%) | Snap to cells | Fixed |
| 6 | Relative .bci coordinates | Any real DEM boundary | Yes (no-op) | Absolute coordinates | Fixed |
| 7 | dt₀ 5 s on steep terrain | Mean slope > 10% | Yes | dt₀ 0.2 s tier | Fixed |
| 8 | ACC on steep terrain | Mountains | Yes | DG2 when slope > 10% | Rule |
| 9 | res.mass rain units (CPU) | All CPU runs | Yes (×1000) | Remove factor | Fixed |
| 10 | No maxHaz / mass columns (CUDA) | All GPU runs | Yes | Recompute | Workaround |

---

## 4 Controlled four-model comparison

### 4.1 Design
- **Areas.** Three 13 km × 13 km areas on the margin of the 2022 Sindh flood (A: Manchar edge; B: north of Dadu; C: Shikarpur), chosen so that about half of each was flooded in the reference: observed fractions 0.486, 0.505 and 0.509. An earlier test used an area that was 98% flooded, where the trivial guess is nearly perfect, so it carries no evidence of skill and is withdrawn.
- **Reference.** UNOSAT VIIRS flood extent of 29 November 2022 (FL20221121PAK).
- **Forcing.** ERA5 48 h rainfall of 253.5 mm as a triangular hyetograph (peak = twice the average, so the full total is delivered). Closed boundaries, n = 0.05, no infiltration and no calibration.
- **Terrain.** The same SRTM for all models: SAILAB on the 29 m raster; TELEMAC-2D and ANUGA on 90 m meshes; SFINCS on 29 m.
- **Scoring.** CSI, POD, FAR and F1 at a 5 cm wet cut-off (also 10–50 cm), plus two baselines: "flood everything" and "lowest terrain", where the lowest cells are flooded up to the true observed fraction (an oracle).

### 4.2 Results
**Table 4.** Mean over the three areas.

| Model | CSI | POD | FAR | Wet/observed ratio | Mean run time (s) | Hardware |
|---|---|---|---|---|---|---|
| Flood everything | 0.500 | 1.00 | 0.50 | 2.00 | – | – |
| Lowest terrain (oracle fraction) | 0.415 | 0.58 | 0.42 | 1.00 | – | – |
| SAILAB (LISFLOOD-FP ACC) | **0.504** | 0.89 | 0.46 | 1.65 | 58 | GPU, 29 m |
| ANUGA | 0.503 | 0.86 | 0.45 | 1.57 | 477 | CPU, 90 m mesh |
| SFINCS | 0.500 | 1.00 | 0.50 | 2.00 | 528 | CPU 20 threads, 29 m |
| TELEMAC-2D | 0.497 | 0.84 | 0.45 | 1.53 | 141 | CPU 1 core, 90 m mesh |

Per-area contingency tables (hits, misses, false alarms, correct negatives) are in `table_scores.md`; Fig. 1 shows CSI by area.

- Every model scores within 0.007 CSI of the trivial guess.
- SFINCS wetted every cell in all three areas and is identical to "flood everything". With no infiltration on this flat terrain, every cell exceeded 5 cm.
- CSI falls for every model as the cut-off rises (Fig. 2): 0.50 → 0.13–0.16 at 50 cm. The models' deep-water areas do not match the observed extent better than their shallow areas.
- Pairwise wet-mask overlap (Fig. 3): SAILAB–ANUGA 0.94, SAILAB–TELEMAC 0.90, ANUGA–TELEMAC 0.90; with SFINCS 0.76–0.82.

### 4.3 Interpretation
Close agreement between three independently written solvers (finite-volume ANUGA, finite-element TELEMAC-2D, and LISFLOOD-FP after the fixes above) shows that SAILAB's solver computes the same rain-driven flow as established codes. It does not show that any of them reproduce the observed flood. The 2022 Sindh flood on the Indus right bank was driven largely by river overflow, Manchar Lake spilling and hill-torrent inflow over weeks. Forty-eight hours of rain on a closed domain cannot create that pattern, so every model spreads water over roughly 1.5–2× the observed area. The models agree because they solve the same equations on the same terrain with the same forcing.

### 4.4 Run time and end-to-end use
SAILAB's solver took 51–71 s per area. From drawing the polygon to the full result, including 6,000–10,400 buildings, roads, risk, loss and a 3D scene, it took 81–187 s (areas A, B, C: 187 s with 81 s solver; 81/52 s; 87/53 s). Preparing the other models required converters of 59 (ANUGA), 69 (SFINCS) and 114 (TELEMAC-2D) lines.

GPU scaling (Fig. 4; `table_scaling.md`) on rain-only domains up to 4.38 M cells:

| Cells | GPU solver time | CPU solver time |
|---|---|---|
| 47,306 | 4.6 s | 7.5 s |
| 187,920 | 7.4 s | 28.5 s |
| 690,557 | 16.0 s | 110.6 s |
| 1,596,426 | 40.6 s | – |
| 2,755,584 | 66.8 s | – |
| 4,382,722 | 98.5 s | – |

Below about 12,000 cells the GPU gives no advantage (2.7 vs 2.8 s).

Two cautions on speed:
- **CPU threading.** Forcing OpenMP threads on the CPU build made it slower: 1 thread about 60 s; 2 threads 6 min 1 s; 20 threads 6 min 48 s. A critical section inside the parallel loop causes this, so the CPU build is pinned to one thread.
- **LISFLOOD-FP 8.3.** It reproduced 8.2 on Bahawalpur ACC and 400 × 400 DG2 but showed no speed-up on 490,000 cells (1,137 vs 913 s, confounded by machine load), so it was not adopted.

---

## 5 Discussion
1. **Silent failures dominate.** Eight of the ten defects produced exit code 0 and plausible files. Our practical recommendations:
   - always check a water balance;
   - test boundary conditions on real (non-zero-origin) DEMs, not synthetic ones;
   - test domains with NODATA holes;
   - do not trust the reported mass error as a stability indicator.
2. **GPU and CPU paths are different codes.** Boundary handling, output and NODATA treatment differ, so a CPU validation does not carry over to CUDA.
3. **Model agreement is necessary but not sufficient.** Inter-model agreement verified the fixed solver. It does not validate the forcing. A fair skill test of the 2022 event needs river and lake inflows (GloFAS discharge at the Indus and Manchar boundaries), which we leave to future work.
4. **Limits.** Most solver experiments are single runs on a shared machine. Timings carry load noise (load averages 17–30). The comparison covers one event and three areas.

## 6 Conclusions
Ten defects, workarounds and hazards were documented in LISFLOOD-FP 8.2 as used operationally on a modern GPU; most were silent. After the fixes, the solver agrees with ANUGA and TELEMAC-2D to 0.90–0.94 wet-mask overlap, and it is the fastest of the four in this setting. With rain-only forcing, none of the four models beats a trivial guess on the 2022 Sindh margins. Skill tests of flood models need forcing that matches the flood's real drivers.

## Figures
- Fig. 1 `fig1_csi_by_area.png`: CSI per area and model, with the two baselines.
- Fig. 2 `fig2_csi_cutoff.png`: mean CSI against wet cut-off depth.
- Fig. 3 `fig3_model_overlap.png`: pairwise wet-mask overlap.
- Fig. 4 `fig4_scaling.png`: GPU against CPU solver time by grid size.
- Fig. 5 `fig5_timestep_bisection.png`: maximum depth against slope for dt₀ 5.0 s and ≤ 0.2 s.
- Fig. 6 `fig6_dg2_vs_acc_steep.png`: DG2 against ACC on a steep Karakoram crop.
- To add from the comparison report (`SAILAB_Model_Comparison_Report.pdf`, figures already rendered): the per-area maps of observed and modelled extent for the four models.

## Code and data availability
- LISFLOOD-FP 8.2: Zenodo 10.5281/zenodo.13121102 (GPLv3).
- Patched kernel source: `solvers/lisflood_patches/cuda_acc_solver.cu`. Driver fix: one argument in three files (Section 3.1).
- Comparison scripts: `model_comparison/run_anuga.py`, `run_sfincs.py`, `run_telemac.py`, `score_all.py`.
- Results: `results_all.json`, `results_extra.json`, `results_e2e_sailab.json`.
- Reference extent: UNOSAT FL20221121PAK.

## References
- Shaw, J. et al.: LISFLOOD-FP 8.0: the new discontinuous Galerkin shallow-water solver for multi-core CPUs and GPUs, Geosci. Model Dev., 14, 3577–3602, 2021.
- Bates, P. D., Horritt, M. S. and Fewtrell, T. J.: A simple inertial formulation of the shallow water equations for efficient two-dimensional flood inundation modelling, J. Hydrol., 387, 33–45, 2010.
- Roberts, S. et al.: ANUGA user manual, Geoscience Australia.
- Leijnse, T. et al.: Modeling compound flooding in coastal systems using a computationally efficient reduced-physics solver (SFINCS), Coastal Eng., 163, 103796, 2021.
- Hervouet, J.-M.: Hydrodynamics of Free Surface Flows: Modelling with the Finite Element Method, Wiley, 2007.
- UNOSAT: Flood extent, Pakistan, FL20221121PAK, 2022.
- Rehman, U. and Teferle, F. N.: LISFLOOD-FP 8.3, Zenodo 10.5281/zenodo.13121119, 2026.

*(Verify all references before submission.)*

## Appendix A. Per-area contingency scores

| Area | Model | CSI | POD | FAR | F1 | Hits | Misses | False alarms | Correct neg. | Wet/observed ratio | Run time (s) | Max depth (m) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A_manchar_edge | SAILAB (LISFLOOD-FP ACC) | 0.504 | 0.901 | 0.467 | 0.670 | 81,243 | 8,888 | 71,223 | 24,187 | 1.69 | 71.3 | 4.53 |
| A_manchar_edge | ANUGA | 0.495 | 0.855 | 0.460 | 0.662 | 77,093 | 13,038 | 65,732 | 29,678 | 1.58 |  | 4.34 |
| A_manchar_edge | TELEMAC-2D | 0.490 | 0.834 | 0.457 | 0.658 | 75,138 | 14,993 | 63,145 | 32,265 | 1.53 |  | 4.1 |
| A_manchar_edge | SFINCS | 0.486 | 1.000 | 0.514 | 0.654 | 90,131 | 0 | 95,410 | 0 | 2.06 |  | 4.41 |
| A_manchar_edge | Flood everything | 0.486 | 1.000 | 0.514 | 0.654 | 90,131 | 0 | 95,410 | 0 | 2.06 |  |  |
| A_manchar_edge | Lowest terrain (oracle fraction) | 0.392 | 0.564 | 0.439 | 0.563 | 50,853 | 39,278 | 39,743 | 55,667 | 1.00 |  |  |
| B_north_dadu | SAILAB (LISFLOOD-FP ACC) | 0.528 | 0.876 | 0.429 | 0.691 | 81,539 | 11,536 | 61,247 | 29,857 | 1.53 | 51.1 | 1.94 |
| B_north_dadu | ANUGA | 0.535 | 0.863 | 0.415 | 0.697 | 80,287 | 12,788 | 57,017 | 34,087 | 1.48 |  | 1.91 |
| B_north_dadu | TELEMAC-2D | 0.531 | 0.845 | 0.412 | 0.694 | 78,675 | 14,400 | 55,093 | 36,011 | 1.44 |  | 2.71 |
| B_north_dadu | SFINCS | 0.505 | 1.000 | 0.495 | 0.671 | 93,075 | 0 | 91,104 | 0 | 1.98 |  | 1.96 |
| B_north_dadu | Flood everything | 0.505 | 1.000 | 0.495 | 0.671 | 93,075 | 0 | 91,104 | 0 | 1.98 |  |  |
| B_north_dadu | Lowest terrain (oracle fraction) | 0.507 | 0.674 | 0.328 | 0.673 | 62,727 | 30,348 | 30,643 | 60,461 | 1.00 |  |  |
| C_shikarpur | SAILAB (LISFLOOD-FP ACC) | 0.481 | 0.884 | 0.486 | 0.650 | 83,141 | 10,875 | 78,711 | 11,914 | 1.72 | 52.0 | 2.06 |
| C_shikarpur | ANUGA | 0.478 | 0.863 | 0.482 | 0.647 | 81,098 | 12,918 | 75,484 | 15,141 | 1.67 |  | 2.09 |
| C_shikarpur | TELEMAC-2D | 0.469 | 0.834 | 0.482 | 0.639 | 78,385 | 15,631 | 72,946 | 17,679 | 1.61 |  | 1.81 |
| C_shikarpur | SFINCS | 0.509 | 1.000 | 0.491 | 0.675 | 94,016 | 0 | 90,625 | 0 | 1.96 |  | 2.08 |
| C_shikarpur | Flood everything | 0.509 | 1.000 | 0.491 | 0.675 | 94,016 | 0 | 90,625 | 0 | 1.96 |  |  |
| C_shikarpur | Lowest terrain (oracle fraction) | 0.347 | 0.516 | 0.487 | 0.515 | 48,527 | 45,489 | 46,026 | 44,599 | 1.01 |  |  |

## Appendix B. Scaling benchmark runs

| Domain (km) | Cells | Device | Solver s | Total s | Peak RSS MB | Load at start |
|---|---|---|---|---|---|---|
| 3 | 11,990 | cpu | 2.8 | 3.6 | 133.0 | 29.6 |
| 3 | 11,990 | gpu | 2.7 | 3.7 | 155.0 | 30.2 |
| 6 | 47,306 | cpu | 7.5 | 8.4 | 138.0 | 29.4 |
| 6 | 47,306 | gpu | 4.6 | 5.4 | 166.0 | 29.8 |
| 12 | 187,920 | cpu | 28.5 | 29.7 | 176.0 | 28.9 |
| 12 | 187,920 | gpu | 7.4 | 8.6 | 211.0 | 29.5 |
| 23 | 690,557 | cpu | 110.6 | 112.2 | 259.0 | 28.5 |
| 23 | 690,557 | gpu | 16.0 | 17.7 | 351.0 | 27.8 |
| 35 | 1,596,426 | gpu | 40.6 | 44.0 | 614.0 | 29.1 |
| 46 | 2,755,584 | gpu | 66.8 | 70.8 | 951.0 | 31.7 |
| 58 | 4,382,722 | gpu | 98.5 | 103.2 | 1423.0 | 29.0 |
