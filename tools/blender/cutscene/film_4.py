#!/usr/bin/env python3
"""Film 4, Thursday: "Raise the bridges". Fifteen seconds on the canal ring under a grey lid.

    python tools/blender/cutscene/film_4.py --out <scratch> animatic        # every shot, half size, 8 samples
    python tools/blender/cutscene/film_4.py --out <scratch> render [--shot N] [--part i/n]
    python tools/blender/cutscene/film_4.py --out <scratch> encode          # -> poc/media/film_4_thursday.mp4 + .jpg
    python tools/blender/cutscene/film_4.py --out <scratch> sheet [frames]
    python tools/blender/cutscene/film_4.py --out <scratch> still 60 200    # single frames, quick, scratch only
    python tools/blender/cutscene/film_4.py --out <scratch> status
    python tools/blender/cutscene/film_4.py cues                            # -> tools/audio/cues/film_4.json

Shots (24 fps, frames 0..359; docs/story/screenplay.md, Film 4):
    1   0.0- 5.0 s  from the quay: Koos on the deck of his houseboat holds up a big iron ring of keys and
                    jingles it; Greet above him on the quay, hi-vis vest over her apron, megaphone in her hand,
                    leans in to look at the keys, begins to smile and lifts the megaphone; down the canal
                    behind them the white drawbridge, the tour group already on its way to it
    2   5.0-11.0 s  the drawbridge from the water: a tour group marches on to it behind its guide, the two
                    leaves lift in front of them, they bunch up at the edge; a cargo bike, a cyclist and a
                    crocodile of school children pull up behind them and are stuck too
    3  11.0-15.0 s  Greet on the quay lowers the megaphone, satisfied, and says her line; the heron watches from
                    a mooring post in the foreground, nearer than in the earlier films
The set is story_sets.set_canal_ring_overcast() (flat grey light, colour about 60%); the cast is story_cast.py
and the pack figures. Nothing is keyframed: update(frame) poses every toy and the bridge, on twos, and no camera
moves, so every second frame is rendered and held. Nobody bounces much any more (BOUNCE). The pipeline (commands,
scratch layout, resuming) is film_1.py's. Koos is built mirrored so that the keys are in the hand nearest Greet.
Greet is mirrored too (the megaphone on our side of her). The cargo bike is the pack's cargo_bike_parent with a
baker's tray of loaves over the front of its box. No text, logos or symbols anywhere.
"""
import math
import os
import random
import sys
from types import SimpleNamespace

sys.dont_write_bytecode = True

import bpy  # must come first: it registers bmesh/mathutils
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import film_1 as f1  # noqa: E402  (the pipeline and the small animation helpers)
import story_sets as ss  # noqa: E402

sb, sc, ca = f1.sb, f1.sc, f1.ca
FPS = f1.FPS
smooth, ramp, track, snap, talking, show, camera = f1.smooth, f1.ramp, f1.track, f1.snap, f1.talking, f1.show, f1.camera

SHOTS = {1: (0, 120), 2: (120, 264), 3: (264, 360)}
TOTAL = 360
STEP = {1: 2, 2: 2, 3: 2}
SAMPLES = {1: 28, 2: 24, 3: 28}
POSTER = 228
GRADE = "eq=saturation=0.6:contrast=0.96,colorbalance=bs=0.03:bm=0.02"   # Thursday: colour about 60% (the set's)

BOUNCE = 0.35                    # Thursday: nobody bounces much any more
KOOS_SCALE = sb.TOY * 1.05
KEYS = 1.5                       # the ring of keys, larger than life
HERON_SCALE = 0.9
BRIDGE_UP = 62.0                 # degrees
T_LIFT = (5.3, 9.2)              # the leaves go up

KOOS_LINES = [(1.35, [0.18, 0.14, 0.2, 0.16, 0.2, 0.2, 0.14, 0.28, -0.32, 0.2, 0.2, 0.32])]    # "Keys to every ... Do not ask."
GREET_LINES = [(11.7, [0.2, 0.22, -0.08, 0.16, 0.26, -0.22, 0.2, 0.22, -0.08, 0.16, 0.26, -0.3, 0.26, -0.14, 0.18, 0.28])]
BELLS = [7.7, 8.15, 8.5, 8.95, 9.3, 9.75, 10.3]


class Route:
    """A walk along a polyline that ends at time t_end; before its start the walker comes in along the first leg."""

    def __init__(self, pts, t_end, v, yaw_end=None):
        self.pts = [Vector(p) for p in pts]
        self.cum = [0.0]
        for a, b in zip(self.pts, self.pts[1:]):
            self.cum.append(self.cum[-1] + (b - a).length)
        self.t_end, self.v, self.yaw_end = t_end, v, yaw_end

    def at(self, t):
        """(x, y, yaw, moving)."""
        s = self.cum[-1] - self.v * (self.t_end - t)
        if s >= self.cum[-1]:
            a, b = self.pts[-2], self.pts[-1]
            yaw = self.yaw_end if self.yaw_end is not None else ca.heading(b.x - a.x, b.y - a.y)
            return b.x, b.y, yaw, 0.0
        k = 0
        while k < len(self.cum) - 2 and s > self.cum[k + 1]:
            k += 1
        a, b = self.pts[k], self.pts[k + 1]
        u = (s - self.cum[k]) / max(1e-6, self.cum[k + 1] - self.cum[k])
        p = a + (b - a) * u
        yaw = ca.heading(b.x - a.x, b.y - a.y)
        if k + 2 < len(self.pts) and self.cum[k + 1] - s < 0.8:        # round the corner
            c = self.pts[k + 2]
            d = (ca.heading(c.x - b.x, c.y - b.y) - yaw + math.pi) % (2 * math.pi) - math.pi
            yaw += d * 0.5 * (1 - (self.cum[k + 1] - s) / 0.8)
        elif k > 0 and s - self.cum[k] < 0.8:
            z = self.pts[k - 1]
            d = (ca.heading(a.x - z.x, a.y - z.y) - yaw + math.pi) % (2 * math.pi) - math.pi
            yaw += d * 0.5 * (1 - (s - self.cum[k]) / 0.8)
        return p.x, p.y, yaw, 1.0


def bakers_tray(parent):
    """A baker's tray of loaves, to sit over the box of the cargo bike (model units of the pack figure)."""
    sc.Part.scale = 1.0
    p = sc.Part("bakers_tray")
    p.box("sc_crate", (0, 0, 0.0), (0.74, 0.92, 0.06))
    for sx in (-1, 1):
        p.box("sc_crate_b", (sx * 0.37, 0, 0.07), (0.04, 0.92, 0.14))
    for k, (x, y, rz) in enumerate(((-0.2, -0.26, 8), (0.16, -0.22, -12), (-0.12, 0.08, 20), (0.2, 0.2, -6),
                                    (-0.2, 0.34, -15), (0.02, -0.02, 70))):
        p.ball("sc_crate" if k % 2 else "sc_bench", (x, y, 0.14 + 0.05 * (k == 5)), scale=(0.09, 0.2, 0.08),
               rot=(0, 0, rz), sub=1)
    ob = p.build(parent)
    ob.rotation_mode = "XYZ"
    sc.Part.scale = sc.PART_SCALE
    return ob


def build():
    s = ss.set_canal_ring_overcast()
    scene = s["scene"]
    bpy.data.objects.remove(s["cam"])
    people = ca.new_collection("cast")
    rnd = random.Random(44)
    S = SimpleNamespace(scene=scene, set=s)
    sc.Part.scale = sc.PART_SCALE

    deck = Vector(s["boat_deck"])
    BX = s["bridge_x"]
    edge = min(s["bridge_edges"])                       # y of the south fixed end at the opening
    posts = s["mooring_posts"]

    def mirror(root, scale):
        root.scale = (-scale, scale, scale)

    # ---- shot 1: Koos on his deck, Greet on the quay; down the canal behind them, the drawbridge ----
    KOOS_AT = Vector((deck.x - 0.3, deck.y - 1.35))
    GREET1_AT = Vector((deck.x + 3.0, -13.6))
    CAM1 = Vector((deck.x - 6.5, -14.6, 1.9))
    koos = sc.koos(None, "keys", "hold_up", mood="grumpy")
    koos_yaw = ca.heading(0.15, -1.0)
    show(koos.root, KOOS_AT, koos_yaw, KOOS_SCALE, z=deck.z)
    mirror(koos.root, KOOS_SCALE)                       # mirrored: the keys on Greet's side
    koos.key_ring.scale = (KEYS,) * 3
    koos_arm = koos.arm_r.rotation_euler.copy()
    koos_arm.x -= math.radians(30)                      # the ring held high, clear of his head, against the water
    greet = sc.greet(None, "hivis", "stand", mood="grumpy")     # mirrored too: the megaphone on our side of her
    greet1_yaw = ca.heading(-0.8, 0.6)
    arm_r0 = greet.arm_r.rotation_euler.copy()
    cam1 = camera(scene, "cam1", CAM1, (deck.x + 2.0, -11.6, 0.9), 40.0, focus=(GREET1_AT.x, GREET1_AT.y, 1.8), fstop=5.6)

    # ---- shot 3: Greet further along the quay, the heron on the mooring post in front of her ----
    post = min(posts, key=lambda q: abs(q[0] - (deck.x + 10.4)) + abs(q[1] + 10.4))
    GREET3_AT = Vector((post[0] - 2.0, -13.5))
    CAM3 = Vector((post[0] + 5.7, -12.2, 1.9))
    greet3_yaw = ca.heading(0.9, 0.45)                  # she looks down the canal at the bridge
    cam3 = camera(scene, "cam3", CAM3, (CAM3.x - 9.95, CAM3.y + 1.05, 1.5), 38.0,
                  focus=(GREET3_AT.x, GREET3_AT.y, 2.0), fstop=4.0)
    heron = ca.cast("heron", people, HERON_SCALE)
    heron_yaw = ca.heading(0.9, 0.45)
    heron.location, heron.rotation_euler = (post[0], post[1], post[2]), (0, 0, heron_yaw)

    # ---- shot 2: the south half of the bridge from the water, side on ----
    cam2 = camera(scene, "cam2", (BX - 15.5, -7.5, 2.4), (BX + 0.5, -8.3, 1.9), 27.0)
    S.cams = {1: cam1, 2: cam2, 3: cam3}

    frames2 = list(range(0, TOTAL, 2))
    walkers = []

    def walker(slug, route, scale=sb.TOY, bounce=BOUNCE, wobble=0.0, phase=None, turn=None):
        ob = ca.cast(slug, people, scale)
        w = f1.Walker(ob, rnd, bounce=bounce)
        if phase is not None:                           # they march in step
            w.freq, w.phase = 2.6, phase
        for f in frames2:
            t = f / FPS
            x, y, yaw, moving = route.at(t)
            if not moving:
                if turn is not None:                    # (time, yaw): turns round once it has stopped
                    yaw += (turn[1] - yaw) * ramp(t, turn[0], turn[0] + 0.5)
                yaw += math.radians(wobble) * math.sin(2 * math.pi * 0.8 * t + 7.0 * len(walkers))
            w.rows.append((x, y, yaw, moving if bounce else 0.0, 0.0))      # wheels do not hop
        walkers.append(w)
        return w

    # the tour group: the guide and three clusters behind, along the south quay and on to the bridge
    col_x = BX + 0.2
    stops = [edge - 0.95, edge - 2.4, edge - 3.6, edge - 4.9]
    side = [0.0, -0.9, 1.0, -0.5]
    gap, v = 2.9, 1.5
    t0 = 6.9
    for k, slug in enumerate(["boss_tour_guide", "tour_group", "tour_group", "tour_group"]):
        x = col_x + side[k]
        t_end = t0 + (k * gap - (stops[0] - stops[k])) / v
        walker(slug, Route([(BX + 22.0, -16.4), (x + 0.4, -15.6), (x, stops[k])], t_end, v), bounce=BOUNCE * 1.3,
               wobble=5.0 if k else 0.0, phase=0.5 * (k % 2),
               turn=(7.6, ca.heading(-0.6, -0.8)) if k == 0 else None)

    # behind them: the baker's cargo bike, a cyclist, a crocodile of school children
    cargo = walker("cargo_bike_parent", Route([(BX + 40.0, -18.2), (BX - 1.5, -17.0), (BX - 1.3, edge - 6.6)], 8.3, 3.2),
                   bounce=0.0, wobble=2.5)
    tray = bakers_tray(cargo.ob)
    tray.location, tray.scale = TRAY_AT, (TRAY_SCALE,) * 3
    walker("rental_biker", Route([(BX + 52.0, -17.4), (BX + 2.2, -16.6), (BX + 1.2, edge - 8.7)], 9.0, 3.4),
           bounce=0.0, wobble=4.0)
    for k in range(2):
        end = Vector((BX - 2.4 - 3.6 * k, -14.7 - 1.3 * k))
        walker("school_trip", Route([(BX - 34.0, -18.0), end + Vector((-4.0, -1.6)), end], 9.4 + 0.5 * k, 1.3),
               bounce=BOUNCE, wobble=3.0)

    def update(f):
        n = 1 if f < SHOTS[2][0] else (2 if f < SHOTS[3][0] else 3)
        f2 = (f // 2) * 2
        t = f2 / FPS
        fa = f / FPS

        ss.pose_drawbridge(s["bridge"], BRIDGE_UP * (ramp(t, *T_LIFT) + 0.012 * f1.ring(t, T_LIFT[1], 1.2, 2.5)))
        for w in walkers:
            w.pose(f2)

        # ---- Koos: holds the ring up, shakes it, talks ----
        talk_k = talking(t, KOOS_LINES)
        jingle = (f1.ring(fa, 0.55, 3.2, 2.2) if fa >= 0.55 else 0.0) + (f1.ring(fa, 4.0, 3.2, 2.5) if fa >= 4.0 else 0.0)
        lift = ramp(t, 0.15, 0.6)
        koos.arm_r.rotation_euler = (koos_arm.x + math.radians(38 * (1 - lift)), koos_arm.y + math.radians(13 * jingle),
                                     koos_arm.z)
        koos.key_ring.rotation_euler = (0.0, math.radians(24 * jingle), 0.0)
        koos.head.rotation_euler = (math.radians(-12 + (2.0 if talk_k else 0.0)), 0.0,
                                    math.radians(track(t, [(0.0, 34), (3.3, 34), (3.7, -20), (4.4, -20), (4.8, 34)])))
        koos.body.rotation_euler = (0.0, 0.0, math.radians(6 * math.sin(1.3 * t)) if t > 4.0 else 0.0)
        sc.set_brows(koos, track(t, [(0.0, -26), (1.2, -26), (1.5, -6), (3.2, -6), (3.6, -30), (5.0, -30)]))
        sc.set_mouth(koos, "open" if talk_k else ("smile" if 0.6 < t < 1.35 else "frown"))
        koos.root.location.z = deck.z + 0.03 * BOUNCE * abs(math.sin(math.pi * 2.0 * t)) * (1.0 if talk_k else 0.0)

        # ---- Greet (mirrored, so head and body turns are too) ----
        if n != 3:
            show(greet.root, GREET1_AT, greet1_yaw, sb.HERO)
            # she looks at Koos, at the keys, leans in; the megaphone comes up a little: and she smiles
            lean = track(t, [(0.0, 0), (1.5, 0), (2.0, 7), (3.4, 7), (3.9, 0)])
            greet.body.rotation_euler = (math.radians(lean), 0.0, 0.0)
            greet.head.rotation_euler = (math.radians(track(t, [(0.0, 6), (1.4, 6), (1.9, 12), (3.4, 12), (3.9, 2)])
                                                      + 5 * f1.ring(fa, 4.35, 1.8, 4.0) * (fa >= 4.35)),
                                         0.0, math.radians(track(t, [(0.0, -14), (3.6, -14), (4.1, 10), (5.0, 10)])))
            greet.arm_r.rotation_euler = (arm_r0.x + math.radians(track(t, [(0.0, 42), (3.9, 42), (4.5, 8), (5.0, 8)])),
                                          arm_r0.y, arm_r0.z)
            sc.set_brows(greet, track(t, [(0.0, -22), (1.2, -22), (1.6, 6), (3.2, 6), (3.8, -14), (5.0, -14)]))
            sc.set_mouth(greet, "frown" if t < 1.5 else ("flat" if t < 3.9 else "smile"))
        else:
            show(greet.root, GREET3_AT, greet3_yaw, sb.HERO)
            down = ramp(t, 11.0, 11.6)                 # the megaphone comes down
            greet.arm_r.rotation_euler = (arm_r0.x + math.radians(-30 * (1 - down) + 40 * down), arm_r0.y, arm_r0.z)
            talk = talking(t, GREET_LINES)
            # she watches the bridge, then turns to us for "So: timing."
            greet.body.rotation_euler = (math.radians(-3 * down), 0.0, 0.0)
            greet.head.rotation_euler = (math.radians(2 + (2.0 if talk else 0.0) + 5 * f1.ring(fa, 14.45, 2.0, 5.0) * (fa >= 14.45)),
                                         0.0, math.radians(track(t, [(11.0, -8), (13.0, -8), (13.5, 16), (15.0, 16)])))
            sc.set_brows(greet, track(t, [(11.0, -24), (11.6, -24), (11.9, -8), (13.6, -8), (13.9, -18), (15.0, -18)]))
            sc.set_mouth(greet, "open" if talk else ("flat" if t < 11.5 else "smile"))
        mirror(greet.root, sb.HERO)

        # ---- the heron: looks at the bridge, then at her ----
        heron.rotation_euler = (0.0, 0.0, heron_yaw + math.radians(track(t, [(0.0, 0), (11.8, 0), (12.2, -55), (15.0, -55)])))

    S.update = update
    return S


TRAY_AT = (0.0, -0.62, 0.74)     # over the box of the cargo bike, in the model's own units
TRAY_SCALE = 1.0


def cues():
    c = [
        {"t": 0.0, "cue": "amb_canal", "dur": 15.0, "fade_in": 0.4, "gain": 0.9},
        {"t": 0.0, "cue": "organ", "dur": 15.0, "level": 2, "gain": 0.18, "far": 0.85, "pan": 0.4, "fade_in": 1.0,
         "fade_out": 1.5},
        {"t": 0.55, "cue": "keys_jingle", "pan": -0.3},
        {"t": 1.35, "cue": "babble", "who": "koos", "dur": 2.5, "pan": -0.3},
        {"t": 4.0, "cue": "keys_jingle", "pan": -0.3, "gain": 0.8},
        {"t": 5.05, "cue": "megaphone_squeal", "gain": 0.8, "far": 0.5, "pan": -0.6},
        {"t": 5.0, "cue": "footsteps", "dur": 2.6, "gain": 0.6, "pan": 0.4, "fade_out": 0.6},
        {"t": T_LIFT[0], "cue": "bridge_creak", "dur": round(T_LIFT[1] - T_LIFT[0] + 0.3, 2), "pan": 0.0},
        {"t": 7.0, "cue": "crowd", "dur": 4.0, "gain": 0.22, "pan": 0.3, "fade_in": 0.6, "fade_out": 0.8},
    ]
    c += [{"t": tb, "cue": "bike_bell", "pan": round(0.45 + 0.12 * (k % 3), 2), "gain": round(0.7 + 0.1 * (k % 2), 2)}
          for k, tb in enumerate(BELLS)]
    c += [
        {"t": 11.05, "cue": "bike_bell", "gain": 0.3, "far": 0.8, "pan": 0.6},
        {"t": 11.7, "cue": "babble", "who": "greet", "dur": 3.2, "mood": "grumpy", "pan": -0.15},
        {"t": 12.3, "cue": "heron_croak", "gain": 0.7, "pan": 0.45},
        {"t": 13.6, "cue": "bike_bell", "gain": 0.25, "far": 0.85, "pan": 0.6},
    ]
    c.sort(key=lambda q: q["t"])
    return {"note": "Film 4, Thursday: Raise the bridges. Shots 0-5 s Koos and the keys, 5-11 s the drawbridge "
                    "lifts in front of the tour group, 11-15 s Greet lowers the megaphone, the heron beside her. "
                    "Captions: Koos 1.35 s, Greet 11.7 s. The bridge lifts 5.3-9.2 s; the bells start at 7.7 s.",
            "duration": 15.0, "shots": [0.0, 5.0, 11.0], "cues": c}


FILM = f1.Film("film_4_thursday", SHOTS, build, STEP, SAMPLES, POSTER, cues, "film_4.json", grade=GRADE, doc=__doc__)

if __name__ == "__main__":
    f1.main(FILM)
