#!/usr/bin/env node
// Convert .glb files to self-contained glTF JSON (binary buffer embedded as base64).
// Some static hosts serve .json but not .glb; three.js' GLTFLoader reads either.
// Usage: node tools/glb-to-gltf-json.mjs <srcDir> <outDir>   (recurses one level of pack folders)
import { mkdirSync, readFileSync, readdirSync, statSync, writeFileSync } from 'node:fs';
import { basename, join } from 'node:path';

const [src, out] = process.argv.slice(2);
if (!src || !out) { console.error('usage: glb-to-gltf-json.mjs <srcDir> <outDir>'); process.exit(1); }

function convert(file, dest) {
  const buf = readFileSync(file);
  if (buf.readUInt32LE(0) !== 0x46546c67) throw new Error(`${file}: not a GLB`);
  let off = 12, json = null, bin = null;
  while (off < buf.length) {
    const len = buf.readUInt32LE(off), type = buf.readUInt32LE(off + 4), chunk = buf.subarray(off + 8, off + 8 + len);
    if (type === 0x4e4f534a) json = JSON.parse(chunk.toString('utf8')); else if (type === 0x004e4942) bin = chunk;
    off += 8 + len;
  }
  if (bin && json.buffers && json.buffers[0] && !json.buffers[0].uri) json.buffers[0].uri = 'data:application/octet-stream;base64,' + bin.toString('base64');
  writeFileSync(dest, JSON.stringify(json));
}

let n = 0;
for (const pack of readdirSync(src)) {
  const dir = join(src, pack); if (!statSync(dir).isDirectory()) continue;
  mkdirSync(join(out, pack), { recursive: true });
  for (const f of readdirSync(dir)) if (f.endsWith('.glb')) { convert(join(dir, f), join(out, pack, basename(f, '.glb') + '.json')); n++; }
}
console.log(`converted ${n} models to ${out}`);
