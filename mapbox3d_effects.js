// Look & effects for the Mapbox 3D flood viewer. Visual only: nothing here touches flood results.
// Uses globals from mapbox3d_app.js (map, ui, DATA, W, glWater, BUILDING_DRY, resetView, $).
(function () {
  const fx = {tod: 13, sunPlay: false, tour: false, atmo: true, stars: true, rays: false, weather: 'model',
              ao: true, bloom: true, outline: false, refl: false};
  const lat = DATA.center[1] * Math.PI / 180;
  const doy = (() => { const d = (W && W.startTimeIso) ? new Date(W.startTimeIso) : new Date();
    return Math.floor((d - new Date(d.getFullYear(), 0, 0)) / 864e5); })();
  const clamp = (x, a, b) => Math.max(a, Math.min(b, x)), mix = (a, b, t) => a + (b - a) * t;
  const mixC = (a, b, t) => a.map((v, i) => mix(v, b[i], t));
  const hex = (c) => '#' + c.map(v => Math.round(clamp(v, 0, 1) * 255).toString(16).padStart(2, '0')).join('');
  const WD = ['coalesce', ['feature-state', 'wd'], 0];
  const WET = ['>', WD, 0];
  const H = ['*', ['get', 'height_m'], 2];          // same 2x height the building layer uses

  // Sun position for the area's latitude and the event's day of year; slider = local solar time.
  function sunPos(tod) {
    const dec = 23.44 * Math.PI / 180 * Math.sin(2 * Math.PI * (284 + doy) / 365), h = (tod - 12) * 15 * Math.PI / 180;
    const alt = Math.asin(Math.sin(lat) * Math.sin(dec) + Math.cos(lat) * Math.cos(dec) * Math.cos(h));
    const az = Math.atan2(Math.sin(h), Math.cos(h) * Math.sin(lat) - Math.tan(dec) * Math.cos(lat)) + Math.PI;
    return {alt: alt * 180 / Math.PI, az: (az * 180 / Math.PI + 360) % 360};
  }
  function look() {
    const s = sunPos(fx.tod), a = s.alt;
    const day = clamp((a + 4) / 14, 0, 1), golden = clamp(1 - Math.abs(a - 3) / 9, 0, 1) * (a > -5 ? 1 : 0);
    const night = clamp((-a - 2) / 8, 0, 1);
    return {sun: s, moon: {az: (s.az + 180) % 360, alt: -a * 0.85}, day, golden, night,
      sky: mixC(mixC([0.05, 0.07, 0.14], [0.55, 0.72, 0.92], day), [0.95, 0.62, 0.38], golden * 0.6),
      fog: mixC(mixC([0.04, 0.05, 0.09], [0.82, 0.86, 0.9], day), [0.96, 0.7, 0.5], golden * 0.55),
      high: mixC(mixC([0.02, 0.03, 0.08], [0.33, 0.55, 0.85], day), [0.55, 0.42, 0.62], golden * 0.5),
      sunCol: mixC([1, 0.98, 0.92], [1, 0.62, 0.32], golden)};
  }

  let lastKey = '';
  function applyLook(force) {
    const L = look(), key = [fx.tod.toFixed(2), fx.atmo, fx.stars, fx.ao, fx.bloom, fx.outline, fx.refl, ui.styleKey, ui.buildingsOn].join('|');
    $('todOut').textContent = String(Math.floor(fx.tod)).padStart(2, '0') + ':' + String(Math.floor((fx.tod % 1) * 60)).padStart(2, '0');
    $('fxSummary').textContent = (L.night > 0.5 ? 'Night' : L.golden > 0.5 ? 'Golden hour' : L.day > 0.5 ? 'Day' : 'Twilight') + ' · ' + $('todOut').textContent;
    if (!force && key === lastKey) return L; lastKey = key;
    if (!map.isStyleLoaded()) { lastKey = ''; return L; }
    const s = L.sun, lit = s.alt > -2 ? s : L.moon;
    try {
      const sunI = clamp((s.alt + 2) / 20, 0, 1) * 0.75, moonI = L.night * 0.18;
      map.setLights([
        {id: 'ambient', type: 'ambient', properties: {color: hex(mixC([0.25, 0.3, 0.5], [1, 1, 1], L.day)), intensity: mix(0.22, 0.5, L.day)}},
        {id: 'sun', type: 'directional', properties: {direction: [lit.az, clamp(90 - lit.alt, 0, 90)], color: hex(s.alt > -2 ? L.sunCol : [0.6, 0.7, 1]),
          intensity: Math.max(sunI, moonI), 'cast-shadows': true, 'shadow-intensity': 0.65 * clamp(sunI * 2, 0.2, 1)}}]);
    } catch (e) {}
    if (map.getLayer('sky')) {
      map.setLayoutProperty('sky', 'visibility', fx.atmo ? 'visible' : 'none');
      try {
        map.setPaintProperty('sky', 'sky-atmosphere-sun', [s.az, clamp(90 - s.alt, 0, 180)]);
        map.setPaintProperty('sky', 'sky-atmosphere-sun-intensity', mix(1, 12, L.day));
        map.setPaintProperty('sky', 'sky-atmosphere-color', hex(mixC([0.02, 0.03, 0.08], [0.55, 0.75, 1], L.day)));
      } catch (e) {}
    }
    try {
      map.setFog(fx.atmo ? {range: [0.8, 9], color: hex(L.fog), 'high-color': hex(L.high), 'horizon-blend': 0.12,
        'space-color': hex(mixC([0.0, 0.0, 0.03], [0.35, 0.55, 0.85], L.day)), 'star-intensity': fx.stars ? 0.75 * L.night : 0} : null);
    } catch (e) {}
    if (map.getLayer('buildings-layer')) {
      map.setPaintProperty('buildings-layer', 'fill-extrusion-ambient-occlusion-intensity', fx.ao ? 0.85 : 0);
      map.setPaintProperty('buildings-layer', 'fill-extrusion-ambient-occlusion-radius', fx.ao ? 9 : 0);
      // Wet look: the part of each building below the current water level is a separate dark, water-soaked block,
      // and the dry part starts at the waterline, so the walls show a waterline that rises and falls with the flood.
      map.setPaintProperty('buildings-layer', 'fill-extrusion-base', fx.bloom ? ['case', WET, ['min', ['+', ['*', WD, 2], 0.5], H], 0] : 0);
      if (!map.getLayer('buildings-wet')) {
        map.addLayer({id: 'buildings-wet', type: 'fill-extrusion', source: 'buildings', paint: {
          'fill-extrusion-color': ['interpolate', ['linear'], WD, 0, '#2b5576', 1, '#1d4262', 3, '#0f2a44'],
          'fill-extrusion-height': ['min', ['*', WD, 2], H], 'fill-extrusion-base': 0, 'fill-extrusion-opacity': 0.97,
          'fill-extrusion-vertical-gradient': true}}, 'buildings-layer');
        map.addLayer({id: 'buildings-wetline', type: 'fill-extrusion', source: 'buildings', paint: {
          'fill-extrusion-color': '#d4f0ff', 'fill-extrusion-opacity': 0.97,
          'fill-extrusion-base': ['min', ['*', WD, 2], H], 'fill-extrusion-height': ['case', WET, ['min', ['+', ['*', WD, 2], 0.5], H], 0]}}, 'buildings-layer');
        map.addLayer({id: 'buildings-glow', type: 'line', source: 'buildings', paint: {'line-color': ['coalesce', ['feature-state', 'color'], BUILDING_DRY],
          'line-width': 26, 'line-blur': 20, 'line-opacity': ['case', WET, 0.8, 0]}}, 'buildings-wet');
        map.addLayer({id: 'buildings-outline', type: 'line', source: 'buildings', paint: {'line-color': ['case', WET, ['coalesce', ['feature-state', 'color'], '#fff'], '#ffffff'],
          'line-width': ['case', WET, 2.2, 1], 'line-opacity': 0.9}});
      }
      map.setLayoutProperty('buildings-wet', 'visibility', fx.bloom && ui.buildingsOn ? 'visible' : 'none');
      map.setLayoutProperty('buildings-glow', 'visibility', fx.bloom && ui.buildingsOn ? 'visible' : 'none');
      map.setLayoutProperty('buildings-wetline', 'visibility', fx.bloom && ui.buildingsOn ? 'visible' : 'none');
      map.setLayoutProperty('buildings-outline', 'visibility', fx.outline && ui.buildingsOn ? 'visible' : 'none');
    }
    if (glWater && glWater.setLook) {
      const r = lit.az * Math.PI / 180, e = Math.max(lit.alt, 3) * Math.PI / 180;
      glWater.setLook([Math.sin(r) * Math.cos(e), -Math.cos(r) * Math.cos(e), Math.sin(e)], L.sky, mix(0.32, 1, L.day), fx.refl ? 1 : 0);
    }
    return L;
  }

  function applyFilter() { map.getCanvas().style.filter = (fx.weather === 'rain' || fx.weather === 'snow') ? 'brightness(0.82) contrast(0.95)' : 'none'; }

  // ---- screen position of a sky direction (approximate; may lie off screen) ----
  const cv = $('fxCanvas'), ctx = cv.getContext('2d');
  function resize() { cv.width = window.innerWidth; cv.height = window.innerHeight; }
  window.addEventListener('resize', resize); resize();
  function project(az, alt) {
    const Wd = cv.width, Hd = cv.height, fovV = (map.transform && map.transform.fov ? map.transform.fov : 36.87) * Math.PI / 180;
    const fovH = 2 * Math.atan(Math.tan(fovV / 2) * Wd / Hd);
    const rel = (((az - map.getBearing()) % 360) + 540) % 360 - 180;
    const dy = clamp(alt - (map.getPitch() - 90), -85, 85) * Math.PI / 180;
    return {x: Wd / 2 + Math.tan(clamp(rel, -85, 85) * Math.PI / 180) / Math.tan(fovH / 2) * Wd / 2,
            y: Hd / 2 - Math.tan(dy) / Math.tan(fovV / 2) * Hd / 2, behind: Math.abs(rel) > 100};
  }

  const flakes = Array.from({length: 700}, () => ({x: Math.random(), y: Math.random(), s: 0.5 + Math.random(), p: Math.random() * 6.3}));
  const CITIES = [['Lahore', 74.3436, 31.5497], ['Karachi', 67.0011, 24.8607], ['Islamabad', 73.0479, 33.6844],
                  ['Peshawar', 71.5249, 34.0151], ['Quetta', 66.9750, 30.1798], ['Multan', 71.5249, 30.1575]];
  let tourIdx = 0;
  function tourNext() {
    if (!fx.tour) return; const c = CITIES[tourIdx++ % CITIES.length];
    $('fxTour').textContent = '■ ' + c[0];
    map.flyTo({center: [c[1], c[2]], zoom: 15.2, pitch: 68, bearing: (tourIdx * 47) % 360, duration: 7000, essential: true});
    map.once('moveend', () => setTimeout(tourNext, 2500));
  }

  const t0 = performance.now();
  function frame(now, dt) {
    if (fx.sunPlay) { fx.tod = (fx.tod + dt * 1.0) % 24; $('todSlider').value = fx.tod; }
    const L = applyLook(false), Wd = cv.width, Hd = cv.height, t = (now - t0) / 1000;
    ctx.clearRect(0, 0, Wd, Hd);
    if (fx.stars && L.night > 0.2 && L.moon.alt > 2) {
      const p = project(L.moon.az, L.moon.alt);
      if (!p.behind && p.x > -40 && p.x < Wd + 40 && p.y > -40 && p.y < Hd) {
        const r = 16, g = ctx.createRadialGradient(p.x, p.y, r * 0.6, p.x, p.y, r * 5);
        g.addColorStop(0, 'rgba(220,230,255,0.35)'); g.addColorStop(1, 'rgba(220,230,255,0)'); ctx.fillStyle = g; ctx.beginPath(); ctx.arc(p.x, p.y, r * 5, 0, 7); ctx.fill();
        ctx.fillStyle = 'rgba(240,242,250,' + (0.95 * L.night).toFixed(2) + ')'; ctx.beginPath(); ctx.arc(p.x, p.y, r, 0, 7); ctx.fill();
      }
    }
    // Light shafts from the sun. In a tilted map view the sun is usually above the top edge or behind the camera,
    // so the source is pulled to the nearest point just outside the screen and the shafts fan in from there.
    if (fx.rays && L.sun.alt > -3) {
      const p0 = project(L.sun.az, L.sun.alt);
      const p = p0.behind ? {x: Wd / 2, y: -Hd * 0.35} : {x: clamp(p0.x, -Wd * 0.2, Wd * 1.2), y: clamp(p0.y, -Hd * 0.35, Hd * 0.5)};
      const strength = clamp((L.sun.alt + 3) / 8, 0, 1) * (p0.behind ? 0.6 : 1) * (L.golden > 0.3 ? 1.3 : 1);
      const col = L.sunCol.map(v => Math.round(v * 255)).join(','), R = Math.hypot(Wd, Hd) * 1.2;
      ctx.save(); ctx.globalCompositeOperation = 'lighter';
      const g = ctx.createRadialGradient(p.x, p.y, 0, p.x, p.y, R * 0.75);
      g.addColorStop(0, 'rgba(' + col + ',' + (0.55 * strength).toFixed(2) + ')'); g.addColorStop(0.25, 'rgba(' + col + ',' + (0.16 * strength).toFixed(2) + ')');
      g.addColorStop(1, 'rgba(' + col + ',0)'); ctx.fillStyle = g; ctx.fillRect(0, 0, Wd, Hd);
      for (let i = 0; i < 28; i++) {
        const a = i / 28 * Math.PI * 2 + 0.11 * Math.sin(i * 12.9898) + Math.sin(t * 0.15 + i) * 0.03;
        const w = 0.016 + 0.028 * (0.5 + 0.5 * Math.sin(i * 7.31 + t * 0.4));
        const gg = ctx.createRadialGradient(p.x, p.y, 0, p.x, p.y, R);
        gg.addColorStop(0, 'rgba(' + col + ',' + (0.3 * strength).toFixed(2) + ')'); gg.addColorStop(0.6, 'rgba(' + col + ',' + (0.08 * strength).toFixed(2) + ')');
        gg.addColorStop(1, 'rgba(' + col + ',0)');
        ctx.fillStyle = gg; ctx.beginPath(); ctx.moveTo(p.x, p.y); ctx.arc(p.x, p.y, R, a - w, a + w); ctx.closePath(); ctx.fill();
      }
      ctx.restore();
    }
    if (fx.weather === 'snow' || fx.weather === 'rain') {
      const snow = fx.weather === 'snow'; ctx.save();
      ctx.strokeStyle = 'rgba(205,225,240,0.55)'; ctx.fillStyle = 'rgba(255,255,255,0.85)'; ctx.lineWidth = 1.3; ctx.lineCap = 'round';
      for (const f of flakes) {
        f.y += dt * (snow ? 0.06 + 0.05 * f.s : 1.4 + 0.6 * f.s); f.x += dt * (snow ? 0.02 * Math.sin(t + f.p) : -0.08);
        if (f.y > 1) { f.y -= 1; f.x = Math.random(); } if (f.x < 0) f.x += 1; if (f.x > 1) f.x -= 1;
        const x = f.x * Wd, y = f.y * Hd;
        if (snow) { ctx.beginPath(); ctx.arc(x, y, 1.2 + 1.6 * f.s, 0, 7); ctx.fill(); }
        else { ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x - 3, y + 14 + 10 * f.s); ctx.stroke(); }
      }
      ctx.restore();
    }
    if (recCanvas) composite(recCanvas);
  }

  let outCanvas = null, recCanvas = null;
  function composite(target) {
    const src = map.getCanvas(), Wd = src.width, Hd = src.height;
    const out = target || (outCanvas = outCanvas || document.createElement('canvas'));
    if (out.width !== Wd || out.height !== Hd) { out.width = Wd; out.height = Hd; }
    const g = out.getContext('2d'); g.save(); g.filter = src.style.filter || 'none'; g.drawImage(src, 0, 0); g.restore();
    g.drawImage(cv, 0, 0, Wd, Hd);
    const rc = document.getElementById('rainCanvas'); if (rc) g.drawImage(rc, 0, 0, Wd, Hd);
    return out;
  }

  const pill = (id, key, after) => $(id).addEventListener('click', (e) => { fx[key] = !fx[key]; e.currentTarget.classList.toggle('on', fx[key]); lastKey = ''; if (after) after(); });
  pill('fxAtmo', 'atmo'); pill('fxStars', 'stars'); pill('fxRays', 'rays');
  pill('fxAO', 'ao'); pill('fxBloom', 'bloom'); pill('fxOutline', 'outline'); pill('fxRefl', 'refl');
  pill('fxSunPlay', 'sunPlay', () => { $('fxSunPlay').innerHTML = fx.sunPlay ? '&#10074;&#10074; Pause sun' : '&#9654; Play sun'; });
  pill('fxTour', 'tour', () => { if (fx.tour) { tourIdx = 0; tourNext(); } else { $('fxTour').textContent = 'Fly between cities'; map.stop(); resetView(); } });
  $('todSlider').addEventListener('input', (e) => { fx.tod = parseFloat(e.target.value); });
  $('fxWeather').addEventListener('change', (e) => {
    fx.weather = e.target.value; applyFilter();
    ui.rainOn = fx.weather === 'model'; const rb = $('rainBtn'); if (rb) rb.classList.toggle('on', ui.rainOn);
  });
  if (!W) $('fxRefl').style.display = 'none';
  if (!DATA.buildings.features.length) ['fxAO', 'fxBloom', 'fxOutline'].forEach(id => $(id).style.display = 'none');

  window.FX = {
    frame, composite: () => composite(null),
    onSceneAdded() { lastKey = ''; applyFilter(); },
    startRecordingCanvas() { recCanvas = document.createElement('canvas'); composite(recCanvas); return recCanvas; },
    stopRecordingCanvas() { recCanvas = null; },
  };
  $('todOut').textContent = '13:00';
})();
