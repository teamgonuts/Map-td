# Map TD

Neighbor-versus-neighbor tower defense on real street maps, in the browser and on phones. Type two addresses; each becomes a 3D diorama of the real block; defend your home and send nuisances at theirs. Walkers keep to real streets and bridges, boats to real canals, fliers go straight.

**Status:** plan and playable look-and-feel prototype are done and waiting on approval. See [docs/PLAN.md](docs/PLAN.md).

## Layout

| Path | What |
|---|---|
| `poc/` | Playable prototype and the review page (`plan.html`, `poc.js`, baked maps). Throwaway code, three.js r128 global build. |
| `src/` | The real game (TypeScript, three.js, Vite). Currently an app shell plus board types. |
| `tools/bake-map.mjs` | Address point -> board JSON from OpenFreeMap vector tiles. |
| `tools/bake-level.mjs` | Campaign level from `tools/levels/<slug>.json`: routes from a landmark to goal bridges, boat route, build spots. |
| `tools/bake-link.mjs` | Real street, footpath and canal routes between two baked houses (units march along them). |
| `tools/blender/` | Headless Blender scripts: models (`.glb`) and sprite renders; `packs/` holds the themed casts. |
| `assets/` | Generated models, sprites and renders. |
| `tests/` | Vitest suites. |
| `docs/PLAN.md` | Game design, technical plan, milestones, open decisions. |

## Commands

```bash
npm install
npm run dev          # app shell
npm run poc          # playable prototype at http://localhost:5174/plan.html
npm test             # unit tests
npm run build        # typecheck + production build
npm run bake-map -- <slug> <lat> <lon> <radius-m> "<label>"   # writes poc/maps/<slug>.json
```

Blender assets: see `tools/blender/README.md`.

Map data © OpenStreetMap contributors, served by OpenFreeMap (© OpenMapTiles).
