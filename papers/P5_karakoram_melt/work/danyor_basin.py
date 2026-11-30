"""Union of HydroSHEDS level-8 basins upstream of the GRDC Danyor Bridge gauge (2335100)."""
import glob, json, os, sys
from shapely.geometry import shape, Point, mapping
from shapely.ops import unary_union
sys.path.insert(0, os.path.expanduser("~/flood")); import basin_utils as bu
d = bu.BASIN_DIR if hasattr(bu, "BASIN_DIR") else None
files = glob.glob(os.path.join(d or os.path.expanduser("~/flood/global_data/hydrosheds_basins_pk"), "**", "*.geojson"), recursive=True)
B = {}
for f in files:
    g = json.load(open(f)); feats = g["features"] if "features" in g else [g]
    for ft in feats:
        p = ft["properties"]; B[int(p["HYBAS_ID"])] = (int(p.get("NEXT_DOWN", 0)), shape(ft["geometry"]), p.get("SUB_AREA"), p.get("UP_AREA"))
pt = Point(74.38, 35.92)
start = min(B, key=lambda k: B[k][1].distance(pt))
up = {}; [up.setdefault(v[0], []).append(k) for k, v in B.items()]
todo, keep = [start], set()
while todo:
    k = todo.pop(); keep.add(k); todo += up.get(k, [])
U = unary_union([B[k][1] for k in keep])
print("start", start, "dist", B[start][1].distance(pt), "UP_AREA", B[start][3], "n", len(keep), "sum SUB_AREA", sum(B[k][2] for k in keep))
json.dump(mapping(U), open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "danyor_basin.geojson"), "w"))
