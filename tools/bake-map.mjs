#!/usr/bin/env node
// Bake the neighbourhood around a point into a compact "board" JSON (local metres).
// Source: OpenFreeMap z14 vector tiles (OpenMapTiles schema, OpenStreetMap data) — no API key.
// Usage: npm run bake-map -- <slug> <lat> <lon> <radiusMetres> "<label>" [out.json]
// The same steps (fetch tiles -> project -> clip -> graph) will run in the browser in the real game.
import { writeFileSync } from 'node:fs';
import { VectorTile } from '@mapbox/vector-tile';
import { PbfReader as Pbf } from 'pbf';

const [slug, latS, lonS, rS, label, outPath] = process.argv.slice(2);
if (!slug || !latS || !lonS) {
  console.error('usage: bake-map.mjs <slug> <lat> <lon> <radius> "<label>" [out.json]');
  process.exit(1);
}
const lat0 = +latS, lon0 = +lonS, R = +(rS || 300), Z = 14;
const UA = 'map-td-dev/0.1 (hobby game prototype)';

// ---------- projection helpers
const mPerLat = 111320, mPerLon = 111320 * Math.cos(lat0 * Math.PI / 180);
const r1 = v => Math.round(v * 10) / 10;
const lon2x = lon => (lon + 180) / 360 * 2 ** Z;
const lat2y = lat => (1 - Math.log(Math.tan(lat * Math.PI / 180) + 1 / Math.cos(lat * Math.PI / 180)) / Math.PI) / 2 * 2 ** Z;
const x2lon = x => x / 2 ** Z * 360 - 180;
const y2lat = y => Math.atan(Math.sinh(Math.PI * (1 - 2 * y / 2 ** Z))) * 180 / Math.PI;
const inR = (x, y, r = R) => x * x + y * y <= r * r;

// ---------- geometry helpers
function clipLineToRect(pts, lo, hi) { // Liang–Barsky per segment; returns array of polylines
  const out = []; let cur = null;
  for (let i = 0; i < pts.length - 1; i++) {
    const [x0, y0] = pts[i], [x1, y1] = pts[i + 1]; const dx = x1 - x0, dy = y1 - y0;
    let t0 = 0, t1 = 1, ok = true;
    for (const [p, q] of [[-dx, x0 - lo], [dx, hi - x0], [-dy, y0 - lo], [dy, hi - y0]]) {
      if (p === 0) { if (q < 0) { ok = false; break; } } else { const r = q / p; if (p < 0) { if (r > t1) { ok = false; break; } if (r > t0) t0 = r; } else { if (r < t0) { ok = false; break; } if (r < t1) t1 = r; } }
    }
    if (!ok) { cur = null; continue; }
    const a = [x0 + t0 * dx, y0 + t0 * dy], b = [x0 + t1 * dx, y0 + t1 * dy];
    if (cur && t0 === 0) cur.push(b); else { cur = [a, b]; out.push(cur); }
    if (t1 < 1) cur = null;
  }
  return out;
}
function clipPolyToRect(ring, lo, hi) { // Sutherland–Hodgman
  let p = ring;
  const edges = [[0, lo, 1], [0, hi, -1], [1, lo, 1], [1, hi, -1]];
  for (const [ax, v, s] of edges) {
    const inside = q => s * (q[ax] - v) >= 0; const res = [];
    for (let i = 0; i < p.length; i++) {
      const a = p[i], b = p[(i + 1) % p.length], ia = inside(a), ib = inside(b);
      if (ia) res.push(a);
      if (ia !== ib) { const t = (v - a[ax]) / (b[ax] - a[ax]); res.push([a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])]); }
    }
    p = res; if (p.length < 3) return [];
  }
  return p;
}
function ringArea(p) { let s = 0; for (let i = 0, n = p.length; i < n; i++) { const a = p[i], b = p[(i + 1) % n]; s += a[0] * b[1] - b[0] * a[1]; } return s / 2; }
function centroid(p) { let x = 0, y = 0; for (const q of p) { x += q[0]; y += q[1]; } return [x / p.length, y / p.length]; }
const flat = pts => pts.flatMap(p => [r1(p[0]), r1(p[1])]);
function nearOrigin(pts, r) { for (let i = 0; i < pts.length - 1; i++) { const a = pts[i], b = pts[i + 1], dx = b[0] - a[0], dy = b[1] - a[1], L2 = dx * dx + dy * dy || 1, t = Math.max(0, Math.min(1, -(a[0] * dx + a[1] * dy) / L2)); if (Math.hypot(a[0] + t * dx, a[1] + t * dy) <= r) return true; } return false; }

// ---------- fetch tiles
async function get(url, asJson) {
  for (let i = 0; i < 4; i++) {
    try {
      const res = await fetch(url, { headers: { 'User-Agent': UA } });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      return asJson ? await res.json() : new Uint8Array(await res.arrayBuffer());
    } catch (e) { if (i === 3) throw new Error(`${url}: ${e.message}`); await new Promise(r => setTimeout(r, 1500 * (i + 1))); }
  }
}
const tilejson = await get('https://tiles.openfreemap.org/planet', true);
const tileUrl = tilejson.tiles[0];
const pad = R * 1.25;
const tx0 = Math.floor(lon2x(lon0 - pad / mPerLon)), tx1 = Math.floor(lon2x(lon0 + pad / mPerLon));
const ty0 = Math.floor(lat2y(lat0 + pad / mPerLat)), ty1 = Math.floor(lat2y(lat0 - pad / mPerLat));

const ROAD_CLASS = { motorway: 'A', trunk: 'A', primary: 'A', secondary: 'A', tertiary: 'B', minor: 'C', service: 'S', path: 'F', pedestrian: 'F', track: 'F', busway: 'S' };
const POI_KEEP = new Set(['cafe', 'pub', 'bar', 'school', 'fast_food', 'restaurant', 'fire_station', 'place_of_worship', 'supermarket', 'bakery', 'library', 'ice_cream', 'bus_stop', 'playground', 'museum', 'attraction', 'park', 'convenience', 'pet', 'police']);

const out = { slug, label, center: [lat0, lon0], R, attribution: 'OpenFreeMap © OpenMapTiles · Data © OpenStreetMap contributors', tiles: tileUrl.match(/planet\/([^/]+)/)?.[1] || '', roads: [], names: [], bld: [], green: [], water: [], pois: [] };
const lines = [], waterLines = []; // {c, br, pts}

for (let tx = tx0; tx <= tx1; tx++) for (let ty = ty0; ty <= ty1; ty++) {
  const buf = await get(tileUrl.replace('{z}', Z).replace('{x}', tx).replace('{y}', ty));
  const tile = new VectorTile(new Pbf(buf));
  // tile-unit -> local metres
  const toM = (E) => ([px, py]) => { const lon = x2lon(tx + px / E), lat = y2lat(ty + py / E); return [(lon - lon0) * mPerLon, (lat - lat0) * mPerLat]; };
  const each = (name, fn) => { const L = tile.layers[name]; if (!L) return; for (let i = 0; i < L.length; i++) { const f = L.feature(i); fn(f, f.properties, f.loadGeometry().map(r => r.map(p => [p.x, p.y])), L.extent); } };

  each('transportation', (f, p, geom, E) => {
    const c = ROAD_CLASS[p.class]; if (!c || f.type !== 2 || p.brunnel === 'tunnel') return;
    if (c === 'S' && ['parking_aisle', 'driveway'].includes(p.service)) return;
    for (const g of geom) for (const part of clipLineToRect(g, 0, E)) lines.push({ c, br: p.brunnel === 'bridge' ? 1 : 0, pts: part.map(toM(E)) });
  });
  each('waterway', (f, p, geom, E) => {
    if (f.type !== 2 || !['canal', 'river'].includes(p.class) || p.brunnel === 'tunnel') return;
    for (const g of geom) for (const part of clipLineToRect(g, 0, E)) waterLines.push({ c: 'W', br: 0, pts: part.map(toM(E)) });
  });
  each('transportation_name', (f, p, geom, E) => {
    if (!p.name || f.type !== 2 || !ROAD_CLASS[p.class]) return;
    for (const g of geom) for (const part of clipLineToRect(g, 0, E)) { const pts = part.map(toM(E)); if (nearOrigin(pts, R - 20)) out.names.push({ n: p['name:en'] || p.name, p: flat(pts) }); }
  });
  each('building', (f, p, geom, E) => {
    if (f.type !== 3) return;
    for (const ring of geom) {
      const closed = ring.slice(0, -1);
      if (ringArea(closed) <= 0 && geom.length > 1 && ring !== geom[0]) continue; // skip holes (MVT: exterior rings have positive area in y-down coords)
      const cl = clipPolyToRect(closed, 0, E); if (cl.length < 3) continue;
      const pts = cl.map(toM(E)); const c = centroid(pts);
      if (!inR(c[0], c[1], R - 6) || !pts.every(q => inR(q[0], q[1], R + 4))) continue;
      if (Math.abs(ringArea(pts)) < 14) continue;
      out.bld.push({ h: Math.min(+p.render_height || 0, 80), p: flat(pts) });
    }
  });
  const area = (layer, pick) => each(layer, (f, p, geom, E) => {
    if (f.type !== 3) return; const kind = pick(p); if (!kind) return;
    for (const ring of geom) { const pts = ring.slice(0, -1).map(toM(E)); if (pts.length >= 3 && pts.some(q => inR(q[0], q[1], R * 1.3))) (kind === 'water' ? out.water : out.green).push({ k: kind, p: flat(pts) }); }
  });
  area('water', () => 'water');
  area('park', () => 'park');
  area('landcover', p => (['grass', 'wood', 'farmland'].includes(p.class) ? p.class : null));
  area('landuse', p => (['cemetery', 'pitch', 'playground', 'school'].includes(p.class) ? p.class : null));
  each('poi', (f, p, geom, E) => {
    if (f.type !== 1) return; const kind = POI_KEEP.has(p.subclass) ? p.subclass : POI_KEEP.has(p.class) ? p.class : null; if (!kind) return;
    const g = geom[0][0]; if (g[0] < 0 || g[1] < 0 || g[0] >= E || g[1] >= E) return;
    const [x, y] = toM(E)(g); if (inR(x, y, R - 8)) out.pois.push({ t: kind, n: p['name:en'] || p.name || '', x: r1(x), y: r1(y) });
  });
}

// ---------- graphs: clip to the board circle, split crossings, snap T-junctions
const RANK = { A: 4, B: 3, C: 2, S: 1, F: 0, W: 0 };
function buildGraph(lines) {
  const nodes = [], nodeKey = new Map(), edges = [], edgeByKey = new Map();
  const nid = (x, y, rim = 0) => { const k = Math.round(x * 2) + ',' + Math.round(y * 2); let i = nodeKey.get(k); if (i === undefined) { i = nodes.length; nodes.push({ x: r1(x), y: r1(y), e: rim }); nodeKey.set(k, i); } else if (rim) nodes[i].e = 1; return i; };
  const addEdge = (a, b, c, br) => { if (a === b) return; const k = a < b ? a + '_' + b : b + '_' + a; const e = edgeByKey.get(k); if (e) { if (RANK[c] > RANK[e.c]) e.c = c; if (br) e.br = 1; return; } const ne = { a, b, c, br: br ? 1 : 0, k }; edgeByKey.set(k, ne); edges.push(ne); };
  // 1) clip every segment to the board circle (a chord may start and end outside it)
  const segs = [];
  for (const { c, br, pts } of lines) for (let i = 0; i < pts.length - 1; i++) {
    const p = pts[i], q = pts[i + 1], dx = q[0] - p[0], dy = q[1] - p[1], A = dx * dx + dy * dy; if (!A) continue;
    const B = 2 * (p[0] * dx + p[1] * dy), C = p[0] * p[0] + p[1] * p[1] - R * R, D = B * B - 4 * A * C; if (D <= 0) continue;
    const sq = Math.sqrt(D), t0 = Math.max(0, (-B - sq) / (2 * A)), t1 = Math.min(1, (-B + sq) / (2 * A)); if (t1 - t0 <= 1e-6) continue;
    segs.push({ a: [p[0] + t0 * dx, p[1] + t0 * dy], b: [p[0] + t1 * dx, p[1] + t1 * dy], c, br, ra: t0 > 0 ? 1 : 0, rb: t1 < 1 ? 1 : 0 });
  }
  // 2) vector tiles drop the shared vertex where two straight streets cross, so split at every crossing
  //    (bridges are left alone: they pass over, they do not connect)
  const cuts = segs.map(() => []);
  for (let i = 0; i < segs.length; i++) {
    const s1 = segs[i]; if (s1.br) continue; const x1 = s1.a[0], y1 = s1.a[1], dx1 = s1.b[0] - x1, dy1 = s1.b[1] - y1;
    for (let j = i + 1; j < segs.length; j++) {
      const s2 = segs[j]; if (s2.br) continue; const x2 = s2.a[0], y2 = s2.a[1], dx2 = s2.b[0] - x2, dy2 = s2.b[1] - y2;
      const den = dx1 * dy2 - dy1 * dx2; if (Math.abs(den) < 1e-9) continue;
      const t = ((x2 - x1) * dy2 - (y2 - y1) * dx2) / den, u = ((x2 - x1) * dy1 - (y2 - y1) * dx1) / den;
      if (t < -1e-6 || t > 1 + 1e-6 || u < -1e-6 || u > 1 + 1e-6) continue;
      const L1 = Math.hypot(dx1, dy1), L2 = Math.hypot(dx2, dy2);
      if (t * L1 > 0.3 && (1 - t) * L1 > 0.3) cuts[i].push(t);
      if (u * L2 > 0.3 && (1 - u) * L2 > 0.3) cuts[j].push(u);
    }
  }
  let crossings = 0;
  segs.forEach((sg, i) => {
    const ts = [0, ...cuts[i].sort((a, b) => a - b), 1]; crossings += cuts[i].length;
    for (let k = 0; k < ts.length - 1; k++) {
      const at = t => [sg.a[0] + (sg.b[0] - sg.a[0]) * t, sg.a[1] + (sg.b[1] - sg.a[1]) * t], pa = at(ts[k]), pb = at(ts[k + 1]);
      addEdge(nid(pa[0], pa[1], k === 0 ? sg.ra : 0), nid(pb[0], pb[1], k === ts.length - 2 ? sg.rb : 0), sg.c, sg.br);
    }
  });
  // 3) T-junctions whose shared vertex was simplified away: snap dangling ends onto a nearby segment
  const deg = new Uint16Array(nodes.length); for (const e of edges) { deg[e.a]++; deg[e.b]++; }
  let snapped = 0;
  for (let n = 0, N0 = deg.length; n < N0; n++) {
    if (deg[n] !== 1 || nodes[n].e) continue; const P = nodes[n]; let best = null;
    for (const e of edges) {
      if (e.a === n || e.b === n) continue; const a = nodes[e.a], b = nodes[e.b], dx = b.x - a.x, dy = b.y - a.y, L2 = dx * dx + dy * dy; if (!L2) continue;
      const t = ((P.x - a.x) * dx + (P.y - a.y) * dy) / L2;
      if (t <= 0.02 || t >= 0.98) { const end = t <= 0.02 ? a : b, dd = Math.hypot(P.x - end.x, P.y - end.y); if (dd < 1.5 && (!best || dd < best.d)) best = { d: dd, e, end: t <= 0.02 ? e.a : e.b }; continue; }
      const dd = Math.hypot(P.x - (a.x + t * dx), P.y - (a.y + t * dy)); if (dd < 1.5 && (!best || dd < best.d)) best = { d: dd, e };
    }
    if (!best) continue; snapped++;
    if (best.end !== undefined) addEdge(n, best.end, 'C', 0);
    else { const e = best.e; edgeByKey.delete(e.k); edges.splice(edges.indexOf(e), 1); addEdge(e.a, n, e.c, e.br); addEdge(n, e.b, e.c, e.br); }
  }
  return { nodes, edges, crossings, snapped };
}
const road = buildGraph(lines);
// Realism check: a street may only cross water on a bridge. Where the data shows a street over water
// without a bridge tag, there is a bridge in real life, so mark it as one.
const waterPolys = out.water.map(w => w.p);
const pip = (x, y, p) => { let c = false; for (let i = 0, j = p.length - 2; i < p.length; j = i, i += 2) { if ((p[i + 1] > y) !== (p[j + 1] > y) && x < (p[j] - p[i]) * (y - p[i + 1]) / (p[j + 1] - p[i + 1]) + p[i]) c = !c; } return c; };
const inWater = (x, y) => waterPolys.some(p => pip(x, y, p));
let autoBridges = 0;
for (const e of road.edges) { if (e.br) continue; const a = road.nodes[e.a], b = road.nodes[e.b]; if (inWater((a.x + b.x) / 2, (a.y + b.y) / 2)) { e.br = 1; autoBridges++; } }
out.nodes = road.nodes.flatMap(n => [n.x, n.y, n.e]);
out.edges = road.edges.map(e => [e.a, e.b, e.c, e.br]);
// canals and rivers as their own navigable network (for boats)
const water = buildGraph(waterLines);
out.wnodes = water.nodes.flatMap(n => [n.x, n.y, n.e]);
out.wedges = water.edges.map(e => [e.a, e.b]);
// drawable polylines (clipped loosely so the painter can stroke past the rim)
for (const { c, br, pts } of lines) if (nearOrigin(pts, R * 1.1)) out.roads.push({ c, b: br, p: flat(pts) });
out.homeInWater = inWater(0, 0) ? 1 : 0;

const json = JSON.stringify(out);
const file = outPath || `poc/maps/${slug}.json`;
writeFileSync(file, json);
console.log(`${file}: ${(json.length / 1024).toFixed(0)} KB — tiles ${(tx1 - tx0 + 1) * (ty1 - ty0 + 1)}, roads ${out.roads.length}, graph ${road.nodes.length} nodes/${road.edges.length} edges (${road.nodes.filter(n => n.e).length} rim, ${road.crossings} crossings split, ${road.snapped} snapped, ${road.edges.filter(e => e.br).length} bridge edges of which ${autoBridges} inferred), waterways ${water.nodes.length} nodes/${water.edges.length} edges, names ${out.names.length}, buildings ${out.bld.length}, green ${out.green.length}, water ${out.water.length}, pois ${out.pois.length}${out.homeInWater ? ' — WARNING: home point is in water' : ''}`);
