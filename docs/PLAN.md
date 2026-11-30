# Map TD plan

**Status: awaiting owner approval (round 2, 2026-11-30).** Review page with the playable sample and the decision form: https://claude.ai/artifact/1Kx5eWKeDAzAqK64LzcPAz (source in `poc/`). The owner's picks are stored in that page's database at `review/decisions` (`picks` holds only the choices that differ from the recommendation; `summary` is the readable version). Read them before starting milestone 1 and record them in the tables below.

## Owner requirements (fixed, not up for decision)

- Runs in the browser with three.js, and is **mobile friendly**: touch controls, portrait layout and a phone frame-rate budget from the first milestone.
- Works for **any two addresses**, as two players or as one player against a computer-run second address.
- **Map-realistic movement.** Anything on feet or wheels moves only along the real street and footpath network and crosses water only on real bridges. Fliers travel in a straight line. Nothing is placed or routed on water.
- All sprites, models and maps are generated (free map data, Blender scripts). No bought assets.
- It must be fun, with absurdity built into the cast and goals.
- The owner wants **options to choose from**, not a single proposal: casts, looks, playstyles and attack styles are presented as alternatives.
- Sample locations: Amsterdam (owner's base), San Francisco, London.

## Concept

Two players each enter a street address. Each address becomes a 400 m diorama of the real block. Nuisances come down the real streets, canals and sky to your home; you place defenders to stop them and send nuisances at the other home. First home to reach zero loses.

## Core loop

- A build currency buys defenders. Kills and wave bonuses pay it out.
- **Sending** nuisances costs currency and permanently raises income. A leak pays the victim catch-up currency to limit snowballing.
- **Petty Moves** are active abilities on their own cooldown meter, separate from currency.
- Match: real time, about 12 escalating rounds, hard cap at 8 minutes, then sudden death. No draws. Rematch keeps the room.
- **Home Field rating:** each board is scored by bot matches; the easier board starts with less currency.

## Movement networks (from the real map)

| Network | Source | Who uses it |
|---|---|---|
| Streets | `transportation` classes A/B/C/S, split at crossings, bridges kept as bridges | Walkers, tanks, bosses, vehicles |
| Footpaths | class F (paths, sidewalks, footbridges) | Small units as shortcuts |
| Waterways | `waterway` canal and river centre lines | Boats: sail to the quay nearest the home, then passengers walk the streets |
| Air | none | Fliers: straight line from the rim to the home; only some defenders can hit them |

Invariant, enforced by `tests/board.test.ts`: no street edge is over water unless it is a bridge. Defender pads and trees are never placed on water.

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

Three art directions on the same data, all implemented in the prototype (`LOOKS` in `poc/poc.js`): **Toy diorama** (recommended), **Night shift**, **Paper map**.

## Decisions (pending)

Big choices:

| # | Question | Options | Recommendation | Owner pick |
|---|---|---|---|---|
| 1 | Which cast ships first | HOA Feud, Tourist Season, Return to Sender, Critter Uprising | HOA Feud | pending |
| 2 | Look | Toy diorama, Night shift, Paper map | Toy diorama | pending |
| 3 | How players differ | Households (shared core + signature defender, move and passive each), One toolbox, Draft each match, Collect and bring eight | Households | pending |
| 4 | How you attack (multi) | Send menu, Petty Moves, Wave designer, Steerable mascot | Send menu + Petty Moves | pending |
| 5 | Waterways | Boats on real waterways, or streets and sky only | Boats | pending |

Smaller choices:

| # | Question | Recommendation | Owner pick |
|---|---|---|---|
| 6 | Battlefield | Two home boards (shared-route mode later, only for nearby addresses) | pending |
| 7 | Match format | Real time, 8-minute cap, sudden death | pending |
| 8 | Uneven maps | Home Field handicap from bot matches | pending |
| 9 | Placement | Generated lawn and rooftop pads, never on water | pending |
| 10 | First solo mode | Computer neighbor at a second address | pending |
| 11 | Connection | Cloudflare Worker + Durable Object room (needs owner's account and API token) | pending |
| 12 | Address privacy | Player chooses per match: exact or snapped to nearest corner; share cards always snapped; nothing stored | pending |
| 13 | Scope | Tight: one cast, 6 defenders, 8 nuisances, 3 Petty Moves | pending |
| 14 | Name | Lawn Enforcement (only if HOA Feud ships first) | pending |

## Technical plan

| Part | Choice | Notes |
|---|---|---|
| Client | three.js, TypeScript, Vite | Phone first. The prototype's touch scheme carries over: tap to build, drag to turn, pinch to zoom, two-finger pan, in-page full screen. |
| Map data | OpenFreeMap z14 vector tiles (OpenMapTiles schema) | No key. Decoded with `@mapbox/vector-tile` + `pbf`. Proven in `tools/bake-map.mjs`; port to `src/board` so it runs in the browser. Fallback host: VersaTiles (different schema). Gap-fill for missing buildings: Overture PMTiles or procedural lots. |
| Geocoding | Photon | `photon.komoot.io` verified reachable (it dropped some connections during testing, so keep a fallback); research suggests `geocode.versatiles.org` as primary with published limits (unverified from here). Nominatim only on submit, never for type-ahead. |
| Pathfinding | Client-side on the board graphs | Dijkstra/A*; boards have a few hundred nodes. Blocking a street reroutes units. |
| Simulation | Deterministic fixed-step sim in `src/sim`, no rendering imports | Enables headless tests and bot-versus-bot balance runs. |
| Multiplayer | Each client authoritative for its own board; room server relays sends, clock, summaries and keeps a reconnect log | One Cloudflare Worker serving the static build plus a SQLite-backed Durable Object per room with hibernating WebSockets (`partyserver`/`partysocket`). Fallback: Trystero P2P on static hosting. |
| Board snapshots | Host builds the board, room stores the snapshot (KV) | Both players load the identical map even if tiles update. |
| Assets | Blender Python (`bpy` wheel, headless Cycles) -> GLB + sprite PNGs | GLBs load in three.js directly; the prototype already swaps casts at runtime. Sounds synthesised with WebAudio. |
| Tests | Vitest (sim, board invariants), Playwright smoke at phone and desktop sizes, bot balance harness | Run in CI on every push. |

## Milestones

1. **Any address becomes a board.** Geocode search, tile fetch in browser, street and waterway graphs (crossing split, chord clip, T-snap, bridge detection), lanes, pads, landmarks, thin-data fallback, attribution, touch camera. Acceptance: 50 addresses across continents bake without error and pass the connectivity and water invariants; board renders in the real client on phone and desktop sizes.
2. **Solo game is fun.** Sim core, defenders, nuisances including fliers and boats, waves, economy, Petty Moves, HUD, touch controls. Acceptance: headless sim tests; a full solo match on phone and desktop.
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
