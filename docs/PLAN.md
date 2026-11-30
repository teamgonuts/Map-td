# Map TD plan

**Status: awaiting owner approval (drafted 2026-11-30).** Review page with playable sample and the decision form: https://claude.ai/artifact/1Kx5eWKeDAzAqK64LzcPAz (source in `poc/`). The owner's picks are stored in that page's database at `review/decisions`; read them before starting milestone 1 and record them in the table below.

## Concept

Working title **Lawn Enforcement**. Two players each enter a street address (or one player enters two and a bot plays the second). Each address becomes a 400 m diorama of the real block. Nuisances walk the real streets to your house; you place lawn ornaments to stop them and send nuisances at the other house. First house to 0% **curb appeal** is listed for sale.

Tone: deadpan HOA paperwork over cartoon chaos.

## Core loop

- **Petty cash** buys defenders. Kills and wave bonuses pay it out.
- **Sending** nuisances costs cash and permanently raises **passive-aggressive income**. A leak pays the victim catch-up cash to limit snowballing.
- **Petty Moves** are three active abilities on their own cooldown meter, separate from cash.
- Match: real time, about 12 escalating rounds, hard cap at 8 minutes, then sudden death (both houses lose curb appeal until one falls). No draws. Rematch keeps the room.
- **Home Field rating:** each board is scored by bot matches; the easier board starts with less cash.

## What the real map does

- Road graph from the tiles is the path network. Class `F` (footpaths, sidewalks) is walkable only by small units, so geese take park shortcuts.
- Entrances are where roads cross the board rim. Lanes are shortest paths to the home.
- Defender pads are generated along lanes: lawn when the lot is open, rooftop (bonus range) when it is built on.
- Landmarks change rules near them (café: faster fire; school: scooter rush; park: cheaper geese; pub: units stagger; and so on).
- Blocking a street (Free Couch) reroutes units through the real network.
- Thin data: where a board has too few buildings, generate lots and filler houses along road frontage; guarantee a minimum number of entrances and pads.

## Roster for version one

| Defenders | Nuisances | Petty Moves |
|---|---|---|
| Flamingo Sentry (fast, cheap) | Goose (swarm, footpaths) | Free Couch on Curb (block a street) |
| Sprinkler (slow, soak) | Door-to-Door Salesman (stalls a defender) | Noise Complaint (area stun) |
| Leaf-Blower Dad (knockback) | Rogue Vacuum (armoured) | Call the HOA (disable an enemy defender) |
| Gnome Sniper (long range) | HOA Inspector (boss, cites defenders) | |
| BBQ Dad (flame cone) | Scooter Kids (fast, shortcuts) | |
| Bug Zapper (chains through wet units) | Raccoon Gang (steal cash) | |
| | Marching Band (speed aura) | |
| | Ice Cream Truck (road-only boss) | |

Combos: wet + zap, knockback into sprinklers, rooftop range.

Share hooks: passive-aggressive taunts with a mute; end-of-match Incident Report card.

## Decisions (pending)

| # | Question | Recommendation | Owner pick |
|---|---|---|---|
| 1 | Battlefield | Two home boards (shared-route mode later, only for nearby addresses) | pending |
| 2 | Match format | Real time, 8-minute cap, sudden death | pending |
| 3 | Uneven maps | Home Field handicap from bot matches | pending |
| 4 | Look | Toy diorama (as in the prototype) | pending |
| 5 | Placement | Generated lawn and rooftop pads | pending |
| 6 | First solo mode | Computer neighbor at a second address | pending |
| 7 | Connection | Cloudflare Worker + Durable Object room (needs owner's account and API token) | pending |
| 8 | Address privacy | Player chooses per match: exact or snapped to nearest corner; share cards always snapped; nothing stored | pending |
| 9 | Scope | Tight: 6 defenders, 8 nuisances, 3 Petty Moves | pending |
| 10 | Name | Lawn Enforcement | pending |

## Technical plan

| Part | Choice | Notes |
|---|---|---|
| Client | three.js, TypeScript, Vite | Desktop and phone browsers. |
| Map data | OpenFreeMap z14 vector tiles (OpenMapTiles schema) | No key. Decoded with `@mapbox/vector-tile` + `pbf`. Proven in `tools/bake-map.mjs`; port to `src/board` so it runs in the browser. Fallback host: VersaTiles (different schema). Gap-fill for missing buildings: Overture PMTiles or procedural lots. |
| Geocoding | Photon | `photon.komoot.io` verified reachable; research suggests `geocode.versatiles.org` as primary with published limits (unverified from here). Nominatim only on submit, never for type-ahead. |
| Pathfinding | Client-side on the board graph | A* / Dijkstra; boards have a few hundred nodes. |
| Simulation | Deterministic fixed-step sim in `src/sim`, no rendering imports | Enables headless tests and bot-versus-bot balance runs. |
| Multiplayer | Each client authoritative for its own board; room server relays sends, clock, summaries and keeps a reconnect log | One Cloudflare Worker serving the static build plus a SQLite-backed Durable Object per room with hibernating WebSockets (`partyserver`/`partysocket`). Fallback: Trystero P2P on static hosting. |
| Board snapshots | Host builds the board, room stores the snapshot (KV) | Both players load the identical map even if tiles update. |
| Assets | Blender Python (`bpy` wheel, headless Cycles) -> GLB + sprite PNGs | Scripts in `tools/blender`. Sounds synthesised with WebAudio. |
| Tests | Vitest (sim, board), Playwright smoke, bot balance harness | Run in CI on every push. |

## Milestones

1. **Any address becomes a board.** Geocode search, tile fetch in browser, graph (crossing split, chord clip, T-snap), lanes, pads, landmarks, thin-data fallback, attribution. Acceptance: 50 addresses across continents bake without error and pass connectivity checks; board renders in the real client.
2. **Solo game is fun.** Sim core, six defenders, eight nuisances, waves, economy, Petty Moves, HUD, touch controls. Acceptance: headless sim tests; a full solo match on phone and desktop.
3. **The neighbor fights back.** Bot opponent with send logic and personalities, sending economy, Home Field rating from bot matches. Acceptance: bot-versus-bot win rates within 45-55% across 20 board pairs after handicap.
4. **Play a friend by link.** Room server, share link, opponent board view, taunts, reconnect, rematch. Acceptance: two browsers complete a match including a forced disconnect. Needs the owner's Cloudflare token.
5. **Content and polish.** Final Blender models and sprites, sound, Incident Report card, first-match tutorial.
6. **Ship.** Public deploy, performance budget on mid-range phones, credits.

Each milestone ends with a playable link for the owner.

## Research notes (2026-11-30)

Gathered by web research; several vendor sites could not be opened from the build environment, so limits marked "unverified" came from documentation repositories or search excerpts. Re-check each when wiring it in.

- **Map:** OpenFreeMap: no key, no stated request limit (verified reachable; tiles decoded). Overpass public instances discourage app backends, were refusing connections on this date, and require a Referer from browsers. Nominatim: 1 request/s, type-ahead forbidden (unverified text). Attribution for games may sit in a HUD corner, menu or credits.
- **Hosting (Cloudflare, from docs source):** Durable Objects on the free plan (SQLite backend), 100k requests/day, 13,000 GB-s/day; inbound WebSocket messages bill 20:1; free limits fail hard until 00:00 UTC. Estimated capacity about 85 twenty-minute matches/day. KV free: 100k reads, 1k writes per day.
- **P2P:** Trystero is maintained; its docs put TURN-less failure at 10-15%. PeerJS cloud signalling has open reliability reports.
- **Design patterns:** send-raises-income (Bloons TD Battles 2), separate aggression currency and leak catch-up (Legion TD 2), escalating clock with forced tiebreak (Clash Royale), abilities on their own resource (Siege of Centauri), mutable taunts, copyable result card (Wordle), instant join by link.
- **Precedents:** MapsTD (2012, Google Maps), Infection Free Zone (2024, "your hometown" hook), Cordonfall and KAIJUMIETZ (OpenStreetMap-based, status unverified). Common criticism: concept strong, content thin. None found that is neighbor-versus-neighbor PvP comedy.

## Risks

- Thin or missing map data: procedural fallback and a content floor.
- Unfair boards: Home Field rating.
- Free services change terms: one swappable map module, fallback host, cached snapshots.
- Novelty fades: roster depth, landmark rules, Petty Moves.
- Address privacy: no storage, snap-to-corner option.
