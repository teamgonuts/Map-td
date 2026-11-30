# Tower defense benchmark for Map TD

Research date: 2026-11-30. Purpose: fix the touch usability problems found in the owner's play-test, then decide the minimum set of "what makes TD fun".

**How to read the evidence.** Every claim carries a source id (S1 to S50, listed in section 8; a few numbers are skipped) and one of three flags:

- `[snippet]` = taken from search-result text only. **All web evidence in this file is `[snippet]`.** Direct page fetches failed for every host tried (`www.bloonswiki.com`, `www.gamedeveloper.com`, `en.wikipedia.org`: blocked by the network allowlist), so no web page was opened.
- `[GK]` = my general knowledge of the game, not confirmed by a source in this session. Weight it lower and check on a device.
- `[read]` = opened in full. Only local repo files (`docs/PLAN.md`, `poc/poc.js`) qualify.

## 1. Top 12 insights, ranked by impact for Map TD

| # | Insight | Evidence | Recommendation |
|---|---|---|---|
| 1 | The proven phone scheme for fixed build spots is **tap the spot, pick from a menu that opens at the spot, tap again to confirm**. One path, not several. | Kingdom Rush requires a second tap to confirm a build or upgrade; tapping anywhere else cancels and keeps the money (S9, S10 `[snippet]`). A mobile-UI review calls the series' UI "approaching perfection" (S9). Thronefall also uses only predefined slots (S26). The current prototype accepts three paths: pad then card, card then pad, or drag (`poc/poc.js` `[read]`). | **MUST** Make tap-pad, menu-at-pad, tap-to-confirm the only taught path. Keep drag-from-tray as an untaught shortcut or remove it. |
| 2 | The first tower must be placed **by doing, inside about 15 seconds, with one short instruction on screen**. | Plants vs. Zombies level 1: "Click on a seed packet to pick it up!" then "Click on the grass to plant your seed!" (S3). George Fan's GDC 2012 talk: blend the tutorial into play, about eight words on screen at a time, teach side mechanics late (S2). Apple cites Clash Royale's five short tutorials, guided first, then testing (S4). Infection Free Zone, the nearest real-map precedent, is criticised as "too unintuitive" with no proper tutorial (S44). | **MUST** Scripted first match against the bot: time is frozen until the first defender is built. Script in section 2. |
| 3 | Leading phone TDs **remove camera work**: the whole battlefield fits one screen. If the map must scroll, auto-frame it and use map-app gestures. | Defender's Quest designer's first rule is "No Scrolling": worrying about what is off-screen breaks focus (S1). Bloons TD 6, PvZ, Clash Royale, Arknights, Rush Royale are single-screen `[GK]`. Kingdom Rush Battles fits both players' boards on one portrait screen (S14). Map SDK conventions: one-finger drag pans, pinch zooms, two-finger twist rotates, double-tap zooms (S39). | **MUST** Default view shows home and every entrance with no input. One-finger drag pans. A Home button re-frames. Rotation is never required. `docs/PLAN.md` still says "drag to turn, two-finger pan" `[read]`: that is the reverse of the convention; `poc/poc.js` already pans on drag `[read]`, so update the plan. |
| 4 | Players need to **see what is coming and from where** before it arrives. | Kingdom Rush: a wave icon sits at the path entrance; tap once to preview the enemies, tap twice to call the wave early for bonus gold and shorter spell cooldowns (S10). PvZ: progress bar with flags and a "huge wave" announcement (S3). Doucet's second rule is total information (S1). Off-screen target cues are a studied problem on small screens (S41). | **MUST** Entrance badges showing the next wave's icons and counts, a dotted route from entrance to home, and edge arrows for anything off-screen. |
| 5 | **Time pressure while choosing is what breaks touch play.** Leaders slow or stop time during placement. | Arknights drops to half speed while a unit is selected, and offers 1x/2x and pause (S21). Doucet's third rule is total time control (S1). Bloons TD 6 rounds wait for the Play button unless auto-start is on (S5). Thronefall: build by day, defend at night (S26). | **SHOULD** Solo and tutorial: slow to half speed while the build menu is open. PvP: a build phase before wave 1 and long gaps between early waves, since PvP cannot pause. |
| 6 | **Finger occlusion and small targets** are the recurring touch complaints. | Bloons TD 6 added Drop and Lock (place, then green tick or red cross), nudge mode and tower snapping; a player reports the finger hides the landing spot (S5, S6, S7). Kingdom Rush 5 is "somewhat fiddly on smaller screens"; a Kingdom Rush Battles preview found it "incredibly hard to tap" (S12, S14). Platform minimums are 44 pt and 48 dp (S38). | **MUST** Hit area of at least 48 CSS px at every zoom. If two pads are closer than that on screen, the first tap zooms in instead of selecting. The menu opens on the side away from the screen edge. |
| 7 | Depth comes from a **small counter matrix introduced one piece at a time**, not from many towers. | Kingdom Rush has four base towers; armoured enemies force magic, fliers bypass barracks, and levels add one new enemy at a time (S11). Bloons TD 6 layers properties such as camo and lead on ordinary bloons (S19). Stardock: creep variety is the first pillar and no tower may be a "super tower" (S27). | **MUST** Each nuisance has one hard counter and one soft counter, shown as an icon in the wave preview. Introduce one new nuisance per round in the first match. |
| 8 | Players want **something to do between placements**: a hero or cooldown abilities. | Kingdom Rush heroes (tap hero, tap destination) and two spells (S11, S13). Bloons TD 6: one hero per game, abilities unlock as it levels (S19). Kingdom Rush Battles deck: one hero, three spells, four towers (S14). Stardock: TD needs "meaningful decisions" plus "tension and frenzy" (S27). | **SHOULD** Ship Petty Moves as two or three large thumb-zone buttons. A steerable mascot is **COULD**. |
| 9 | In PvP, **sending must be an economic choice, and snowballing must be damped**. | Bloons TD Battles 2: weak sends raise income, strong late sends reduce it; Ninja Kiwi nerfed early sends at least twice (S17). Legion TD 2: a leak pays the opponent; developers added bounty and "shutdown" comeback rules, yet players still say "once you leak, you always leak" (S24). Rush Royale: killed monsters move to the opponent's track (S22). | **MUST** Keep send-raises-income and leak catch-up. **SHOULD** Cap the income gap and test for snowball in the bot harness. |
| 10 | A **hard time cap with escalation** keeps phone PvP short. | Clash Royale: three minutes plus two of overtime, faster elixir late, then the lowest-health tower falls (S15). Bloons TD Battles 2: decided on lives after round 40 (S17). Kingdom Rush Battles: three lives (S14). | **SHOULD** Keep the 8-minute cap but tune so most matches end in 5 to 6 minutes. |
| 11 | Friend play needs **instant join, taunts with a mute, and a view of the other board**. | Clash Royale: friendly battles, QR quick-play, spectating (S16). Supercell refused an emote mute in 2016 ("played by humans against humans") and later added one (S16). Bloons TD Battles 2: private lobby codes, eight text-emote slots (S17). Kingdom Rush Battles: opponent's arena on the top half (S14). | **MUST** Join by link. **SHOULD** Four to six canned taunts with mute, and a one-tap peek at the neighbour's board. |
| 12 | What players hate is consistent: **pay-to-win PvP, paywalled towers, forced ads, grind, no fast-forward**. | Kingdom Rush Battles: "most pay to win game I have ever played", ranked-only (S14). Kingdom Rush 5: towers and heroes behind a paywall (S12). PvZ 2: grind added for in-app purchases (S31). Rush Royale, Random Dice, The Tower: pay-to-win and grind complaints (S22, S23, S30). Bloons TD 6: about 97% positive on Steam with regular updates (S20). | **MUST** Friend matches give both players the same toolbox. Progression is cosmetic or sideways only. |

## 2. Touch UX playbook

### Comparison table

Cells without a source id are `[GK]`.

| Game | Map type | Placement scheme | Range preview | Upgrade / sell UI | Camera | Wave preview / early call | Fast-forward |
|---|---|---|---|---|---|---|---|
| Bloons TD 6 | Single screen, free placement | Tap portrait then tap map, or drag from tray; optional Drop and Lock confirm (S5) | Circle while placing; red when invalid (S6) | Tap tower: side panel, 3 paths x 5 tiers (S19); sell 70% (S8) | Fixed | Round counter; round starts on Play or auto-start (S5) | Yes (S5) |
| Bloons TD Battles 2 | Two boards, yours and opponent's | As BTD6 | As BTD6 | As BTD6; sell 70% (S8) | Fixed | Fixed rounds; send panel (S17) | No |
| Kingdom Rush 1-5 | Single screen, fixed spots; pan and zoom on iPhone (S9) | Tap spot, ring of icons at the spot, second tap confirms, tap away cancels (S9, S10) | Ring on selection (desktop hover per S10; mobile `[GK]`) | Same ring on a built tower; sell 60% base (S11) | Fixed, optional zoom | Icon at entrance: tap once preview, twice call early for gold and cooldown (S10) | Not verified |
| Kingdom Rush Battles | Portrait, two mirrored boards, fixed spots (S14) | As Kingdom Rush | As Kingdom Rush | As Kingdom Rush | Fixed | Same waves for both; pick 1 of 3 boosters each wave (S14) | No |
| Plants vs. Zombies 1 | Single screen, lane grid | Tap seed packet, tap tile (S3) | None (lanes) | Shovel removes, no refund | Fixed | Progress bar with flags, "huge wave" text (S3) | No |
| Plants vs. Zombies 2 | Single screen, lane grid | Drag packet to lawn; tap-tap also works (S3) | None | Shovel; Plant Food boost | Fixed | Progress bar | Yes |
| Clash Royale | Single portrait arena, own half | Drag card from a 4-card hand; red shading where you cannot deploy (S15) | Ghost of the unit | None in match | Fixed | Next card shown | No; 3 min + overtime (S15) |
| Arknights | Single screen, tile grid | Drag operator from bottom bar to tile, then drag to set facing; drag outside to cancel (S21) | Attack tiles highlighted | Tap operator: skill and retreat buttons | Fixed | Enemy routes shown at start | 1x/2x, pause, half speed on select (S21) |
| Rush Royale / Random Dice | Single portrait board, opponent above | Tap Summon: unit lands on a random free tile; drag onto a twin to merge, result random (S22, S23) | None | No sell | Fixed | Boss timer | No |
| Fieldrunners | Open grid (maze building), larger than screen | Drag tower from bar (S42) | Circle | Tap tower: upgrade, sell | Drag to pan, pinch to zoom (S42) | Wave counter | Yes |
| Infinitode 2 / Mindustry | Large scrolling grids | Tap tile then menu / tap or drag lines of blocks | Circle | Tap tower panel | Pan and pinch | Wave timer, call early | Yes |
| Thronefall | Scrolling 3D map that follows a hero; fixed slots (S26) | Walk to slot, hold to pay | None | Same slot | Follows hero | Night starts when the player chooses (S26) | n/a |
| Legion TD 2 (PC) | Own lane grid | Free grid placement in a build phase | Yes | Panel | Free camera | Fixed waves; mercenary sends (S24) | No |
| Rogue Tower / Isle of Arrows / Emberward / Tower Dominion (PC first) | Path grows or is built by the player (S43) | Tile or block placement between waves | Yes | Varies | Free camera | Build phase is untimed | Yes |
| The Tower (idle) | One tower, no placement | None; upgrade tabs | n/a | Bottom tabs | Fixed | Endless | Speed multiplier |

Pattern: every phone-native leader is single-screen with a fixed camera. The scrolling ones (Fieldrunners, Infinitode, Mindustry) use plain drag-to-pan and pinch-to-zoom. None asks the player to rotate.

### Recommended control scheme for Map TD

**Frame**
- Portrait. The opening camera fits the home and every entrance on screen, fixed tilt, no input needed. Bottom quarter of the screen is the HUD (thumb zone); nothing tappable sits in the top corners.
- A Home button re-frames the whole board. A leak alert is tappable and jumps the camera to the leak.

**Gestures on the board**
- One-finger drag pans, with inertia, clamped to the board. Pinch zooms toward the fingers. Double-tap zooms in one step. Two-finger twist rotates but is never needed; consider snapping to quarter turns.
- A touch that moves less than about 12 px is a tap (the prototype already uses 12 px, `[read]`).
- Browser hygiene: `touch-action: none` on the canvas and body, block `gesturestart`, and do not rely on `overscroll-behavior` to stop pull-to-refresh on iOS (S40). Test on real iPhones.

**Build**
1. Affordable pads pulse. Tap a pad: the camera eases so the pad sits above centre, and a ring of three or four defender icons opens at the pad with prices. Unaffordable icons are greyed, not hidden.
2. Tap an icon: range ring appears, the streets it covers light up, and one line says what it does ("Slows walkers"). The icon turns into a tick.
3. Tap the tick: built, with sound and a short bounce. Tap anywhere else: cancelled, nothing spent.
- Built defender: tap it for the same ring with Upgrade (price), Sell (refund shown) and targeting.
- Mistake forgiveness: full refund if sold before the next wave starts, 70% afterwards. The 70% matches Bloons TD 6 (S8); the full-refund window is my recommendation from player requests for undo (S46, weak evidence).

**Threats and sends**
- Each entrance carries a badge with the next wave's icons and count. Tap it to see the route as a dotted line. In solo, tap twice to call the wave early for a bonus (Kingdom Rush pattern, S10).
- Off-screen enemies get edge arrows; the one closest to home is larger.
- Sends and Petty Moves are large buttons in the bottom tray. Each send shows its price and income gain.
- One tap swaps to a read-only view of the neighbour's board; their home health is always visible in the header.

### First 60 seconds (first match only, against the bot)

| Time | What happens | Text on screen |
|---|---|---|
| 0-5 s | Camera drops from the map to the home; the home wobbles. One goose stands frozen at the nearest entrance with a dotted route to the home. | "This is your home." |
| 5-15 s | Time is frozen. One pad beside the route pulses under a pointing hand; the rest of the board is dimmed. | "Tap the + to build." |
| 15-25 s | The ring opens with a single free defender. First tap shows its range over the route. | "Tap the flamingo." then "Tap again to build." |
| 25-40 s | The goose is released, walks, gets shot; coins fly to the counter. | "Geese drop petty cash." |
| 40-55 s | A second pad pulses; the ring now has two choices. The entrance badge pulses. | "Build another." then "Tap to see what's coming." |
| 55-60 s | The player starts wave 1 from the badge. | "Tap again to start." |

Taught later, each at the moment it first matters: panning (when the first enemy is off-screen), upgrading (when first affordable), sending (round 3), Petty Moves (when the meter first fills). A Skip button is always visible and the tutorial can be replayed from the menu (S4).

## 3. Fun and depth

**What the leaders do**
- **Counters.** Kingdom Rush: physical armour against magic, fliers that ignore blockers, enemies that explode on death (S11). Bloons TD 6: properties such as camo and lead that only some towers can touch (S19). Element TD 2: six elements, chosen during the match (S45).
- **Blocking.** Kingdom Rush's barracks stop enemies in place; Ironhide only trusted the idea after prototyping it, and added a movable rally point because almost every tester asked (S11).
- **Combos.** Orcs Must Die players spend hundreds of hours ordering traps for score combos (S45). GemCraft powers towers with combinable gems (S45).
- **Heroes and abilities.** See insight 8.
- **Pacing.** PvZ withholds even money as a concept until ten levels in (S2). Thronefall layers complexity slowly so onboarding stays untouched (S26).
- **Readability.** PvZ characters look like what they do (the Screen-Door Zombie has a shield) (S2). Bloon colour is hit points (S18).
- **Juice.** General game-feel guidance: every input gets sound; hit-stop of 60-120 ms and shakes of 50-300 ms; effects must match the action (S47, weak sources).

**Minimum set for Map TD version one**
1. Four defender roles (rapid, slow, knockback, sniper) against five nuisance types, each nuisance with one hard counter printed as an icon in the wave preview.
2. Fliers that only two of the four defenders can hit. This is the cheapest strong counter decision.
3. Two visible combos: slow field plus splash, and knockback into a slow field.
4. Two Petty Moves on cooldown from the first minute.
5. One boss with a telegraphed entrance.
6. Feedback on every action: build bounce, hit flash, coins flying to the counter, a distinct sound per defender, damage numbers only on bosses.
7. Outlines on units and a clear silhouette per type, because a 3D diorama hides small units behind buildings `[GK]`.

## 4. PvP and economy lessons

- **Sends as investment.** Bloons TD Battles 2's income-from-sends is the model, but early sends were strong enough to need repeated nerfs (S17). Start conservative.
- **Comeback.** Legion TD 2 pays the defender's opponent on a leak and still struggles with runaway leads; its developers reduced the share going to the player already ahead (S24). Map TD's leak catch-up pays the victim, which is the safer direction. Measure lead changes per match in bot runs.
- **Same information for both.** Kingdom Rush Battles gives both players identical waves on mirrored maps (S14). Map TD boards differ by design, so the Home Field handicap carries the whole fairness load. Show the handicap to both players.
- **Variety inside a match.** Kingdom Rush Battles offers three boosters at each wave, including sabotage (S14). A pick-one-of-three between rounds is a cheap **COULD**.
- **Match length.** See insight 10. Clash Royale also standardised length across all modes so progress felt consistent (S15).
- **Social.** Link join, rematch in the same room, taunts with mute, peek at the other board (insight 11). Private lobby codes in Bloons TD Battles 2 expire after a few minutes (S17): make Map TD links last.

## 5. Retention and progression

**Praised**
- Bloons TD 6: paid once, regular large updates, published balance notes, community-made levels (over a million), co-op and events (S18, S20).
- Clash Royale: sessions are free and unlimited; chest timers pace return visits without an energy bar (S15).
- Kingdom Rush: campaign with stars spent on permanent upgrades (S11).
- Arknights: called player-friendly for its genre by Naavik; more than 95% of mobile TD revenue in its launch month (S21).

**Hated**
- Towers or heroes sold separately in a paid game (Kingdom Rush 5, Vengeance) (S12).
- Card levels and rarities that decide PvP (Kingdom Rush Battles, Rush Royale, Random Dice) (S14, S22, S23).
- Grind walls and long ads (The Tower, many free TDs) (S30, S32).
- Difficulty raised to sell boosts (PvZ 2) (S31).

**For Map TD:** the address is the replay hook. Each new address is a new level, so prefer "try your friend's street", a daily featured address and a shareable result card over unlock grinds. Unlocks should be sideways (casts, looks, taunts), never power.

## 6. Failure modes and mitigations

| Complaint | Evidence | Mitigation |
|---|---|---|
| "I could not work out how to build" | Owner play-test; Infection Free Zone reviews (S44); Arknights' sparse tutorials (S21) | Frozen-time first build; one placement path; pads pulse when affordable |
| Finger hides the target; wrong tower placed | Bloons TD 6 threads and its Drop and Lock option (S5, S7); fan-game reports of taps placing instantly (S46) | Two-tap confirm; menu offset from the finger; full refund before the next wave |
| Targets too small on phones | Kingdom Rush 5, Vengeance, Battles (S12, S14) | 48 px minimum hit area; zoom-in on ambiguous taps; test at 360 px width |
| Camera fights the player | Doucet (S1); a Kingdom Rush Origins user reports the field moving when tapping a tower (S12) | Fit-all default; Home button; a tap never moves the camera except the gentle ease to a selected pad |
| "I did not see it coming" | Doucet's total information (S1) | Entrance badges, route lines, edge arrows, leak alert |
| Dead time between waves | PvZ 3 players: 30 s with no zombies (S3); a review marks down a TD for lacking fast-forward (S32) | Call-early in solo; fast-forward in solo; short gaps in PvP |
| Snowball: the loser cannot recover | Legion TD 2 (S24) | Leak catch-up, income-gap cap, escalating clock |
| Pay-to-win and paywalls | Section 5 | Equal toolbox in friend matches |
| Toxic taunts | Clash Royale emote history (S16) | Canned taunts only, with mute |
| Strong concept, thin content | Infection Free Zone: "lacks substance", about 59% positive (S44) | Landmark rules and per-board variety before more modes |
| Browser gestures hijack the game | iOS pull-to-refresh and page zoom reports (S40) | Section 2 hygiene list; full screen on first tap |

## 7. Market snapshot

All figures are third-party estimates reported in search snippets. Treat as approximate.

| Fact | Date | Source |
|---|---|---|
| Clash Royale grossed about $646.8M in 2025 (+148.5% year on year), its third-best year; over $4.9B lifetime; January 2026 was $37M, down 49.4% on December | 2025, Jan 2026 | AppMagic via PocketGamer.biz (S33) |
| Supercell 2025 revenue EUR 2.65B (about $3.0B), down 4% | 2025 | S33 |
| Rush Royale passed $500M lifetime revenue and 105M downloads | 2026 | MY.GAMES via PocketGamer.biz (S22) |
| Top US Android TD games by revenue: Arknights, Kingdom Guard, Watcher of Realms, Raid Rush, Galaxy Defense; Arknights peaked near $527K in one week | Q2 2025 | Sensor Tower (S34) |
| Arknights peaked at $379K in one week on Android in Europe | Oct 2025 | Sensor Tower (S34) |
| Lucky Defense earned over $11M in July 2024, second-highest-grossing mobile TD worldwide that month behind Zombies Boom | Jul 2024 | Sensor Tower (S35) |
| The Tower peaked near $184K in one week on US Android | Mar 2025 | Sensor Tower (S30) |
| Bloons TD 6: $101K-147K per week in the US, active users peaking at 571K; about 97% positive of roughly 289K Steam reviews | Q2 2025; Steam figure undated | Sensor Tower, Steam (S20) |
| Ninja Kiwi was bought for $142M | 2021 | Epic Games Store feature (S18) |
| Kingdom Rush series: over 60M mobile downloads and 3.7M Steam players; Kingdom Rush Battles launched worldwide on 9 October 2025 | Sep-Oct 2025 | S14 |
| Thronefall passed one million copies; phone ports arrived mid-2025 at $9.99 | 2025 | S26 |

Market-size reports for "mobile tower defense" disagree by a factor of five ($0.9B to $4.8B for 2025) and are not used here.

## 8. Sources

All `[snippet]` unless marked.

- S1 Lars Doucet, "Optimizing Tower Defense for FOCUS and THINKING" (2014): gamedeveloper.com/design/optimizing-tower-defense-for-focus-and-thinking---defender-s-quest
- S2 George Fan, GDC 2012, "How I Got My Mom to Play Through Plants vs. Zombies": gamedeveloper.com/design/gdc-2012-10-tutorial-tips-from-i-plants-vs-zombies-i-creator-george-fan ; notes.hamatti.org/sources/talks/how-i-got-my-mom-to-play-through-plants-vs.-zombies ; gdcvault.com/play/1015541/
- S3 PvZ wiki: plantsvszombies.wiki.gg/wiki/Level_1-1 ; /wiki/Player%27s_House_-_Day_1 ; /wiki/Progress_bar ; EA forum thread on PvZ 3 wave pacing: forums.ea.com/discussions/plants-vs-zombies-3-discussion-en/pvz-3---change-how-wave-progression-works/10297487
- S4 Apple, "Onboarding for Games": developer.apple.com/app-store/onboarding-for-games/
- S5 Blooncyclopedia: bloonswiki.com/Bloons_TD_6_(mobile) ; /Fast_Forward ; /User:Overclockbtd/Auto-Start
- S6 bloon.games/what-is-nudge-mode-in-btd6-and-how-does-it-work/ (fan site)
- S7 Steam BTD6 discussions (finger occlusion; exact thread not confirmed): steamcommunity.com/app/960090/discussions/0/3280317523017565472/
- S8 bloons.fandom.com/wiki/Selling
- S9 Emily Miles, Kingdom Rush mobile UI review (2018): emilym.space/thumbelina-hurts-mobile-ui-blog/2018/6/26/kingdom-rush-a-tower-defense-trilogy-with-ui-design-approaching-perfection-and-entertainment-worth-missing-bedtime-for ; iPhone pan-and-zoom press release: pressreleases.triplepointpr.com/md/tower-defender-kingdom-rush-invades-puny-little-iphones-after-viciously-conquering-ipad-charts.md/
- S10 levelwinner.com/kingdom-rush-beginners-guide-tips-tricks-strategies-to-vanquish-the-evil-forces/ ; levelwinner.com/kingdom-rush-frontiers-tips-tricks-strategy-guide/ ; hardcoredroid.com/kingdom-rush-frontiers-review/ ; sports.yahoo.com/2014-07-30-kingdom-rush-tips-and-tricks.html
- S11 gamedeveloper.com/design/kingdom-rush---the-wonderful-campaign-level-design ; Ironhide "Behind the Scenes" slides (attribution of the barracks story to this deck not confirmed): slideshare.net/slideshow/kingdom-rush-behind-the-scenes/11930274 ; kingdomrushtd.fandom.com/wiki/The_Citadel ; kingdomrush.org/guides/towers ; kingdomrushtd.fandom.com/wiki/Category:Heroes
- S12 pocketgamer.com/kingdom-rush-5-alliance/review ; tapsmart.com/games/kingdom-rush-5-review/ ; cgmagonline.com/review/game/kingdom-rush-vengeance-mobile-review/ ; apps.apple.com/us/app/id904737541 (user comment)
- S13 store.steampowered.com/app/246420/ ; gog.com/en/game/kingdom_rush
- S14 ironhidegames.com/News/Details/420 ; support.ironhidegames.com/support/solutions/articles/4000223620-kingdom-rush-battles-beginners-guide ; pocketgamer.com/kingdom-rush-battles/preview/ ; nettosgameroom.com/2026/06/kingdom-rush-battles-review.html ; apps.apple.com/us/app/kingdom-rush-battles-td-game/id6746510979 ; games.mxdwn.com/news/kingdom-rush-battles-announced-launching-on-ios-and-google-play-october-9/
- S15 supercell.com/en/games/clashroyale/blog/release-notes/november-update ; wiki.gameproshop.net/content/wikihow_en_maxi_2023-03/Play-Clash-Royale ; mobilefreetoplay.com/?p=887 ; deconstructoroffun.com/blog//2016/02/clash-royale-next-billion-dollar-game.html
- S16 support.clashroyale.com/hc/en-us/articles/49484891151259-Friendly-Battles ; toucharcade.com/2016/04/30/first-clash-royale-sneak-peek-shows-live-spectating-and-tv-royale-changes ; toucharcade.com/2016/06/14/supercell-doubles-down-on-never-muting-emotes-in-clash-royale ; pocketgamer.com/clash-royale/supercell-has-pulled-an-about-turn-and-added-a-mute-emotes-option-in-clash-royal ; support.supercell.com/clash-royale/en/articles/emotes-4.html
- S17 charlieintel.com/bloons-td-battles-2-beginners-guide-eco-best-loadouts-more/235850/ ; gamingonphone.com/guides/bloons-td-battles-2-beginners-guide-and-tips ; player.one/bloons-td-battles-2-update-191-nerfs-bloon-sends-curb-money-making-early-154948 ; bloonswiki.com/Bloons_TD_Battles_2 ; bloons.fandom.com/wiki/Private_Match_(BTDB2) ; bloonswiki.com/Text_Emote ; gamebrain.co/game/bloons-td-battles-2
- S18 store.epicgames.com/news/inside-bloons-the-multimillion-dollar-tower-defense-empire-built-on-monkeys
- S19 en.wikipedia.org/wiki/Bloons_TD_6 ; bloonswiki.com/Heroes ; bloonswiki.com/Activated_Abilities_(BTD6) ; bloonswiki.com/Camo_Bloon_(BTD6)
- S20 store.steampowered.com/app/960090/ ; sensortower.com/blog/2025-q2-unified-top-5-paid%20games-revenue-us-61f43af0afb48b4f71b2ba3f ; toucharcade.com/2018/06/15/bloons-td-6-review-the-game-where-everything-happens-so-much/
- S21 arknights.wiki.gg/wiki/Operations ; naavik.co/deep-dives/arknights-tower-defense-redefined/ ; egg.network/reviews/arknights (which of the returned reviews made the sparse-tutorial remark is not confirmed)
- S22 funovus.com/blogs/rush-royale/ ; topdesktopgames.com/reviews/rush-royale/ ; pocketgamer.biz/rush-royale-surpasses-500m-in-lifetime-revenue/ ; gamebrain.co/game/rush-royale-tower-defense-td
- S23 apps.apple.com/app/1462877149 ; gamebrain.co/game/random-dice-defense
- S24 beta.legiontd2.com/manual/ ; steamdb.info/patchnotes/12091771 ; steamcommunity.com/app/469600/discussions/0/5544461758367427722/ ; gametrodon.com/legion-td2/
- S26 gamedeveloper.com/design/mastering-minimalism-and-layering-complexity-with-strategy-game-thronefall ; kotaku.com/thronefall-islanders-tower-defense-strategy-steam-pc-1850701534 ; minireview.io/rts/thronefall ; berlin.de/gamescapital/news/indie-success-thronefall-crosses-million-copy-mark-1595051.en.php
- S27 Stardock, Siege of Centauri dev journals: forums.sinsofasolarempire2.com/495008/siege-of-centauri-dev-journal-what-makes-a-good-tower-defense-game ; stardock.com/games/article/495177/ ; stardock.com/games/article/494035/tower-defense-as-a-genre
- S30 sensortower.com/blog/2025-q1-android-top-5-idler%20games-revenue-us-602ae7fb241bc16eb874f8e1 ; grand-screen.com/games/the-tower-idle-tower-defense/reviews/
- S31 pocketgamer.com/plants-vs-zombies-2-its-about-time/review/ ; techradar.com/news/gaming/can-free-to-play-games-get-the-balance-right-a-plants-vs-zombies-2-investigation-1207546
- S32 Review aggregators for free mobile TDs: gamebrain.co/game/raid-rush-tower-defense-td ; gamebrain.co/game/idle-fortress-tower-defense ; justuseapp.com/en/app/6478044321/towerful-defense-a-rogue-td/reviews
- S33 pocketgamer.biz/as-a-resurgent-clash-royale-peaks-does-supercell-need-a-radical-change-in-strategy-for-new-games ; mobidictum.com/clash-royale-all-time-single-day-revenue-high-6m/ ; pocketgamer.biz/supercell-revenue-declines-4-to-3bn-in-2025
- S34 sensortower.com/blog/2025-q2-android-top-5-tower%20defense%20games-revenue-us-6012932d241bc16eb85e0db8 ; sensortower.com/blog/2025-q3-ios-top-5-tower%20defense%20games-revenue-us-6012932d241bc16eb85e0db8 ; sensortower.com/blog/2025-q4-android-top-5-tower-defense-games-revenue-europe-6012932d241bc16eb85e0db8
- S35 sensortower.com/blog/state-of-mobile-games-in-korea-2024 ; gamigion.com/lucky/
- S38 support.google.com/accessibility/android/answer/7101858 ; w3.org/WAI/WCAG21/Understanding/target-size
- S39 developers.google.com/maps/documentation/ios-sdk/controls ; docs.mapbox.com/android/maps/guides/user-interaction/gestures/ ; construct.net/fr/blogs/ashleys-blog-2/rts-devlog-input-gestures-1602
- S40 developer.mozilla.org/Web/CSS/touch-action ; bugs.webkit.org/show_bug.cgi?id=275947 ; forum.babylonjs.com/t/babylon-app-on-safari-touch-action-fullscreen/432 ; discourse.threejs.org/t/problems-with-running-3d-web-apps-games-on-iphones/9468
- S41 graphicsinterface.org/wp-content/uploads/gi2021-32.pdf ; gamedeveloper.com/design/perceiving-without-looking-designing-huds-for-peripheral-vision
- S42 techcrunch.com/2009/02/24/iphone-app-review-fieldrunners ; pocketgamer.com/fieldrunners/review/
- S43 store.steampowered.com/app/1843760/Rogue_Tower ; 148apps.com/reviews/isle-of-arrows-tower-defense-review ; store.steampowered.com/app/2459550/Emberward/ ; greenmangaming.com/blog/tower-dominion-mini-review-a-path-building-twist-on-tower-defence/
- S44 thesixthaxis.com/2026/10/16/infection-free-zone-review/ ; game8.co/articles/reviews/infection-free-zone/infection-free-zone-review ; vaporlens.app/app/1465460/infection_free_zone ; mapstd.com ; googlemapsmania.blogspot.com/2012/04/google-maps-tower-defence.html
- S45 pcgamer.com/orcs-must-die-3-review/ ; gamezebo.com/reviews/gemcraft-review/ ; store.steampowered.com/app/1018830/Element_TD_2/ ; avant.edu.pl/wp-content/uploads/12.-Tokar-Adapting-Tower-Defense.pdf
- S46 Fan-game feedback threads on accidental placement, undo and menu position (weak): itch.io/post/15344122 ; itch.io/post/1715972
- S47 Game-feel guidance (weak): dev.to/saltmire/godot-4-screen-shake-and-hit-stop-in-one-script-11eh ; megacatstudios.com/blogs/game-development/mega-cat-developer-juice-guide-v1-0-08-23-17
- S48 Academic work found but not used for recommendations: Liu et al., "Automatic generation of tower defense levels using PCG", FDG 2019, doi 10.1145/3337722.3337723 (Kingdom Rush: Frontiers levels from generated roads, tower spots and enemy sequences, checked by Monte Carlo search); Hind and Harvey 2024, NEAT-generated waves, e-space.mmu.ac.uk/638996/1/s00779-024-01801-z.pdf
- S49 `docs/PLAN.md` `[read]`
- S50 `poc/poc.js` (touch and placement handlers) `[read]`

### Not verified

- Anything flagged `[GK]`, including most camera and fast-forward cells in the table and the split-view layout of Bloons TD Battles 2.
- Whether Kingdom Rush on phones shows the range ring on the first tap, and whether any Kingdom Rush title has fast-forward.
- Clash Royale's current match timings (the source is the November 2019 update) and whether tap-then-tap deployment exists alongside drag.
- Typical match length in minutes for Bloons TD Battles 2, Legion TD 2, Rush Royale and Kingdom Rush Battles. No source found.
- The full list of George Fan's ten tips, and the pause details in Doucet's article (snippets were partial).
- Contents of the Deconstructor of Fun and Naavik deep dives beyond their summaries.
- Tutorial drop-off statistics: only vendor blogs with untraceable numbers turned up, so none are quoted.
- 2026 TD-specific chart rankings: none found. The latest genre rankings here are from 2025.
- Cordonfall and KAIJUMIETZ: no search results at all. MapsTD (2012, Google Maps, by Duncan Barclay) is confirmed to exist; nothing new on its design.
- Mindustry and Infinitode 2 touch-control complaints: the searches returned nothing relevant.
- The exact Steam thread behind S7 and the exact deck behind the barracks story in S11.
