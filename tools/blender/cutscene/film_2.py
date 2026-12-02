#!/usr/bin/env python3
"""Film 2, Tuesday: "One night's sleep". Fifteen seconds in De Wallen at 02:40.

    python tools/blender/cutscene/film_2.py --out <scratch> animatic        # every shot, half size, 8 samples
    python tools/blender/cutscene/film_2.py --out <scratch> render [--shot N] [--part i/n]
    python tools/blender/cutscene/film_2.py --out <scratch> encode          # -> poc/media/film_2_tuesday.mp4 + .jpg
    python tools/blender/cutscene/film_2.py --out <scratch> sheet [frames]
    python tools/blender/cutscene/film_2.py --out <scratch> still 60 200    # single frames, quick, scratch only
    python tools/blender/cutscene/film_2.py --out <scratch> status
    python tools/blender/cutscene/film_2.py cues                            # -> tools/audio/cues/film_2.json

Shots (24 fps, frames 0..359; docs/story/screenplay.md, Film 2):
    1   0.0- 5.0 s  down the north quay: a stag party weaves towards us arm in arm, singing; the heron on a
                    mooring post; at the end a window lights up above them
    2   5.0-10.0 s  the window from the quay below: it opens, Greet in nightgown and curlers leans out with her
                    thermos, looks down at them and says her line
    3  10.0-13.5 s  the green door from across the water: two visitors float out of it on their sides, giggling,
                    and drift into the row of bikes at the railing; the bikes go down like dominoes; windows
                    light up one after another along the street; the Girl with the red suitcase walks through
                    behind, looking at her phone
    4  13.5-15.0 s  Greet at her window again for the end of her line; the neighbours' windows light up
Shot 4 is not in the screenplay's table: it is there so that her face is in the picture while she speaks.
The set is story_sets.set_wallen_night() (wet cobbles, lanterns, the green neon, red curtains); the cast is
story_cast.py and the pack figures. Nothing is keyframed: update(frame) poses every toy, bike, window and lamp,
on twos, and no camera moves, so every second frame is rendered and held. The pipeline (commands, scratch layout,
resuming) is film_1.py's. A few real lamps are added where the action is. No text, logos or symbols anywhere.
"""
import math
import os
import random
import sys
from types import SimpleNamespace

sys.dont_write_bytecode = True

import bpy  # must come first: it registers bmesh/mathutils
from mathutils import Euler, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import film_1 as f1  # noqa: E402  (the pipeline and the small animation helpers)
import story_sets as ss  # noqa: E402

sb, sc, ca = f1.sb, f1.sc, f1.ca
FPS = f1.FPS
smooth, ramp, track, snap, talking, show, camera = f1.smooth, f1.ramp, f1.track, f1.snap, f1.talking, f1.show, f1.camera

SHOTS = {1: (0, 120), 2: (120, 240), 3: (240, 324), 4: (324, 360)}
TOTAL = 360
STEP = {1: 2, 2: 2, 3: 2, 4: 2}
SAMPLES = {1: 32, 2: 32, 3: 32, 4: 32}
POSTER = 296
GRADE = "eq=saturation=1.05"     # Tuesday: still full colour (the set's own grade)

BOUNCE = 0.85                    # Tuesday: nearly Monday's bounce
GIRL_SCALE = sb.TOY * 0.9
HERON_SCALE = 0.9

GREET_LINES = [(6.9, [0.16, 0.22, 0.2, -0.08, 0.16, 0.14, 0.22, 0.2, 0.18, -0.1, 0.2, 0.2, 0.14, 0.3]),   # "My sister ..."
               (10.25, [0.16, 0.16, 0.14, 0.2, 0.26, -0.3, 0.16, 0.16, 0.18, 0.22, 0.3]),   # "They go in walking. They come out floating."
               (13.65, [0.2, 0.16, 0.12, 0.2, 0.16, 0.18, 0.3])]                             # "Keep them away from that door."
T_LIGHT = 5.15                   # her window lights up
T_OPEN = 5.75                    # and opens
T_HIT = 11.55                    # the first floater reaches the bikes
DOMINO = 0.13                    # seconds from one bike to the next
T_WINDOWS = T_HIT + 0.35         # the street wakes up
WINDOW_GAP = 0.12


def build():
    s = ss.set_wallen_night()
    scene = s["scene"]
    bpy.data.objects.remove(s["cam"])
    col = s["col"]
    people = ca.new_collection("cast")
    rnd = random.Random(22)
    S = SimpleNamespace(scene=scene, set=s)
    sc.Part.scale = sc.PART_SCALE
    bpy.context.view_layer.update()

    win = s["window"]
    sill = Vector(win["sill"])
    gstep = Vector(s["green_step"])
    gh = s["green_house"]
    door_at = Vector(ss.house_point(gh, gh["door_centre"]))        # the green door, on the line of the front
    bikes = s["domino_bikes"]                                       # west to east
    bike0 = Vector(bikes[0].location)

    # ---- real light where the action is: the lantern under her window, one for the bikes, one on her face ----
    lamps = sorted((p for _o, p in s["lamps"]), key=lambda p: (p[0] - sill.x) ** 2 + (p[1] - sill.y) ** 2)
    near = next(p for p in lamps if p[1] > 0 and p[0] < sill.x)
    ss.lamp_light(col, (near[0], near[1], near[2] - 0.15), 2600.0)
    ss.lamp_light(col, (bike0.x + 3.0, bike0.y + 3.4, 4.6), 700.0, name="bike_fill")
    face_fill = ss.lamp_light(col, (sill.x + 2.2, sill.y - 4.2, sill.z - 0.6), 0.0, (1.0, 0.82, 0.62), 0.8, "face_fill")

    # ---- shot 1: the quay, the stag party, the heron ----
    cam1 = camera(scene, "cam1", (sill.x - 5.7, 10.2, 2.0), (sill.x + 25.0, 8.6, 4.2), 24.0)
    post_at = (sill.x + 5.3, 3.6)
    _, post_top = ss.mooring_post(col, post_at)
    heron = ca.cast("heron", people, HERON_SCALE)
    heron_yaw = ca.heading(0.5, 0.85)
    heron.location, heron.rotation_euler = post_top, (0, 0, heron_yaw)

    frames2 = list(range(0, TOTAL, 2))
    party = []
    X_STOP = sill.x - 0.6                               # they come to a stop under her window, still singing

    def lad(slug, back, side, phase, scale=sb.TOY):
        w = f1.Walker(ca.cast(slug, people, scale), rnd, bounce=BOUNCE)
        w.freq, w.phase = 2.4, phase                    # arm in arm: they hop and sway together
        for f in frames2:
            t = f / FPS
            # distance along the quay: walking west, stopping under the window, lurching on at the end
            d = 1.5 * min(t, 5.4) + 1.4 * max(0.0, t - 9.2)
            x = X_STOP + 8.1 - d + back
            weave = 0.5 * math.sin(0.95 * t + 0.25 * back)
            y = 9.55 + side + weave
            moving = 1.0 if (t < 5.4 or t > 9.2) else 0.55
            yaw = ca.heading(-1.0, 0.5 * 0.95 * math.cos(0.95 * t + 0.25 * back) * (1.0 if moving == 1.0 else 0.2))
            if moving < 1.0:                             # singing up at the window
                yaw += math.radians(-28) * ramp(t, 6.0, 6.6) * (1.0 - ramp(t, 8.9, 9.2))
            sway = math.radians(9) * math.sin(math.pi * 1.2 * t + 0.4 * back)
            w.rows.append((x, y, yaw, moving, sway))
        party.append(w)

    lad("walker_stag_party", 0.0, -1.15, 0.0)
    lad("walker_stag_party", 0.15, 0.0, 0.0, sb.TOY * 1.04)
    lad("pub_crawler", 0.05, 1.15, 0.0)
    lad("pub_crawler", 2.3, -0.55, 0.5, sb.TOY * 0.97)
    lad("walker_stag_party", 2.5, 0.75, 0.5, sb.TOY * 0.98)

    # ---- shots 2 and 4: Greet at her window ----
    greet = sc.greet(None, "night", "lean_out", mood="grumpy")
    GZ = sill.z - greet.sill * sb.HERO + 0.03
    GREET_AT = Vector((sill.x, sill.y + 0.45))
    GREET_IN = Vector((sill.x, sill.y + 1.9))
    greet_yaw = win["yaw"]
    arm_r0 = greet.arm_r.rotation_euler.copy()
    body0 = greet.body.rotation_euler.copy()
    cam2 = camera(scene, "cam2", (sill.x + 3.5, sill.y - 7.4, 3.3), (sill.x + 0.15, sill.y, sill.z + 0.95), 50.0,
                  focus=(sill.x, sill.y, sill.z + 1.0), fstop=4.0)
    north_near = sorted(s["dark_windows_north"], key=lambda w: (w.matrix_world.translation - Vector((sill.x, sill.y, sill.z + 1))).length)[:8]

    # ---- shot 3: the green door from across the water, from quay height: the quay wall fills the lower third ----
    cam3 = camera(scene, "cam3", (bike0.x + 2.9, 1.5, 0.0), (bike0.x + 2.3, door_at.y, 2.05), 28.0)
    door_ob = s["green_door"]
    door_z0 = door_ob.rotation_euler.z
    floaters = []
    for k, (slug, scale) in enumerate((("space_cake_wanderer", sb.TOY), ("space_cake_wanderer", sb.TOY * 0.92))):
        ob = ca.cast(slug, people, scale)
        floaters.append((ob, scale, k))
    HC = 1.15                                           # the middle of a toy above its feet (model units)
    P0 = Vector((door_at.x, door_at.y + 0.9, gh["stoop"] + 1.55))
    P1 = Vector((door_at.x + 0.1, door_at.y + 3.6, 2.9))
    P2 = Vector((bike0.x - 0.35, bike0.y - 0.5, 1.75))
    P3 = Vector((bike0.x + 2.6, bike0.y - 0.9, 2.5))
    P4 = Vector((bike0.x + 5.4, bike0.y - 0.4, 3.3))

    def bez(a, b, c, u):
        return a.lerp(b, u).lerp(b.lerp(c, u), u)

    def float_at(t, k):
        """Where a floater's middle is, and how it lies (roll about its nose, yaw)."""
        t -= 0.75 * k                                   # the second one a little behind, and higher
        if t < T_HIT:
            u = min(max((t - (T_HIT - 2.1)) / 2.1, -0.3), 1.0)
            p = bez(P0, P1, P2, u) if u >= 0 else P0 + (P0 - P1) * (-u) * 0.6
        else:
            u = min((t - T_HIT) / 3.2, 1.0)
            p = bez(P2, P3, P4, u)
        p = p + Vector((0.5 * k, -0.2 * k, 0.75 * k + 0.12 * math.sin(2 * math.pi * 0.9 * t + k)))
        roll = math.radians(78 + 14 * math.sin(1.3 * t + 2.0 * k)) * (-1 if k else 1)
        yaw = ca.heading(-0.2 + 0.4 * k, 1.0) + math.radians(18) * math.sin(0.8 * t + k)
        return p, roll, yaw

    # the windows that wake up, along the south row from the green door outwards, then her own neighbours
    def wpos(w):
        return w.matrix_world.translation

    street = [w for w in s["dark_windows_south"] if abs(wpos(w).x - bike0.x - 2.3) < 17.0 and wpos(w).z < 13.0]
    street.sort(key=lambda w: abs(wpos(w).x - door_at.x) + 0.35 * wpos(w).z + rnd.uniform(0, 1.5))
    street = street[::2][:14] if len(street) > 20 else street[:14]
    wake = [(w, T_WINDOWS + WINDOW_GAP * i, rnd.choice((ss.WARM, ss.WARM, ss.AMBER, (1.0, 0.78, 0.5))))
            for i, w in enumerate(street)]
    wake += [(w, 13.2 + 0.22 * i, ss.WARM) for i, w in enumerate(north_near[:6])]

    # ---- the Girl: through the background, her eyes on her phone ----
    girl = sc.girl(None, "walk")
    p = sc.Part("phone")
    p.box("black", (0, 0, 0), (0.10, 0.03, 0.17))
    p.box("white", (0, -0.017, 0), (0.08, 0.004, 0.14))
    phone = p.build(girl.arm_l)
    phone.location = Vector(girl.hand_l) - Vector((0.30, 0, 1.18)) * sc.PART_SCALE + Vector((0.0, -0.02, 0.10)) * sc.PART_SCALE
    phone.rotation_euler = (math.radians(-25), 0.0, 0.0)
    girl.arm_l.rotation_euler.x -= math.radians(28)
    girl.head.rotation_euler = (math.radians(24), 0.0, math.radians(14))
    sc.set_mouth(girl, "flat")
    GIRL_Y = door_at.y + 3.3
    girl_yaw = ca.heading(-1.0, 0.0)

    S.cams = {1: cam1, 2: cam2, 3: cam3, 4: cam2}

    def update(f):
        n = next(k for k, (a, b) in SHOTS.items() if a <= f < b)
        f2 = (f // 2) * 2
        t = f2 / FPS
        fa = f / FPS

        # ---- the stag party ----
        for w in party:
            w.pose(f2)

        # ---- her window: light, leaves, Greet ----
        lit = 1.0 if t >= T_LIGHT else 0.0
        flick = 1.0 if t >= T_LIGHT + 0.25 or (T_LIGHT <= t < T_LIGHT + 0.09) else 0.0     # the bulb catches
        ss.glow(win["room"], ss.WARM, ss.WINDOW_LEVEL * 1.3 * lit * flick)
        for pane in win["panes"]:
            ss.glow(pane, ss.WARM, ss.WINDOW_LEVEL * 0.9 * lit * flick)
        win["light"].data.energy = 260.0 * lit * flick
        face_fill.data.energy = 230.0 * ramp(t, T_OPEN + 0.3, T_OPEN + 1.0)
        opened = ramp(t, T_OPEN, T_OPEN + 0.5) + 0.04 * f1.ring(t, T_OPEN + 0.5, 2.5, 4.0) * (t >= T_OPEN + 0.5)
        for leaf, rz0, rz1 in win["leaves"]:
            leaf.rotation_euler.z = rz0 + (rz1 - rz0) * opened
        out = ramp(t, T_OPEN + 0.35, T_OPEN + 0.95)
        at = GREET_IN.lerp(GREET_AT, out)
        show(greet.root, at, greet_yaw, sb.HERO, z=GZ - 0.5 * (1.0 - out))
        talk = talking(t, GREET_LINES)
        if n != 4:
            # she looks down at them, left along the quay, down again; shakes the thermos at them
            turn = track(t, [(5.0, 0), (6.5, 0), (6.8, 20), (9.2, 20), (9.6, 34), (10.0, 34)])
            nod = track(t, [(5.0, 6), (6.4, 6), (6.8, 22), (10.0, 22)])
            shake = math.sin(2 * math.pi * 2.2 * t) * (1.0 if 8.3 < t < 9.5 else 0.0)
        else:
            # across the water, at the green door: the thermos jabs at it
            turn = -16
            nod = 6
            shake = f1.ring(fa, 13.75, 2.2, 3.0) * (fa >= 13.75) * 1.6
        greet.head.rotation_euler = (math.radians(nod + (2.0 if talk else 0.0)), 0.0, math.radians(turn))
        greet.body.rotation_euler = (body0.x + math.radians(3 * f1.ring(fa, T_OPEN + 0.95, 2.0, 4.0) * (fa >= T_OPEN + 0.95)),
                                     0.0, math.radians(0.4 * turn))
        greet.arm_r.rotation_euler = (arm_r0.x - math.radians(9 * shake + (16 if n == 4 else 0)), arm_r0.y, arm_r0.z)
        sc.set_brows(greet, track(t, [(5.0, -14), (6.6, -14), (6.9, -28), (15.0, -28)]))
        sc.set_mouth(greet, "open" if talk else "frown")

        # ---- the green door, the floaters, the bikes ----
        door_ob.rotation_euler.z = door_z0 + math.radians(96) * ramp(t, 8.8, 9.4)
        for ob, scale, k in floaters:
            pm, roll, yaw = float_at(fa if n == 3 else t, k)
            e = Euler((0.0, roll, yaw), "XYZ")
            ob.rotation_euler = e
            ob.scale = (scale,) * 3
            ob.location = pm - e.to_matrix() @ Vector((0.0, 0.0, HC * scale))
        for i, b in enumerate(bikes):
            ti = T_HIT + DOMINO * i
            x = (fa - ti) / 0.34
            last = i == len(bikes) - 1
            rest = 86.0 if last else 58.0 + 2.0 * (i % 3)
            if x <= 0:
                a = 0.0
            elif x < 1:
                a = rest * x * x
            else:
                a = rest * (1.0 - 0.05 * f1.ring(fa, ti + 0.34, 5.0, 9.0))
            b.rotation_euler.y = math.radians(a)

        # ---- the street wakes up ----
        for w, t_on, colour in wake:
            ss.glow(w, colour, ss.WINDOW_LEVEL if t >= t_on else 0.0)

        # ---- the Girl ----
        gx = bike0.x + 9.6 - 1.45 * (t - 10.0)
        show(girl.root, (gx, GIRL_Y), girl_yaw, GIRL_SCALE, z=0.05 * BOUNCE * abs(math.sin(math.pi * 2.8 * t)))

        heron.rotation_euler = (0.0, 0.0, heron_yaw + math.radians(track(t, [(0.0, 0), (2.4, 0), (2.8, 40), (15.0, 40)])))

    S.update = update
    return S


def cues():
    c = [
        {"t": 0.0, "cue": "amb_night_street", "dur": 15.0, "fade_in": 0.4, "gain": 0.8},
        {"t": 0.0, "cue": "organ", "dur": 15.0, "level": 4, "gain": 0.1, "far": 0.95, "pan": 0.5, "fade_in": 1.5,
         "fade_out": 1.5},
        {"t": 0.0, "cue": "singing_lads", "dur": 5.0, "gain": 0.9, "far": 0.3, "pan": 0.1, "fade_in": 0.3},
        {"t": 5.0, "cue": "singing_lads", "dur": 4.6, "gain": 0.6, "far": 0.4, "pan": -0.3, "fade_out": 0.8},
        {"t": T_OPEN, "cue": "window_open", "pan": 0.0},
        {"t": 6.9, "cue": "babble", "who": "greet", "dur": 2.5, "mood": "grumpy", "pan": 0.0},
        {"t": 10.0, "cue": "singing_lads", "dur": 3.5, "gain": 0.2, "far": 0.9, "pan": -0.7, "fade_out": 1.5},
        {"t": 10.1, "cue": "giggle", "pan": 0.15},
        {"t": 10.25, "cue": "babble", "who": "greet", "dur": 2.25, "mood": "grumpy", "far": 0.3, "pan": -0.1},
        {"t": 11.0, "cue": "giggle", "pan": 0.1, "gain": 0.8},
        {"t": T_HIT, "cue": "bikes_domino", "pan": 0.0},
        {"t": 12.7, "cue": "giggle", "pan": -0.2, "gain": 0.7},
        {"t": 13.65, "cue": "babble", "who": "greet", "dur": 1.3, "mood": "grumpy", "pan": 0.0},
        {"t": 14.2, "cue": "giggle", "gain": 0.3, "far": 0.8, "pan": 0.2},
    ]
    return {"note": "Film 2, Tuesday: One night's sleep. Shots 0-5 s the stag party on the quay, 5-10 s Greet at her "
                    "window, 10-13.5 s the green door, the floaters and the bikes, 13.5-15 s Greet again. Captions: "
                    "Greet 6.9 s, 10.25 s (over the door shot) and 13.65 s. The window lights at 4.55 s and opens at "
                    "5.45 s; the bikes go down from 11.55 s; the street's windows light up from 11.9 s.",
            "duration": 15.0, "shots": [0.0, 5.0, 10.0, 13.5], "cues": c}


FILM = f1.Film("film_2_tuesday", SHOTS, build, STEP, SAMPLES, POSTER, cues, "film_2.json", grade=GRADE, doc=__doc__)

if __name__ == "__main__":
    f1.main(FILM)
