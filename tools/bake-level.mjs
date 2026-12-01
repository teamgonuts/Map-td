#!/usr/bin/env node
// Bake a campaign level: a landmark the visitors pour out of, the real routes they take to a line of
// goals (for Centraal Station: the bridges over the first canal ring), a boat route, and build spots.
// Usage: npm run bake-level -- <slug>    (reads tools/levels/<slug>.json, writes poc/maps/level-<slug>.json)
import { readFileSync, writeFileSync } from 'node:fs';
import { buildGraph, inRings, loadTiles, nearest, projection, route, simplify } from './lib/tilegraph.mjs';

const slug = process.argv[2]; if (!slug) { console.error('usage: bake-level.mjs <slug>'); process.exit(1); }
const spec = JSON.parse(readFileSync(`tools/levels/${slug}.json`, 'utf8')), MARGIN = 350, ROAD_W = { A: 17, B: 14, C: 12, S: 7, F: 4 };
const all = [spec.start.ll, spec.landmark.ll, ...spec.lanes.flatMap(l => [l.ll, ...(l.via || [])])];
const lon0 = (Math.min(...all.map(p => p[0])) + Math.max(...all.map(p => p[0]))) / 2, lat0 = (Math.min(...all.map(p => p[1])) + Math.max(...all.map(p => p[1]))) / 2;
const proj = projection(lat0, lon0), { toM, toLL } = proj, M = ll => toM(ll[0], ll[1]), pts = all.map(M);
const box = { x0: Math.min(...pts.map(p => p[0])) - MARGIN, x1: Math.max(...pts.map(p => p[0])) + MARGIN, y0: Math.min(...pts.map(p => p[1])) - MARGIN, y1: Math.max(...pts.map(p => p[1])) + MARGIN };
const tiles = await loadTiles(box, proj, { polygons: true }), g = buildGraph(tiles.roads, box), wg = buildGraph(tiles.canals, box);

// point tests against the map: water, buildings, and how close the nearest street is
const bbox = rings => { let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9; for (const r of rings) for (const [x, y] of r) { if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; } return [x0, y0, x1, y1]; };
const water = tiles.water.map(rings => ({ rings, bb: bbox(rings) })), blds = tiles.buildings.map(b => ({ ...b, bb: bbox(b.rings) }));
const hit = (list, x, y) => list.some(f => x >= f.bb[0] && x <= f.bb[2] && y >= f.bb[1] && y <= f.bb[3] && inRings(f.rings, x, y));
const inWater = (x, y) => hit(water, x, y), inBld = (x, y) => hit(blds, x, y);
const segDist = (px, py, a, b) => { const dx = b.x - a.x, dy = b.y - a.y, L2 = dx * dx + dy * dy || 1, t = Math.max(0, Math.min(1, ((px - a.x) * dx + (py - a.y) * dy) / L2)); return Math.hypot(px - a.x - t * dx, py - a.y - t * dy); };
const clear = (x, y, extra) => g.edgeList.every(e => segDist(x, y, g.nodes[e.a], g.nodes[e.b]) >= ROAD_W[e.c] / 2 + extra);

// lanes: start -> (via points) -> the goal bridge
const walkable = n => n.adj.length > 0, COST = { street: a => (a.c === 'F' ? a.len * 1.6 : a.len * (a.c === 'S' ? 1.3 : 1)), main: a => a.len * ({ A: 0.7, B: 0.8, C: 1.3, S: 2.2, F: 1.8 })[a.c], foot: a => a.len * (a.c === 'F' ? 0.8 : 1) };
const node = (ll, max = 80) => { const n = nearest(g, M(ll), walkable, max); if (n < 0) throw new Error('nothing walkable near ' + ll); return n; };
const startNode = node(spec.start.ll), length = p => { let L = 0; for (let i = 1; i < p.length; i++) L += Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1]); return L; };
const lanes = spec.lanes.map(l => { const stops = [startNode, ...(l.via || []).map(v => node(v)), node(l.ll, 60)]; let path = [];
  for (let i = 0; i + 1 < stops.length; i++) { const r = route(g, stops[i], stops[i + 1], COST[l.cost || 'street']); if (!r) throw new Error('no route for lane ' + l.id); path = path.concat(i ? r.pts.slice(1) : r.pts); }
  const goal = M(l.ll); if (Math.hypot(goal[0] - path[path.length - 1][0], goal[1] - path[path.length - 1][1]) > 2) path.push(goal); // finish on the middle of the bridge
  return { id: l.id, goal: l.goal, name: l.name || '', kind: 'road', path }; });

// the boat route along the ring, on the waterway graph
let boat = null;
if (spec.boat) { const a = nearest(wg, M(spec.boat.from), walkable, 200), b = nearest(wg, M(spec.boat.to), walkable, 120), r = a >= 0 && b >= 0 ? route(wg, a, b, e => e.len) : null; if (r) boat = { len: Math.round(r.len), pts: simplify(r.pts, 0.8).map(p => toLL(p[0], p[1])) }; }

// build spots: beside each lane, on open ground or a rooftop, never on water or in a street
const PAD = Object.assign({ first: 60, step: 34, spacing: 44, max: Infinity }, spec.pads), pads = [], sample = (path, d) => { let acc = 0; for (let i = 1; i < path.length; i++) { const L = Math.hypot(path[i][0] - path[i - 1][0], path[i][1] - path[i - 1][1]); if (acc + L >= d) { const t = (d - acc) / (L || 1); return { x: path[i - 1][0] + (path[i][0] - path[i - 1][0]) * t, y: path[i - 1][1] + (path[i][1] - path[i - 1][1]) * t, dx: (path[i][0] - path[i - 1][0]) / (L || 1), dy: (path[i][1] - path[i - 1][1]) / (L || 1) }; } acc += L; } return null; };
lanes.forEach((ln, li) => { const L = length(ln.path); for (let d = PAD.first; d < L - 20; d += PAD.step) { const s = sample(ln.path, d); if (!s) continue;
  for (const side of [1, -1]) for (const off of [11, 14, 18, 23, 29, 36]) { const x = s.x - s.dy * side * off, y = s.y + s.dx * side * off; if (!clear(x, y, 3.5)) continue; if ([[0, 0], [5, 0], [-5, 0], [0, 5], [0, -5]].some(([ax, ay]) => inWater(x + ax, y + ay))) continue;
    if (pads.every(p => Math.hypot(p.x - x, p.y - y) > PAD.spacing)) pads.push({ x, y, roof: inBld(x, y) ? 1 : 0, lane: li, d: Math.round(d) }); break; } } });
// and a few on the quays, so boats on the ring can be reached
if (boat) { const path = boat.pts.map(M), L = length(path); for (let d = 120; d < L - 30; d += 70) { const s = sample(path, d); if (!s) continue;
  for (const side of [1, -1]) for (const off of [14, 18, 22, 27, 33]) { const x = s.x - s.dy * side * off, y = s.y + s.dx * side * off; if (!clear(x, y, 3.5) || [[0, 0], [5, 0], [-5, 0], [0, 5], [0, -5]].some(([ax, ay]) => inWater(x + ax, y + ay))) continue;
    if (pads.every(p => Math.hypot(p.x - x, p.y - y) > 50)) pads.push({ x, y, roof: inBld(x, y) ? 1 : 0, lane: -1, d: Math.round(d) }); break; } } }

// the landmark: merge the building pieces near the point and fit an oriented box, so the game knows where the front is
const lm = M(spec.landmark.ll), piece = blds.filter(b => { const cx = (b.bb[0] + b.bb[2]) / 2, cy = (b.bb[1] + b.bb[3]) / 2; return Math.hypot(cx - lm[0], cy - lm[1]) < 230 && (b.bb[2] - b.bb[0]) * (b.bb[3] - b.bb[1]) > 1500 && inRings(b.rings, lm[0], lm[1]) || Math.hypot(cx - lm[0], cy - lm[1]) < 60; });
let landmark = null;
if (piece.length) { const P = piece.flatMap(b => b.rings.flat()); let best = null;
  for (let deg = 0; deg < 180; deg += 0.5) { const c = Math.cos(deg * Math.PI / 180), s = Math.sin(deg * Math.PI / 180); let u0 = 1e9, u1 = -1e9, v0 = 1e9, v1 = -1e9; for (const [x, y] of P) { const u = x * c + y * s, v = -x * s + y * c; if (u < u0) u0 = u; if (u > u1) u1 = u; if (v < v0) v0 = v; if (v > v1) v1 = v; } const area = (u1 - u0) * (v1 - v0); if (!best || area < best.area) best = { area, c, s, u0, u1, v0, v1 }; }
  const { c, s } = best, at = (u, v) => [u * c - v * s, u * s + v * c], long = best.u1 - best.u0 >= best.v1 - best.v0, st = M(spec.start.ll);
  const sides = long ? [[at((best.u0 + best.u1) / 2, best.v0), at((best.u0 + best.u1) / 2, best.v1)], best.u1 - best.u0, best.v1 - best.v0] : [[at(best.u0, (best.v0 + best.v1) / 2), at(best.u1, (best.v0 + best.v1) / 2)], best.v1 - best.v0, best.u1 - best.u0];
  const [mids, width, depth] = sides, front = Math.hypot(mids[0][0] - st[0], mids[0][1] - st[1]) < Math.hypot(mids[1][0] - st[0], mids[1][1] - st[1]) ? 0 : 1, f = mids[front], back = mids[1 - front];
  landmark = { name: spec.landmark.name, front: toLL(f[0], f[1]), width: Math.round(width), depth: Math.round(depth), faces: Math.round((Math.atan2(f[0] - back[0], f[1] - back[1]) * 180 / Math.PI + 360) % 360),
    // The map's own blocks for this building, so the game can draw its own model in their place. The tiles merge
    // every building of one height and colour into a single feature, so a feature can only be hidden whole, by id:
    // `hide` lists the features that are mostly this building, `keep` hands back their pieces that stand elsewhere,
    // and `cover` is the footprint to paint over the low roofs that share a feature with half the city.
    ...(() => { const inBox = r => { const bb = bbox([r]), x = (bb[0] + bb[2]) / 2, y = (bb[1] + bb[3]) / 2, u = x * c + y * s, v = -x * s + y * c; return u > best.u0 - 5 && u < best.u1 + 5 && v > best.v0 - 5 && v < best.v1 + 5; };
      const area = r => { let a = 0; for (let i = 0; i < r.length; i++) { const p = r[i], q = r[(i + 1) % r.length]; a += p[0] * q[1] - q[0] * p[1]; } return a / 2; }, ll = r => r.map(q => toLL(q[0], q[1]));
      const hide = new Set(), keep = [], cover = [], seen = new Set(), once = r => { const k = r.slice(0, 3).map(q => q.map(Math.round)).join(';'); if (seen.has(k)) return false; seen.add(k); return true; };
      for (const b of blds) { if (b.id == null) continue; const polys = []; for (const r of b.rings) { if (area(r) < 0 || !polys.length) polys.push([r]); else polys[polys.length - 1].push(r); } // outer rings run clockwise with north up; holes follow their outer ring
        const inside = polys.filter(p => inBox(p[0])), outside = polys.filter(p => !inBox(p[0])); if (!inside.length) continue;
        for (const p of inside) if (-area(p[0]) > 2000 && once(p[0])) cover.push(ll(p[0]));
        if (outside.length > 15) continue; hide.add(b.id); for (const p of outside) if (once(p[0])) keep.push({ h: b.h || 10, rings: p.map(ll) }); }
      return { hide: [...hide].sort((p, q) => p - q), keep, cover }; })() }; }

// an intro level wants only a handful of spots: thin them evenly along the routes
if (pads.length > PAD.max) { const keep = new Set(); for (let i = 0; i < PAD.max; i++) keep.add(Math.round(i * (pads.length - 1) / (PAD.max - 1))); for (let i = pads.length - 1; i >= 0; i--) if (!keep.has(i)) pads.splice(i, 1); }
const out = { slug, label: spec.label, hold: spec.hold || '', center: [+lat0.toFixed(6), +lon0.toFixed(6)], tiles: tiles.version, attribution: 'OpenFreeMap © OpenMapTiles · Data © OpenStreetMap contributors',
  start: { name: spec.start.name, ll: toLL(g.nodes[startNode].x, g.nodes[startNode].y) }, landmark,
  lanes: lanes.map(l => ({ id: l.id, goal: l.goal, name: l.name, kind: l.kind, len: Math.round(length(l.path)), pts: simplify(l.path, 0.6).map(p => toLL(p[0], p[1])) })), boat,
  pads: pads.map(p => [...toLL(p.x, p.y), p.roof, p.lane, p.d]) };
const file = `poc/maps/level-${slug}.json`; writeFileSync(file, JSON.stringify(out));
console.log(`${file}: graph ${g.nodes.length} nodes/${g.edges} edges; lanes ${out.lanes.map(l => `${l.id} ${l.len} m, ${l.pts.length} pts`).join('; ')}; boat ${boat ? boat.len + ' m' : 'none'}; ${pads.length} build spots (${pads.filter(p => p.roof).length} on roofs); landmark ${landmark ? `${landmark.width} x ${landmark.depth} m, front faces ${landmark.faces} deg` : 'not found'}`);
