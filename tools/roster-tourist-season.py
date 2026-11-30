#!/usr/bin/env python3
"""Single source for the Tourist Season cast. Writes docs/cast/tourist-season.md and refreshes the
roster section of poc/plan.html (between the ROSTER markers). Run: python3 tools/roster-tourist-season.py
A leading * marks the suggested launch set. A character counts as designed when its sprite exists in
assets/sprites/tourist; the page then shows a thumbnail (written to poc/cast, needs Pillow)."""
import html, pathlib, re

ROOT = pathlib.Path(__file__).resolve().parent.parent
PREMISE = ("You live here. They are visiting. Health is Peace and Quiet; money is Tips. "
           "Lose all your peace and quiet and your house becomes a souvenir shop.")

VISITORS = [
 ("On foot", [
  ("*Selfie Tourist [m]", "The basic swarm. Cheap and numerous. Stops on bridges for a photo, briefly holding up everyone behind."),
  ("*Wheelie-Case Dragger", "Slow and weak, but the rattle on the cobbles drains your peace and quiet for as long as it is in your zone. Kill it early."),
  ("Map Reader", "Takes wrong turns at junctions, so it turns up in lanes you did not defend."),
  ("*Tour Group", "A tight cluster that moves as one behind its guide. An ideal target for anything that hits an area."),
  ("*Tour Guide [m]", "Boss. Umbrella up, megaphone on. Speeds up and shields the group behind; when the guide falls, the group scatters down side streets."),
  ("*Stag Party [m]", "A pack that gets tougher the more of them are together. Detours to any pub on the map and comes out faster."),
  ("Hen Party", "Throws confetti that blinds nearby defenders for a moment."),
  ("Pub Crawler", "Staggers at random speed. Slowing effects do not work on someone who is already this slow."),
  ("Space-Cake Wanderer", "Drifts off the route, harmless and very slow. If it reaches a build spot it sits down and blocks it until moved on."),
  ("Influencer", "Stops at every scenic spot and keeps summoning followers who copy her route. Top priority target."),
  ("Cheese Sampler", "Stops at every cheese shop on the map and gets tougher each time."),
  ("Backpacker", "A tank on foot. The enormous pack shrugs off small hits; needs a heavy hitter."),
  ("School Trip", "A fast chain of tiny children on a rope. Stop the teacher at the front and the whole chain stops."),
  ("Souvenir Hawker", "Does not hurt your peace and quiet. If it reaches your door it takes your tips instead."),
  ("Key-Box Hunter", "A holiday-let guest looking for the wrong door. Walks to one of your defenders and checks in, switching it off until removed."),
  ("Clog Tourist", "Bought wooden clogs and is wearing them. Slow, loud, and too heavy-footed to be knocked back."),
  ("Living Statue", "Does not attack. Sets up in a street and draws a crowd: visitors pause to watch, then leave with a speed boost."),
  ("Orange Legion", "Match-day event wave. Football fans in huge numbers; the chanting speeds up every visitor near them."),
  ("King's Day Crowd", "Once-a-match event wave. The streets fill with orange and market stalls block lanes."),
 ]),
 ("On wheels", [
  ("*Rental Biker", "Fast, wobbly and unable to brake. Crashes into the first thing that stops it, stunning itself and anyone nearby."),
  ("*Beer Bike [m]", "Heavy tank. Streets only, too wide for alleys and footpaths. When it breaks, its riders get off and walk."),
  ("Balance-Scooter Tour", "A line of riders following a leader. Take out the leader and the rest spin on the spot."),
  ("Scooter", "One very fast rider who weaves. Too quick for slow-firing defenders."),
  ("Bike Taxi", "Carries two passengers past your first defenders and drops them halfway down the lane."),
  ("Horse Carriage", "Slow and heavy, cannot be pushed back. Bolts if something loud goes off next to it."),
  ("Tour Bus", "Boss. Too big for small streets: parks on a main road at the edge of your zone and unloads a tour group every few seconds until destroyed."),
 ]),
 ("On water", [
  ("Pedal Boat", "Cheap water swarm. Each lands two tourists at the nearest quay."),
  ("*Canal Cruise", "Big, slow boat. Unloads six visitors at the quay nearest your house, who continue on foot."),
  ("Party Boat", "Never lands. Idles near your house and its bass drains your peace and quiet until driven off."),
  ("Paddleboarder", "Fast and fragile. The only water unit that slips under lowered bridges and closed locks."),
  ("Splash Bus", "An amphibious tour bus. Drives the streets, then takes to the canal, so it switches routes mid-attack."),
  ("Cruise Ship", "Boss. Only on maps with big water such as the IJ or a harbour. Moors and releases wave after wave until driven off."),
 ]),
 ("In the air", [
  ("*Chip-Stealing Gull [m]", "Flies straight in. Steals from your food stalls, which then misfire for a few seconds."),
  ("Heron", "Lands on a food stall and stands there eating, blocking it completely until shooed away."),
  ("Pigeon Flock", "Cheap air swarm. Weak alone, a nuisance in numbers."),
  ("Camera Drone", "Fast, ignores slowing effects, and usually belongs to an Influencer. Visitors under it hurry up for the shot."),
 ]),
]

LOCALS = [
 ("Shooters", [
  ("*Herring Cart [m]", "The all-rounder. Flings herring quickly at one target at a time. Can hit fliers."),
  ("*Cheese Catapult [m]", "Long range, slow, one heavy Gouda. The answer to tanks and bosses."),
  ("Clog Cannon", "Medium range. A clog to the head stuns one visitor."),
  ("Snack Wall", "Empties its hatch of hot croquettes in a fast burst, then needs time to restock."),
  ("Bitterballen Mortar", "Lobs a tray into a crowd. Area damage, and the molten filling keeps burning."),
  ("Gouda Roller", "Rolls a cheese wheel down the street, hitting everything in a line. Best on long straight streets."),
  ("*Hoist Beam", "Rooftops only. Uses the canal-house hoisting beam to drop a piano. Enormous single hit, very slow reload."),
  ("Balcony Oma", "Rooftops only. Swats fliers with a broom and empties a bucket on walkers below."),
 ]),
 ("Slowing and blocking", [
  ("*Stroopwafel Stand [m]", "Syrup on the street. Everything walking through it slows down."),
  ("*Bike Bell [m]", "An enraged cyclist. One furious ring knocks every visitor in range back down the street."),
  ("Frites Stand", "A mayonnaise slick. Visitors slip, fall and take extra damage while down."),
  ("Drop Dispenser", "Salty liquorice. Visitors who try it turn around and walk the wrong way for a few seconds."),
  ("*Tulip Bed", "Cheap decoy. Visitors stop to photograph it. Wilts after enough of them."),
  ("Street Organ", "Pulses of very loud music stun everything nearby and drown out Party Boats."),
  ("Windmill", "A steady headwind down one street slows everything coming toward it, fliers most of all. Also earns a trickle of tips."),
  ("Bollards", "The red-brown posts. Cheap. Stops anything on wheels; walkers squeeze through."),
  ("Bike Rack", "A tangle of parked bikes that traps the first few visitors who walk into it."),
  ("Road Works", "Fences off a street for a while. Visitors have to find another way round on the real map."),
  ("Cat in the Window", "Tiny and cheap. Distracts one visitor at a time."),
 ]),
 ("Built on a real map feature", [
  ("Drawbridge", "Built on a real bridge. Raises on a timer; anything arriving has to wait or go round."),
  ("Lock Gate", "Built on a real canal. Holds boats back."),
  ("Tram", "Only where real tram tracks cross your zone. Runs the line on a timer and bowls over anything on the rails."),
  ("Bike-Lane Stream", "Turns a street into a commuter bike lane. A stream of cyclists hits anything standing in it."),
  ("Houseboat Grump", "Waterside only. Hose and shouting. Damages and pushes back boats."),
  ("Grumpy Swan", "Patrols a stretch of canal attacking boats and paddleboarders."),
 ]),
 ("Support and money", [
  ("Brown Cafe Terrace", "Slowly restores your peace and quiet and makes neighbouring defenders work faster."),
  ("Flower Stall", "Defenders next to it fire faster."),
  ("Enforcement Officer", "Fines every visitor in range. Each fine pays you tips, and fined visitors slow down."),
  ("Stern Notice", "A sign from the council. Visitors in range lose their bonuses: guide speed, pack strength, drone hurry."),
  ("Canal Crane", "Plucks one small visitor off the street and drops them in the canal. Long wait between grabs."),
  ("Cargo-Bike Parent", "A moving defender. Patrols a stretch of street on a cargo bike, ramming visitors."),
 ]),
]

MOVES = [
 ("*Raise the Bridge", "Lift one real bridge for ten seconds. Walkers wait or reroute."),
 ("*Rain Shower", "Everyone on foot slows and ducks into the nearest cafe. Fliers are grounded."),
 ("*Payment Request", "Send your neighbour a bill for the stroopwafels and take a slice of their tips."),
 ("Headwind", "Pushes cyclists and fliers back the way they came."),
 ("Call Enforcement", "Stuns and fines everything in a small area."),
 ("Free Stroopwafels Next Door", "The stragglers of your current wave turn around and head for the neighbour instead."),
 ("Low Bridge", "No boat can pass one chosen bridge for a while."),
 ("Extra Tram", "An unscheduled tram runs the line immediately."),
 ("Dredge the Canal", "Sinks every boat on one stretch of water."),
 ("King's Day", "Once per match. Floods the neighbour's streets with an orange crowd."),
]

PLACES = [
 ("Bridges", "Natural choke points. Selfie Tourists stop on them; Drawbridges are built on them; Raise the Bridge closes them."),
 ("Canals", "A second way in. Boats use them; Lock Gates, swans and houseboats defend them."),
 ("Tram tracks", "If tracks cross your zone you can run a Tram on them."),
 ("Pubs", "Stag Parties and Pub Crawlers detour to them and leave faster."),
 ("Coffee shops", "Space-Cake Wanderers start here."),
 ("Cheese shops", "Cheese Samplers stop at each one and get tougher."),
 ("Museums and landmarks", "Tour Groups gather here before setting off; Influencers stop here."),
 ("Hotels and hostels", "Wheelie-Case Draggers and Backpackers enter from the nearest one."),
 ("A railway station", "A large spawn point with bigger waves from that side."),
 ("Markets and squares", "Open ground with many build spots; King's Day stalls appear here."),
 ("Big water (the IJ, a harbour)", "Allows the Cruise Ship boss."),
 ("Church towers", "The carillon chimes on the hour of the match clock and briefly stuns everything in earshot."),
 ("Parks", "Tulip Beds cost less here; pigeons gather."),
]

# sprite file for each character: the name in snake case, except the first nine, which carry their archetype
SPRITE = {"Selfie Tourist": "swarm_selfie_tourist", "Tour Guide": "boss_tour_guide", "Stag Party": "walker_stag_party", "Beer Bike": "tank_beer_bike",
          "Chip-Stealing Gull": "flyer_seagull", "Herring Cart": "rapid_herring_cart", "Cheese Catapult": "sniper_cheese_catapult",
          "Stroopwafel Stand": "slow_stroopwafel_stand", "Bike Bell": "knockback_bike_bell", "King's Day Crowd": "kings_day_reveller", "Balance-Scooter Tour": "segway_tour", "Cat in the Window": "cat_in_window"}
SPRITES = ROOT / 'assets/sprites/tourist'; FACES = ROOT / 'poc/cast'
# design sheets (assets/renders/sheet_<key>.png), shown full width on the review page as poc/sheets/<key>.jpg
SHEETS = [("tourist", "The first nine: four locals and five visitors"), ("tourist_foot_a", "Visitors on foot"), ("tourist_foot_b", "More visitors on foot, and in the air"),
          ("tourist_wheels_water", "Visitors on wheels and on water"), ("tourist_locals_a", "Locals: shooters and stalls"),
          ("tourist_locals_b", "Locals: blockers and weapons built on the map"), ("tourist_locals_c", "Locals: support and money")]

def slug(nm):
    return SPRITE.get(nm) or re.sub(r'[^a-z0-9]+', '_', nm.lower().replace("'", "")).strip('_')

def split(name):
    star = name.startswith('*'); name = name.lstrip('*').replace(' [m]', '')
    return name, star, (SPRITES / (slug(name) + '.png')).exists()

def faces():
    """Small thumbnails for the review page, one per designed character."""
    try:
        from PIL import Image
    except ImportError:
        print('Pillow not installed: thumbnails not refreshed'); return
    FACES.mkdir(exist_ok=True)
    for groups in (VISITORS, LOCALS):
        for _, rows in groups:
            for name, _ in rows:
                nm, _, has = split(name)
                if has: Image.open(SPRITES / (slug(nm) + '.png')).convert('RGBA').resize((120, 120), Image.LANCZOS).save(FACES / (slug(nm) + '.png'), optimize=True)
    (ROOT / 'poc/sheets').mkdir(exist_ok=True)
    for key, _ in SHEETS:
        src = ROOT / f'assets/renders/sheet_{key}.png'
        if src.exists():
            im = Image.open(src).convert('RGB'); im.resize((1500, round(1500 * im.height / im.width)), Image.LANCZOS).save(ROOT / f'poc/sheets/{key}.jpg', quality=84)

def md():
    out = ["# Tourist Season: the full cast", "", "Chosen by the owner on 2026-11-30 as the cast to build first, themed on Amsterdam.", "", PREMISE, "",
           "★ marks the suggested launch set (6 locals, 9 visitors, 3 moves). ● marks characters with a Blender model and sprite (`assets/models/tourist`, `assets/sprites/tourist`).",
           "Generated by `tools/roster-tourist-season.py`; edit that file, not this one.", ""]
    def table(title, groups):
        n = sum(len(g[1]) for g in groups); out.append(f"## {title} ({n})"); out.append("")
        for g, rows in groups:
            out.append(f"### {g}"); out.append(""); out.append("| Name | What it does |"); out.append("|---|---|")
            for name, what in rows:
                nm, star, model = split(name); out.append(f"| {'★ ' if star else ''}{nm}{' ●' if model else ''} | {what} |")
            out.append("")
    table("Visitors (the enemies)", VISITORS); table("Locals (your weapons)", LOCALS)
    out.append(f"## Moves ({len(MOVES)})"); out.append(""); out.append("Abilities on a cooldown, separate from money."); out.append(""); out.append("| Name | What it does |"); out.append("|---|---|")
    for name, what in MOVES:
        nm, star, _ = split(name); out.append(f"| {'★ ' if star else ''}{nm} | {what} |")
    out += ["", f"## Real places that change the rules ({len(PLACES)})", "", "Read from the map of wherever the house is.", "", "| Place on the map | Effect |", "|---|---|"]
    for a, b in PLACES: out.append(f"| {a} | {b} |")
    out += ["", "## Notes", "", "- Tone: affectionate. Visitors are types of tourist, never nationalities. Nothing set in the red-light district.",
            "- Every visitor should have one clear best answer among the locals, shown as an icon in the wave preview.",
            "- Anything a player can build, the other player can send the matching counter for: the same list is the send menu.", ""]
    return "\n".join(out)

def page():
    e = html.escape; parts = []
    def rows(items, faced=True):
        r = []
        for name, what in items:
            nm, star, model = split(name); tag = '<span class="star" title="Suggested for launch">★</span>' if star else ''
            face = f'<img src="cast/{slug(nm)}.png" alt="" width="56" height="56" loading="lazy">' if model else '<i class="noface" title="No design yet"></i>'
            r.append(f'<tr><td><span class="who">{face if faced else ""}<span>{e(nm)}{tag}</span></span></td><td>{e(what)}</td></tr>')
        return "".join(r)
    def block(title, groups, col):
        n = sum(len(g[1]) for g in groups); b = [f'<h3>{e(title)} <span class="count">{n}</span></h3>', '<div class="tablewrap"><table class="roster"><tbody>']
        for g, items in groups: b.append(f'<tr class="grp"><th colspan="2">{e(g)}</th></tr>' + rows(items))
        b.append('</tbody></table></div>'); return "".join(b)
    parts.append(block("Visitors: the enemies", VISITORS, "Visitor"))
    parts.append(block("Locals: your weapons", LOCALS, "Local"))
    parts.append(f'<h3>Moves <span class="count">{len(MOVES)}</span></h3><div class="tablewrap"><table class="roster"><tbody>{rows(MOVES, False)}</tbody></table></div>')
    parts.append(f'<h3>Real places that change the rules <span class="count">{len(PLACES)}</span></h3><div class="tablewrap"><table class="roster"><tbody>' + "".join(f"<tr><td>{e(a)}</td><td>{e(b)}</td></tr>" for a, b in PLACES) + '</tbody></table></div>')
    shots = "".join(f'<figure><img src="sheets/{key}.jpg" alt="{e(cap)}" width="1500" height="1000" loading="lazy"><figcaption>{e(cap)}</figcaption></figure>'
                    for key, cap in SHEETS if (ROOT / f'assets/renders/sheet_{key}.png').exists())
    parts.append(f'<h3>Design sheets</h3><div class="sheets">{shots}</div>')
    return "\n    ".join(parts)

faces()
(ROOT / 'docs/cast/tourist-season.md').write_text(md())
p = ROOT / 'poc/plan.html'; s = p.read_text()
if '<!-- ROSTER -->' in s:
    s = re.sub(r'<!-- ROSTER -->.*?<!-- /ROSTER -->', lambda m: '<!-- ROSTER -->\n    ' + page() + '\n    <!-- /ROSTER -->', s, flags=re.S); p.write_text(s)
nv = sum(len(g[1]) for g in VISITORS); nl = sum(len(g[1]) for g in LOCALS)
nd = sum(split(n)[2] for groups in (VISITORS, LOCALS) for _, rows in groups for n, _ in rows)
print(f"visitors {nv}, locals {nl}, moves {len(MOVES)}, places {len(PLACES)}; designed {nd} of {nv + nl}")
