"""Part B2: CLIMADA's standard flood-loss setup on the SAME hazard as SAILAB (hazard_final_depth_100m.tif).

CLIMADA standard: LitPop exposure (CLIMADA data API, LitPop_150arcsec_PAK v3, produced capital disaggregated by
night lights x population, exponents (1,1), USD 2018 value year), JRC/Huizinga Asia residential impact function
(ImpfRiverFlood.from_jrc_region_sector('Asia','residential')). Hazard depth sampled at each LitPop point as the
MEAN depth of the 100 m cells inside that ~4.6 km point cell (LitPop represents the whole cell's assets, so the mean
damage ratio is the consistent choice; nearest-point sampling of a 4.6 km cell from 100 m flood data is biased).
Also reported: a 'nearest' variant. Results per Sindh district (district of the LitPop point).
"""
import json, os
import numpy as np, rasterio
from rasterio.warp import transform as rtransform
HERE = os.path.dirname(os.path.abspath(__file__))
from climada.util.api_client import Client
from climada_petals.entity.impact_funcs.river_flood import ImpfRiverFlood

import glob, pandas as pd
# CLIMADA 6.2's Exposures.from_hdf5 cannot read the API's v3 (CLIMADA 4.1) LitPop file (metadata format changed), so the
# same downloaded file is read directly; values are identical to what CLIMADA would load.
try:
    Client().get_litpop(country="PAK")
except Exception:
    pass
f = glob.glob(os.path.expanduser("~/climada/data/exposures/litpop/LitPop_150arcsec_PAK/v3/*.hdf5"))[0]
gdf = pd.read_hdf(f, "exposures")
lon, lat, val = gdf["longitude"].values, gdf["latitude"].values, gdf["value"].values
print("LitPop PAK points", len(val), "total value USD", float(val.sum()))

impf = ImpfRiverFlood.from_jrc_region_sector("Asia", "residential")
with rasterio.open(os.path.join(HERE, "hazard_final_depth_100m.tif")) as s:
    H = s.read(1); TR = s.transform; nr, nc = s.shape; crs = s.crs
did = np.load(os.path.join(HERE, "district_id.npy")); names = json.load(open(os.path.join(HERE, "district_names.json")))
x, y = rtransform("EPSG:4326", crs, lon, lat)
x = np.asarray(x); y = np.asarray(y)
c = ((x - TR.c) / TR.a).astype(int); r = ((y - TR.f) / TR.e).astype(int)
ok = (r >= 0) & (r < nr) & (c >= 0) & (c < nc)
ok[ok] &= did[r[ok], c[ok]] > 0
half = int(round(150 / 3600 * 111320 / 100 / 2))  # half of a 150-arcsec cell in 100 m cells (~23)
mdr = lambda d: np.interp(d, impf.intensity, impf.mdd * impf.paa)
res = {"district": {}, "litpop_points_sindh": int(ok.sum())}
for variant in ("cell_mean", "nearest"):
    loss = np.zeros(len(val))
    for i in np.nonzero(ok)[0]:
        if variant == "nearest":
            loss[i] = val[i] * mdr(H[r[i], c[i]])
        else:
            blk = H[max(0, r[i] - half):r[i] + half + 1, max(0, c[i] - half):c[i] + half + 1]
            loss[i] = val[i] * float(mdr(blk).mean())
    for k, n in enumerate(names):
        m = ok & (did[np.clip(r, 0, nr - 1), np.clip(c, 0, nc - 1)] == k + 1)
        d = res["district"].setdefault(n, {"exposed_value_usd": float(val[m].sum())})
        d[f"loss_usd_{variant}"] = float(loss[m].sum())
    res[f"total_loss_usd_{variant}"] = float(loss[ok].sum())
res["total_exposed_value_sindh_usd"] = float(val[ok].sum())
res["impact_function"] = {"intensity": impf.intensity.tolist(), "mdd": impf.mdd.tolist(), "name": impf.name}
json.dump(res, open(os.path.join(HERE, "climada_result.json"), "w"), indent=1)
print({k: v for k, v in res.items() if k != "district"})
