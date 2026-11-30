/* Map TD look-and-feel prototype, round 4: a real map.
 * MapLibre GL renders a continuous, zoomable map of the city from OpenFreeMap vector tiles; the game
 * is drawn on top of it. Both houses sit on the same map. Top-down by default so nothing hides the units.
 * Throwaway prototype code. Local coordinates per house are metres: +x east, +z south. */
(function () {
  'use strict';
  const ML = window.maplibregl, stage = document.getElementById('poc-stage');
  if (!stage) return;
  if (!ML) { stage.insertAdjacentHTML('beforeend', '<p class="poc-msg">The map library did not load, so the sample cannot run here.</p>'); return; }

  // ------------------------------------------------------------------ utils
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), lerp = (a, b, t) => a + (b - a) * t;
  const RANK = { A: 4, B: 3, C: 2, S: 1, F: 0, W: 0 }, ROAD_W = { A: 17, B: 14, C: 12, S: 7, F: 4 };
  function pip(x, z, p) { let c = false; for (let i = 0, j = p.length - 2; i < p.length; j = i, i += 2) { const xi = p[i], zi = p[i + 1], xj = p[j], zj = p[j + 1]; if ((zi > z) !== (zj > z) && x < (xj - xi) * (z - zi) / (zj - zi) + xi) c = !c; } return c; }
  function segDist(px, pz, ax, az, bx, bz) { const dx = bx - ax, dz = bz - az, L2 = dx * dx + dz * dz || 1, t = clamp(((px - ax) * dx + (pz - az) * dz) / L2, 0, 1); return Math.hypot(px - ax - t * dx, pz - az - t * dz); }
  const mkRoute = pts => { const cum = [0]; for (let k = 1; k < pts.length; k++) cum.push(cum[k - 1] + Math.hypot(pts[k].x - pts[k - 1].x, pts[k].z - pts[k - 1].z)); return { pts, cum, len: cum[cum.length - 1] }; };
  function sample(rt, d) { d = clamp(d, 0, rt.len); const cum = rt.cum; let i = 1; while (i < cum.length - 1 && cum[i] < d) i++; const t = (d - cum[i - 1]) / ((cum[i] - cum[i - 1]) || 1), a = rt.pts[i - 1], b = rt.pts[i]; return { x: lerp(a.x, b.x, t), z: lerp(a.z, b.z, t) }; }
  function dijkstra(nodes, src, cost) {
    const N = nodes.length, dist = new Float64Array(N).fill(Infinity), prev = new Int32Array(N).fill(-1), done = new Uint8Array(N); if (src < 0) return { dist, prev }; dist[src] = 0;
    for (;;) { let u = -1, best = Infinity; for (let i = 0; i < N; i++) if (!done[i] && dist[i] < best) { best = dist[i]; u = i; } if (u < 0) break; done[u] = 1;
      for (const a of nodes[u].adj) { const w = cost(a); if (w === Infinity) continue; if (dist[u] + w < dist[a.to]) { dist[a.to] = dist[u] + w; prev[a.to] = u; } } }
    return { dist, prev };
  }

  // ------------------------------------------------------------------ casts (same roles, different characters)
  const THEMES = {
    hoa: { name: 'HOA Feud', hp: 'Curb appeal', cash: 'Petty cash', lose: 'is now for sale',
      files: { rapid: 'rapid_flamingo', slow: 'slow_sprinkler', knockback: 'knockback_leaf_dad', sniper: 'sniper_gnome', swarm: 'swarm_goose', walker: 'walker_salesman', tank: 'tank_rogue_vacuum', flyer: 'flyer_seagull', boss: 'boss_hoa_inspector', boat: 'boat_party_boat' },
      names: { rapid: 'Flamingo Sentry', slow: 'Sprinkler', knockback: 'Leaf-Blower Dad', sniper: 'Gnome Sniper', swarm: 'geese', walker: 'salesmen', tank: 'rogue vacuums', flyer: 'gulls', boss: 'the HOA inspector', boat: 'a party boat' },
      quips: { swarm: ['HONK', 'HONK!', 'hjönk'], walker: ['Got a minute?', 'Considered solar?'], tank: ['bzzzt', 'CLEANING.'], flyer: ['MINE', 'skraaa'], boss: ['Your bins are visible.', 'I am issuing a citation.'], boat: ['WOOOO'], home: ['Nice lawn. :)', 'Per my last note...', 'This is why we have an HOA.'] } },
    tourist: { name: 'Tourist Season', hp: 'Peace and quiet', cash: 'Tip jar', lose: 'is now a souvenir shop',
      files: { rapid: 'rapid_herring_cart', slow: 'slow_stroopwafel_stand', knockback: 'knockback_bike_bell', sniper: 'sniper_cheese_catapult', swarm: 'swarm_selfie_tourist', walker: 'walker_stag_party', tank: 'tank_beer_bike', flyer: 'flyer_seagull', boss: 'boss_tour_guide', boat: 'canal_cruise' },
      skins: { swarm: ['wheelie_case_dragger', 'map_reader', 'influencer', 'school_trip', 'souvenir_hawker'], walker: ['hen_party', 'pub_crawler', 'clog_tourist', 'backpacker', 'cheese_sampler', 'key_box_hunter', 'rental_biker'], tank: ['horse_carriage', 'bike_taxi', 'segway_tour'], flyer: ['heron', 'pigeon_flock', 'camera_drone'], boss: ['tour_bus'], boat: ['pedal_boat', 'party_boat'] }, // same role and stats, different character: the full cast is in docs/cast
      names: { rapid: 'Herring Cart', slow: 'Stroopwafel Stand', knockback: 'Bike Bell', sniper: 'Cheese Catapult', swarm: 'selfie tourists', walker: 'stag partiers', tank: 'beer bikes', flyer: 'chip-stealing gulls', boss: 'the tour guide', boat: 'a canal cruise' },
      quips: { swarm: ['One more photo!', 'So cute!'], walker: ['LADS LADS LADS', 'Where is the coffee shop?'], tank: ['WOOOO', 'Pedal!'], flyer: ['MINE'], boss: ['Follow the umbrella!'], boat: ['Wave at the locals!'], home: ['TRING TRING', 'This is a bike lane.', 'Doe normaal.'] } },
    delivery: { name: 'Return to Sender', hp: 'Porch space', cash: 'Store credit', lose: 'is buried in parcels',
      files: { rapid: 'rapid_guard_chihuahua', slow: 'slow_sticky_doormat', knockback: 'knockback_mailbox_cannon', sniper: 'sniper_doorbell_cam', swarm: 'swarm_pizza_moped', walker: 'walker_box_courier', tank: 'tank_giant_parcel', flyer: 'flyer_delivery_drone', boss: 'boss_singing_gorilla' },
      names: { rapid: 'Guard Chihuahua', slow: 'Sticky Doormat', knockback: 'Mailbox Cannon', sniper: 'Doorbell Cam', swarm: 'pizza mopeds', walker: 'box couriers', tank: 'giant parcels', flyer: 'delivery drones', boss: 'the singing gorilla', boat: 'a cargo barge' },
      quips: { swarm: ['40 pizzas for you?'], walker: ['Sign here.', 'You were out.'], tank: ['FRAGILE'], flyer: ['bzzzzz'], boss: ['Haaappy birthday...'], boat: ['Bulk order!'], home: ['I did not order this.', 'Return to sender.'] } },
    critters: { name: 'Critter Uprising', hp: 'Bin integrity', cash: 'Birdseed', lose: 'now belongs to the raccoons',
      files: { rapid: 'rapid_scarecrow', slow: 'slow_kiddie_pool', knockback: 'knockback_rake_trap', sniper: 'sniper_fence_cat', swarm: 'swarm_squirrel', walker: 'walker_raccoon', tank: 'tank_cone_tortoise', flyer: 'flyer_pigeon', boss: 'boss_bin_bear' },
      names: { rapid: 'Scarecrow', slow: 'Kiddie Pool', knockback: 'Rake Trap', sniper: 'Fence Cat', swarm: 'squirrels', walker: 'raccoons', tank: 'cone tortoises', flyer: 'pigeons', boss: 'the bin bear', boat: 'a duck flotilla' },
      quips: { swarm: ['chk chk', 'ACORN'], walker: ['bins?'], tank: ['...'], flyer: ['coo'], boss: ['GRRR'], boat: ['quack'], home: ['Not the bins!', 'Shoo!'] } },
  };
  const imgName = (theme, arch) => (THEMES[theme].files[arch] ? theme + '/' + THEMES[theme].files[arch] : 'hoa/' + THEMES.hoa.files[arch]);
  const TOWERS = {
    rapid: { cost: 50, range: 50, rate: 0.34, dmg: 9, air: true, blurb: 'Fast, hits fliers' },
    slow: { cost: 70, range: 40, rate: 0, dmg: 3, air: false, blurb: 'Slows the street' },
    knockback: { cost: 90, range: 40, rate: 3.6, dmg: 6, air: true, blurb: 'Blows units back' },
    sniper: { cost: 110, range: 100, rate: 2.1, dmg: 70, air: true, blurb: 'Long range' },
  };
  const UNITS = {
    swarm: { hp: 26, speed: 17, hit: 3, bounty: 5, k: 0.8 }, walker: { hp: 85, speed: 10.5, hit: 6, bounty: 12, k: 1 },
    tank: { hp: 300, speed: 7, hit: 10, bounty: 28, armor: 0.5, k: 1.05 }, boss: { hp: 1500, speed: 6, hit: 35, bounty: 140, boss: true, k: 1.6 },
    flyer: { hp: 42, speed: 21, hit: 5, bounty: 9, air: true, k: 0.85 }, boat: { hp: 260, speed: 11, hit: 0, bounty: 22, water: true, k: 1.3 },
  };

  // ------------------------------------------------------------------ looks: colours of the map. "local" follows the city.
  const LOOKS = {
    toy: { name: 'Toy map', land: '#DCE6CC', park: '#A8D98A', wood: '#8FCB7C', water: '#7CC8EA', waterEdge: '#A9E0F5', tree: ['#4FAE5B', '#6CC06A', '#3F9B57'], treeEdge: '#2F7F46', path: '#EFE3BF', case: '#F4F1E6', minor: '#5E6877', major: '#4C5564', bridge: '#E9D6A8', dash: '#F6D56B', shadow: 0.24,
      b: ['#B4553D', '#9A4435', '#C8704A', '#7A4A3A', '#D9A074'], bEdge: '#5A2E24', text: '#2E3A33', halo: '#F4F1E6', roadText: '#FFFFFF', roadHalo: '#4C5564', waterText: '#FFFFFF', waterHalo: '#4A9CC4' },
    night: { name: 'Night', land: '#1E2831', park: '#24463A', wood: '#1E3D33', water: '#123A52', waterEdge: '#1F5A7A', tree: ['#1F5240', '#256048', '#1A4838'], treeEdge: '#12362B', path: '#4B5560', case: '#0C1014', minor: '#2A333E', major: '#39434F', bridge: '#55606C', dash: '#F2B84B', shadow: 0.35, roadText: '#C9D7E2', roadHalo: '#10161C',
      b: ['#3D475A', '#454158', '#38505B', '#4A4554', '#3C4C49'], bEdge: '#161C24', text: '#C9D7E2', halo: '#10161C', waterText: '#9CC6E0', waterHalo: '#0C2434' },
    paper: { name: 'Paper map', land: '#F4EEDF', park: '#CDE7B8', wood: '#BFE0A9', water: '#B5DBF0', waterEdge: '#8FC4E2', tree: ['#A6D197', '#B4DAA4', '#98C78A'], treeEdge: '#7FB574', path: '#CFC4AC', case: '#C2BAA8', minor: '#FFFFFF', major: '#FFEDB0', bridge: '#9F9580', dash: 'rgba(0,0,0,0)', shadow: 0.14, roadText: '#4A5560', roadHalo: '#FFFFFF',
      b: ['#E2D8C2', '#DDD2BA', '#E6DCC8', '#D8CDB5', '#E0D5BD'], bEdge: '#B8AC92', text: '#4A5560', halo: '#FFFFFF', waterText: '#3F7CA6', waterHalo: '#E6F3FB' },
  };

  // ------------------------------------------------------------------ a house and its defense zone
  function makeZone(data, who, link, other) {
    const Z = { data, who, R: data.R, lat: data.center[0], lon: data.center[1], label: data.label, pads: [], towers: [], units: [], shots: [], fx: [], lines: [], cash: 300, hp: 100, queue: [], waveT: 0, botT: 2 };
    const mLat = 111320, mLon = 111320 * Math.cos(Z.lat * Math.PI / 180), R = Z.R;
    Z.ll = (x, z) => [Z.lon + x / mLon, Z.lat - z / mLat];
    // street graph. Ground units only ever move along these edges; bridges are the only way across water.
    const N = data.nodes.length / 3, nodes = []; for (let i = 0; i < N; i++) nodes.push({ x: data.nodes[i * 3], z: -data.nodes[i * 3 + 1], rim: data.nodes[i * 3 + 2], adj: [] });
    const edges = data.edges.map(e => { const a = nodes[e[0]], b = nodes[e[1]], len = Math.hypot(a.x - b.x, a.z - b.z); a.adj.push({ to: e[1], len, c: e[2] }); b.adj.push({ to: e[0], len, c: e[2] }); return { a, b, c: e[2] }; });
    const roadEdges = edges.filter(e => e.c !== 'F');
    const poly = (src) => src.map(w => { const p = []; let x0 = 1e9, x1 = -1e9, z0 = 1e9, z1 = -1e9; for (let i = 0; i < w.p.length; i += 2) { const x = w.p[i], z = -w.p[i + 1]; p.push(x, z); x0 = Math.min(x0, x); x1 = Math.max(x1, x); z0 = Math.min(z0, z); z1 = Math.max(z1, z); } return { p, x0, x1, z0, z1 }; });
    const waters = poly(data.water), blds = poly(data.bld);
    const inAny = (x, z, list) => { for (const w of list) if (x >= w.x0 && x <= w.x1 && z >= w.z0 && z <= w.z1 && pip(x, z, w.p)) return w; return null; };
    const inWater = (x, z) => !!inAny(x, z, waters), bldAt = (x, z) => inAny(x, z, blds);
    let home = -1, hd = 1e9; nodes.forEach((n, i) => { if (!n.adj.some(a => RANK[a.c] >= 2)) return; const d = Math.hypot(n.x, n.z); if (d > 8 && d < hd) { hd = d; home = i; } });
    const dR = dijkstra(nodes, home, a => (a.c === 'F' ? Infinity : a.len * (a.c === 'S' ? 1.25 : 1))), dA = dijkstra(nodes, home, a => a.len * (a.c === 'F' ? 0.8 : a.c === 'S' ? 1.25 : 1));
    const door = { x: 0, z: 0 };
    const routeFrom = (i, D) => { const pts = []; for (let u = i; u >= 0; u = D.prev[u]) pts.push({ x: nodes[u].x, z: nodes[u].z }); pts.push(door); return mkRoute(pts); };
    const street = (x, z) => { let best = '', bd = 22; for (const nm of data.names) { const p = nm.p; for (let k = 0; k < p.length - 2; k += 2) { const d = segDist(x, z, p[k], -p[k + 1], p[k + 2], -p[k + 3]); if (d < bd) { bd = d; best = nm.n; } } } return best; };
    // Lanes: the real routes between the two houses, used in the direction that ends at this door.
    // Units leave the other house, march across the city, and enter this zone where the route crosses its edge.
    const local = ([lon, lat]) => ({ x: (lon - Z.lon) * mLon, z: -(lat - Z.lat) * mLat }), toHere = pts => (link.a === data.slug ? pts.slice().reverse() : pts).map(local);
    Z.from = local([other.center[1], other.center[0]]);
    function lane(pts, kind, id) { const rt = mkRoute(pts); let entry = 0;
      for (let i = rt.pts.length - 2; i >= 0; i--) { const a = rt.pts[i]; if (Math.hypot(a.x, a.z) <= R) continue; const b = rt.pts[i + 1], dx = b.x - a.x, dz = b.z - a.z, qa = dx * dx + dz * dz, qb = 2 * (a.x * dx + a.z * dz), qc = a.x * a.x + a.z * a.z - R * R, t = qa ? clamp((-qb + Math.sqrt(Math.max(0, qb * qb - 4 * qa * qc))) / (2 * qa), 0, 1) : 0; entry = rt.cum[i] + t * (rt.cum[i + 1] - rt.cum[i]); break; }
      const ep = sample(rt, entry), inside = sample(rt, Math.min(rt.len, entry + 30)); return Object.assign(rt, { kind, id, entry, node: ep, name: street(inside.x, inside.z) || street(ep.x, ep.z) || 'a side street' }); }
    const lanes = link.routes.map(r => lane([Z.from].concat(toHere(r.pts), [door]), r.kind, r.name));
    Z.roadEnt = lanes.filter(l => l.kind === 'road'); Z.pathEnt = lanes.filter(l => l.kind === 'path'); if (!Z.pathEnt.length) Z.pathEnt = Z.roadEnt; if (!Z.roadEnt.length) Z.roadEnt = Z.pathEnt;
    Z.mainEnt = lanes.find(l => l.id === 'main') || Z.roadEnt[0]; Z.entrances = lanes;
    // boats take the real canal route between the houses, moor at the quay nearest this house, and the passengers walk the rest
    Z.boatEnt = [];
    if (link.water) { const w = lane(toHere(link.water.pts), 'water', 'water'), end = w.pts[w.pts.length - 1]; let quay = -1, qd = 1e9; nodes.forEach((n, i) => { if (!isFinite(dR.dist[i]) || inWater(n.x, n.z)) return; const d = Math.hypot(n.x - end.x, n.z - end.z); if (d < qd) { qd = d; quay = i; } });
      if (quay >= 0 && qd < 90) { w.walk = Object.assign(routeFrom(quay, dR), { entry: 0, kind: 'road' }); w.name = 'the canal'; Z.boatEnt.push(w); } }
    // build spots along the lanes: open ground or a rooftop, never water
    const clear = (x, z, extra) => { for (const e of roadEdges) if (segDist(x, z, e.a.x, e.a.z, e.b.x, e.b.z) < ROAD_W[e.c] / 2 + extra) return false; return true; };
    const cands = [];
    for (const rt of Z.entrances) for (let d = rt.len - 30; d > rt.entry + 10; d -= 20) { const a = sample(rt, d), b = sample(rt, d + 2), dx = b.x - a.x, dz = b.z - a.z, Ln = Math.hypot(dx, dz) || 1, nx = -dz / Ln, nz = dx / Ln;
      for (const s of [1, -1]) for (const off of [12, 16, 21, 27, 34, 42]) { const x = a.x + nx * s * off, z = a.z + nz * s * off, r = Math.hypot(x, z); if (r > R - 10 || r < 24 || !clear(x, z, 4)) continue; if (inWater(x, z) || inWater(x + 5, z) || inWater(x - 5, z) || inWater(x, z + 5) || inWater(x, z - 5)) continue; const bl = bldAt(x, z); cands.push({ x, z, roof: !!bl, key: r + (bl ? 20 : 0) }); break; } }
    cands.sort((a, b) => a.key - b.key);
    for (const c of cands) { if (Z.pads.length >= 26) break; if (Z.pads.every(p => Math.hypot(p.x - c.x, p.z - c.z) > 30)) Z.pads.push(Object.assign(c, { id: Z.pads.length, tower: null })); }
    return Z;
  }

  // ------------------------------------------------------------------ game state
  const G = { mine: null, theirs: null, wave: 0, next: null, gap: 0, frozen: true, over: false, speed: 1, theme: 'tourist', look: 'toy', sel: 'rapid', view: 'top', menu: null, hover: null, undo: null, sends: 0, t: 0 };
  let padsDirty = true, towersDirty = true, coachDone = false;
  const MARCH = 7; // speed multiplier between the zones, so a 3 km walk takes seconds, not minutes
  const airRoute = Z => { const j = (Math.random() - 0.5) * 60, rt = mkRoute([{ x: Z.from.x + j, z: Z.from.z - j }, { x: 0, z: 0 }]); rt.entry = Math.max(0, rt.len - Z.R - 30); return rt; }; // fliers ignore the streets: a straight line from the other house
  function waveFor(Z, w) {
    const q = [], th = THEMES[G.theme], hpK = 1 + (w - 1) * 0.2, n = { swarm: 4 + w * 2, walker: w, tank: Math.max(0, w - 2), flyer: 1 + Math.floor(w / 2) }; let t = 0;
    const road = () => Z.roadEnt[Math.floor(Math.random() * Math.min(Z.roadEnt.length, 1 + Math.ceil(w / 2)))], path = Z.pathEnt[w % Z.pathEnt.length];
    for (let i = 0; i < n.swarm; i++) q.push({ at: t += 0.35 + Math.random() * 0.25, type: 'swarm', rt: path });
    for (let i = 0; i < n.walker; i++) q.push({ at: 1.5 + i * 1.6, type: 'walker', rt: road() });
    for (let i = 0; i < n.tank; i++) q.push({ at: 4 + i * 2.6, type: 'tank', rt: Z.mainEnt });
    for (let i = 0; i < n.flyer; i++) q.push({ at: 3 + i * 1.1, type: 'flyer', rt: airRoute(Z) });
    const boat = Z.boatEnt.length && w >= 2, boss = w % 4 === 0;
    if (boat) q.push({ at: 2, type: 'boat', rt: Z.boatEnt[w % Z.boatEnt.length] }); if (boss) q.push({ at: 6, type: 'boss', rt: Z.mainEnt });
    q.sort((a, b) => a.at - b.at); for (const e of q) e.hpK = hpK;
    const parts = [th.names.swarm + ' ×' + n.swarm + ' via ' + path.name]; if (n.walker) parts.push(th.names.walker + ' ×' + n.walker); if (n.tank) parts.push(th.names.tank + ' ×' + n.tank); parts.push(th.names.flyer + ' ×' + n.flyer + ' by air'); if (boat) parts.push(th.names.boat + ' by canal'); if (boss) parts.push(th.names.boss);
    return { q, text: parts.join(', '), n: { swarm: n.swarm, walker: n.walker, tank: n.tank, flyer: n.flyer, boat: boat ? 1 : 0, boss: boss ? 1 : 0 } };
  }
  const planWave = w => ({ w, mine: waveFor(G.mine, w), theirs: waveFor(G.theirs, w) });
  function startWave(early) {
    const n = G.next; if (!n || G.over) return; if (early) G.mine.cash += Math.round(Math.max(0, G.gap) * 2);
    G.wave = n.w; for (const [Z, w] of [[G.mine, n.mine], [G.theirs, n.theirs]]) { Z.queue = Z.queue.concat(w.q).sort((a, b) => a.at - b.at); Z.waveT = 0; Z.cash += 20 + n.w * 4; for (const t of Z.towers) t.fresh = false; }
    G.mine.cash += G.sends * 4; G.next = null; G.undo = null; banner('Wave ' + n.w + ' has left your neighbor\u2019s house'); status('On the way: ' + n.mine.text + '.');
    if (n.w >= 2 && Math.random() < 0.6) { const rt = G.mine.pathEnt[0]; for (let i = 0; i < 5; i++) G.mine.queue.push({ at: 5 + i * 0.4, type: 'swarm', rt, hpK: 1 + (n.w - 1) * 0.2 }); G.mine.queue.sort((a, b) => a.at - b.at); setTimeout(() => banner('Your neighbor sent ' + THEMES[G.theme].names.swarm + ' ×5'), 2600); }
    hud(); status();
  }
  function build(Z, pad, type, free) { const def = TOWERS[type]; if (pad.tower || (!free && Z.cash < def.cost)) return null; if (!free) Z.cash -= def.cost; const t = { type, def, pad, zone: Z, cd: 0.3 + Math.random() * 0.4, range: def.range * (pad.roof ? 1.2 : 1), kick: 0, level: 1, spent: def.cost, dmgK: 1, fresh: true }; pad.tower = t; Z.towers.push(t); padsDirty = towersDirty = true; return t; }
  const upCost = t => Math.round(t.def.cost * 0.7 * t.level), sellValue = t => (t.fresh ? t.spent : Math.round(t.spent * 0.7));
  function removeTower(t) { const Z = t.zone; t.pad.tower = null; Z.towers.splice(Z.towers.indexOf(t), 1); padsDirty = towersDirty = true; }
  function spawn(Z, type, rt, hpK, at) { const def = UNITS[type], sk = (THEMES[G.theme].skins || {})[type], skin = sk && Math.random() < 0.6 ? G.theme + '/' + sk[Math.floor(Math.random() * sk.length)] : null; Z.units.push({ type, def, rt, skin, d: at || 0, hp: def.hp * hpK, max: def.hp * hpK, lat: def.air || def.water ? 0 : (Math.random() - 0.5) * 6, slow: 0, ph: Math.random() * 6, kb: 0, hpK, x: 0, z: 0 }); if (Z === G.mine && type === 'swarm' && Math.random() < 0.3) sfx('honk'); }
  function hurt(Z, e, dmg, src) { if (e.dead) return; if (e.def.armor && src === 'rapid') dmg *= e.def.armor; e.hp -= dmg; if (e.hp <= 0) { e.dead = true; Z.cash += e.def.bounty; Z.fx.push({ x: e.x, z: e.z, life: 0.45, max: 0.45, c: e.def.boss ? '#F2558A' : '#FFFFFF', r: e.def.boss ? 22 : 9 }); if (Z === G.mine) { sfx('pop'); hud(); } } }
  function stepZone(Z, dt) {
    const mine = Z === G.mine, th = THEMES[G.theme];
    if (Z.queue.length) { Z.waveT += dt; while (Z.queue.length && Z.queue[0].at <= Z.waveT) { const s = Z.queue.shift(); spawn(Z, s.type, s.rt, s.hpK); } }
    for (const e of Z.units) {
      if (e.dead) continue; const sp = e.def.speed * (e.slow > 0 ? 0.45 : 1); e.slow -= dt;
      if (e.kb > 0) { const kk = Math.min(e.kb, 95 * dt); e.d = Math.max(e.rt.entry || 0, e.d - kk); e.kb -= kk; } else e.d += sp * (e.d < (e.rt.entry || 0) ? MARCH : 1) * dt;
      const p = sample(e.rt, e.d), q = sample(e.rt, e.d + 3), dx = q.x - p.x, dz = q.z - p.z, Ln = Math.hypot(dx, dz) || 1, rem = e.rt.len - e.d, fade = clamp(rem / 30, 0, 1);
      e.x = p.x - dz / Ln * e.lat * fade; e.z = p.z + dx / Ln * e.lat * fade;
      if (e.d >= e.rt.len - 0.5) { e.dead = true;
        if (e.def.water) { Z.fx.push({ x: e.x, z: e.z, life: 0.5, max: 0.5, c: '#8FD8F7', r: 14 }); for (let i = 0; i < 3; i++) spawn(Z, 'walker', e.rt.walk, e.hpK, Math.max(0, e.rt.walk.len - 150 - i * 9)); if (mine) banner(th.names.boat + ' has docked. Passengers are on foot.'); }
        else { Z.hp = Math.max(0, Z.hp - e.def.hit); Z.fx.push({ x: 0, z: 0, life: 0.5, max: 0.5, c: '#C62828', r: 16 }); if (mine) { sfx('hit'); say(Z, null, th.quips.home); } hud(); if (Z.hp <= 0 && !G.over) gameOver(Z); } }
      else if (mine && Math.random() < dt * 0.05) say(Z, e, th.quips[e.type]);
    }
    Z.units = Z.units.filter(e => !e.dead);
    for (const t of Z.towers) {
      t.cd -= dt; const px = t.pad.x, pz = t.pad.z; let target = null, best = 1e9; const inRange = [];
      for (const e of Z.units) { if (e.def.air && !t.def.air) continue; const d = Math.hypot(e.x - px, e.z - pz); if (d <= t.range) { inRange.push(e); const rem = e.rt.len - e.d; if (rem < best) { best = rem; target = e; } } }
      if (t.type === 'slow') { for (const e of inRange) { e.slow = 0.25; hurt(Z, e, t.def.dmg * t.dmgK * dt, 'slow'); } t.busy = inRange.length > 0; continue; }
      if (!target || t.cd > 0) continue; t.cd = t.def.rate;
      if (t.type === 'rapid') { Z.shots.push({ x: px, z: pz, target, dmg: t.def.dmg * t.dmgK, speed: 210 }); if (mine) sfx('pew'); }
      else if (t.type === 'sniper') { Z.lines.push({ a: [px, pz], b: [target.x, target.z], life: 0.14 }); hurt(Z, target, t.def.dmg * t.dmgK, 'sniper'); if (mine) sfx('thunk'); }
      else { for (const e of inRange) { if (!e.def.water) e.kb = e.def.boss ? 12 : 34; hurt(Z, e, t.def.dmg * t.dmgK, 'knockback'); } Z.fx.push({ x: px, z: pz, life: 0.4, max: 0.4, c: '#FFFFFF', r: t.range, ring: true }); if (mine) sfx('whoosh'); }
    }
    for (const s of Z.shots) { const e = s.target; if (e.dead) { s.dead = true; continue; } const dx = e.x - s.x, dz = e.z - s.z, d = Math.hypot(dx, dz), mv = s.speed * dt; if (d <= mv + 2) { hurt(Z, e, s.dmg, 'rapid'); s.dead = true; } else { s.x += dx / d * mv; s.z += dz / d * mv; } }
    Z.shots = Z.shots.filter(s => !s.dead);
    for (const f of Z.fx) f.life -= dt; Z.fx = Z.fx.filter(f => f.life > 0);
    for (const l of Z.lines) l.life -= dt; Z.lines = Z.lines.filter(l => l.life > 0);
    // the neighbor is played by a simple bot in this sample
    if (!mine && !G.over) { Z.botT -= dt; if (Z.botT <= 0) { Z.botT = 2.2; const free = Z.pads.filter(p => !p.tower), type = ['rapid', 'rapid', 'slow', 'sniper', 'knockback'][Math.floor(Math.random() * 5)]; if (free.length && Z.cash >= TOWERS[type].cost) build(Z, free[0], type); } }
  }
  function step(dt) {
    G.t += dt; if (G.over || G.frozen) return;
    const idle = Z => !Z.queue.length && !Z.units.length;
    if (idle(G.mine) && idle(G.theirs)) { if (!G.next) { G.next = planWave(G.wave + 1); G.gap = G.wave ? 10 : 4; } G.gap -= dt; if (G.gap <= 0) startWave(false); }
    stepZone(G.mine, dt); stepZone(G.theirs, dt);
  }
  function gameOver(Z) { G.over = true; closeMenu(); const th = THEMES[G.theme], won = Z !== G.mine; overEl.hidden = false; overEl.querySelector('strong').textContent = won ? 'You win. ' + Z.label + ' ' + th.lose + '.' : th.hp + ': 0%. ' + Z.label + ' ' + th.lose + '.'; sfx(won ? 'build' : 'lose'); status(); }
  function reset() {
    for (const Z of [G.mine, G.theirs]) { for (const p of Z.pads) p.tower = null; Object.assign(Z, { towers: [], units: [], shots: [], fx: [], lines: [], queue: [], cash: 300, hp: 100, waveT: 0, botT: 2 }); }
    Object.assign(G, { wave: 0, over: false, frozen: !coachDone, sends: 0, undo: null, menu: null, t: 0 }); G.next = planWave(1); G.gap = 4; padsDirty = towersDirty = true; overEl.hidden = true; menuEl.hidden = true; lastHud = ''; hud(); status(); banner('Defend ' + G.mine.label);
  }

  // ------------------------------------------------------------------ map
  const mapEl = document.createElement('div'); mapEl.className = 'poc-canvas'; stage.appendChild(mapEl);
  const LIVE = /[?&]live=1/.test(location.search); // local development can stream tiles live; the published page reads baked ones
  let tileIndex = null;
  const b64 = async url => { const r = await fetch(url); if (!r.ok) throw new Error(url + ' ' + r.status); const s = atob((await r.text()).trim()), u = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) u[i] = s.charCodeAt(i); return u.buffer; };
  ML.addProtocol('baked', async params => {
    const path = params.url.slice(8);
    try { if (path.startsWith('fonts/')) { const [, stack, range] = path.split('/'); return { data: await b64('fonts/' + decodeURIComponent(stack).split(',')[0].replace(/ /g, '_') + '/' + range + '.txt') }; }
      if (tileIndex && !tileIndex.has(path.slice(6))) return { data: new ArrayBuffer(0) }; return { data: await b64(path + '.txt') }; } catch (e) { return { data: new ArrayBuffer(0) }; }
  });
  window.MapTDBaked = true; // the Level 1 sample on the same page reuses this tile reader
  const W = (...stops) => ['interpolate', ['exponential', 1.7], ['zoom'], ...stops];
  const cls = (...c) => ['in', ['get', 'class'], ['literal', c]], notTunnel = ['!=', ['get', 'brunnel'], 'tunnel'], line = ['==', ['geometry-type'], 'LineString'];
  const MAJOR = cls('motorway', 'trunk', 'primary', 'secondary', 'tertiary'), MINOR = cls('minor', 'service'), PATH = cls('path', 'pedestrian', 'track');
  const bcol = P => ['match', ['get', 'v'], 0, P.b[0], 1, P.b[1], 2, P.b[2], 3, P.b[3], P.b[4]];
  const empty = () => ({ type: 'geojson', data: { type: 'FeatureCollection', features: [] } });
  const iconSize = (lo, hi) => ['interpolate', ['exponential', 1.6], ['zoom'], 12, ['*', lo * 0.55, ['get', 'k']], 14, ['*', lo, ['get', 'k']], 18.5, ['*', hi, ['get', 'k']]];
  // Two tile sources: coarse "city" tiles over a wide area for zooming out, and detailed tiles around the houses.
  function styleFor(P, idx) {
    const live = z => 'https://tiles.openfreemap.org/planet/' + idx.version + '/{z}/{x}/{y}.pbf', tiles = LIVE ? [live()] : ['baked://tiles/{z}/{x}/{y}'];
    const round = { 'line-cap': 'round', 'line-join': 'round' }, font = ['Noto Sans Regular'], bold = ['Noto Sans Bold'];
    const base = (pre, source, extra) => { const L = (id, type, layer, o) => Object.assign({ id: pre + id, type, source, 'source-layer': layer }, extra, o); return [
      L('landcover', 'fill', 'landcover', { paint: { 'fill-color': ['match', ['get', 'class'], 'wood', P.wood, P.park] } }),
      L('water', 'fill', 'water', { paint: { 'fill-color': P.water } }),
      L('road-major-case', 'line', 'transportation', { filter: ['all', line, MAJOR, notTunnel], layout: round, paint: { 'line-color': P.case, 'line-width': W(11, 1.4, 14, 6, 16, 16, 18.5, 50) } }),
      L('road-major', 'line', 'transportation', { filter: ['all', line, MAJOR, notTunnel], layout: round, paint: { 'line-color': P.major, 'line-width': W(11, 0.8, 14, 4.6, 16, 13.5, 18.5, 45) } }) ]; };
    const L = (id, type, layer, extra) => Object.assign({ id, type, source: 'omt', 'source-layer': layer }, extra);
    return { version: 8, glyphs: LIVE ? 'https://tiles.openfreemap.org/fonts/{fontstack}/{range}.pbf' : 'baked://fonts/{fontstack}/{range}',
      sources: { city: { type: 'vector', tiles, minzoom: idx.minzoom, maxzoom: idx.minzoom }, omt: Object.assign({ type: 'vector', tiles, minzoom: idx.minzoom + 1, maxzoom: idx.maxzoom }, LIVE ? {} : { bounds: idx.bbox }), zones: empty(), lanes: empty(), areas: empty(), pads: empty(), towers: empty(), units: empty(), bars: empty(), shots: empty(), tracers: empty(), fx: empty(), homes: empty(), ents: empty() },
      layers: [
        { id: 'bg', type: 'background', paint: { 'background-color': P.land } },
        ...base('c-', 'city', {}), ...base('', 'omt', { minzoom: idx.minzoom + 1 }).slice(0, 2),
        L('water-edge', 'line', 'water', { minzoom: 14, paint: { 'line-color': P.waterEdge, 'line-width': 1.2 } }),
        L('tree', 'circle', 'tree', { minzoom: 14.2, paint: { 'circle-color': ['match', ['get', 's'], 0, P.tree[0], 1, P.tree[1], P.tree[2]], 'circle-radius': ['interpolate', ['exponential', 2], ['zoom'], 14, 1.2, 16, 4.5, 18.5, 22], 'circle-stroke-color': P.treeEdge, 'circle-stroke-width': ['interpolate', ['linear'], ['zoom'], 15, 0, 17, 1] } }),
        L('path', 'line', 'transportation', { minzoom: 14, filter: ['all', line, PATH, notTunnel], paint: { 'line-color': P.path, 'line-width': W(14, 0.6, 16, 2, 18.5, 7), 'line-dasharray': [2, 1.5] } }),
        L('road-minor-case', 'line', 'transportation', { minzoom: 12, filter: ['all', line, MINOR, notTunnel], layout: round, paint: { 'line-color': P.case, 'line-width': W(12, 0.8, 14, 3.4, 16, 11, 18.5, 36) } }),
        ...base('', 'omt', { minzoom: idx.minzoom + 1 }).slice(2, 3),
        L('road-minor', 'line', 'transportation', { minzoom: 12, filter: ['all', line, MINOR, notTunnel], layout: round, paint: { 'line-color': P.minor, 'line-width': W(12, 0.4, 14, 2.4, 16, 9, 18.5, 32) } }),
        ...base('', 'omt', { minzoom: idx.minzoom + 1 }).slice(3, 4),
        L('road-dash', 'line', 'transportation', { minzoom: 15, filter: ['all', line, MAJOR, notTunnel], paint: { 'line-color': P.dash, 'line-width': W(15, 0.8, 18.5, 3), 'line-dasharray': [5, 6] } }),
        L('bridge-case', 'line', 'transportation', { minzoom: 13, filter: ['all', line, ['==', ['get', 'brunnel'], 'bridge'], ['any', MAJOR, MINOR, PATH]], paint: { 'line-color': P.bridge, 'line-width': W(13, 2, 14, 5.4, 16, 14.5, 18.5, 46) } }),
        L('bridge', 'line', 'transportation', { minzoom: 13, filter: ['all', line, ['==', ['get', 'brunnel'], 'bridge'], ['any', MAJOR, MINOR, PATH]], paint: { 'line-color': ['case', MAJOR, P.major, P.minor], 'line-width': W(13, 0.8, 14, 2.8, 16, 10, 18.5, 34) } }),
        L('bld-shadow', 'fill', 'building', { minzoom: 14, paint: { 'fill-color': '#1B2A21', 'fill-opacity': P.shadow, 'fill-translate': ['interpolate', ['exponential', 1.6], ['zoom'], 14, ['literal', [1, 1]], 18.5, ['literal', [10, 10]]] } }),
        L('bld', 'fill', 'building', { minzoom: 13, paint: { 'fill-color': bcol(P), 'fill-outline-color': P.bEdge } }),
        L('bld-3d', 'fill-extrusion', 'building', { minzoom: 14, layout: { visibility: 'none' }, paint: { 'fill-extrusion-color': bcol(P), 'fill-extrusion-height': ['coalesce', ['get', 'render_height'], 10], 'fill-extrusion-opacity': 0.97 } }),
        L('water-name', 'symbol', 'waterway', { minzoom: 14, layout: { 'symbol-placement': 'line', 'text-field': ['coalesce', ['get', 'name:latin'], ['get', 'name']], 'text-font': font, 'text-size': 11, 'text-letter-spacing': 0.15 }, paint: { 'text-color': P.waterText, 'text-halo-color': P.waterHalo, 'text-halo-width': 1 } }),
        L('road-name', 'symbol', 'transportation_name', { minzoom: 14.6, layout: { 'symbol-placement': 'line', 'text-field': ['coalesce', ['get', 'name:latin'], ['get', 'name']], 'text-font': font, 'text-size': ['interpolate', ['linear'], ['zoom'], 14.6, 10, 18, 14], 'text-transform': 'uppercase', 'text-letter-spacing': 0.04 }, paint: { 'text-color': P.roadText, 'text-halo-color': P.roadHalo, 'text-halo-width': 1.4 } }),
        { id: 'place', type: 'symbol', source: 'city', 'source-layer': 'place', maxzoom: 15.2, filter: cls('suburb', 'neighbourhood', 'quarter', 'city', 'town', 'village'), layout: { 'text-field': ['coalesce', ['get', 'name:latin'], ['get', 'name']], 'text-font': bold, 'text-size': ['match', ['get', 'class'], 'city', 16, 12], 'text-transform': 'uppercase', 'text-letter-spacing': 0.08 }, paint: { 'text-color': P.text, 'text-halo-color': P.halo, 'text-halo-width': 1.6 } },
        // ---- the game
        { id: 'zone', type: 'line', source: 'zones', paint: { 'line-color': ['get', 'c'], 'line-width': 2.5, 'line-dasharray': [3, 2], 'line-opacity': 0.9 } },
        { id: 'lane-case', type: 'line', source: 'lanes', minzoom: 11, layout: round, paint: { 'line-color': '#FFFFFF', 'line-width': W(12, 3.4, 14, 4.6, 16, 8, 18.5, 16), 'line-opacity': 0.6 } },
        { id: 'lane', type: 'line', source: 'lanes', minzoom: 11, layout: round, paint: { 'line-color': ['get', 'c'], 'line-width': W(12, 2.2, 14, 2.6, 16, 4.5, 18.5, 10), 'line-opacity': 0.95 } },
        { id: 'lane-arrow', type: 'symbol', source: 'lanes', minzoom: 14.5, filter: ['has', 'icon'], layout: { 'symbol-placement': 'line', 'symbol-spacing': 40, 'icon-image': ['get', 'icon'], 'icon-size': ['interpolate', ['linear'], ['zoom'], 14.5, 0.5, 18, 0.95], 'icon-allow-overlap': true, 'icon-ignore-placement': true } },
        { id: 'area-fill', type: 'fill', source: 'areas', paint: { 'fill-color': ['get', 'c'], 'fill-opacity': ['get', 'o'] } },
        { id: 'area-line', type: 'line', source: 'areas', paint: { 'line-color': ['get', 'c'], 'line-width': 2, 'line-opacity': 0.9 } },
        { id: 'tracer', type: 'line', source: 'tracers', paint: { 'line-color': '#FFF2A8', 'line-width': 3 } },
        { id: 'pad', type: 'symbol', source: 'pads', minzoom: 14, layout: { 'icon-image': ['get', 'icon'], 'icon-size': ['interpolate', ['linear'], ['zoom'], 14, ['*', 0.2, ['get', 'k']], 16, ['*', 0.42, ['get', 'k']], 18.5, ['*', 0.7, ['get', 'k']]], 'icon-allow-overlap': true, 'icon-ignore-placement': true } },
        // units and defenders sit on board-game tokens so they read on any map from straight above
        { id: 'tower-token', type: 'circle', source: 'towers', minzoom: 13.5, paint: { 'circle-color': '#FFFFFF', 'circle-opacity': 0.95, 'circle-stroke-color': ['get', 'c'], 'circle-stroke-width': 3, 'circle-radius': ['interpolate', ['exponential', 1.6], ['zoom'], 14, ['*', 13, ['get', 'k']], 18.5, ['*', 44, ['get', 'k']]] } },
        { id: 'unit-token', type: 'circle', source: 'units', minzoom: 11.5, paint: { 'circle-color': ['get', 'tc'], 'circle-opacity': 0.92, 'circle-stroke-color': ['get', 'rc'], 'circle-stroke-width': 2.5, 'circle-radius': ['interpolate', ['exponential', 1.6], ['zoom'], 12, ['*', 6, ['get', 'k']], 14, ['*', 11.5, ['get', 'k']], 18.5, ['*', 38, ['get', 'k']]] } },
        { id: 'tower', type: 'symbol', source: 'towers', minzoom: 13.5, layout: { 'icon-image': ['get', 'img'], 'icon-size': iconSize(0.105, 0.36), 'icon-anchor': 'center', 'icon-allow-overlap': true, 'icon-ignore-placement': true, 'symbol-z-order': 'viewport-y' } },
        { id: 'unit', type: 'symbol', source: 'units', minzoom: 11.5, layout: { 'icon-image': ['get', 'img'], 'icon-size': iconSize(0.095, 0.32), 'icon-anchor': 'center', 'icon-offset': ['get', 'off'], 'icon-allow-overlap': true, 'icon-ignore-placement': true, 'symbol-z-order': 'viewport-y' } },
        { id: 'bar', type: 'symbol', source: 'bars', minzoom: 14.5, layout: { 'icon-image': ['get', 'icon'], 'icon-anchor': 'top', 'icon-offset': ['get', 'off'], 'icon-size': 0.5, 'icon-allow-overlap': true, 'icon-ignore-placement': true } },
        { id: 'shot', type: 'circle', source: 'shots', paint: { 'circle-color': '#F2558A', 'circle-radius': 3.5, 'circle-stroke-color': '#fff', 'circle-stroke-width': 1 } },
        { id: 'fx', type: 'circle', source: 'fx', paint: { 'circle-color': ['get', 'c'], 'circle-radius': ['get', 'r'], 'circle-opacity': ['get', 'o'] } },
        { id: 'home', type: 'symbol', source: 'homes', layout: { 'icon-image': 'hoa/home', 'icon-size': ['interpolate', ['exponential', 1.6], ['zoom'], 11, 0.16, 14, 0.2, 18.5, 0.6], 'icon-anchor': 'bottom', 'icon-allow-overlap': true, 'icon-ignore-placement': true, 'text-field': ['get', 'label'], 'text-font': bold, 'text-size': 12, 'text-anchor': 'top', 'text-offset': [0, 0.3], 'text-allow-overlap': true, 'text-ignore-placement': true, 'text-letter-spacing': 0.06 }, paint: { 'text-color': '#fff', 'text-halo-color': ['get', 'c'], 'text-halo-width': 3 } },
        { id: 'ent', type: 'symbol', source: 'ents', minzoom: 14.8, layout: { 'text-field': ['get', 'label'], 'text-font': bold, 'text-size': 10.5, 'text-letter-spacing': 0.05 }, paint: { 'text-color': '#fff', 'text-halo-color': ['get', 'c'], 'text-halo-width': 2.5 } },
      ] };
  }
  // repainting a look changes colours in place, so game layers and images survive
  function applyLook() { const P = LOOKS[G.look], set = (l, p, v) => map.setPaintProperty(l, p, v);
    set('bg', 'background-color', P.land);
    for (const pre of ['c-', '']) { set(pre + 'landcover', 'fill-color', ['match', ['get', 'class'], 'wood', P.wood, P.park]); set(pre + 'water', 'fill-color', P.water); set(pre + 'road-major-case', 'line-color', P.case); set(pre + 'road-major', 'line-color', P.major); }
    set('water-edge', 'line-color', P.waterEdge); set('tree', 'circle-color', ['match', ['get', 's'], 0, P.tree[0], 1, P.tree[1], P.tree[2]]); set('tree', 'circle-stroke-color', P.treeEdge); set('path', 'line-color', P.path);
    set('road-minor-case', 'line-color', P.case); set('road-minor', 'line-color', P.minor); set('bridge-case', 'line-color', P.bridge); set('bridge', 'line-color', ['case', MAJOR, P.major, P.minor]);
    set('bld', 'fill-color', bcol(P)); set('bld', 'fill-outline-color', P.bEdge); set('bld-3d', 'fill-extrusion-color', bcol(P)); set('bld-shadow', 'fill-opacity', P.shadow); set('road-dash', 'line-color', P.dash);
    set('place', 'text-color', P.text); set('place', 'text-halo-color', P.halo); set('road-name', 'text-color', P.roadText); set('road-name', 'text-halo-color', P.roadHalo); set('water-name', 'text-color', P.waterText); set('water-name', 'text-halo-color', P.waterHalo); stage.dataset.look = G.look; }
  let map = null;
  // small generated images: the + marker, lane arrows, health bars
  function genImages() {
    const cv = (w, h, fn) => { const c = document.createElement('canvas'); c.width = w; c.height = h; const x = c.getContext('2d'); fn(x); return x.getImageData(0, 0, w, h); };
    const plus = (fill, ring, cross) => cv(96, 96, x => { x.fillStyle = fill; x.beginPath(); x.arc(48, 48, 41, 0, 7); x.fill(); x.lineWidth = 8; x.strokeStyle = ring; x.stroke(); x.lineCap = 'round'; x.lineWidth = 11; x.strokeStyle = cross; x.beginPath(); x.moveTo(48, 26); x.lineTo(48, 70); x.moveTo(26, 48); x.lineTo(70, 48); x.stroke(); });
    map.addImage('plus', plus('#FFFFFF', '#E23D77', '#E23D77')); map.addImage('plus-hot', plus('#E23D77', '#FFFFFF', '#FFFFFF'));
    const chev = c => cv(28, 28, x => { x.fillStyle = c; x.beginPath(); x.moveTo(24, 14); x.lineTo(6, 3); x.lineTo(12, 14); x.lineTo(6, 25); x.closePath(); x.fill(); });
    map.addImage('chev', chev('#E23D77')); map.addImage('chev-w', chev('#FFFFFF')); map.addImage('chev-b', chev('#2F7FC1'));
    for (let i = 0; i <= 10; i++) map.addImage('hp' + i, cv(52, 12, x => { x.fillStyle = 'rgba(20,20,20,0.75)'; x.fillRect(0, 0, 52, 12); x.fillStyle = i > 5 ? '#57D977' : i > 2 ? '#F2B84B' : '#E5484D'; x.fillRect(2, 2, 48 * i / 10, 8); }));
  }
  const loadImg = (name, url) => new Promise(res => { if (map.hasImage(name)) { res(); return; } const im = new Image(); im.onload = () => { if (!map.hasImage(name)) map.addImage(name, im); res(); }; im.onerror = () => res(); im.src = url; });
  const loadTheme = theme => Promise.all(Object.values(THEMES[theme].files).concat(...Object.values(THEMES[theme].skins || {})).map(f => loadImg(theme + '/' + f, 'sprites/' + theme + '/' + f + '.png')));

  // ------------------------------------------------------------------ drawing the game onto the map
  const FC = features => ({ type: 'FeatureCollection', features }), pt = (c, p) => ({ type: 'Feature', geometry: { type: 'Point', coordinates: c }, properties: p });
  const circle = (Z, x, z, r, p) => { const ring = []; for (let i = 0; i <= 48; i++) { const a = i / 48 * Math.PI * 2; ring.push(Z.ll(x + Math.cos(a) * r, z + Math.sin(a) * r)); } return { type: 'Feature', geometry: { type: 'Polygon', coordinates: [ring] }, properties: p }; };
  function drawStatic() {
    const zones = [], lanes = [], homes = [], ents = [];
    for (const Z of [G.mine, G.theirs]) { const mine = Z === G.mine, c = mine ? '#E23D77' : '#2F7FC1', ring = circle(Z, 0, 0, Z.R, { c }); zones.push({ type: 'Feature', geometry: { type: 'LineString', coordinates: ring.geometry.coordinates[0] }, properties: { c } });
      for (const rt of Z.entrances.concat(Z.boatEnt)) { const col = rt.kind === 'water' ? '#4FB6E6' : rt.kind === 'path' ? '#F28DB2' : '#E85C93';
        if (mine) lanes.push({ type: 'Feature', geometry: { type: 'LineString', coordinates: rt.pts.map(p => Z.ll(p.x, p.z)) }, properties: { c: col } }); // the whole march route, drawn once
        const from = Math.max(0, rt.entry - 60), tail = [sample(rt, from)]; for (let i = 0; i < rt.pts.length; i++) if (rt.cum[i] > from) tail.push(rt.pts[i]);
        lanes.push({ type: 'Feature', geometry: { type: 'LineString', coordinates: tail.map(p => Z.ll(p.x, p.z)) }, properties: { c: rt.kind === 'water' ? '#8FD8F7' : c, icon: !mine ? 'chev-b' : rt.kind === 'road' ? 'chev' : 'chev-w' } });
        if (mine) ents.push(pt(Z.ll(rt.node.x, rt.node.z), { label: rt.kind === 'water' ? 'BY BOAT' : (rt.kind === 'path' ? 'ON FOOT VIA ' : 'VIA ') + rt.name.toUpperCase(), c: rt.kind === 'water' ? '#2F7FC1' : '#B32A5A' })); }
      homes.push(pt(Z.ll(0, 0), { label: mine ? 'YOUR HOUSE' : 'NEIGHBOR', c })); }
    map.getSource('zones').setData(FC(zones)); map.getSource('lanes').setData(FC(lanes)); map.getSource('homes').setData(FC(homes)); map.getSource('ents').setData(FC(ents));
  }
  function draw(now) {
    const th = G.theme, units = [], bars = [], shots = [], tracers = [], fx = [], areas = [];
    for (const Z of [G.mine, G.theirs]) {
      for (const e of Z.units) { const rem = e.rt.len - e.d, alt = e.def.air ? 8 + 22 * clamp(rem / 45, 0, 1) : 0, bob = e.def.water ? 0 : Math.abs(Math.sin(G.t * (e.def.boss ? 6 : 11) + e.ph)) * 3; units.push(pt(Z.ll(e.x, e.z - alt), { img: e.skin && e.skin.startsWith(G.theme + '/') && map.hasImage(e.skin) ? e.skin : imgName(th, e.type), k: e.def.k, off: [0, -bob * 3], tc: e.def.air ? '#DDF1FF' : '#FFFFFF', rc: Z === G.mine ? '#E5484D' : '#2F7FC1' })); if (e.hp < e.max) bars.push(pt(Z.ll(e.x, e.z - alt), { icon: 'hp' + Math.max(0, Math.round(e.hp / e.max * 10)), off: [0, 26 * e.def.k] })); }
      for (const s of Z.shots) shots.push(pt(Z.ll(s.x, s.z), {}));
      for (const l of Z.lines) tracers.push({ type: 'Feature', geometry: { type: 'LineString', coordinates: [Z.ll(l.a[0], l.a[1]), Z.ll(l.b[0], l.b[1])] }, properties: {} });
      for (const f of Z.fx) { const k = f.life / f.max; if (f.ring) areas.push(circle(Z, f.x, f.z, f.r * (1 - k * 0.7), { c: f.c, o: 0.25 * k })); else fx.push(pt(Z.ll(f.x, f.z), { c: f.c, r: f.r * (1.6 - k), o: k })); }
      for (const t of Z.towers) if (t.type === 'slow') areas.push(circle(Z, t.pad.x, t.pad.z, t.range * (0.35 + ((G.t * 0.8 + t.pad.x) % 1) * 0.65), { c: '#8FD8F7', o: t.busy ? 0.16 : 0.07 }));
    }
    // range preview: the spot under the pointer, or the selected defender
    const M = G.mine, m = G.menu; if (m) areas.push(circle(M, m.pad.x, m.pad.z, m.tower.range, { c: '#FFFFFF', o: 0.18 })); else if (G.hover && !G.hover.tower) areas.push(circle(M, G.hover.x, G.hover.z, TOWERS[G.sel].range * (G.hover.roof ? 1.2 : 1), { c: '#FFFFFF', o: 0.16 }));
    map.getSource('units').setData(FC(units)); map.getSource('bars').setData(FC(bars)); map.getSource('shots').setData(FC(shots)); map.getSource('tracers').setData(FC(tracers)); map.getSource('fx').setData(FC(fx)); map.getSource('areas').setData(FC(areas));
    if (padsDirty || G.hover !== draw.lastHover || now - (draw.padT || 0) > 120) { draw.lastHover = G.hover; draw.padT = now; padsDirty = false; const pulse = coachDone ? 1 + Math.sin(now / 300) * 0.05 : 1 + Math.sin(now / 150) * 0.14, list = [];
      if (!G.over) for (const p of M.pads) if (!p.tower) list.push(pt(M.ll(p.x, p.z), { icon: p === G.hover ? 'plus-hot' : 'plus', k: p === G.hover ? 1.25 : pulse }));
      map.getSource('pads').setData(FC(list)); }
    if (towersDirty) { towersDirty = false; const tw = []; for (const Z of [G.mine, G.theirs]) for (const t of Z.towers) tw.push(pt(Z.ll(t.pad.x, t.pad.z), { img: imgName(th, t.type), k: 1 + 0.16 * (t.level - 1), c: Z === G.mine ? '#25824A' : '#2F7FC1' })); map.getSource('towers').setData(FC(tw)); }
  }

  // ------------------------------------------------------------------ UI
  const ui = document.createElement('div'); ui.className = 'poc-ui';
  ui.innerHTML = '<div class="poc-top"><div class="poc-hud"><div class="poc-stat"><span id="poc-hpl">Curb appeal</span><b id="poc-hp">100%</b><i class="poc-bar"><i id="poc-hpbar"></i></i></div><div class="poc-stat"><span id="poc-cashl">Petty cash</span><b id="poc-cash">$0</b></div><div class="poc-stat"><span>Wave</span><b id="poc-wave">1</b></div><div class="poc-stat is-them"><span>Neighbor</span><b id="poc-thp">100%</b><i class="poc-bar"><i id="poc-thpbar"></i></i></div></div>'
    + '<div class="poc-ctl"><div class="poc-seg poc-picks"><label>Look<select id="poc-look"></select></label><label>Cast<select id="poc-theme"></select></label></div>'
    + '<div class="poc-seg"><button type="button" id="poc-tilt" aria-pressed="false">3D view</button><button type="button" id="poc-speed">1&times;</button><button type="button" id="poc-pause">Pause</button><button type="button" id="poc-snd" aria-pressed="false">Sound off</button><button type="button" id="poc-max" aria-pressed="false">Full screen</button></div></div></div>'
    + '<div class="poc-go" role="group" aria-label="Jump to"><button type="button" id="poc-go-me">My house</button><button type="button" id="poc-go-them">Neighbor</button><button type="button" id="poc-go-both">Both</button></div>'
    + '<div class="poc-nav" role="group" aria-label="Map view"><button type="button" id="poc-zin" aria-label="Zoom in">+</button><button type="button" id="poc-zout" aria-label="Zoom out">&minus;</button><button type="button" id="poc-north" aria-label="North up">N</button></div>'
    + '<div class="poc-banner" id="poc-banner" aria-live="polite"></div><div class="poc-next" id="poc-next" hidden><span id="poc-nexttext"></span><button type="button" id="poc-nextgo"></button></div><div class="poc-bubbles" id="poc-bubbles"></div>'
    + '<div class="poc-ring" id="poc-ring" role="group" aria-label="Defender" hidden><button type="button" id="poc-up"></button><button type="button" id="poc-sell"></button></div>'
    + '<button type="button" class="poc-start" id="poc-start"><b>Tap to play</b><small>Opens full screen. Tap a + to build. Drag to move, pinch to zoom.</small></button>'
    + '<div class="poc-over" id="poc-over" hidden><strong></strong><button type="button" id="poc-again">Play again</button></div>'
    + '<div class="poc-bottom"><div class="poc-statusrow"><p class="poc-status" id="poc-status" role="status"></p><button type="button" class="poc-undo" id="poc-undo" hidden>Undo</button></div><div class="poc-tray"><div class="poc-build" id="poc-build" role="radiogroup" aria-label="Defender to place"></div><button type="button" class="poc-send" id="poc-send"></button></div><p class="poc-attr">Map data &copy; OpenStreetMap contributors &middot; OpenFreeMap &copy; OpenMapTiles</p></div>';
  stage.appendChild(ui);
  const $ = id => document.getElementById(id), overEl = $('poc-over'), bannerEl = $('poc-banner'), bubblesEl = $('poc-bubbles'), statusEl = $('poc-status'), menuEl = $('poc-ring'), nextEl = $('poc-next');
  let lastHud = '', flash = null, flashT = 0, lastNext = '', bannerT = 0;
  function hud() { const M = G.mine, T = G.theirs; if (!M) return; const s = M.hp + '|' + Math.floor(M.cash) + '|' + G.wave + '|' + G.theme + '|' + T.hp + '|' + G.sel; if (s === lastHud) return; lastHud = s; const th = THEMES[G.theme];
    $('poc-hp').textContent = Math.round(M.hp) + '%'; $('poc-hpbar').style.width = M.hp + '%'; $('poc-cash').textContent = '$' + Math.floor(M.cash); $('poc-wave').textContent = Math.max(1, G.wave); $('poc-thp').textContent = Math.round(T.hp) + '%'; $('poc-thpbar').style.width = T.hp + '%'; $('poc-hpl').textContent = th.hp; $('poc-cashl').textContent = th.cash;
    for (const b of $('poc-build').children) { const t = b.dataset.t; b.classList.toggle('is-sel', t === G.sel); b.classList.toggle('is-poor', M.cash < TOWERS[t].cost); b.setAttribute('aria-checked', t === G.sel); }
    $('poc-send').classList.toggle('is-poor', M.cash < 40); if (G.menu) paintMenu(); }
  function status(msg) { const th = THEMES[G.theme]; if (msg) { flash = msg; flashT = 2.4; } const u = G.undo;
    statusEl.textContent = flashT > 0 && flash ? flash : G.over ? 'Game over.' : !coachDone ? 'Tap a + to build.' : u ? th.names[u.type] + ' built.' : th.names[G.sel] + ' selected. Tap a + to place it.';
    statusEl.classList.toggle('is-warn', flashT > 0 && !!flash); $('poc-undo').hidden = !u || flashT > 0; }
  function banner(text) { bannerEl.textContent = text.charAt(0).toUpperCase() + text.slice(1); bannerEl.classList.add('is-on'); bannerT = 4.2; }
  const bubbles = []; function say(Z, e, lines) { if (!lines || bubbles.length >= 3) return; const el = document.createElement('span'); el.textContent = lines[Math.floor(Math.random() * lines.length)]; bubblesEl.appendChild(el); bubbles.push({ Z, e, el, life: 2 }); }
  function updateBubbles(dt) { for (let i = bubbles.length - 1; i >= 0; i--) { const b = bubbles[i]; b.life -= dt; if (b.life <= 0 || (b.e && b.e.dead)) { b.el.remove(); bubbles.splice(i, 1); continue; } const p = map.project(b.Z.ll(b.e ? b.e.x : 0, b.e ? b.e.z : 0)); b.el.style.transform = 'translate(-50%,-100%) translate(' + p.x.toFixed(1) + 'px,' + (p.y - 46).toFixed(1) + 'px)'; b.el.style.opacity = clamp(b.life * 2, 0, 1); } }
  function buildTray() { const host = $('poc-build'), th = THEMES[G.theme]; host.textContent = '';
    for (const t of Object.keys(TOWERS)) { const b = document.createElement('button'); b.type = 'button'; b.dataset.t = t; b.setAttribute('role', 'radio'); const im = document.createElement('img'); im.alt = ''; im.draggable = false; im.src = 'sprites/' + imgName(G.theme, t) + '.png'; const nm = document.createElement('b'); nm.textContent = th.names[t]; const sm = document.createElement('small'), bl = document.createElement('span'); sm.textContent = '$' + TOWERS[t].cost; bl.className = 'poc-bl'; bl.textContent = ' · ' + TOWERS[t].blurb; sm.appendChild(bl); b.append(im, nm, sm);
      b.addEventListener('click', () => { G.sel = t; closeMenu(); lastHud = ''; hud(); flashT = 0; status(); }); host.appendChild(b); }
    $('poc-send').innerHTML = '<b>Send ' + th.names.swarm + '</b><small>$40 · +$4 a wave</small>'; lastHud = ''; hud(); }

  // one tap builds: the selected defender goes on the + you tap. Undo takes it back for a full refund.
  function place(pad) {
    const M = G.mine, th = THEMES[G.theme]; if (G.over) return; closeMenu();
    const t = build(M, pad, G.sel); if (!t) { status('Not enough ' + th.cash.toLowerCase() + '. ' + th.names[G.sel] + ' costs $' + TOWERS[G.sel].cost + '.'); return; }
    sfx('build'); M.fx.push({ x: pad.x, z: pad.z, life: 0.35, max: 0.35, c: '#FFFFFF', r: 16 }); coachDone = true; if (G.frozen) { G.frozen = false; G.gap = 5; } G.undo = t; flashT = 0; lastHud = ''; hud(); status();
  }
  $('poc-undo').addEventListener('click', () => { const t = G.undo; if (!t || !t.pad.tower) return; G.mine.cash += t.spent; removeTower(t); G.undo = null; lastHud = ''; hud(); status(); });
  // tapping a placed defender: upgrade or sell, one tap each
  function openMenu(t) { G.menu = { tower: t, pad: t.pad }; menuEl.hidden = false; paintMenu(); placeMenu(); }
  function closeMenu() { if (!G.menu) return; G.menu = null; menuEl.hidden = true; }
  function paintMenu() { const t = G.menu.tower, up = $('poc-up'); up.hidden = t.level >= 3; up.innerHTML = '<b>Upgrade</b><small>$' + upCost(t) + '</small>'; up.classList.toggle('is-poor', G.mine.cash < upCost(t)); $('poc-sell').innerHTML = '<b>Sell</b><small>+$' + sellValue(t) + '</small>'; }
  $('poc-up').addEventListener('click', () => { const m = G.menu; if (!m) return; const t = m.tower, c = upCost(t); if (G.mine.cash < c) { status('Not enough ' + THEMES[G.theme].cash.toLowerCase() + ' to upgrade.'); return; } G.mine.cash -= c; t.spent += c; t.level++; t.dmgK = 1 + 0.5 * (t.level - 1); t.range *= 1.08; towersDirty = true; sfx('build'); lastHud = ''; hud(); });
  $('poc-sell').addEventListener('click', () => { const m = G.menu; if (!m) return; G.mine.cash += sellValue(m.tower); if (G.undo === m.tower) G.undo = null; removeTower(m.tower); closeMenu(); sfx('pop'); lastHud = ''; hud(); status(); });
  $('poc-send').addEventListener('click', () => { const M = G.mine, T = G.theirs, th = THEMES[G.theme]; if (G.over) return; if (G.frozen) { status('Build a defender first.'); return; } if (M.cash < 40) { status('Sending costs $40.'); return; } M.cash -= 40; G.sends++; const rt = T.pathEnt[G.sends % T.pathEnt.length], hpK = 1 + Math.max(0, G.wave - 1) * 0.2; for (let i = 0; i < 6; i++) T.queue.push({ at: T.waveT + 0.5 + i * 0.4, type: 'swarm', rt, hpK }); T.queue.sort((a, b) => a.at - b.at); sfx('honk'); lastHud = ''; hud(); status('Sent ' + th.names.swarm + ' ×6 from your door. You earn +$' + G.sends * 4 + ' every wave.'); });
  $('poc-nextgo').addEventListener('click', () => startWave(true));
  $('poc-again').addEventListener('click', () => { reset(); fit('me', 600); });
  function paintNext() { const show = !!G.next && !G.frozen && !G.over; if (nextEl.hidden === show) nextEl.hidden = !show; if (!show) return; const sec = Math.max(0, Math.ceil(G.gap)), key = G.next.w + '|' + sec + '|' + G.theme; if (key === lastNext) return; lastNext = key; const tx = $('poc-nexttext'), th = THEMES[G.theme], lead = document.createElement('b'); tx.textContent = ''; tx.title = G.next.mine.text; lead.textContent = 'Wave ' + G.next.w + ' in ' + sec + 's'; tx.appendChild(lead); // who is coming, as pictures: fits one line on a phone
    for (const k of Object.keys(G.next.mine.n)) { const c = G.next.mine.n[k]; if (!c) continue; const im = document.createElement('img'); im.alt = th.names[k] || k; im.draggable = false; im.src = 'sprites/' + imgName(G.theme, k) + '.png'; tx.append(im, '\u00D7' + c); } $('poc-nextgo').textContent = 'Start +$' + Math.round(Math.max(0, G.gap) * 2); }
  function placeMenu() { const m = G.menu; if (!m) return; const p = map.project(G.mine.ll(m.pad.x, m.pad.z)), w = menuEl.offsetWidth, h = menuEl.offsetHeight, r = mapEl.getBoundingClientRect(), top = ui.firstChild.offsetHeight + 16, above = p.y - h - 54 > top; menuEl.style.transform = 'translate(' + clamp(p.x - w / 2, 8, Math.max(8, r.width - w - 8)).toFixed(1) + 'px,' + (above ? p.y - h - 54 : p.y + 16).toFixed(1) + 'px)'; }

  // sound: tiny synth, off until asked
  let actx = null, sndOn = false; const lastS = {};
  function sfx(kind) { if (!sndOn || !actx) return; const now = actx.currentTime; if (lastS[kind] && now - lastS[kind] < 0.07) return; lastS[kind] = now; const o = actx.createOscillator(), g = actx.createGain(); o.connect(g); g.connect(actx.destination);
    const P = { honk: ['sawtooth', 330, 250, 0.16, 0.05], pew: ['square', 900, 500, 0.05, 0.015], thunk: ['triangle', 160, 60, 0.14, 0.07], pop: ['sine', 500, 900, 0.07, 0.04], hit: ['sawtooth', 120, 70, 0.25, 0.06], build: ['sine', 440, 880, 0.12, 0.05], whoosh: ['sawtooth', 200, 90, 0.3, 0.03], lose: ['triangle', 300, 80, 0.9, 0.07] }[kind]; if (!P) return;
    o.type = P[0]; o.frequency.setValueAtTime(P[1], now); o.frequency.exponentialRampToValueAtTime(P[2], now + P[3]); g.gain.setValueAtTime(P[4], now); g.gain.exponentialRampToValueAtTime(0.0001, now + P[3]); o.start(now); o.stop(now + P[3] + 0.02); }
  $('poc-snd').addEventListener('click', e => { sndOn = !sndOn; if (sndOn && !actx) { try { actx = new (window.AudioContext || window.webkitAudioContext)(); } catch (err) { sndOn = false; } } if (actx && sndOn) actx.resume(); e.currentTarget.textContent = sndOn ? 'Sound on' : 'Sound off'; e.currentTarget.setAttribute('aria-pressed', sndOn); if (sndOn) sfx('honk'); });
  let paused = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches; $('poc-pause').textContent = paused ? 'Play' : 'Pause';
  $('poc-pause').addEventListener('click', e => { paused = !paused; e.currentTarget.textContent = paused ? 'Play' : 'Pause'; });
  $('poc-speed').addEventListener('click', e => { G.speed = G.speed === 1 ? 2 : G.speed === 2 ? 3 : 1; e.currentTarget.innerHTML = G.speed + '&times;'; });

  // ------------------------------------------------------------------ camera: a normal map. Drag to move, pinch or scroll to zoom.
  const isMax = () => stage.classList.contains('is-max'), coarse = !!(window.matchMedia && window.matchMedia('(pointer: coarse)').matches);
  const insets = () => { const box = ui.getBoundingClientRect(), go = ui.querySelector('.poc-go').getBoundingClientRect(); return { top: Math.max(ui.firstChild.offsetHeight, go.bottom - box.top) + 22 + 58, bottom: ui.lastChild.offsetHeight + 16, left: 12, right: 12 }; }; // the frame has to clear every control, the jump buttons included
  const boundsOf = (Zs, k) => { let w = 180, s = 90, e = -180, n = -90; for (const Z of Zs) for (const [x, z] of [[-Z.R * k, -Z.R * k], [Z.R * k, Z.R * k]]) { const [lo, la] = Z.ll(x, z); w = Math.min(w, lo); e = Math.max(e, lo); s = Math.min(s, la); n = Math.max(n, la); } return [[w, s], [e, n]]; };
  function fit(which, ms) { if (!map) return; const Zs = which === 'me' ? [G.mine] : which === 'them' ? [G.theirs] : [G.mine, G.theirs], [[w, s], [e, n]] = boundsOf(Zs, Zs.length > 1 ? 1.02 : 0.78), pad = insets(), box = mapEl.getBoundingClientRect();
    const lat = (s + n) / 2, mx = (e - w) * 111320 * Math.cos(lat * Math.PI / 180), my = (n - s) * 111320, aw = Math.max(120, box.width - pad.left - pad.right), ah = Math.max(120, box.height - pad.top - pad.bottom), mpp = Math.max(mx / aw, my / ah);
    const zoom = clamp(Math.log2(78271.517 * Math.cos(lat * Math.PI / 180) / mpp), 11, 18), dx = (pad.right - pad.left) / 2 * mpp, dy = (pad.bottom - pad.top) / 2 * mpp; // shift the centre so the frame sits in the uncovered area
    map.easeTo({ center: [(w + e) / 2 + dx / (111320 * Math.cos(lat * Math.PI / 180)), lat - dy / 111320], zoom, bearing: 0, duration: ms == null ? 900 : ms }); }
  function gestures() { const on = !coarse || isMax(); for (const h of ['dragPan', 'touchZoomRotate', 'doubleClickZoom', 'keyboard', 'dragRotate']) map[h][on ? 'enable' : 'disable'](); if (isMax()) map.scrollZoom.enable(); else map.scrollZoom.disable(); }
  function setMax(on) { stage.classList.toggle('is-max', on); document.documentElement.style.overflow = on ? 'hidden' : ''; const b = $('poc-max'); b.textContent = on ? 'Exit' : 'Full screen'; b.setAttribute('aria-pressed', on); if (map) { map.resize(); gestures(); fit('me', 0); } }
  $('poc-max').addEventListener('click', () => setMax(!isMax())); $('poc-start').addEventListener('click', () => setMax(true));
  document.addEventListener('keydown', ev => { if (ev.key === 'Escape' && isMax()) setMax(false); });
  $('poc-zin').addEventListener('click', () => map.zoomIn({ duration: 250 })); $('poc-zout').addEventListener('click', () => map.zoomOut({ duration: 250 })); $('poc-north').addEventListener('click', () => map.easeTo({ bearing: 0, duration: 400 }));
  $('poc-go-me').addEventListener('click', () => fit('me')); $('poc-go-them').addEventListener('click', () => fit('them')); $('poc-go-both').addEventListener('click', () => fit('both'));
  $('poc-tilt').addEventListener('click', e => { G.view = G.view === 'top' ? '3d' : 'top'; const d3 = G.view === '3d'; e.currentTarget.textContent = d3 ? 'Top-down' : '3D view'; e.currentTarget.setAttribute('aria-pressed', d3); map.setLayoutProperty('bld-3d', 'visibility', d3 ? 'visible' : 'none'); map.setLayoutProperty('bld', 'visibility', d3 ? 'none' : 'visible'); map.setLayoutProperty('bld-shadow', 'visibility', d3 ? 'none' : 'visible'); map.easeTo({ pitch: d3 ? 55 : 0, duration: 700 }); });
  const near = (list, pos, point, slop) => { const out = []; for (const o of list) { const p = map.project(pos(o)), d = Math.hypot(p.x - point.x, p.y - point.y); if (d < slop) out.push({ o, d, p }); } return out.sort((a, b) => a.d - b.d); };
  function onTap(e) {
    if (!G.mine || G.over) return; if (coarse && !isMax()) return; const M = G.mine, slop = coarse ? 36 : 26;
    const c = near(M.pads.filter(p => !p.tower), p => M.ll(p.x, p.z), e.point, slop), t = near(M.towers, t => M.ll(t.pad.x, t.pad.z), { x: e.point.x, y: e.point.y + 14 }, slop + 6);
    if (t.length && (!c.length || t[0].d <= c[0].d)) { if (G.menu && G.menu.tower === t[0].o) closeMenu(); else openMenu(t[0].o); return; } // whichever is nearer the finger wins: a defender or an empty spot
    if (c.length > 1 && c[1].d - c[0].d < 10) { map.easeTo({ center: e.lngLat, zoom: map.getZoom() + 1.1, duration: 350 }); status('Zoomed in. Tap the + you want.'); return; } // two spots under one finger: zoom rather than guess
    if (c.length) { place(c[0].o); return; }
    closeMenu();
  }

  // ------------------------------------------------------------------ boot + loop
  const fill = (sel, items, cur) => { for (const [v, t] of items) { const o = document.createElement('option'); o.value = v; o.textContent = t; if (v === cur) o.selected = true; sel.appendChild(o); } };
  fill($('poc-look'), Object.keys(LOOKS).map(k => [k, LOOKS[k].name]), G.look); fill($('poc-theme'), Object.keys(THEMES).map(k => [k, THEMES[k].name]), G.theme);
  function setLook(id) { G.look = id; $('poc-look').value = id; if (map) applyLook(); }
  function setTheme(id) { G.theme = id; $('poc-theme').value = id; return loadTheme(id).then(() => { buildTray(); towersDirty = true; if (G.next) G.next = planWave(G.next.w); lastNext = ''; status(); }); }
  $('poc-look').addEventListener('change', e => setLook(e.target.value)); $('poc-theme').addEventListener('change', e => setTheme(e.target.value));
  let visible = true; if (window.IntersectionObserver) new IntersectionObserver(es => { visible = es[0].isIntersecting; }).observe(stage);
  let last = performance.now();
  function frame(now) {
    requestAnimationFrame(frame); const raw = Math.min(0.05, (now - last) / 1000); last = now; if (!visible || document.hidden || !map || !G.mine || window.MapTDHold) return; // the Level 1 sample covers the screen while it plays
    if (!paused) { for (let i = 0; i < G.speed; i++) step(raw); if (bannerT > 0) { bannerT -= raw; if (bannerT <= 0) bannerEl.classList.remove('is-on'); } }
    if (flashT > 0) { flashT -= raw; if (flashT <= 0) status(); }
    draw(now); placeMenu(); paintNext(); updateBubbles(raw); hud();
  }
  const json = url => fetch(url).then(r => { if (!r.ok) throw new Error(url); return r.json(); });
  Promise.all([json('maps/amsterdam.json'), json('maps/amstelveld.json'), json('tiles/index.json'), json('maps/link-amsterdam-amstelveld.json')]).then(([a, b, idx, link]) => {
    tileIndex = new Set(idx.tiles); G.mine = makeZone(a, 'me', link, b); G.theirs = makeZone(b, 'them', link, a);
    const bb = idx.wide || idx.bbox;
    map = new ML.Map({ container: mapEl, style: styleFor(LOOKS[G.look], idx), center: [G.mine.lon, G.mine.lat], zoom: 15.6, minZoom: 11, maxZoom: 19.5, maxPitch: 60, attributionControl: false, pixelRatio: Math.min(window.devicePixelRatio || 1, 2), pitchWithRotate: false, touchPitch: false, fadeDuration: 0, renderWorldCopies: false, maxBounds: LIVE ? undefined : [[bb[0], bb[1]], [bb[2], bb[3]]] });
    map.on('load', () => {
      genImages(); Promise.all([loadImg('hoa/home', 'sprites/hoa/home.png'), loadTheme('hoa'), loadTheme(G.theme)]).then(() => {
        buildTray(); drawStatic(); reset(); gestures(); fit('me', 0); stage.dataset.look = G.look; stage.classList.add('is-ready'); requestAnimationFrame(frame);
      });
      map.on('click', onTap);
      map.on('mousemove', e => { if (!G.mine) return; const c = near(G.mine.pads.filter(p => !p.tower), p => G.mine.ll(p.x, p.z), e.point, 26); G.hover = c.length ? c[0].o : null; map.getCanvas().style.cursor = G.hover || near(G.mine.towers, t => G.mine.ll(t.pad.x, t.pad.z), { x: e.point.x, y: e.point.y + 14 }, 30).length ? 'pointer' : ''; });
      map.on('mouseout', () => { G.hover = null; });
      // on desktop the embedded map zooms with the wheel only after you click it, so the page still scrolls past
      mapEl.addEventListener('pointerdown', ev => { if (ev.pointerType === 'touch' && !isMax()) return; map.scrollZoom.enable(); });
      stage.addEventListener('pointerleave', () => { if (!isMax()) map.scrollZoom.disable(); });
      mapEl.addEventListener('click', () => { if (coarse && !isMax()) setMax(true); });
    });
  }).catch(() => { stage.insertAdjacentHTML('beforeend', '<p class="poc-msg">The map data did not load.</p>'); });
  window.MapTD = { G, get map() { return map; }, fit, setTheme, setLook, THEMES, LOOKS,
    select(kind, id) { if (kind === 'look') setLook(id); else if (kind === 'theme') setTheme(id); stage.scrollIntoView({ behavior: 'smooth', block: 'center' }); } };
})();
