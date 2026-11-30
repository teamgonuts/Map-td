#!/usr/bin/env node
// Bake the real routes between two houses: the streets, footpaths and canals a unit takes to march
// from one front door to the other. The real game computes this in the browser from live tiles.
// Usage: npm run bake-link -- <slugA> <slugB>    (reads poc/maps/<slug>.json, writes poc/maps/link-<A>-<B>.json)
import { readFileSync, writeFileSync } from 'node:fs';
import { VectorTile } from '@mapbox/vector-tile';
import { PbfReader } from 'pbf';

const [slugA, slugB] = process.argv.slice(2);
if (!slugB) { console.error('usage: bake-link.mjs <slugA> <slugB>'); process.exit(1); }
const A = JSON.parse(readFileSync(`poc/maps/${slugA}.json`, 'utf8')), B = JSON.parse(readFileSync(`poc/maps/${slugB}.json`, 'utf8'));
const Z = 14, UA = 'map-td-dev/0.1 (hobby game prototype)', MARGIN = 450;
const lat0 = (A.center[0] + B.center[0]) / 2, lon0 = (A.center[1] + B.center[1]) / 2, mLat = 111320, mLon = 111320 * Math.cos(lat0 * Math.PI / 180);
const toM = (lon, lat) => [(lon - lon0) * mLon, (lat - lat0) * mLat], toLL = (x, y) => [+(lon0 + x / mLon).toFixed(6), +(lat0 + y / mLat).toFixed(6)];
const pa = toM(A.center[1], A.center[0]), pb = toM(B.center[1], B.center[0]);
const box = { x0: Math.min(pa[0], pb[0]) - MARGIN, x1: Math.max(pa[0], pb[0]) + MARGIN, y0: Math.min(pa[1], pb[1]) - MARGIN, y1: Math.max(pa[1], pb[1]) + MARGIN };
const lon2x = lon => (lon + 180) / 360 * 2 ** Z, lat2y = lat => (1 - Math.log(Math.tan(lat * Math.PI / 180) + 1 / Math.cos(lat * Math.PI / 180)) / Math.PI) / 2 * 2 ** Z;
const x2lon = x => x / 2 ** Z * 360 - 180, y2lat = y => Math.atan(Math.sinh(Math.PI * (1 - 2 * y / 2 ** Z))) * 180 / Math.PI;
async function get(url, json) { for (let i = 0; i < 4; i++) { try { const r = await fetch(url, { headers: { 'User-Agent': UA } }); if (!r.ok) throw new Error('HTTP ' + r.status); return json ? await r.json() : new Uint8Array(await r.arrayBuffer()); } catch (e) { if (i === 3) throw new Error(url + ': ' + e.message); await new Promise(res => setTimeout(res, 1500 * (i + 1))); } } }

// clip a polyline (tile units) to the tile square so neighbouring tiles join exactly
function clipRect(pts, lo, hi) { const out = []; let cur = null; for (let i = 0; i < pts.length - 1; i++) { const [x0, y0] = pts[i], [x1, y1] = pts[i + 1], dx = x1 - x0, dy = y1 - y0; let t0 = 0, t1 = 1, ok = true;
  for (const [p, q] of [[-dx, x0 - lo], [dx, hi - x0], [-dy, y0 - lo], [dy, hi - y0]]) { if (p === 0) { if (q < 0) { ok = false; break; } } else { const r = q / p; if (p < 0) { if (r > t1) { ok = false; break; } if (r > t0) t0 = r; } else { if (r < t0) { ok = false; break; } if (r < t1) t1 = r; } } }
  if (!ok) { cur = null; continue; } const a = [x0 + t0 * dx, y0 + t0 * dy], b = [x0 + t1 * dx, y0 + t1 * dy]; if (cur && t0 === 0) cur.push(b); else { cur = [a, b]; out.push(cur); } if (t1 < 1) cur = null; } return out; }

const CLASS = { motorway: 'A', trunk: 'A', primary: 'A', secondary: 'A', tertiary: 'B', minor: 'C', service: 'S', path: 'F', pedestrian: 'F', track: 'F', busway: 'S' };
const tj = await get('https://tiles.openfreemap.org/planet', true), tpl = tj.tiles[0], roads = [], canals = [];
const ll0 = toLL(box.x0, box.y0), ll1 = toLL(box.x1, box.y1);
for (let tx = Math.floor(lon2x(ll0[0])); tx <= Math.floor(lon2x(ll1[0])); tx++) for (let ty = Math.floor(lat2y(ll1[1])); ty <= Math.floor(lat2y(ll0[1])); ty++) {
  const tile = new VectorTile(new PbfReader(await get(tpl.replace('{z}', Z).replace('{x}', tx).replace('{y}', ty))));
  const each = (name, fn) => { const L = tile.layers[name]; if (!L) return; for (let i = 0; i < L.length; i++) { const f = L.feature(i); if (f.type !== 2) continue; for (const g of f.loadGeometry()) for (const part of clipRect(g.map(p => [p.x, p.y]), 0, L.extent)) fn(f.properties, part.map(([px, py]) => toM(x2lon(tx + px / L.extent), y2lat(ty + py / L.extent)))); } };
  each('transportation', (p, pts) => { const c = CLASS[p.class]; if (!c || p.brunnel === 'tunnel') return; if (c === 'S' && ['parking_aisle', 'driveway'].includes(p.service)) return; roads.push({ c, br: p.brunnel === 'bridge' ? 1 : 0, pts }); });
  each('waterway', (p, pts) => { if (['canal', 'river'].includes(p.class) && p.brunnel !== 'tunnel') canals.push({ c: 'W', br: 0, pts }); });
}

// graph: clip to the box, split at crossings (tiles drop shared vertices), snap dangling ends. A grid keeps it fast city-wide.
function buildGraph(lines) {
  const nodes = [], key = new Map(), edges = new Map(), CELL = 60;
  const nid = (x, y) => { const k = Math.round(x * 2) + ',' + Math.round(y * 2); let i = key.get(k); if (i === undefined) { i = nodes.length; nodes.push({ x, y, adj: [] }); key.set(k, i); } return i; };
  const segs = []; for (const { c, br, pts } of lines) for (let i = 0; i < pts.length - 1; i++) { const part = clipRect([pts[i], pts[i + 1]].map(p => [p[0] - box.x0, p[1] - box.y0]), 0, Math.max(box.x1 - box.x0, box.y1 - box.y0)); for (const s of part) { const a = [s[0][0] + box.x0, s[0][1] + box.y0], b = [s[1][0] + box.x0, s[1][1] + box.y0]; if (a[1] > box.y1 && b[1] > box.y1) continue; if (a[0] > box.x1 && b[0] > box.x1) continue; if (Math.hypot(a[0] - b[0], a[1] - b[1]) > 0.05) segs.push({ a, b, c, br, cuts: [] }); } }
  const grid = new Map(), cells = s => { const out = []; for (let gx = Math.floor(Math.min(s.a[0], s.b[0]) / CELL); gx <= Math.floor(Math.max(s.a[0], s.b[0]) / CELL); gx++) for (let gy = Math.floor(Math.min(s.a[1], s.b[1]) / CELL); gy <= Math.floor(Math.max(s.a[1], s.b[1]) / CELL); gy++) out.push(gx + ':' + gy); return out; };
  segs.forEach((s, i) => { for (const k of cells(s)) { let l = grid.get(k); if (!l) grid.set(k, l = []); l.push(i); } });
  const seen = new Set();
  for (const list of grid.values()) for (let u = 0; u < list.length; u++) for (let v = u + 1; v < list.length; v++) { const i = list[u], j = list[v], pk = i < j ? i * 1e7 + j : j * 1e7 + i; if (seen.has(pk)) continue; seen.add(pk); const s1 = segs[i], s2 = segs[j]; if (s1.br || s2.br) continue;
    const x1 = s1.a[0], y1 = s1.a[1], dx1 = s1.b[0] - x1, dy1 = s1.b[1] - y1, x2 = s2.a[0], y2 = s2.a[1], dx2 = s2.b[0] - x2, dy2 = s2.b[1] - y2, den = dx1 * dy2 - dy1 * dx2; if (Math.abs(den) < 1e-9) continue;
    const t = ((x2 - x1) * dy2 - (y2 - y1) * dx2) / den, w = ((x2 - x1) * dy1 - (y2 - y1) * dx1) / den; if (t < -1e-6 || t > 1 + 1e-6 || w < -1e-6 || w > 1 + 1e-6) continue; const L1 = Math.hypot(dx1, dy1), L2 = Math.hypot(dx2, dy2);
    if (t * L1 > 0.3 && (1 - t) * L1 > 0.3) s1.cuts.push(t); if (w * L2 > 0.3 && (1 - w) * L2 > 0.3) s2.cuts.push(w); }
  const RANK = { A: 4, B: 3, C: 2, S: 1, F: 0, W: 0 };
  const addEdge = (a, b, c, br) => { if (a === b) return; const k = a < b ? a + '_' + b : b + '_' + a, e = edges.get(k); if (e) { if (RANK[c] > RANK[e.c]) e.c = c; if (br) e.br = 1; return; } edges.set(k, { a, b, c, br, k }); };
  for (const s of segs) { const ts = [0, ...s.cuts.sort((p, q) => p - q), 1]; for (let k = 0; k < ts.length - 1; k++) { const at = t => [s.a[0] + (s.b[0] - s.a[0]) * t, s.a[1] + (s.b[1] - s.a[1]) * t], p = at(ts[k]), q = at(ts[k + 1]); addEdge(nid(p[0], p[1]), nid(q[0], q[1]), s.c, s.br); } }
  // snap dangling ends onto a segment that passes within 1.5 m
  const deg = new Uint16Array(nodes.length); for (const e of edges.values()) { deg[e.a]++; deg[e.b]++; }
  const egrid = new Map(); for (const e of edges.values()) { const a = nodes[e.a], b = nodes[e.b]; for (const k of cells({ a: [a.x, a.y], b: [b.x, b.y] })) { let l = egrid.get(k); if (!l) egrid.set(k, l = []); l.push(e); } }
  let snapped = 0;
  for (let n = 0, N0 = deg.length; n < N0; n++) { if (deg[n] !== 1) continue; const P = nodes[n]; let best = null;
    for (const e of egrid.get(Math.floor(P.x / CELL) + ':' + Math.floor(P.y / CELL)) || []) { if (!edges.has(e.k) || e.a === n || e.b === n) continue; const a = nodes[e.a], b = nodes[e.b], dx = b.x - a.x, dy = b.y - a.y, L2 = dx * dx + dy * dy; if (!L2) continue; const t = ((P.x - a.x) * dx + (P.y - a.y) * dy) / L2; if (t <= 0.02 || t >= 0.98) { const end = t <= 0.02 ? a : b, d = Math.hypot(P.x - end.x, P.y - end.y); if (d < 1.5 && (!best || d < best.d)) best = { d, e, end: t <= 0.02 ? e.a : e.b }; continue; } const d = Math.hypot(P.x - (a.x + t * dx), P.y - (a.y + t * dy)); if (d < 1.5 && (!best || d < best.d)) best = { d, e }; }
    if (!best) continue; snapped++; if (best.end !== undefined) addEdge(n, best.end, 'C', 0); else { const e = best.e; edges.delete(e.k); addEdge(e.a, n, e.c, e.br); addEdge(n, e.b, e.c, e.br); } }
  for (const e of edges.values()) { const len = Math.hypot(nodes[e.a].x - nodes[e.b].x, nodes[e.a].y - nodes[e.b].y); nodes[e.a].adj.push({ to: e.b, len, c: e.c, k: e.k }); nodes[e.b].adj.push({ to: e.a, len, c: e.c, k: e.k }); }
  return { nodes, edges: edges.size, snapped };
}
function route(g, from, to, cost) { // Dijkstra with a binary heap
  const N = g.nodes.length, dist = new Float64Array(N).fill(Infinity), prev = new Int32Array(N).fill(-1), via = new Array(N), heap = [[0, from]]; dist[from] = 0;
  const push = it => { heap.push(it); let i = heap.length - 1; while (i > 0) { const p = (i - 1) >> 1; if (heap[p][0] <= heap[i][0]) break; [heap[p], heap[i]] = [heap[i], heap[p]]; i = p; } };
  const pop = () => { const top = heap[0], last = heap.pop(); if (heap.length) { heap[0] = last; let i = 0; for (;;) { let l = i * 2 + 1, r = l + 1, m = i; if (l < heap.length && heap[l][0] < heap[m][0]) m = l; if (r < heap.length && heap[r][0] < heap[m][0]) m = r; if (m === i) break; [heap[m], heap[i]] = [heap[i], heap[m]]; i = m; } } return top; };
  while (heap.length) { const [d, u] = pop(); if (d > dist[u]) continue; if (u === to) break; for (const a of g.nodes[u].adj) { const w = cost(a); if (!isFinite(w)) continue; if (d + w < dist[a.to]) { dist[a.to] = d + w; prev[a.to] = u; via[a.to] = a.k; push([d + w, a.to]); } } }
  if (!isFinite(dist[to])) return null; const pts = [], keys = []; for (let u = to; u >= 0; u = prev[u]) { pts.push([g.nodes[u].x, g.nodes[u].y]); if (via[u] && u !== from) keys.push(via[u]); } pts.reverse(); let len = 0; for (let i = 1; i < pts.length; i++) len += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]); return { pts, keys: new Set(keys), len };
}
const nearest = (g, p, ok, maxD) => { let best = -1, bd = maxD; g.nodes.forEach((n, i) => { if (!ok(n)) return; const d = Math.hypot(n.x - p[0], n.y - p[1]); if (d < bd) { bd = d; best = i; } }); return best; };
function simplify(pts, tol) { const keep = new Uint8Array(pts.length); keep[0] = keep[pts.length - 1] = 1; const st = [[0, pts.length - 1]]; while (st.length) { const [s, e] = st.pop(); let md = 0, mi = -1; const [x1, y1] = pts[s], [x2, y2] = pts[e], dx = x2 - x1, dy = y2 - y1, L = Math.hypot(dx, dy) || 1; for (let i = s + 1; i < e; i++) { const d = Math.abs(dy * (pts[i][0] - x1) - dx * (pts[i][1] - y1)) / L; if (d > md) { md = d; mi = i; } } if (md > tol) { keep[mi] = 1; st.push([s, mi], [mi, e]); } } return pts.filter((_, i) => keep[i]); }

const g = buildGraph(roads), street = n => n.adj.some(a => 'ABC'.includes(a.c));
const na = nearest(g, pa, street, 120), nb = nearest(g, pb, street, 120); if (na < 0 || nb < 0) { console.error('no street near one of the houses'); process.exit(1); }
const COST = { street: a => (a.c === 'F' ? Infinity : a.len * (a.c === 'S' ? 1.3 : 1)), main: a => (a.c === 'F' ? Infinity : a.len * ({ A: 0.75, B: 0.85, C: 1.6, S: 2.6 })[a.c]), foot: a => a.len * (a.c === 'F' ? 0.75 : 1) };
const found = []; const add = (name, kind, r) => { if (!r) return; for (const f of found) { let shared = 0; for (const k of r.keys) if (f.r.keys.has(k)) shared++; if (shared / Math.max(1, r.keys.size) > 0.8) return; } found.push({ name, kind, r }); };
const first = route(g, na, nb, COST.street); add('street', 'road', first);
add('main', 'road', route(g, na, nb, COST.main));
add('foot', 'path', route(g, na, nb, COST.foot));
if (first) add('alt', 'road', route(g, na, nb, a => COST.street(a) * (first.keys.has(a.k) ? 3 : 1)));
const out = { a: slugA, b: slugB, tiles: tpl.match(/planet\/([^/]+)/)?.[1] || '', routes: found.map(f => ({ name: f.name, kind: f.kind, len: Math.round(f.r.len), pts: simplify(f.r.pts, 0.8).map(p => toLL(p[0], p[1])) })), water: null };
const wg = buildGraph(canals), wa = nearest(wg, pa, n => n.adj.length > 0, 160), wb = nearest(wg, pb, n => n.adj.length > 0, 160);
if (wa >= 0 && wb >= 0) { const r = route(wg, wa, wb, a => a.len); if (r) out.water = { len: Math.round(r.len), pts: simplify(r.pts, 0.8).map(p => toLL(p[0], p[1])) }; }
const file = `poc/maps/link-${slugA}-${slugB}.json`; writeFileSync(file, JSON.stringify(out));
console.log(`${file}: graph ${g.nodes.length} nodes/${g.edges} edges (${g.snapped} snapped), routes ${out.routes.map(r => r.name + ' ' + r.len + ' m, ' + r.pts.length + ' pts').join('; ')}; water ${out.water ? out.water.len + ' m' : 'none'} (water graph ${wg.nodes.length} nodes)`);
