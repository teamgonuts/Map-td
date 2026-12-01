/* Tourist Season, Level 1: Centraal Station. Press Play, watch the visitors arrive (a 15 second
 * Blender film), then hold the first canal ring. The map is the real one, drawn tilted in 3D by
 * MapLibre GL from OpenFreeMap tiles; routes and build spots are baked by tools/bake-level.mjs.
 * Prototype code. Local coordinates are metres around the level centre: +x east, +z south. */
(function () {
  'use strict';
  const ML = window.maplibregl, stage = document.getElementById('l1-stage');
  if (!stage) return;
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), lerp = (a, b, t) => a + (b - a) * t, rnd = n => Math.floor(Math.random() * n);
  const $ = (sel, root) => (root || stage).querySelector(sel);
  const el = (tag, cls, html) => { const e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; return e; };

  // ------------------------------------------------------------------ cast and numbers
  const SPR = 'sprites/tourist/';
  const TOWERS = {
    rapid: { name: 'Herring Cart', img: 'rapid_herring_cart', cost: 50, range: 52, rate: 0.34, dmg: 9, air: true, blurb: 'Fast. Hits gulls.' },
    slow: { name: 'Stroopwafel Stand', img: 'slow_stroopwafel_stand', cost: 70, range: 42, rate: 0, dmg: 3, air: false, blurb: 'Slows the street.' },
    knockback: { name: 'Bike Bell', img: 'knockback_bike_bell', cost: 90, range: 42, rate: 3.4, dmg: 6, air: true, blurb: 'Rings them back.' },
    sniper: { name: 'Cheese Catapult', img: 'sniper_cheese_catapult', cost: 110, range: 105, rate: 2.1, dmg: 70, air: true, blurb: 'Long range.' },
  };
  const UNITS = {
    swarm: { name: 'selfie tourists', hp: 26, speed: 21, hit: 3, bounty: 5, k: 0.8, skins: ['swarm_selfie_tourist', 'wheelie_case_dragger', 'map_reader', 'influencer', 'school_trip', 'souvenir_hawker'], quips: ['One more photo!', 'So cute!', 'Is this the Red Light?', 'Where is the I amsterdam sign?'] },
    walker: { name: 'stag partiers', hp: 85, speed: 13.5, hit: 6, bounty: 12, k: 1, skins: ['walker_stag_party', 'hen_party', 'pub_crawler', 'clog_tourist', 'backpacker', 'cheese_sampler', 'key_box_hunter'], quips: ['LADS LADS LADS', 'Where is the coffee shop?', 'WOOO'] },
    tank: { name: 'beer bikes', hp: 300, speed: 9, hit: 10, bounty: 28, armor: 0.5, k: 1.1, skins: ['tank_beer_bike', 'horse_carriage', 'bike_taxi'], quips: ['Pedal!', 'WOOOO'] },
    flyer: { name: 'chip-stealing gulls', hp: 42, speed: 27, hit: 5, bounty: 9, air: true, k: 0.85, skins: ['flyer_seagull', 'heron', 'pigeon_flock'], quips: ['MINE'] },
    boat: { name: 'canal cruises', hp: 240, speed: 13, hit: 12, bounty: 24, water: true, k: 1.35, skins: ['canal_cruise', 'pedal_boat', 'party_boat'], quips: ['Wave at the locals!'] },
    boss: { name: 'the tour guide', hp: 1500, speed: 7.5, hit: 35, bounty: 140, boss: true, k: 1.7, skins: ['boss_tour_guide'], quips: ['Follow the umbrella!', 'On your left, a real local!'] },
  };
  // per wave: how many of each, per route [Torensluis, Haarlemmersluis, Raadhuisstraat]
  const WAVES = [
    { swarm: [8, 0, 0] },
    { swarm: [8, 0, 0], walker: [0, 4, 0], note: 'A second route opens: Prins Hendrikkade.' },
    { swarm: [10, 0, 0], walker: [0, 5, 0], flyer: 3, note: 'Gulls fly straight over the roofs.' },
    { swarm: [8, 6, 0], walker: [3, 3, 0], tank: [0, 0, 2], boat: 1, note: 'Beer bikes take the Damrak. A cruise boat is on the Singel.' },
    { swarm: [10, 8, 0], walker: [4, 4, 2], tank: [0, 0, 3], flyer: 5, boat: 2 },
    { swarm: [12, 8, 6], walker: [4, 4, 4], tank: [0, 0, 2], flyer: 4, boat: 1, boss: 1, note: 'The tour guide is leading the last group down the Damrak.' },
  ];
  const HOME_QUIPS = ['TRING TRING', 'This is a bike lane.', 'Doe normaal.'];
  const P = { land: '#DCE6CC', park: '#A8D98A', wood: '#8FCB7C', water: '#7CC8EA', waterEdge: '#A9E0F5', path: '#EFE3BF', case: '#F4F1E6', minor: '#5E6877', major: '#4C5564', bridge: '#E9D6A8', dash: '#F6D56B',
    b: ['#B4553D', '#9A4435', '#C8704A', '#7A4A3A', '#D9A074'], roadText: '#FFFFFF', roadHalo: '#4C5564', waterText: '#FFFFFF', waterHalo: '#4A9CC4', tree: ['#4FAE5B', '#6CC06A', '#3F9B57'] };

  // ------------------------------------------------------------------ page furniture: poster, film, game UI
  stage.innerHTML = '';
  const mapEl = el('div', 'l1-map'), ui = el('div', 'l1-ui'), film = el('div', 'l1-film'), poster = el('div', 'l1-poster');
  poster.innerHTML = '<img src="media/centraal_poster.jpg" alt="Amsterdam Centraal Station in the late afternoon, a crowd of toy tourists pouring out of the entrance">'
    + '<div class="l1-ptext"><p class="l1-eyebrow">Tourist Season &middot; Level 1</p><h3>Centraal Station</h3><p class="l1-sub">The 09:14 just pulled in. Hold the first canal ring.</p>'
    + '<button type="button" class="l1-play" id="l1-play"><b>Play</b><small>15 second arrival, then you are in. Sound on.</small></button><p class="l1-msg" id="l1-msg" hidden></p></div>';
  film.hidden = true;
  film.innerHTML = '<video id="l1-video" playsinline preload="auto" poster="media/centraal_poster.jpg"></video><div class="l1-stills" id="l1-stills" hidden></div>'
    + '<p class="l1-cap" id="l1-cap" aria-live="polite"></p><div class="l1-title" id="l1-title" hidden><p class="l1-eyebrow">Level 1</p><h3>Centraal Station</h3><p>Hold the first canal ring.</p></div>'
    + '<button type="button" class="l1-skip" id="l1-skip">Skip</button>';
  ui.hidden = true;
  ui.innerHTML = '<div class="l1-head"><div class="l1-top"><div class="l1-hud"><div class="l1-stat l1-hp"><span>Peace <em>and quiet</em></span><b id="l1-hp">100%</b><i><i id="l1-hpbar"></i></i></div><div class="l1-stat"><span>Tips</span><b id="l1-cash">$0</b></div><div class="l1-stat"><span>Wave</span><b id="l1-wave">1/6</b></div></div>'
    + '<div class="l1-ctl"><button type="button" id="l1-speed" aria-label="Game speed">1&times;</button><button type="button" id="l1-snd" aria-pressed="true">Sound</button><button type="button" id="l1-exit" aria-label="Exit the level">&times;</button></div></div>'
    + '<div class="l1-next" id="l1-next" hidden><span id="l1-nexttext"></span><button type="button" id="l1-nextgo"></button></div></div>'
    + '<div class="l1-banner" id="l1-banner" aria-live="polite"></div><div class="l1-bubbles" id="l1-bubbles"></div>'
    + '<div class="l1-menu" id="l1-menu" role="group" aria-label="Defender" hidden><button type="button" id="l1-up"></button><button type="button" id="l1-sell"></button></div>'
    + '<div class="l1-over" id="l1-over" hidden><p class="l1-stars" id="l1-stars"></p><strong id="l1-overtitle"></strong><p id="l1-overtext"></p><div><button type="button" id="l1-again">Play again</button><button type="button" id="l1-rewatch">Watch the arrival again</button></div></div>'
    + '<div class="l1-bottom"><div class="l1-statusrow"><p class="l1-status" id="l1-status" role="status"></p><button type="button" class="l1-undo" id="l1-undo" hidden>Undo</button></div><div class="l1-tray" id="l1-tray" role="radiogroup" aria-label="Defender to place"></div>'
    + '<p class="l1-attr">&copy; OpenStreetMap contributors &middot; OpenFreeMap &copy; OpenMapTiles</p></div>';
  stage.append(mapEl, ui, film, poster);
  const video = $('#l1-video'), capEl = $('#l1-cap'), titleEl = $('#l1-title'), bannerEl = $('#l1-banner'), statusEl = $('#l1-status'), menuEl = $('#l1-menu'), nextEl = $('#l1-next'), overEl = $('#l1-over'), bubblesEl = $('#l1-bubbles'), msgEl = $('#l1-msg');
  video.src = 'media/centraal_arrival.mp4';
  if (!ML) { msgEl.hidden = false; msgEl.textContent = 'The map library did not load, so the level cannot run here.'; $('#l1-play').disabled = true; return; }

  // ------------------------------------------------------------------ state
  const G = { phase: 'poster', L: null, wave: 0, next: null, gap: 0, frozen: true, over: false, speed: 1, sel: 'rapid', menu: null, hover: null, undo: null, t: 0, hold: 0, kills: 0 };
  let map = null, mapReady = false, wantStart = false, padsDirty = true, towersDirty = true, sndOn = true, actx = null;
  const portrait = () => stage.clientHeight > stage.clientWidth * 1.1;
  const setMax = on => { stage.classList.toggle('is-max', on); document.documentElement.style.overflow = on ? 'hidden' : ''; window.MapTDHold = on; if (map) map.resize(); }; // MapTDHold pauses the other sample on the page while this one fills the screen

  // ------------------------------------------------------------------ sound: a tiny synth for the game (the film brings its own track)
  const lastS = {};
  function audio() { if (!actx) { try { actx = new (window.AudioContext || window.webkitAudioContext)(); } catch (e) { actx = null; } } if (actx && actx.state === 'suspended') actx.resume(); }
  function sfx(kind) { if (!sndOn || !actx) return; const now = actx.currentTime; if (lastS[kind] && now - lastS[kind] < 0.06) return; lastS[kind] = now;
    const S = { pew: ['square', 900, 500, 0.05, 0.012], thunk: ['triangle', 170, 60, 0.16, 0.07], pop: ['sine', 520, 940, 0.07, 0.04], coin: ['sine', 990, 1480, 0.09, 0.03], hit: ['sawtooth', 130, 60, 0.3, 0.07], build: ['sine', 440, 880, 0.12, 0.05], ring: ['sine', 1900, 1750, 0.35, 0.035], whoosh: ['sawtooth', 220, 90, 0.3, 0.025], lose: ['triangle', 300, 70, 1.0, 0.07], win: ['sine', 523, 1047, 0.5, 0.06], horn: ['sawtooth', 185, 180, 0.5, 0.04] }[kind]; if (!S) return;
    const o = actx.createOscillator(), g = actx.createGain(); o.connect(g); g.connect(actx.destination); o.type = S[0]; o.frequency.setValueAtTime(S[1], now); o.frequency.exponentialRampToValueAtTime(S[2], now + S[3]); g.gain.setValueAtTime(S[4], now); g.gain.exponentialRampToValueAtTime(0.0001, now + S[3]); o.start(now); o.stop(now + S[3] + 0.02); }

  // ------------------------------------------------------------------ the film
  const CAPS = [[0.5, 4.3, 'Amsterdam Centraal. 09:14.'], [4.9, 6.6, '“One more photo!”'], [6.7, 8.4, '“LADS. LADS. LADS.”'], [9.2, 12.9, 'They all want the same canal.']];
  let filmDone = false, stillT = null;
  function paintCaps(t) { let c = ''; for (const [a, b, text] of CAPS) if (t >= a && t < b) c = text; if (capEl.textContent !== c) capEl.textContent = c; const title = t >= 13.3; if (titleEl.hidden === title) titleEl.hidden = !title; }
  function playFilm() {
    G.phase = 'film'; filmDone = false; poster.hidden = true; film.hidden = false; ui.hidden = true; titleEl.hidden = true; capEl.textContent = ''; setMax(true); audio(); initMap();
    video.hidden = false; $('#l1-stills').hidden = true; video.muted = !sndOn; try { video.currentTime = 0; } catch (e) { /* not seekable yet */ }
    const p = video.play(); if (p && p.catch) p.catch(() => stills());
  }
  // if the film cannot play here, tell the story with four stills instead of stalling
  function stills() { if (filmDone || stillT) return; const host = $('#l1-stills'); host.hidden = false; video.hidden = true; try { video.pause(); } catch (e) { /* ignore */ } let i = 0; const times = [1, 5.5, 10, 14];
    const show = () => { if (filmDone) return; if (i >= 4) { stillT = null; endFilm(); return; } host.style.backgroundImage = 'url(media/centraal_still_' + (i + 1) + '.jpg)'; paintCaps(times[i]); i++; stillT = setTimeout(show, 1700); }; show(); }
  function endFilm() { if (filmDone) return; filmDone = true; if (stillT) { clearTimeout(stillT); stillT = null; } try { video.pause(); } catch (e) { /* ignore */ } wantStart = true; if (mapReady) startLevel(); else { capEl.textContent = 'Loading the city…'; titleEl.hidden = true; } }
  video.addEventListener('timeupdate', () => { if (G.phase === 'film') paintCaps(video.currentTime); });
  video.addEventListener('ended', endFilm); video.addEventListener('error', () => { if (G.phase === 'film') stills(); });
  $('#l1-skip').addEventListener('click', endFilm);
  $('#l1-play').addEventListener('click', playFilm);

  // ------------------------------------------------------------------ level data -> routes in local metres
  const mkRoute = pts => { const cum = [0]; for (let k = 1; k < pts.length; k++) cum.push(cum[k - 1] + Math.hypot(pts[k].x - pts[k - 1].x, pts[k].z - pts[k - 1].z)); return { pts, cum, len: cum[cum.length - 1] }; };
  function sample(rt, d) { d = clamp(d, 0, rt.len); const cum = rt.cum; let i = 1; while (i < cum.length - 1 && cum[i] < d) i++; const t = (d - cum[i - 1]) / ((cum[i] - cum[i - 1]) || 1), a = rt.pts[i - 1], b = rt.pts[i]; return { x: lerp(a.x, b.x, t), z: lerp(a.z, b.z, t) }; }
  function makeLevel(data) {
    const lat0 = data.center[0], lon0 = data.center[1], mLat = 111320, mLon = 111320 * Math.cos(lat0 * Math.PI / 180);
    const L = { data, label: data.label, ll: (x, z) => [lon0 + x / mLon, lat0 - z / mLat], xz: ([lon, lat]) => ({ x: (lon - lon0) * mLon, z: -(lat - lat0) * mLat }) };
    L.start = L.xz(data.start.ll); L.front = data.landmark ? L.xz(data.landmark.front) : L.start;
    L.lanes = data.lanes.map((l, i) => Object.assign(mkRoute(l.pts.map(L.xz)), { i, id: l.id, goal: l.goal, kind: 'road' }));
    L.boat = data.boat ? Object.assign(mkRoute(data.boat.pts.map(L.xz)), { kind: 'water', goal: 'the Singel' }) : null;
    L.air = Object.assign(mkRoute([L.front, L.lanes[0].pts[L.lanes[0].pts.length - 1]]), { kind: 'air', goal: L.lanes[0].goal });
    L.pads = data.pads.map(([lon, lat, roof, lane], id) => Object.assign(L.xz([lon, lat]), { id, roof: !!roof, lane, tower: null }));
    return Object.assign(L, { towers: [], units: [], shots: [], fx: [], lines: [], queue: [], cash: 0, hp: 100, waveT: 0 });
  }
  function planWave(w) { const L = G.L, W = WAVES[w - 1], q = [], n = {}, perLane = [0, 0, 0], hpK = 1 + (w - 1) * 0.18; let t = 0;
    const add = (type, rt, at) => { q.push({ at, type, rt, hpK }); n[type] = (n[type] || 0) + 1; if (rt.kind === 'road') perLane[rt.i]++; };
    for (const type of ['swarm', 'walker', 'tank']) (W[type] || []).forEach((c, li) => { for (let i = 0; i < c; i++) add(type, L.lanes[li], type === 'swarm' ? (t += 0.3 + Math.random() * 0.25) : type === 'walker' ? 1.5 + i * 1.5 + li : 4 + i * 2.8); });
    for (let i = 0; i < (W.flyer || 0); i++) add('flyer', L.air, 3 + i * 1.1);
    if (L.boat) for (let i = 0; i < (W.boat || 0); i++) add('boat', L.boat, 2 + i * 7);
    if (W.boss) add('boss', L.lanes[2], 7);
    q.sort((a, b) => a.at - b.at); return { w, q, n, perLane, note: W.note || '' }; }
  function startWave(early) { const L = G.L, n = G.next; if (!n || G.over) return; if (early) { const bonus = Math.round(Math.max(0, G.gap) * 2); L.cash += bonus; if (bonus) floater(L.front, '+$' + bonus); }
    G.wave = n.w; L.queue = L.queue.concat(n.q).sort((a, b) => a.at - b.at); L.waveT = 0; for (const t of L.towers) t.fresh = false; G.next = null; G.undo = null;
    banner(n.w === WAVES.length ? 'Final wave' : 'Wave ' + n.w + ' is leaving the station'); if (n.note) status(n.note, 4.5); sfx('horn'); drawStatic(); hud(); }

  // ------------------------------------------------------------------ rules
  function build(pad, type) { const L = G.L, def = TOWERS[type]; if (pad.tower || L.cash < def.cost) return null; L.cash -= def.cost; const t = { type, def, pad, cd: 0.3 + Math.random() * 0.4, range: def.range * (pad.roof ? 1.15 : 1), level: 1, spent: def.cost, dmgK: 1, fresh: true }; pad.tower = t; L.towers.push(t); padsDirty = towersDirty = true; return t; }
  const upCost = t => Math.round(t.def.cost * 0.7 * t.level), sellValue = t => (t.fresh ? t.spent : Math.round(t.spent * 0.7));
  function removeTower(t) { t.pad.tower = null; G.L.towers.splice(G.L.towers.indexOf(t), 1); padsDirty = towersDirty = true; }
  function spawn(type, rt, hpK) { const def = UNITS[type]; G.L.units.push({ type, def, rt, img: 'u/' + def.skins[type === 'swarm' || Math.random() < 0.55 ? rnd(def.skins.length) : 0], d: 0, hp: def.hp * hpK, max: def.hp * hpK, lat: def.air || def.water ? 0 : (Math.random() - 0.5) * 6, slow: 0, ph: Math.random() * 6, kb: 0, x: 0, z: 0 }); }
  function hurt(e, dmg, src) { const L = G.L; if (e.dead) return; if (e.def.armor && src === 'rapid') dmg *= e.def.armor; e.hp -= dmg; e.flash = 0.12;
    if (e.hp <= 0) { e.dead = true; L.cash += e.def.bounty; G.kills++; L.fx.push({ x: e.x, z: e.z, life: 0.45, max: 0.45, c: e.def.boss ? '#F2558A' : '#FFFFFF', r: e.def.boss ? 24 : 10 }); floater(e, '+$' + e.def.bounty); sfx(e.def.boss ? 'win' : 'pop'); hud(); } }
  function leak(e) { const L = G.L; L.hp = Math.max(0, L.hp - e.def.hit); L.fx.push({ x: e.x, z: e.z, life: 0.6, max: 0.6, c: '#C62828', r: 20 }); sfx('hit'); say(e, HOME_QUIPS, true); stage.classList.remove('is-shake'); void stage.offsetWidth; stage.classList.add('is-shake'); status('A visitor crossed at ' + e.rt.goal + '. Peace and quiet −' + e.def.hit + '%.', 2.2, true); hud(); if (L.hp <= 0 && !G.over) finish(false); }
  function step(dt) {
    const L = G.L; G.t += dt; if (G.over || G.frozen) { if (G.frozen && !G.over && G.phase === 'play') { G.hold += dt; if (G.hold > 20) unfreeze(); } return; }
    if (!L.queue.length && !L.units.length) { if (!G.next) { if (G.wave >= WAVES.length) { finish(true); return; } G.next = planWave(G.wave + 1); G.gap = G.wave ? 9 : 3; if (G.wave) { L.cash += 20 + G.wave * 5; floater(L.front, 'Wave cleared +$' + (20 + G.wave * 5)); sfx('coin'); } drawStatic(); hud(); } G.gap -= dt; if (G.gap <= 0) startWave(false); }
    if (L.queue.length) { L.waveT += dt; while (L.queue.length && L.queue[0].at <= L.waveT) { const s = L.queue.shift(); spawn(s.type, s.rt, s.hpK); } }
    for (const e of L.units) { if (e.dead) continue; const sp = e.def.speed * (e.slow > 0 ? 0.45 : 1); e.slow -= dt; if (e.flash > 0) e.flash -= dt;
      if (e.kb > 0) { const kk = Math.min(e.kb, 95 * dt); e.d = Math.max(0, e.d - kk); e.kb -= kk; } else e.d += sp * dt;
      const p = sample(e.rt, e.d), q = sample(e.rt, e.d + 3), dx = q.x - p.x, dz = q.z - p.z, Ln = Math.hypot(dx, dz) || 1, fade = clamp((e.rt.len - e.d) / 25, 0, 1) * clamp(e.d / 25, 0, 1);
      e.x = p.x - dz / Ln * e.lat * fade; e.z = p.z + dx / Ln * e.lat * fade;
      if (e.d >= e.rt.len - 0.5) { e.dead = true; leak(e); } else if (Math.random() < dt * 0.045) say(e, e.def.quips); }
    L.units = L.units.filter(e => !e.dead);
    for (const t of L.towers) { t.cd -= dt; const px = t.pad.x, pz = t.pad.z; let target = null, best = 1e9; const inRange = [];
      for (const e of L.units) { if (e.def.air && !t.def.air) continue; if (Math.hypot(e.x - px, e.z - pz) <= t.range) { inRange.push(e); const rem = e.rt.len - e.d; if (rem < best) { best = rem; target = e; } } }
      if (t.type === 'slow') { for (const e of inRange) { e.slow = 0.25; hurt(e, t.def.dmg * t.dmgK * dt, 'slow'); } t.busy = inRange.length > 0; continue; }
      if (!target || t.cd > 0) continue; t.cd = t.def.rate; t.kick = 0.18;
      if (t.type === 'rapid') { L.shots.push({ x: px, z: pz, target, dmg: t.def.dmg * t.dmgK, speed: 230 }); sfx('pew'); }
      else if (t.type === 'sniper') { L.lines.push({ a: [px, pz], b: [target.x, target.z], life: 0.16 }); hurt(target, t.def.dmg * t.dmgK, 'sniper'); L.fx.push({ x: target.x, z: target.z, life: 0.3, max: 0.3, c: '#F6D56B', r: 12 }); sfx('thunk'); }
      else { for (const e of inRange) { if (!e.def.water) e.kb = e.def.boss ? 12 : 36; hurt(e, t.def.dmg * t.dmgK, 'knockback'); } L.fx.push({ x: px, z: pz, life: 0.4, max: 0.4, c: '#FFFFFF', r: t.range, ring: true }); sfx('ring'); } }
    for (const s of L.shots) { const e = s.target; if (e.dead) { s.dead = true; continue; } const dx = e.x - s.x, dz = e.z - s.z, d = Math.hypot(dx, dz), mv = s.speed * dt; if (d <= mv + 2) { hurt(e, s.dmg, 'rapid'); s.dead = true; } else { s.x += dx / d * mv; s.z += dz / d * mv; } }
    L.shots = L.shots.filter(s => !s.dead); for (const f of L.fx) f.life -= dt; L.fx = L.fx.filter(f => f.life > 0); for (const l of L.lines) l.life -= dt; L.lines = L.lines.filter(l => l.life > 0);
  }
  function unfreeze() { if (!G.frozen) return; G.frozen = false; G.gap = 2.5; }
  function finish(won) { const L = G.L; G.over = true; closeMenu(); nextEl.hidden = true; const stars = won ? (L.hp >= 90 ? 3 : L.hp >= 50 ? 2 : 1) : 0;
    $('#l1-stars').textContent = won ? '★'.repeat(stars) + '☆'.repeat(3 - stars) : ''; $('#l1-overtitle').textContent = won ? 'The Singel holds.' : 'The canal ring is now a souvenir shop.';
    $('#l1-overtext').textContent = won ? 'Peace and quiet: ' + Math.round(L.hp) + '%. ' + G.kills + ' visitors sent home. Level 2, Dam Square, comes with the full game.' : 'They got through on wave ' + G.wave + ' of ' + WAVES.length + '. Put a Stroopwafel Stand where two routes meet and try again.';
    $('#l1-again').textContent = won ? 'Play again' : 'Try again'; overEl.hidden = false; sfx(won ? 'win' : 'lose'); status(); }
  function reset() { const L = G.L; for (const p of L.pads) p.tower = null; Object.assign(L, { towers: [], units: [], shots: [], fx: [], lines: [], queue: [], cash: 220, hp: 100, waveT: 0 });
    Object.assign(G, { wave: 0, over: false, frozen: true, undo: null, menu: null, hover: null, t: 0, hold: 0, kills: 0, next: planWave(1), gap: 3 }); padsDirty = towersDirty = true; overEl.hidden = true; menuEl.hidden = true; for (const b of bubbles.splice(0)) b.el.remove(); drawStatic(); hud(); status(); }

  // ------------------------------------------------------------------ the map: real Amsterdam, toy colours, tilted
  let tileIndex = null;
  const b64 = async url => { const r = await fetch(url); if (!r.ok) throw new Error(url + ' ' + r.status); const s = atob((await r.text()).trim()), u = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) u[i] = s.charCodeAt(i); return u.buffer; };
  if (!window.MapTDBaked) ML.addProtocol('baked', async params => { const path = params.url.slice(8); // the other sample on the page may already have registered the same reader
    try { if (path.startsWith('fonts/')) { const [, stack, range] = path.split('/'); return { data: await b64('fonts/' + decodeURIComponent(stack).split(',')[0].replace(/ /g, '_') + '/' + range + '.txt') }; }
      if (tileIndex && !tileIndex.has(path.slice(6))) return { data: new ArrayBuffer(0) }; return { data: await b64(path + '.txt') }; } catch (e) { return { data: new ArrayBuffer(0) }; } });
  const LIVE = /[?&]live=1/.test(location.search);
  const W = (...stops) => ['interpolate', ['exponential', 1.7], ['zoom'], ...stops];
  const cls = (...c) => ['in', ['get', 'class'], ['literal', c]], notTunnel = ['!=', ['get', 'brunnel'], 'tunnel'], line = ['==', ['geometry-type'], 'LineString'];
  const MAJOR = cls('motorway', 'trunk', 'primary', 'secondary', 'tertiary'), MINOR = cls('minor', 'service'), PATH = cls('path', 'pedestrian', 'track');
  const empty = () => ({ type: 'geojson', data: { type: 'FeatureCollection', features: [] } });
  const iconSize = (lo, hi) => ['interpolate', ['exponential', 1.6], ['zoom'], 13, ['*', lo * 0.7, ['get', 'k']], 14, ['*', lo, ['get', 'k']], 18.5, ['*', hi, ['get', 'k']]];
  function styleFor(idx, lat, hide) {
    const tiles = LIVE ? ['https://tiles.openfreemap.org/planet/' + idx.version + '/{z}/{x}/{y}.pbf'] : ['baked://tiles/{z}/{x}/{y}'], round = { 'line-cap': 'round', 'line-join': 'round' }, font = ['Noto Sans Regular'], bold = ['Noto Sans Bold'];
    const Lr = (id, type, layer, extra, source) => Object.assign({ id, type, source: source || 'omt', 'source-layer': layer }, extra), bcol = ['match', ['get', 'v'], 0, P.b[0], 1, P.b[1], 2, P.b[2], 3, P.b[3], P.b[4]];
    const k = 2 ** 12 * 340 / (1536 * 78271.517 * Math.cos(lat * Math.PI / 180)); // station sprite: 1536 px across 340 m of ground
    return { version: 8, glyphs: LIVE ? 'https://tiles.openfreemap.org/fonts/{fontstack}/{range}.pbf' : 'baked://fonts/{fontstack}/{range}', light: { anchor: 'viewport', position: [1.4, 210, 38], intensity: 0.5 },
      sources: { city: { type: 'vector', tiles, minzoom: idx.minzoom, maxzoom: idx.minzoom }, omt: Object.assign({ type: 'vector', tiles, minzoom: idx.minzoom + 1, maxzoom: idx.maxzoom }, LIVE ? {} : { bounds: idx.bbox }),
        lanes: empty(), ring: empty(), areas: empty(), pads: empty(), towers: empty(), units: empty(), bars: empty(), shots: empty(), tracers: empty(), fx: empty(), goals: empty(), landmark: empty(), lmkeep: empty(), lmcover: empty() },
      layers: [
        { id: 'bg', type: 'background', paint: { 'background-color': P.land } },
        Lr('c-landcover', 'fill', 'landcover', { paint: { 'fill-color': ['match', ['get', 'class'], 'wood', P.wood, P.park] } }, 'city'), Lr('c-water', 'fill', 'water', { paint: { 'fill-color': P.water } }, 'city'),
        Lr('c-road', 'line', 'transportation', { filter: ['all', line, MAJOR, notTunnel], layout: round, paint: { 'line-color': P.major, 'line-width': W(11, 0.8, 14, 4.6) } }, 'city'),
        Lr('landcover', 'fill', 'landcover', { paint: { 'fill-color': ['match', ['get', 'class'], 'wood', P.wood, P.park] } }), Lr('water', 'fill', 'water', { paint: { 'fill-color': P.water } }),
        Lr('water-edge', 'line', 'water', { minzoom: 14, paint: { 'line-color': P.waterEdge, 'line-width': 1.2 } }),
        { id: 'ring-glow', type: 'line', source: 'ring', layout: round, paint: { 'line-color': '#FFFFFF', 'line-width': W(13, 5, 16, 16, 18.5, 40), 'line-opacity': 0.34, 'line-blur': 4 } },
        Lr('tree', 'circle', 'tree', { minzoom: 14.2, paint: { 'circle-color': ['match', ['get', 's'], 0, P.tree[0], 1, P.tree[1], P.tree[2]], 'circle-radius': ['interpolate', ['exponential', 2], ['zoom'], 14, 1.2, 16, 4.5, 18.5, 22], 'circle-pitch-alignment': 'map' } }),
        Lr('path', 'line', 'transportation', { minzoom: 14, filter: ['all', line, PATH, notTunnel], paint: { 'line-color': P.path, 'line-width': W(14, 0.6, 16, 2, 18.5, 7), 'line-dasharray': [2, 1.5] } }),
        Lr('road-minor-case', 'line', 'transportation', { minzoom: 12, filter: ['all', line, MINOR, notTunnel], layout: round, paint: { 'line-color': P.case, 'line-width': W(12, 0.8, 14, 3.4, 16, 11, 18.5, 36) } }),
        Lr('road-major-case', 'line', 'transportation', { filter: ['all', line, MAJOR, notTunnel], layout: round, paint: { 'line-color': P.case, 'line-width': W(11, 1.4, 14, 6, 16, 16, 18.5, 50) } }),
        Lr('road-minor', 'line', 'transportation', { minzoom: 12, filter: ['all', line, MINOR, notTunnel], layout: round, paint: { 'line-color': P.minor, 'line-width': W(12, 0.4, 14, 2.4, 16, 9, 18.5, 32) } }),
        Lr('road-major', 'line', 'transportation', { filter: ['all', line, MAJOR, notTunnel], layout: round, paint: { 'line-color': P.major, 'line-width': W(11, 0.8, 14, 4.6, 16, 13.5, 18.5, 45) } }),
        Lr('road-dash', 'line', 'transportation', { minzoom: 15, filter: ['all', line, MAJOR, notTunnel], paint: { 'line-color': P.dash, 'line-width': W(15, 0.8, 18.5, 3), 'line-dasharray': [5, 6] } }),
        Lr('bridge-case', 'line', 'transportation', { minzoom: 13, filter: ['all', line, ['==', ['get', 'brunnel'], 'bridge'], ['any', MAJOR, MINOR, PATH]], paint: { 'line-color': P.bridge, 'line-width': W(13, 2, 14, 5.4, 16, 14.5, 18.5, 46) } }),
        Lr('bridge', 'line', 'transportation', { minzoom: 13, filter: ['all', line, ['==', ['get', 'brunnel'], 'bridge'], ['any', MAJOR, MINOR, PATH]], paint: { 'line-color': ['case', MAJOR, P.major, P.minor], 'line-width': W(13, 0.8, 14, 2.8, 16, 10, 18.5, 34) } }),
        Lr('bld-3d', 'fill-extrusion', 'building', { minzoom: 13.5, filter: ['!', ['in', ['id'], ['literal', hide]]], paint: { 'fill-extrusion-color': bcol, 'fill-extrusion-height': ['*', 0.6, ['coalesce', ['get', 'render_height'], 10]], 'fill-extrusion-opacity': 0.92, 'fill-extrusion-vertical-gradient': true } }),
        // the landmark's neighbours that shared a map feature with it, and a platform-grey cover over its low roofs
        { id: 'lm-keep', type: 'fill-extrusion', source: 'lmkeep', minzoom: 13.5, paint: { 'fill-extrusion-color': bcol, 'fill-extrusion-height': ['*', 0.6, ['get', 'h']], 'fill-extrusion-opacity': 0.92, 'fill-extrusion-vertical-gradient': true } },
        { id: 'lm-cover', type: 'fill', source: 'lmcover', paint: { 'fill-color': '#9FB0BF', 'fill-outline-color': '#7F92A3' } },
        // routes are drawn over the low buildings, so a street is never lost behind a house
        { id: 'lane-case', type: 'line', source: 'lanes', layout: round, paint: { 'line-color': '#FFFFFF', 'line-width': W(13, 4.5, 16, 10, 18.5, 20), 'line-opacity': 0.85 } },
        { id: 'lane', type: 'line', source: 'lanes', layout: round, paint: { 'line-color': ['get', 'c'], 'line-width': W(13, 2.8, 16, 6.5, 18.5, 14), 'line-opacity': ['get', 'o'] } },
        { id: 'lane-arrow', type: 'symbol', source: 'lanes', minzoom: 14, layout: { 'symbol-placement': 'line', 'symbol-spacing': 46, 'icon-image': ['get', 'icon'], 'icon-size': ['interpolate', ['linear'], ['zoom'], 14, 0.45, 18, 0.95], 'icon-allow-overlap': true, 'icon-ignore-placement': true }, paint: { 'icon-opacity': 0.95 } },
        Lr('water-name', 'symbol', 'waterway', { minzoom: 14, layout: { 'symbol-placement': 'line', 'text-field': ['coalesce', ['get', 'name:latin'], ['get', 'name']], 'text-font': font, 'text-size': 11, 'text-letter-spacing': 0.15 }, paint: { 'text-color': P.waterText, 'text-halo-color': P.waterHalo, 'text-halo-width': 1 } }),
        Lr('road-name', 'symbol', 'transportation_name', { minzoom: 15.2, layout: { 'symbol-placement': 'line', 'text-field': ['coalesce', ['get', 'name:latin'], ['get', 'name']], 'text-font': font, 'text-size': ['interpolate', ['linear'], ['zoom'], 15, 10, 18, 14], 'text-transform': 'uppercase', 'text-letter-spacing': 0.04 }, paint: { 'text-color': P.roadText, 'text-halo-color': P.roadHalo, 'text-halo-width': 1.4 } }),
        { id: 'landmark', type: 'symbol', source: 'landmark', layout: { 'icon-image': 'place/centraal', 'icon-anchor': 'bottom', 'icon-size': ['interpolate', ['exponential', 2], ['zoom'], 12, k, 20, k * 256], 'icon-allow-overlap': true, 'icon-ignore-placement': true } },
        { id: 'area-fill', type: 'fill', source: 'areas', paint: { 'fill-color': ['get', 'c'], 'fill-opacity': ['get', 'o'] } },
        { id: 'area-line', type: 'line', source: 'areas', paint: { 'line-color': ['get', 'c'], 'line-width': 2, 'line-opacity': 0.9 } },
        { id: 'tracer', type: 'line', source: 'tracers', paint: { 'line-color': '#FFF2A8', 'line-width': 3.5 } },
        { id: 'pad', type: 'symbol', source: 'pads', minzoom: 13.5, layout: { 'icon-image': ['get', 'icon'], 'icon-size': ['interpolate', ['linear'], ['zoom'], 14, ['*', 0.17, ['get', 'k']], 15, ['*', 0.27, ['get', 'k']], 16, ['*', 0.42, ['get', 'k']], 18.5, ['*', 0.7, ['get', 'k']]], 'icon-allow-overlap': true, 'icon-ignore-placement': true } },
        // every piece stands on a round base that lies flat on the street, like a board-game token
        { id: 'tower-token', type: 'circle', source: 'towers', paint: { 'circle-pitch-alignment': 'map', 'circle-color': '#FFFFFF', 'circle-opacity': 0.95, 'circle-stroke-color': '#25824A', 'circle-stroke-width': 3, 'circle-radius': ['interpolate', ['exponential', 1.6], ['zoom'], 14, ['*', 12, ['get', 'k']], 18.5, ['*', 42, ['get', 'k']]] } },
        { id: 'unit-token', type: 'circle', source: 'units', paint: { 'circle-pitch-alignment': 'map', 'circle-color': ['get', 'tc'], 'circle-opacity': 0.9, 'circle-stroke-color': '#E5484D', 'circle-stroke-width': 2.5, 'circle-radius': ['interpolate', ['exponential', 1.6], ['zoom'], 13, ['*', 6, ['get', 'k']], 14, ['*', 9.5, ['get', 'k']], 18.5, ['*', 34, ['get', 'k']]] } },
        { id: 'tower', type: 'symbol', source: 'towers', layout: { 'icon-image': ['get', 'img'], 'icon-size': iconSize(0.125, 0.42), 'icon-anchor': 'bottom', 'icon-offset': ['get', 'off'], 'icon-allow-overlap': true, 'icon-ignore-placement': true, 'symbol-z-order': 'viewport-y' } },
        { id: 'unit', type: 'symbol', source: 'units', layout: { 'icon-image': ['get', 'img'], 'icon-size': iconSize(0.115, 0.38), 'icon-anchor': 'bottom', 'icon-offset': ['get', 'off'], 'icon-allow-overlap': true, 'icon-ignore-placement': true, 'symbol-z-order': 'viewport-y' } },
        { id: 'bar', type: 'symbol', source: 'bars', minzoom: 14, layout: { 'icon-image': ['get', 'icon'], 'icon-anchor': 'top', 'icon-offset': [0, 10], 'icon-size': 0.5, 'icon-allow-overlap': true, 'icon-ignore-placement': true } },
        { id: 'shot', type: 'circle', source: 'shots', paint: { 'circle-color': '#F2558A', 'circle-radius': 4, 'circle-stroke-color': '#fff', 'circle-stroke-width': 1.2 } },
        { id: 'fx', type: 'circle', source: 'fx', paint: { 'circle-pitch-alignment': 'map', 'circle-color': ['get', 'c'], 'circle-radius': ['get', 'r'], 'circle-opacity': ['get', 'o'] } },
        { id: 'goal', type: 'symbol', source: 'goals', layout: { 'icon-image': ['get', 'icon'], 'icon-size': ['interpolate', ['linear'], ['zoom'], 13, 0.4, 15, 0.62, 17, 0.9], 'icon-anchor': 'bottom', 'icon-allow-overlap': true, 'icon-ignore-placement': true, 'text-field': ['get', 'label'], 'text-font': bold, 'text-size': ['interpolate', ['linear'], ['zoom'], 14, 9.5, 16, 12], 'text-anchor': 'top', 'text-offset': [0, 0.25], 'text-allow-overlap': true, 'text-ignore-placement': true, 'text-letter-spacing': 0.06, 'text-max-width': 9 }, paint: { 'text-color': '#fff', 'text-halo-color': ['get', 'c'], 'text-halo-width': 3 } },
      ] };
  }
  function genImages() {
    const cv = (w, h, fn) => { const c = document.createElement('canvas'); c.width = w; c.height = h; const x = c.getContext('2d'); fn(x); return x.getImageData(0, 0, w, h); };
    const plus = (fill, ring, cross) => cv(96, 96, x => { x.fillStyle = fill; x.beginPath(); x.arc(48, 48, 41, 0, 7); x.fill(); x.lineWidth = 8; x.strokeStyle = ring; x.stroke(); x.lineCap = 'round'; x.lineWidth = 11; x.strokeStyle = cross; x.beginPath(); x.moveTo(48, 26); x.lineTo(48, 70); x.moveTo(26, 48); x.lineTo(70, 48); x.stroke(); });
    map.addImage('plus', plus('#FFFFFF', '#E23D77', '#E23D77')); map.addImage('plus-hot', plus('#E23D77', '#FFFFFF', '#FFFFFF')); map.addImage('plus-dim', plus('rgba(255,255,255,0.75)', '#9AA59D', '#9AA59D'));
    const chev = c => cv(28, 28, x => { x.fillStyle = c; x.beginPath(); x.moveTo(24, 14); x.lineTo(6, 3); x.lineTo(12, 14); x.lineTo(6, 25); x.closePath(); x.fill(); });
    map.addImage('chev', chev('#FFFFFF')); map.addImage('chev-b', chev('#E8F8FF'));
    // the thing you defend: a shield with a canal house gable on it; and the station pin
    const pin = (fill, draw) => cv(72, 84, x => { x.fillStyle = 'rgba(0,0,0,0.22)'; x.beginPath(); x.ellipse(36, 78, 16, 5, 0, 0, 7); x.fill(); x.fillStyle = fill; x.strokeStyle = '#FFFFFF'; x.lineWidth = 5; x.beginPath(); x.moveTo(8, 8); x.lineTo(64, 8); x.lineTo(64, 42); x.quadraticCurveTo(64, 64, 36, 76); x.quadraticCurveTo(8, 64, 8, 42); x.closePath(); x.fill(); x.stroke(); draw(x); });
    map.addImage('goal', pin('#25824A', x => { x.fillStyle = '#FFFFFF'; x.beginPath(); x.moveTo(24, 56); x.lineTo(24, 36); x.lineTo(29, 36); x.lineTo(29, 28); x.lineTo(33, 28); x.lineTo(33, 22); x.lineTo(39, 22); x.lineTo(39, 28); x.lineTo(43, 28); x.lineTo(43, 36); x.lineTo(48, 36); x.lineTo(48, 56); x.closePath(); x.fill(); x.fillStyle = '#25824A'; x.fillRect(33, 44, 6, 12); }));
    map.addImage('goal-hot', pin('#C62828', x => { x.fillStyle = '#FFFFFF'; x.font = '700 40px sans-serif'; x.textAlign = 'center'; x.fillText('!', 36, 54); }));
    map.addImage('station', pin('#E23D77', x => { x.fillStyle = '#FFFFFF'; x.fillRect(20, 40, 32, 14); x.fillRect(23, 26, 7, 14); x.fillRect(42, 26, 7, 14); x.beginPath(); x.moveTo(30, 40); x.lineTo(36, 30); x.lineTo(42, 40); x.fill(); }));
    for (let i = 0; i <= 10; i++) map.addImage('hp' + i, cv(52, 12, x => { x.fillStyle = 'rgba(20,20,20,0.75)'; x.fillRect(0, 0, 52, 12); x.fillStyle = i > 5 ? '#57D977' : i > 2 ? '#F2B84B' : '#E5484D'; x.fillRect(2, 2, 48 * i / 10, 8); }));
  }
  // sprites carry different amounts of empty space under the feet; measure it so every piece stands on its base
  const foot = {};
  function measure(name, im) { try { const c = document.createElement('canvas'); c.width = im.width; c.height = im.height; const x = c.getContext('2d'); x.drawImage(im, 0, 0); const d = x.getImageData(0, 0, im.width, im.height).data; for (let y = im.height - 1; y >= 0; y--) for (let px = 0; px < im.width; px += 2) if (d[(y * im.width + px) * 4 + 3] > 60) { foot[name] = im.height - 1 - y; return; } } catch (e) { /* keep the default */ } }
  const loadImg = (name, url) => new Promise(res => { if (map.hasImage(name)) { res(true); return; } const im = new Image(); im.onload = () => { if (!map.hasImage(name)) { map.addImage(name, im); if (name.startsWith('u/')) measure(name, im); } res(true); }; im.onerror = () => res(false); im.src = url; });
  let hasStation = false;
  function initMap() {
    if (map || initMap.busy) return; initMap.busy = true;
    const json = u => fetch(u).then(r => { if (!r.ok) throw new Error(u + ' ' + r.status); return r.json(); });
    Promise.all([json('maps/level-centraal.json'), json('tiles/index.json')]).then(([data, idx]) => {
      tileIndex = new Set(idx.tiles); G.L = makeLevel(data); const wide = idx.wide || idx.bbox;
      map = new ML.Map({ container: mapEl, style: styleFor(idx, data.center[0], (data.landmark && data.landmark.hide) || []), center: data.landmark ? data.landmark.front : data.start.ll, zoom: 16.4, pitch: 62, bearing: data.landmark ? (data.landmark.faces + 180) % 360 : 30, minZoom: 13.2, maxZoom: 18.2, maxPitch: 68, maxBounds: [[wide[0], wide[1]], [wide[2], wide[3]]], attributionControl: false, fadeDuration: 0 });
      map.touchZoomRotate.enable(); map.keyboard.enable();
      map.on('load', () => { genImages(); const names = new Set(Object.values(TOWERS).map(t => t.img)); for (const u of Object.values(UNITS)) for (const s of u.skins) names.add(s);
        Promise.all([loadImg('place/centraal', 'sprites/places/centraal_station.png').then(ok => { hasStation = ok; if (!ok) map.setFilter('bld-3d', null); }), ...[...names].map(n => loadImg('u/' + n, SPR + n + '.png'))]).then(() => {
          map.on('click', onTap); map.on('mousemove', onMove); map.on('move', placeMenu); buildTray(); reset(); mapReady = true; requestAnimationFrame(frame); if (wantStart) startLevel(); }); });
      map.on('error', () => { /* a missing tile is not fatal */ });
    }).catch(() => { msgEl.hidden = false; msgEl.textContent = 'The map could not be loaded.'; G.phase = 'poster'; film.hidden = true; poster.hidden = false; setMax(false); });
  }
  // The camera looks at the station front from the city side. Within a few degrees of that, it picks the turn
  // that makes the station and every route fill the space the controls leave free (phones turn further, so the routes run down the screen).
  function insets() { const top = $('.l1-top').offsetHeight + 64, bottom = $('.l1-bottom').offsetHeight + 12; return { top, bottom, left: 14, right: 14 }; }
  function gameCamera() { const L = G.L, lm = L.data.landmark, face = lm ? (lm.faces + 180) % 360 : 30, tall = portrait(), pitch = tall ? 50 : 56, pad = insets(), cp = Math.cos(pitch * Math.PI / 180), lat = L.data.center[0];
    const aw = Math.max(160, stage.clientWidth - pad.left - pad.right), ah = Math.max(160, stage.clientHeight - pad.top - pad.bottom); let best = null;
    for (let turn = tall ? -10 : -14; turn <= (tall ? 60 : 14); turn += 2) { const b = (face + turn) * Math.PI / 180, cb = Math.cos(b), sb = Math.sin(b); let u0 = 1e9, u1 = -1e9, v0 = 1e9, v1 = -1e9;
      const see = p => { const n = -p.z, u = p.x * cb - n * sb, w = p.x * sb + n * cb; if (u < u0) u0 = u; if (u > u1) u1 = u; if (w < v0) v0 = w; if (w > v1) v1 = w; }; for (const rt of L.lanes) rt.pts.forEach(see); see(L.front); v1 += 90; v0 -= 60; u0 -= 75; u1 += 45; // room for the station at the top and the goal labels
      const mpp = Math.max((u1 - u0) / aw, (v1 - v0) * cp * 1.2 / ah); if (best && mpp >= best.mpp) continue; const uc = (u0 + u1) / 2, vc = (v0 + v1) / 2 + (pad.top - pad.bottom) / 2 * mpp / cp; best = { mpp, bearing: face + turn, x: uc * cb + vc * sb, n: -uc * sb + vc * cb }; }
    return { center: L.ll(best.x, -best.n), zoom: clamp(Math.log2(78271.517 * Math.cos(lat * Math.PI / 180) / best.mpp), 13.6, 17.2), bearing: best.bearing, pitch }; }
  function startLevel() { wantStart = false; G.phase = 'play'; film.hidden = true; poster.hidden = true; ui.hidden = false; setMax(true); map.resize(); reset();
    const L = G.L, cam = gameCamera(); map.jumpTo({ center: L.ll(L.front.x, L.front.z), zoom: 16.5, pitch: 64, bearing: cam.bearing }); map.easeTo(Object.assign(cam, { duration: 3200, easing: t => t * t * (3 - 2 * t) }));
    banner('Hold ' + L.data.ring); setTimeout(() => { if (G.phase === 'play' && G.frozen) status(); }, 3300); }

  // ------------------------------------------------------------------ drawing
  const FC = features => ({ type: 'FeatureCollection', features }), pt = (c, p) => ({ type: 'Feature', geometry: { type: 'Point', coordinates: c }, properties: p });
  const lineOf = (L, pts, p) => ({ type: 'Feature', geometry: { type: 'LineString', coordinates: pts.map(q => L.ll(q.x, q.z)) }, properties: p });
  const circle = (L, x, z, r, p) => { const ring = []; for (let i = 0; i <= 40; i++) { const a = i / 40 * Math.PI * 2; ring.push(L.ll(x + Math.cos(a) * r, z + Math.sin(a) * r)); } return { type: 'Feature', geometry: { type: 'Polygon', coordinates: [ring] }, properties: p }; };
  function drawStatic() { const L = G.L; if (!map || !L) return; const per = G.next ? G.next.perLane : null, live = [0, 0, 0]; for (const s of L.queue) if (s.rt.kind === 'road') live[s.rt.i]++; for (const e of L.units) if (e.rt.kind === 'road') live[e.rt.i]++;
    const lanes = L.lanes.map(rt => lineOf(L, rt.pts, { c: '#E23D77', o: (per && per[rt.i]) || live[rt.i] ? 1 : 0.45, icon: 'chev' })); if (L.boat) lanes.push(lineOf(L, L.boat.pts, { c: '#2C8FCB', o: (G.next && G.next.n.boat) || L.units.some(e => e.def.water) ? 1 : 0.4, icon: 'chev-b' }));
    const goals = L.lanes.map(rt => { const g = rt.pts[rt.pts.length - 1], n = per ? per[rt.i] : 0; return pt(L.ll(g.x, g.z), { icon: n ? 'goal-hot' : 'goal', label: rt.goal.toUpperCase() + (n ? '\n' + n + ' COMING' : ''), c: n ? '#C62828' : '#25824A' }); });
    if (!hasStation) goals.push(pt(L.ll(L.front.x, L.front.z), { icon: 'station', label: 'CENTRAAL STATION', c: '#B32A5A' }));
    map.getSource('lanes').setData(FC(lanes)); map.getSource('goals').setData(FC(goals)); map.getSource('ring').setData(FC(L.boat ? [lineOf(L, L.boat.pts, {})] : []));
    map.getSource('landmark').setData(FC(hasStation ? [pt(L.ll(L.front.x, L.front.z), {})] : []));
    const lm = L.data.landmark, poly = (rings, p) => ({ type: 'Feature', geometry: { type: 'Polygon', coordinates: rings }, properties: p });
    map.getSource('lmkeep').setData(FC(hasStation && lm && lm.keep ? lm.keep.map((b, i) => poly(b.rings, { h: b.h, v: i % 5 })) : []));
    map.getSource('lmcover').setData(FC(hasStation && lm && lm.cover ? lm.cover.map(r => poly([r], {})) : [])); }
  function draw(now) { const L = G.L, units = [], bars = [], shots = [], tracers = [], fx = [], areas = [];
    for (const e of L.units) { const rem = e.rt.len - e.d, alt = e.def.air ? 26 : 0, bob = e.def.water ? Math.sin(G.t * 2 + e.ph) * 1.2 : Math.abs(Math.sin(G.t * (e.def.boss ? 6 : 11) + e.ph)) * 9, c = L.ll(e.x, e.z);
      units.push(pt(c, { img: e.img, k: e.def.k * (e.flash > 0 ? 1.12 : 1), off: [0, (foot[e.img] || 9) - 4 - bob - alt * 6], tc: e.def.air ? '#DDF1FF' : e.def.water ? '#D6F0FB' : '#FFFFFF' })); if (e.hp < e.max) bars.push(pt(c, { icon: 'hp' + Math.max(0, Math.round(e.hp / e.max * 10)) })); void rem; }
    // before the first defender is placed, the first wave is already milling about outside the station
    if (G.frozen && G.next && !G.over) G.next.q.slice(0, 10).forEach((q, i) => { const u = UNITS[q.type], img = 'u/' + u.skins[i % u.skins.length], a = i * 2.4, r = 7 + (i % 4) * 5; units.push(pt(L.ll(L.start.x + Math.cos(a) * r, L.start.z + Math.sin(a) * r * 0.7), { img, k: u.k, off: [0, (foot[img] || 9) - 4 - Math.abs(Math.sin(G.t * 6 + i * 1.7)) * 9], tc: '#FFFFFF' })); });
    for (const s of L.shots) shots.push(pt(L.ll(s.x, s.z), {}));
    for (const l of L.lines) tracers.push({ type: 'Feature', geometry: { type: 'LineString', coordinates: [L.ll(l.a[0], l.a[1]), L.ll(l.b[0], l.b[1])] }, properties: {} });
    for (const f of L.fx) { const k = f.life / f.max; if (f.ring) areas.push(circle(L, f.x, f.z, f.r * (1 - k * 0.7), { c: f.c, o: 0.28 * k })); else fx.push(pt(L.ll(f.x, f.z), { c: f.c, r: f.r * (1.7 - k), o: k })); }
    for (const t of L.towers) if (t.type === 'slow') areas.push(circle(L, t.pad.x, t.pad.z, t.range * (0.35 + ((G.t * 0.8 + t.pad.x) % 1) * 0.65), { c: '#8FD8F7', o: t.busy ? 0.2 : 0.08 }));
    const m = G.menu; if (m) areas.push(circle(L, m.pad.x, m.pad.z, m.tower.range, { c: '#FFFFFF', o: 0.2 })); else if (G.hover && !G.hover.tower) areas.push(circle(L, G.hover.x, G.hover.z, TOWERS[G.sel].range * (G.hover.roof ? 1.15 : 1), { c: '#FFFFFF', o: 0.18 }));
    const set = (id, list) => map.getSource(id).setData(FC(list)); set('units', units); set('bars', bars); set('shots', shots); set('tracers', tracers); set('fx', fx); set('areas', areas);
    if (padsDirty || G.hover !== draw.lastHover || now - (draw.padT || 0) > 120) { draw.lastHover = G.hover; draw.padT = now; padsDirty = false; const pulse = G.frozen ? 1 + Math.sin(now / 150) * 0.16 : 1 + Math.sin(now / 320) * 0.05, poor = L.cash < TOWERS[G.sel].cost, list = [];
      if (!G.over) for (const p of L.pads) if (!p.tower) list.push(pt(L.ll(p.x, p.z), { icon: p === G.hover ? 'plus-hot' : poor ? 'plus-dim' : 'plus', k: p === G.hover ? 1.25 : pulse })); set('pads', list); }
    if (towersDirty) { towersDirty = false; set('towers', L.towers.map(t => pt(L.ll(t.pad.x, t.pad.z), { img: 'u/' + t.def.img, k: 1 + 0.16 * (t.level - 1), off: [0, (foot['u/' + t.def.img] || 9) - 4] }))); }
  }

  // ------------------------------------------------------------------ HUD, tray, messages
  let lastHud = '', flash = null, flashT = 0, flashWarn = false, bannerT = 0, lastNext = '';
  function hud() { const L = G.L; if (!L) return; const s = L.hp + '|' + Math.floor(L.cash) + '|' + G.wave + '|' + G.sel; if (s === lastHud) return; lastHud = s;
    $('#l1-hp').textContent = Math.round(L.hp) + '%'; $('#l1-hpbar').style.width = L.hp + '%'; $('.l1-hp').classList.toggle('is-low', L.hp < 40); $('#l1-cash').textContent = '$' + Math.floor(L.cash); $('#l1-wave').textContent = Math.max(1, G.wave) + '/' + WAVES.length;
    for (const b of $('#l1-tray').children) { const t = b.dataset.t; b.classList.toggle('is-sel', t === G.sel); b.classList.toggle('is-poor', L.cash < TOWERS[t].cost); b.setAttribute('aria-checked', t === G.sel); } padsDirty = true; if (G.menu) paintMenu(); }
  function status(msg, secs, warn) { if (msg) { flash = msg; flashT = secs || 2.4; flashWarn = !!warn; } const u = G.undo, live = flashT > 0 && flash;
    statusEl.textContent = live ? flash : G.over ? '' : G.frozen ? 'Tap a + beside a route to place your ' + TOWERS[G.sel].name + '.' : u ? TOWERS[u.type].name + ' placed.' : TOWERS[G.sel].name + ' selected. Tap a + to place it.';
    statusEl.hidden = !statusEl.textContent; statusEl.classList.toggle('is-warn', !!live && flashWarn); $('#l1-undo').hidden = !u || !!live || G.over; }
  function banner(text) { bannerEl.textContent = text; bannerEl.classList.add('is-on'); bannerT = 3.2; }
  const bubbles = [];
  function say(e, lines, loud) { if (!lines || bubbles.length >= (loud ? 5 : 3)) return; const b = el('span', loud ? 'is-loud' : ''); b.textContent = lines[rnd(lines.length)]; bubblesEl.appendChild(b); bubbles.push({ e, el: b, life: 2, x: e.x, z: e.z, rise: 0 }); }
  function floater(e, text) { if (bubbles.length >= 9) return; const b = el('span', 'is-coin'); b.textContent = text; bubblesEl.appendChild(b); bubbles.push({ e: null, el: b, life: 0.9, x: e.x, z: e.z, rise: 1 }); }
  function updateBubbles(dt) { for (let i = bubbles.length - 1; i >= 0; i--) { const b = bubbles[i]; b.life -= dt; if (b.life <= 0 || (b.e && b.e.dead)) { b.el.remove(); bubbles.splice(i, 1); continue; } if (b.e) { b.x = b.e.x; b.z = b.e.z; } const p = map.project(G.L.ll(b.x, b.z)), up = b.rise ? 34 + (0.9 - b.life) * 46 : 58; b.el.style.transform = 'translate(-50%,-100%) translate(' + p.x.toFixed(1) + 'px,' + (p.y - up).toFixed(1) + 'px)'; b.el.style.opacity = clamp(b.life * 2.2, 0, 1); } }
  function buildTray() { const host = $('#l1-tray'); host.textContent = '';
    for (const t of Object.keys(TOWERS)) { const d = TOWERS[t], b = el('button'); b.type = 'button'; b.dataset.t = t; b.setAttribute('role', 'radio'); b.innerHTML = '<img alt="" draggable="false" src="' + SPR + d.img + '.png"><b>' + d.name + '</b><small>$' + d.cost + '<span> &middot; ' + d.blurb + '</span></small>';
      b.addEventListener('click', () => { G.sel = t; closeMenu(); lastHud = ''; hud(); flashT = 0; status(); }); host.appendChild(b); } }
  function paintNext() { const show = !!G.next && !G.frozen && !G.over; if (nextEl.hidden === show) nextEl.hidden = !show; if (!show) return; const sec = Math.max(0, Math.ceil(G.gap)), key = G.next.w + '|' + sec; if (key === lastNext) return; lastNext = key;
    const tx = $('#l1-nexttext'); tx.textContent = ''; const lead = el('b'); lead.textContent = (G.next.w === WAVES.length ? 'Final wave' : 'Wave ' + G.next.w) + ' in ' + sec + 's'; tx.appendChild(lead);
    for (const k of Object.keys(G.next.n)) { const im = el('img'); im.alt = UNITS[k].name; im.draggable = false; im.src = SPR + UNITS[k].skins[0] + '.png'; tx.append(im, '×' + G.next.n[k]); } $('#l1-nextgo').textContent = 'Start +$' + Math.round(Math.max(0, G.gap) * 2); }

  // one tap builds; tap a defender to upgrade or sell
  function place(pad) { const L = G.L, def = TOWERS[G.sel]; if (G.over) return; closeMenu(); const t = build(pad, G.sel);
    if (!t) { status('Not enough tips. ' + def.name + ' costs $' + def.cost + '.', 2.2, true); return; }
    sfx('build'); L.fx.push({ x: pad.x, z: pad.z, life: 0.4, max: 0.4, c: '#FFFFFF', r: 18 }); if (G.frozen) unfreeze(); G.undo = t; flashT = 0; lastHud = ''; hud(); status(); }
  function openMenu(t) { G.menu = { tower: t, pad: t.pad }; menuEl.hidden = false; paintMenu(); placeMenu(); }
  function closeMenu() { if (!G.menu) return; G.menu = null; menuEl.hidden = true; }
  function paintMenu() { const t = G.menu.tower, up = $('#l1-up'); up.hidden = t.level >= 3; up.innerHTML = '<b>Upgrade</b><small>$' + upCost(t) + '</small>'; up.classList.toggle('is-poor', G.L.cash < upCost(t)); $('#l1-sell').innerHTML = '<b>Sell</b><small>+$' + sellValue(t) + '</small>'; }
  function placeMenu() { const m = G.menu; if (!m) return; const p = map.project(G.L.ll(m.pad.x, m.pad.z)), w = menuEl.offsetWidth, h = menuEl.offsetHeight, r = mapEl.getBoundingClientRect(), top = $('.l1-top').offsetHeight + 12, above = p.y - h - 70 > top; menuEl.style.transform = 'translate(' + clamp(p.x - w / 2, 8, Math.max(8, r.width - w - 8)).toFixed(1) + 'px,' + (above ? p.y - h - 70 : p.y + 18).toFixed(1) + 'px)'; }
  const near = (list, pos, point, slop) => { const out = []; for (const o of list) { const p = map.project(pos(o)), d = Math.hypot(p.x - point.x, p.y - point.y); if (d < slop) out.push({ o, d }); } return out.sort((a, b) => a.d - b.d); };
  const coarse = !!(window.matchMedia && window.matchMedia('(pointer: coarse)').matches);
  function onTap(e) { const L = G.L; if (G.phase !== 'play' || G.over) return; audio(); const slop = coarse ? 36 : 28;
    const c = near(L.pads.filter(p => !p.tower), p => L.ll(p.x, p.z), e.point, slop), t = near(L.towers, t => L.ll(t.pad.x, t.pad.z), { x: e.point.x, y: e.point.y + 18 }, slop + 8);
    if (t.length && (!c.length || t[0].d <= c[0].d)) { if (G.menu && G.menu.tower === t[0].o) closeMenu(); else openMenu(t[0].o); return; }
    if (c.length > 1 && c[1].d - c[0].d < 10) { map.easeTo({ center: e.lngLat, zoom: map.getZoom() + 1, duration: 350 }); status('Zoomed in. Tap the + you want.'); return; }
    if (c.length) { place(c[0].o); return; } closeMenu(); }
  function onMove(e) { if (coarse || G.phase !== 'play') return; const L = G.L, c = near(L.pads.filter(p => !p.tower), p => L.ll(p.x, p.z), e.point, 26); const h = c.length ? c[0].o : null; if (h !== G.hover) { G.hover = h; mapEl.style.cursor = h ? 'pointer' : ''; } }
  $('#l1-undo').addEventListener('click', () => { const t = G.undo; if (!t || !t.pad.tower) return; G.L.cash += t.spent; removeTower(t); G.undo = null; lastHud = ''; hud(); status(); });
  $('#l1-up').addEventListener('click', () => { const m = G.menu; if (!m) return; const t = m.tower, c = upCost(t); if (G.L.cash < c) { status('Not enough tips to upgrade.', 2, true); return; } G.L.cash -= c; t.spent += c; t.level++; t.dmgK = 1 + 0.5 * (t.level - 1); t.range *= 1.08; towersDirty = true; sfx('build'); lastHud = ''; hud(); });
  $('#l1-sell').addEventListener('click', () => { const m = G.menu; if (!m) return; G.L.cash += sellValue(m.tower); if (G.undo === m.tower) G.undo = null; removeTower(m.tower); closeMenu(); sfx('coin'); lastHud = ''; hud(); status(); });
  $('#l1-nextgo').addEventListener('click', () => startWave(true));
  $('#l1-again').addEventListener('click', () => { reset(); map.easeTo(Object.assign(gameCamera(), { duration: 700 })); });
  $('#l1-rewatch').addEventListener('click', playFilm);
  $('#l1-speed').addEventListener('click', e => { G.speed = G.speed === 1 ? 2 : G.speed === 2 ? 3 : 1; e.currentTarget.innerHTML = G.speed + '&times;'; });
  $('#l1-snd').addEventListener('click', e => { sndOn = !sndOn; if (sndOn) audio(); video.muted = !sndOn; e.currentTarget.textContent = sndOn ? 'Sound' : 'Muted'; e.currentTarget.setAttribute('aria-pressed', sndOn); });
  $('#l1-exit').addEventListener('click', () => { G.phase = 'poster'; ui.hidden = true; film.hidden = true; poster.hidden = false; setMax(false); });
  window.addEventListener('resize', () => { if (map && G.phase === 'play') { map.resize(); } });

  // ------------------------------------------------------------------ loop
  let last = 0, statT = 0;
  function frame(now) { requestAnimationFrame(frame); if (!map || G.phase !== 'play') { last = now; return; } const raw = Math.min(0.3, (now - last) / 1000 || 0); last = now; const dt = raw * G.speed; // a slow phone drops frames, not game speed
    for (let i = 0, n = Math.max(1, Math.ceil(dt / 0.04)); i < n; i++) step(dt / n);
    draw(now); updateBubbles(raw); paintNext(); hud(); if (G.menu) placeMenu();
    if (flashT > 0) { flashT -= raw; if (flashT <= 0) status(); } if (bannerT > 0) { bannerT -= raw; if (bannerT <= 0) bannerEl.classList.remove('is-on'); }
    statT += raw; if (statT > 0.5) { statT = 0; drawStatic(); } }
  window.TouristSeason = { G, play: playFilm, skip: endFilm, get map() { return map; }, TOWERS, UNITS, WAVES };
})();
