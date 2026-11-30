/* Map TD graphics + feel proof of concept.
 * Throwaway prototype: one file, three.js r128 global build, procedural models.
 * Boards are real OpenStreetMap data baked by tools/bake-map.mjs (OpenFreeMap tiles).
 * World axes: +x east, -z north, +y up. Units are metres; characters are deliberately toy-giant. */
(function () {
  'use strict';
  const THREE = window.THREE;
  const stage = document.getElementById('poc-stage');
  if (!stage) return;
  if (!THREE) { stage.insertAdjacentHTML('beforeend', '<p class="poc-msg">The 3D library did not load, so the demo cannot run here.</p>'); return; }

  // ------------------------------------------------------------------ utils
  const rng = seed => () => { seed |= 0; seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const lerp = (a, b, t) => a + (b - a) * t;
  const RANK = { A: 4, B: 3, C: 2, S: 1, F: 0 };
  const ROAD_W = { A: 17, B: 14, C: 12, S: 7, F: 4 };
  function pip(x, z, poly) { let c = false; for (let i = 0, j = poly.length - 2; i < poly.length; j = i, i += 2) { const xi = poly[i], zi = poly[i + 1], xj = poly[j], zj = poly[j + 1]; if ((zi > z) !== (zj > z) && x < (xj - xi) * (z - zi) / (zj - zi) + xi) c = !c; } return c; }
  function segDist(px, pz, ax, az, bx, bz) { const dx = bx - ax, dz = bz - az, L2 = dx * dx + dz * dz || 1; const t = clamp(((px - ax) * dx + (pz - az) * dz) / L2, 0, 1); return Math.hypot(px - ax - t * dx, pz - az - t * dz); }

  // ------------------------------------------------------------------ materials + primitives
  const matCache = new Map();
  function mat(hex, opts) {
    const key = hex + (opts ? JSON.stringify(opts) : '');
    let m = matCache.get(key);
    if (!m) { m = new THREE.MeshStandardMaterial(Object.assign({ color: new THREE.Color(hex).convertSRGBToLinear(), roughness: 0.85, metalness: 0, flatShading: true }, opts || {})); matCache.set(key, m); }
    return m;
  }
  const geo = {
    box: new THREE.BoxGeometry(1, 1, 1), sph: new THREE.SphereGeometry(1, 10, 7), cyl: new THREE.CylinderGeometry(1, 1, 1, 12),
    cone: new THREE.ConeGeometry(1, 1, 10), ico: new THREE.IcosahedronGeometry(1, 0), disc: new THREE.CylinderGeometry(1, 1, 1, 24),
  };
  function part(g, color, sx, sy, sz, x, y, z, parent) { const m = new THREE.Mesh(g, typeof color === 'string' ? mat(color) : color); m.scale.set(sx, sy, sz); m.position.set(x || 0, y || 0, z || 0); m.castShadow = true; if (parent) parent.add(m); return m; }
  const box = (c, w, h, d, x, y, z, p) => part(geo.box, c, w, h, d, x, y, z, p);
  const sph = (c, rx, ry, rz, x, y, z, p) => part(geo.sph, c, rx, ry, rz, x, y, z, p);
  const cyl = (c, r, h, x, y, z, p) => part(geo.cyl, c, r, h, r, x, y, z, p);
  const cone = (c, r, h, x, y, z, p) => part(geo.cone, c, r, h, r, x, y, z, p);
  const C = { pink: '#F2558A', pinkDeep: '#D93A73', lawn: '#5DBB63', red: '#D8392B', blue: '#3B6FD4', white: '#F6F4EC', orange: '#F29A2E', char: '#2E3238', salmon: '#F08A7A', blonde: '#F2D16B', skin: '#F0C2A2', navy: '#2B3A67', brass: '#D9A441', grey: '#9AA3AD', black: '#1B1D21', khaki: '#C9B47C', polo: '#3FA37A', brown: '#7A5235' };

  // ------------------------------------------------------------------ character models (front = +z)
  function pivot(x, y, z, parent) { const g = new THREE.Group(); g.position.set(x, y, z); parent.add(g); return g; }
  function humanoid(o) {
    const g = new THREE.Group(), P = {};
    P.legL = pivot(-0.2, 0.72, 0, g); box(o.pants, 0.3, 0.72, 0.32, 0, -0.36, 0, P.legL); box(o.shoes || C.black, 0.32, 0.14, 0.46, 0, -0.68, 0.08, P.legL);
    P.legR = pivot(0.2, 0.72, 0, g); box(o.pants, 0.3, 0.72, 0.32, 0, -0.36, 0, P.legR); box(o.shoes || C.black, 0.32, 0.14, 0.46, 0, -0.68, 0.08, P.legR);
    box(o.shirt, 0.86, 0.8, 0.5, 0, 1.1, 0, g);
    P.armL = pivot(-0.55, 1.42, 0, g); box(o.shirt, 0.22, 0.66, 0.26, 0, -0.3, 0, P.armL); sph(o.skin, 0.13, 0.13, 0.13, 0, -0.68, 0, P.armL);
    P.armR = pivot(0.55, 1.42, 0, g); box(o.shirt, 0.22, 0.66, 0.26, 0, -0.3, 0, P.armR); sph(o.skin, 0.13, 0.13, 0.13, 0, -0.68, 0, P.armR);
    P.head = pivot(0, 1.52, 0, g); sph(o.skin, 0.36, 0.36, 0.34, 0, 0.34, 0, P.head);
    sph(C.black, 0.05, 0.06, 0.04, -0.13, 0.4, 0.31, P.head); sph(C.black, 0.05, 0.06, 0.04, 0.13, 0.4, 0.31, P.head);
    g.userData.P = P; return g;
  }
  const MODELS = {
    goose() {
      const g = new THREE.Group(), P = {};
      const body = pivot(0, 0.72, 0, g); P.body = body;
      sph(C.white, 0.5, 0.42, 0.68, 0, 0, 0, body); cone(C.white, 0.22, 0.5, 0, 0.12, -0.72, body).rotation.x = -1.9;
      P.wingL = pivot(-0.46, 0.1, 0, body); sph('#E4E1D4', 0.1, 0.26, 0.46, 0, 0, -0.05, P.wingL);
      P.wingR = pivot(0.46, 0.1, 0, body); sph('#E4E1D4', 0.1, 0.26, 0.46, 0, 0, -0.05, P.wingR);
      const neck = pivot(0, 0.25, 0.42, body); P.neck = neck; neck.rotation.x = 0.25;
      cyl(C.white, 0.15, 0.95, 0, 0.42, 0, neck);
      sph(C.white, 0.24, 0.22, 0.27, 0, 0.95, 0.04, neck);
      cone(C.orange, 0.12, 0.42, 0, 0.93, 0.4, neck).rotation.x = Math.PI / 2;
      sph(C.black, 0.05, 0.05, 0.05, -0.16, 1.02, 0.18, neck); sph(C.black, 0.05, 0.05, 0.05, 0.16, 1.02, 0.18, neck);
      const bl = box(C.black, 0.2, 0.05, 0.05, -0.14, 1.13, 0.2, neck); bl.rotation.z = -0.5; const br = box(C.black, 0.2, 0.05, 0.05, 0.14, 1.13, 0.2, neck); br.rotation.z = 0.5;
      P.footL = box(C.orange, 0.22, 0.07, 0.34, -0.2, 0.04, 0.08, g); P.footR = box(C.orange, 0.22, 0.07, 0.34, 0.2, 0.04, 0.08, g);
      cyl(C.orange, 0.05, 0.32, -0.2, 0.2, 0, g); cyl(C.orange, 0.05, 0.32, 0.2, 0.2, 0, g);
      g.userData.P = P; return g;
    },
    salesman() {
      const g = humanoid({ pants: C.navy, shirt: C.navy, skin: C.skin }), P = g.userData.P;
      box(C.white, 0.3, 0.6, 0.06, 0, 1.16, 0.25, g); box(C.red, 0.1, 0.5, 0.05, 0, 1.12, 0.29, g);
      box('#5A3A22', 0.74, 0.18, 0.7, 0, 0.72, 0, P.head); box('#5A3A22', 0.5, 0.12, 0.5, 0, 0.8, -0.02, P.head);
      box(C.white, 0.3, 0.1, 0.05, 0, 0.2, 0.33, P.head);
      box(C.brown, 0.16, 0.44, 0.6, 0, -0.95, 0, P.armR); box(C.brass, 0.18, 0.06, 0.1, 0, -0.76, 0, P.armR);
      P.armL.rotation.x = -1.3; box(C.white, 0.3, 0.4, 0.04, 0, -0.78, 0.1, P.armL);
      return g;
    },
    roomba() {
      const g = new THREE.Group(), P = {};
      const b = pivot(0, 0, 0, g); P.body = b;
      part(geo.disc, C.char, 0.78, 0.26, 0.78, 0, 0.2, 0, b); part(geo.disc, '#454B54', 0.56, 0.06, 0.56, 0, 0.36, 0, b);
      sph(C.white, 0.15, 0.15, 0.12, -0.22, 0.47, 0.42, b); sph(C.white, 0.15, 0.15, 0.12, 0.22, 0.47, 0.42, b);
      sph(C.black, 0.07, 0.07, 0.06, -0.2, 0.47, 0.52, b); sph(C.black, 0.07, 0.07, 0.06, 0.24, 0.45, 0.52, b);
      sph(mat('#FF3B30', { emissive: new THREE.Color('#FF3B30'), emissiveIntensity: 0.9 }), 0.07, 0.07, 0.07, 0, 0.3, 0.76, b);
      const k = pivot(0, 0.42, 0.1, b); P.knife = k; k.rotation.x = 0.35;
      box(C.black, 0.12, 0.1, 0.44, 0, 0.04, -0.28, k); box('#D5DBE1', 0.03, 0.2, 0.9, 0, 0.06, 0.38, k);
      box('#E9D9A6', 0.3, 0.03, 0.2, 0, 0.0, -0.22, b).position.y = 0.42;
      g.userData.P = P; return g;
    },
    inspector() {
      const g = humanoid({ pants: '#F4EDE4', shirt: C.salmon, skin: C.skin, shoes: C.salmon }), P = g.userData.P;
      sph(C.blonde, 0.56, 0.5, 0.52, 0, 0.42, -0.06, P.head); box(C.blonde, 1.0, 0.5, 0.5, 0, 0.14, -0.12, P.head);
      box(C.black, 0.56, 0.13, 0.06, 0, 0.42, 0.33, P.head);
      box('#C2452D', 0.2, 0.06, 0.05, 0, 0.2, 0.34, P.head);
      P.armL.rotation.x = -1.25; box('#B98B55', 0.5, 0.62, 0.05, 0.14, -0.74, 0.12, P.armL); box(C.white, 0.42, 0.5, 0.03, 0.14, -0.76, 0.16, P.armL);
      P.armR.rotation.x = -1.5; P.armR.rotation.z = -0.2;
      g.scale.setScalar(1.45); const w = new THREE.Group(); w.add(g); w.userData.P = P; return w;
    },
    flamingo() {
      const g = new THREE.Group(), P = {};
      part(geo.disc, C.lawn, 0.5, 0.1, 0.5, 0, 0.05, 0, g);
      cyl('#C7557E', 0.04, 1.1, 0.05, 0.6, 0, g); cyl('#C7557E', 0.04, 0.5, -0.1, 0.95, 0.12, g).rotation.x = 0.9;
      const body = pivot(0, 1.3, 0, g); P.body = body;
      sph(C.pink, 0.42, 0.34, 0.6, 0, 0, 0, body); sph(C.pinkDeep, 0.1, 0.22, 0.44, -0.38, 0.03, -0.06, body); sph(C.pinkDeep, 0.1, 0.22, 0.44, 0.38, 0.03, -0.06, body);
      cone(C.pinkDeep, 0.18, 0.4, 0, 0.05, -0.66, body).rotation.x = -1.8;
      const neck = pivot(0, 0.12, 0.44, body); P.neck = neck;
      const n1 = cyl(C.pink, 0.1, 0.6, 0, 0.26, 0.1, neck); n1.rotation.x = 0.45;
      const n2 = cyl(C.pink, 0.09, 0.6, 0, 0.74, 0.1, neck); n2.rotation.x = -0.5;
      const head = pivot(0, 1.02, 0.02, neck); P.head = head;
      sph(C.pink, 0.17, 0.16, 0.2, 0, 0, 0.04, head);
      const bk = cone(C.white, 0.09, 0.3, 0, -0.06, 0.3, head); bk.rotation.x = 2.0; const tip = cone(C.black, 0.07, 0.18, 0, -0.2, 0.42, head); tip.rotation.x = 2.5;
      sph(C.black, 0.04, 0.04, 0.04, -0.13, 0.05, 0.12, head); sph(C.black, 0.04, 0.04, 0.04, 0.13, 0.05, 0.12, head);
      g.userData.P = P; return g;
    },
    gnome() {
      const g = new THREE.Group(), P = {};
      const b = pivot(0, 0, 0, g); P.body = b;
      cone(C.blue, 0.52, 1.0, 0, 0.5, 0, b); cyl(C.black, 0.5, 0.1, 0, 0.42, 0, b); box(C.brass, 0.2, 0.12, 0.06, 0, 0.42, 0.5, b);
      box(C.brown, 0.3, 0.16, 0.4, -0.2, 0.08, 0.14, b); box(C.brown, 0.3, 0.16, 0.4, 0.2, 0.08, 0.14, b);
      sph(C.skin, 0.36, 0.33, 0.34, 0, 1.08, 0, b);
      cone(C.white, 0.38, 0.72, 0, 0.78, 0.2, b).rotation.x = Math.PI - 0.25;
      sph('#F2A48E', 0.12, 0.11, 0.12, 0, 1.08, 0.34, b);
      sph(C.black, 0.045, 0.05, 0.04, -0.14, 1.19, 0.3, b); sph(C.black, 0.045, 0.05, 0.04, 0.14, 1.19, 0.3, b);
      cone(C.red, 0.42, 1.25, 0, 1.92, 0, b).rotation.z = 0.08;
      const gun = pivot(0.3, 0.8, 0.2, b); P.gun = gun; cyl(C.char, 0.05, 1.5, 0, 0, 0.55, gun).rotation.x = Math.PI / 2; box(C.brown, 0.1, 0.22, 0.4, 0, -0.06, -0.1, gun); cyl(C.char, 0.07, 0.3, 0, 0.12, 0.3, gun).rotation.x = Math.PI / 2;
      g.userData.P = P; return g;
    },
    sprinkler() {
      const g = new THREE.Group(), P = {};
      part(geo.disc, C.grey, 0.5, 0.16, 0.5, 0, 0.08, 0, g); cyl('#7D8791', 0.12, 0.8, 0, 0.5, 0, g); sph(C.brass, 0.18, 0.18, 0.18, 0, 0.95, 0, g);
      const arm = pivot(0, 0.98, 0, g); P.arm = arm;
      const a = cyl(C.brass, 0.06, 1.7, 0, 0, 0, arm); a.rotation.z = Math.PI / 2;
      cone(C.brass, 0.12, 0.3, 0.9, 0.06, 0, arm).rotation.z = -1.1; cone(C.brass, 0.12, 0.3, -0.9, 0.06, 0, arm).rotation.z = 1.1;
      const wm = mat('#8FD8F7', { transparent: true, opacity: 0.85 });
      for (let i = 0; i < 6; i++) { const s = i % 2 ? 1 : -1, t = 1 + Math.floor(i / 2) * 0.42; sph(wm, 0.09, 0.09, 0.09, s * t * 1.1, 0.25 - (t - 1) * 0.5, 0, arm).castShadow = false; }
      g.userData.P = P; return g;
    },
    leafdad() {
      const g = humanoid({ pants: C.khaki, shirt: C.polo, skin: C.skin, shoes: '#8A6A4A' }), P = g.userData.P;
      box(C.white, 0.31, 0.2, 0.33, 0, -0.5, 0, P.legL); box(C.white, 0.31, 0.2, 0.33, 0, -0.5, 0, P.legR);
      box(C.skin, 0.3, 0.2, 0.32, 0, -0.32, 0, P.legL); box(C.skin, 0.3, 0.2, 0.32, 0, -0.32, 0, P.legR);
      box(C.white, 0.74, 0.16, 0.7, 0, 0.62, 0, P.head); box(C.white, 0.5, 0.06, 0.4, 0, 0.56, 0.42, P.head);
      box('#8B5E3C', 0.4, 0.12, 0.06, 0, 0.22, 0.33, P.head);
      P.armR.rotation.x = -1.2; P.armL.rotation.x = -0.9; P.armL.rotation.z = 0.5;
      const bl = pivot(0, -0.74, 0.08, P.armR); P.blower = bl; bl.rotation.x = 1.2;
      box(C.orange, 0.36, 0.4, 0.5, 0, 0, 0, bl); const tube = cyl(C.char, 0.1, 1.1, 0, -0.02, 0.75, bl); tube.rotation.x = Math.PI / 2; cyl(C.char, 0.14, 0.16, 0, -0.02, 1.3, bl).rotation.x = Math.PI / 2;
      return g;
    },
    seagull() {
      const g = new THREE.Group(), P = {};
      const b = pivot(0, 0.5, 0, g); sph(C.white, 0.34, 0.28, 0.6, 0, 0, 0, b); sph(C.white, 0.2, 0.2, 0.22, 0, 0.16, 0.56, b);
      cone('#F2C230', 0.08, 0.3, 0, 0.13, 0.86, b).rotation.x = Math.PI / 2; box('#F6D56B', 0.05, 0.05, 0.42, 0.05, 0.1, 0.98, b).rotation.y = 0.5;
      sph(C.black, 0.04, 0.04, 0.04, -0.13, 0.22, 0.68, b); sph(C.black, 0.04, 0.04, 0.04, 0.13, 0.22, 0.68, b);
      box('#B9C2CC', 0.5, 0.05, 0.36, 0, 0.02, -0.72, b);
      P.wingL = pivot(-0.28, 0.08, 0, b); box('#B9C2CC', 1.05, 0.06, 0.46, -0.55, 0, 0, P.wingL); box(C.black, 0.3, 0.06, 0.4, -1.2, 0, 0, P.wingL);
      P.wingR = pivot(0.28, 0.08, 0, b); box('#B9C2CC', 1.05, 0.06, 0.46, 0.55, 0, 0, P.wingR); box(C.black, 0.3, 0.06, 0.4, 1.2, 0, 0, P.wingR);
      g.userData.P = P; return g;
    },
    boat() {
      const g = new THREE.Group(), P = {};
      box('#F6F4EC', 1.2, 0.36, 2.9, 0, 0.2, 0, g); box('#C0392B', 1.24, 0.1, 2.94, 0, 0.06, 0, g); cone('#F6F4EC', 0.6, 0.9, 0, 0.2, 1.85, g).rotation.x = Math.PI / 2;
      box('#3B6FD4', 1.0, 0.08, 1.9, 0, 1.25, -0.2, g); for (const x of [-0.45, 0.45]) for (const z of [-1.05, 0.65]) cyl('#F6F4EC', 0.04, 0.9, x, 0.8, z, g);
      const hats = [C.pink, '#F6D56B', '#5DBB63']; [-0.7, -0.1, 0.5].forEach((z, i) => { sph(C.skin, 0.2, 0.2, 0.2, i % 2 ? 0.22 : -0.22, 0.66, z, g); cone(hats[i], 0.14, 0.3, i % 2 ? 0.22 : -0.22, 0.98, z, g); });
      P.flag = pivot(0, 1.3, -1.25, g); cyl('#F6F4EC', 0.03, 0.8, 0, 0.4, 0, P.flag); box(C.pink, 0.5, 0.3, 0.04, 0.27, 0.62, 0, P.flag);
      g.userData.P = P; return g;
    },
    house() {
      const g = new THREE.Group(), P = {};
      box('#FFF6E9', 15, 8.5, 11, 0, 4.25, 0, g);
      const shape = new THREE.Shape(); shape.moveTo(-8.6, 0); shape.lineTo(0, 6.2); shape.lineTo(8.6, 0); shape.lineTo(-8.6, 0);
      const roof = new THREE.Mesh(new THREE.ExtrudeGeometry(shape, { depth: 12.6, bevelEnabled: false }), mat(C.pink)); roof.position.set(0, 8.5, -6.3); roof.castShadow = true; g.add(roof);
      box('#C9584A', 2, 5, 2, 4.4, 11.6, -2, g); box('#8A3E34', 2.5, 0.7, 2.5, 4.4, 14.2, -2, g);
      box('#2E8C8A', 2.6, 4.6, 0.4, 0, 2.3, 5.6, g); sph(C.brass, 0.25, 0.25, 0.25, 0.8, 2.3, 5.9, g);
      for (const x of [-4.6, 4.6]) { box('#8CCBEA', 3, 2.8, 0.4, x, 5, 5.6, g); box(C.white, 3.4, 0.4, 0.5, x, 3.5, 5.7, g); }
      box('#E8DCC6', 5, 0.5, 2.4, 0, 0.25, 7, g);
      const mb = pivot(6.4, 0, 11.5, g); cyl(C.brown, 0.22, 2.6, 0, 1.3, 0, mb); box(C.blue, 1, 1, 1.9, 0, 3, 0, mb); box(C.red, 0.12, 1, 0.5, 0.56, 3.4, 0.5, mb);
      P.sale = pivot(-6.5, 0, 12, g); P.sale.visible = false;
      cyl(C.white, 0.2, 6.5, 0, 3.25, 0, P.sale);
      g.userData.P = P; return g;
    },
  };
  const SCALE = { goose: 7.4, salesman: 7.0, roomba: 8.6, inspector: 7.0, flamingo: 7.6, gnome: 7.8, sprinkler: 7.4, leafdad: 7.2, seagull: 7.0, boat: 7.6, house: 1.3 };
  function makeProc(name) { const inner = MODELS[name](); const g = new THREE.Group(); inner.scale.multiplyScalar(SCALE[name] || 1); g.add(inner); g.userData.P = inner.userData.P; g.userData.kind = name; return g; }

  // ------------------------------------------------------------------ looks (three art directions on the same data)
  const LOOKS = {
    toy: { name: 'Toy diorama', ground: '#DCE6CC', lot: '#C4D2B4', water: '#7CC8EA', waterEdge: '#A9E0F5', casing: '#F4F1E6', road: { A: '#4C5564', B: '#566070', C: '#5E6877', S: '#7A8494' }, path: '#EFE3BF', dash: '#F6D56B', label: '#FFFFFF', bridge: '#E9D6A8',
      green: { park: '#A8D98A', grass: '#B5DE98', wood: '#8FCB7C', pitch: '#9AD48A', cemetery: '#B9D3A6', playground: '#F1DFA4', school: '#E9E2C4', farmland: '#D9DFA6' }, homeLot: '#8FD68A', lane: 'rgba(255,120,165,0.95)', laneAlt: 'rgba(255,255,255,0.9)',
      walls: ['#F2CDB8', '#F6DDA0', '#BFD9EC', '#DCC8EA', '#C8E2C0', '#F2BCC6', '#F7E6C4', '#EBD3BC'], roofs: ['#D9765E', '#7389A6', '#C9963F', '#A07458', '#5F9278', '#B45C70', '#E0895B'],
      hScale: 0.75, hMin: 5, hMax: 30, hemi: [0xeaf4ff, 0x9fb38a, 0.6], sun: [0xffe9c4, 1.0], trees: ['#4FAE5B', '#6CC06A', '#3F9B57', '#86C96B'], treeScale: 1, pol: 0.8, rim: '#A9825C', lip: '#8FC97A', padLawn: '#7FD08A', padRoof: '#C9CED6' },
    night: { name: 'Night shift', ground: '#2B3A42', lot: '#25323A', water: '#1B5580', waterEdge: '#3A86B0', casing: '#3A4753', road: { A: '#161B22', B: '#181E26', C: '#1B222B', S: '#232B35' }, path: '#55604F', dash: '#F2B84B', label: '#C8D6E0', bridge: '#5A5140',
      green: { park: '#2C5444', grass: '#30594A', wood: '#234A3C', pitch: '#2F5A48', cemetery: '#30483F', playground: '#55533A', school: '#3D4238', farmland: '#3F4A35' }, homeLot: '#3E7A56', lane: 'rgba(255,110,160,0.95)', laneAlt: 'rgba(170,215,255,0.9)',
      walls: ['#4A5870', '#57506C', '#456472', '#5E5668', '#4B605A', '#635266', '#575F75'], roofs: ['#343D50', '#3D3B50', '#30484F', '#423B48'],
      hScale: 0.75, hMin: 5, hMax: 30, hemi: [0x9fbdf0, 0x26383c, 0.85], sun: [0xbcd2ff, 0.8], trees: ['#245C46', '#2B6A4D', '#1F5240'], treeScale: 1, pol: 0.8, rim: '#3A3A44', lip: '#2C5444', padLawn: '#4FA874', padRoof: '#7B8696', windows: true },
    paper: { name: 'Paper map', ground: '#F4EEDF', lot: '#E2D8C0', water: '#B5DBF0', waterEdge: '#8FC4E2', casing: '#C9C2B2', road: { A: '#FFE9A8', B: '#FFF6D6', C: '#FFFFFF', S: '#FFFFFF' }, path: '#D8CFB8', dash: 'rgba(0,0,0,0)', label: '#4A5560', bridge: '#B9AE96',
      green: { park: '#CDE7B8', grass: '#D6ECC2', wood: '#BFE0A9', pitch: '#C6E4B4', cemetery: '#D5E2C4', playground: '#F3E6B8', school: '#EFE8CF', farmland: '#E6E9BE' }, homeLot: '#BFE6B0', lane: 'rgba(226,61,119,0.9)', laneAlt: 'rgba(60,110,190,0.75)',
      walls: ['#CDBF9F', '#D2C5A6', '#C8BA9A'], roofs: ['#E4D9BF', '#E8DDC5', '#DFD3B8'],
      hScale: 0.09, hMin: 1.4, hMax: 3.2, hemi: [0xffffff, 0xe6dfcf, 0.78], sun: [0xfff4e0, 0.75], trees: ['#8CC97A', '#9DD389', '#7FBE70'], treeScale: 0.55, pol: 0.5, rim: '#D9CFB8', lip: '#EFE7D4', padLawn: '#8FD08A', padRoof: '#C9CED6' },
  };

  // ------------------------------------------------------------------ themes (same archetypes, different cast)
  const FALLBACK = { rapid: 'flamingo', slow: 'sprinkler', knockback: 'leafdad', sniper: 'gnome', swarm: 'goose', walker: 'salesman', tank: 'roomba', flyer: 'seagull', boss: 'inspector', boat: 'boat' };
  const THEMES = {
    hoa: { name: 'HOA Feud', hp: 'Curb appeal', cash: 'Petty cash', pack: null, lose: 'is now for sale',
      names: { rapid: 'Flamingo Sentry', slow: 'Sprinkler', knockback: 'Leaf-Blower Dad', sniper: 'Gnome Sniper', swarm: 'geese', walker: 'salesmen', tank: 'rogue vacuums', flyer: 'gulls', boss: 'the HOA inspector', boat: 'a party boat' },
      quips: { swarm: ['HONK', 'HONK!', 'hjönk'], walker: ['Got a minute?', 'Have you considered solar?', 'I was just in the area!'], tank: ['bzzzt', 'CLEANING.', 'error: knife'], flyer: ['MINE', 'skraaa'], boss: ['Your bins are visible.', 'That beige is not approved.', 'I will be issuing a citation.'], boat: ['WOOOO', 'Is this the museum?'], home: ['Nice lawn. :)', 'Per my last note...', 'We need to talk about your hedge.', 'This is why we have an HOA.'] } },
    tourist: { name: 'Tourist Season', hp: 'Peace and quiet', cash: 'Tip jar', pack: 'tourist', lose: 'is now a souvenir shop',
      files: { rapid: 'rapid_herring_cart', slow: 'slow_stroopwafel_stand', knockback: 'knockback_bike_bell', sniper: 'sniper_cheese_catapult', swarm: 'swarm_selfie_tourist', walker: 'walker_stag_party', tank: 'tank_beer_bike', flyer: 'flyer_seagull', boss: 'boss_tour_guide' },
      names: { rapid: 'Herring Cart', slow: 'Stroopwafel Stand', knockback: 'Bike Bell', sniper: 'Cheese Catapult', swarm: 'selfie tourists', walker: 'stag partiers', tank: 'beer bikes', flyer: 'chip-stealing gulls', boss: 'the tour guide', boat: 'a canal cruise' },
      quips: { swarm: ['Is this the red light district?', 'One more photo!', 'So cute!'], walker: ['LADS LADS LADS', 'Where is the coffee shop?'], tank: ['WOOOO', 'Pedal!'], flyer: ['MINE', 'skraaa'], boss: ['Follow the umbrella!', 'On your left, a local.'], boat: ['Is that a real house?', 'Wave at the locals!'], home: ['TRING TRING', 'This is a bike lane.', 'Doe normaal.', 'Not a museum. I live here.'] } },
    delivery: { name: 'Return to Sender', hp: 'Porch space', cash: 'Store credit', pack: 'delivery', lose: 'is buried in parcels',
      files: { rapid: 'rapid_guard_chihuahua', slow: 'slow_sticky_doormat', knockback: 'knockback_mailbox_cannon', sniper: 'sniper_doorbell_cam', swarm: 'swarm_pizza_moped', walker: 'walker_box_courier', tank: 'tank_giant_parcel', flyer: 'flyer_delivery_drone', boss: 'boss_singing_gorilla' },
      names: { rapid: 'Guard Chihuahua', slow: 'Sticky Doormat', knockback: 'Mailbox Cannon', sniper: 'Doorbell Cam', swarm: 'pizza mopeds', walker: 'box couriers', tank: 'giant parcels', flyer: 'delivery drones', boss: 'the singing gorilla', boat: 'a cargo barge' },
      quips: { swarm: ['40 pizzas for... you?', 'Extra anchovies!'], walker: ['Sign here.', 'You were out.'], tank: ['FRAGILE', 'this side up'], flyer: ['bzzzzz', 'Package for you'], boss: ['Haaappy birthday...', 'It is not your birthday.'], boat: ['Bulk order!', 'Pallet incoming'], home: ['I did not order this.', 'Return to sender.', 'Who sent 40 pizzas?', 'Leave it with a neighbour.'] } },
    critters: { name: 'Critter Uprising', hp: 'Bin integrity', cash: 'Birdseed', pack: 'critters', lose: 'now belongs to the raccoons',
      files: { rapid: 'rapid_scarecrow', slow: 'slow_kiddie_pool', knockback: 'knockback_rake_trap', sniper: 'sniper_fence_cat', swarm: 'swarm_squirrel', walker: 'walker_raccoon', tank: 'tank_cone_tortoise', flyer: 'flyer_pigeon', boss: 'boss_bin_bear' },
      names: { rapid: 'Scarecrow', slow: 'Kiddie Pool', knockback: 'Rake Trap', sniper: 'Fence Cat', swarm: 'squirrels', walker: 'raccoons', tank: 'cone tortoises', flyer: 'pigeons', boss: 'the bin bear', boat: 'a duck flotilla' },
      quips: { swarm: ['chk chk', 'ACORN'], walker: ['*rustle*', 'bins?'], tank: ['...', 'slow and steady'], flyer: ['coo', 'COO'], boss: ['GRRR', 'bin. now.'], boat: ['quack', 'QUACK'], home: ['Not the bins!', 'Shoo!', 'Who let them organise?', 'They have a leader now.'] } },
  };
  const GLB_SCALE = { rapid: 7.2, slow: 7.2, knockback: 7.2, sniper: 7.2, swarm: 6.4, walker: 6.8, tank: 6.6, flyer: 6.4, boss: 7.2 };

  // ------------------------------------------------------------------ renderer + scene
  const canvasWrap = document.createElement('div'); canvasWrap.className = 'poc-canvas'; stage.appendChild(canvasWrap);
  let renderer;
  try { renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'high-performance' }); } catch (e) { stage.insertAdjacentHTML('beforeend', '<p class="poc-msg">This browser could not start WebGL, so the 3D demo cannot run here.</p>'); return; }
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.outputEncoding = THREE.sRGBEncoding; renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  canvasWrap.appendChild(renderer.domElement);
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(30, 1.6, 10, 4000);
  const hemi = new THREE.HemisphereLight(0xeaf4ff, 0x9fb38a, 0.6); scene.add(hemi);
  const sun = new THREE.DirectionalLight(0xffe9c4, 1.0); sun.position.set(-300, 360, 220); sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048); const sc = sun.shadow.camera; sc.left = -260; sc.right = 260; sc.top = 260; sc.bottom = -260; sc.near = 50; sc.far = 1200; sun.shadow.bias = -0.0006; sun.shadow.normalBias = 0.6;
  scene.add(sun); scene.add(sun.target);
  const porch = new THREE.PointLight(0xffc878, 0, 190, 1.6); porch.position.set(0, 26, 0); scene.add(porch);

  const cam = { az: -0.6, pol: 0.8, dist: 700, auto: true, R: 200, zoom: 1, tx: 0, tz: 0, gx: 0, gz: 0, spin: 0, k: 3.05 };
  function placeCamera() { const D = cam.dist, sp = Math.sin(cam.pol); camera.position.set(cam.tx + D * sp * Math.sin(cam.az), D * Math.cos(cam.pol), cam.tz + D * sp * Math.cos(cam.az)); camera.lookAt(cam.tx, -D * (cam.portrait ? 0.012 : 0.066), cam.tz); }
  function resize() { const w = canvasWrap.clientWidth || 600, h = canvasWrap.clientHeight || 400; renderer.setSize(w, h, false); camera.aspect = w / h; cam.k = Math.max(3.05, 3.4 / (w / h)); cam.portrait = w / h < 0.9; cam.plus = w < 520 ? 38 : 46; camera.updateProjectionMatrix(); }
  if (window.ResizeObserver) new ResizeObserver(resize).observe(canvasWrap); else window.addEventListener('resize', resize);

  // ------------------------------------------------------------------ labels (canvas sprites)
  function labelSprite(text, o) {
    o = o || {}; const pad = 14, fs = 34, cv = document.createElement('canvas'), cx = cv.getContext('2d'), font = '700 ' + fs + 'px "Barlow Condensed", "Arial Narrow", sans-serif';
    cx.font = font; const w = Math.ceil(cx.measureText(text).width) + pad * 2, h = fs + pad * 1.4; cv.width = w; cv.height = h; cx.font = font;
    cx.fillStyle = o.bg || '#1F2A24'; const r = 12; cx.beginPath(); cx.moveTo(r, 0); cx.arcTo(w, 0, w, h, r); cx.arcTo(w, h, 0, h, r); cx.arcTo(0, h, 0, 0, r); cx.arcTo(0, 0, w, 0, r); cx.fill();
    cx.fillStyle = o.fg || '#fff'; cx.textBaseline = 'middle'; cx.fillText(text, pad, h / 2 + 2);
    const tex = new THREE.CanvasTexture(cv); tex.encoding = THREE.sRGBEncoding;
    const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, depthTest: false, transparent: true })); const k = (o.size || 13) / h; s.scale.set(w * k, h * k, 1); s.renderOrder = 10; return s;
  }

  // ------------------------------------------------------------------ models: procedural by default, Blender GLBs per theme pack
  const G = { boards: {}, board: null, enemies: [], towers: [], shots: [], fx: [], cash: 0, hp: 100, wave: 0, queue: [], waveGap: 2, speed: 1, over: false, menu: null, next: null, gap: 0, frozen: true, t: 0, theme: 'hoa', look: 'toy', slug: '', glb: {} };
  function makeModel(arch) {
    const th = THEMES[G.theme], pack = th.pack && G.glb[th.pack], src = pack && th.files[arch] && pack[th.files[arch]];
    if (src) { const g = new THREE.Group(), inner = src.clone(true); inner.scale.setScalar(GLB_SCALE[arch] || 7); g.add(inner); g.userData.glb = true; g.userData.kind = arch; return g; }
    return makeProc(FALLBACK[arch]);
  }
  function loadPack(pack) {
    if (!pack || G.glb[pack]) return Promise.resolve();
    if (!THREE.GLTFLoader) { G.glb[pack] = {}; return Promise.resolve(); }
    const loader = new THREE.GLTFLoader(), store = {}, files = Object.values(Object.values(THEMES).find(t => t.pack === pack).files);
    // the published page serves models as glTF JSON (its host does not serve .glb); a local checkout has the .glb files
    const get = (f, ext, next) => res => loader.load('models/' + pack + '/' + f + ext, gl => { gl.scene.traverse(o => { if (o.isMesh) o.castShadow = true; }); store[f] = gl.scene; res(); }, undefined, () => (next ? next(res) : res()));
    return Promise.all(files.map(f => new Promise(get(f, '.json', get(f, '.glb'))))).then(() => { G.glb[pack] = store; });
  }

  // ------------------------------------------------------------------ board build
  const POI_RULES = {
    cafe: ['CAFE', 'towers nearby fire 20% faster', '#8B5A2B'], pub: ['PUB', 'passing units stagger', '#7A3E9D'], bar: ['BAR', 'passing units stagger', '#7A3E9D'],
    school: ['SCHOOL', 'scooter-kid rush at 3pm', '#D9822B'], fast_food: ['FAST FOOD', 'units stop for a snack', '#C0392B'], restaurant: ['RESTAURANT', 'units stop for a snack', '#C0392B'],
    fire_station: ['FIRE STATION', 'free sprinkler upgrade', '#C0392B'], place_of_worship: ['CHURCH', 'no attacks on Sundays', '#4E6E8E'], supermarket: ['SUPERMARKET', 'unlocks shopping-cart rams', '#2E7D5B'],
    library: ['LIBRARY', 'noise complaints cost half', '#4E6E8E'], park: ['PARK', 'geese are 25% cheaper here', '#3E8E41'], playground: ['PLAYGROUND', 'spawns toddlers', '#D9822B'],
    museum: ['MUSEUM', 'tourists clog the street', '#4E6E8E'], attraction: ['LANDMARK', 'tourists clog the street', '#4E6E8E'], police: ['POLICE', 'door-to-door sales banned', '#2B3A67'], bakery: ['BAKERY', 'geese get distracted', '#8B5A2B'],
  };
  function mkRoute(pts) { const cum = [0]; for (let k = 1; k < pts.length; k++) cum.push(cum[k - 1] + Math.hypot(pts[k].x - pts[k - 1].x, pts[k].z - pts[k - 1].z)); return { pts, cum, len: cum[cum.length - 1] }; }
  function sample(rt, d) { d = clamp(d, 0, rt.len); const cum = rt.cum; let i = 1; while (i < cum.length - 1 && cum[i] < d) i++; const t = (d - cum[i - 1]) / ((cum[i] - cum[i - 1]) || 1), a = rt.pts[i - 1], b = rt.pts[i]; return { x: lerp(a.x, b.x, t), z: lerp(a.z, b.z, t) }; }
  function dijkstra(nodes, src, cost) {
    const N = nodes.length, dist = new Float64Array(N).fill(Infinity), prev = new Int32Array(N).fill(-1), done = new Uint8Array(N); if (src < 0) return { dist, prev }; dist[src] = 0;
    for (;;) { let u = -1, best = Infinity; for (let i = 0; i < N; i++) if (!done[i] && dist[i] < best) { best = dist[i]; u = i; } if (u < 0) break; done[u] = 1;
      for (const a of nodes[u].adj) { const w = cost(a); if (w === Infinity) continue; if (dist[u] + w < dist[a.to]) { dist[a.to] = dist[u] + w; prev[a.to] = u; } } }
    return { dist, prev };
  }
  function buildBoard(data, lookId) {
    const L = LOOKS[lookId], B = { data, R: data.R, group: new THREE.Group(), pads: [], entrances: [], label: data.label, look: lookId, slug: data.slug };
    const R = data.R, rand = rng(data.slug.length * 7919 + 13);
    // street graph in world coords. Ground units may only ever move along these edges.
    const N = data.nodes.length / 3, nodes = []; for (let i = 0; i < N; i++) nodes.push({ x: data.nodes[i * 3], z: -data.nodes[i * 3 + 1], rim: data.nodes[i * 3 + 2], adj: [] });
    const edges = data.edges.map(e => { const a = nodes[e[0]], b = nodes[e[1]], len = Math.hypot(a.x - b.x, a.z - b.z); a.adj.push({ to: e[1], len, c: e[2] }); b.adj.push({ to: e[0], len, c: e[2] }); return { a, b, c: e[2], br: e[3] }; });
    const roadEdges = edges.filter(e => e.c !== 'F');
    // water polygons: nothing on foot or on wheels may be placed or routed here
    const waters = data.water.map(w => { const p = []; let minx = 1e9, maxx = -1e9, minz = 1e9, maxz = -1e9; for (let i = 0; i < w.p.length; i += 2) { const x = w.p[i], z = -w.p[i + 1]; p.push(x, z); minx = Math.min(minx, x); maxx = Math.max(maxx, x); minz = Math.min(minz, z); maxz = Math.max(maxz, z); } return { p, minx, maxx, minz, maxz }; });
    const inWater = (x, z) => { for (const w of waters) if (x >= w.minx && x <= w.maxx && z >= w.minz && z <= w.maxz && pip(x, z, w.p)) return true; return false; };
    B.inWater = inWater;
    let home = -1, hd = 1e9; nodes.forEach((n, i) => { if (!n.adj.some(a => RANK[a.c] >= 2)) return; const d = Math.hypot(n.x, n.z); if (d > 12 && d < hd) { hd = d; home = i; } });
    const dR = dijkstra(nodes, home, a => a.c === 'F' ? Infinity : a.len * (a.c === 'S' ? 1.25 : 1)), dA = dijkstra(nodes, home, a => a.len * (a.c === 'F' ? 0.8 : a.c === 'S' ? 1.25 : 1));
    const hn = nodes[home], hl = Math.hypot(hn.x, hn.z) || 1, door = { x: hn.x / hl * 13, z: hn.z / hl * 13 };
    const routeFrom = (i, D) => { const pts = []; for (let u = i; u >= 0; u = D.prev[u]) pts.push({ x: nodes[u].x, z: nodes[u].z }); pts.push(door); return mkRoute(pts); };
    function streetName(x, z) { let best = '', bd = 22; for (const nm of data.names) { const p = nm.p; for (let k = 0; k < p.length - 2; k += 2) { const d = segDist(x, z, p[k], -p[k + 1], p[k + 2], -p[k + 3]); if (d < bd) { bd = d; best = nm.n; } } } return best; }
    function pickEntrances(ns, D, filter, sep, max) {
      const cand = []; ns.forEach((n, i) => { if (!n.rim || !isFinite(D.dist[i]) || !n.adj.length) return; const c = n.adj[0].c; if (!filter(c)) return; cand.push({ i, c, ang: Math.atan2(n.z, n.x), d: D.dist[i] }); });
      cand.sort((a, b) => (RANK[b.c] || 0) - (RANK[a.c] || 0) || a.d - b.d); const out = [];
      for (const c of cand) { if (out.length >= max) break; if (out.every(o => Math.abs(Math.atan2(Math.sin(o.ang - c.ang), Math.cos(o.ang - c.ang))) > sep)) out.push(c); }
      return out;
    }
    const roadEnt = pickEntrances(nodes, dR, c => RANK[c] >= 2, 0.95, 4).map(e => Object.assign(routeFrom(e.i, dR), { kind: 'road', node: nodes[e.i], name: streetName(nodes[e.i].x, nodes[e.i].z) || 'a side street' }));
    const pathEnt = pickEntrances(nodes, dA, c => c === 'F', 1.3, 2).map(e => Object.assign(routeFrom(e.i, dA), { kind: 'path', node: nodes[e.i], name: streetName(nodes[e.i].x, nodes[e.i].z) || 'the footpath' }));
    B.roadEnt = roadEnt; B.pathEnt = pathEnt.length ? pathEnt : roadEnt; B.entrances = roadEnt.concat(pathEnt);
    // canal network: boats sail the real waterways to the quay nearest the house, then passengers walk the streets
    B.boatEnt = [];
    if (data.wnodes && data.wnodes.length) {
      const WN = data.wnodes.length / 3, wn = []; for (let i = 0; i < WN; i++) wn.push({ x: data.wnodes[i * 3], z: -data.wnodes[i * 3 + 1], rim: data.wnodes[i * 3 + 2], adj: [] });
      for (const e of data.wedges) { const a = wn[e[0]], b = wn[e[1]], len = Math.hypot(a.x - b.x, a.z - b.z); a.adj.push({ to: e[1], len, c: 'W' }); b.adj.push({ to: e[0], len, c: 'W' }); }
      let dock = -1, dd = 1e9; wn.forEach((n, i) => { const d = Math.hypot(n.x, n.z); if (n.adj.length && !n.rim && d < dd) { dd = d; dock = i; } });
      const dW = dijkstra(wn, dock, a => a.len);
      let quay = -1, qd = 1e9; if (dock >= 0) nodes.forEach((n, i) => { if (!isFinite(dR.dist[i]) || inWater(n.x, n.z)) return; const d = Math.hypot(n.x - wn[dock].x, n.z - wn[dock].z); if (d < qd) { qd = d; quay = i; } });
      if (dock >= 0 && quay >= 0 && qd < 60) for (const e of pickEntrances(wn, dW, () => true, 1.2, 2)) { const pts = []; for (let u = e.i; u >= 0; u = dW.prev[u]) pts.push({ x: wn[u].x, z: wn[u].z }); if (pts.length < 2) continue; B.boatEnt.push(Object.assign(mkRoute(pts), { kind: 'water', node: wn[e.i], name: 'the canal', walk: routeFrom(quay, dR) })); }
    }

    // buildings: drop the ones on the home lot, keep polys for roof pads
    const blds = []; for (const b of data.bld) { const p = []; let cx = 0, cz = 0; for (let k = 0; k < b.p.length; k += 2) { p.push(b.p[k], -b.p[k + 1]); cx += b.p[k]; cz -= b.p[k + 1]; } const n = p.length / 2; cx /= n; cz /= n;
      let near = pip(0, 0, p) || Math.hypot(cx, cz) < 30; for (let k = 0; k < p.length && !near; k += 2) if (Math.hypot(p[k], p[k + 1]) < 24) near = true; if (near) continue;
      let minx = 1e9, maxx = -1e9, minz = 1e9, maxz = -1e9; for (let k = 0; k < p.length; k += 2) { minx = Math.min(minx, p[k]); maxx = Math.max(maxx, p[k]); minz = Math.min(minz, p[k + 1]); maxz = Math.max(maxz, p[k + 1]); }
      blds.push({ p, h: clamp((b.h > 0 ? b.h : 7 + rand() * 6) * L.hScale, L.hMin, L.hMax), minx, maxx, minz, maxz }); }
    const pos = [], nor = [], col = [], cw = new THREE.Color(), cr = new THREE.Color(), win = [];
    for (const b of blds) {
      const sh = new THREE.Shape(); for (let k = 0; k < b.p.length; k += 2) { if (k === 0) sh.moveTo(b.p[k], -b.p[k + 1]); else sh.lineTo(b.p[k], -b.p[k + 1]); }
      let g; try { g = new THREE.ExtrudeGeometry(sh, { depth: b.h, bevelEnabled: false }); } catch (e) { continue; }
      g.rotateX(-Math.PI / 2); const P = g.attributes.position.array, Nn = g.attributes.normal.array;
      cw.set(L.walls[Math.floor(rand() * L.walls.length)]).convertSRGBToLinear(); cr.set(L.roofs[Math.floor(rand() * L.roofs.length)]).convertSRGBToLinear();
      for (let k = 0; k < P.length; k += 3) { pos.push(P[k], P[k + 1], P[k + 2]); nor.push(Nn[k], Nn[k + 1], Nn[k + 2]); const c = Nn[k + 1] > 0.5 ? cr : cw; col.push(c.r, c.g, c.b); }
      g.dispose();
      if (L.windows) for (let k = 0, n = b.p.length; k < n; k += 2) { const x1 = b.p[k], z1 = b.p[k + 1], x2 = b.p[(k + 2) % n], z2 = b.p[(k + 3) % n], len = Math.hypot(x2 - x1, z2 - z1); for (let d = 3; d < len - 2; d += 6.5) { if (rand() < 0.5) continue; const t = d / len; win.push(lerp(x1, x2, t), 2.5 + Math.floor(rand() * Math.max(1, (b.h - 3) / 3)) * 3, lerp(z1, z2, t)); } }
    }
    const bg = new THREE.BufferGeometry(); bg.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); bg.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3)); bg.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
    const bm = new THREE.Mesh(bg, new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.9, metalness: 0 })); bm.castShadow = true; bm.receiveShadow = true; B.group.add(bm);
    if (win.length) { const wg = new THREE.BufferGeometry(); wg.setAttribute('position', new THREE.Float32BufferAttribute(win, 3)); B.group.add(new THREE.Points(wg, new THREE.PointsMaterial({ color: 0xffd58a, size: 3.4, sizeAttenuation: true }))); }
    const bldAt = (x, z) => { for (const b of blds) if (x >= b.minx && x <= b.maxx && z >= b.minz && z <= b.maxz && pip(x, z, b.p)) return b; return null; };
    const roadClear = (x, z, extra) => { for (const e of roadEdges) if (segDist(x, z, e.a.x, e.a.z, e.b.x, e.b.z) < ROAD_W[e.c] / 2 + extra) return false; return true; };

    // tower pads along the threat routes: lawn if free, rooftop if the lot is built on, never on water
    const cands = [];
    for (const rt of roadEnt.concat(pathEnt)) for (let d = rt.len - 34; d > 40; d -= 30) {
      const a = sample(rt, d), b = sample(rt, d + 2); const dx = b.x - a.x, dz = b.z - a.z, Ln = Math.hypot(dx, dz) || 1, nx = -dz / Ln, nz = dx / Ln;
      for (const s of [1, -1]) for (const off of [13, 17, 21, 27]) { const x = a.x + nx * s * off, z = a.z + nz * s * off; if (Math.hypot(x, z) > R - 16 || Math.hypot(x, z) < 30) continue; if (!roadClear(x, z, 6.5)) continue;
        if (inWater(x, z) || inWater(x + 6, z) || inWater(x - 6, z) || inWater(x, z + 6) || inWater(x, z - 6)) continue; const bl = bldAt(x, z);
        if (bl && !(bldAt(x + 3, z) === bl && bldAt(x - 3, z) === bl && bldAt(x, z + 3) === bl && bldAt(x, z - 3) === bl)) continue;
        cands.push({ x, z, y: bl ? bl.h : 0, roof: !!bl, key: Math.hypot(x, z) + (bl ? 25 : 0) }); break; }
    }
    cands.sort((a, b) => a.key - b.key);
    for (const c of cands) { if (B.pads.length >= 30) break; if (B.pads.every(p => Math.hypot(p.x - c.x, p.z - c.z) > 22)) B.pads.push(c); }
    const padGeo = new THREE.CylinderGeometry(7.2, 7.8, 1.2, 24), ringGeo = new THREE.TorusGeometry(7.6, 0.7, 6, 32);
    for (const p of B.pads) { const m = new THREE.Mesh(padGeo, new THREE.MeshStandardMaterial({ color: new THREE.Color(p.roof ? L.padRoof : L.padLawn).convertSRGBToLinear(), roughness: 0.9 })); m.position.set(p.x, p.y + 0.6, p.z); m.receiveShadow = true;
      const ring = new THREE.Mesh(ringGeo, new THREE.MeshBasicMaterial({ color: 0xffffff })); ring.rotation.x = Math.PI / 2; ring.position.y = 0.7; m.add(ring); m.userData.pad = p; p.mesh = m; p.ring = ring; B.group.add(m); }
    const pc = document.createElement('canvas'); pc.width = pc.height = 128; const px = pc.getContext('2d'); px.fillStyle = '#FFFFFF'; px.beginPath(); px.arc(64, 64, 56, 0, 7); px.fill(); px.lineWidth = 10; px.strokeStyle = '#E23D77'; px.stroke(); px.lineCap = 'round'; px.lineWidth = 15; px.beginPath(); px.moveTo(64, 34); px.lineTo(64, 94); px.moveTo(34, 64); px.lineTo(94, 64); px.stroke();
    const plusTex = new THREE.CanvasTexture(pc); plusTex.encoding = THREE.sRGBEncoding;
    for (const p of B.pads) { const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: plusTex, depthTest: false, transparent: true })); sp.position.set(p.x, p.y + 10, p.z); sp.renderOrder = 8; p.plus = sp; B.group.add(sp); }
    B.coach = labelSprite('TAP A + TO BUILD', { bg: '#E23D77', size: 12 }); B.coach.visible = false; B.group.add(B.coach);

    // ground texture: the real map, painted
    const S = 2048, k = S / (2 * R), cv = document.createElement('canvas'); cv.width = cv.height = S; const cx = cv.getContext('2d');
    const X = x => (x + R) * k, Y = z => (z + R) * k;
    cx.save(); cx.beginPath(); cx.arc(S / 2, S / 2, S / 2, 0, 7); cx.clip();
    cx.fillStyle = L.ground; cx.fillRect(0, 0, S, S);
    const poly = p => { cx.beginPath(); for (let i = 0; i < p.length; i += 2) { if (i === 0) cx.moveTo(X(p[i]), Y(-p[i + 1])); else cx.lineTo(X(p[i]), Y(-p[i + 1])); } cx.closePath(); };
    for (const g of data.green) { poly(g.p); cx.fillStyle = L.green[g.k] || L.green.grass; cx.fill(); }
    for (const w of data.water) { poly(w.p); cx.fillStyle = L.water; cx.fill(); cx.strokeStyle = L.waterEdge; cx.lineWidth = 3; cx.stroke(); }
    cx.fillStyle = L.lot; for (const b of blds) { cx.beginPath(); for (let i = 0; i < b.p.length; i += 2) { if (i === 0) cx.moveTo(X(b.p[i]), Y(b.p[i + 1])); else cx.lineTo(X(b.p[i]), Y(b.p[i + 1])); } cx.fill(); }
    cx.lineCap = 'round'; cx.lineJoin = 'round';
    const trace = p => { cx.beginPath(); for (let i = 0; i < p.length; i += 2) { if (i === 0) cx.moveTo(X(p[i]), Y(-p[i + 1])); else cx.lineTo(X(p[i]), Y(-p[i + 1])); } };
    const strokeRoads = (cls, color, wScale, dash, onlyBridge) => { cx.strokeStyle = color; cx.setLineDash(dash || []); for (const r of data.roads) { if (!cls.includes(r.c) || (onlyBridge && !r.b)) continue; cx.lineWidth = ROAD_W[r.c] * wScale * k; trace(r.p); cx.stroke(); } cx.setLineDash([]); };
    strokeRoads('F', L.path, 1, [k * 3, k * 5]);
    strokeRoads('ABCS', L.casing, 1.28);
    cx.lineCap = 'butt'; strokeRoads('ABCSF', L.bridge, 1.75, null, true); cx.lineCap = 'round'; // bridge decks: the only way across water on foot
    strokeRoads('S', L.road.S, 1); strokeRoads('C', L.road.C, 1); strokeRoads('B', L.road.B, 1); strokeRoads('A', L.road.A, 1);
    cx.strokeStyle = L.dash; cx.lineWidth = 0.7 * k; cx.setLineDash([k * 5, k * 6]); for (const r of data.roads) { if (r.c !== 'A' && r.c !== 'B') continue; trace(r.p); cx.stroke(); } cx.setLineDash([]);
    cx.fillStyle = L.homeLot; cx.beginPath(); cx.arc(X(0), Y(0), 21 * k, 0, 7); cx.fill();
    cx.strokeStyle = L.path; cx.lineWidth = 5 * k; cx.beginPath(); cx.moveTo(X(0), Y(0)); cx.lineTo(X(hn.x), Y(hn.z)); cx.stroke();
    // threat lanes: chevrons pointing home (pink on streets, pale on footpaths, on the water for boats)
    for (const rt of B.entrances.concat(B.boatEnt)) { cx.fillStyle = rt.kind === 'road' ? L.lane : L.laneAlt;
      for (let d = 8; d < rt.len - (rt.kind === 'water' ? 2 : 16); d += 13) { const a = sample(rt, d), b = sample(rt, d + 1.5); const ang = Math.atan2(b.z - a.z, b.x - a.x); cx.save(); cx.translate(X(a.x), Y(a.z)); cx.rotate(ang); const u = k * (rt.kind === 'road' ? 2.1 : 1.4); cx.beginPath(); cx.moveTo(u, 0); cx.lineTo(-u, -u); cx.lineTo(-u * 0.3, 0); cx.lineTo(-u, u); cx.closePath(); cx.fill(); cx.restore(); } }
    // street names
    const placed = []; cx.fillStyle = L.label; cx.textAlign = 'center'; cx.textBaseline = 'middle'; cx.font = '700 ' + Math.round(6.2 * k) + 'px "Barlow Condensed", "Arial Narrow", sans-serif';
    for (const nm of data.names) { const p = nm.p; let bi = -1, bl = 0; for (let i = 0; i < p.length - 2; i += 2) { const l = Math.hypot(p[i + 2] - p[i], p[i + 3] - p[i + 1]), mx = (p[i] + p[i + 2]) / 2, my = (p[i + 1] + p[i + 3]) / 2; if (Math.hypot(mx, my) < R - 45 && l > bl) { bl = l; bi = i; } }
      const text = nm.n.toUpperCase(); if (bi < 0 || bl < cx.measureText(text).width / k * 1.05) continue; const mx = (p[bi] + p[bi + 2]) / 2, mz = -(p[bi + 1] + p[bi + 3]) / 2;
      if (placed.some(q => (q.n === nm.n && Math.hypot(q.x - mx, q.z - mz) < 170) || Math.hypot(q.x - mx, q.z - mz) < 26)) continue; placed.push({ n: nm.n, x: mx, z: mz });
      let ang = Math.atan2(-(p[bi + 3] - p[bi + 1]), p[bi + 2] - p[bi]); if (ang > Math.PI / 2) ang -= Math.PI; if (ang < -Math.PI / 2) ang += Math.PI;
      cx.save(); cx.translate(X(mx), Y(mz)); cx.rotate(ang); cx.fillText(text, 0, k * 0.4); cx.restore(); }
    cx.restore();
    const tex = new THREE.CanvasTexture(cv); tex.encoding = THREE.sRGBEncoding; tex.anisotropy = renderer.capabilities.getMaxAnisotropy();
    const ground = new THREE.Mesh(new THREE.CircleGeometry(R, 96), new THREE.MeshStandardMaterial({ map: tex, roughness: 0.95, metalness: 0 })); ground.rotation.x = -Math.PI / 2; ground.receiveShadow = true; B.group.add(ground);
    const rim = new THREE.Mesh(new THREE.CylinderGeometry(R, R * 0.97, 26, 96, 1, true), new THREE.MeshStandardMaterial({ color: new THREE.Color(L.rim).convertSRGBToLinear(), roughness: 0.9 })); rim.position.y = -13; B.group.add(rim);
    const lip = new THREE.Mesh(new THREE.CylinderGeometry(R + 0.6, R + 0.6, 5, 96, 1, true), new THREE.MeshStandardMaterial({ color: new THREE.Color(L.lip).convertSRGBToLinear(), roughness: 0.9 })); lip.position.y = -2.4; B.group.add(lip);

    // trees in parks, seeded; never in water or on a street
    const spots = []; for (const g of data.green) { if (!['park', 'wood', 'grass', 'cemetery'].includes(g.k)) continue; const p = []; let minx = 1e9, maxx = -1e9, minz = 1e9, maxz = -1e9; for (let i = 0; i < g.p.length; i += 2) { const x = g.p[i], z = -g.p[i + 1]; p.push(x, z); minx = Math.min(minx, x); maxx = Math.max(maxx, x); minz = Math.min(minz, z); maxz = Math.max(maxz, z); }
      minx = Math.max(minx, -R); maxx = Math.min(maxx, R); minz = Math.max(minz, -R); maxz = Math.min(maxz, R); const tries = Math.min(260, Math.floor((maxx - minx) * (maxz - minz) / (g.k === 'wood' ? 150 : 330)));
      for (let t = 0; t < tries && spots.length < 420; t++) { const x = lerp(minx, maxx, rand()), z = lerp(minz, maxz, rand()); if (Math.hypot(x, z) > R - 8 || Math.hypot(x, z) < 26 || !pip(x, z, p) || inWater(x, z)) continue; let ok = true; for (const e of edges) if (segDist(x, z, e.a.x, e.a.z, e.b.x, e.b.z) < ROAD_W[e.c] / 2 + 3.5) { ok = false; break; } if (!ok || bldAt(x, z) || B.pads.some(q => Math.hypot(q.x - x, q.z - z) < 10)) continue; spots.push({ x, z, s: (0.75 + rand() * 0.7) * L.treeScale, c: rand() }); } }
    if (spots.length) { const trunks = new THREE.InstancedMesh(geo.cyl, mat('#8A6240'), spots.length), tops = new THREE.InstancedMesh(geo.ico, new THREE.MeshStandardMaterial({ roughness: 0.9, flatShading: true }), spots.length), M = new THREE.Matrix4(), Q = new THREE.Quaternion(), V = new THREE.Vector3(), Sc = new THREE.Vector3(), tc = new THREE.Color();
      spots.forEach((s, i) => { M.compose(V.set(s.x, 3 * s.s, s.z), Q.set(0, 0, 0, 1), Sc.set(0.9 * s.s, 6 * s.s, 0.9 * s.s)); trunks.setMatrixAt(i, M); Q.setFromEuler(new THREE.Euler(s.c * 3, s.c * 7, 0)); M.compose(V.set(s.x, 9.5 * s.s, s.z), Q, Sc.set(5.6 * s.s, 6.2 * s.s, 5.6 * s.s)); tops.setMatrixAt(i, M); tops.setColorAt(i, tc.set(L.trees[Math.floor(s.c * L.trees.length)]).convertSRGBToLinear()); });
      trunks.castShadow = tops.castShadow = true; B.group.add(trunks, tops); }

    // home
    const house = makeProc('house'); house.rotation.y = Math.atan2(hn.x, hn.z); B.group.add(house); B.house = house;
    const fence = new THREE.InstancedMesh(geo.box, mat('#FFFFFF'), 44), M2 = new THREE.Matrix4(), Q2 = new THREE.Quaternion(), gate = Math.atan2(hn.z, hn.x); let fi = 0;
    for (let i = 0; i < 52 && fi < 44; i++) { const a = i / 52 * Math.PI * 2; if (Math.abs(Math.atan2(Math.sin(a - gate), Math.cos(a - gate))) < 0.42) continue; Q2.setFromAxisAngle(new THREE.Vector3(0, 1, 0), -a); M2.compose(new THREE.Vector3(Math.cos(a) * 21, 1.6, Math.sin(a) * 21), Q2, new THREE.Vector3(0.5, 3.2, 1.7)); fence.setMatrixAt(fi++, M2); }
    fence.count = fi; fence.castShadow = true; B.group.add(fence);
    const saleSign = labelSprite('FOR SALE', { bg: '#C62828', size: 16 }); saleSign.position.set(0, 9, 0); house.userData.P.sale.add(saleSign);
    const homeTag = labelSprite('HOME: ' + data.label.split(',')[0].toUpperCase(), { bg: '#F2558A', size: 8.5 }); homeTag.position.set(0, 36, 0); B.group.add(homeTag); B.homeTag = homeTag;

    // entrances + landmarks
    const tag = (text, n, o) => { const l = Math.hypot(n.x, n.z) || 1, s = labelSprite(text, o); s.position.set(n.x / l * (R - 14), 13, n.z / l * (R - 14)); B.group.add(s); };
    for (const e of B.entrances) tag((e.kind === 'path' ? 'ON FOOT VIA ' : 'VIA ') + e.name.toUpperCase(), e.node, { bg: e.kind === 'path' ? '#FFFFFF' : '#F2558A', fg: e.kind === 'path' ? '#1F2A24' : '#fff', size: 7.5 });
    for (const e of B.boatEnt) tag('BY BOAT', e.node, { bg: '#2F7FC1', size: 7.5 });
    const seen = new Set(); let pins = 0; B.pins = new THREE.Group(); B.group.add(B.pins);
    const byRoute = data.pois.map(p => { let d = 1e9; for (const rt of B.entrances) for (let i = 0; i < rt.pts.length - 1; i++) d = Math.min(d, segDist(p.x, -p.y, rt.pts[i].x, rt.pts[i].z, rt.pts[i + 1].x, rt.pts[i + 1].z)); return { p, d }; }).sort((a, b) => a.d - b.d);
    for (const { p, d } of byRoute) { const rule = POI_RULES[p.t]; if (!rule || seen.has(rule[1]) || d > 60 || pins >= 3 || Math.hypot(p.x, p.y) < 45) continue; seen.add(rule[1]); pins++;
      const b = bldAt(p.x, -p.y), y = (b ? b.h : 0); const pin = new THREE.Group(); pin.position.set(p.x, y, -p.y);
      cyl(rule[2], 0.5, 11, 0, 5.5, 0, pin).castShadow = false; sph(rule[2], 3, 3, 3, 0, 12.5, 0, pin);
      const s = labelSprite(rule[0] + ': ' + rule[1], { bg: rule[2], size: 6.4 }); s.position.y = 19; pin.add(s); B.pins.add(pin); }
    return B;
  }
  const sharedGeo = new Set(Object.values(geo));
  function disposeBoard(B) { scene.remove(B.group); B.group.traverse(o => { if (o.geometry && !sharedGeo.has(o.geometry)) o.geometry.dispose(); const m = o.material; if (m && !Array.from(matCache.values()).includes(m)) { if (m.map) m.map.dispose(); m.dispose(); } }); }

  // ------------------------------------------------------------------ game
  const TOWERS = {
    rapid: { cost: 50, range: 50, rate: 0.34, dmg: 9, air: true, blurb: 'Fast shots, hits fliers' },
    slow: { cost: 70, range: 40, rate: 0, dmg: 3, air: false, blurb: 'Slows the street' },
    knockback: { cost: 90, range: 40, rate: 3.6, dmg: 6, air: true, blurb: 'Blows units back' },
    sniper: { cost: 110, range: 100, rate: 2.1, dmg: 70, air: true, blurb: 'Long range' },
  };
  const UNITS = {
    swarm: { hp: 26, speed: 17, hit: 3, bounty: 5 }, walker: { hp: 85, speed: 10.5, hit: 6, bounty: 12 },
    tank: { hp: 300, speed: 7, hit: 10, bounty: 28, armor: 0.5 }, boss: { hp: 1500, speed: 6, hit: 35, bounty: 140, boss: true },
    flyer: { hp: 42, speed: 21, hit: 5, bounty: 9, air: true }, boat: { hp: 260, speed: 11, hit: 0, bounty: 22, water: true },
  };
  const dyn = new THREE.Group(); scene.add(dyn);
  const hpGeo = new THREE.PlaneGeometry(1, 1), shotGeo = new THREE.SphereGeometry(1.5, 6, 5); sharedGeo.add(hpGeo); sharedGeo.add(shotGeo);
  const ringMat = new THREE.MeshBasicMaterial({ color: 0x8fd8f7, transparent: true, opacity: 0.5, side: THREE.DoubleSide, depthWrite: false });
  const rangeRing = new THREE.Mesh(new THREE.RingGeometry(0.97, 1, 64), new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.7, side: THREE.DoubleSide, depthWrite: false })); rangeRing.rotation.x = -Math.PI / 2; rangeRing.visible = false; scene.add(rangeRing);

  function clearDyn() {
    for (const e of G.enemies) { dyn.remove(e.mesh); scene.remove(e.bar); e.bar.material.dispose(); } for (const t of G.towers) { dyn.remove(t.mesh); if (t.ring) dyn.remove(t.ring); t.pad.tower = null; t.pad.ring.visible = true; } for (const s of G.shots) dyn.remove(s.mesh); for (const f of G.fx) dyn.remove(f.mesh);
    G.enemies = []; G.towers = []; G.shots = []; G.fx = []; G.queue = [];
  }
  function reset(board) {
    clearDyn(); G.menu = null; ringEl.hidden = true; G.cash = 300; G.hp = 100; G.wave = 0; G.over = false; G.t = 0; G.frozen = !coachDone;
    if (G.board && G.board !== board) G.board.group.visible = false; G.board = board; cam.R = board.R; board.group.visible = true; if (!board.group.parent) scene.add(board.group);
    board.house.userData.P.sale.visible = false; overEl.hidden = true; lastHud = '';
    coachPad = board.pads.filter(p => !p.tower).sort((a, b) => Math.hypot(a.x, a.z) - Math.hypot(b.x, b.z))[0] || null;
    G.next = planWave(1); G.gap = 4; lastNext = ''; refreshSel(); banner('Defend ' + board.label);
  }
  function build(pad, type, free) {
    const def = TOWERS[type]; if (pad.tower || (!free && G.cash < def.cost)) return false; if (!free) G.cash -= def.cost;
    const mesh = makeModel(type); mesh.position.set(pad.x, pad.y + 1.2, pad.z); dyn.add(mesh);
    const t = { type, def, pad, mesh, cd: 0.3 + Math.random() * 0.4, range: def.range * (pad.roof ? 1.2 : 1), kick: 0, level: 1, spent: def.cost, dmgK: 1, fresh: true }; pad.tower = t; G.towers.push(t);
    if (type === 'slow') { t.ring = new THREE.Mesh(new THREE.RingGeometry(0.86, 1, 48), ringMat); t.ring.rotation.x = -Math.PI / 2; t.ring.position.set(pad.x, pad.y + 1.4, pad.z); dyn.add(t.ring); }
    pad.ring.visible = false; if (!free) { puff(pad.x, pad.y + 6, pad.z, '#FFFFFF', 7); sfx('build'); } hud(); return true;
  }
  function spawn(type, rt, scaleHp, at) {
    const def = UNITS[type], mesh = makeModel(type); dyn.add(mesh);
    const bar = new THREE.Mesh(hpGeo, new THREE.MeshBasicMaterial({ color: 0x57d977, depthTest: false })); bar.renderOrder = 9; bar.visible = false; scene.add(bar);
    G.enemies.push({ type, def, rt, d: at || 0, hp: def.hp * scaleHp, max: def.hp * scaleHp, mesh, bar, lat: def.air || def.water ? 0 : (Math.random() - 0.5) * 7, slow: 0, ph: Math.random() * 6, kb: 0, hpK: scaleHp });
    if (type === 'swarm' && Math.random() < 0.3) sfx('honk');
  }
  // fliers ignore the map: a straight line from the rim to the house
  function airRoute() { const a = Math.random() * Math.PI * 2, R = G.board.R + 12; return mkRoute([{ x: Math.cos(a) * R, z: Math.sin(a) * R }, { x: 0, z: 0 }]); }
  function planWave(w) {
    const B = G.board, q = [], th = THEMES[G.theme], hpK = 1 + (w - 1) * 0.2, count = { swarm: 4 + w * 2, walker: w, tank: Math.max(0, w - 2), flyer: 1 + Math.floor(w / 2) }; let t = 0;
    const road = () => B.roadEnt[Math.floor(Math.random() * Math.min(B.roadEnt.length, 1 + Math.ceil(w / 2)))], path = B.pathEnt[w % B.pathEnt.length];
    for (let i = 0; i < count.swarm; i++) q.push({ at: t += 0.35 + Math.random() * 0.25, type: 'swarm', rt: path });
    for (let i = 0; i < count.walker; i++) q.push({ at: 1.5 + i * 1.6, type: 'walker', rt: road() });
    for (let i = 0; i < count.tank; i++) q.push({ at: 4 + i * 2.6, type: 'tank', rt: road() });
    for (let i = 0; i < count.flyer; i++) q.push({ at: 3 + i * 1.1, type: 'flyer', rt: airRoute() });
    const boat = B.boatEnt.length && w >= 2, boss = w % 4 === 0;
    if (boat) q.push({ at: 2, type: 'boat', rt: B.boatEnt[w % B.boatEnt.length] });
    if (boss) q.push({ at: 6, type: 'boss', rt: B.roadEnt[0] });
    q.sort((a, b) => a.at - b.at); for (const e of q) e.hpK = hpK;
    const parts = [th.names.swarm + ' \u00D7' + count.swarm + ' via ' + path.name]; if (count.walker) parts.push(th.names.walker + ' \u00D7' + count.walker); if (count.tank) parts.push(th.names.tank + ' \u00D7' + count.tank); parts.push(th.names.flyer + ' \u00D7' + count.flyer + ' by air'); if (boat) parts.push(th.names.boat + ' by canal'); if (boss) parts.push(th.names.boss);
    return { w, q, text: parts.join(', ') };
  }
  function startWave(early) { const n = G.next; if (!n || G.over) return; if (early) G.cash += Math.round(Math.max(0, G.gap) * 2); G.wave = n.w; G.queue = n.q; G.waveT = 0; G.cash += 20 + n.w * 4; G.next = null; for (const t of G.towers) t.fresh = false; banner('Wave ' + n.w + ': ' + n.text); lastHud = ''; hud(); if (G.menu) { paintRing(); refreshSel(); } }
  const FX = { swarm: '#FFFFFF', tank: '#FFD54A', flyer: '#FFFFFF', boat: '#8FD8F7' };
  function hurt(e, dmg, src) { if (e.dead) return; if (e.def.armor && src === 'rapid') dmg *= e.def.armor; e.hp -= dmg; if (e.hp <= 0) { e.dead = true; G.cash += e.def.bounty; puff(e.mesh.position.x, e.mesh.position.y + 7, e.mesh.position.z, FX[e.type] || '#F2558A', e.def.boss ? 22 : 7); sfx('pop'); hud(); } }
  function puff(x, y, z, color, n) { for (let i = 0; i < n; i++) { const m = new THREE.Mesh(geo.ico, new THREE.MeshBasicMaterial({ color: new THREE.Color(color), transparent: true })); m.scale.setScalar(1 + Math.random() * 1.4); m.position.set(x, y, z); dyn.add(m); G.fx.push({ mesh: m, vx: (Math.random() - 0.5) * 40, vy: 18 + Math.random() * 26, vz: (Math.random() - 0.5) * 40, life: 0.7, max: 0.7 }); } }
  const v3 = new THREE.Vector3(), v3b = new THREE.Vector3();
  function step(dt) {
    const B = G.board, th = THEMES[G.theme]; G.t += dt;
    if (!G.over && !G.frozen) {
      if (!G.queue.length && !G.enemies.length) { if (!G.next) { G.next = planWave(G.wave + 1); G.gap = 10; } G.gap -= dt; if (G.gap <= 0) startWave(false); }
      else { G.waveT += dt; while (G.queue.length && G.queue[0].at <= G.waveT) { const s = G.queue.shift(); spawn(s.type, s.rt, s.hpK); } }
    }
    for (const e of G.enemies) {
      if (e.dead) continue; const sp = e.def.speed * (e.slow > 0 ? 0.45 : 1); e.slow -= dt;
      if (e.kb > 0) { const kk = Math.min(e.kb, 95 * dt); e.d = Math.max(0, e.d - kk); e.kb -= kk; } else e.d += sp * dt;
      const p = sample(e.rt, e.d), q = sample(e.rt, e.d + 3), dx = q.x - p.x, dz = q.z - p.z, Ln = Math.hypot(dx, dz) || 1, rem = e.rt.len - e.d, fade = clamp(rem / 30, 0, 1);
      const y = e.def.air ? 8 + 26 * clamp(rem / 45, 0, 1) + Math.sin(G.t * 3 + e.ph) * 1.5 : e.def.water ? 0.4 + Math.sin(G.t * 2 + e.ph) * 0.3 : (e.kb > 0 ? 6 : 0);
      e.mesh.position.set(p.x - dz / Ln * e.lat * fade, y, p.z + dx / Ln * e.lat * fade); if (rem > 1) e.mesh.rotation.y = Math.atan2(dx, dz) + (e.kb > 0 && !e.def.air ? G.t * 14 : 0);
      animate(e.mesh, G.t * (e.slow > 0 ? 0.5 : 1) + e.ph, e.type);
      if (e.hp < e.max) { e.bar.visible = true; const w = e.def.boss ? 22 : 11; e.bar.scale.set(w * clamp(e.hp / e.max, 0, 1), 1.5, 1); e.bar.position.set(e.mesh.position.x, y + (e.def.boss ? 34 : 21), e.mesh.position.z); e.bar.quaternion.copy(camera.quaternion); }
      if (e.d >= e.rt.len - 0.5 && !G.over) {
        e.dead = true;
        if (e.def.water) { puff(p.x, 6, p.z, '#8FD8F7', 8); for (let i = 0; i < 3; i++) spawn('walker', e.rt.walk, e.hpK, Math.max(0, e.rt.walk.len - 150 - i * 9)); banner(th.names.boat + ' has docked. Passengers are on foot.'); }
        else { G.hp = Math.max(0, G.hp - e.def.hit); puff(p.x, 8, p.z, '#C62828', 6); sfx('hit'); say(B.house, th.quips.home, 47, 1); hud(); if (G.hp <= 0) gameOver(); }
      }
      if (Math.random() < dt * 0.05) say(e.mesh, th.quips[e.type], (e.def.boss ? 36 : 22) + y);
    }
    G.enemies = G.enemies.filter(e => { if (e.dead) { dyn.remove(e.mesh); scene.remove(e.bar); e.bar.material.dispose(); return false; } return true; });
    for (const t of G.towers) {
      const P = t.mesh.userData.P, tp = t.mesh.position, glb = t.mesh.userData.glb; t.cd -= dt; t.kick = Math.max(0, t.kick - dt * 4);
      let target = null, best = 1e9; const inRange = [];
      for (const e of G.enemies) { if (e.def.air && !t.def.air) continue; const d = Math.hypot(e.mesh.position.x - tp.x, e.mesh.position.z - tp.z); if (d <= t.range) { inRange.push(e); const rem = e.rt.len - e.d; if (rem < best) { best = rem; target = e; } } }
      if (t.type === 'slow') { if (P && P.arm) P.arm.rotation.y += dt * (inRange.length ? 9 : 2.5); else t.mesh.children[0].rotation.y += dt * (inRange.length ? 1.6 : 0.4); const ph = (G.t * 0.8) % 1; t.ring.scale.setScalar(t.range * (0.25 + ph * 0.75)); for (const e of inRange) { e.slow = 0.25; hurt(e, t.def.dmg * t.dmgK * dt, 'slow'); } continue; }
      if (target) { const a = Math.atan2(target.mesh.position.x - tp.x, target.mesh.position.z - tp.z); let da = a - t.mesh.rotation.y; da = Math.atan2(Math.sin(da), Math.cos(da)); t.mesh.rotation.y += da * Math.min(1, dt * 12); }
      if (glb) { const s = 1 + t.kick * 0.14; t.mesh.children[0].scale.setScalar((GLB_SCALE[t.type] || 7) * s); }
      else if (t.type === 'rapid') { P.neck.rotation.x = t.kick * 0.9; P.body.position.y = 1.3 + Math.sin(G.t * 2 + tp.x) * 0.04; }
      else if (t.type === 'sniper') P.body.rotation.x = -t.kick * 0.35;
      else if (t.type === 'knockback') P.blower.rotation.x = 1.2 + Math.sin(G.t * 30) * 0.03 * (target ? 1 : 0);
      if (!target || t.cd > 0) continue; t.cd = t.def.rate; t.kick = 1;
      if (t.type === 'rapid') { const m = new THREE.Mesh(shotGeo, mat(C.pink, { emissive: new THREE.Color(C.pink), emissiveIntensity: 0.6 })); m.position.set(tp.x, tp.y + 17, tp.z); dyn.add(m); G.shots.push({ mesh: m, target, dmg: t.def.dmg * t.dmgK, speed: 210 }); sfx('pew'); }
      else if (t.type === 'sniper') { v3.set(tp.x, tp.y + 6, tp.z); v3b.copy(target.mesh.position); v3b.y += 6; const g = new THREE.BufferGeometry().setFromPoints([v3.clone(), v3b.clone()]); const l = new THREE.Line(g, new THREE.LineBasicMaterial({ color: 0xfff2a8, transparent: true })); dyn.add(l); G.fx.push({ mesh: l, vx: 0, vy: 0, vz: 0, life: 0.14, max: 0.14, own: true }); hurt(target, t.def.dmg * t.dmgK, 'sniper'); puff(v3b.x, v3b.y, v3b.z, '#FFF2A8', 3); sfx('thunk'); }
      else if (t.type === 'knockback') { for (const e of inRange) { if (!e.def.water) e.kb = e.def.boss ? 12 : 34; hurt(e, t.def.dmg * t.dmgK, 'knockback'); } for (let i = 0; i < 6; i++) { const m = new THREE.Mesh(geo.ico, new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true })); m.scale.setScalar(2 + i * 0.5); m.position.set(tp.x, tp.y + 6, tp.z); const a = t.mesh.rotation.y + (Math.random() - 0.5) * 0.7; dyn.add(m); G.fx.push({ mesh: m, vx: Math.sin(a) * (60 + i * 14), vy: 3, vz: Math.cos(a) * (60 + i * 14), life: 0.45, max: 0.45, grav: 0 }); } sfx('whoosh'); }
    }
    for (const s of G.shots) { const e = s.target; if (e.dead) { s.dead = true; continue; } v3.copy(e.mesh.position); v3.y += 6; v3.sub(s.mesh.position); const d = v3.length(), mv = s.speed * dt; if (d <= mv + 2) { hurt(e, s.dmg, 'rapid'); s.dead = true; } else s.mesh.position.addScaledVector(v3, mv / d); }
    G.shots = G.shots.filter(s => { if (s.dead) dyn.remove(s.mesh); return !s.dead; });
    for (const f of G.fx) { f.life -= dt; f.mesh.position.x += f.vx * dt; f.mesh.position.y += f.vy * dt; f.mesh.position.z += f.vz * dt; if (f.grav !== 0) f.vy -= 70 * dt; f.mesh.material.opacity = clamp(f.life / f.max, 0, 1); }
    G.fx = G.fx.filter(f => { if (f.life <= 0) { dyn.remove(f.mesh); f.mesh.material.dispose(); if (f.own) f.mesh.geometry.dispose(); return false; } return true; });
  }
  function animate(m, t, type) {
    const P = m.userData.P, inner = m.children[0];
    if (m.userData.glb) { if (type === 'flyer') { inner.rotation.z = Math.sin(t * 4) * 0.25; } else if (type === 'boat') { inner.rotation.z = Math.sin(t * 2) * 0.05; } else if (type === 'tank') { inner.rotation.z = Math.sin(t * 6) * 0.04; } else { inner.rotation.z = Math.sin(t * 11) * 0.12; inner.position.y = Math.abs(Math.sin(t * 11)) * 1.6; } return; }
    if (!P) return; const kind = m.userData.kind;
    if (kind === 'goose') { inner.rotation.z = Math.sin(t * 13) * 0.16; P.neck.rotation.x = 0.25 + Math.sin(t * 13) * 0.14; P.wingL.rotation.z = -0.25 - Math.abs(Math.sin(t * 9)) * 0.7; P.wingR.rotation.z = 0.25 + Math.abs(Math.sin(t * 9)) * 0.7; P.footL.position.z = 0.08 + Math.sin(t * 13) * 0.16; P.footR.position.z = 0.08 - Math.sin(t * 13) * 0.16; }
    else if (kind === 'roomba') { P.body.rotation.y = Math.sin(t * 3) * 0.5; P.knife.rotation.z = Math.sin(t * 17) * 0.1; }
    else if (kind === 'seagull') { P.wingL.rotation.z = Math.sin(t * 10) * 0.6; P.wingR.rotation.z = -Math.sin(t * 10) * 0.6; }
    else if (kind === 'boat') { inner.rotation.z = Math.sin(t * 2) * 0.05; P.flag.rotation.y = Math.sin(t * 5) * 0.5; }
    else if (P.legL) { const s = Math.sin(t * (kind === 'inspector' ? 6 : 9)); P.legL.rotation.x = s * 0.7; P.legR.rotation.x = -s * 0.7; if (kind === 'salesman') P.armR.rotation.x = -s * 0.5; P.head.rotation.z = s * 0.05; inner.position.y = Math.abs(s) * 0.5; }
  }
  function gameOver() { G.over = true; G.menu = null; ringEl.hidden = true; refreshSel(); G.board.house.userData.P.sale.visible = true; overEl.hidden = false; overEl.querySelector('strong').textContent = THEMES[G.theme].hp + ': 0%. ' + G.board.label + ' ' + THEMES[G.theme].lose + '.'; sfx('lose'); }

  // ------------------------------------------------------------------ UI
  const ui = document.createElement('div'); ui.className = 'poc-ui';
  ui.innerHTML = '<div class="poc-top"><div class="poc-hud"><div class="poc-stat"><span id="poc-hpl">Curb appeal</span><b id="poc-hp">100%</b><i class="poc-bar"><i id="poc-hpbar"></i></i></div><div class="poc-stat"><span id="poc-cashl">Petty cash</span><b id="poc-cash">$0</b></div><div class="poc-stat"><span>Wave</span><b id="poc-wave">1</b></div></div>'
    + '<div class="poc-ctl"><div class="poc-seg poc-picks"><label>Address<select id="poc-board"></select></label><label>Look<select id="poc-look"></select></label><label>Cast<select id="poc-theme"></select></label></div>'
    + '<div class="poc-seg"><button type="button" id="poc-speed">1&times;</button><button type="button" id="poc-pause">Pause</button><button type="button" id="poc-snd" aria-pressed="false">Sound off</button><button type="button" id="poc-max" aria-pressed="false">Full screen</button></div></div></div>'
    + '<div class="poc-nav" role="group" aria-label="Map view"><button type="button" id="poc-zin" aria-label="Zoom in">+</button><button type="button" id="poc-zout" aria-label="Zoom out">&minus;</button><button type="button" id="poc-rl" aria-label="Turn left">&#8634;</button><button type="button" id="poc-rr" aria-label="Turn right">&#8635;</button><button type="button" id="poc-home" aria-label="Recentre on home">&#8962;</button></div>'
    + '<div class="poc-banner" id="poc-banner" aria-live="polite"></div><div class="poc-next" id="poc-next" hidden><span id="poc-nexttext"></span><button type="button" id="poc-nextgo"></button></div><div class="poc-bubbles" id="poc-bubbles"></div><div class="poc-ring" id="poc-ring" role="group" aria-label="Build menu" hidden></div>'
    + '<button type="button" class="poc-start" id="poc-start"><b>Tap to play</b><small>Opens full screen. Tap a + to build. Drag to move, pinch to zoom.</small></button>'
    + '<div class="poc-over" id="poc-over" hidden><strong></strong><button type="button" id="poc-again">Rebuild and retry</button></div>'
    + '<div class="poc-bottom"><p class="poc-status" id="poc-status" role="status"></p><p class="poc-attr">Map data &copy; OpenStreetMap contributors &middot; OpenFreeMap &copy; OpenMapTiles</p></div>';
  stage.appendChild(ui);
  const $ = id => document.getElementById(id), overEl = $('poc-over'), bannerEl = $('poc-banner'), bubblesEl = $('poc-bubbles');
  let lastHud = '';
  function hud() { const s = G.hp + '|' + Math.floor(G.cash) + '|' + G.wave + '|' + G.theme; if (s === lastHud) return; lastHud = s; $('poc-hp').textContent = Math.round(G.hp) + '%'; $('poc-hpbar').style.width = G.hp + '%'; $('poc-cash').textContent = '$' + Math.floor(G.cash); $('poc-wave').textContent = Math.max(1, G.wave);
    $('poc-hpl').textContent = THEMES[G.theme].hp; $('poc-cashl').textContent = THEMES[G.theme].cash; paintRing(); }

  // ---- building: one path. Tap a +, a menu opens at the spot, tap a defender to see its range, tap it again to build. Tap away cancels.
  let coachDone = false, coachPad = null, hoverPad = null, statusFlash = 0, lastNext = '';
  const statusEl = $('poc-status'), ringEl = $('poc-ring'), nextEl = $('poc-next');
  const upCost = t => Math.round(t.def.cost * 0.7 * t.level), sellValue = t => (t.fresh ? t.spent : Math.round(t.spent * 0.7)); // full refund until the next wave starts
  const iconFor = t => { const th = THEMES[G.theme]; return th.pack ? 'sprites/' + th.pack + '/' + th.files[t] + '.png' : icons[FALLBACK[t]]; };
  const menuCost = key => (G.menu.pad ? TOWERS[key].cost : key === 'up' ? upCost(G.menu.tower) : 0);
  function openMenu(m) {
    G.menu = m; ringEl.textContent = ''; ringEl.hidden = false;
    const add = (key, glyph, label, img) => { const b = document.createElement('button'); b.type = 'button'; b.dataset.k = key;
      if (img) { const im = document.createElement('img'); im.alt = ''; im.draggable = false; im.src = img; im.onerror = () => { const f = icons[FALLBACK[key]]; if (f && im.src !== f) im.src = f; }; b.appendChild(im); } else { const g = document.createElement('i'); g.textContent = glyph; b.appendChild(g); }
      const sm = document.createElement('small'); sm.textContent = label; b.appendChild(sm); b.addEventListener('click', () => menuTap(key)); ringEl.appendChild(b); };
    if (m.pad) for (const t of Object.keys(TOWERS)) add(t, '', '$' + TOWERS[t].cost, iconFor(t));
    else { if (m.tower.level < 3) add('up', '\u25B2', '$' + upCost(m.tower)); add('sell', '$', '+$' + sellValue(m.tower)); }
    reveal(m.pad || m.tower.pad); paintRing(); placeRing(); refreshSel();
  }
  function closeMenu() { if (!G.menu) return; G.menu = null; ringEl.hidden = true; refreshSel(); }
  function paintRing() { const m = G.menu; if (!m) return; const th = THEMES[G.theme]; for (const b of ringEl.children) { const k = b.dataset.k; b.classList.toggle('is-poor', G.cash < menuCost(k)); b.classList.toggle('is-armed', m.armed === k); b.setAttribute('aria-label', (m.pad ? th.names[k] : k === 'up' ? 'Upgrade' : 'Sell') + (m.armed === k ? ', tap again to confirm' : '')); if (k === 'sell') b.lastChild.textContent = '+$' + sellValue(m.tower); } }
  function placeRing() { const m = G.menu; if (!m) return; const p = m.pad || m.tower.pad, r = canvasWrap.getBoundingClientRect(), a = scr(p.x, p.y + 6, p.z, r), x = a[0] - r.left, y = a[1] - r.top, w = ringEl.offsetWidth, h = ringEl.offsetHeight, top = ui.firstChild.offsetHeight + 20, above = y - h - 38 > top; ringEl.style.transform = 'translate(' + clamp(x - w / 2, 8, Math.max(8, r.width - w - 8)).toFixed(1) + 'px,' + (above ? y - h - 38 : y + 38).toFixed(1) + 'px)'; }
  function menuTap(key) {
    const m = G.menu, th = THEMES[G.theme]; if (!m || G.over) return;
    if (G.cash < menuCost(key)) { m.armed = null; paintRing(); refreshSel('Not enough ' + th.cash.toLowerCase() + '. That costs $' + menuCost(key) + '.'); return; }
    if (m.armed !== key) { m.armed = key; sfx('pew'); paintRing(); refreshSel(); return; } // first tap previews, second tap confirms
    G.menu = null; ringEl.hidden = true;
    if (m.pad) { build(m.pad, key); coachDone = true; if (G.frozen) { G.frozen = false; G.gap = 5; } refreshSel(); }
    else if (key === 'up') { upgrade(m.tower); if (m.tower.level < 3) openMenu({ tower: m.tower }); else refreshSel(); }
    else { sell(m.tower); refreshSel(); }
  }
  function refreshSel(flash) {
    const th = THEMES[G.theme], m = G.menu; let ring = null;
    if (m && m.pad) { if (m.armed) { ring = [m.pad, TOWERS[m.armed].range * (m.pad.roof ? 1.2 : 1)]; statusEl.textContent = th.names[m.armed] + ': ' + TOWERS[m.armed].blurb.toLowerCase() + '. Tap again to build.'; } else statusEl.textContent = 'Pick a defender.'; }
    else if (m) { const t = m.tower; ring = [t.pad, t.range]; statusEl.textContent = m.armed === 'up' ? 'Tap again to upgrade.' : m.armed === 'sell' ? 'Tap again to sell for $' + sellValue(t) + '.' : th.names[t.type] + ', level ' + t.level + '.'; }
    else statusEl.textContent = G.over ? 'Game over.' : !coachDone ? 'Tap a + to build.' : 'Tap a + to build. Tap a defender to upgrade.';
    if (flash) { statusEl.textContent = flash; statusEl.classList.add('is-warn'); statusFlash = 2.4; } else { statusEl.classList.remove('is-warn'); statusFlash = 0; }
    if (ring) { rangeRing.visible = true; rangeRing.scale.setScalar(ring[1]); rangeRing.position.set(ring[0].x, ring[0].y + 1.5, ring[0].z); } else rangeRing.visible = false;
    lastHud = ''; hud();
  }
  function scr(x, y, z, r) { v3.set(x, y, z).project(camera); return [(v3.x + 1) / 2 * r.width + r.left, (1 - v3.y) / 2 * r.height + r.top, v3.z]; }
  // bring a selected spot into the clear part of the screen (not under the menus)
  function reveal(p) { const r = renderer.domElement.getBoundingClientRect(), a = scr(p.x, p.y + 6, p.z, r), x = (a[0] - r.left) / r.width, y = (a[1] - r.top) / r.height; if (x < 0.14 || x > 0.86 || y < 0.36 || y > 0.74) { cam.gx = p.x; cam.gz = p.z; cam.auto = false; } }
  function tapPad(p) { if (G.over) return; if (G.menu && G.menu.pad === p) { closeMenu(); return; } sfx('pew'); openMenu({ pad: p }); }
  function tapTower(t) { if (G.over) return; if (G.menu && G.menu.tower === t) { closeMenu(); return; } openMenu({ tower: t }); }
  function upgrade(t) { const c = upCost(t); G.cash -= c; t.spent += c; t.level++; t.dmgK = 1 + 0.5 * (t.level - 1); t.range *= 1.08; t.mesh.scale.setScalar(1 + 0.13 * (t.level - 1)); puff(t.pad.x, t.pad.y + 10, t.pad.z, '#FFE08A', 8); sfx('build'); }
  function sell(t) { G.cash += sellValue(t); dyn.remove(t.mesh); if (t.ring) dyn.remove(t.ring); t.pad.tower = null; t.pad.ring.visible = true; G.towers.splice(G.towers.indexOf(t), 1); sfx('pop'); }
  // pads near a screen point, nearest first
  function padsNear(cx, cy, slop) { if (!G.board) return []; const r = renderer.domElement.getBoundingClientRect(), out = []; for (const p of G.board.pads) { if (p.tower) continue; const a = scr(p.x, p.y + 6, p.z, r); if (a[2] > 1) continue; const d = Math.hypot(a[0] - cx, a[1] - cy); if (d < slop) out.push({ p, d, x: a[0], y: a[1] }); } return out.sort((a, b) => a.d - b.d); }
  const padNear = (cx, cy, slop) => { const c = padsNear(cx, cy, slop); return c.length ? c[0].p : null; };
  function towerNear(cx, cy, slop) { const r = renderer.domElement.getBoundingClientRect(); let best = null, bd = slop; for (const t of G.towers) { const a = scr(t.pad.x, t.pad.y + 8, t.pad.z, r), d = Math.hypot(a[0] - cx, a[1] - cy); if (d < bd) { bd = d; best = t; } } return best; }
  // what is coming next, and a way to call it early
  function paintNext() { const show = !!G.next && !G.frozen && !G.over; if (nextEl.hidden === show) nextEl.hidden = !show; if (!show) return; const sec = Math.max(0, Math.ceil(G.gap)), key = G.next.w + '|' + sec + '|' + G.theme; if (key === lastNext) return; lastNext = key; $('poc-nexttext').textContent = 'Wave ' + G.next.w + ' in ' + sec + 's: ' + G.next.text; $('poc-nextgo').textContent = 'Start now +$' + Math.round(Math.max(0, G.gap) * 2); }
  $('poc-nextgo').addEventListener('click', () => startWave(true));
  let bannerT = 0; function banner(text) { bannerEl.textContent = text.charAt(0).toUpperCase() + text.slice(1); bannerEl.classList.add('is-on'); bannerT = 4.5; }
  const bubbles = []; function say(obj, lines, h, force) { if (!lines || bubbles.length >= (force ? 4 : 3)) return; if (bubbles.some(b => b.obj === obj)) return; const el = document.createElement('span'); el.textContent = lines[Math.floor(Math.random() * lines.length)]; bubblesEl.appendChild(el); bubbles.push({ obj, el, h, life: 2.2 }); }
  function updateBubbles(dt) { const w = canvasWrap.clientWidth, h = canvasWrap.clientHeight; for (const b of bubbles) { b.life -= dt; v3.copy(b.obj.position); if (b.obj.parent && b.obj.parent !== dyn) b.obj.parent.localToWorld(v3); v3.y += b.h; v3.project(camera); b.el.style.transform = 'translate(-50%,-100%) translate(' + ((v3.x + 1) / 2 * w).toFixed(1) + 'px,' + ((1 - v3.y) / 2 * h).toFixed(1) + 'px)'; b.el.style.opacity = clamp(b.life * 2, 0, 1); } for (let i = bubbles.length - 1; i >= 0; i--) if (bubbles[i].life <= 0 || (bubbles[i].obj.parent === null)) { bubbles[i].el.remove(); bubbles.splice(i, 1); } }

  // icons: procedural models are rendered to sprites here; Blender packs ship their own rendered sprites
  function renderIcons() {
    const names = ['flamingo', 'sprinkler', 'leafdad', 'gnome'], out = {};
    let r2; try { r2 = new THREE.WebGLRenderer({ antialias: true, alpha: true }); } catch (e) { return out; }
    r2.setSize(192, 192, false); r2.outputEncoding = THREE.sRGBEncoding; const s2 = new THREE.Scene(); s2.add(new THREE.HemisphereLight(0xffffff, 0xb8c9a4, 0.95)); const d2 = new THREE.DirectionalLight(0xffffff, 0.8); d2.position.set(-2, 4, 3); s2.add(d2);
    const c2 = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.1, 200);
    for (const n of names) { const m = makeProc(n); m.rotation.y = 0.6; s2.add(m); const bb = new THREE.Box3().setFromObject(m), size = bb.getSize(new THREE.Vector3()), ctr = bb.getCenter(new THREE.Vector3()), half = Math.max(size.x, size.y, size.z) * 0.62; c2.left = -half; c2.right = half; c2.top = half; c2.bottom = -half; c2.updateProjectionMatrix(); c2.position.set(ctr.x + 30, ctr.y + 22, ctr.z + 60); c2.lookAt(ctr); r2.render(s2, c2); out[n] = r2.domElement.toDataURL('image/png'); s2.remove(m); }
    r2.dispose(); if (r2.forceContextLoss) r2.forceContextLoss(); return out;
  }
  const icons = renderIcons();

  // sound: tiny synth, off until asked
  let actx = null, sndOn = false; const lastS = {};
  function sfx(kind) { if (!sndOn || !actx) return; const now = actx.currentTime; if (lastS[kind] && now - lastS[kind] < 0.07) return; lastS[kind] = now; const o = actx.createOscillator(), g = actx.createGain(); o.connect(g); g.connect(actx.destination);
    const P = { honk: ['sawtooth', 330, 250, 0.16, 0.05], pew: ['square', 900, 500, 0.05, 0.015], thunk: ['triangle', 160, 60, 0.14, 0.07], pop: ['sine', 500, 900, 0.07, 0.04], hit: ['sawtooth', 120, 70, 0.25, 0.06], build: ['sine', 440, 880, 0.12, 0.05], whoosh: ['sawtooth', 200, 90, 0.3, 0.03], lose: ['triangle', 300, 80, 0.9, 0.07] }[kind]; if (!P) return;
    o.type = P[0]; o.frequency.setValueAtTime(P[1], now); o.frequency.exponentialRampToValueAtTime(P[2], now + P[3]); g.gain.setValueAtTime(P[4], now); g.gain.exponentialRampToValueAtTime(0.0001, now + P[3]); o.start(now); o.stop(now + P[3] + 0.02); }
  $('poc-snd').addEventListener('click', e => { sndOn = !sndOn; if (sndOn && !actx) { try { actx = new (window.AudioContext || window.webkitAudioContext)(); } catch (err) { sndOn = false; } } if (actx && sndOn) actx.resume(); e.currentTarget.textContent = sndOn ? 'Sound on' : 'Sound off'; e.currentTarget.setAttribute('aria-pressed', sndOn); if (sndOn) sfx('honk'); });
  let paused = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  $('poc-pause').textContent = paused ? 'Play' : 'Pause';
  $('poc-pause').addEventListener('click', e => { paused = !paused; e.currentTarget.textContent = paused ? 'Play' : 'Pause'; });
  $('poc-speed').addEventListener('click', e => { G.speed = G.speed === 1 ? 2 : G.speed === 2 ? 3 : 1; e.currentTarget.innerHTML = G.speed + '&times;'; });
  $('poc-again').addEventListener('click', () => reset(G.board));

  // ---- map view: drag moves the map, pinch or wheel zooms toward the pointer, twist or right-drag turns it
  const el = renderer.domElement; el.style.touchAction = 'pan-y';
  const ray = new THREE.Raycaster(), ndc = new THREE.Vector2(), ptrs = new Map(); let drag = null, pinch = null, active = false;
  const isMax = () => stage.classList.contains('is-max');
  function clampTarget() { const m = cam.R * 0.95, l = Math.hypot(cam.gx, cam.gz); if (l > m) { cam.gx *= m / l; cam.gz *= m / l; } }
  function pan(dx, dy) { const s = cam.dist * 0.536 / (el.clientHeight || 400), ca = Math.cos(cam.az), sa = Math.sin(cam.az), f = 1 / Math.max(0.35, Math.cos(cam.pol)); cam.gx -= (dx * ca + dy * f * sa) * s; cam.gz -= (-dx * sa + dy * f * ca) * s; clampTarget(); cam.tx = cam.gx; cam.tz = cam.gz; cam.auto = false; }
  function groundAt(cx, cy) { const r = el.getBoundingClientRect(); ndc.set((cx - r.left) / r.width * 2 - 1, -((cy - r.top) / r.height) * 2 + 1); ray.setFromCamera(ndc, camera); const o = ray.ray.origin, d = ray.ray.direction; if (d.y > -1e-3) return null; const t = -o.y / d.y; return { x: o.x + d.x * t, z: o.z + d.z * t }; }
  function zoomAt(cx, cy, f) { const z0 = cam.zoom, z1 = clamp(z0 * f, 0.16, 1.35), k = z1 / z0; if (k === 1) return; const P = groundAt(cx, cy); cam.zoom = z1; if (P && Math.hypot(P.x, P.z) < cam.R * 1.2) { cam.gx = P.x + (cam.gx - P.x) * k; cam.gz = P.z + (cam.gz - P.z) * k; clampTarget(); } cam.auto = false; }
  const centre = () => { const r = el.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height * 0.45]; };
  // "full screen" is a fixed overlay inside the page, so it also works on phones and in embedded views
  function setMax(on) { stage.classList.toggle('is-max', on); document.documentElement.style.overflow = on ? 'hidden' : ''; const b = $('poc-max'); b.textContent = on ? 'Exit' : 'Full screen'; b.setAttribute('aria-pressed', on); el.style.touchAction = on ? 'none' : 'pan-y'; if (on) cam.auto = false; resize(); }
  $('poc-max').addEventListener('click', () => setMax(!isMax())); $('poc-start').addEventListener('click', () => setMax(true));
  document.addEventListener('keydown', ev => { if (ev.key === 'Escape' && isMax()) setMax(false); });
  $('poc-zin').addEventListener('click', () => zoomAt(...centre(), 0.72)); $('poc-zout').addEventListener('click', () => zoomAt(...centre(), 1.39));
  $('poc-rl').addEventListener('click', () => { cam.spin += 0.5; cam.auto = false; }); $('poc-rr').addEventListener('click', () => { cam.spin -= 0.5; cam.auto = false; });
  $('poc-home').addEventListener('click', () => { cam.gx = cam.gz = 0; cam.zoom = 1; cam.pol = LOOKS[G.look].pol; cam.auto = false; });
  el.addEventListener('pointerdown', ev => {
    // on a phone the embedded board is a preview: the page keeps its scroll, and a tap opens the full-screen game
    if (ev.pointerType === 'touch' && !isMax()) { ptrs.set(ev.pointerId, { x: ev.clientX, y: ev.clientY, tapOnly: true }); return; }
    active = true; ptrs.set(ev.pointerId, { x: ev.clientX, y: ev.clientY }); try { el.setPointerCapture(ev.pointerId); } catch (e) { /* not capturable */ }
    if (ptrs.size === 1) drag = { x: ev.clientX, y: ev.clientY, lx: ev.clientX, ly: ev.clientY, moved: false, turn: ev.button === 2 || ev.shiftKey || ev.altKey };
    else if (ptrs.size === 2) { const [a, b] = [...ptrs.values()]; pinch = { d: Math.hypot(a.x - b.x, a.y - b.y) || 1, ang: Math.atan2(b.y - a.y, b.x - a.x), mx: (a.x + b.x) / 2, my: (a.y + b.y) / 2 }; if (drag) drag.moved = true; }
  });
  el.addEventListener('pointermove', ev => {
    const P = ptrs.get(ev.pointerId); if (P && P.tapOnly) return; if (P) { P.x = ev.clientX; P.y = ev.clientY; }
    if (pinch && ptrs.size >= 2) { const [a, b] = [...ptrs.values()], d = Math.hypot(a.x - b.x, a.y - b.y) || 1, ang = Math.atan2(b.y - a.y, b.x - a.x), mx = (a.x + b.x) / 2, my = (a.y + b.y) / 2; let da = ang - pinch.ang; da = Math.atan2(Math.sin(da), Math.cos(da));
      zoomAt(mx, my, pinch.d / d); if (Math.abs(da) < 0.5) cam.az += da; pan(mx - pinch.mx, my - pinch.my); pinch.d = d; pinch.ang = ang; pinch.mx = mx; pinch.my = my; return; }
    if (drag && P) { const dx = ev.clientX - drag.lx, dy = ev.clientY - drag.ly; if (!drag.moved && Math.hypot(ev.clientX - drag.x, ev.clientY - drag.y) > (ev.pointerType === 'touch' ? 10 : 6)) { drag.moved = true; cam.auto = false; el.style.cursor = 'grabbing'; }
      if (drag.moved) { if (drag.turn) { cam.az -= dx * 0.006; cam.pol = clamp(cam.pol - dy * 0.004, 0.25, 1.25); } else pan(dx, dy); } drag.lx = ev.clientX; drag.ly = ev.clientY; return; }
    if (!G.board || ev.pointerType === 'touch') return; const p = padNear(ev.clientX, ev.clientY, 28), t = p ? null : towerNear(ev.clientX, ev.clientY, 26); hoverPad = p; el.style.cursor = p || t ? 'pointer' : 'grab';
  });
  const end = ev => { const P = ptrs.get(ev.pointerId); ptrs.delete(ev.pointerId); if (ptrs.size < 2) pinch = null; el.style.cursor = 'grab';
    if (P && P.tapOnly) { if (Math.hypot(ev.clientX - P.x, ev.clientY - P.y) < 12) setMax(true); return; }
    if (P && drag && !drag.moved && ptrs.size === 0 && G.board) { const touch = ev.pointerType === 'touch', c = padsNear(ev.clientX, ev.clientY, touch ? 38 : 28), t = c.length ? null : towerNear(ev.clientX, ev.clientY, touch ? 34 : 26);
      if (c.length > 1 && Math.hypot(c[0].x - c[1].x, c[0].y - c[1].y) < 44) { closeMenu(); zoomAt(ev.clientX, ev.clientY, 0.55); refreshSel('Zoomed in. Tap the + you want.'); } // two spots under one finger: zoom rather than guess
      else if (c.length) tapPad(c[0].p); else if (t) tapTower(t); else closeMenu(); }
    if (ptrs.size === 0) drag = null; else if (ptrs.size === 1) { const [a] = [...ptrs.values()]; drag = { x: a.x, y: a.y, lx: a.x, ly: a.y, moved: true, turn: false }; } };
  el.addEventListener('pointerup', end); el.addEventListener('pointercancel', ev => { ptrs.delete(ev.pointerId); pinch = null; if (ptrs.size === 0) drag = null; });
  stage.addEventListener('pointerleave', () => { active = false; hoverPad = null; });
  el.addEventListener('contextmenu', ev => ev.preventDefault());
  el.addEventListener('dblclick', ev => zoomAt(ev.clientX, ev.clientY, 0.6));
  let wheelHint = 0;
  el.addEventListener('wheel', ev => { if (!isMax() && !active) { if (performance.now() - wheelHint > 4000) { wheelHint = performance.now(); refreshSel('Click the map first, then scroll to zoom.'); } return; } ev.preventDefault(); zoomAt(ev.clientX, ev.clientY, Math.exp(clamp(ev.deltaY, -120, 120) * 0.0022)); }, { passive: false });

  // ------------------------------------------------------------------ boot + loop
  const BOARDS = [['amsterdam', 'Brouwersgracht, Amsterdam'], ['painted-ladies', 'Painted Ladies, San Francisco'], ['baker-street', '221B Baker St, London']];
  const dataCache = {};
  function loadData(slug) { if (dataCache[slug]) return Promise.resolve(dataCache[slug]); return fetch('maps/' + slug + '.json').then(r => { if (!r.ok) throw new Error('map ' + r.status); return r.json(); }).then(d => (dataCache[slug] = d)); }
  function applyLook() { const L = LOOKS[G.look]; hemi.color.setHex(L.hemi[0]); hemi.groundColor.setHex(L.hemi[1]); hemi.intensity = L.hemi[2]; sun.color.setHex(L.sun[0]); sun.intensity = L.sun[1]; porch.intensity = G.look === 'night' ? 1.6 : 0; stage.dataset.look = G.look; }
  let showing = Promise.resolve();
  function show(slug, look) {
    showing = showing.then(() => loadData(slug)).then(d => {
      const key = slug + '|' + look; let B = G.boards[key]; clearDyn();
      for (const k of Object.keys(G.boards)) if (k !== key) { if (G.board === G.boards[k]) G.board = null; disposeBoard(G.boards[k]); delete G.boards[k]; }
      const lookChanged = look !== G.look || !G.board; G.slug = slug; G.look = look; $('poc-board').value = slug; $('poc-look').value = look; applyLook(); if (!B) B = G.boards[key] = buildBoard(d, look);
      if (lookChanged) cam.pol = LOOKS[look].pol; cam.tx = cam.tz = cam.gx = cam.gz = 0; cam.zoom = 1; reset(B);
    }).catch(() => banner('Could not load that map.'));
    return showing;
  }
  function setTheme(id) { G.theme = id; $('poc-theme').value = id; banner('Loading ' + THEMES[id].name); return loadPack(THEMES[id].pack).then(() => { if (G.board) reset(G.board); else refreshSel(); document.dispatchEvent(new CustomEvent('maptd-theme', { detail: id })); }); }
  const fill = (sel, items, cur) => { for (const [v, t] of items) { const o = document.createElement('option'); o.value = v; o.textContent = t; if (v === cur) o.selected = true; sel.appendChild(o); } };
  fill($('poc-board'), BOARDS, BOARDS[0][0]); fill($('poc-look'), Object.keys(LOOKS).map(k => [k, LOOKS[k].name]), G.look); fill($('poc-theme'), Object.keys(THEMES).map(k => [k, THEMES[k].name]), G.theme);
  $('poc-board').addEventListener('change', e => { cam.auto = false; show(e.target.value, G.look); });
  $('poc-look').addEventListener('change', e => { show(G.slug, e.target.value); document.dispatchEvent(new CustomEvent('maptd-look', { detail: e.target.value })); });
  $('poc-theme').addEventListener('change', e => setTheme(e.target.value));
  let visible = true; if (window.IntersectionObserver) new IntersectionObserver(es => { visible = es[0].isIntersecting; }).observe(stage);
  let last = performance.now();
  function frame(now) {
    requestAnimationFrame(frame); const raw = Math.min(0.05, (now - last) / 1000); last = now; if (!visible || document.hidden || !G.board) return;
    if (!paused) { const k = G.menu ? 0.5 : 1; for (let i = 0; i < G.speed; i++) step(raw * k); /* half speed while a build menu is open */ if (cam.auto) cam.az += raw * 0.035; if (bannerT > 0) { bannerT -= raw; if (bannerT <= 0) bannerEl.classList.remove('is-on'); } }
    cam.dist = lerp(cam.dist, cam.R * cam.k * cam.zoom, 0.16); cam.tx = lerp(cam.tx, cam.gx, 0.25); cam.tz = lerp(cam.tz, cam.gz, 0.25); if (cam.spin) { const st = Math.abs(cam.spin) < 0.002 ? cam.spin : cam.spin * 0.18; cam.az += st; cam.spin -= st; } placeCamera();
    if (statusFlash > 0) { statusFlash -= raw; if (statusFlash <= 0) refreshSel(); }
    G.board.homeTag.position.y = 36 + Math.sin(now / 420) * 1.5;
    const arming = !coachDone, plusSize = (cam.plus || 46) * 0.536 * cam.dist / (canvasWrap.clientHeight || 600); // + markers keep a constant size on screen at any zoom
    for (const p of G.board.pads) { const free = !p.tower; p.plus.visible = free && !G.over; if (!free) continue; const hot = p === (G.menu && G.menu.pad) || p === hoverPad, pulse = 1 + Math.sin(now / (arming ? 140 : 300) + p.x) * (arming ? 0.16 : 0.07); p.ring.scale.setScalar(pulse + (hot ? 0.3 : 0)); p.plus.scale.setScalar(plusSize * (hot ? 1.4 : pulse)); p.plus.position.y = p.y + 10 + Math.sin(now / 350 + p.z) * 0.8; }
    G.board.pins.visible = coachDone; const co = G.board.coach; co.visible = !coachDone && !G.menu && !!coachPad && !coachPad.tower && !G.over; if (co.visible) co.position.set(coachPad.x, coachPad.y + 26 + Math.sin(now / 260) * 2, coachPad.z);
    placeRing(); paintNext(); updateBubbles(raw); renderer.render(scene, camera);
  }
  resize(); placeCamera();
  (document.fonts && document.fonts.load ? document.fonts.load('700 34px "Barlow Condensed"').catch(() => {}) : Promise.resolve()).then(() => show(BOARDS[0][0], G.look)).then(() => { stage.classList.add('is-ready'); requestAnimationFrame(frame); });
  window.MapTD = { G, cam, camera, show, setTheme, THEMES, LOOKS,
    select(kind, id) { const sel = $(kind === 'look' ? 'poc-look' : kind === 'theme' ? 'poc-theme' : 'poc-board'); sel.value = id; sel.dispatchEvent(new Event('change')); stage.scrollIntoView({ behavior: 'smooth', block: 'center' }); } };
})();
