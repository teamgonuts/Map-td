#!/usr/bin/env node
// Bake the real routes between two houses: the streets, footpaths and canals a unit takes to march
// from one front door to the other. The real game computes this in the browser from live tiles.
// Usage: npm run bake-link -- <slugA> <slugB>    (reads poc/maps/<slug>.json, writes poc/maps/link-<A>-<B>.json)
import { readFileSync, writeFileSync } from 'node:fs';
import { buildGraph as graph, loadTiles, nearest, projection, route, simplify } from './lib/tilegraph.mjs';

const [slugA, slugB] = process.argv.slice(2);
if (!slugB) { console.error('usage: bake-link.mjs <slugA> <slugB>'); process.exit(1); }
const A = JSON.parse(readFileSync(`poc/maps/${slugA}.json`, 'utf8')), B = JSON.parse(readFileSync(`poc/maps/${slugB}.json`, 'utf8')), MARGIN = 450;
const proj = projection((A.center[0] + B.center[0]) / 2, (A.center[1] + B.center[1]) / 2), { toM, toLL } = proj;
const pa = toM(A.center[1], A.center[0]), pb = toM(B.center[1], B.center[0]);
const box = { x0: Math.min(pa[0], pb[0]) - MARGIN, x1: Math.max(pa[0], pb[0]) + MARGIN, y0: Math.min(pa[1], pb[1]) - MARGIN, y1: Math.max(pa[1], pb[1]) + MARGIN };
const tiles = await loadTiles(box, proj), roads = tiles.roads, canals = tiles.canals, buildGraph = lines => graph(lines, box);

const g = buildGraph(roads), street = n => n.adj.some(a => 'ABC'.includes(a.c));
const na = nearest(g, pa, street, 120), nb = nearest(g, pb, street, 120); if (na < 0 || nb < 0) { console.error('no street near one of the houses'); process.exit(1); }
const COST = { street: a => (a.c === 'F' ? Infinity : a.len * (a.c === 'S' ? 1.3 : 1)), main: a => (a.c === 'F' ? Infinity : a.len * ({ A: 0.75, B: 0.85, C: 1.6, S: 2.6 })[a.c]), foot: a => a.len * (a.c === 'F' ? 0.75 : 1) };
const found = []; const add = (name, kind, r) => { if (!r) return; for (const f of found) { let shared = 0; for (const k of r.keys) if (f.r.keys.has(k)) shared++; if (shared / Math.max(1, r.keys.size) > 0.8) return; } found.push({ name, kind, r }); };
const first = route(g, na, nb, COST.street); add('street', 'road', first);
add('main', 'road', route(g, na, nb, COST.main));
add('foot', 'path', route(g, na, nb, COST.foot));
if (first) add('alt', 'road', route(g, na, nb, a => COST.street(a) * (first.keys.has(a.k) ? 3 : 1)));
const out = { a: slugA, b: slugB, tiles: tiles.version, routes: found.map(f => ({ name: f.name, kind: f.kind, len: Math.round(f.r.len), pts: simplify(f.r.pts, 0.8).map(p => toLL(p[0], p[1])) })), water: null };
const wg = buildGraph(canals), wa = nearest(wg, pa, n => n.adj.length > 0, 160), wb = nearest(wg, pb, n => n.adj.length > 0, 160);
if (wa >= 0 && wb >= 0) { const r = route(wg, wa, wb, a => a.len); if (r) out.water = { len: Math.round(r.len), pts: simplify(r.pts, 0.8).map(p => toLL(p[0], p[1])) }; }
const file = `poc/maps/link-${slugA}-${slugB}.json`; writeFileSync(file, JSON.stringify(out));
console.log(`${file}: graph ${g.nodes.length} nodes/${g.edges} edges (${g.snapped} snapped), routes ${out.routes.map(r => r.name + ' ' + r.len + ' m, ' + r.pts.length + ' pts').join('; ')}; water ${out.water ? out.water.len + ' m' : 'none'} (water graph ${wg.nodes.length} nodes)`);
