"""LISFLOOD-FP helpers for releasing a lake outburst inside the model domain (point sources), extracted from SAILAB.

Key facts (measured on LISFLOOD-FP 8.2, CPU and CUDA builds):
  * A point source line in the .bci file is `P  x  y  QVAR  <bdy name>`, with x, y in the DEM's own map coordinates.
  * LISFLOOD-FP reads a point QVAR value PER METRE OF CELL WIDTH: divide the discharge by (number of release cells x
    cell size) or the delivered volume is cell-size times too large.
  * The local-inertial (ACC) solver creates water when a concentrated release sits on a steep glacier tongue (up to
    ~200x the released volume). Release at the first valley-floor reach below the steep section
    (lake_release_cells does this) and always check stored / released volume (flag above 1.25).
"""
import numpy as np


def lake_release_cells(dem, nodata, ri, ci, cellsize, breach_width_m=60.0, max_search_cells=4_000_000):
    """Where a lake outburst should enter the model, and over how many cells.

    A lake that does not exist in the DEM (SRTM shows the dry basin or the glacier/moraine dam) is a closed depression;
    water injected at the lake centre must first fill that basin, which piles it up at one cell. Instead: fill the DEM's
    depressions (morphological reconstruction, the standard priority-flood equivalent), find the depression that contains
    the point, and release at its spill cell (the lowest cell just outside the basin whose ground is at or below the
    spill level), i.e. where the breached lake actually leaves. The discharge is spread over a square block about one
    breach width across (default 60 m; LISFLOOD-FP point sources are single cells, so one block = several sources).
    Returns (list of (row, col), info dict)."""
    from skimage.morphology import reconstruction
    from scipy import ndimage
    z = np.where(dem == nodata, np.inf, dem).astype(np.float64)
    if z.size > max_search_cells:
        return [(ri, ci)], {"release": "lake point (domain too large for the spill search)"}
    big = float(np.nanmax(z[np.isfinite(z)])) + 1.0
    zz = np.where(np.isfinite(z), z, big)
    # outlets: the grid border AND every terrain cell touching a no-terrain cell (the drawn area's true edge, where the
    # model lets water leave); treating no-terrain as walls would seal the valley's real exit
    valid = np.isfinite(z)
    edge = np.zeros_like(valid); edge[0, :] = edge[-1, :] = edge[:, 0] = edge[:, -1] = True
    edge |= valid & ndimage.binary_dilation(~valid, structure=np.ones((3, 3), bool))
    seed = np.where(edge | ~valid, zz, big)
    seed[~valid] = zz[~valid]
    filled = reconstruction(seed, np.where(valid, zz, np.nanmin(zz)), method="erosion")
    filled[~valid] = big
    depth_fill = np.where(valid, filled - zz, 0.0)
    info = {"release": "lake point", "basin_fill_depth_m": round(float(depth_fill[ri, ci]), 2)}
    # a point placed on the dam or glacier above the lake: walk down the steepest descent to the first closed hollow
    path_r, path_c = ri, ci
    for _ in range(4000):
        if depth_fill[path_r, path_c] > 0.5:
            break
        best, br, bc = zz[path_r, path_c], path_r, path_c
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                rr, cc = path_r + dr, path_c + dc
                if (dr or dc) and 0 <= rr < z.shape[0] and 0 <= cc < z.shape[1] and valid[rr, cc] and zz[rr, cc] < best:
                    best, br, bc = zz[rr, cc], rr, cc
        if (br, bc) == (path_r, path_c):
            break
        path_r, path_c = br, bc
    if depth_fill[path_r, path_c] > 0.5:
        info["walked_down_m"] = round(float(np.hypot(path_r - ri, path_c - ci)) * cellsize)
        ri, ci = path_r, path_c
    r0, c0 = ri, ci
    if depth_fill[ri, ci] > 0.5:
        lab, _ = ndimage.label(depth_fill > 0.01)
        basin = lab == lab[ri, ci]
        spill = float(filled[ri, ci])
        ring = ndimage.binary_dilation(basin, structure=np.ones((3, 3), bool)) & ~basin & np.isfinite(z)
        cand = ring & (zz <= spill + 0.01)
        if cand.any():
            rr, cc = np.nonzero(cand)
            k = int(np.argmin(zz[rr, cc] + 1e-6 * np.hypot(rr - ri, cc - ci)))
            r0, c0 = int(rr[k]), int(cc[k])
            info = {"release": "spill point of the lake basin", "basin_fill_depth_m": round(float(depth_fill[ri, ci]), 2),
                    "spill_level_m": round(spill, 2), "basin_area_km2": round(float(basin.sum()) * cellsize ** 2 / 1e6, 3),
                    "distance_from_lake_point_m": round(float(np.hypot(r0 - ri, c0 - ci)) * cellsize)}
    # Walk on down the steepest-descent path until the ground flattens (mean slope over the next ~500 m below 15 %).
    # Measured on the Shishper case: released on the glacier tongue (30-200 % slopes), ACC created water (CPU and CUDA) and
    # DG2's timestep collapsed to 2e-4 s; released where the channel reaches the valley floor, ACC conserved volume exactly.
    # Skipping the steep reach costs only its travel time (minutes) and is reported.
    def _mean_slope_ahead(r, c, n=max(5, int(500 / cellsize))):
        z0, pr, pc, d = zz[r, c], r, c, 0.0
        for _ in range(n):
            best, br, bc = zz[pr, pc], pr, pc
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    rr, cc = pr + dr, pc + dc
                    if (dr or dc) and 0 <= rr < z.shape[0] and 0 <= cc < z.shape[1] and valid[rr, cc] and zz[rr, cc] < best:
                        best, br, bc = zz[rr, cc], rr, cc
            if (br, bc) == (pr, pc):
                break
            d += cellsize * (1.414 if br != pr and bc != pc else 1.0); pr, pc = br, bc
        return (z0 - zz[pr, pc]) / d if d > 0 else 0.0
    walked = 0.0; r1, c1 = r0, c0
    for _ in range(int(15000 / cellsize)):
        if _mean_slope_ahead(r1, c1) < 0.15:
            break
        best, br, bc = zz[r1, c1], r1, c1
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                rr, cc = r1 + dr, c1 + dc
                if (dr or dc) and 0 <= rr < z.shape[0] and 0 <= cc < z.shape[1] and valid[rr, cc] and zz[rr, cc] < best:
                    best, br, bc = zz[rr, cc], rr, cc
        if (br, bc) == (r1, c1):
            break
        walked += cellsize * (1.414 if br != r1 and bc != c1 else 1.0); r1, c1 = br, bc
    if walked > 0:
        info["moved_down_steep_reach_m"] = round(walked); info["release"] = info["release"] + ", moved to the valley floor"
        info["elevation_drop_m"] = round(float(zz[r0, c0] - zz[r1, c1]), 1)
        r0, c0 = r1, c1
    half = max(1, int(round(breach_width_m / cellsize))) // 2   # block of about breach_width_m across (odd number of cells)
    cells = [(r, c) for r in range(r0 - half, r0 + half + 1) for c in range(c0 - half, c0 + half + 1)
             if 0 <= r < dem.shape[0] and 0 <= c < dem.shape[1] and dem[r, c] != nodata]
    info["n_release_cells"] = len(cells); info["release_rc"] = [r0, c0]
    return cells or [(r0, c0)], info


def point_bci_lines(points_xy, bdy_name):
    """One .bci line per release cell; all share one hydrograph."""
    return [f"P   {x:.3f}   {y:.3f}   QVAR   {bdy_name}" for x, y in points_xy]


def cells_to_xy(cells, header):
    """(row, col) cells -> cell-centre map coordinates using an ARC/INFO ASCII header dict."""
    cs, nr = header["cellsize"], header["nrows"]
    return [(header["xllcorner"] + (c + 0.5) * cs, header["yllcorner"] + (nr - r - 0.5) * cs) for r, c in cells]


def bdy_block_series(name, times_hr, q_m3s, sim_hours, span_m):
    """Real time-varying discharge boundary from an arbitrary real series
    (same .bdy format/units as bdy_block: per-unit-width flux, value then
    time). A series that doesn't start at t=0 is extended back to 0 at its
    first value; after its last point the LAST value is held until the end
    of the simulation (stated assumption -- the source forecast simply
    doesn't say what happens next)."""
    times, q = list(times_hr), list(q_m3s)
    if times[0] > 0:
        times.insert(0, 0.0)
        q.insert(0, q[0])
    pts = [(qq / span_m, t) for t, qq in zip(times, q)]
    if sim_hours > times[-1]:
        pts.append((q[-1] / span_m, sim_hours))
    lines = ["# river discharge series generated by glof_kit", name, f"{len(pts)}   hours"]
    lines += [f"{v:.6f}   {t:.4f}" for v, t in pts]
    return "\n".join(lines) + "\n"


def write_bdy_multi(path, blocks):
    """Writes several real named hydrograph blocks (each from bdy_block())
    into ONE .bdy file -- the real format multiple simultaneous QVAR
    inflows need (see write_bdy_file's docstring)."""
    with open(path, "w") as f:
        f.write("".join(blocks))


def point_source_inputs(dem, header, nodata, lake_xy, hydrograph, bdy_name="glof1", sim_hours=None, breach_width_m=60.0):
    """Everything needed to add one lake outburst to a LISFLOOD-FP run.
    hydrograph: dict from glof_utils.outburst_hydrograph (times_hr, q_m3s).
    Returns (bci_lines, bdy_text, release_info)."""
    cs = header["cellsize"]; nr = header["nrows"]
    ci = int((lake_xy[0] - header["xllcorner"]) // cs); ri = int((header["yllcorner"] + nr * cs - lake_xy[1]) // cs)
    if dem[ri, ci] == nodata:
        raise ValueError("the lake point falls on a cell with no terrain")
    cells, info = lake_release_cells(dem, nodata, ri, ci, cs, breach_width_m)
    pts = cells_to_xy(cells, header)
    sim = sim_hours or (hydrograph["times_hr"][-1] + 2.0)
    bdy = bdy_block_series(bdy_name, hydrograph["times_hr"], hydrograph["q_m3s"], sim, span_m=cs * len(pts))
    return point_bci_lines(pts, bdy_name), bdy, info
