# Map TD plan

**Status: awaiting owner approval (round 7, 2026-11-30).** Review page with the playable sample and the decision form: https://claude.ai/artifact/1Kx5eWKeDAzAqK64LzcPAz (source in `poc/`). The owner's picks are stored in that page's database at `review/decisions` (`picks` holds only the choices that differ from the recommendation; `summary` is the readable version). Read them before starting milestone 1 and record them in the tables below.

## Owner requirements (fixed, not up for decision)

- Runs in the browser with three.js, and is **mobile friendly**: touch controls, portrait layout and a phone frame-rate budget from the first milestone.
- Works for **any two addresses**, as two players or as one player against a computer-run second address.
- **Map-realistic movement.** Anything on feet or wheels moves only along the real street and footpath network and crosses water only on real bridges. Fliers travel in a straight line. Nothing is placed or routed on water.
- All sprites, models and maps are generated (free map data, Blender scripts). No bought assets.
- It must be fun, with absurdity built into the cast and goals.
- The owner wants **options to choose from**, not a single proposal: casts, looks, playstyles and attack styles are presented as alternatives.
- Sample locations: Amsterdam (owner's base), San Francisco, London.
- **Placement and navigation must be obvious on a phone.** The owner's first play-test took five minutes to work out how to place a defender and he could not move around the map. Treat the control scheme below as a requirement, and re-test it on every milestone.
- Design decisions should be grounded in the market benchmark (`docs/research/td-benchmark.md`); keep it updated when new evidence arrives.
- **It must be an actual map** (owner, round 4): a continuous, zoomable, pannable map of the city, not an isolated disc. Both houses are on the same map and the player can see either or both. The rest of the city loads as you move.
- **Top-down by default**, so buildings never hide units. A tilted 3D view is optional.
- **Building: tap the spot, then choose** (owner, round 8, replaces the round 4 one-tap rule): tapping a build spot opens a menu at that spot with what can be built there; tapping a choice builds it. No tray, no confirm step. The round 6 house-to-house sample still has the older always-selected tray.
- **It must look like the place, in the toy style** (owner, round 6): the owner disliked the realistic "Amsterdam colours" palette and asked for the toy colours of the first sample back, seen top-down, with the houses in the colours of the city (Amsterdam brick). Building character is chosen per city; the ground, water and street colours stay toy.
- **Instantly playable** (owner, round 7): the game must be playable in a few taps and hook at once. It opens on a campaign level, not an address form: Level 1 is Amsterdam Centraal Station, introduced by a 15 second Blender-animated film of the cast arriving (realistic set, synthesised sound, the station front as it is today), and the job is to defend the first canal ring. Entering an address is optional and comes later. Campaign levels use the tilted 3D view.
- **Units march from one house to the other** (owner, round 6): everything that attacks a house sets off from the opponent's house and travels the real route between them. Nothing appears at the edge of a zone.
- **Story-driven and specific to Amsterdam** (owner, round 8): the player is a named character defending the city, the campaign moves through real places with their real culture and history, the crowd breaks out further each level and the map pulls back with it. Level 1 is a short intro on the station square with only a few build spots. The owner suggested De Wallen as Level 2. Who the character is and the shape of the campaign are pending decisions 0a and 0b.

## Direction since round 9: a short story, silly to serious (owner)

The owner wants the game to be a short, complete story, not an open-ended two-address battler: it must look like a mindless phone game, and by the end be a heartfelt story with a lesson (visitors are annoying and too many, and they also pay for the city; a city that walls itself off destroys itself). Owner constraints: at most 15 minutes in total; Level 1 is a small tutorial; **a film opens every chapter and moves the story on** (round 10); the lead is **a grumpy old woman who stays herself** and is introduced in chapter 1, **gives the player the instructions** and carries the narrative from day to day (round 10: no Night Watch costume, the owner found it unrealistic); the player cannot fail out of the story; every level has its own specific job (the preacher at the station, coffee shops, holiday lets with several doors at once, bridges); money has a source in the story; levels can be quick, since it is more story than game; the **last screen states real facts** about what visitors pay; map views should be north up and zoomed out enough to recognise the neighbourhood. The story below is on the review page (Story tab) and is **pending the owner's lock** (decisions S1 to S6). Do not build the playable days 2 to 7 before it is locked. The films were made in round 10 at the owner's request.

- **Screenplay:** `docs/story/screenplay.md` (cast, rules for every film, shot tables with the caption lines, sound cue format). Lines, names and day cards are HTML captions, never in the picture.
- **Shape:** one week, about ten minutes. Monday the station (place, 0:45), Tuesday De Wallen at night (keep visitors out of three coffee shops, 1:15), Wednesday the Jordaan (holiday-let key boxes at many doors, 1:15), Thursday the canal ring (no defenders, timing drawbridges, 1:15), Friday back at the station (the only menu item is free: blow the bridge; refusing is noticed, 0:45), Saturday (a 35 second film, no play, no words, no music), Sunday (a plank, a herring on the house, then the game reversed and a bridge fund, 1:00).
- **Two numbers:** Peace and quiet starts at 20% and only rises (the score; at 100% it is the punchline). The till holds every euro, and every euro comes from a visitor (herring sold, tourist tax per train), labelled on each coin from Monday. Playing well starves the till.
- **Cast:** Greet (working name; the guide; her prop of the day shows the escalation: shopping bag, thermos, broom, hi-vis vest and megaphone, hard hat), Henk (her husband, the herring cart: first thing placed, last thing reopened), Koos (houseboat neighbour; always the next bigger idea), the girl with the red suitcase (in every film and level, always cut off mid-sentence; the last visitor), the preacher (says the moral on Monday as a gag; alone on Saturday), the heron (silent, in every film).
- **Last screen:** the player's own two counts, then real figures. Verified on 2 Dec 2026: 22.9 million tourist nights in 2024 against the city's limit of 20 million; tourist tax budgeted at 265.7 million euros for 2025 (about 3% of a budget of roughly 8.1 billion, about 280 euros per resident; Amsterdam collects about 42% of all Dutch tourist tax); about 10% of city jobs (a 2017 study, the softest figure); about 850 bridges and 200 km of quay wall to rebuild; the toll privilege of 27 October 1275.
- **Style rule, "same toys, real light":** colour, bounce, slogans, music, camera height and light each step down one notch per day and return from the first coin. Speech is synthesised toy babble; the words are captions.
- **No shipped trademark:** holiday lets are "holiday lets" or "key boxes", never a brand.
- **House against house** (rounds 1 to 6) is parked; decision S6 says whether it returns after the story as "your own street".
- **Files:** films `poc/media/film_<n>_<day>.mp4` from `tools/blender/cutscene/film_<n>.py`, shared cast and sets in `story_cast.py` and `story_sets.py`, sound from `tools/audio/story_sfx.py` and `tools/audio/cues/`. Storyboard images in `poc/story/`: `plate_<day>.jpg` and `map_week.jpg` are mock-ups made by `tools/storyboard-plates.mjs` on the real map (north up); `sb_*.jpg` are Blender frames from `tools/blender/cutscene/storyboard.py`; locators, cast portraits and `colour_script.jpg` come from `tools/hero-cards.py`.

## Concept

Two players each enter a street address. Each address becomes a 400 m diorama of the real block. Nuisances come down the real streets, canals and sky to your home; you place defenders to stop them and send nuisances at the other home. First home to reach zero loses.

## Core loop

- A build currency buys defenders. Kills and wave bonuses pay it out.
- **Sending** nuisances costs currency and permanently raises income. A leak pays the victim catch-up currency to limit snowballing.
- **Petty Moves** are active abilities on their own cooldown meter, separate from currency.
- Match: real time, about 12 escalating rounds, hard cap at 8 minutes, then sudden death. No draws. Rematch keeps the room.
- **Home Field rating:** each board is scored by bot matches; the easier board starts with less currency.

## Map and rendering (round 4, implemented in the prototype)

- **Engine:** MapLibre GL JS draws the map from OpenFreeMap vector tiles with our own style. The game is drawn on top through GeoJSON sources (units, defenders, build spots, lanes, ranges). three.js is reserved for 3D characters and effects in the tilted view via a MapLibre custom layer; top-down uses sprites rendered from the Blender models.
- **Live versus baked tiles:** the real game streams tiles live. The published review page cannot make requests, so `tools/bake-tiles.mjs` bakes a slice (base64 PBF in `.txt`, plus label fonts) that the prototype reads through a MapLibre custom protocol. `poc/plan.html?live=1` on a local server streams live instead.
- **Two sources:** a coarse "city" source (lowest zoom, wide area) for context when zoomed out, and a detail source around the houses. The detail tiles are re-encoded with a per-building variation index (`v`) for roof colours and a generated `tree` layer along the waterside.
- **Toy palette, per-city houses:** `LOOKS.toy` in `poc/poc.js` is the default: soft green ground, bright blue water, slate streets with white names and yellow centre dashes, a drop shadow under buildings for depth from straight above. Only the building colours (`b`, five variations picked by the baked `v` index) change per city; Amsterdam uses brick reds and browns.
- **Zones and the march:** each house has a 200 m radius defense zone baked by `tools/bake-map.mjs` (street graph, waterways, build spots). `tools/bake-link.mjs` bakes the real routes between the two houses from the street tiles (a shortest street route, a main-road route, a footpath route, an alternative, and a canal route when one exists). Units spawn at the other house, travel a route at 7x speed until it crosses the zone edge, then fight at normal speed. Build spots exist only inside the zone. The lanes of a zone are simply the last stretch of each route.
- **Readability:** every unit and defender sits on a round token (white, coloured ring) so it reads on any palette from straight above; health bars sit under the token.
- **To do for canal houses in 3D view:** MapLibre extrusions are plain boxes. Replace them near the houses with a three.js layer that gives narrow lots gabled fronts (step, neck and bell gables), brick walls with white trim, and dark roofs.

## Campaign levels (round 7; Level 1 reshaped and the story added in round 8)

- **Level 1 is now the station square** (`tools/levels/centraal.json`): two real streets off the square, the Damrak and the Zeedijk, five build spots (`pads.max` in the spec thins them), four waves, about two minutes. Herring Cart, Stroopwafel Stand and Bike Bell are available; the Cheese Catapult is shown locked. The Zeedijk is the way into De Wallen, so the level ends pointing at Level 2. The round 7 level described below (three bridges over the Singel, boats, six waves) is kept as `tools/levels/singel.json` / `poc/maps/level-singel.json` for later in the campaign.
- **Build menu:** tap a + and a menu opens at the spot with each defender's picture, one line on what it does, and its price. Tap one to build; Undo refunds. Tapping a defender opens Upgrade and Sell.
- **Narrator:** a character introduces the level and reacts to waves, leaks, the win and the loss. `HEROES` in `poc/level1.js` holds the lines for all four candidates so the owner can hear each (`window.TouristSeason.setHero`). The film does not yet show the character.
- **Story (proposed, pending the owner's picks):** premise: Amsterdam has been defended for 750 years by walls, water and the civic guard of the Night Watch; now the invaders arrive by train. Hero candidates: Captain of the Day Watch (recommended; `tools/blender/packs/tourist_heroes.py`), Oma Truus, Kapitein Henk on his houseboat, the Heron. Campaign shapes: The Breakout (recommended; station square, De Wallen, Dam Square, the Singel, Nine Streets and Jordaan, the canal ring, Museumplein, the night shift, King's Day), The Rings (fall back through the city's historical defence lines out to the Defence Line of Amsterdam), A Year in Amsterdam (levels are dates). House against house opens after Level 3. Level scores are the three crosses of the city arms. De Wallen is shown as the old neighbourhood it is; nothing explicit.

- **Data:** `tools/levels/<slug>.json` names a landmark, a start point, goal points and an optional boat route. `tools/bake-level.mjs` (shares `tools/lib/tilegraph.mjs` with `bake-link`) routes each lane over the real street graph, routes boats over the waterway graph, places build spots beside the lanes and on the quays (never on water or in a street), and fits an oriented box to the landmark building so the game knows where its front is. Output: `poc/maps/level-<slug>.json`. `tests/level.test.ts` checks it.
- **Level 1, Centraal Station:** visitors leave the station and walk to three real bridges over the Singel, the first canal ring (Torensluis via the Nieuwendijk, Haarlemmersluis via Prins Hendrikkade, Raadhuisstraat via the Damrak and Dam). Boats sail the Singel itself; gulls fly straight. Six waves; a visitor who crosses a bridge costs peace and quiet. Routes open one at a time so the first wave is simple.
- **Two samples on the review page** (owner, round 7): Level 1 is added as a new sample; the round 6 house-to-house sample (`poc/poc.js`) stays on the page unchanged and is paused while Level 1 fills the screen.
- **Flow (`poc/level1.js`):** poster with one Play button -> film (`poc/media/centraal_arrival.mp4`, captions and title are HTML, Skip button, four-still fallback if video cannot play) -> the camera pulls back from the station front to the level -> frozen until the first defender is placed (20 s cap). The map loads while the film plays.
- **3D view:** MapLibre pitch 50 to 56 degrees, building extrusions at 0.6 height so streets stay visible, routes drawn over the buildings, every piece a billboard sprite standing on a flat round base. The camera turn is chosen per screen shape so the station and all routes fill the free space. The station itself is a sprite rendered from the Blender model (`assets/sprites/places/centraal_station.png`) placed at the real front of the building.
- **Film:** `tools/blender/cutscene/centraal_arrival.py` (Cycles, CPU) and `tools/audio/centraal_arrival_sfx.py` (synthesised track). No text or logos baked into the picture.
- **Station on the map:** the same Blender model, rendered square-on from 35 degrees as a sprite (`assets/sprites/places/centraal_station.png`), stands in for the map's own grey blocks, which the level bake hides by feature id (`landmark.hide`, `keep`, `cover`). It is a flat picture facing the camera, so it only reads right from the front; a true 3D model in the map is the follow-up.

## Controls and onboarding (round 4 supersedes the two-tap scheme below where they differ)

**Round 8, Level 1:** tap a spot, a menu opens there, tap a choice (see Campaign levels). The scheme below is the round 4 one and still describes the house-to-house sample.

**Round 4 scheme, as implemented:**
- A defender is always selected in the bottom tray. Tapping a + builds it immediately. An Undo button gives a full refund; selling is also a full refund until the next wave starts, 70% after.
- Tapping a placed defender opens a small menu at it with Upgrade and Sell, one tap each.
- If two spots are under one finger, the tap zooms in instead of guessing.
- Time is frozen until the first build.
- Camera is a normal map: drag pans, pinch or wheel zooms, two fingers rotate; buttons jump to My house, Neighbor, or Both; N resets north; 3D view tilts. On a phone the embedded map is a preview and a tap opens the in-page full screen.
- A blue Send button sends a swarm at the neighbor and raises income per wave.

**Earlier scheme (round 3, kept for reference):**

**Building: one path only.**
1. Free build spots show a floating + that keeps a constant size on screen and stays visible through buildings.
2. Tap a +: the camera eases the spot into the clear, and a menu opens at the spot with every defender and its price. Unaffordable ones are greyed, not hidden.
3. Tap a defender: its range ring appears and one line says what it does. The button shows a tick.
4. Tap it again: built. Tap anywhere else: cancelled, nothing spent.
- A built defender opens the same menu with Upgrade and Sell, each also two taps.
- Selling refunds 100% until the next wave starts, 70% afterwards.
- If two spots are under one finger (closer than 44 px on screen), the tap zooms in instead of guessing.
- Game time runs at half speed while a menu is open (solo). PvP gets a build phase before wave 1 instead.

**Camera.**
- The opening view fits the whole board at any aspect ratio. Nothing requires rotating.
- One-finger drag pans. Pinch or wheel zooms toward the fingers or cursor. Double-tap or double-click zooms in a step. Two-finger twist, right-drag and the turn buttons rotate. A Home button re-frames.
- On a phone the embedded board is a preview; a tap opens the full-screen game so the page never fights the gestures.
- Taps move less than 10 px (touch) or 6 px (mouse). Hit areas are at least 44 px.

**First minute.**
- Time is frozen until the first defender is built. The only instruction is "Tap a + to build." Landmark pins and other labels stay hidden until then.
- The next wave is listed before it arrives ("Wave 2 in 8s: geese x8 via ..., gulls x2 by air") and can be started early for bonus cash.
- To build next (not in the prototype): a badge at each entrance with the next wave's icons, off-screen threat arrows, a tappable leak alert that jumps the camera, and teaching pan, upgrade, sending and Petty Moves each at the moment they first matter. A Skip button for the guided first match.

## Design rules from the benchmark

Full evidence and sources: `docs/research/td-benchmark.md` (all web evidence there is from search excerpts; treat figures as leads).

- **Few pieces, clear counters.** Four defender roles against five nuisance types. Each nuisance has one hard counter and one soft counter, shown as an icon in the wave preview. One new nuisance per round in the first match. Fliers are hittable by only some defenders.
- **Something to do between placements.** Two or three Petty Moves as large thumb-zone buttons from the first minute.
- **Readable units.** Distinct silhouettes and outlines, because a 3D diorama hides small units behind buildings.
- **Feedback on every action.** Build bounce, hit flash, coins flying to the counter, a distinct sound per defender, damage numbers on bosses only.
- **PvP economy.** Sending raises income; a leak pays the victim; cap the income gap; measure lead changes per match in bot runs. Start send income conservative.
- **Short matches.** Keep the 8-minute cap but tune so most end in 5 to 6 minutes.
- **Friend play.** Join by link that does not expire quickly, rematch in the same room, four to six canned taunts with a mute, one-tap peek at the other board, the other home's health always visible.
- **Fairness.** Friend matches always give both players the same toolbox. Progression is sideways only (casts, looks, taunts), never power. No energy timers, no forced ads.
- **Replay hook is the address.** "Try your friend's street", a featured address of the day and a shareable result card, rather than unlock grinds.

## Movement networks (from the real map)

| Network | Source | Who uses it |
|---|---|---|
| Streets | `transportation` classes A/B/C/S, split at crossings, bridges kept as bridges | Walkers, tanks, bosses, vehicles |
| Footpaths | class F (paths, sidewalks, footbridges) | Small units as shortcuts |
| Waterways | `waterway` canal and river centre lines | Boats: sail to the quay nearest the home, then passengers walk the streets |
| Air | none | Fliers: straight line from the other house to the home; only some defenders can hit them |

Invariant, enforced by `tests/board.test.ts`: no street edge is over water unless it is a bridge. Defender pads and trees are never placed on water.

## The cast to build first: Tourist Season

The owner chose the Amsterdam tourist-invasion cast. The full roster (36 visitors, 31 locals, 10 moves, 13 map-place rules, with a starred launch set of 6 locals, 9 visitors and 3 moves) is in `docs/cast/tourist-season.md`, generated from `tools/roster-tourist-season.py`. Models (`assets/models/tourist`), sprites (`assets/sprites/tourist`) and design sheets (`assets/renders/sheet_tourist*.png`) for the roster are built by `tools/blender/packs/tourist*.py`. The roster generator counts a character as designed when its sprite exists, and the review page shows that sprite beside the character. Health is Peace and Quiet, money is Tips, and losing turns your house into a souvenir shop. Tone rules: visitors are types of tourist, never nationalities; nothing set in the red-light district.

The roster goes beyond the nine archetypes below: several entries need new mechanics (drain-while-present, pack bonus, lure to a real pub or cheese shop, leader-and-followers, blocking a build spot, stealing money, defenders built on real bridges, canals and tram tracks). Scope them per the launch set first.

## Casts (same archetypes, different skins)

Archetypes: defenders `rapid`, `slow`, `knockback`, `sniper`; nuisances `swarm`, `walker`, `tank`, `flyer`, `boss`, plus `boat` where a board has waterways. A cast is nine or ten models plus names, quips and labels, so adding one costs art time only. Blender sources: `tools/blender/build_models.py` (HOA) and `tools/blender/packs/*.py`.

| Cast | Premise | Health / currency | Defenders | Nuisances |
|---|---|---|---|---|
| HOA Feud | Suburban grudge; lose and the house is listed for sale | Curb appeal / Petty cash | Flamingo Sentry, Sprinkler, Leaf-Blower Dad, Gnome Sniper | Geese, salesmen, Rogue Vacuum, gulls, HOA Inspector |
| Tourist Season | Locals defend their street from visitors (Amsterdam-flavoured) | Peace and quiet / Tip jar | Herring Cart, Stroopwafel Stand, Bike Bell, Cheese Catapult | Selfie tourists, stag party, beer bike, chip-stealing gull, Tour Guide |
| Return to Sender | Friends flood each other's homes with unwanted deliveries | Porch space / Store credit | Guard Chihuahua, Sticky Doormat, Mailbox Cannon, Doorbell Cam | Pizza mopeds, box couriers, giant parcel, delivery drone, Singing Gorilla |
| Critter Uprising | The animals want your bins (all ages) | Bin integrity / Birdseed | Scarecrow, Kiddie Pool, Rake Trap, Fence Cat | Squirrels, raccoons, cone tortoise, pigeons, Bin Bear |

Planned extras for version one regardless of cast: two more defenders and three more nuisances per the chosen scope, landmark rules (café, school, park, pub), combos (wet + zap, knockback into slow fields, rooftop range).

## Looks

Three palettes for the same real map, all implemented in the prototype (`LOOKS` in `poc/poc.js`): **Toy map** (owner's choice, round 6: toy colours with city-coloured houses), **Night**, **Paper map**. Top-down is the default view; a 3D tilt is optional. History: the first toy diorama was rejected as a pseudo map (a disc at an angle) but its colours were liked; the realistic "Amsterdam colours" palette of rounds 4 and 5 was rejected in round 6.

## Decisions (pending)

Big choices:

| # | Question | Options | Recommendation | Owner pick |
|---|---|---|---|---|
| 1 | Which cast ships first | HOA Feud, Tourist Season, Return to Sender, Critter Uprising | Tourist Season | **Tourist Season, Amsterdam-themed (owner, 2026-11-30, said in chat)** |
| 2 | Map colours | Toy map, Night, Paper map | Toy map | **Toy map, top-down, houses in Amsterdam colours (owner, 2026-11-30, said in chat)** |
| 3 | How players differ | Households (shared core + signature defender, move and passive each), One toolbox, Draft each match, Collect and bring eight | Households | pending |
| 4 | How you attack (multi) | Send menu, Petty Moves, Wave designer, Steerable mascot | Send menu + Petty Moves | pending |
| 5 | Waterways | Boats on real waterways, or streets and sky only | Boats | pending |

Smaller choices:

| # | Question | Recommendation | Owner pick |
|---|---|---|---|
| S1 | How it ends | Silence then the first herring / stop on the silence / keep it light | Silence then the first herring | pending |
| S2 | The step too far | Blow the bridges / open the sluices / close the station | Blow the bridges (owner's idea) | pending |
| S3 | Her name | Greet / Bep / Tante Sjaan / Nel / Truus (the lead herself is decided: a grumpy old woman who stays herself) | Greet | pending |
| S4 | Can a level be lost | No / yes with instant restart / classic | No | pending |
| S5 | The girl's last line | herring and her oma / "where am I" / silent | herring and her oma | pending |
| S6 | After the story | Your own street / nothing / calendar events | Your own street | pending |
| 6 | After Level 1 | Decided by the owner (round 8): a story-driven Amsterdam campaign. Open: how levels are introduced (a film per act with stills per level, recommended; a film for every level; no more films) | Amsterdam campaign |
| 6b | Houses far apart | Decided by the owner: one real map, units march the real route from house to house. Open: what to do beyond walking distance. Recommendation: march the whole way up to about 10 km, otherwise cross by coach or plane in a straight line and walk the real streets from the nearest main road (alternatives: always march the full route; same city only) | pending |
| 7 | Match format | Real time, 8-minute cap, sudden death | pending |
| 8 | Uneven maps | Home Field handicap from bot matches | pending |
| 9 | Placement | Generated lawn and rooftop pads, never on water | pending |
| 10 | First solo mode | Computer neighbor at a second address | pending |
| 11 | Connection | Cloudflare Worker + Durable Object room (needs owner's account and API token) | pending |
| 12 | Address privacy | Player chooses per match: exact or snapped to nearest corner; share cards always snapped; nothing stored | pending |
| 13 | Scope | Tight: one cast, 6 defenders, 8 nuisances, 3 Petty Moves | pending |
| 14 | Name | Tourist Season (alternatives: Doe Normaal, Gracht Expectations, keep Map TD) | pending |

## Technical plan

| Part | Choice | Notes |
|---|---|---|
| Client | TypeScript, Vite, MapLibre GL JS for the map, three.js for 3D characters in the tilted view | Phone first. The prototype's round 4 scheme carries over (see Map and rendering, Controls and onboarding). |
| Map data | OpenFreeMap vector tiles (OpenMapTiles schema), streamed live by MapLibre | No key. The zone graph (streets, waterways, build spots) is decoded from the z14 tiles with `@mapbox/vector-tile` + `pbf`. Proven in `tools/bake-map.mjs`; port to `src/board` so it runs in the browser. Fallback host: VersaTiles (different schema). Gap-fill for missing buildings: Overture PMTiles or procedural lots. |
| Geocoding | Photon | `photon.komoot.io` verified reachable (it dropped some connections during testing, so keep a fallback); research suggests `geocode.versatiles.org` as primary with published limits (unverified from here). Nominatim only on submit, never for type-ahead. |
| Pathfinding | Client-side on the board graphs | Dijkstra/A*; boards have a few hundred nodes. Blocking a street reroutes units. |
| Simulation | Deterministic fixed-step sim in `src/sim`, no rendering imports | Enables headless tests and bot-versus-bot balance runs. |
| Multiplayer | Each client authoritative for its own board; room server relays sends, clock, summaries and keeps a reconnect log | One Cloudflare Worker serving the static build plus a SQLite-backed Durable Object per room with hibernating WebSockets (`partyserver`/`partysocket`). Fallback: Trystero P2P on static hosting. |
| Board snapshots | Host builds the board, room stores the snapshot (KV) | Both players load the identical map even if tiles update. |
| Assets | Blender Python (`bpy` wheel, headless Cycles) -> GLB + sprite PNGs | GLBs load in three.js directly; the prototype already swaps casts at runtime. Sounds synthesised with WebAudio. |
| Tests | Vitest (sim, board invariants), Playwright smoke at phone and desktop sizes, bot balance harness | Run in CI on every push. |

## Milestones

1. **Any address becomes a board.** Geocode search, tile fetch in browser, street and waterway graphs (crossing split, chord clip, T-snap, bridge detection), lanes, pads, landmarks, thin-data fallback, attribution, touch camera. Acceptance: 50 addresses across continents bake without error and pass the connectivity and water invariants; board renders in the real client on phone and desktop sizes.
2. **Solo game is fun.** Sim core, defenders, nuisances including fliers and boats with the counter rules above, guided first match, entrance badges and off-screen arrows, economy, Petty Moves, HUD. Acceptance: headless sim tests; a scripted Playwright run at phone size places a defender in three taps and completes a solo match; a full solo match on desktop.
3. **The neighbor fights back.** Bot opponent with send logic and personalities, sending economy, Home Field rating from bot matches. Acceptance: bot-versus-bot win rates within 45-55% across 20 board pairs after handicap.
4. **Play a friend by link.** Room server, share link, opponent board view, taunts, reconnect, rematch. Acceptance: two browsers complete a match including a forced disconnect. Needs the owner's Cloudflare token.
5. **Content and polish.** Final Blender models and sprites for the chosen cast, sound, share card, first-match tutorial.
6. **Ship.** Public deploy, performance budget on mid-range phones, credits.

Each milestone ends with a playable link for the owner.

## Research notes (2026-11-30)

Gathered by web research; several vendor sites could not be opened from the build environment, so limits marked "unverified" came from documentation repositories or search excerpts. Re-check each when wiring it in.

- **Map:** OpenFreeMap: no key, no stated request limit (verified reachable; tiles decoded for three cities). Overpass public instances discourage app backends, were refusing connections on this date, and require a Referer from browsers. Nominatim: 1 request/s, type-ahead forbidden (unverified text). Attribution for games may sit in a HUD corner, menu or credits.
- **Hosting (Cloudflare, from docs source):** Durable Objects on the free plan (SQLite backend), 100k requests/day, 13,000 GB-s/day; inbound WebSocket messages bill 20:1; free limits fail hard until 00:00 UTC. Estimated capacity about 85 twenty-minute matches/day. KV free: 100k reads, 1k writes per day.
- **P2P:** Trystero is maintained; its docs put TURN-less failure at 10-15%. PeerJS cloud signalling has open reliability reports.
- **Design patterns:** send-raises-income (Bloons TD Battles 2), separate aggression currency and leak catch-up (Legion TD 2), escalating clock with forced tiebreak (Clash Royale), abilities on their own resource (Siege of Centauri), mutable taunts, copyable result card (Wordle), instant join by link.
- **Precedents:** MapsTD (2012, Google Maps), Infection Free Zone (2024, "your hometown" hook), Cordonfall and KAIJUMIETZ (OpenStreetMap-based, status unverified). Common criticism: concept strong, content thin. None found that is neighbor-versus-neighbor PvP comedy.

## Risks

- Thin or missing map data: procedural fallback and a content floor.
- Unfair boards: Home Field rating.
- Free services change terms: one swappable map module, fallback host, cached snapshots.
- Novelty fades: casts, landmark rules, playstyles, Petty Moves.
- Address privacy: no storage, snap-to-corner option.
- Phone performance: merged building geometry, instanced props, one ground texture; budget checked every milestone.
