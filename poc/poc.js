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
  const SCALE = { goose: 7.4, salesman: 7.0, roomba: 8.6, inspector: 7.0, flamingo: 7.6, gnome: 7.8, sprinkler: 7.4, leafdad: 7.2, house: 1.3 };
  function makeModel(name) { const inner = MODELS[name](); const g = new THREE.Group(); inner.scale.multiplyScalar(SCALE[name] || 1); g.add(inner); g.userData.P = inner.userData.P; g.userData.kind = name; return g; }

  // ------------------------------------------------------------------ renderer + scene
  const canvasWrap = document.createElement('div'); canvasWrap.className = 'poc-canvas'; stage.appendChild(canvasWrap);
  let renderer;
  try { renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'high-performance' }); } catch (e) { stage.insertAdjacentHTML('beforeend', '<p class="poc-msg">This browser could not start WebGL, so the 3D demo cannot run here.</p>'); return; }
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.outputEncoding = THREE.sRGBEncoding; renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  canvasWrap.appendChild(renderer.domElement);
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(30, 1.6, 10, 4000);
  scene.add(new THREE.HemisphereLight(0xeaf4ff, 0x9fb38a, 0.6));
  const sun = new THREE.DirectionalLight(0xffe9c4, 1.0); sun.position.set(-300, 360, 220); sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048); const sc = sun.shadow.camera; sc.left = -260; sc.right = 260; sc.top = 260; sc.bottom = -260; sc.near = 50; sc.far = 1200; sun.shadow.bias = -0.0006; sun.shadow.normalBias = 0.6;
  scene.add(sun); scene.add(sun.target);

  const cam = { az: -0.6, pol: 0.8, dist: 700, auto: true, R: 200 };
  function placeCamera() { const R = cam.dist, sp = Math.sin(cam.pol); camera.position.set(R * sp * Math.sin(cam.az), R * Math.cos(cam.pol), R * sp * Math.cos(cam.az)); camera.lookAt(0, -cam.dist * 0.066, 0); }
  function resize() { const w = canvasWrap.clientWidth || 600, h = canvasWrap.clientHeight || 400; renderer.setSize(w, h, false); camera.aspect = w / h; cam.k = w / h < 0.9 ? 4.3 : w / h < 1.35 ? 3.7 : 3.05; camera.updateProjectionMatrix(); }
  if (window.ResizeObserver) new ResizeObserver(resize).observe(canvasWrap); else window.addEventListener('resize', resize);

  // ------------------------------------------------------------------ labels (canvas sprites)
  function labelSprite(text, o) {
    o = o || {}; const pad = 14, fs = 34, cv = document.createElement('canvas'), cx = cv.getContext('2d');
    cx.font = '700 ' + fs + 'px "Barlow Condensed", "Arial Narrow", sans-serif'; const w = Math.ceil(cx.measureText(text).width) + pad * 2, h = fs + pad * 1.4;
    cv.width = w; cv.height = h; cx.font = '700 ' + fs + 'px "Barlow Condensed", "Arial Narrow", sans-serif';
    cx.fillStyle = o.bg || '#1F2A24'; const r = 12; cx.beginPath(); cx.moveTo(r, 0); cx.arcTo(w, 0, w, h, r); cx.arcTo(w, h, 0, h, r); cx.arcTo(0, h, 0, 0, r); cx.arcTo(0, 0, w, 0, r); cx.fill();
    cx.fillStyle = o.fg || '#fff'; cx.textBaseline = 'middle'; cx.fillText(text, pad, h / 2 + 2);
    const tex = new THREE.CanvasTexture(cv); tex.encoding = THREE.sRGBEncoding;
    const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, depthTest: false, transparent: true })); const k = (o.size || 13) / h; s.scale.set(w * k, h * k, 1); s.renderOrder = 10; return s;
  }

  // ------------------------------------------------------------------ board build
  const POI_RULES = {
    cafe: ['CAFE', 'towers nearby fire 20% faster', '#8B5A2B'], pub: ['PUB', 'passing units stagger', '#7A3E9D'], bar: ['BAR', 'passing units stagger', '#7A3E9D'],
    school: ['SCHOOL', 'scooter-kid rush at 3pm', '#D9822B'], fast_food: ['FAST FOOD', 'units stop for a snack', '#C0392B'], restaurant: ['RESTAURANT', 'units stop for a snack', '#C0392B'],
    fire_station: ['FIRE STATION', 'free sprinkler upgrade', '#C0392B'], place_of_worship: ['CHURCH', 'no attacks on Sundays', '#4E6E8E'], supermarket: ['SUPERMARKET', 'unlocks shopping-cart rams', '#2E7D5B'],
    library: ['LIBRARY', 'noise complaints cost half', '#4E6E8E'], park: ['PARK', 'geese are 25% cheaper here', '#3E8E41'], playground: ['PLAYGROUND', 'spawns toddlers', '#D9822B'],
    museum: ['MUSEUM', 'tourists clog the street', '#4E6E8E'], attraction: ['LANDMARK', 'tourists clog the street', '#4E6E8E'], police: ['POLICE', 'door-to-door sales banned', '#2B3A67'], bakery: ['BAKERY', 'geese get distracted', '#8B5A2B'],
  };
  function buildBoard(data) {
    const B = { data, R: data.R, group: new THREE.Group(), pads: [], entrances: [], label: data.label };
    const R = data.R, rand = rng(data.slug.length * 7919 + 13);
    // graph in world coords
    const N = data.nodes.length / 3, nodes = []; for (let i = 0; i < N; i++) nodes.push({ x: data.nodes[i * 3], z: -data.nodes[i * 3 + 1], rim: data.nodes[i * 3 + 2], adj: [] });
    const edges = data.edges.map(e => { const a = nodes[e[0]], b = nodes[e[1]], len = Math.hypot(a.x - b.x, a.z - b.z); a.adj.push({ to: e[1], len, c: e[2] }); b.adj.push({ to: e[0], len, c: e[2] }); return { a, b, c: e[2] }; });
    const roadEdges = edges.filter(e => e.c !== 'F');
    // home node: nearest node touched by a real street
    let home = -1, hd = 1e9; nodes.forEach((n, i) => { if (!n.adj.some(a => RANK[a.c] >= 2)) return; const d = Math.hypot(n.x, n.z); if (d > 12 && d < hd) { hd = d; home = i; } });
    function dijkstra(allowPaths) {
      const dist = new Float64Array(N).fill(Infinity), prev = new Int32Array(N).fill(-1), done = new Uint8Array(N); dist[home] = 0;
      for (;;) { let u = -1, best = Infinity; for (let i = 0; i < N; i++) if (!done[i] && dist[i] < best) { best = dist[i]; u = i; } if (u < 0) break; done[u] = 1;
        for (const a of nodes[u].adj) { if (!allowPaths && a.c === 'F') continue; const w = a.len * (a.c === 'F' ? 0.8 : a.c === 'S' ? 1.25 : 1); if (dist[u] + w < dist[a.to]) { dist[a.to] = dist[u] + w; prev[a.to] = u; } } }
      return { dist, prev };
    }
    const dR = dijkstra(false), dA = dijkstra(true);
    const hn = nodes[home], hl = Math.hypot(hn.x, hn.z) || 1; const door = { x: hn.x / hl * 13, z: hn.z / hl * 13 };
    function routeFrom(i, D) { const pts = []; for (let u = i; u >= 0; u = D.prev[u]) pts.push({ x: nodes[u].x, z: nodes[u].z }); pts.push(door); const cum = [0]; for (let k = 1; k < pts.length; k++) cum.push(cum[k - 1] + Math.hypot(pts[k].x - pts[k - 1].x, pts[k].z - pts[k - 1].z)); return { pts, cum, len: cum[cum.length - 1] }; }
    function streetName(x, z) { let best = '', bd = 22; for (const nm of data.names) { const p = nm.p; for (let k = 0; k < p.length - 2; k += 2) { const d = segDist(x, z, p[k], -p[k + 1], p[k + 2], -p[k + 3]); if (d < bd) { bd = d; best = nm.n; } } } return best; }
    function pickEntrances(D, filter, sep, max) {
      const cand = []; nodes.forEach((n, i) => { if (!n.rim || !isFinite(D.dist[i]) || !n.adj.length) return; const c = n.adj[0].c; if (!filter(c)) return; cand.push({ i, c, ang: Math.atan2(n.z, n.x), d: D.dist[i] }); });
      cand.sort((a, b) => RANK[b.c] - RANK[a.c] || a.d - b.d); const out = [];
      for (const c of cand) { if (out.length >= max) break; if (out.every(o => Math.abs(Math.atan2(Math.sin(o.ang - c.ang), Math.cos(o.ang - c.ang))) > sep)) out.push(c); }
      return out;
    }
    const roadEnt = pickEntrances(dR, c => RANK[c] >= 2, 0.95, 4).map(e => Object.assign(routeFrom(e.i, dR), { kind: 'road', node: nodes[e.i], name: streetName(nodes[e.i].x, nodes[e.i].z) || 'a side street' }));
    const pathEnt = pickEntrances(dA, c => c === 'F', 1.3, 2).map(e => Object.assign(routeFrom(e.i, dA), { kind: 'path', node: nodes[e.i], name: streetName(nodes[e.i].x, nodes[e.i].z) || 'the footpath' }));
    B.roadEnt = roadEnt; B.pathEnt = pathEnt.length ? pathEnt : roadEnt; B.entrances = roadEnt.concat(pathEnt);

    // buildings: drop the ones on the home lot, keep polys for roof pads
    const blds = []; for (const b of data.bld) { const p = []; let cx = 0, cz = 0; for (let k = 0; k < b.p.length; k += 2) { p.push(b.p[k], -b.p[k + 1]); cx += b.p[k]; cz -= b.p[k + 1]; } const n = p.length / 2; cx /= n; cz /= n;
      let near = pip(0, 0, p) || Math.hypot(cx, cz) < 30; for (let k = 0; k < p.length && !near; k += 2) if (Math.hypot(p[k], p[k + 1]) < 24) near = true; if (near) continue; let minx = 1e9, maxx = -1e9, minz = 1e9, maxz = -1e9; for (let k = 0; k < p.length; k += 2) { minx = Math.min(minx, p[k]); maxx = Math.max(maxx, p[k]); minz = Math.min(minz, p[k + 1]); maxz = Math.max(maxz, p[k + 1]); }
      blds.push({ p, h: clamp((b.h > 0 ? b.h : 7 + rand() * 6) * 0.75, 5, 30), minx, maxx, minz, maxz }); }
    const WALLS = ['#F2CDB8', '#F6DDA0', '#BFD9EC', '#DCC8EA', '#C8E2C0', '#F2BCC6', '#F7E6C4', '#EBD3BC'], ROOFS = ['#D9765E', '#7389A6', '#C9963F', '#A07458', '#5F9278', '#B45C70', '#E0895B'];
    const pos = [], nor = [], col = [], cw = new THREE.Color(), cr = new THREE.Color();
    for (const b of blds) {
      const sh = new THREE.Shape(); for (let k = 0; k < b.p.length; k += 2) { if (k === 0) sh.moveTo(b.p[k], -b.p[k + 1]); else sh.lineTo(b.p[k], -b.p[k + 1]); }
      let g; try { g = new THREE.ExtrudeGeometry(sh, { depth: b.h, bevelEnabled: false }); } catch (e) { continue; }
      g.rotateX(-Math.PI / 2); const P = g.attributes.position.array, Nn = g.attributes.normal.array;
      cw.set(WALLS[Math.floor(rand() * WALLS.length)]).convertSRGBToLinear(); cr.set(ROOFS[Math.floor(rand() * ROOFS.length)]).convertSRGBToLinear();
      for (let k = 0; k < P.length; k += 3) { pos.push(P[k], P[k + 1], P[k + 2]); nor.push(Nn[k], Nn[k + 1], Nn[k + 2]); const c = Nn[k + 1] > 0.5 ? cr : cw; col.push(c.r, c.g, c.b); }
      g.dispose();
    }
    const bg = new THREE.BufferGeometry(); bg.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); bg.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3)); bg.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
    const bm = new THREE.Mesh(bg, new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.9, metalness: 0 })); bm.castShadow = true; bm.receiveShadow = true; B.group.add(bm);
    const bldAt = (x, z) => { for (const b of blds) if (x >= b.minx && x <= b.maxx && z >= b.minz && z <= b.maxz && pip(x, z, b.p)) return b; return null; };
    const roadClear = (x, z, extra) => { for (const e of roadEdges) if (segDist(x, z, e.a.x, e.a.z, e.b.x, e.b.z) < ROAD_W[e.c] / 2 + extra) return false; return true; };

    // tower pads along the threat routes: lawn if free, rooftop if the lot is built on
    const cands = [];
    for (const rt of roadEnt.concat(pathEnt)) for (let d = rt.len - 34; d > 40; d -= 30) {
      const a = sample(rt, d), b = sample(rt, d + 2); const dx = b.x - a.x, dz = b.z - a.z, L = Math.hypot(dx, dz) || 1, nx = -dz / L, nz = dx / L;
      for (const s of [1, -1]) for (const off of [15, 21, 27]) { const x = a.x + nx * s * off, z = a.z + nz * s * off; if (Math.hypot(x, z) > R - 16 || Math.hypot(x, z) < 30) continue; if (!roadClear(x, z, 6.5)) continue; const bl = bldAt(x, z);
        if (bl && !(bldAt(x + 5, z) === bl && bldAt(x - 5, z) === bl && bldAt(x, z + 5) === bl && bldAt(x, z - 5) === bl)) continue;
        cands.push({ x, z, y: bl ? bl.h : 0, roof: !!bl, key: Math.hypot(x, z) + (bl ? 25 : 0) }); break; }
    }
    cands.sort((a, b) => a.key - b.key);
    for (const c of cands) { if (B.pads.length >= 30) break; if (B.pads.every(p => Math.hypot(p.x - c.x, p.z - c.z) > 24)) B.pads.push(c); }
    const padGeo = new THREE.CylinderGeometry(6.2, 6.8, 1.2, 20), ringGeo = new THREE.TorusGeometry(6.6, 0.55, 6, 28);
    for (const p of B.pads) { const m = new THREE.Mesh(padGeo, new THREE.MeshStandardMaterial({ color: new THREE.Color(p.roof ? '#C9CED6' : '#7FD08A').convertSRGBToLinear(), roughness: 0.9 })); m.position.set(p.x, p.y + 0.6, p.z); m.receiveShadow = true;
      const ring = new THREE.Mesh(ringGeo, new THREE.MeshBasicMaterial({ color: 0xffffff })); ring.rotation.x = Math.PI / 2; ring.position.y = 0.7; m.add(ring); m.userData.pad = p; p.mesh = m; p.ring = ring; B.group.add(m); }

    // ground texture: the real map, painted
    const S = 2048, k = S / (2 * R), cv = document.createElement('canvas'); cv.width = cv.height = S; const cx = cv.getContext('2d');
    const X = x => (x + R) * k, Y = z => (z + R) * k;
    cx.save(); cx.beginPath(); cx.arc(S / 2, S / 2, S / 2, 0, 7); cx.clip();
    cx.fillStyle = '#DCE6CC'; cx.fillRect(0, 0, S, S);
    const poly = p => { cx.beginPath(); for (let i = 0; i < p.length; i += 2) { if (i === 0) cx.moveTo(X(p[i]), Y(-p[i + 1])); else cx.lineTo(X(p[i]), Y(-p[i + 1])); } cx.closePath(); };
    const GREEN = { park: '#A8D98A', grass: '#B5DE98', wood: '#8FCB7C', pitch: '#9AD48A', cemetery: '#B9D3A6', playground: '#F1DFA4', school: '#E9E2C4', farmland: '#D9DFA6' };
    for (const g of data.green) { poly(g.p); cx.fillStyle = GREEN[g.k] || '#B5DE98'; cx.fill(); }
    for (const w of data.water) { poly(w.p); cx.fillStyle = '#7CC8EA'; cx.fill(); cx.strokeStyle = '#A9E0F5'; cx.lineWidth = 3; cx.stroke(); }
    cx.fillStyle = '#C4D2B4'; for (const b of blds) { cx.beginPath(); for (let i = 0; i < b.p.length; i += 2) { if (i === 0) cx.moveTo(X(b.p[i]), Y(b.p[i + 1])); else cx.lineTo(X(b.p[i]), Y(b.p[i + 1])); } cx.fill(); }
    cx.lineCap = 'round'; cx.lineJoin = 'round';
    const strokeRoads = (cls, color, wScale, dash) => { cx.strokeStyle = color; cx.setLineDash(dash || []); for (const r of data.roads) { if (!cls.includes(r.c)) continue; cx.lineWidth = ROAD_W[r.c] * wScale * k; cx.beginPath(); for (let i = 0; i < r.p.length; i += 2) { if (i === 0) cx.moveTo(X(r.p[i]), Y(-r.p[i + 1])); else cx.lineTo(X(r.p[i]), Y(-r.p[i + 1])); } cx.stroke(); } cx.setLineDash([]); };
    strokeRoads('F', '#EFE3BF', 1, [k * 3, k * 5]);
    strokeRoads('ABCS', '#F4F1E6', 1.28); strokeRoads('S', '#7A8494', 1); strokeRoads('C', '#5E6877', 1); strokeRoads('B', '#566070', 1); strokeRoads('A', '#4C5564', 1);
    cx.strokeStyle = '#F6D56B'; cx.lineWidth = 0.7 * k; cx.setLineDash([k * 5, k * 6]); for (const r of data.roads) { if (r.c !== 'A' && r.c !== 'B') continue; cx.beginPath(); for (let i = 0; i < r.p.length; i += 2) { if (i === 0) cx.moveTo(X(r.p[i]), Y(-r.p[i + 1])); else cx.lineTo(X(r.p[i]), Y(-r.p[i + 1])); } cx.stroke(); } cx.setLineDash([]);
    // home lot
    cx.fillStyle = '#8FD68A'; cx.beginPath(); cx.arc(X(0), Y(0), 21 * k, 0, 7); cx.fill();
    cx.strokeStyle = '#EFE3BF'; cx.lineWidth = 5 * k; cx.beginPath(); cx.moveTo(X(0), Y(0)); cx.lineTo(X(hn.x), Y(hn.z)); cx.stroke();
    // threat lanes: chevrons pointing home
    for (const rt of B.entrances) { cx.fillStyle = rt.kind === 'path' ? 'rgba(255,255,255,0.9)' : 'rgba(255,120,165,0.95)';
      for (let d = 8; d < rt.len - 16; d += 13) { const a = sample(rt, d), b = sample(rt, d + 1.5); const ang = Math.atan2(b.z - a.z, b.x - a.x); cx.save(); cx.translate(X(a.x), Y(a.z)); cx.rotate(ang); const u = k * (rt.kind === 'path' ? 1.3 : 2.1); cx.beginPath(); cx.moveTo(u, 0); cx.lineTo(-u, -u); cx.lineTo(-u * 0.3, 0); cx.lineTo(-u, u); cx.closePath(); cx.fill(); cx.restore(); } }
    // street names
    const placed = []; cx.fillStyle = '#FFFFFF'; cx.textAlign = 'center'; cx.textBaseline = 'middle'; cx.font = '700 ' + Math.round(6.2 * k) + 'px "Barlow Condensed", "Arial Narrow", sans-serif';
    for (const nm of data.names) { const p = nm.p; let bi = -1, bl = 0; for (let i = 0; i < p.length - 2; i += 2) { const l = Math.hypot(p[i + 2] - p[i], p[i + 3] - p[i + 1]), mx = (p[i] + p[i + 2]) / 2, my = (p[i + 1] + p[i + 3]) / 2; if (Math.hypot(mx, my) < R - 45 && l > bl) { bl = l; bi = i; } }
      const text = nm.n.toUpperCase(); if (bi < 0 || bl < cx.measureText(text).width / k * 1.05) continue; const mx = (p[bi] + p[bi + 2]) / 2, mz = -(p[bi + 1] + p[bi + 3]) / 2;
      if (placed.some(q => (q.n === nm.n && Math.hypot(q.x - mx, q.z - mz) < 170) || Math.hypot(q.x - mx, q.z - mz) < 26)) continue; placed.push({ n: nm.n, x: mx, z: mz });
      let ang = Math.atan2(-(p[bi + 3] - p[bi + 1]), p[bi + 2] - p[bi]); if (ang > Math.PI / 2) ang -= Math.PI; if (ang < -Math.PI / 2) ang += Math.PI;
      cx.save(); cx.translate(X(mx), Y(mz)); cx.rotate(ang); cx.fillText(text, 0, k * 0.4); cx.restore(); }
    cx.restore();
    const tex = new THREE.CanvasTexture(cv); tex.encoding = THREE.sRGBEncoding; tex.anisotropy = renderer.capabilities.getMaxAnisotropy();
    const ground = new THREE.Mesh(new THREE.CircleGeometry(R, 96), new THREE.MeshStandardMaterial({ map: tex, roughness: 0.95, metalness: 0 })); ground.rotation.x = -Math.PI / 2; ground.receiveShadow = true; B.group.add(ground);
    const rim = new THREE.Mesh(new THREE.CylinderGeometry(R, R * 0.97, 26, 96, 1, true), mat('#A9825C', { flatShading: false })); rim.position.y = -13; B.group.add(rim);
    const lip = new THREE.Mesh(new THREE.CylinderGeometry(R + 0.6, R + 0.6, 5, 96, 1, true), mat('#8FC97A', { flatShading: false })); lip.position.y = -2.4; B.group.add(lip);
    const under = new THREE.Mesh(new THREE.CircleGeometry(R * 0.97, 64), mat('#8A6747')); under.rotation.x = Math.PI / 2; under.position.y = -26; B.group.add(under);

    // trees in parks, seeded
    const spots = []; for (const g of data.green) { if (!['park', 'wood', 'grass', 'cemetery'].includes(g.k)) continue; const p = []; let minx = 1e9, maxx = -1e9, minz = 1e9, maxz = -1e9; for (let i = 0; i < g.p.length; i += 2) { const x = g.p[i], z = -g.p[i + 1]; p.push(x, z); minx = Math.min(minx, x); maxx = Math.max(maxx, x); minz = Math.min(minz, z); maxz = Math.max(maxz, z); }
      minx = Math.max(minx, -R); maxx = Math.min(maxx, R); minz = Math.max(minz, -R); maxz = Math.min(maxz, R); const tries = Math.min(260, Math.floor((maxx - minx) * (maxz - minz) / (g.k === 'wood' ? 150 : 330)));
      for (let t = 0; t < tries && spots.length < 420; t++) { const x = lerp(minx, maxx, rand()), z = lerp(minz, maxz, rand()); if (Math.hypot(x, z) > R - 8 || Math.hypot(x, z) < 26 || !pip(x, z, p)) continue; let ok = true; for (const e of edges) if (segDist(x, z, e.a.x, e.a.z, e.b.x, e.b.z) < ROAD_W[e.c] / 2 + 3.5) { ok = false; break; } if (!ok || bldAt(x, z) || B.pads.some(q => Math.hypot(q.x - x, q.z - z) < 10)) continue; spots.push({ x, z, s: 0.75 + rand() * 0.7, c: rand() }); } }
    if (spots.length) { const trunks = new THREE.InstancedMesh(geo.cyl, mat('#8A6240'), spots.length), tops = new THREE.InstancedMesh(geo.ico, new THREE.MeshStandardMaterial({ roughness: 0.9, flatShading: true }), spots.length), M = new THREE.Matrix4(), Q = new THREE.Quaternion(), V = new THREE.Vector3(), Sc = new THREE.Vector3(), tc = new THREE.Color(), GREENS = ['#4FAE5B', '#6CC06A', '#3F9B57', '#86C96B'];
      spots.forEach((s, i) => { M.compose(V.set(s.x, 3 * s.s, s.z), Q.set(0, 0, 0, 1), Sc.set(0.9 * s.s, 6 * s.s, 0.9 * s.s)); trunks.setMatrixAt(i, M); Q.setFromEuler(new THREE.Euler(s.c * 3, s.c * 7, 0)); M.compose(V.set(s.x, 9.5 * s.s, s.z), Q, Sc.set(5.6 * s.s, 6.2 * s.s, 5.6 * s.s)); tops.setMatrixAt(i, M); tops.setColorAt(i, tc.set(GREENS[Math.floor(s.c * GREENS.length)]).convertSRGBToLinear()); });
      trunks.castShadow = tops.castShadow = true; B.group.add(trunks, tops); }

    // home
    const house = makeModel('house'); house.rotation.y = Math.atan2(hn.x, hn.z); B.group.add(house); B.house = house;
    const fence = new THREE.InstancedMesh(geo.box, mat('#FFFFFF'), 44), M2 = new THREE.Matrix4(), Q2 = new THREE.Quaternion(), gate = Math.atan2(hn.z, hn.x); let fi = 0;
    for (let i = 0; i < 52 && fi < 44; i++) { const a = i / 52 * Math.PI * 2; if (Math.abs(Math.atan2(Math.sin(a - gate), Math.cos(a - gate))) < 0.42) continue; Q2.setFromAxisAngle(new THREE.Vector3(0, 1, 0), -a); M2.compose(new THREE.Vector3(Math.cos(a) * 21, 1.6, Math.sin(a) * 21), Q2, new THREE.Vector3(0.5, 3.2, 1.7)); fence.setMatrixAt(fi++, M2); }
    fence.count = fi; fence.castShadow = true; B.group.add(fence);
    const saleSign = labelSprite('FOR SALE', { bg: '#C62828', size: 16 }); saleSign.position.set(0, 9, 0); house.userData.P.sale.add(saleSign);
    const homeTag = labelSprite('HOME: ' + data.label.split(',')[0].toUpperCase(), { bg: '#F2558A', size: 8.5 }); homeTag.position.set(0, 36, 0); B.group.add(homeTag); B.homeTag = homeTag;

    // entrances + landmarks
    for (const e of B.entrances) { const n = e.node, l = Math.hypot(n.x, n.z); const s = labelSprite((e.kind === 'path' ? 'GEESE VIA ' : 'VIA ') + e.name.toUpperCase(), { bg: e.kind === 'path' ? '#FFFFFF' : '#F2558A', fg: e.kind === 'path' ? '#1F2A24' : '#fff', size: 7.5 }); s.position.set(n.x / l * (R - 14), 13, n.z / l * (R - 14)); B.group.add(s); }
    const seen = new Set(); let pins = 0;
    const byRoute = data.pois.map(p => { let d = 1e9; for (const rt of B.entrances) for (let i = 0; i < rt.pts.length - 1; i++) d = Math.min(d, segDist(p.x, -p.y, rt.pts[i].x, rt.pts[i].z, rt.pts[i + 1].x, rt.pts[i + 1].z)); return { p, d }; }).sort((a, b) => a.d - b.d);
    for (const { p, d } of byRoute) { const rule = POI_RULES[p.t]; if (!rule || seen.has(rule[1]) || d > 60 || pins >= 3 || Math.hypot(p.x, p.y) < 45) continue; seen.add(rule[1]); pins++;
      const b = bldAt(p.x, -p.y), y = (b ? b.h : 0); const pin = new THREE.Group(); pin.position.set(p.x, y, -p.y);
      cyl(rule[2], 0.5, 11, 0, 5.5, 0, pin).castShadow = false; sph(rule[2], 3, 3, 3, 0, 12.5, 0, pin);
      const s = labelSprite(rule[0] + ': ' + rule[1], { bg: rule[2], size: 6.4 }); s.position.y = 19; pin.add(s); B.group.add(pin); }
    return B;
  }
  function sample(rt, d) { d = clamp(d, 0, rt.len); const cum = rt.cum; let i = 1; while (i < cum.length - 1 && cum[i] < d) i++; const t = (d - cum[i - 1]) / ((cum[i] - cum[i - 1]) || 1), a = rt.pts[i - 1], b = rt.pts[i]; return { x: lerp(a.x, b.x, t), z: lerp(a.z, b.z, t) }; }

  // ------------------------------------------------------------------ game
  const TOWERS = {
    flamingo: { name: 'Flamingo Sentry', cost: 50, range: 50, rate: 0.34, dmg: 9, blurb: 'Fast pecks' },
    sprinkler: { name: 'Sprinkler', cost: 70, range: 40, rate: 0, dmg: 3, blurb: 'Slows the street' },
    leafdad: { name: 'Leaf-Blower Dad', cost: 90, range: 40, rate: 3.6, dmg: 6, blurb: 'Blows units back' },
    gnome: { name: 'Gnome Sniper', cost: 110, range: 100, rate: 2.1, dmg: 70, blurb: 'Long range' },
  };
  const UNITS = {
    goose: { hp: 26, speed: 17, hit: 3, bounty: 5, y: 0 }, salesman: { hp: 85, speed: 10.5, hit: 6, bounty: 12, y: 0 },
    roomba: { hp: 300, speed: 7, hit: 10, bounty: 28, y: 0, armor: 0.5 }, inspector: { hp: 1500, speed: 6, hit: 35, bounty: 140, y: 0, boss: true },
  };
  const QUIPS = { goose: ['HONK', 'HONK!', 'hjönk'], salesman: ['Got a minute?', 'Have you considered solar?', 'I was just in the area!'], roomba: ['bzzzt', 'CLEANING.', 'error: knife'], inspector: ['Your bins are visible.', 'That shade of beige is not approved.', 'I will be issuing a citation.'], house: ['Nice lawn. :)', 'Per my last note...', 'We need to talk about your hedge.', 'This is why we have an HOA.'] };
  const G = { boards: {}, board: null, enemies: [], towers: [], shots: [], fx: [], cash: 0, hp: 100, wave: 0, queue: [], waveGap: 2, speed: 1, over: false, selected: 'flamingo', t: 0, interacted: false };
  const dyn = new THREE.Group(); scene.add(dyn);
  const hpGeo = new THREE.PlaneGeometry(1, 1), shotGeo = new THREE.SphereGeometry(1.5, 6, 5);
  const ringMat = new THREE.MeshBasicMaterial({ color: 0x8fd8f7, transparent: true, opacity: 0.5, side: THREE.DoubleSide, depthWrite: false });
  const rangeRing = new THREE.Mesh(new THREE.RingGeometry(0.97, 1, 64), new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.7, side: THREE.DoubleSide, depthWrite: false })); rangeRing.rotation.x = -Math.PI / 2; rangeRing.visible = false; scene.add(rangeRing);

  function reset(board) {
    for (const e of G.enemies) dyn.remove(e.mesh); for (const t of G.towers) { dyn.remove(t.mesh); if (t.ring) dyn.remove(t.ring); t.pad.tower = null; } for (const s of G.shots) dyn.remove(s.mesh); for (const f of G.fx) dyn.remove(f.mesh);
    G.enemies = []; G.towers = []; G.shots = []; G.fx = []; G.queue = []; G.cash = 190; G.hp = 100; G.wave = 0; G.waveGap = 1.2; G.over = false; G.t = 0;
    if (G.board) G.board.group.visible = false; G.board = board; cam.R = board.R; board.group.visible = true; if (!board.group.parent) scene.add(board.group);
    board.house.userData.P.sale.visible = false; overEl.hidden = true;
    const starters = ['flamingo', 'sprinkler', 'gnome', 'flamingo']; let si = 0; for (const p of board.pads) { if (si >= starters.length) break; if (si === 2 && !p.roof && board.pads.some(q => q.roof && !q.tower)) continue; build(p, starters[si++], true); }
    hud(); banner('Defend ' + board.label);
  }
  function build(pad, type, free) {
    const def = TOWERS[type]; if (pad.tower || (!free && G.cash < def.cost)) return false; if (!free) G.cash -= def.cost;
    const mesh = makeModel(type); mesh.position.set(pad.x, pad.y + 1.2, pad.z); dyn.add(mesh);
    const t = { type, def, pad, mesh, cd: 0.3 + Math.random() * 0.4, range: def.range * (pad.roof ? 1.2 : 1), kick: 0 }; pad.tower = t; G.towers.push(t);
    if (type === 'sprinkler') { t.ring = new THREE.Mesh(new THREE.RingGeometry(0.86, 1, 48), ringMat); t.ring.rotation.x = -Math.PI / 2; t.ring.position.set(pad.x, pad.y + 1.4, pad.z); dyn.add(t.ring); }
    pad.ring.visible = false; if (!free) { puff(pad.x, pad.y + 6, pad.z, '#FFFFFF', 7); sfx('build'); } hud(); return true;
  }
  function spawn(type, rt, scaleHp) {
    const def = UNITS[type], mesh = makeModel(type); dyn.add(mesh);
    const bar = new THREE.Mesh(hpGeo, new THREE.MeshBasicMaterial({ color: 0x57d977, depthTest: false })); bar.renderOrder = 9; bar.visible = false; scene.add(bar);
    G.enemies.push({ type, def, rt, d: 0, hp: def.hp * scaleHp, max: def.hp * scaleHp, mesh, bar, lat: (Math.random() - 0.5) * 7, slow: 0, ph: Math.random() * 6, kb: 0 });
    if (type === 'goose' && Math.random() < 0.3) sfx('honk');
  }
  function nextWave() {
    G.wave++; const w = G.wave, B = G.board, q = []; const hpK = 1 + (w - 1) * 0.2; let t = 0;
    const road = () => B.roadEnt[Math.floor(Math.random() * Math.min(B.roadEnt.length, 1 + Math.ceil(w / 2)))], path = B.pathEnt[w % B.pathEnt.length];
    for (let i = 0; i < 6 + w * 2; i++) q.push({ at: t += 0.35 + Math.random() * 0.25, type: 'goose', rt: path });
    for (let i = 0; i < 1 + w; i++) q.push({ at: 1.5 + i * 1.6, type: 'salesman', rt: road() });
    for (let i = 0; i < Math.max(0, w - 2); i++) q.push({ at: 4 + i * 2.6, type: 'roomba', rt: road() });
    if (w % 4 === 0) q.push({ at: 6, type: 'inspector', rt: B.roadEnt[0] });
    q.sort((a, b) => a.at - b.at); G.queue = q.map(e => Object.assign(e, { hpK })); G.waveT = 0; G.cash += 20 + w * 4;
    banner('Wave ' + w + ': ' + (w % 4 === 0 ? 'the HOA inspector is coming down ' + B.roadEnt[0].name : (6 + w * 2) + ' geese via ' + path.name)); hud();
  }
  function hurt(e, dmg, src) { if (e.dead) return; if (e.def.armor && src === 'flamingo') dmg *= e.def.armor; e.hp -= dmg; if (e.hp <= 0) { e.dead = true; G.cash += e.def.bounty; puff(e.mesh.position.x, 7, e.mesh.position.z, e.type === 'goose' ? '#FFFFFF' : e.type === 'roomba' ? '#FFD54A' : '#F2558A', e.def.boss ? 22 : 7); sfx('pop'); hud(); } }
  function puff(x, y, z, color, n) { for (let i = 0; i < n; i++) { const m = new THREE.Mesh(geo.ico, new THREE.MeshBasicMaterial({ color: new THREE.Color(color), transparent: true })); m.scale.setScalar(1 + Math.random() * 1.4); m.position.set(x, y, z); dyn.add(m); G.fx.push({ mesh: m, vx: (Math.random() - 0.5) * 40, vy: 18 + Math.random() * 26, vz: (Math.random() - 0.5) * 40, life: 0.7, max: 0.7 }); } }
  const v3 = new THREE.Vector3(), v3b = new THREE.Vector3();
  function step(dt) {
    const B = G.board; G.t += dt;
    if (!G.over) {
      if (!G.queue.length && !G.enemies.length) { G.waveGap -= dt; if (G.waveGap <= 0) { nextWave(); G.waveGap = 3; } }
      else { G.waveT += dt; while (G.queue.length && G.queue[0].at <= G.waveT) { const s = G.queue.shift(); spawn(s.type, s.rt, s.hpK); } }
    }
    // enemies
    for (const e of G.enemies) {
      if (e.dead) continue; const sp = e.def.speed * (e.slow > 0 ? 0.45 : 1); e.slow -= dt;
      if (e.kb > 0) { const k = Math.min(e.kb, 95 * dt); e.d = Math.max(0, e.d - k); e.kb -= k; } else e.d += sp * dt;
      const p = sample(e.rt, e.d), q = sample(e.rt, e.d + 3), dx = q.x - p.x, dz = q.z - p.z, L = Math.hypot(dx, dz) || 1, fade = clamp((e.rt.len - e.d) / 30, 0, 1);
      e.mesh.position.set(p.x - dz / L * e.lat * fade, e.def.y + (e.kb > 0 ? 6 : 0), p.z + dx / L * e.lat * fade); e.mesh.rotation.y = Math.atan2(dx, dz) + (e.kb > 0 ? G.t * 14 : 0);
      animate(e.mesh, G.t * (e.slow > 0 ? 0.5 : 1) + e.ph, e.type);
      if (e.hp < e.max) { e.bar.visible = true; const w = e.def.boss ? 22 : 11; e.bar.scale.set(w * clamp(e.hp / e.max, 0, 1), 1.5, 1); e.bar.position.set(e.mesh.position.x, e.def.boss ? 34 : 21, e.mesh.position.z); e.bar.quaternion.copy(camera.quaternion); }
      if (e.d >= e.rt.len - 0.5 && !G.over) { e.dead = true; G.hp = Math.max(0, G.hp - e.def.hit); puff(p.x, 8, p.z, '#C62828', 6); sfx('hit'); say(B.house, QUIPS.house, 47, 1); hud(); if (G.hp <= 0) gameOver(); }
      if (Math.random() < dt * 0.05) say(e.mesh, QUIPS[e.type], e.def.boss ? 36 : 22);
    }
    G.enemies = G.enemies.filter(e => { if (e.dead) { dyn.remove(e.mesh); scene.remove(e.bar); e.bar.material.dispose(); return false; } return true; });
    // towers
    for (const t of G.towers) {
      const P = t.mesh.userData.P, tp = t.mesh.position; t.cd -= dt; t.kick = Math.max(0, t.kick - dt * 4);
      let target = null, best = 1e9; const inRange = [];
      for (const e of G.enemies) { const d = Math.hypot(e.mesh.position.x - tp.x, e.mesh.position.z - tp.z); if (d <= t.range) { inRange.push(e); const rem = e.rt.len - e.d; if (rem < best) { best = rem; target = e; } } }
      if (t.type === 'sprinkler') { P.arm.rotation.y += dt * (inRange.length ? 9 : 2.5); const ph = (G.t * 0.8) % 1; t.ring.scale.setScalar(t.range * (0.25 + ph * 0.75)); t.ring.material.opacity = 0.5; for (const e of inRange) { e.slow = 0.25; hurt(e, t.def.dmg * dt, 'sprinkler'); } continue; }
      if (target) { const a = Math.atan2(target.mesh.position.x - tp.x, target.mesh.position.z - tp.z); let da = a - t.mesh.rotation.y; da = Math.atan2(Math.sin(da), Math.cos(da)); t.mesh.rotation.y += da * Math.min(1, dt * 12); }
      if (t.type === 'flamingo') { P.neck.rotation.x = t.kick * 0.9; P.body.position.y = 1.3 + Math.sin(G.t * 2 + tp.x) * 0.04; }
      if (t.type === 'gnome') { P.body.rotation.x = -t.kick * 0.35; }
      if (t.type === 'leafdad') { P.blower.rotation.x = 1.2 + Math.sin(G.t * 30) * 0.03 * (target ? 1 : 0); }
      if (!target || t.cd > 0) continue; t.cd = t.def.rate; t.kick = 1;
      if (t.type === 'flamingo') { const m = new THREE.Mesh(shotGeo, mat(C.pink, { emissive: new THREE.Color(C.pink), emissiveIntensity: 0.6 })); m.position.set(tp.x, tp.y + 17, tp.z); dyn.add(m); G.shots.push({ mesh: m, target, dmg: t.def.dmg, speed: 210 }); sfx('pew'); }
      else if (t.type === 'gnome') { v3.set(tp.x, tp.y + 6, tp.z); v3b.copy(target.mesh.position).setY(6); const g = new THREE.BufferGeometry().setFromPoints([v3.clone(), v3b.clone()]); const l = new THREE.Line(g, new THREE.LineBasicMaterial({ color: 0xfff2a8, transparent: true })); dyn.add(l); G.fx.push({ mesh: l, vx: 0, vy: 0, vz: 0, life: 0.14, max: 0.14, own: true }); hurt(target, t.def.dmg, 'gnome'); puff(v3b.x, 6, v3b.z, '#FFF2A8', 3); sfx('thunk'); }
      else if (t.type === 'leafdad') { for (const e of inRange) { e.kb = e.def.boss ? 12 : 34; hurt(e, t.def.dmg, 'leaf'); } for (let i = 0; i < 6; i++) { const m = new THREE.Mesh(geo.ico, new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true })); m.scale.setScalar(2 + i * 0.5); m.position.set(tp.x, tp.y + 6, tp.z); const a = t.mesh.rotation.y + (Math.random() - 0.5) * 0.7; dyn.add(m); G.fx.push({ mesh: m, vx: Math.sin(a) * (60 + i * 14), vy: 3, vz: Math.cos(a) * (60 + i * 14), life: 0.45, max: 0.45, grav: 0 }); } sfx('whoosh'); }
    }
    // shots + fx
    for (const s of G.shots) { const e = s.target; if (e.dead) { s.dead = true; continue; } v3.copy(e.mesh.position).setY(6).sub(s.mesh.position); const d = v3.length(), mv = s.speed * dt; if (d <= mv + 2) { hurt(e, s.dmg, 'flamingo'); s.dead = true; } else s.mesh.position.addScaledVector(v3, mv / d); }
    G.shots = G.shots.filter(s => { if (s.dead) dyn.remove(s.mesh); return !s.dead; });
    for (const f of G.fx) { f.life -= dt; f.mesh.position.x += f.vx * dt; f.mesh.position.y += f.vy * dt; f.mesh.position.z += f.vz * dt; if (f.grav !== 0) f.vy -= 70 * dt; f.mesh.material.opacity = clamp(f.life / f.max, 0, 1); }
    G.fx = G.fx.filter(f => { if (f.life <= 0) { dyn.remove(f.mesh); f.mesh.material.dispose(); if (f.own) f.mesh.geometry.dispose(); return false; } return true; });
  }
  function animate(m, t, type) {
    const P = m.userData.P; if (!P) return;
    if (type === 'goose') { m.children[0].rotation.z = Math.sin(t * 13) * 0.16; P.neck.rotation.x = 0.25 + Math.sin(t * 13) * 0.14; P.wingL.rotation.z = -0.25 - Math.abs(Math.sin(t * 9)) * 0.7; P.wingR.rotation.z = 0.25 + Math.abs(Math.sin(t * 9)) * 0.7; P.footL.position.z = 0.08 + Math.sin(t * 13) * 0.16; P.footR.position.z = 0.08 - Math.sin(t * 13) * 0.16; }
    else if (type === 'roomba') { P.body.rotation.y = Math.sin(t * 3) * 0.5; P.knife.rotation.z = Math.sin(t * 17) * 0.1; }
    else { const s = Math.sin(t * (type === 'inspector' ? 6 : 9)); P.legL.rotation.x = s * 0.7; P.legR.rotation.x = -s * 0.7; if (type === 'salesman') P.armR.rotation.x = -s * 0.5; P.head.rotation.z = s * 0.05; m.children[0].position.y = Math.abs(s) * 0.5; }
  }
  function gameOver() { G.over = true; G.board.house.userData.P.sale.visible = true; overEl.hidden = false; overEl.querySelector('strong').textContent = 'Curb appeal: 0%. ' + G.board.label + ' is now for sale.'; sfx('lose'); }

  // ------------------------------------------------------------------ UI
  const ui = document.createElement('div'); ui.className = 'poc-ui';
  ui.innerHTML = '<div class="poc-top"><div class="poc-hud"><div class="poc-stat"><span>Curb appeal</span><b id="poc-hp">100%</b><i class="poc-bar"><i id="poc-hpbar"></i></i></div><div class="poc-stat"><span>Petty cash</span><b id="poc-cash">$0</b></div><div class="poc-stat"><span>Wave</span><b id="poc-wave">1</b></div></div>'
    + '<div class="poc-ctl"><div class="poc-seg" id="poc-boards" role="group" aria-label="Address"></div><div class="poc-seg"><button type="button" id="poc-zin" aria-label="Zoom in">+</button><button type="button" id="poc-zout" aria-label="Zoom out">&minus;</button><button type="button" id="poc-speed">1&times;</button><button type="button" id="poc-pause">Pause</button><button type="button" id="poc-snd" aria-pressed="false">Sound off</button></div></div></div>'
    + '<div class="poc-banner" id="poc-banner" aria-live="polite"></div><div class="poc-bubbles" id="poc-bubbles"></div>'
    + '<div class="poc-over" id="poc-over" hidden><strong></strong><button type="button" id="poc-again">Rebuild and retry</button></div>'
    + '<div class="poc-bottom"><div class="poc-build" id="poc-build" role="group" aria-label="Build"></div><p class="poc-hint">Pick a defender, then click a white-ringed pad. Drag to turn the board.</p><p class="poc-attr">Map data &copy; OpenStreetMap contributors &middot; OpenFreeMap &copy; OpenMapTiles</p></div>';
  stage.appendChild(ui);
  const $ = id => document.getElementById(id), overEl = $('poc-over'), bannerEl = $('poc-banner'), bubblesEl = $('poc-bubbles');
  let lastHud = '';
  function hud() { const s = G.hp + '|' + G.cash + '|' + G.wave + '|' + G.selected; if (s === lastHud) return; lastHud = s; $('poc-hp').textContent = Math.round(G.hp) + '%'; $('poc-hpbar').style.width = G.hp + '%'; $('poc-cash').textContent = '$' + Math.floor(G.cash); $('poc-wave').textContent = Math.max(1, G.wave);
    for (const b of $('poc-build').children) { const d = TOWERS[b.dataset.t]; b.classList.toggle('is-sel', b.dataset.t === G.selected); b.classList.toggle('is-poor', G.cash < d.cost); b.setAttribute('aria-pressed', b.dataset.t === G.selected); } }
  let bannerT = 0; function banner(text) { bannerEl.textContent = text; bannerEl.classList.add('is-on'); bannerT = 4.5; }
  const bubbles = []; function say(obj, lines, h, force) { if (bubbles.length >= (force ? 4 : 3)) return; if (bubbles.some(b => b.obj === obj)) return; const el = document.createElement('span'); el.textContent = lines[Math.floor(Math.random() * lines.length)]; bubblesEl.appendChild(el); bubbles.push({ obj, el, h, life: 2.2 }); }
  function updateBubbles(dt) { const w = canvasWrap.clientWidth, h = canvasWrap.clientHeight; for (const b of bubbles) { b.life -= dt; v3.copy(b.obj.position); if (b.obj.parent && b.obj.parent !== dyn) b.obj.parent.localToWorld(v3); v3.y += b.h; v3.project(camera); b.el.style.transform = 'translate(-50%,-100%) translate(' + ((v3.x + 1) / 2 * w).toFixed(1) + 'px,' + ((1 - v3.y) / 2 * h).toFixed(1) + 'px)'; b.el.style.opacity = clamp(b.life * 2, 0, 1); } for (let i = bubbles.length - 1; i >= 0; i--) if (bubbles[i].life <= 0 || (bubbles[i].obj.parent === null)) { bubbles[i].el.remove(); bubbles.splice(i, 1); } }

  // sprites rendered from the actual 3D models (the same step will bake UI icons in the real build)
  function renderIcons() {
    const names = ['flamingo', 'sprinkler', 'leafdad', 'gnome', 'goose', 'salesman', 'roomba', 'inspector'], out = {};
    let r2; try { r2 = new THREE.WebGLRenderer({ antialias: true, alpha: true }); } catch (e) { return out; }
    r2.setSize(192, 192, false); r2.outputEncoding = THREE.sRGBEncoding; const s2 = new THREE.Scene(); s2.add(new THREE.HemisphereLight(0xffffff, 0xb8c9a4, 0.95)); const d2 = new THREE.DirectionalLight(0xffffff, 0.8); d2.position.set(-2, 4, 3); s2.add(d2);
    const c2 = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.1, 200);
    for (const n of names) { const m = makeModel(n); m.rotation.y = n === 'roomba' ? 0.5 : 0.6; s2.add(m); const bb = new THREE.Box3().setFromObject(m), size = bb.getSize(new THREE.Vector3()), ctr = bb.getCenter(new THREE.Vector3()), half = Math.max(size.x, size.y, size.z) * 0.62; c2.left = -half; c2.right = half; c2.top = half; c2.bottom = -half; c2.updateProjectionMatrix(); c2.position.set(ctr.x + 30, ctr.y + 22, ctr.z + 60); c2.lookAt(ctr); r2.render(s2, c2); out[n] = r2.domElement.toDataURL('image/png'); s2.remove(m); }
    r2.dispose(); if (r2.forceContextLoss) r2.forceContextLoss(); return out;
  }
  const icons = renderIcons();
  document.querySelectorAll('img[data-model]').forEach(img => { if (icons[img.dataset.model]) img.src = icons[img.dataset.model]; });
  for (const t of Object.keys(TOWERS)) { const d = TOWERS[t], b = document.createElement('button'); b.type = 'button'; b.dataset.t = t; b.innerHTML = (icons[t] ? '<img alt="" src="' + icons[t] + '">' : '') + '<span><b>' + d.name + '</b><small>$' + d.cost + '<span class="poc-bl"> &middot; ' + d.blurb + '</span></small></span>'; b.addEventListener('click', () => { G.selected = t; G.interacted = true; hud(); }); $('poc-build').appendChild(b); }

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
  $('poc-zin').addEventListener('click', () => { cam.zoom = clamp((cam.zoom || 1) * 0.8, 0.35, 1.3); cam.auto = false; });
  $('poc-zout').addEventListener('click', () => { cam.zoom = clamp((cam.zoom || 1) * 1.25, 0.35, 1.3); cam.auto = false; });
  $('poc-again').addEventListener('click', () => reset(G.board));

  // pointer: drag to orbit, click to build
  const ray = new THREE.Raycaster(), ndc = new THREE.Vector2(); let drag = null, hoverPad = null;
  function padAt(ev) { const r = renderer.domElement.getBoundingClientRect(); ndc.set((ev.clientX - r.left) / r.width * 2 - 1, -((ev.clientY - r.top) / r.height) * 2 + 1); ray.setFromCamera(ndc, camera); let best = null, bd = 13; for (const p of G.board.pads) { v3.set(p.x, p.y + 1, p.z); const d = ray.ray.distanceToPoint(v3); if (d < bd) { bd = d; best = p; } } return best; }
  const el = renderer.domElement; el.style.touchAction = 'pan-y';
  el.addEventListener('pointerdown', ev => { drag = { x: ev.clientX, y: ev.clientY, az: cam.az, pol: cam.pol, moved: false }; try { el.setPointerCapture(ev.pointerId); } catch (e) { /* not capturable */ } });
  el.addEventListener('pointermove', ev => {
    if (drag) { const dx = ev.clientX - drag.x, dy = ev.clientY - drag.y; if (Math.abs(dx) + Math.abs(dy) > 6) { drag.moved = true; cam.auto = false; } if (drag.moved) { cam.az = drag.az - dx * 0.006; if (ev.pointerType !== 'touch') cam.pol = clamp(drag.pol - dy * 0.004, 0.35, 1.25); } return; }
    if (!G.board) return; const p = padAt(ev); hoverPad = p && !p.tower ? p : null; el.style.cursor = hoverPad ? 'pointer' : 'grab';
    if (hoverPad) { const rg = TOWERS[G.selected].range * (hoverPad.roof ? 1.2 : 1); rangeRing.visible = true; rangeRing.scale.setScalar(rg); rangeRing.position.set(hoverPad.x, hoverPad.y + 1.5, hoverPad.z); } else rangeRing.visible = false;
  });
  const end = ev => { if (drag && !drag.moved && G.board && !G.over) { const p = padAt(ev); if (p && !p.tower) { G.interacted = true; if (!build(p, G.selected)) banner('Not enough petty cash for a ' + TOWERS[G.selected].name); } } drag = null; };
  el.addEventListener('pointerup', end); el.addEventListener('pointercancel', () => { drag = null; }); el.addEventListener('pointerleave', () => { rangeRing.visible = false; hoverPad = null; });

  // ------------------------------------------------------------------ boot + loop
  const BOARDS = [['baker-street', '221B Baker St, London', 'London'], ['painted-ladies', 'Painted Ladies, San Francisco', 'San Francisco']];
  function load(slug) { if (G.boards[slug]) return Promise.resolve(G.boards[slug]); return fetch('maps/' + slug + '.json').then(r => { if (!r.ok) throw new Error('map ' + r.status); return r.json(); }).then(d => (G.boards[slug] = buildBoard(d))); }
  function show(slug) { for (const b of $('poc-boards').children) b.setAttribute('aria-pressed', b.dataset.s === slug); return load(slug).then(reset).catch(() => banner('Could not load that map.')); }
  for (const [slug, name, short] of BOARDS) { const b = document.createElement('button'); b.type = 'button'; b.dataset.s = slug; b.innerHTML = '<span class="poc-full">' + name + '</span><span class="poc-short">' + short + '</span>'; b.addEventListener('click', () => { cam.auto = false; show(slug); }); $('poc-boards').appendChild(b); }
  let visible = true; if (window.IntersectionObserver) new IntersectionObserver(es => { visible = es[0].isIntersecting; }).observe(stage);
  let last = performance.now();
  function frame(now) {
    requestAnimationFrame(frame); const raw = Math.min(0.05, (now - last) / 1000); last = now; if (!visible || document.hidden || !G.board) return;
    if (!paused) { for (let i = 0; i < G.speed; i++) step(raw); if (cam.auto) cam.az += raw * 0.035; if (bannerT > 0) { bannerT -= raw; if (bannerT <= 0) bannerEl.classList.remove('is-on'); } }
    cam.dist = lerp(cam.dist, cam.R * (cam.k || 3.05) * (cam.zoom || 1), 0.12); placeCamera();
    G.board.homeTag.position.y = 36 + Math.sin(now / 420) * 1.5;
    for (const p of G.board.pads) if (!p.tower) { const s = 1 + Math.sin(now / 300 + p.x) * 0.06 + (p === hoverPad ? 0.25 : 0); p.ring.scale.setScalar(s); }
    updateBubbles(raw); renderer.render(scene, camera);
  }
  resize(); placeCamera();
  (document.fonts && document.fonts.load ? document.fonts.load('700 34px "Barlow Condensed"').catch(() => {}) : Promise.resolve()).then(() => show(BOARDS[0][0])).then(() => { stage.classList.add('is-ready'); requestAnimationFrame(frame); });
  window.MapTD = { G, cam, show };
})();
