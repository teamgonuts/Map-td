// App shell: proves the toolchain end to end (Vite + TypeScript + three + a Blender-built GLB).
// The game itself is built milestone by milestone per docs/PLAN.md.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import flamingoUrl from '../assets/models/flamingo_sentry.glb?url';

const host = document.getElementById('app')!;
const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
host.appendChild(renderer.domElement);

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(35, 1, 0.1, 100);
camera.position.set(4, 3, 6);
camera.lookAt(0, 1, 0);
scene.add(new THREE.HemisphereLight(0xffffff, 0x9fb38a, 2));
const sun = new THREE.DirectionalLight(0xffe9c4, 2.5);
sun.position.set(-3, 5, 2);
scene.add(sun);

let model: THREE.Object3D | null = null;
new GLTFLoader().load(flamingoUrl, (gltf) => {
  model = gltf.scene;
  scene.add(model);
});

function resize(): void {
  const w = host.clientWidth, h = host.clientHeight;
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
}
window.addEventListener('resize', resize);
resize();

renderer.setAnimationLoop((t) => {
  if (model) model.rotation.y = t / 1500;
  renderer.render(scene, camera);
});
