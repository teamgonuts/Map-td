# Tourist Season: screenplay for the chapter films (round 10)

Working document for whoever builds the films. The owner has not locked the story yet; this is the version on the review page. Names, lines and day cards are HTML overlays added by the game, never part of the picture, so they can change without re-rendering.

## The story in six lines

A grumpy old Amsterdam woman, **Greet** (working name), helps her husband **Henk** at his herring cart on the station square. On Monday the 09:14 train floods the square with visitors and she has had enough. Day by day she and the neighbours push the visitors back, a little harder each day: herring, sticky waffles, locked key boxes, raised drawbridges. On Friday her houseboat neighbour **Koos** offers to blow the bridge to the station. It works. Saturday is completely quiet: no visitors, no customers, Henk's cart shut, the city grey and broke. On Sunday she lays a plank across the gap and gives the first visitor a herring. The lesson: the visitors pay for the city, and some of them stay and become it. She was one herself, in 1962.

The game looks like a silly phone game at the start and is serious by Saturday. The films carry that: **same toys, real light**. Each day the picture loses a little colour and bounce; Saturday is grey and still; Sunday is warm.

## Cast (toy figures, same style as the existing cast)

| Who | Look | Notes |
|---|---|---|
| **Greet** | The grandmother already built as `truus()` in `tools/blender/cutscene/storyboard.py`: white bun, round glasses, purple dress, white apron. She never wears a uniform, hat or sash. | Props change by day (below). Grumpy: brows down, arms folded, points a lot. |
| **Henk** | `henk()` in `storyboard.py`: flat cap, white moustache, blue striped apron. | Cheerful. Always at the herring cart. |
| **Koos** | The man from `houseboat_grump` (`tools/blender/packs/tourist_locals_c.py`), standing free: bald, white side hair, red dressing gown or overalls. | Always has a bigger idea. Carries the object of the day. |
| **The Girl** | `girl()` in `storyboard.py`: yellow raincoat, red wheelie suitcase. | In every film, somewhere, always about to ask something. |
| **The Preacher** | NEW: a kind, round man on an upturned crate with a megaphone and a stack of leaflets, long coat, scarf. No religious symbols, no lettering. | Station square only (Monday and Saturday). |
| **The Heron** | The cast `heron`. | In every film, watching. A little nearer the camera each day. |
| **Visitors** | The film crowd (`centraal_arrival.cast`) plus `walker_stag_party`, `pub_crawler`, `space_cake_wanderer`, `wheelie_case_dragger`, `key_box_hunter`. | |

Greet's prop of the day shows how far things have gone, and stays believable for an old woman: Monday a shopping bag; Tuesday a nightgown, curlers and a thermos; Wednesday a broom; Thursday a hi-vis vest and a megaphone; Friday the hi-vis vest and a white hard hat; Saturday and Sunday just her cardigan and apron.

## Rules for every film

- 960x540, 24 fps, H.264 yuv420p, crf 23, faststart, **silent** (sound is added afterwards from a cue list). Toys may be animated on twos; a moving camera is on ones. Locked-off shots can be rendered on twos and held.
- Cycles on CPU with OpenImageDenoise, 16 to 32 samples. Frames go to a scratch directory and the render must be **resumable** (skip frames already on disk).
- **No text, logos, signs with lettering or religious symbols in the picture.** A clock face or a house number plate without digits is fine.
- Keep the **lower third calm** in every shot: captions sit there. Keep the top left calm in the first two seconds: the day card sits there.
- Light per day: Monday bright noon; Tuesday night with warm windows and neon; Wednesday soft morning, colour about 80%; Thursday flat overcast, about 60%; Friday dusk, orange and violet, about 50%; Saturday cold grey, about 15%, no shadows; Sunday warm gold morning.
- Bounce: on Monday everybody bobs when they walk. A little less each day. On Friday they just walk. On Saturday nothing moves except the heron, a flag rope and water.
- Deliver per film: `poc/media/film_<n>_<day>.mp4`, `poc/media/film_<n>_<day>.jpg` (a 960x540 poster frame), the script `tools/blender/cutscene/film_<n>.py`, and a sound cue list `tools/audio/cues/film_<n>.json` (format at the end).

## Film 1b. Monday: "Every morning" (10 s, appended to the existing 15 s arrival film)

Station square, bright noon, the arrival film's set and light. Starts where the arrival film ends.

| Time | Shot | Caption (overlay) |
|---|---|---|
| 0.0 to 4.0 | Eye level, medium, at Henk's herring cart. Henk behind it, cheerful. Greet beside it with a shopping bag, arms folded. Visitors stream past on both sides toward the camera. One stops in front of the cart for a selfie. Somebody's wheelie case clips Greet's bag; three oranges roll away. In the background the Preacher on his crate with a megaphone, visitors politely slowing as they pass him. | Preacher: "Love thy neighbour! Also the ones with wheelie cases." |
| 4.0 to 7.0 | Close on Greet. She watches an orange roll off, then turns to the camera, brows down. | Greet: "Every. Morning." |
| 7.0 to 10.0 | Same shot. She points straight at the camera. Behind her the Girl with the red suitcase comes up, finger raised, about to ask something. | Greet: "You. Do not just stand there. Help me." |

## Film 2. Tuesday: "One night's sleep" (15 s)

De Wallen at night: a narrow canal street, tall gabled houses, a humpback bridge, bikes on the railings. One door glows green (the coffee shop: a neon cup or leaf shape, no letters). A few curtained windows glow red-pink behind closed curtains; nothing more than a glow.

| Time | Shot | Caption |
|---|---|---|
| 0.0 to 5.0 | Wide down the quay. A stag party weaves along it, arms round each other, singing. The heron on a mooring post. | Day card: TUESDAY, 02:40 |
| 5.0 to 10.0 | A first-floor window lights up and opens. Greet in a nightgown and curlers leans out with a thermos, looks down at them. | Greet: "My sister has not slept here since 2009." |
| 10.0 to 15.0 | The green door. Two visitors float out of it sideways, giggling, drift into a row of bikes; the bikes fall like dominoes; windows light up one after another along the street. The Girl with the red suitcase walks through the background, looking at her phone. | Greet: "They go in walking. They come out floating. Keep them away from that door." |

## Film 3. Wednesday: "Fourteen doors" (15 s)

Greet's own street in the Jordaan: small houses, flower pots, a bench, soft morning light.

| Time | Shot | Caption |
|---|---|---|
| 0.0 to 5.0 | Her front door opens. Greet steps out in her apron with a broom, and stops. We hear wheelie cases on cobbles. | Day card: WEDNESDAY, MY STREET |
| 5.0 to 10.0 | Slow travel along the house fronts: a small grey key box hangs on every door frame and drainpipe. Visitors with wheelie cases and phones, each heading for a different door. One fiddles with a key box. | Greet: "Fourteen key boxes. On my street." |
| 10.0 to 15.0 | The Girl with the red suitcase is on Greet's own doorstep, checks her phone, looks up, raises a finger. Greet sweeps her off the step with the broom and turns to the camera. | Girl: "Excuse me, do you kn-" then Greet: "Lock them. All of them." |

## Film 4. Thursday: "Raise the bridges" (15 s)

The canal ring under a flat grey sky: a wide canal, grand houses, a white wooden drawbridge with overhead balance beams, Koos's houseboat moored by the quay.

| Time | Shot | Caption |
|---|---|---|
| 0.0 to 5.0 | Koos on his deck holds up a big iron ring of keys to Greet on the quay. She wears a hi-vis vest over her apron and holds a megaphone. | Day card: THURSDAY. Koos: "Keys to every drawbridge in town. Do not ask." |
| 5.0 to 11.0 | The drawbridge lifts in front of a marching tour group. They bunch up at the edge. Behind them a baker's cargo bike, a cyclist and a school crocodile of small figures are stuck too, bells ringing. | (none) |
| 11.0 to 15.0 | Greet lowers the megaphone, satisfied. The heron watches from a mooring post, nearer than before. | Greet: "Bridge up, they wait. Bridge down, they come. So: timing." |

## Film 5. Friday: "The last bridge" (20 s)

The station square at dusk, the `frame_bridge` light from `storyboard.py`, but the bridge is still whole.

| Time | Shot | Caption |
|---|---|---|
| 0.0 to 6.0 | At the cart. Henk opens his cash box: one coin. He looks at Greet. Behind them shop fronts with shutters half down and blank boards in the windows. | Day card: FRIDAY. Henk: "Quiet day, Greet." |
| 6.0 to 13.0 | Koos kneels at the near end of the causeway beside a red plunger box; a wire runs along the bridge between builders' fences. He looks up. | Koos: "They wait. The bridges come down again. Unless they do not." then "They were going to rebuild it in 2031 anyway." |
| 13.0 to 20.0 | Greet in hi-vis vest and white hard hat looks across the water. On the far side visitors are arriving; the Girl with the red suitcase waves. Slow push in on the plunger. | Greet: "One quiet week. That is all I ask." |

## Film 6. Saturday: "Quiet" (35 s, no captions, no music)

The square after the blast. Cold, grey, nothing moves. This is the serious film: long takes, real light, natural sound only.

| Time | Shot |
|---|---|
| 0.0 to 5.0 | The poster camera. Dust settles over the cut causeway; the dusk light of Friday drains to grey. |
| 5.0 to 12.0 | Hold on the wide empty square (the `frame_quiet` picture). A flag rope ticks against a pole. |
| 12.0 to 17.0 | Close: Henk's cart, shut, the fish sign hanging limp. One coin on the paving. |
| 17.0 to 22.0 | The station clock at 09:14. Below it the doors: nobody comes out. The Preacher alone on his crate, megaphone lowered. |
| 22.0 to 28.0 | The heron walks slowly across the empty tram tracks, close to camera. |
| 28.0 to 35.0 | Greet and Henk on a bench by the shut cart, seen from behind and to the side. She takes a small photograph from her apron and looks at it; we see it: a sepia picture of this square, a young woman with one suitcase, a young man at a herring cart. She looks up. Across the gap the Girl sits alone on her red suitcase. |

## Film 7. Sunday: "The first herring" (20 s)

Warm gold morning, the `frame_herring` picture from `storyboard.py`.

| Time | Shot | Caption |
|---|---|---|
| 0.0 to 6.0 | The plank footbridge across the gap. The Girl walks over it with the red suitcase toward the cart. Scaffolding on the broken ends. | Day card: SUNDAY, 09:14 |
| 6.0 to 13.0 | At the cart (the `frame_herring` shot). Greet holds out a herring. The Girl takes it. Henk lifts the awning. | Girl: "Excuse me. Do you know where I can get a herring? My oma said I had to try one. She was from here." then Greet: "First one is free." |
| 13.0 to 20.0 | Wider. A few more visitors come over the plank. The heron beside the cart. Greet rings a bike bell at one of them who has wandered into the bike lane. | Greet: "Welcome to Amsterdam. Stay out of the bike lane." |

## Sound cue list format

One JSON file per film: `{"duration": 15.0, "cues": [ {"t": 0.0, "cue": "amb_night_street", "dur": 15.0, "gain": 0.8}, {"t": 5.2, "cue": "window_open"}, {"t": 5.8, "cue": "babble", "who": "greet", "dur": 2.4, "mood": "grumpy"} ]}`. Times are seconds from the start of the film. `tools/audio/story_sfx.py <cues.json> <out.wav>` renders it. Speech is toy babble, never words. Cue names:

- Beds (need `dur`): `amb_square`, `amb_station_hall`, `amb_night_street`, `amb_street_morning`, `amb_canal`, `amb_dusk`, `amb_quiet` (wind, water, a flag rope ticking), `crowd` (with `gain` for size), `organ` (the street organ tune; `level` 5 = full band down to 1 = one instrument, 0 = a single note).
- One-shots: `wheelie_cases` (takes `dur`), `bike_bell`, `tram_bell`, `gull`, `heron_croak`, `singing_lads` (takes `dur`), `giggle`, `window_open`, `door_open`, `door_slam`, `broom_sweep`, `bikes_domino`, `keys_jingle`, `bridge_creak` (takes `dur`), `megaphone_squeal`, `cash_box`, `coin`, `plunger_click`, `explosion_far`, `dust_settle` (takes `dur`), `flag_rope`, `footsteps` (takes `dur`), `paper_rustle`, `oranges_roll`, `whoosh`.
- Voices: `babble` with `who` = `greet`, `henk`, `koos`, `girl`, `preacher`, `dur`, and optional `mood` = `grumpy`, `cheerful`, `soft`, `shout`.
