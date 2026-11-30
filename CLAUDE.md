# Map TD: notes for coding agents

Browser tower defense on real street maps (three.js + TypeScript + Vite). Read `docs/PLAN.md` first: it holds the design, the milestone order and the decisions the owner has or has not approved. Do not start a milestone whose decisions are still marked pending.

## Commands
- `npm test`, `npm run typecheck`, `npm run build` must pass before every commit.
- `npm run poc` serves the prototype (`poc/plan.html`). It loads three.js r128 from a CDN; in a sandbox, intercept that request and serve `three@0.128.0` locally.
- `npm run bake-map -- <slug> <lat> <lon> <radius> "<label>"` fetches OpenFreeMap tiles. Node's fetch needs `NODE_USE_ENV_PROXY=1` behind the cloud proxy (the npm script sets it).
- Blender: `pip install bpy==5.3.0` into a venv outside the repo (Python 3.13), then `python tools/blender/build_models.py` and `python tools/blender/render_sheet.py`. Cycles on CPU works headless; no GPU or desktop Blender needed.

## Cloud environment
The `map-td` environment allows `tiles.openfreemap.org`, `photon.komoot.io`, `nominatim.openstreetmap.org`, `overpass-api.de`, `overpass.kumi.systems`. Overpass refused connections on 2026-11-30 and its operators discourage app backends: do not build on it.

## Conventions
- Units are metres. Board data: +x east, +y north. Render world: +x east, -z north, +y up.
- Game simulation must be deterministic: fixed timestep, seeded RNG, no `Math.random` or wall-clock time inside `src/sim`. Rendering reads sim state and never writes it.
- Each client is authoritative for its own board; cross-player traffic is small events only.
- All art and sound is generated in-repo (Blender scripts, synthesised audio). No third-party assets.
- No trademarks in shipped text: the vacuum unit is "Rogue Vacuum" (some early renders say "Roomba"; regenerate before shipping).
- Never store or log street addresses. Persist only rounded coordinates and map snapshots.
- Map attribution must stay visible in game: "© OpenStreetMap contributors" plus "OpenFreeMap © OpenMapTiles".

## Known map-data gotchas (already handled in `tools/bake-map.mjs`, keep them handled)
- Vector tiles drop the shared vertex where two straight streets cross: split segments at every crossing.
- Long straight streets can cross the board with both endpoints outside it: clip chords, do not test endpoints.
- Features are clipped per tile with a buffer: clip to the exact tile rectangle before stitching.
- Some cities map sidewalks as separate footpaths: treat class `F` as walkable shortcuts, not streets.
