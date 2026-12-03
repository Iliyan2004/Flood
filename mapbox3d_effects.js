// Look & effects for the Mapbox 3D flood viewer. Visual only: nothing here touches flood results.
// Uses globals from mapbox3d_app.js (map, ui, DATA, W, glWater, MAXD_ARR, BUILDING_DRY, resetView, $).
(function () {
  const svgNS = 'http://www.w3.org/2000/svg';
  // Colour-grading "LUTs" as SVG colour matrices (usable by CSS filter and canvas ctx.filter alike).
  const LUTS = {
    warm:   {m: '1.08 0.06 0 0 0.02  0.02 1.0 0.02 0 0.01  0 0.04 0.84 0 0  0 0 0 1 0', extra: 'contrast(1.05)'},
    teal:   {m: '1.18 0.08 -0.16 0 0.01  -0.02 1.04 0.04 0 0  -0.12 0.12 1.16 0 0.03  0 0 0 1 0', extra: 'contrast(1.1) saturate(1.1)'},
    bleach: {m: '0.58 0.33 0.05 0 0  0.13 0.79 0.05 0 0  0.13 0.33 0.5 0 0  0 0 0 1 0', extra: 'contrast(1.25)'},
    noir:   {m: '0.25 0.6 0.1 0 -0.02  0.25 0.62 0.1 0 0  0.3 0.65 0.2 0 0.04  0 0 0 1 0', extra: 'contrast(1.22) brightness(0.95)'},
    vivid:  {m: '1 0 0 0 0  0 1 0 0 0  0 0 1 0 0  0 0 0 1 0', extra: 'saturate(1.45) contrast(1.08)'},
  };
  const svg = document.createElementNS(svgNS, 'svg'); svg.setAttribute('width', 0); svg.setAttribute('height', 0);
  svg.style.position = 'absolute';
  for (const k in LUTS) {
    const f = document.createElementNS(svgNS, 'filter'); f.id = 'lut-' + k; f.setAttribute('color-interpolation-filters', 'sRGB');
    const cm = document.createElementNS(svgNS, 'feColorMatrix'); cm.setAttribute('type', 'matrix'); cm.setAttribute('values', LUTS[k].m);
    f.appendChild(cm); svg.appendChild(f);
  }
  document.body.appendChild(svg);

  const fx = {tod: 13, sunPlay: false, tour: false, atmo: true, stars: true, clouds: false, rays: false, weather: 'model',
              ao: true, neon: false, bloom: false, outline: false, refl: false, lut: 'none', dof: false, focus: 58, under: false};
  const lat = DATA.center[1] * Math.PI / 180;
  const doy = (() => { const d = (W && W.startTimeIso) ? new Date(W.startTimeIso) : new Date();
    return Math.floor((d - new Date(d.getFullYear(), 0, 0)) / 864e5); })();
  const clamp = (x, a, b) => Math.max(a, Math.min(b, x)), mix = (a, b, t) => a + (b - a) * t;
  const mixC = (a, b, t) => a.map((v, i) => mix(v, b[i], t));
  const hex = (c) => '#' + c.map(v => Math.round(clamp(v, 0, 1) * 255).toString(16).padStart(2, '0')).join('');

  // Sun position for the area's latitude and the event's day of year; slider = local solar time.
  function sunPos(tod) {
    const dec = 23.44 * Math.PI / 180 * Math.sin(2 * Math.PI * (284 + doy) / 365), H = (tod - 12) * 15 * Math.PI / 180;
    const alt = Math.asin(Math.sin(lat) * Math.sin(dec) + Math.cos(lat) * Math.cos(dec) * Math.cos(H));
    let az = Math.atan2(Math.sin(H), Math.cos(H) * Math.sin(lat) - Math.tan(dec) * Math.cos(lat)) + Math.PI;
    return {alt: alt * 180 / Math.PI, az: (az * 180 / Math.PI + 360) % 360};
  }
  function look() {
    const s = sunPos(fx.tod), a = s.alt;
    const day = clamp((a + 4) / 14, 0, 1), golden = clamp(1 - Math.abs(a - 3) / 9, 0, 1) * (a > -5 ? 1 : 0);
    const night = clamp((-a - 2) / 8, 0, 1);
    const moon = {az: (s.az + 180) % 360, alt: -a * 0.85};
    return {sun: s, moon, day, golden, night,
      sky: mixC(mixC([0.05, 0.07, 0.14], [0.55, 0.72, 0.92], day), [0.95, 0.62, 0.38], golden * 0.6),
      fog: mixC(mixC([0.04, 0.05, 0.09], [0.82, 0.86, 0.9], day), [0.96, 0.7, 0.5], golden * 0.55),
      high: mixC(mixC([0.02, 0.03, 0.08], [0.33, 0.55, 0.85], day), [0.55, 0.42, 0.62], golden * 0.5),
      sunCol: mixC([1, 0.98, 0.92], [1, 0.62, 0.32], golden)};
  }

  let lastKey = '';
  function applyLook(force) {
    const L = look(), key = [fx.tod.toFixed(2), fx.atmo, fx.stars, fx.neon, fx.ao, fx.bloom, fx.outline, fx.refl, ui.styleKey, ui.buildingsOn].join('|');
    $('todOut').textContent = String(Math.floor(fx.tod)).padStart(2, '0') + ':' + String(Math.floor((fx.tod % 1) * 60)).padStart(2, '0');
    $('fxSummary').textContent = (L.night > 0.5 ? 'Night' : L.golden > 0.5 ? 'Golden hour' : L.day > 0.5 ? 'Day' : 'Twilight') + ' · ' + $('todOut').textContent;
    if (!force && key === lastKey) return L; lastKey = key;
    if (!map.isStyleLoaded()) { lastKey = ''; return L; }
    const s = L.sun, lit = s.alt > -2 ? s : L.moon;
    try {
      const sunI = clamp((s.alt + 2) / 20, 0, 1) * 0.75, moonI = L.night * 0.18;
      let amb = mixC([0.25, 0.3, 0.5], [1, 1, 1], L.day), ambI = mix(0.22, 0.5, L.day), dirC = s.alt > -2 ? L.sunCol : [0.6, 0.7, 1];
      if (fx.neon) { amb = [0.62, 0.42, 1]; ambI = 0.42; dirC = [0.2, 0.95, 1]; }
      map.setLights([
        {id: 'ambient', type: 'ambient', properties: {color: hex(amb), intensity: ambI}},
        {id: 'sun', type: 'directional', properties: {direction: [lit.az, clamp(90 - lit.alt, 0, 90)], color: hex(dirC),
          intensity: fx.neon ? 0.55 : Math.max(sunI, moonI), 'cast-shadows': true, 'shadow-intensity': 0.65 * clamp(sunI * 2, 0.2, 1)}}]);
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
      const wet = ['!=', ['coalesce', ['feature-state', 'color'], BUILDING_DRY], BUILDING_DRY];
      map.setPaintProperty('buildings-layer', 'fill-extrusion-color', ['coalesce', ['feature-state', 'color'], fx.neon ? '#ffffff' : BUILDING_DRY]);
      map.setPaintProperty('buildings-layer', 'fill-extrusion-ambient-occlusion-intensity', fx.ao ? 0.85 : 0);
      map.setPaintProperty('buildings-layer', 'fill-extrusion-ambient-occlusion-radius', fx.ao ? 9 : 0);
      try { map.setPaintProperty('buildings-layer', 'fill-extrusion-emissive-strength', fx.neon ? 0.15 : 0); } catch (e) {}
      if (!map.getLayer('buildings-glow')) {
        map.addLayer({id: 'buildings-glow', type: 'line', source: 'buildings', paint: {'line-color': ['coalesce', ['feature-state', 'color'], BUILDING_DRY],
          'line-width': 16, 'line-blur': 14, 'line-opacity': ['case', wet, 0.85, 0]}}, 'buildings-layer');
        map.addLayer({id: 'buildings-outline', type: 'line', source: 'buildings', paint: {'line-color': ['case', wet, ['coalesce', ['feature-state', 'color'], '#fff'], '#ffffff'],
          'line-width': ['case', wet, 2.2, 1], 'line-opacity': 0.9}});
      }
      map.setLayoutProperty('buildings-glow', 'visibility', fx.bloom && ui.buildingsOn ? 'visible' : 'none');
      map.setLayoutProperty('buildings-outline', 'visibility', fx.outline && ui.buildingsOn ? 'visible' : 'none');
    }
    if (glWater && glWater.setLook) {
      const r = lit.az * Math.PI / 180, e = Math.max(lit.alt, 3) * Math.PI / 180;
      glWater.setLook([Math.sin(r) * Math.cos(e), -Math.cos(r) * Math.cos(e), Math.sin(e)], L.sky,
        fx.neon ? 0.85 : mix(0.32, 1, L.day), fx.refl ? 1 : 0);
    }
    return L;
  }

  // ---- map canvas filters (film look + weather) ----
  function filterString() {
    const parts = [];
    if (fx.lut !== 'none') parts.push('url(#lut-' + fx.lut + ') ' + LUTS[fx.lut].extra);
    if (fx.weather === 'rain' || fx.weather === 'snow') parts.push('brightness(0.82) contrast(0.95)');
    return parts.join(' ') || 'none';
  }
  function applyFilter() { const c = map.getCanvas(); c.style.filter = filterString(); }

  // ---- screen projection of a sky direction (approximate, ignores camera padding) ----
  const cv = $('fxCanvas'), ctx = cv.getContext('2d');
  function resize() { cv.width = window.innerWidth; cv.height = window.innerHeight; }
  window.addEventListener('resize', resize); resize();
  function project(az, alt) {
    const Wd = cv.width, Hd = cv.height, fovV = (map.transform && map.transform.fov ? map.transform.fov : 36.87) * Math.PI / 180;
    const fovH = 2 * Math.atan(Math.tan(fovV / 2) * Wd / Hd);
    const rel = (((az - map.getBearing()) % 360) + 540) % 360 - 180;
    if (Math.abs(rel) > 80) return null;
    const viewElev = map.getPitch() - 90, dy = (alt - viewElev) * Math.PI / 180;
    if (Math.abs(dy) > Math.PI / 2 - 0.05) return null;
    return {x: Wd / 2 + Math.tan(rel * Math.PI / 180) / Math.tan(fovH / 2) * Wd / 2, y: Hd / 2 - Math.tan(dy) / Math.tan(fovV / 2) * Hd / 2};
  }

  // ---- clouds: one value-noise texture, scrolled ----
  let cloudTex = null;
  function makeClouds() {
    const w = 512, h = 192, c = document.createElement('canvas'); c.width = w; c.height = h; const g = c.getContext('2d'), img = g.createImageData(w, h);
    const rnd = (x, y) => { const s = Math.sin(x * 127.1 + y * 311.7) * 43758.5453; return s - Math.floor(s); };
    const noise = (x, y, p) => { const xi = Math.floor(x), yi = Math.floor(y), xf = x - xi, yf = y - yi, u = xf * xf * (3 - 2 * xf), v = yf * yf * (3 - 2 * yf);
      const R = (a, b) => rnd(((a % p) + p) % p, b); return mix(mix(R(xi, yi), R(xi + 1, yi), u), mix(R(xi, yi + 1), R(xi + 1, yi + 1), u), v); };
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      let n = 0, a = 0.5, f = 1 / 48, p = w / 48; for (let o = 0; o < 5; o++) { n += a * noise(x * f, y * f, p); a *= 0.5; f *= 2; p *= 2; }
      const d = clamp((n - 0.48) * 3.2, 0, 1), i = (y * w + x) * 4;
      img.data[i] = img.data[i + 1] = img.data[i + 2] = 255; img.data[i + 3] = Math.round(d * 235 * Math.sin(Math.PI * y / h));
    }
    g.putImageData(img, 0, 0); return c;
  }

  // ---- particles for snow / heavy rain / underwater ----
  let flakes = [];
  function seedFlakes(n) { flakes = Array.from({length: n}, () => ({x: Math.random(), y: Math.random(), s: 0.5 + Math.random(), p: Math.random() * 6.3})); }
  seedFlakes(700);

  let deepest = null;
  function findDeepest() {
    if (deepest || !W) return deepest;
    const arr = MAXD_ARR; if (!arr) return null;
    let bi = 0; for (let i = 1; i < arr.length; i++) if (arr[i] > arr[bi]) bi = i;
    const r = Math.floor(bi / W.ncols), c = bi % W.ncols, b = DATA.bbox;
    deepest = {lon: b[0] + (c + 0.5) / W.ncols * (b[2] - b[0]), lat: b[3] - (r + 0.5) / W.nrows * (b[3] - b[1]), d: arr[bi]};
    return deepest;
  }

  const CITIES = [['Lahore', 74.3436, 31.5497], ['Karachi', 67.0011, 24.8607], ['Islamabad', 73.0479, 33.6844],
                  ['Peshawar', 71.5249, 34.0151], ['Quetta', 66.9750, 30.1798], ['Multan', 71.5249, 30.1575]];
  let tourIdx = 0;
  function tourNext() {
    if (!fx.tour) return; const c = CITIES[tourIdx++ % CITIES.length];
    $('fxTour').textContent = '■ ' + c[0];
    map.flyTo({center: [c[1], c[2]], zoom: 15.2, pitch: 68, bearing: (tourIdx * 47) % 360, duration: 7000, essential: true});
    map.once('moveend', () => setTimeout(tourNext, 2500));
  }

  // ---- per-frame drawing ----
  let t0 = performance.now();
  function frame(now, dt) {
    if (fx.sunPlay) { fx.tod = (fx.tod + dt * 1.0) % 24; $('todSlider').value = fx.tod; }
    const L = applyLook(false), Wd = cv.width, Hd = cv.height, t = (now - t0) / 1000;
    ctx.clearRect(0, 0, Wd, Hd);
    // clouds above the horizon
    if (fx.clouds) {
      if (!cloudTex) cloudTex = makeClouds();
      const hz = project(map.getBearing(), 0), top = 0, bottom = clamp(hz ? hz.y : Hd * 0.25, Hd * 0.12, Hd * 0.8);
      const shade = mixC([0.28, 0.3, 0.38], [1, 1, 1], L.day), tint = mixC(shade, [1, 0.78, 0.6], L.golden * 0.6);
      ctx.save(); ctx.globalAlpha = 0.85;
      const tw = Wd * 1.4, off = ((t * 12 + map.getBearing() * 6) % tw + tw) % tw;
      for (let k = -1; k < 2; k++) ctx.drawImage(cloudTex, k * tw - off, top, tw, bottom - top);
      ctx.globalCompositeOperation = 'source-atop'; ctx.fillStyle = hex(tint); ctx.globalAlpha = 0.55; ctx.fillRect(0, 0, Wd, bottom);
      ctx.restore();
    }
    // moon
    if (fx.stars && L.night > 0.2 && L.moon.alt > 2) {
      const p = project(L.moon.az, L.moon.alt);
      if (p) { const r = 16; const g = ctx.createRadialGradient(p.x, p.y, r * 0.6, p.x, p.y, r * 5);
        g.addColorStop(0, 'rgba(220,230,255,0.35)'); g.addColorStop(1, 'rgba(220,230,255,0)'); ctx.fillStyle = g; ctx.beginPath(); ctx.arc(p.x, p.y, r * 5, 0, 7); ctx.fill();
        ctx.fillStyle = 'rgba(240,242,250,' + (0.95 * L.night).toFixed(2) + ')'; ctx.beginPath(); ctx.arc(p.x, p.y, r, 0, 7); ctx.fill();
        ctx.fillStyle = 'rgba(170,175,190,0.35)'; [[-4, -3, 4], [5, 4, 3], [2, -7, 2.5]].forEach(c => { ctx.beginPath(); ctx.arc(p.x + c[0], p.y + c[1], c[2], 0, 7); ctx.fill(); }); }
    }
    // light shafts from the sun
    if (fx.rays && L.sun.alt > -3) {
      const p = project(L.sun.az, L.sun.alt);
      if (p) { ctx.save(); ctx.globalCompositeOperation = 'lighter'; const col = L.sunCol.map(v => Math.round(v * 255)).join(',');
        const R = Math.max(Wd, Hd) * 0.9, g = ctx.createRadialGradient(p.x, p.y, 0, p.x, p.y, R);
        g.addColorStop(0, 'rgba(' + col + ',0.45)'); g.addColorStop(0.15, 'rgba(' + col + ',0.12)'); g.addColorStop(1, 'rgba(' + col + ',0)');
        ctx.fillStyle = g; ctx.fillRect(0, 0, Wd, Hd);
        for (let i = 0; i < 18; i++) { const a = i / 18 * Math.PI * 2 + Math.sin(t * 0.2 + i) * 0.04, w = 0.035 + 0.025 * Math.sin(i * 7.3);
          const gg = ctx.createRadialGradient(p.x, p.y, 0, p.x, p.y, R); gg.addColorStop(0, 'rgba(' + col + ',0.10)'); gg.addColorStop(1, 'rgba(' + col + ',0)');
          ctx.fillStyle = gg; ctx.beginPath(); ctx.moveTo(p.x, p.y); ctx.arc(p.x, p.y, R, a - w, a + w); ctx.closePath(); ctx.fill(); }
        ctx.restore(); }
    }
    // weather particles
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
    // underwater: caustics, light beams from the surface, suspended silt
    if (fx.under) {
      ctx.save(); ctx.globalCompositeOperation = 'lighter';
      for (let i = 0; i < 6; i++) { const x = Wd * (0.15 + 0.14 * i) + Math.sin(t * 0.4 + i) * 40, g = ctx.createLinearGradient(x, 0, x + 120, Hd * 0.8);
        g.addColorStop(0, 'rgba(140,210,190,0.16)'); g.addColorStop(1, 'rgba(140,210,190,0)'); ctx.fillStyle = g;
        ctx.beginPath(); ctx.moveTo(x - 30, 0); ctx.lineTo(x + 30, 0); ctx.lineTo(x + 190, Hd * 0.85); ctx.lineTo(x + 60, Hd * 0.85); ctx.closePath(); ctx.fill(); }
      ctx.strokeStyle = 'rgba(160,230,215,0.10)'; ctx.lineWidth = 2;
      for (let k = 0; k < 40; k++) { const cx = ((k * 97) % 100) / 100 * Wd, cy = ((k * 61) % 100) / 100 * Hd * 0.5;
        ctx.beginPath(); ctx.ellipse(cx + Math.sin(t + k) * 12, cy + Math.cos(t * 0.8 + k) * 8, 30 + 10 * Math.sin(t + k * 2), 9, 0.3, 0, 7); ctx.stroke(); }
      ctx.globalCompositeOperation = 'source-over'; ctx.fillStyle = 'rgba(190,200,170,0.35)';
      for (const f of flakes.slice(0, 260)) { f.y -= dt * 0.006; f.x += dt * 0.004 * Math.sin(t + f.p); if (f.y < 0) f.y += 1;
        ctx.beginPath(); ctx.arc(((f.x % 1) + 1) % 1 * Wd, f.y * Hd, 0.8 + f.s, 0, 7); ctx.fill(); }
      ctx.restore();
    }
    if (recCanvas) composite(recCanvas);
  }

  // ---- composite everything that is on screen into one canvas (PNG / video export) ----
  let outCanvas = null, recCanvas = null;
  function composite(target) {
    const src = map.getCanvas(), Wd = src.width, Hd = src.height;
    const out = target || (outCanvas = outCanvas || document.createElement('canvas'));
    if (out.width !== Wd || out.height !== Hd) { out.width = Wd; out.height = Hd; }
    const g = out.getContext('2d'); g.save(); g.filter = filterString() === 'none' ? 'none' : filterString();
    g.drawImage(src, 0, 0); g.restore();
    if (fx.dof) {
      const tmp = document.createElement('canvas'); tmp.width = Wd; tmp.height = Hd; const tg = tmp.getContext('2d');
      tg.filter = 'blur(' + Math.round(5 * Wd / window.innerWidth) + 'px)'; tg.drawImage(out, 0, 0); tg.filter = 'none';
      const f = fx.focus / 100, m = tg.createLinearGradient(0, 0, 0, Hd);
      m.addColorStop(0, '#000'); m.addColorStop(clamp(f - 0.22, 0, 1), '#000'); m.addColorStop(f, 'rgba(0,0,0,0)');
      m.addColorStop(clamp(f + 0.08, 0, 1), 'rgba(0,0,0,0)'); m.addColorStop(clamp(f + 0.32, 0, 1), '#000'); m.addColorStop(1, '#000');
      tg.globalCompositeOperation = 'destination-in'; tg.fillStyle = m; tg.fillRect(0, 0, Wd, Hd); g.drawImage(tmp, 0, 0);
    }
    if (fx.under) { const r = g.createRadialGradient(Wd / 2, Hd * 0.3, 0, Wd / 2, Hd * 0.3, Math.max(Wd, Hd) * 0.75);
      r.addColorStop(0, 'rgba(60,120,110,0.2)'); r.addColorStop(0.7, 'rgba(14,48,52,0.62)'); r.addColorStop(1, 'rgba(6,22,26,0.85)'); g.fillStyle = r; g.fillRect(0, 0, Wd, Hd); }
    g.drawImage(cv, 0, 0, Wd, Hd);
    const rc = document.getElementById('rainCanvas'); if (rc) g.drawImage(rc, 0, 0, Wd, Hd);
    return out;
  }

  function setDof() {
    $('dofTop').style.display = $('dofBot').style.display = fx.dof ? 'block' : 'none';
    $('dofTop').style.height = clamp(fx.focus - 4, 0, 100) + '%'; $('dofBot').style.height = clamp(100 - fx.focus - 8, 0, 100) + '%';
    $('focusRow').style.display = fx.dof ? 'grid' : 'none'; $('focusOut').textContent = fx.focus + '%';
  }

  // ---- wiring ----
  const pill = (id, key, after) => $(id).addEventListener('click', (e) => { fx[key] = !fx[key]; e.currentTarget.classList.toggle('on', fx[key]); lastKey = ''; if (after) after(); });
  pill('fxAtmo', 'atmo'); pill('fxStars', 'stars'); pill('fxClouds', 'clouds'); pill('fxRays', 'rays');
  pill('fxAO', 'ao'); pill('fxNeon', 'neon'); pill('fxBloom', 'bloom'); pill('fxOutline', 'outline'); pill('fxRefl', 'refl');
  pill('fxDof', 'dof', setDof);
  pill('fxUnder', 'under', () => {
    document.body.classList.toggle('underwater', fx.under);
    const d = findDeepest();
    if (fx.under && d) map.flyTo({center: [d.lon, d.lat], zoom: 18.3, pitch: 75, duration: 3500, essential: true});
    else if (!fx.under) resetView();
  });
  pill('fxSunPlay', 'sunPlay', () => { $('fxSunPlay').innerHTML = fx.sunPlay ? '&#10074;&#10074; Pause sun' : '&#9654; Play sun'; });
  pill('fxTour', 'tour', () => { if (fx.tour) { tourIdx = 0; tourNext(); } else { $('fxTour').textContent = 'Fly between cities'; map.stop(); resetView(); } });
  $('todSlider').addEventListener('input', (e) => { fx.tod = parseFloat(e.target.value); });
  $('fxLut').addEventListener('change', (e) => { fx.lut = e.target.value; applyFilter(); });
  $('fxWeather').addEventListener('change', (e) => {
    fx.weather = e.target.value; applyFilter();
    ui.rainOn = fx.weather === 'model'; const rb = $('rainBtn'); if (rb) rb.classList.toggle('on', ui.rainOn);
  });
  $('focusSlider').addEventListener('input', (e) => { fx.focus = parseInt(e.target.value); setDof(); });
  if (!W) { $('fxRefl').style.display = 'none'; $('fxUnder').style.display = 'none'; }
  if (!DATA.buildings.features.length) ['fxAO', 'fxNeon', 'fxBloom', 'fxOutline'].forEach(id => $(id).style.display = 'none');

  window.FX = {
    frame, composite: () => composite(null),
    onSceneAdded() { lastKey = ''; applyFilter(); },
    startRecordingCanvas() { recCanvas = document.createElement('canvas'); composite(recCanvas); return recCanvas; },
    stopRecordingCanvas() { recCanvas = null; },
  };
  $('todOut').textContent = '13:00';
})();
