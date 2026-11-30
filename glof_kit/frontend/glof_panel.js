// GLOF panel functions from SAILAB's page (vanilla JS + fetch).
// They expect elements with the ids used below and a global `currentGeoJSON` (the drawn area);
// adapt the ids/rendering to your UI. Calls the routes in flask_routes.py.

function renderGlofBand(b) {
  if (!b) return '';
  const e = b.documented_equivalent_m3s;
  return '<div class="stat-row"><span>Documented-event range</span><span>' + e.low.toLocaleString() + ' &ndash; ' + e.high.toLocaleString() + ' m&sup3;/s</span></div>' +
    '<p class="note">Popov overestimates by a median ' + b.ratio_median + '&times; on ' + b.n_events + ' documented ' + b.basis + ' events (central ' + e.central.toLocaleString() + ' m&sup3;/s; spread ' + b.popov_over_observed_p10_p90.join('&times; to ') + '&times;).' +
    (b.caveat ? ' <b>Caution: ' + b.caveat + '.</b>' : '') + ' ' + b.note + '</p>';
}

function findNearbyPmdLakes() {
  const resultBox = document.getElementById('glofPmdResult'), picker = document.getElementById('glofPmdPicker');
  if (!currentGeoJSON) { resultBox.innerHTML = '<p class="note">Draw/select an area first.</p>'; return; }
  resultBox.innerHTML = '<p class="note">Searching the PMD inventory near this AOI...</p>'; picker.style.display = 'none';
  fetch('/area/pmd-lakes-nearby', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({geometry: currentGeoJSON})})
    .then(r => r.json()).then(d => {
      if (d.error) { resultBox.innerHTML = '<p class="note">' + d.error + '</p>'; return; }
      if (!d.lakes.length) { resultBox.innerHTML = '<p class="note">No inventory lake within ' + d.radius_km + ' km of this AOI.</p>'; return; }
      picker.innerHTML = d.lakes.map(l => '<option value="' + l.pmd_id + '">#' + l.pmd_id + ' &mdash; ' + l.distance_km + ' km, ' + Math.round(l.area_m2).toLocaleString() + ' m&sup2;, ' + l.dam_type +
        (l.glacier_relation ? ', glacier: ' + l.glacier_relation : '') + (l.nearest_village ? ', near ' + l.nearest_village : '') + '</option>').join('');
      picker.style.display = '';
      resultBox.innerHTML = '<p class="note">' + d.lakes.length + ' lake(s) found (nearest first) &mdash; pick one, then "Apply GLOF discharge".</p>';
    });
}

function addGlofReplayInflow(peak, durationHr, riseFrac, name) {
  boundaryItems.push({
    id: boundaryIdSeq++, type: 'inflow', edge: 'N', lon: null, lat: null, pos_pct: 50, width_m: 30, peak_m3s: peak, duration_hr: durationHr,
    rise_frac: riseFrac, name: name, source: 'glof', included: true, note: 'edit edge/position below to site it, or use "Detect all rivers automatically"'});
  renderBoundaryList();
}
let glofEventsList = [];

function showGlofHistoricalEvents() {
  const box = document.getElementById('glofEventsBox');
  if (!currentGeoJSON) { box.innerHTML = '<p class="note">Draw/select an area first.</p>'; return; }
  box.innerHTML = '<p class="note">Searching...</p>';
  Promise.all([
    fetch('/glof/historical-events', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({geometry: currentGeoJSON, radius_km: 100})}).then(r => r.json()),
    fetch('/glof/popov-validation').then(r => r.json()).catch(() => null)
  ]).then(([d, v]) => {
    if (d.error) { box.innerHTML = '<p class="note">' + d.error + '</p>'; return; }
    glofEventsList = d.events;
    if (!d.events.length) { box.innerHTML = '<p class="note">No documented event within ' + d.radius_km + ' km.</p>'; return; }
    const rows = d.events.map((e, i) => {
      const bits = [];
      if (e.peak_discharge_m3s != null) bits.push(Math.round(e.peak_discharge_m3s).toLocaleString() + ' m&sup3;/s');
      if (e.volume_m3 != null) bits.push(Math.round(e.volume_m3).toLocaleString() + ' m&sup3;');
      if (e.lives != null) bits.push(e.lives + ' lives');
      const usable = (e.peak_discharge_m3s != null || e.volume_m3 != null);
      return '<div class="stat-row" style="align-items:flex-start;"><span><b>' + (e.year != null ? Math.round(e.year) : '?') + '</b> ' + e.lake_name + ' &middot; ' + e.lake_type + (e.mechanism && e.mechanism !== 'Unknown' ? ' &middot; ' + e.mechanism : '') + '<br><span class="note">' + e.distance_km + ' km away' + (bits.length ? ' &middot; ' + bits.join(' &middot; ') : '') + (e.impact ? ' &middot; ' + e.impact : '') + '</span></span>' +
        (usable ? '<button class="secondary" style="margin-left:6px;" onclick="useGlofEvent(' + i + ')">Use</button>' : '') + '</div>';
    }).join('');
    const c = d.catalogue;
    let val = '';
    if (v && v.by_type) {
      val = '<p class="note"><b>How good is the Popov formula?</b> Popov / documented peak discharge, median (events): ' + Object.entries(v.by_type).map(([k, s]) => k + ' ' + s.ratio_median.toFixed(1) + '&times; (' + s.n + ')').join('; ') + '. Ice-dammed lakes, most of Pakistan\\'s events, are badly overestimated, on very few events.</p>';
    }
    box.innerHTML = '<p class="note">' + d.events.length + ' event(s) within ' + d.radius_km + ' km</p>' + rows;
  });
}

function useGlofEvent(i) {
  const e = glofEventsList[i], box = document.getElementById('glofBox');
  const nm = 'GLOF replay: ' + e.lake_name + ' ' + (e.year != null ? Math.round(e.year) : '');
  if (e.peak_discharge_m3s != null) {
    addGlofReplayInflow(e.peak_discharge_m3s, 6, 0.2, nm);
    box.innerHTML = '<p class="note">Added the documented peak discharge (' + Math.round(e.peak_discharge_m3s).toLocaleString() + ' m&sup3;/s) of ' + e.lake_name + ' ' + Math.round(e.year) + ' as an inflow with a GLOF-shaped hydrograph. Site it in the boundary list above.</p>';
    return;
  }
  fetch('/glof/discharge', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({volume_m3: e.volume_m3, lake_type: e.lake_type})})
    .then(r => r.json()).then(d => {
      if (d.error) { box.innerHTML = '<p class="note">' + d.error + '</p>'; return; }
      addGlofReplayInflow(d.peak_discharge_m3s, d.suggested_duration_hr, d.suggested_rise_frac, nm);
      box.innerHTML = '<div class="stat-row"><span>Peak discharge (Popov from documented volume)</span><span>' + d.peak_discharge_m3s + ' m&sup3;/s</span></div>' + renderGlofBand(d.empirical_band) +
        '<p class="note">Added as an inflow. Site it in the boundary list above.</p>';
    });
}

function updateGlofInputs() {
  const src = document.getElementById('glofSource').value;
  document.getElementById('glofVolumeRow').style.display = (src === 'volume') ? '' : 'none';
  document.getElementById('glofAreaRow').style.display = (src === 'area') ? '' : 'none';
  document.getElementById('glofHydrolakesRow').style.display = (src === 'hydrolakes') ? '' : 'none';
  document.getElementById('glofPmdRow').style.display = (src === 'pmd') ? '' : 'none';
  // The curated Shishper preset is a real documented EVENT (fixed real
  // peak discharge, not a formula) -- the trigger/breach-formula choice
  // only applies to a formula-derived (volume/area/HydroLAKES) estimate.
  document.getElementById('glofTriggerRow').style.display = (src === 'shishper_2022') ? 'none' : '';
}

function findNearbyHydrolakes() {
  const resultBox = document.getElementById('glofHydrolakesResult');
  const picker = document.getElementById('glofHydrolakesPicker');
  if (!currentGeoJSON) { resultBox.innerHTML = '<p class="note">Draw/select an area first.</p>'; return; }
  resultBox.innerHTML = '<p class="note">Searching...</p>';
  picker.style.display = 'none';
  fetch('/area/hydrolakes-nearby', {
    method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({geometry: currentGeoJSON})
  }).then(r => r.json()).then(d => {
    if (d.error) { resultBox.innerHTML = '<p class="note">' + d.error + '</p>'; return; }
    if (!d.lakes.length) {
      resultBox.innerHTML = '<p class="note">No real HydroLAKES lake with a usable reported volume found within ' + d.radius_km + 'km of this AOI.</p>';
      return;
    }
    picker.innerHTML = d.lakes.map(l =>
      '<option value="' + l.hydrolakes_id + '">' + (l.name || ('Unnamed lake #' + l.hydrolakes_id)) +
      ' -- ' + l.distance_km + 'km away, ' + Math.round(l.volume_m3).toLocaleString() + ' m&sup3;' +
      (l.elevation_m != null ? ', ' + l.elevation_m + 'm elev.' : '') + '</option>').join('');
    picker.style.display = '';
    resultBox.innerHTML = '<p class="note">' + d.lakes.length + ' real lake(s) found -- pick one above, then click "Apply GLOF discharge".</p>';
  });
}

let lastGlofResult = null, lastGlofLabel = '';

function downloadGlofPdf() { downloadResultPdf('/report/glof.pdf', {result: lastGlofResult, label: lastGlofLabel}); }

function glofPreconditions() {
  const box = document.getElementById('glofPrecondBox');
  if (!currentGeoJSON) { box.innerHTML = '<p class="note">Draw an area around the lake first.</p>'; return; }
  box.innerHTML = '<p class="note">Comparing this melt season with 2000-present...</p>';
  fetch('/glof/preconditions', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({geometry: currentGeoJSON})})
    .then(r => r.json()).then(d => {
      if (d.error) { box.innerHTML = '<p class="note">' + d.error + '</p>'; return; }
      if (!d.level) { box.innerHTML = '<p class="note">' + (d.note || d.status) + '</p>'; return; }
      const col = d.level === 'elevated' ? '#e0533d' : (d.level === 'watch' ? '#e0a83d' : '#4caf50');
      box.innerHTML = '<p><b style="color:' + col + ';">' + d.level.toUpperCase() + '</b> (as of ' + d.as_of + ', ' + Math.round(d.lake_elevation_m || 0) + ' m)</p>' +
        '<table class="kv"><tr><td>Warmth since 1 April</td><td>' + d.pdd_since_1_april + ' degree-days, warmer than ' + Math.round(d.pdd_percentile) + '% of ' + d.years_compared + ' years</td></tr>' +
        '<tr><td>Snow depth</td><td>' + (d.snow_signal_usable ? (d.snow_depth_m + ' m, lower than ' + Math.round(100 - d.snow_depth_percentile) + '% of years') : 'not usable here (glacier cell keeps snow all year)') + '</td></tr></table>' +
        '<p class="note">' + d.basis + ' ' + d.caution + '</p>';
    }).catch(e => { box.innerHTML = '<p class="note">Failed: ' + e + '</p>'; });
}

let glofLakePoint = null, glofPickingLake = false, glofLakeMarker = null;

function startPlaceGlofLake() {
  glofPickingLake = true;
  document.getElementById('glofLakePointNote').textContent = 'Click the lake on the map...';
  map.getCanvas().style.cursor = 'crosshair';
}
map.on('click', e => {
  if (!glofPickingLake) return;
  glofPickingLake = false; map.getCanvas().style.cursor = '';
  glofLakePoint = {lon: e.lngLat.lng, lat: e.lngLat.lat};
  if (glofLakeMarker) glofLakeMarker.remove();
  glofLakeMarker = new mapboxgl.Marker({color: '#3da0e0'}).setLngLat([glofLakePoint.lon, glofLakePoint.lat]).addTo(map);
  document.getElementById('glofLakePointNote').textContent = 'Lake at ' + glofLakePoint.lat.toFixed(4) + '°N, ' + glofLakePoint.lon.toFixed(4) + '°E';
});

function applyGlofScenario() {
  const src = document.getElementById('glofSource').value;
  const box = document.getElementById('glofBox');
  const body = {};
  if (src === 'volume') {
    const v = parseFloat(document.getElementById('glofVolumeM3').value);
    if (!v || v <= 0) { box.innerHTML = '<p class="note">Enter the lake volume.</p>'; return; }
    body.volume_m3 = v;
  } else if (src === 'area') {
    const a = parseFloat(document.getElementById('glofAreaKm2').value);
    if (!a || a <= 0) { box.innerHTML = '<p class="note">Enter the lake area.</p>'; return; }
    body.area_m2 = a * 1e6;
  } else if (src === 'hydrolakes') {
    const picker = document.getElementById('glofHydrolakesPicker');
    if (!picker.value) { box.innerHTML = '<p class="note">Find nearby lakes and pick one.</p>'; return; }
    body.hydrolakes_id = parseInt(picker.value);
  } else if (src === 'pmd') {
    const picker = document.getElementById('glofPmdPicker');
    if (!picker.value) { box.innerHTML = '<p class="note">Find nearby lakes and pick one.</p>'; return; }
    body.pmd_lake_id = parseInt(picker.value);
  } else {
    body.lake_key = src;
  }
  if (src !== 'shishper_2022') {
    body.trigger = document.getElementById('glofTrigger').value;
    if (body.trigger === 'landslide_breach') {
      body.breach_height_m = parseFloat(document.getElementById('glofBreachHeightM').value);
    }
  }
  box.innerHTML = '<p class="note">Computing...</p>';
  fetch('/glof/discharge', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(body)})
    .then(r => r.json()).then(d => {
      if (d.error) { box.innerHTML = '<p class="note">' + d.error + '</p>'; return; }
      let siteNote = '';
      let siteLat = null, siteLon = null;
      if (d.downstream_lat != null) {
        siteLat = d.downstream_lat; siteLon = d.downstream_lon;
        siteNote = '<p class="note">Draw your area around <b>' + d.downstream_lat.toFixed(3) + '&deg;N, ' + d.downstream_lon.toFixed(3) + '&deg;E</b>, then detect rivers.</p>';
      } else if (d.lake_lat != null) {
        siteLat = d.lake_lat; siteLon = d.lake_lon;
        siteNote = '<p class="note">The lake is at <b>' + d.lake_lat.toFixed(3) + '&deg;N, ' + d.lake_lon.toFixed(3) + '&deg;E</b>. Draw your area downstream of it.</p>';
      }
      if (siteLat != null) {
        siteNote += '<button class="secondary" onclick="findBasinNearGlofSite(' + siteLon + ',' + siteLat + ')">Find real basin near this site &rarr;</button><div id="glofBasinBox"></div>';
      }
      lastGlofResult = d; lastGlofLabel = (src === 'hydrolakes' ? document.getElementById('glofHydrolakesPicker').selectedOptions[0].text : (src === 'pmd' ? document.getElementById('glofPmdPicker').selectedOptions[0].text : document.getElementById('glofSource').selectedOptions[0].text));
      // release point: a point placed on the map wins; else a documented valley-floor point (curated presets, e.g.
      // Shishper -> Hassanabad), where the solver is stable; else the lake itself (SAILAB then finds the basin's spill point)
      const lake = glofLakePoint || (d.downstream_lat != null && pointInGeom(d.downstream_lon, d.downstream_lat, currentGeoJSON)
        ? {lon: d.downstream_lon, lat: d.downstream_lat} : (d.lake_lat != null ? {lon: d.lake_lon, lat: d.lake_lat} : null));
      const lakeInside = lake && pointInGeom(lake.lon, lake.lat, currentGeoJSON);
      boundaryItems = boundaryItems.filter(b => b.source !== 'glof');
      const gname = 'GLOF: ' + lastGlofLabel;
      const afterPush = (hy) => {
        renderBoundaryList();
        const hyNote = hy ? '<p class="note">Released at the lake as a breach hydrograph: peak after ' + hy.time_to_peak_hr.toFixed(2) + ' h (' + hy.rise_basis + '), lake empty after ' + hy.duration_hr.toFixed(1) + ' h; volume conserved (' + Math.round(hy.volume_check_m3).toLocaleString() + ' m&sup3;).</p>' +
          '<button class="primary" style="margin-top:6px;" onclick="simulateOutburst()">Simulate outburst flood</button>'
          : '<p class="note">' + (lake ? 'The lake is outside the drawn area: draw the area so it contains the lake to release the water there, ' : 'Place the lake on the map to release the water at the lake, ') + 'or site the inflow on an edge below.</p>';
        box.innerHTML = '<div class="stat-row"><span>Peak discharge</span><span>' + d.peak_discharge_m3s + ' m&sup3;/s</span></div>' +
          '<div class="stat-row"><span>Volume used</span><span>' + Math.round(d.volume_m3).toLocaleString() + ' m&sup3;</span></div>' +
          renderGlofBand(d.empirical_band) + hyNote + siteNote +
          '<button class="secondary" onclick="useGlofDischargeInTier2(' + d.peak_discharge_m3s + ')">Preview instant extent</button>' +
          '<button class="secondary" style="margin-top:6px;" onclick="downloadGlofPdf()">Export PDF summary</button>';
      };
      if (lakeInside) {
        fetch('/glof/outburst-hydrograph', {method:'POST', headers:{'Content-Type':'application/json'},
          body: JSON.stringify({volume_m3: d.volume_m3, peak_m3s: d.peak_discharge_m3s, breach_height_m: body.breach_height_m || null})})
          .then(r => r.json()).then(hy => {
            if (hy.error) { box.innerHTML = '<p class="note">' + hy.error + '</p>'; return; }
            boundaryItems.push({id: boundaryIdSeq++, type: 'inflow', edge: 'P', lon: lake.lon, lat: lake.lat, pos_pct: null, width_m: 30,
              peak_m3s: d.peak_discharge_m3s, duration_hr: hy.duration_hr, rise_frac: null, series: {times_hr: hy.times_hr, q_m3s: hy.q_m3s},
              name: gname, source: 'glof', included: true, note: 'released at the lake'});
            afterPush(hy);
          });
        return;
      }
      boundaryItems.push({
        id: boundaryIdSeq++, type: 'inflow', edge: 'N', lon: null, lat: null, pos_pct: 50,
        width_m: 30, peak_m3s: d.peak_discharge_m3s, duration_hr: d.suggested_duration_hr,
        rise_frac: d.suggested_rise_frac, name: gname,
        source: 'glof', included: true, note: 'edit edge/position below to site it, or use "Detect all rivers automatically"',
      });
      afterPush(null);
      return;
      box.innerHTML =
        '<div class="stat-row"><span>Peak discharge</span><span>' + d.peak_discharge_m3s + ' m&sup3;/s</span></div>' +
        '<div class="stat-row"><span>Volume used</span><span>' + Math.round(d.volume_m3).toLocaleString() + ' m&sup3;</span></div>' +
        renderGlofBand(d.empirical_band) +
        siteNote +
        '<p class="note">Added to Boundary conditions.</p>' +
        '<button class="secondary" onclick="useGlofDischargeInTier2(' + d.peak_discharge_m3s + ')">Preview instant extent</button>' +
        '<button class="secondary" style="margin-top:6px;" onclick="downloadGlofPdf()">Export PDF summary</button>';
    });
}

function useGlofDischargeInTier2(dischargeM3s) {
  document.getElementById('instantDischarge').value = dischargeM3s;
  if (instantFloodLibrary && instantFloodLibrary.length) {
    const slider = document.getElementById('instantDischargeSlider');
    slider.value = Math.log10(Math.max(dischargeM3s, instantFloodLibrary[0].discharge_m3s));
  }
  showTier(2);
  syncInstantDischargeSlider('number');
  runInstantFlood();
}

function findBasinNearGlofSite(lon, lat) {
  const box = document.getElementById('glofBasinBox');
  box.innerHTML = '<p class="note">Searching real HydroSHEDS basins near this site...</p>';
  fetch('/basins/nearest?lon=' + encodeURIComponent(lon) + '&lat=' + encodeURIComponent(lat) + '&n=3')
    .then(r => r.json()).then(d => {
      if (d.error) { box.innerHTML = '<p class="note">' + d.error + '</p>'; return; }
      if (!d.results.length) { box.innerHTML = '<p class="note">No real basin data available.</p>'; return; }
      box.innerHTML = d.results.map((r, i) =>
        '<div class="stat-row" style="align-items:center;"><span>' + (i + 1) + '. HYBAS ' + r.hybas_id +
        ' (' + r.distance_km + 'km away, ' + r.area_km2.toFixed(1) + ' km&sup2;)</span>' +
        '<span><button class="secondary" style="padding:3px 7px;margin-left:6px;" onclick="useBasinAsAOI(' + r.hybas_id + ')">Use as AOI</button></span></div>'
      ).join('');
    });
}

function previewGlofFromGlacier(lakeKey) {
  const details = document.getElementById('glofDetails');
  details.open = true;
  document.getElementById('glofSource').value = lakeKey;
  updateGlofInputs();
  applyGlofScenario();
  details.scrollIntoView({behavior: 'smooth', block: 'start'});
}

map.on('draw.create', onDrawChange);
map.on('draw.update', onDrawChange);
let drawDebounceTimer = null;
