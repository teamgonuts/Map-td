#!/usr/bin/env python3
"""Film 3, Wednesday: "Fourteen doors". Fifteen seconds in Greet's own street: a key box on every door frame.

    python tools/blender/cutscene/film_3.py --out <scratch> animatic        # every shot, half size, 8 samples
    python tools/blender/cutscene/film_3.py --out <scratch> render [--shot N] [--part i/n]
    python tools/blender/cutscene/film_3.py --out <scratch> encode          # -> poc/media/film_3_wednesday.mp4 + .jpg
    python tools/blender/cutscene/film_3.py --out <scratch> sheet [frames]
    python tools/blender/cutscene/film_3.py --out <scratch> still 60 200    # single frames, quick, scratch only
    python tools/blender/cutscene/film_3.py --out <scratch> status
    python tools/blender/cutscene/film_3.py cues                            # -> tools/audio/cues/film_3.json

Shots (24 fps, frames 0..359; docs/story/screenplay.md, Film 3):
    1   0.0- 5.0 s  her front door opens; Greet comes out in her apron with the broom, stops on the step, looks
                    up and down the street, comes down into it and plants the broom
    2   5.0-10.0 s  a slow travel east along the house fronts towards her: a grey key box on every door frame and
                    drainpipe, visitors with wheelie cases each making for a different door, one fiddling with a
                    box; she ends in a medium shot and says her line; the Girl comes up the street behind her
    3  10.0-15.0 s  at her door: the Girl with the red suitcase checks her phone, looks up, raises a finger;
                    Greet turns, sweeps her along the pavement with the broom, turns to us and thumps the broom
The set is story_sets.set_jordaan_morning() (soft morning sun, colour about 80%); the cast is story_cast.py and
the pack figures. Nothing is keyframed: update(frame) poses every toy, on twos. Shots 1 and 3 are locked off and
rendered on twos; shot 2 travels, on ones. The pipeline (commands, scratch layout, resuming) is film_1.py's.
The key boxes are larger than life (KEYBOX) so that they read at film size. No text, logos or symbols anywhere.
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

SHOTS = {1: (0, 120), 2: (120, 240), 3: (240, 360)}
TOTAL = 360
STEP = {1: 2, 2: 1, 3: 2}
SAMPLES = {1: 24, 2: 24, 3: 28}
POSTER = 236
GRADE = "eq=saturation=0.82"     # Wednesday: colour about 80% (the set's own grade)

KEYBOX = sb.TOY * 2.0            # the key boxes, larger than life
BOUNCE = 0.7                     # Wednesday: they still bob, a little less than on Monday
GIRL_SCALE = sb.TOY * 0.9
HERON_SCALE = 0.95

GREET_LINES = [(7.55, [0.2, 0.2, 0.22, 0.24, 0.3, -0.3, 0.2, 0.2, 0.34]),      # "Fourteen key boxes. On my street."
               (13.75, [0.3, 0.32, -0.28, 0.3, 0.14, 0.34])]                   # "Lock them. All of them."
GIRL_LINES = [(11.15, [0.16, 0.2, 0.2, -0.08, 0.14, 0.14, 0.22])]              # "Excuse me, do you kn-"
T_SWEEP = (12.3, 12.85)          # the two strokes of the broom
T_TURN = 13.45                   # she turns to us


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
        # turn the corner over the last and first half metre of a leg
        if k + 2 < len(self.pts) and self.cum[k + 1] - s < 0.6:
            c = self.pts[k + 2]
            yaw2 = ca.heading(c.x - b.x, c.y - b.y)
            d = (yaw2 - yaw + math.pi) % (2 * math.pi) - math.pi
            yaw += d * 0.5 * (1 - (self.cum[k + 1] - s) / 0.6)
        elif k > 0 and s - self.cum[k] < 0.6:
            z = self.pts[k - 1]
            yaw0 = ca.heading(a.x - z.x, a.y - z.y)
            d = (yaw0 - yaw + math.pi) % (2 * math.pi) - math.pi
            yaw += d * 0.5 * (1 - (s - self.cum[k]) / 0.6)
        return p.x, p.y, yaw, 1.0


def build():
    s = ss.set_jordaan_morning()
    scene = s["scene"]
    bpy.data.objects.remove(s["cam"])
    people = ca.new_collection("cast")
    rnd = random.Random(33)
    S = SimpleNamespace(scene=scene, set=s)
    sc.Part.scale = sc.PART_SCALE

    gh = s["greet_house"]
    north = s["north"]["houses"]
    i0 = gh["index"]

    def door(h, out=1.2, along=0.0):
        """A point `out` metres in front of a house's door and `along` metres east of it."""
        x, y, _ = ss.house_point(h, (h["door_centre"][0], 0.0, 0.0))
        n = h["normal"]
        return Vector((x + n[0] * out + along, y + n[1] * out))

    D = door(gh, 0.0)                                   # Greet's door, on the line of the front
    stoop = gh["stoop"]
    STEP_AT = D + Vector((0.0, -0.35))
    INSIDE = D + Vector((0.0, 1.5))
    G = D + Vector((-1.9, -2.2))                        # where she plants herself in the street
    GIRL_AT = D + Vector((0.3, -1.8))                   # the Girl, at Greet's own door
    G2 = GIRL_AT + Vector((-1.45, -0.25))               # Greet, sweeping
    G3 = D + Vector((1.3, -3.8))                        # Greet, at the end: nearer to us, her key box beside her
    GIRL_B = GIRL_AT + Vector((1.6, -0.2))              # the Girl after the first stroke ...
    GIRL_C = GIRL_AT + Vector((3.1, -0.4))              # ... and the second
    W = [north[i0 - k] for k in range(1, min(5, i0 + 1))]          # the neighbours to the west, nearest first
    E = [north[i0 + k] for k in range(1, min(4, len(north) - i0))]  # and to the east
    if os.environ.get("FILM_DEBUG"):
        print("greet door", tuple(D), "frame", [d["pos"] for d in s["door_frames"] if d["house"] is gh])
        print("west doors", [tuple(door(h, 0)) for h in W], "east doors", [tuple(door(h, 0)) for h in E])
        print("bench", s["bench_seat"], "tree", s["tree"])

    # ---- a key box on every door frame and drainpipe ----
    master = sc.key_box()
    boxes = {}
    for k, d in enumerate(s["door_frames"] + s["pipes"]):
        ob = master if k == 0 else bpy.data.objects.new("key_box", master.data)
        if k:
            people.objects.link(ob)
        ob.rotation_mode = "XYZ"
        n = d["normal"]
        ob.location = (d["pos"][0] + n[0] * 0.03, d["pos"][1] + n[1] * 0.03, d["pos"][2] + 0.1)
        ob.rotation_euler, ob.scale = (0.0, 0.0, d["yaw"]), (KEYBOX,) * 3
        if k < len(s["door_frames"]):
            boxes[id(d["house"])] = Vector((d["pos"][0], d["pos"][1]))

    # ---- Greet: three figures, one shown at a time ----
    g_stand = sc.greet(None, "broom", "stand", mood="grumpy")
    g_sweep = sc.greet(None, "broom", "sweep", mood="cross")
    g_fold = sc.greet(None, "broom", "arms_folded", mood="cross")
    greets = (g_stand, g_sweep, g_fold)
    yaw_out = gh["yaw"]                                 # facing out of the door
    yaw_west = ca.heading(-1.0, -0.22)                  # down the street, towards the travel
    yaw_girl = ca.heading(GIRL_AT.x - G.x, GIRL_AT.y - G.y)

    # ---- the Girl: walking with her phone, then a finger raised ----
    girl_walk = sc.girl(None, "walk")
    girl_ask = sc.girl(None, "ask")
    p = sc.Part("phone")
    p.box("black", (0, 0, 0), (0.10, 0.03, 0.17))
    p.box("sky_blue" if "sky_blue" in sb.bm.MATERIALS else "white", (0, -0.017, 0), (0.08, 0.004, 0.14))
    phone = p.build(girl_walk.arm_l)
    phone.location = Vector(girl_walk.hand_l) - Vector((0.30, 0, 1.18)) * sc.PART_SCALE + \
        Vector((0.0, -0.02, 0.10)) * sc.PART_SCALE
    phone.rotation_euler = (math.radians(-25), 0.0, 0.0)
    arm_l0 = girl_walk.arm_l.rotation_euler.copy()
    girl_route = Route([D + Vector((13.0, -3.0)), GIRL_AT + Vector((1.2, 0.0)), GIRL_AT], 9.6, 1.5,
                       yaw_end=ca.heading(-1.0, -0.12))
    girl_yaw = ca.heading(G.x - GIRL_AT.x, G.y - GIRL_AT.y)

    # ---- the visitors, each to a different door ----
    frames2 = list(range(0, TOTAL, 2))
    visitors = []

    def visitor(slug, route, fiddle=None):
        w = f1.Walker(ca.cast(slug, people, sb.TOY * rnd.uniform(0.96, 1.05)), rnd, bounce=BOUNCE)
        for f in frames2:
            t = f / FPS
            x, y, yaw, moving = route.at(t)
            if not moving and fiddle is not None:      # at the door: peering at the box, trying the dial
                yaw += math.radians(9) * math.sin(2 * math.pi * 0.9 * t + fiddle)
                moving = 0.25 * (0.5 + 0.5 * math.sin(2 * math.pi * 1.7 * t + fiddle))
            w.rows.append((x, y, yaw, moving, 0.0))
        visitors.append(w)
        return w

    def box_spot(h, out=1.15):
        """In front of a house's key box."""
        b = boxes[id(h)]
        return Vector((b.x + h["normal"][0] * out, b.y + h["normal"][1] * out))

    def to_wall(h):
        return ca.heading(-h["normal"][0], -h["normal"][1])

    def pipe_spot(x, out=1.15):
        """In front of the key box on the drainpipe nearest to x (north row)."""
        d = min(s["north"]["pipes"], key=lambda q: abs(q["pos"][0] - x))
        return Vector((d["pos"][0] + d["normal"][0] * out, d["pos"][1] + d["normal"][1] * out))

    south = sorted(s["south"]["houses"], key=lambda h: door(h, 0).x)
    if len(W) >= 2 and len(E) >= 3:
        # one is already at a box, fiddling with it: the second door we pass
        b = box_spot(W[1])
        visitor("key_box_hunter", Route([b + Vector((0.3, -3.0)), b], 2.0, 1.4, yaw_end=to_wall(W[1])), fiddle=0.0)
        # one comes down the road towards us and turns in at a door across the street from Greet's
        sn = min(south, key=lambda h: abs(door(h, 0).x - (D.x - 3.0)))
        d1 = box_spot(sn, 1.3)
        visitor("wheelie_case_dragger", Route([d1 + Vector((14.0, 3.6)), d1 + Vector((1.6, 2.6)), d1], 8.3, 1.6,
                                              yaw_end=to_wall(sn)), fiddle=1.0)
        # one photographs the box on a drainpipe between them
        pp = pipe_spot((door(W[0], 0).x + door(W[1], 0).x) / 2)
        visitor("swarm_selfie_tourist", Route([pp + Vector((9.0, -2.6)), pp + Vector((1.2, -1.6)), pp], 6.3, 1.5,
                                              yaw_end=to_wall(W[0])), fiddle=5.0)
        # one walks ahead of us, past Greet, to the second door beyond hers
        e2 = box_spot(E[1], 1.3)
        visitor("wheelie_case_dragger", Route([e2 + Vector((-22.0, -4.0)), e2 + Vector((-1.8, -2.6)), e2], 9.6, 1.6,
                                              yaw_end=to_wall(E[1])), fiddle=2.0)
        # one far up the street, at the third
        e3 = box_spot(E[2], 1.3)
        visitor("key_box_hunter", Route([e3 + Vector((10.0, -3.0)), e3 + Vector((1.5, -2.2)), e3], 7.0, 1.5,
                                        yaw_end=to_wall(E[2])), fiddle=4.0)
    # and one for a door across the street
    sh = min(south, key=lambda h: abs(door(h, 0).x - (D.x + 4.5)))
    sd = box_spot(sh, 1.3)
    visitor("wheelie_case_dragger", Route([sd + Vector((11.0, 3.4)), sd + Vector((1.4, 2.2)), sd], 7.6, 1.5,
                                          yaw_end=to_wall(sh)), fiddle=3.0)

    heron = ca.cast("heron", people, HERON_SCALE)        # on the bench beside her door, watching
    bx, by, bz = s["bench_seat"]
    heron.location, heron.rotation_euler = (bx + 0.65, by, bz), (0, 0, ca.heading(-0.6, -0.8))

    # ---- cameras ----
    CAM_Y = -s["street"]["half"] + 0.7                  # as far back as the houses across the street allow
    cam1 = camera(scene, "cam1", (D.x - 2.0, CAM_Y, 2.1), (D.x - 0.6, D.y, 2.0), 40.0)
    C2A = Vector((G.x - 18.7, -0.9, 2.25))
    C2B = Vector((G.x - 5.8, -0.2, 2.0))
    T2A = Vector((G.x - 9.0, G.y + 1.9, 1.9))          # the travel starts on the doors we pass ...
    T2 = Vector((G.x - 0.9, G.y + 1.0, 1.75))           # ... and ends on her
    cam2 = camera(scene, "cam2", C2A, T2, 32.0)
    C3 = Vector((D.x + 0.8, CAM_Y, 1.9))
    cam3 = camera(scene, "cam3", C3, (D.x + 0.8, D.y, 1.4), 32.0, focus=(G3.x, G3.y, 1.8), fstop=4.0)
    S.cams = {1: cam1, 2: cam2, 3: cam3}
    yaw_cam2 = ca.heading(C2B.x - G.x, C2B.y - G.y)
    yaw_cam3 = ca.heading(C3.x - G3.x, C3.y - G3.y)
    door_ob, door_open = s["greet_door"], s["greet_door_open"]
    door_z0 = door_ob.rotation_euler.z

    def update(f):
        n = 1 if f < SHOTS[2][0] else (2 if f < SHOTS[3][0] else 3)
        f2 = (f // 2) * 2
        t = f2 / FPS
        fa = f / FPS

        door_ob.rotation_euler.z = door_z0 + door_open * (ramp(t, 0.35, 0.95) + 0.03 * f1.ring(t, 0.95, 2.2, 4.0))

        # ---- Greet ----
        for g in greets:
            show(g.root, None)
        if t < T_SWEEP[0] - 0.1:
            g = g_stand
            out = ramp(t, 0.9, 1.9)                              # out of the door, on to the step
            down = ramp(t, 4.0, 4.9)                             # down into the street
            at = INSIDE.lerp(STEP_AT, out).lerp(G, down)
            hop = 0.07 * abs(math.sin(math.pi * 2.6 * t)) * (1.0 if (0.9 < t < 1.9 or 4.0 < t < 4.9) else 0.0)
            z = stoop * (1.0 - down) + hop
            yaw = track(t, [(0.0, yaw_out), (3.95, yaw_out), (4.8, yaw_west), (5.0, yaw_west), (5.01, yaw_cam2),
                            (11.75, yaw_cam2), (12.15, yaw_girl)])
            show(g.root, at, yaw, sb.HERO, z=z)
            # she stops dead on the step, looks west, east, west again; in the street she glares down it
            turn = track(t, [(0.0, 0), (2.0, 0), (2.35, -52), (2.95, -52), (3.3, 48), (3.8, 48), (4.1, 0), (5.0, 0),
                             (5.3, 26), (6.3, 26), (6.8, -30), (7.3, -30), (7.6, 0), (10.0, 0), (10.01, 18),
                             (11.4, 18), (11.7, -70), (11.95, -70), (12.15, 0)])
            nod = track(t, [(0.0, 0), (1.9, 0), (2.05, -8), (4.4, -4), (4.6, 6), (5.0, 2), (12.0, 2)])
            if talking(t, GREET_LINES):
                nod += 2.0
            g.head.rotation_euler = (math.radians(nod), 0.0, math.radians(turn))
            g.body.rotation_euler = (math.radians(-5.0 * f1.ring(fa, 1.9, 2.4, 5.0) + 3.0 * f1.ring(fa, 4.9, 2.4, 5.0)),
                                     0.0, 0.0)
            sc.set_brows(g, track(t, [(0.0, -8), (1.9, -8), (2.1, 6), (3.3, 6), (3.6, -18), (4.0, -26), (12.0, -26)]))
            sc.set_mouth(g, "open" if talking(t, GREET_LINES) else ("flat" if t < 3.4 else "frown"))
        elif t < T_TURN:
            g = g_sweep
            u = ramp(t, T_SWEEP[0] - 0.1, T_SWEEP[0] + 0.2)
            v = ramp(t, T_SWEEP[1] - 0.1, T_SWEEP[1] + 0.25)
            at = G.lerp(G2, u).lerp(G2 + Vector((1.3, -0.1)), v)
            stroke = sum(math.sin(math.pi * min(max((fa - ts) / 0.42, 0.0), 1.0)) for ts in T_SWEEP)
            aim = GIRL_AT.lerp(GIRL_B, u).lerp(GIRL_C, v)
            yaw = ca.heading(aim.x - at.x, aim.y - at.y) + math.radians(26 - 44 * stroke)
            show(g.root, at, yaw, sb.HERO, z=0.05 * stroke)
            g.body.rotation_euler = (math.radians(6 + 8 * stroke), 0.0, math.radians(-12 * stroke))
            g.head.rotation_euler = (math.radians(8), 0.0, math.radians(-10))
            sc.set_brows(g, -30)
            sc.set_mouth(g, "frown")
        else:
            g = g_fold
            at = (G2 + Vector((1.3, -0.1))).lerp(G3, ramp(t, T_TURN, T_TURN + 0.45))
            a0 = ca.heading(GIRL_C.x - G3.x, GIRL_C.y - G3.y)
            yaw = a0 + (yaw_cam3 - a0) * snap(fa, T_TURN, 0.3)
            thump = sum(f1.ring(fa, ts, 3.0, 7.0) for ts in (13.78, 14.65) if fa >= ts)
            show(g.root, at, yaw, sb.HERO, z=0.05 * max(thump, 0.0))
            g.head.rotation_euler = (math.radians(3 + (2.0 if talking(t, GREET_LINES) else 0.0)), 0.0, 0.0)
            g.body.rotation_euler = (math.radians(4.0 * thump), 0.0, 0.0)
            sc.set_brows(g, -28)
            sc.set_mouth(g, "open" if talking(t, GREET_LINES) else "frown")

        # ---- the Girl ----
        if t < 11.05:
            x, y, yaw, moving = girl_route.at(t)
            if n == 1:
                show(girl_walk.root, None)
            else:
                show(girl_walk.root, (x, y), yaw if moving else girl_yaw, GIRL_SCALE,
                     z=0.05 * BOUNCE * abs(math.sin(math.pi * 2.8 * t)) * moving)
            show(girl_ask.root, None)
            up = ramp(t, 9.7, 10.1) * (1.0 - ramp(t, 10.8, 11.05))      # the phone comes up, she reads
            girl_walk.arm_l.rotation_euler = (arm_l0.x - math.radians(28) * up, arm_l0.y, arm_l0.z)
            girl_walk.head.rotation_euler = (math.radians(24 * up), 0.0, math.radians(14 * up))
        else:
            show(girl_walk.root, None)
            u = snap(fa, T_SWEEP[0] + 0.1, 0.4) if fa > T_SWEEP[0] + 0.1 else 0.0
            v = snap(fa, T_SWEEP[1] + 0.1, 0.4) if fa > T_SWEEP[1] + 0.1 else 0.0
            at = GIRL_AT.lerp(GIRL_B, min(u, 1.08)).lerp(GIRL_C, min(v, 1.08))
            shove = sum(f1.ring(fa, ts + 0.1, 2.6, 5.0) for ts in T_SWEEP if fa >= ts + 0.1)
            spin = math.radians(-34) * ramp(t, T_SWEEP[1] + 0.1, T_SWEEP[1] + 0.7)
            girl_ask.root.rotation_euler = (0.0, math.radians(-13) * shove, 0.0)
            show(girl_ask.root, at, None, GIRL_SCALE, z=0.10 * abs(shove) + 0.05 * snap(fa, 11.05, 0.3) * (t < 11.4))
            girl_ask.root.rotation_euler.z = girl_yaw + spin
            look = ramp(t, T_SWEEP[0], T_SWEEP[0] + 0.3)
            girl_ask.head.rotation_euler = (math.radians(-10 + 16 * look), 0.0, math.radians(18 * look * ramp(t, 13.3, 13.8)))
            girl_ask.arm_l.rotation_euler = (math.radians(55) * ramp(t, T_SWEEP[0] + 0.05, T_SWEEP[0] + 0.4), 0.0, 0.0)
            sc.set_brows(girl_ask, 12 if t < T_SWEEP[0] else 20)
            sc.set_mouth(girl_ask, "open" if (talking(t, GIRL_LINES) or T_SWEEP[0] < t < 13.3) else
                         ("smile" if t < T_SWEEP[0] else "flat"))

        # ---- the visitors (nobody is in the street yet while she comes out of her door) ----
        for w in visitors:
            if n == 1:
                w.ob.location = (0.0, 0.0, f1.FAR)
            else:
                w.pose(f2)
        heron.rotation_euler = (0.0, 0.0, ca.heading(0.75, -0.65) + math.radians(
            track(t, [(0.0, 0), (2.2, 0), (2.6, 30), (10.0, 30), (12.3, 30), (12.6, -20), (15.0, -20)])))

        # ---- the travel (on ones): steady, easing to a stop on her ----
        x = min(max((fa - 5.0) / 5.0, 0.0), 1.0)
        u = 1.0 - (1.0 - x) ** 1.7
        ca.aim(cam2, C2A.lerp(C2B, u), T2A.lerp(T2, smooth(x / 0.8)))

    S.update = update
    return S


def cues():
    c = [
        {"t": 0.0, "cue": "amb_street_morning", "dur": 15.0, "fade_in": 0.4, "gain": 0.9},
        {"t": 0.0, "cue": "organ", "dur": 15.0, "level": 3, "gain": 0.2, "far": 0.8, "pan": 0.3, "fade_in": 1.0,
         "fade_out": 1.5},
        {"t": 0.35, "cue": "door_open", "pan": 0.1},
        {"t": 1.9, "cue": "wheelie_cases", "dur": 3.1, "gain": 0.5, "far": 0.6, "pan": -0.5, "fade_in": 0.5},
        {"t": 5.0, "cue": "wheelie_cases", "dur": 4.6, "gain": 0.9, "pan": -0.2, "fade_out": 0.8},
        {"t": 5.6, "cue": "keys_jingle", "gain": 0.5, "pan": -0.5},
        {"t": 7.55, "cue": "babble", "who": "greet", "dur": 2.2, "mood": "grumpy", "pan": 0.15},
        {"t": 10.0, "cue": "wheelie_cases", "dur": 5.0, "gain": 0.3, "far": 0.7, "pan": -0.6, "fade_out": 1.0},
        {"t": 11.15, "cue": "babble", "who": "girl", "dur": 1.1, "mood": "cheerful", "pan": 0.1},
        {"t": T_SWEEP[0], "cue": "broom_sweep", "pan": 0.0},
        {"t": T_SWEEP[1], "cue": "broom_sweep", "pan": 0.15},
        {"t": 13.75, "cue": "babble", "who": "greet", "dur": 1.7, "mood": "grumpy", "pan": -0.05},
    ]
    return {"note": "Film 3, Wednesday: Fourteen doors. Shots 0-5 s Greet comes out of her door, 5-10 s the travel "
                    "along the key boxes to her, 10-15 s the Girl at her door and the broom. Captions: Greet 7.55 s, "
                    "the Girl 11.15 s (cut off by the broom at 12.3 s), Greet 13.75 s.",
            "duration": 15.0, "shots": [0.0, 5.0, 10.0], "cues": c}


FILM = f1.Film("film_3_wednesday", SHOTS, build, STEP, SAMPLES, POSTER, cues, "film_3.json", grade=GRADE, doc=__doc__)

if __name__ == "__main__":
    f1.main(FILM)
