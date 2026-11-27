"""Builds the fourth edition of SAILAB_Technical_Reference.{html,pdf} by patching the third edition.
Run: venv/bin/python docs/reports/build_techref4.py  (keeps a copy of the previous edition in docs/previous-versions/)."""
import json, os, re, shutil, datetime as dt

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SRC = os.path.join(HERE, "SAILAB_Technical_Reference.html")
PREV = os.path.join(ROOT, "docs", "previous-versions")
LV = os.path.join(ROOT, "studies", "loss_validation")
html = open(SRC).read()
if "Fourth edition" not in html:
    os.makedirs(PREV, exist_ok=True)
    shutil.copy(SRC, os.path.join(PREV, "SAILAB_Technical_Reference_3rd_ed_2026-10-31.html"))
    pdf = SRC.replace(".html", ".pdf")
    if os.path.exists(pdf):
        shutil.copy(pdf, os.path.join(PREV, "SAILAB_Technical_Reference_3rd_ed_2026-10-31.pdf"))

sf = json.load(open(os.path.join(LV, "sailab_final.json"))); cf = json.load(open(os.path.join(LV, "climada_result.json")))
ag = sf["district_agreement"]
glof = json.load(open(os.path.join(LV, "glof_shishper_tests.json"))) if os.path.exists(os.path.join(LV, "glof_shishper_tests.json")) else {}
today = "27 November 2026"

changes = f"""<h2>Changes in the fourth edition ({today})</h2>
<table class="changes">
<tr><th>Area</th><th>Change</th></tr>
<tr><td>Damage curves</td><td>The residential and agriculture depth-damage curves were not the published Huizinga et al. (2017) Asia curves: residential damage was 8-17 % too low, agriculture up to 2.2&times; too high. Replaced with the published values, which are identical to CLIMADA's JRC functions (&sect;40B.10).</td></tr>
<tr><td>Loss validation</td><td>SAILAB against CLIMADA on the identical 2022 Sindh hazard, scored against the Sindh PDMA district damage table: SAILAB ranks districts much better (Spearman {ag['spearman_wet_vs_damaged']:.2f}-{ag['spearman_wet_vs_fully']:.2f} against 0.47-0.73); both under-estimate the total by a similar factor (&sect;40B.11).</td></tr>
<tr><td>Observed flooding</td><td>Copernicus GFM Sentinel-1 flood maps fetched automatically for any area and date window; a run can be scored against them (&sect;40B.1).</td></tr>
<tr><td>Normal water, people, history</td><td>JRC permanent water removed from flooded area; WorldPop 2025 people in flooded cells; past floods (DFO archive and GFM yearly maximum) (&sect;40B.2-40B.4).</td></tr>
<tr><td>National susceptibility</td><td>Waleed &amp; Sajjad (2025) 30 m national map (from the flood-model registry) as a layer and as an independent cross-check on every run (&sect;40B.5).</td></tr>
<tr><td>Groundwater, water quality, crops</td><td>GRACE/GRACE-FO storage and groundwater trend; Sentinel-2 chlorophyll and turbidity indices; FAO WaPOR biomass in flooded cropland (&sect;40B.6-40B.8).</td></tr>
<tr><td>Lake outbursts</td><td>Lake volume / area / specific lake released as a volume-conserving breach hydrograph at a point inside the area (spill-point detection), plus a melt-season pre-GLOF indicator. On Karakoram-steep terrain both solvers fail near the glacier; a water-balance check now flags such runs (&sect;40B.9).</td></tr>
<tr><td>Terrain</td><td>The national DEM is now GEM 15 m with SRTM 30 m fallback; holes inside an area (37 % of a Hunza test box) are filled with a delta-surface SRTM fill and a 4-cell edge band (&sect;40B.12).</td></tr>
</table>
"""

glof_tbl = ""
if glof:
    glof_tbl = "<table><tr><th>Release / terrain / solver</th><th>Stored at 1-2 h vs released</th><th>Outcome</th></tr>" + "".join(
        f"<tr><td>{r['case']}</td><td>{r['ratio']}</td><td>{r['outcome']}</td></tr>" for r in glof.get("rows", [])) + "</table>"

chapter = f"""
<h1 class="chapter" id="c40b">40B. Observation, Exposure and Loss Validation <span class="new">NEW</span></h1>
<p>Added in the fourth edition. Each item below was checked on real data before being wired in; numbers are measured, not assumed.</p>

<h2>40B.1 Observed flood extent: Copernicus GFM</h2>
<p><code>gfm_utils.py</code> searches the open EODC STAC catalogue (collection GFM; no account) for every Sentinel-1 scene over the area and dates, reads only the window it needs from each cloud-optimised GeoTIFF, and reprojects it onto the run's own grid. A pixel is flooded when at least two of GFM's three algorithms (TU Wien, DLR, LIST) agree (Wagner et al. 2026, <i>Remote Sensing of Environment</i> 333, 115108). Each scene also gives a reference-water mask and an exclusion mask (radar shadow, dense urban, sand). Modes: maximum over the window, or the latest observation per pixel. Transient HTTP read errors are retried three times and the file skipped if it keeps failing; scenes are folded into the result as they arrive so memory stays bounded (a first version holding all 453 Sindh files in memory was killed). <b>Check:</b> on the 2022 Sindh box A it agrees with the independent UNOSAT VIIRS map at CSI 0.66 (POD 0.70, FAR 0.07), 3 scenes in 4.2 s. <code>POST /runs/&lt;id&gt;/observed-gfm</code> scores a run only where GFM observed the ground, outside its exclusion mask and outside permanent water, and warns when less than 30 % of the area can be judged (typical of cities).</p>

<h2>40B.2 Permanent water: JRC Global Surface Water</h2>
<p><code>gsw_utils.py</code> reads the four local 10&deg; tiles of JRC GSW v1.4 (Pekel et al. 2016; 30 m, 1984-2021; free use). Permanent water = occurrence &ge; 50 % and &ge; 9 months a year; averaged when the run cell is coarser than 45 m. 0.02 s per area. On the Sindh test box it matches GFM's own reference water (23.6 of 23.8 km&sup2;). Every run now reports flooded area excluding this water.</p>

<h2>40B.3 Past floods</h2>
<p>Dartmouth Flood Observatory archive, Pakistan subset (81 events 1988-2021, outlines, deaths, displaced; scholarly/educational use) and the GFM maximum observed extent each June-October since 2015 (2022 vs 2023 on the Sindh box: 117 vs 1.5 km&sup2;). DFO outlines are large regions, so an event touching an area does not mean that exact spot flooded; the panel says so.</p>

<h2>40B.4 People exposed</h2>
<p>WorldPop 2025 constrained 100 m (R2025A, CC BY 4.0), moved onto the run grid as a density (area-conserving), counted where peak depth &gt; 0.15 m and outside permanent water, by depth band. Checked against a direct sum of WorldPop pixels over the same ground: within 4 %.</p>

<h2>40B.5 National flood susceptibility (registry model)</h2>
<p>From the flood-model registry review (164 catalogued models; most are generic image segmenters, street-camera models or single-city studies without weights), the directly useful Pakistan item is the national 30 m susceptibility map of Waleed &amp; Sajjad (2025, <i>IJDRR</i> 121, 105442; LightGBM, reported accuracy 0.85; data Zenodo 10.5281/zenodo.18513601). Licence CC BY-NC-SA 4.0: non-commercial use with attribution. It is a layer and, on every run, an independent cross-check: the share of the run's flooded cells that the map rates high or very high.</p>

<h2>40B.6 Groundwater (GRACE/GRACE-FO)</h2>
<p><code>grace_utils.py</code>: CSR RL06.3 mascons (Save et al. 2016), cos-latitude-weighted over the area &plusmn;0.5&deg;; groundwater = storage &minus; ERA5-Land soil moisture (0-255 cm) &minus; snow water at the centroid (Open-Meteo hourly, reduced to monthly); Theil-Sen trends. Central Punjab: storage &minus;0.29 cm/yr before 2015 and &minus;0.93 since (the published post-2015 acceleration); groundwater &minus;0.83 cm/yr, weaker than the downscaled published Panjnad &minus;1.70 (Dharpure et al. 2025) because SAILAB does not downscale. In glacierised basins glacier ice loss is not removed (Upper Indus &minus;0.96 vs published &minus;0.42). Both caveats are on screen.</p>

<h2>40B.7 Water quality screening (Sentinel-2)</h2>
<p><code>water_quality_utils.py</code>: Sentinel-2 L2A from the Earth Search STAC; water = scene-classification water and JRC permanent water; NDCI (Mishra &amp; Mishra 2012) for chlorophyll, NDTI (Lacaux et al. 2007) for turbidity, indicative chl-a from the Mishra polynomial. Uncalibrated relative indices (no public Pakistani field data; Punjab's 15 new river stations are not yet public). Tarbela, eight scenes Oct-Nov 2026 in about 40 s.</p>

<h2>40B.8 Crop biomass (FAO WaPOR)</h2>
<p><code>wapor_utils.py</code>: WaPOR v3 Level-1 (300 m, global, FAO public bucket) Total Biomass Production and AETI; a run reports the tonnes of annual biomass in flooded cropland (WorldCover class 40) &mdash; an upper bound on the standing crop. Larkana cropland check: 11.4 t/ha, 799 mm/yr.</p>

<h2>40B.9 Lake outbursts released at the lake</h2>
<p>LISFLOOD-FP point sources work on both builds; measured that a point QVAR value is read per metre of cell width (10 m&sup3;/s written raw gave 30&times; the volume on CPU and CUDA), so SAILAB divides by the release width. A user picks a lake (curated, HydroLAKES, PMD inventory), types a volume or area, or clicks a point; <code>glof_utils.outburst_hydrograph</code> builds a triangular hydrograph whose volume equals the lake volume exactly (duration 2V/Q<sub>p</sub>; rise = Froehlich 2008 breach-formation time when a breach height is given, else one third). <code>flood_model.lake_release_cells</code> fills depressions (treating the drawn area's true edge as outlets), walks the steepest descent to the first closed hollow and releases at its spill cell over a block about one breach width across.</p>
<p><b>Finding:</b> on the Shishper case both solvers failed when the outburst was released on the glacier tongue: ACC created water (up to 200&times; the input, CPU and CUDA alike), DG2 conserved water but its timestep collapsed to 2&times;10<sup>-4</sup> s. Released where the channel reaches the valley floor (the documented Hassanabad point), ACC conserved the volume exactly. The GLOF panel therefore uses a documented valley-floor point when a preset has one, and every run now records the ratio of peak stored water to water put in; above 1.25 the result is shown as unreliable and the run QA fails it.</p>
{glof_tbl}

<h2>40B.10 Damage curves corrected</h2>
<p>Built-up and Cropland now use the published Huizinga et al. (2017) Asia residential and agriculture curves exactly (residential 0.327, 0.494, 0.617, 0.721, 0.870, 0.931, 0.984, 1.0 at 0.5-6 m; agriculture 0.135, 0.370, 0.524, 0.558, 0.660, 0.834, 0.988, 1.0), verified against CLIMADA's <code>ImpfRiverFlood.from_jrc_region_sector</code>. The earlier SAILAB tables were not the published values.</p>

<h2>40B.11 SAILAB vs CLIMADA: 2022 Sindh loss validation</h2>
<p>Identical hazard for both: GFM maximum extent 25 Aug-15 Sep 2022 (105 scenes), normal water removed, GFM-excluded cells (36 % of Sindh) infilled where their 1 km neighbourhood is &ge; 25 % flooded, depth by an FwDET-v2-style method (FwDET v1 gave median 0 m on the flat plain). SAILAB: 10.2 M Google Open Buildings footprints &times; JRC Asia maximum damage &times; Huizinga curve. CLIMADA 6.2 standard: LitPop (CLIMADA data API) &times; JRC Asia residential function. Truth: Sindh PDMA district table (23 districts, {ag['sum_pdma_damaged']:,} houses damaged) and PDNA housing damage (Sindh about US$3.4 bn).</p>
<table><tr><th>Method</th><th>Spearman vs damaged</th><th>vs fully destroyed</th><th>Sindh total</th></tr>
<tr><td>SAILAB buildings in water</td><td>{ag['spearman_wet_vs_damaged']:.3f}</td><td>{ag['spearman_wet_vs_fully']:.3f}</td><td>{sf['totals']['buildings_wet']:,} buildings</td></tr>
<tr><td>SAILAB loss</td><td>0.750</td><td>0.791</td><td>US$ {sf['totals']['loss_usd2010_new']/1e9:.2f} bn (2010 prices)</td></tr>
<tr><td>CLIMADA (LitPop), nearest</td><td>0.663</td><td>0.725</td><td>US$ {cf['total_loss_usd_nearest']/1e9:.2f} bn</td></tr>
<tr><td>CLIMADA (LitPop), cell mean</td><td>0.470</td><td>0.533</td><td>US$ {cf['total_loss_usd_cell_mean']/1e9:.2f} bn</td></tr></table>
<p>SAILAB places the loss much better because it counts actual buildings, while LitPop concentrates value in cities and the 2022 damage was rural kutcha housing. Both totals are 3-5&times; below the reported damage by about the same factor, and SAILAB's share of dollars (~30 %) matches its share of houses (26 %): the shortfall is in the shared hazard (satellite gaps, shallow derived depths, houses that collapsed from rain alone), not in the loss model. Files: <code>studies/loss_validation/</code>.</p>

<h2>40B.12 Terrain: GEM 15 m with filled holes</h2>
<p>The national DEM was switched (outside this edition's work) to the GEM 15 m bare-earth DTM with SRTM 30 m as fallback. GEM15 has holes (NaN) over glaciers and steep slopes &mdash; 37 % of a Hunza test box &mdash; which were being written into the solver's terrain file. <code>polygon_utils.crop_dem_to_polygon</code> now fills holes inside the area with SRTM using a delta-surface fill (Grohman et al. 2006): the GEM-minus-SRTM difference measured around each hole (median &minus;18 to &minus;35 m in Hunza; SRTM includes glacier ice) is spread smoothly across it, and a 4-cell band of GEM cells around each hole is refilled too because half of all &gt;72&deg; cells sat there. Cells steeper than 72&deg; fell from 25,632 (raw SRTM paste) to 7,157 (GEM alone, before filling: 2,699). The pipeline version was raised so old cached runs on holed terrain are not reused.</p>
"""

if "Fourth edition" not in html:
    html = re.sub(r'<div class="date">Third edition, 31 October 2026 \(supersedes[^<]*</div>',
                  f'<div class="date">Fourth edition, {today} (supersedes the third edition of 31 October 2026).</div>', html)
    html = html.replace('<h2>Changes in the third edition (31 October 2026)</h2>', changes + '\n<h2>Changes in the third edition (31 October 2026)</h2>', 1)
    html = html.replace('<h1 class="chapter" id="c41">41. References</h1>', chapter + '\n<h1 class="chapter" id="c41">41. References</h1>', 1)
    refs = """<li>Wagner, W., et al. (2026). The fully-automatic Sentinel-1 Global Flood Monitoring service: scientific challenges and future directions. <i>Remote Sensing of Environment</i>, 333, 115108.</li>
<li>Pekel, J.-F., et al. (2016). High-resolution mapping of global surface water and its long-term changes. <i>Nature</i>, 540, 418-422.</li>
<li>Waleed, M. &amp; Sajjad, M. (2025). High-resolution flood susceptibility mapping and exposure assessment in Pakistan. <i>IJDRR</i>, 121, 105442.</li>
<li>Save, H., Bettadpur, S. &amp; Tapley, B. (2016). High-resolution CSR GRACE RL05 mascons. <i>JGR Solid Earth</i>, 121, 7547-7569.</li>
<li>Mishra, S. &amp; Mishra, D. R. (2012). Normalized difference chlorophyll index. <i>Remote Sensing of Environment</i>, 117, 394-406.</li>
<li>Froehlich, D. C. (2008). Embankment dam breach parameters and their uncertainties. <i>J. Hydraulic Engineering</i>, 134(12), 1708-1721.</li>
<li>Grohman, G., Kroenung, G. &amp; Strebeck, J. (2006). Filling SRTM voids: the delta surface fill method. <i>PE&amp;RS</i>, 72(3), 213-216.</li>
<li>Cohen, S., et al. (2019). The Floodwater Depth Estimation Tool (FwDET v2.0). <i>JAWRA</i>, 55(1).</li>
<li>Khan, I., Johnston, J. M. &amp; Jacobs, J. M. (2026). Diagnosing the controls of the 2025 Talidas GLOF. <i>Remote Sensing</i>, 18, 1329.</li>
<li>Aznar-Siguan, G. &amp; Bresch, D. N. (2019). CLIMADA v1: a global weather and climate risk assessment platform. <i>GMD</i>, 12, 3085-3097.</li>
"""
    html = html.replace("</ul>\n\n</body>", refs + "</ul>\n\n</body>", 1)
    open(SRC, "w").write(html)
from weasyprint import HTML
HTML(SRC, base_url=HERE).write_pdf(SRC.replace(".html", ".pdf"))
print("built", SRC.replace(".html", ".pdf"))
