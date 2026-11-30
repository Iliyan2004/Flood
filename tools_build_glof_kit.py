"""Builds the shareable GLOF kit (glof_kit/) from SAILAB's own source. Re-run after changing any GLOF code.
Copies the modules, replaces SAILAB-only imports with a small local config, extracts the LISFLOOD-FP point-source helpers,
the Flask routes and the browser panel functions."""
import os, re, shutil, sys
SRC = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(SRC, "glof_kit")
os.makedirs(f"{OUT}/data", exist_ok=True); os.makedirs(f"{OUT}/tests", exist_ok=True); os.makedirs(f"{OUT}/frontend", exist_ok=True)
read = lambda p: open(os.path.join(SRC, p)).read()

HAV = '''

def _haversine_km(lon1, lat1, lon2, lat2):
    """Great-circle distance (km)."""
    import math
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 2 * 6371.0088 * math.asin(math.sqrt(a))
'''
g = read("glof_utils.py").replace("import data_paths", "import glof_config as data_paths")
g = g.replace("from coastal_utils import _haversine_km", "_haversine_km = globals()['_haversine_km']")
g = g.rstrip() + "\n" + HAV
open(f"{OUT}/glof_utils.py", "w").write(g)
open(f"{OUT}/glof_events_utils.py", "w").write(read("glof_events_utils.py").replace(
    'os.path.join(os.path.dirname(os.path.abspath(__file__)), "global_data", "glof", "HMAGLOFDB_events.csv")',
    'os.environ.get("GLOF_EVENTS_CSV") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "HMAGLOFDB_events.csv")'))
open(f"{OUT}/glof_preconditions_utils.py", "w").write(read("glof_preconditions_utils.py").replace(
    "import rasterio, data_paths", "import rasterio, glof_config as data_paths"))

open(f"{OUT}/glof_config.py", "w").write('''"""Paths to the optional lake datasets. Set environment variables or edit the defaults below.
Every function that needs a missing file returns an empty result instead of failing."""
import os
PATHS = {
    "HYDROLAKES_POINTS_SHP": os.environ.get("HYDROLAKES_POINTS_SHP", ""),  # HydroLAKES points (pour points) for your region
    "PMD_LAKES_SHP": os.environ.get("PMD_LAKES_SHP", ""),                  # a national glacial-lake inventory (polygons)
    "PAKISTAN_DEM": os.environ.get("GLOF_DEM", ""),                        # any DEM GeoTIFF, for lake elevation in preconditions
}


def get(name):
    return PATHS.get(name, "")
''')

fm = read("flood_model.py")
def block(name):
    m = re.search(rf"^def {name}\(.*?(?=^\S)", fm, re.S | re.M)
    return m.group(0).rstrip() + "\n"
open(f"{OUT}/lisflood_glof.py", "w").write('''"""LISFLOOD-FP helpers for releasing a lake outburst inside the model domain (point sources), extracted from SAILAB.

Key facts (measured on LISFLOOD-FP 8.2, CPU and CUDA builds):
  * A point source line in the .bci file is `P  x  y  QVAR  <bdy name>`, with x, y in the DEM's own map coordinates.
  * LISFLOOD-FP reads a point QVAR value PER METRE OF CELL WIDTH: divide the discharge by (number of release cells x
    cell size) or the delivered volume is cell-size times too large.
  * The local-inertial (ACC) solver creates water when a concentrated release sits on a steep glacier tongue (up to
    ~200x the released volume). Release at the first valley-floor reach below the steep section
    (lake_release_cells does this) and always check stored / released volume (flag above 1.25).
"""
import numpy as np


''' + block("lake_release_cells") + '''

def point_bci_lines(points_xy, bdy_name):
    """One .bci line per release cell; all share one hydrograph."""
    return [f"P   {x:.3f}   {y:.3f}   QVAR   {bdy_name}" for x, y in points_xy]


def cells_to_xy(cells, header):
    """(row, col) cells -> cell-centre map coordinates using an ARC/INFO ASCII header dict."""
    cs, nr = header["cellsize"], header["nrows"]
    return [(header["xllcorner"] + (c + 0.5) * cs, header["yllcorner"] + (nr - r - 0.5) * cs) for r, c in cells]


''' + block("bdy_block_series") + "\n\n" + block("write_bdy_multi") + '''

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
''')
txt = open(f"{OUT}/lisflood_glof.py").read().replace("generated by SAILAB", "generated by glof_kit")
open(f"{OUT}/lisflood_glof.py", "w").write(txt)

app = read("fis_app.py")
starts = [m.start() for m in re.finditer(r'^@app\.route\("/(glof/|area/hydrolakes-nearby|area/pmd-lakes-nearby)', app, re.M)]
chunks = []
for s in starts:
    e = re.search(r"^(@app\.route|def main\b|if __name__)", app[s + 10:], re.M)
    chunks.append(app[s: s + 10 + (e.start() if e else len(app) - s - 10)].rstrip())
routes = "\n\n\n".join(chunks).replace("@app.route", "@bp.route")
open(f"{OUT}/flask_routes.py", "w").write('''"""Flask Blueprint with SAILAB's GLOF routes. Register with: app.register_blueprint(bp)
Routes: /glof/discharge, /glof/outburst-hydrograph, /glof/historical-events, /glof/popov-validation, /glof/lakes,
/glof/preconditions, /area/hydrolakes-nearby, /area/pmd-lakes-nearby (all JSON; POST bodies take a GeoJSON
"geometry" or lon/lat as documented in each function)."""
from flask import Blueprint, jsonify, request
from shapely.geometry import shape as shapely_shape
import glof_utils, glof_events_utils

bp = Blueprint("glof", __name__)


''' + routes + "\n")

PAGE = app
funcs = []
for m in re.finditer(r"^function (\w+)\(", PAGE, re.M):
    if re.search(r"glof|hydrolake|pmdlake|pmd", m.group(1), re.I):
        e = re.search(r"^function \w+\(|^</script>", PAGE[m.end():], re.M)
        funcs.append(PAGE[m.start(): m.end() + (e.start() if e else 0)].rstrip())
js = "\n\n".join(funcs).replace("{{", "{").replace("}}", "}")
open(f"{OUT}/frontend/glof_panel.js", "w").write("// GLOF panel functions from SAILAB's page (vanilla JS + fetch).\n"
    "// They expect elements with the ids used below and a global `currentGeoJSON` (the drawn area);\n"
    "// adapt the ids/rendering to your UI. Calls the routes in flask_routes.py.\n\n" + js + "\n")

shutil.copyfile(os.path.join(SRC, "global_data/glof/HMAGLOFDB_events.csv"), f"{OUT}/data/HMAGLOFDB_events.csv")
for t in ("test_glof_utils.py", "test_glof_events_utils.py"):
    s = read(f"tests/{t}")
    s = re.sub(r"sys\.path\.insert\(0, [^\n]*\)", "sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))", s)
    open(f"{OUT}/tests/{t}", "w").write(s)
print("built", OUT, "routes", len(chunks), "js functions", len(funcs))
