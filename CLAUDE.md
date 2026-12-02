# Map TD: notes for coding agents

Browser tower defense on real street maps (three.js + TypeScript + Vite). Read `docs/PLAN.md` first: it holds the design, the milestone order and the decisions the owner has or has not approved. Do not start a milestone whose decisions are still marked pending.

## Commands
- `npm test`, `npm run typecheck`, `npm run build` must pass before every commit.
- `npm run poc` serves the prototype (`poc/plan.html`). The page has tabs that follow the hash (`#story`, `#play`, `#decide`, `#cast`, `#build`); the playable samples are under `#play`. It loads MapLibre GL JS 4.7.1 from a CDN; in a sandbox, intercept that request and serve `maplibre-gl@4.7.1/dist/maplibre-gl.js` locally. Add `?live=1` to stream tiles live instead of the baked slice. `poc/models` and `poc/sprites` are symlinks into `assets/`.
- `npm run bake-tiles -- poc <detail bbox> 11 14 <wide bbox>` bakes the map slice the published review page uses (`poc/tiles`, `poc/fonts`). The page host serves `.txt`, `.json` and images but not `.pbf` or `.glb`, hence base64 `.txt` tiles (and `tools/glb-to-gltf-json.mjs` if models are ever published).
- `npm run bake-level -- <slug>` bakes a campaign level from `tools/levels/<slug>.json` (routes, boat route, build spots, landmark front) into `poc/maps/level-<slug>.json`. `centraal` is Level 1 (the station square); `singel` is the larger level kept for later. `python3 tools/hero-cards.py` (needs Pillow) makes the hero cards for the review page; `python tools/blender/packs/tourist_heroes.py` builds the Day Watch captain.
- Level 1 film: `python tools/blender/cutscene/centraal_arrival.py render --out <scratch dir>` (then `encode --audio <wav>`, `stills`, `assets`; about 50 minutes on 4 cores) and `python tools/audio/centraal_arrival_sfx.py <wav>`. It writes `poc/media/*`, `assets/models/places/centraal_station.glb` and `assets/sprites/places/centraal_station.png` (the station drawn on the level map).
- Chapter films (one per day, shot lists in `docs/story/screenplay.md`): `python tools/blender/cutscene/film_<n>.py --out <scratch dir> render` then `encode` (frames are resumable; `status` lists what is final; 1 to 2 hours per film on 4 cores, so run them detached and one at a time). Then `python3 tools/score-films.py --scratch <dir> [1b 2 … 7]` adds the synthesised sound from `tools/audio/cues/film_<n>.json` and joins Monday's two halves, and `python3 tools/film-captions.py` rewrites `poc/media/captions.js`. An `encode` writes a silent file, so always re-score after it.
- `npm run bake-link -- <slugA> <slugB>` bakes the real street, footpath and canal routes between two baked houses (`poc/maps/link-<A>-<B>.json`).
- `npm run bake-map -- <slug> <lat> <lon> <radius> "<label>"` fetches OpenFreeMap tiles. Node's fetch needs `NODE_USE_ENV_PROXY=1` behind the cloud proxy (the npm script sets it).
- Blender: `pip install bpy==5.3.0` into a venv outside the repo (Python 3.13), then `python tools/blender/build_models.py`, `python tools/blender/render_sheet.py`, and `python tools/blender/packs/<pack>.py` for the themed casts (models in `assets/models/<pack>/`, named `<archetype>_<name>.glb`). Cycles on CPU works headless; no GPU or desktop Blender needed.

## Cloud environment
The `map-td` environment allows `tiles.openfreemap.org`, `photon.komoot.io`, `nominatim.openstreetmap.org`, `overpass-api.de`, `overpass.kumi.systems`. Overpass refused connections on 2026-11-30 and its operators discourage app backends: do not build on it.

## Owner requirements (do not trade away)
- Mobile friendly: every feature must work with touch at phone width; test at 390 px wide as well as desktop.
- Map-realistic movement: ground units only on the real street/footpath graph, water crossed only on bridges, nothing placed on water; fliers go straight; boats only on the waterway graph. `tests/board.test.ts` enforces the water invariant on baked boards.
- Present real alternatives when a design choice is open; the owner wants options, not one proposal.
- A real map: continuous, zoomable, both houses on it, top-down by default. Toy colours (`LOOKS.toy`) with the houses in the colours of the city; the owner rejected a realistic city palette. See `docs/PLAN.md` (Map and rendering).
- Instantly playable: the game opens on a campaign level (Level 1, Centraal Station: `poc/level1.js`, `tools/bake-level.mjs`) behind one Play button and a short Blender film. An address is never required to start. Campaign levels use the tilted 3D view.
- Building: tap the build spot, then choose from the menu that opens at that spot (owner, round 8; this replaced one-tap building with an always-selected tray, which only the older house-to-house sample `poc/poc.js` still has).
- A short story, silly to serious (owner, rounds 9 and 10): it starts as a silly tourist-swatting game and ends serious and heartfelt; the lesson is that visitors are too many and annoying and also pay for the city. At most 15 minutes in total (the current plan is about ten: one week, a level of about a minute per day), a tutorial-sized first level, a film before every day, a different job in every level, nobody fails out of the story, and the money has a source in the story. The guide is a grumpy old woman (working name Greet) who stays herself, is introduced on day one, gives the player the instructions and carries the story; no costume or uniform. The last screen shows real, sourced figures. Story map views are north up and zoomed out enough to recognise the neighbourhood. The story is in `docs/PLAN.md` and `docs/story/screenplay.md`, and on the review page's Story tab; it is pending the owner's lock (S1 to S6). House against house is parked.
- Units march from the opponent's house to yours along the real route between the houses (`tools/bake-link.mjs`). Nothing spawns at the edge of a zone.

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
- The tiles merge every building of one height and colour in a tile into one feature. A landmark's map blocks can only be hidden by feature id, whole: `tools/bake-level.mjs` bakes `landmark.hide`, hands the displaced neighbours back as `landmark.keep`, and paints `landmark.cover` over low roofs that share a feature with hundreds of other buildings.
