"""Quick solve for SAILAB Instant on small areas.

The terrain-index estimate (hand_utils.py) only floods land beside drainage lines and inside closed depressions, so it
misses the shallow ponding that rain makes on small or flat ground. For areas small enough, Instant therefore runs the
same LISFLOOD-FP solver as Physics, in a stripped-down mode: rain on every cell with the Physics default storm shape,
friction 0.05, no infiltration, open edges, and none of the extras (no buildings, roads, land-cover lookups, report,
3D scene or per-step files). On the GPU this takes a few seconds for a few square kilometres.

Results are cached on disk by area + rain + duration, so moving the slider back to a value already tried is instant.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
FLOOD_MODEL = os.path.join(HERE, "flood_model.py")
CACHE_DIR = os.path.join(HERE, "instant_quick_cache")
QUICK_MAX_CELLS = int(os.environ.get("SAILAB_QUICK_MAX_CELLS", "160000"))   # ~135 km2 at 29 m; measured below this the solve stays seconds
QUICK_TIMEOUT_S = 150
DEFAULT_FRICTION = 0.05
_LOCK = threading.Lock()    # one quick solve at a time: they are short and share the GPU with Physics runs

os.makedirs(CACHE_DIR, exist_ok=True)


def fits(ncells):
    return 0 < ncells <= QUICK_MAX_CELLS


def _key(dem_ascii_path, rain_mm_hr, duration_hr, friction):
    h = hashlib.sha1()
    with open(dem_ascii_path, "rb") as f:
        h.update(f.read())
    h.update(f"|{rain_mm_hr:.3f}|{duration_hr:.3f}|{friction:.4f}|v1".encode())
    return h.hexdigest()[:24]


def _read_ascii_grid(path, skip=6):
    return np.loadtxt(path, skiprows=skip).astype("float32")


def quick_depth(dem_ascii_path, rain_mm_hr, duration_hr, friction=DEFAULT_FRICTION):
    """Peak depth grid (numpy float32, metres, 0 outside the area) for rain falling on the DEM, or raises RuntimeError.

    Returns (depth, info) with info = {"cached": bool, "wall_s": float}.
    """
    import time
    key = _key(dem_ascii_path, rain_mm_hr, duration_hr, friction)
    cached = os.path.join(CACHE_DIR, key + ".npy")
    if os.path.exists(cached):
        return np.load(cached), {"cached": True, "wall_s": 0.0}
    with _LOCK:
        if os.path.exists(cached):
            return np.load(cached), {"cached": True, "wall_s": 0.0}
        t0 = time.time()
        work = tempfile.mkdtemp(prefix="quick_", dir=CACHE_DIR)
        try:
            cmd = [sys.executable, FLOOD_MODEL, "--dem", dem_ascii_path, "--rain-mm-hr", f"{rain_mm_hr:.3f}",
                   "--duration-hr", f"{duration_hr:.3f}", "--friction", f"{friction:.4f}", "--cfl", "0.7",
                   "--infiltration-mm-hr", "0", "--amc", "50", "--saveint-min", "100000",
                   "--site-name", "instant", "--workdir", work]
            with open(os.path.join(work, "run.log"), "w") as lf:
                p = subprocess.run(cmd, stdout=lf, stderr=subprocess.STDOUT, timeout=QUICK_TIMEOUT_S)
            resmax = os.path.join(work, "results", "res.max")
            if p.returncode != 0 or not os.path.exists(resmax):
                tail = ""
                try:
                    tail = open(os.path.join(work, "run.log")).read()[-300:]
                except OSError:
                    pass
                raise RuntimeError("the quick flood solve did not finish. " + tail.strip().replace("\n", " "))
            depth = _read_ascii_grid(resmax)
            factor = 1.0
            sj = os.path.join(work, "summary.json")
            if os.path.exists(sj):
                s = json.load(open(sj))
                if s.get("acc_depth_correction_applied"):
                    factor = float(s.get("acc_depth_correction_factor", 1.0)) or 1.0
            depth = np.where(depth < -9000, 0.0, depth / factor).astype("float32")
            np.save(cached, depth)
            return depth, {"cached": False, "wall_s": round(time.time() - t0, 1)}
        except subprocess.TimeoutExpired:
            raise RuntimeError("the quick flood solve took too long for this area; try a smaller area")
        finally:
            shutil.rmtree(work, ignore_errors=True)
