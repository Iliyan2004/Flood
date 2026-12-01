"""Finishes run_sensitivity.py's remaining variants with N parallel CPU runs (SAILAB_FORCE_CPU=1, one OpenMP thread each).
Same commands, scoring and output file as run_sensitivity.py; skips variants already in sensitivity.json. Run instead of it."""
import json, os, shutil, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np
sys.path.insert(0, os.path.expanduser("~/flood/cmp")); sys.path.insert(0, os.path.expanduser("~/flood"))
from case_common import *          # noqa: F401,F403  (AOIS, prep, obs_mask, score, RAIN_TOTAL_MM, HOURS)
import flood_model
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "run_sensitivity.py")).read()
import re
ns = {"RAIN_TOTAL_MM": RAIN_TOTAL_MM}; exec(re.search(r"^THRESH = .*$", src, re.M).group(0), ns); exec(src[src.index("VARIANTS = ["):src.index("for name in AOIS")], ns)
THRESH, VARIANTS = ns["THRESH"], ns["VARIANTS"]
OUT = os.path.expanduser("~/flood/paper/data/sensitivity.json"); NPY = os.path.expanduser("~/flood/paper/data/sens_maps")
WORKERS = int(sys.argv[1]) if len(sys.argv) > 1 else 4
res = json.load(open(OUT)) if os.path.exists(OUT) else {"runs": {}}
lock = threading.Lock()
peak_for = lambda total, hours: 2 * total / hours
areas = {name: prep(name) for name in AOIS}
todo = [(n, vn, v) for n in AOIS for vn, v in VARIANTS if f"{n}|{vn}" not in res["runs"]]
print(len(todo), "runs left,", WORKERS, "in parallel on " + os.environ.get("SENS_DEVICE", "gpu").upper(), flush=True)


def one(job):
    name, vname, v = job; d, dem, h, z = areas[name]
    hours = v.get("hours", HOURS); total = v.get("total", RAIN_TOTAL_MM)
    wd = os.path.join(d, "sens_" + vname)
    def running_in(path):
        for pid in os.listdir("/proc"):
            if pid.isdigit():
                try:
                    if os.path.realpath(os.readlink(f"/proc/{pid}/cwd")) == os.path.realpath(path): return True
                except OSError:
                    pass
        return False
    if os.path.isdir(wd) and running_in(wd):            # adopt a run already in progress (left by an earlier runner)
        t0 = time.time()
        while running_in(wd): time.sleep(10)
        p = type("P", (), {"returncode": 0, "stderr": "", "stdout": ""})(); dt = time.time() - t0
    else:
        p = None
    if p is None:
        shutil.rmtree(wd, ignore_errors=True)
    cmd = ["nice", "-n", "10", sys.executable, os.path.expanduser("~/flood/flood_model.py"), "--dem", dem, "--rain-mm-hr", str(peak_for(total, hours)),
           "--duration-hr", str(hours), "--friction", str(v.get("n", 0.05)), "--infiltration-mm-hr", str(v.get("infil", 0)), "--amc", "50",
           "--outlet-edges", v.get("outlet", ""), "--solver", "acc", "--dry-thresh", "0.05", "--workdir", wd, "--saveint-min", "720"]
    env = dict(os.environ, OMP_NUM_THREADS="1")
    if os.environ.get("SENS_DEVICE", "gpu") == "cpu": env["SAILAB_FORCE_CPU"] = "1"
    if p is None:
        t0 = time.time(); p = subprocess.run(cmd, capture_output=True, text=True, env=env); dt = time.time() - t0
    key = f"{name}|{vname}"
    if p.returncode != 0 or not os.path.exists(os.path.join(wd, "results", "res.max")):
        out = {"error": (p.stderr or p.stdout)[-300:]}
    else:
        _, md = flood_model.read_ascii(os.path.join(wd, "results", "res.max"))
        valid = z != -9999; obs = obs_mask(h, z)
        out = {"variant": vname, "area": name, "runtime_s": round(dt, 1), "device": os.environ.get("SENS_DEVICE", "gpu"), "max_depth_m": round(float(md[valid].max()), 2),
               "obs_frac": round(float((obs & valid).sum() / valid.sum()), 3), "scores": {f"{t:.2f}": score(md, obs, z, dry=t) for t in THRESH}}
        if vname in ("base", "open_edges"):
            np.save(os.path.join(NPY, f"{name}_{vname}_maxdepth.npy"), md.astype("float32"))
            np.save(os.path.join(NPY, f"{name}_obs.npy"), obs); np.save(os.path.join(NPY, f"{name}_dem.npy"), z.astype("float32"))
    with lock:
        res["runs"][key] = out; json.dump(res, open(OUT, "w"), indent=1)
    shutil.rmtree(wd, ignore_errors=True)
    print(key, "FAILED" if "error" in out else f"CSI@5cm {out['scores']['0.05']['CSI']} t {round(dt)}", flush=True)


with ThreadPoolExecutor(WORKERS) as ex:
    list(ex.map(one, todo))
print("DONE", flush=True)
