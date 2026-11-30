#!/usr/bin/env node
// Bake a slice of OpenFreeMap vector tiles (plus label fonts) into files a static host can serve.
// The published review page cannot make live requests, so it reads these through a MapLibre custom
// protocol. The real game streams tiles live and does not need this.
// Usage: npm run bake-tiles -- <outDir> <minLon> <minLat> <maxLon> <maxLat> [minZoom=11] [maxZoom=14] [wideMinLon wideMinLat wideMaxLon wideMaxLat]
// The lowest zoom is baked over the wide box (coarse context for zooming out); the rest over the detail box.
// Output: <outDir>/tiles/<z>/<x>/<y>.txt (base64 PBF), <outDir>/fonts/<stack>/<range>.txt, <outDir>/tiles/index.json
import { mkdirSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { VectorTile } from '@mapbox/vector-tile';
import { PbfReader } from 'pbf';
import vtpbf from 'vt-pbf';

const [out, a, b, c, d, zmin = '11', zmax = '14', wa, wb, wc, wd] = process.argv.slice(2);
if (!out || !d) { console.error('usage: bake-tiles.mjs <outDir> <minLon> <minLat> <maxLon> <maxLat> [minZoom] [maxZoom]'); process.exit(1); }
const bbox = [+a, +b, +c, +d], wide = wd ? [+wa, +wb, +wc, +wd] : bbox, UA = 'map-td-dev/0.1 (hobby game prototype)';
const KEEP = ['water', 'waterway', 'landcover', 'landuse', 'park', 'transportation', 'transportation_name', 'building', 'place', 'water_name'];
const FONTS = ['Noto Sans Regular', 'Noto Sans Bold'], RANGES = ['0-255', '256-511'];

async function get(url, json) { for (let i = 0; i < 4; i++) { try { const r = await fetch(url, { headers: { 'User-Agent': UA } }); if (r.status === 404 || r.status === 204) return null; if (!r.ok) throw new Error('HTTP ' + r.status); return json ? await r.json() : new Uint8Array(await r.arrayBuffer()); } catch (e) { if (i === 3) throw new Error(url + ': ' + e.message); await new Promise(res => setTimeout(res, 1500 * (i + 1))); } } }
const save = (file, bytes) => { mkdirSync(dirname(file), { recursive: true }); writeFileSync(file, Buffer.from(bytes).toString('base64')); };
const lon2x = (lon, z) => Math.floor((lon + 180) / 360 * 2 ** z);
const lat2y = (lat, z) => Math.floor((1 - Math.log(Math.tan(lat * Math.PI / 180) + 1 / Math.cos(lat * Math.PI / 180)) / Math.PI) / 2 * 2 ** z);
const pip = (x, y, ring) => { let inside = false; for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) { const p = ring[i], q = ring[j]; if ((p.y > y) !== (q.y > y) && x < (q.x - p.x) * (y - p.y) / (q.y - p.y) + p.x) inside = !inside; } return inside; };
const boxOf = ring => { let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9; for (const p of ring) { x0 = Math.min(x0, p.x); x1 = Math.max(x1, p.x); y0 = Math.min(y0, p.y); y1 = Math.max(y1, p.y); } return { ring, x0, x1, y0, y1 }; };
const hit = (x, y, boxes) => boxes.some(q => x >= q.x0 && x <= q.x1 && y >= q.y0 && y <= q.y1 && pip(x, y, q.ring));

// A synthetic layer in the shape vt-pbf expects.
const layerOf = (name, extent, feats) => ({ name, version: 2, extent, length: feats.length, feature: i => feats[i] });

function rework(tile, z) {
  const layers = {};
  for (const name of KEEP) {
    const L = tile.layers[name]; if (!L) continue;
    if (name !== 'building') { layers[name] = L; continue; }
    // give every building a stable variation index so styles can vary roof colours house by house
    const feats = []; for (let i = 0; i < L.length; i++) { const f = L.feature(i), g = f.loadGeometry(), p = g[0] && g[0][0] ? g[0][0] : { x: 0, y: 0 }; feats.push({ id: f.id, type: f.type, properties: Object.assign({}, f.properties, { v: Math.abs((p.x * 73856093) ^ (p.y * 19349663)) % 5 }), loadGeometry: () => g }); }
    layers.building = layerOf('building', L.extent, feats);
  }
  // street trees along the waterside: no tree data in the tiles, but tree-lined quays are what a canal city looks like from above
  const W = tile.layers.water;
  if (z >= 14 && W) {
    const E = W.extent, unit = E / (40075016 * Math.cos(52 * Math.PI / 180) / 2 ** z), water = [], solid = [];
    for (let i = 0; i < W.length; i++) for (const ring of W.feature(i).loadGeometry()) water.push(boxOf(ring));
    const B = tile.layers.building; if (B) for (let i = 0; i < B.length; i++) for (const ring of B.feature(i).loadGeometry()) solid.push(boxOf(ring));
    const trees = [], step = 13 * unit, off = 4.5 * unit;
    for (const w of water) { const r = w.ring; let carry = step * 0.5;
      for (let i = 0; i < r.length - 1; i++) { const p = r[i], q = r[i + 1], dx = q.x - p.x, dy = q.y - p.y, len = Math.hypot(dx, dy); if (!len) continue;
        for (let t = carry; t < len; t += step) { for (const s of [1, -1]) { const x = p.x + dx * t / len - dy / len * off * s, y = p.y + dy * t / len + dx / len * off * s; if (x < 0 || y < 0 || x >= E || y >= E) continue; if (hit(x, y, water) || hit(x, y, solid)) continue; trees.push({ type: 1, properties: { s: (trees.length * 7) % 3 }, loadGeometry: () => [[{ x: Math.round(x), y: Math.round(y) }]] }); break; } }
        carry = (carry - len % step + step) % step; } }
    if (trees.length) layers.tree = layerOf('tree', E, trees.slice(0, 6000));
  }
  return vtpbf({ layers });
}

const tj = await get('https://tiles.openfreemap.org/planet', true), tpl = tj.tiles[0], index = { bbox, wide, minzoom: +zmin, maxzoom: +zmax, version: tpl.match(/planet\/([^/]+)/)?.[1] || '', tiles: [] };
let total = 0;
for (let z = +zmin; z <= +zmax; z++) {
  const bb = z === +zmin ? wide : bbox, x0 = lon2x(bb[0], z), x1 = lon2x(bb[2], z), y0 = lat2y(bb[3], z), y1 = lat2y(bb[1], z); let n = 0, bytes = 0;
  for (let x = x0; x <= x1; x++) for (let y = y0; y <= y1; y++) {
    const buf = await get(tpl.replace('{z}', z).replace('{x}', x).replace('{y}', y)); if (!buf) continue;
    const data = rework(new VectorTile(new PbfReader(buf)), z); save(join(out, 'tiles', String(z), String(x), y + '.txt'), data); index.tiles.push(z + '/' + x + '/' + y); n++; bytes += data.length;
  }
  total += bytes; console.log(`z${z}: ${n} tiles, ${(bytes / 1024).toFixed(0)} KB`);
}
writeFileSync(join(out, 'tiles', 'index.json'), JSON.stringify(index));
for (const f of FONTS) for (const r of RANGES) { const buf = await get('https://tiles.openfreemap.org/fonts/' + encodeURIComponent(f) + '/' + r + '.pbf'); if (buf) { save(join(out, 'fonts', f.replace(/ /g, '_'), r + '.txt'), buf); total += buf.length; } }
console.log(`done: ${index.tiles.length} tiles, ${(total / 1048576).toFixed(1)} MB before base64`);
