#!/usr/bin/env python3
"""Film 5, Friday: "The last bridge". Twenty seconds at dusk: the last step before things go too far.

    python tools/blender/cutscene/film_5.py --out <scratch> animatic        # every shot, half size, 8 samples
    python tools/blender/cutscene/film_5.py --out <scratch> render [--shot N] [--part i/n]
    python tools/blender/cutscene/film_5.py --out <scratch> encode          # -> poc/media/film_5_friday.mp4 + .jpg
    python tools/blender/cutscene/film_5.py --out <scratch> sheet [frames]
    python tools/blender/cutscene/film_5.py --out <scratch> still 60 200    # single frames, quick, scratch only
    python tools/blender/cutscene/film_5.py cues                            # -> tools/audio/cues/film_5.json

Shots (24 fps, frames 0..479; docs/story/screenplay.md, Film 5):
    1   0.0- 6.0 s  at the cart, looking south at a row of shops with their shutters half down: Henk opens his
                    cash box, tips it to show the one coin, looks at Greet; she looks at it, then away
    2   6.0-13.0 s  the south end of the causeway, over Greet's shoulder: Koos kneels at the red plunger box, the
                    wire runs away along the bridge between the builders' fences; he looks up at her
    3  13.0-20.0 s  from behind them: Greet in her hi-vis vest and white helmet looks across the water; at the far
                    barrier the visitors gather and the Girl with the red suitcase waves; the camera sinks slowly
                    towards the plunger and the focus comes with it; at the very end Koos arms the handle
The square is the arrival film's, whole (the bridge is not cut), under storyboard.light_dusk. Nobody bounces any
more: the toys only turn their heads. Shots 1 and 2 are locked off and rendered on twos; shot 3 moves, on ones.
The pipeline (commands, scratch layout, resuming) is film_1.py's. No text, logos or symbols anywhere.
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

sb, sc, ca = f1.sb, f1.sc, f1.ca
FPS = f1.FPS
smooth, ramp, track, snap, talking, show, camera = f1.smooth, f1.ramp, f1.track, f1.snap, f1.talking, f1.show, f1.camera

SHOTS = {1: (0, 144), 2: (144, 312), 3: (312, 480)}
TOTAL = 480
STEP = {1: 2, 2: 2, 3: 1}
SAMPLES = {1: 28, 2: 28, 3: 24}
POSTER = 372
GRADE = "eq=saturation=0.9"      # Friday: a little colour has gone

ca.MATERIALS.update({
    "f5_brick_a": ("#8E4B3A", 0.9, 0.0, 0.0),
    "f5_brick_b": ("#A8674A", 0.9, 0.0, 0.0),
    "f5_brick_c": ("#6E4438", 0.9, 0.0, 0.0),
    "f5_brick_d": ("#B58A62", 0.9, 0.0, 0.0),
    "f5_paint_a": ("#2F4A3C", 0.5, 0.0, 0.0),
    "f5_paint_b": ("#2A2C30", 0.5, 0.0, 0.0),
    "f5_paint_c": ("#7A3B32", 0.5, 0.0, 0.0),
    "f5_paint_d": ("#34506B", 0.5, 0.0, 0.0),
    "f5_trim": ("#E9E2D0", 0.6, 0.0, 0.0),
    "f5_shutter": ("#A3A9AC", 0.45, 0.5, 0.0),
    "f5_slat": ("#7C8286", 0.5, 0.5, 0.0),
    "f5_board": ("#DCD5C0", 0.8, 0.0, 0.0),
    "f5_win": ("#151B24", 0.12, 0.7, 0.0),
    "f5_win_lit": ("#FFC98A", 0.9, 0.0, 2.4),
    "f5_roof": ("#3F3D40", 0.8, 0.0, 0.0),
    "f5_wire": ("#C92A25", 0.5, 0.0, 0.0),
})

# ---- where things are (metres; +x east, +y north) ----
CART = Vector(ca.CART_AT)
VIEW1 = Vector((0.548, -0.837))                    # shot 1 looks south-south-east ...
RIGHT1 = Vector((VIEW1.y, -VIEW1.x))               # ... so this is screen right (west-south-west, where the sun is)
HENK_AT = CART + RIGHT1 * 2.05 - VIEW1 * 0.8
GREET1_AT = HENK_AT + RIGHT1 * 2.3 - VIEW1 * 0.2
CAM1_AT = HENK_AT - VIEW1 * 10.6
SHOPS_Y = -166.5

KOOS_AT = Vector((-6.0, -127.0))                   # the south end of the causeway
KOOS_F = Vector((-0.97, -0.26)).normalized()       # he faces west-south-west, towards Greet
KOOS_SCALE = sb.TOY * 1.05
PLUNGER_AT = KOOS_AT + KOOS_F * (0.80 * sc.PART_SCALE * KOOS_SCALE)
GREET2_AT = KOOS_AT + KOOS_F * 4.4
GREET3_AT = Vector((-9.3, -125.9))
LANE = (-10.3, -1.7)                               # the builders' lane down the bridge (x of its two fences)
BARRIER_Y = -94.5                                  # the far end: a fence across, the visitors behind it
GIRL_AT = Vector((-5.9, -95.1))
HERON_AT = Vector((-11.5, -123.6))
CAM3_A = (Vector((-7.6, -150.0, 2.4)), Vector((-7.6, -110.0, 0.5)))         # start: position, target (a long lens)
CAM3_B = (Vector((-7.9, -136.3, 1.1)), Vector((-4.83, -106.46, 0.47)))      # end: the plunger, the Girl beyond it
T_ARM = 19.45                                      # Koos pulls the handle up the last notch

HENK_LINES = [(3.55, [0.3, 0.22, 0.34, -0.2, 0.36])]                         # "Quiet day, Greet."
KOOS_LINES = [(6.75, [0.2, 0.3, -0.35, 0.16, 0.2, 0.18, 0.2, 0.18, 0.3, -0.4, 0.22, 0.18, 0.2, 0.34]),   # "They wait. ..."
              (10.45, [0.16, 0.14, 0.18, 0.14, 0.14, 0.2, 0.16, 0.18, 0.22, 0.2, 0.14, 0.3])]             # "... in 2031 anyway."
GREET_LINES = [(14.5, [0.26, 0.3, 0.4, -0.5, 0.2, 0.16, 0.26, 0.16, 0.36])]   # "One quiet week. That is all I ask."


# --------------------------------------------------------------------------
# The set
# --------------------------------------------------------------------------

def build_shops(col, x0=-10.0, x1=48.0, y=SHOPS_Y, seed=5):
    """A row of shop fronts on the city side of the square, facing north: brick, a painted shop front each, the
    roller shutters half down, blank boards in the windows, a blank fascia. Nothing is lettered."""
    rnd = random.Random(seed)
    mb = ca.MB("shops")
    bricks = ["f5_brick_a", "f5_brick_b", "f5_brick_c", "f5_brick_d"]
    paints = ["f5_paint_a", "f5_paint_b", "f5_paint_c", "f5_paint_d"]
    lit = 0
    with mb.at((0.0, y, 0.0), 180.0):          # local: x runs west, the fronts are the plane y = 0 and face -y
        a = -x1
        last = None
        while a < -x0:
            w = rnd.uniform(6.2, 8.6)
            b = a + w
            brick = rnd.choice([m for m in bricks if m != last])
            last = brick
            paint = rnd.choice(paints)
            floors = rnd.choice((2, 3, 3))
            g0 = 4.3
            H = g0 + 3.5 * floors
            back = rnd.uniform(0.0, 0.5)
            with mb.at((0.0, back, 0.0)):
                mb.box(brick, (a, 0.0, 0.0), (b, 9.0, H))
                # the shop front
                mb.box(paint, (a + 0.25, -0.16, 0.0), (b - 0.25, 0.0, g0 - 0.25))
                mb.box("f5_trim", (a + 0.15, -0.26, g0 - 0.3), (b - 0.15, 0.0, g0 - 0.05))            # cornice
                mb.box("f5_board", (a + 0.7, -0.22, 3.2), (b - 0.7, -0.16, 3.85))                      # blank fascia
                door = rnd.choice((0, 1))
                dx0, dx1 = (a + 0.7, a + 2.0) if door == 0 else (b - 2.0, b - 0.7)
                wx0, wx1 = (dx1 + 0.45, b - 0.75) if door == 0 else (a + 0.75, dx0 - 0.45)
                mb.box("f5_win", (wx0, -0.19, 0.75), (wx1, -0.16, 3.0))
                mb.box("f5_trim", (wx0 - 0.1, -0.21, 0.62), (wx1 + 0.1, -0.16, 0.75))
                mb.box("f5_win", (dx0, -0.19, 1.1), (dx1, -0.16, 2.9))
                mb.box(paint, (dx0, -0.2, 0.0), (dx1, -0.16, 1.1))
                # the roller shutter, half down (one or two are right down), in its box
                down = rnd.choice((1.55, 1.75, 1.9, 2.05, 0.78))
                mb.box("f5_shutter", (wx0 - 0.05, -0.27, down), (wx1 + 0.05, -0.2, 3.02))
                z = down + 0.1
                while z < 2.95:
                    mb.box("f5_slat", (wx0 - 0.05, -0.285, z), (wx1 + 0.05, -0.27, z + 0.035))
                    z += 0.17
                mb.box("f5_slat", (wx0 - 0.12, -0.34, 3.0), (wx1 + 0.12, -0.16, 3.18))
                if rnd.random() < 0.5:
                    dz = rnd.choice((1.5, 1.9))
                    mb.box("f5_shutter", (dx0, -0.27, dz), (dx1, -0.2, 2.92))
                # blank boards behind the glass
                if down > 1.2:
                    n = rnd.choice((1, 1, 2))
                    for k in range(n):
                        cx = wx0 + (wx1 - wx0) * (k + 0.5) / n + rnd.uniform(-0.2, 0.2)
                        bw, bh = rnd.uniform(0.9, 1.4), rnd.uniform(0.55, 0.75)
                        mb.box("f5_board", (cx - bw / 2, -0.21, 0.95), (cx + bw / 2, -0.19, 0.95 + bh))
                # the floors above
                nb = 2 if w < 7.2 else 3
                for fl in range(floors):
                    z0 = g0 + 0.75 + 3.5 * fl
                    for i in range(nb):
                        cx = a + w * (i + 0.5) / nb
                        glow = lit < 3 and rnd.random() < 0.08
                        lit += glow
                        mb.box("f5_trim", (cx - 0.78, -0.08, z0 - 0.1), (cx + 0.78, 0.0, z0 + 2.2))
                        mb.box("f5_win_lit" if glow else "f5_win", (cx - 0.64, -0.11, z0), (cx + 0.64, -0.08, z0 + 2.06))
                        mb.box("f5_trim", (cx - 0.64, -0.13, z0 + 1.0), (cx + 0.64, -0.08, z0 + 1.08))
                # the gable
                kind = rnd.choice(("step", "spout", "cornice", "step"))
                if kind == "cornice":
                    mb.box("f5_trim", (a - 0.1, -0.3, H), (b + 0.1, 0.4, H + 0.5))
                    mb.box("f5_roof", (a, 0.4, H), (b, 9.0, H + 1.6))
                elif kind == "spout":
                    mb.prism_xz(brick, [(a, H), (b, H), ((a + b) / 2 + 0.7, H + 3.6), ((a + b) / 2 - 0.7, H + 3.6)], 0.0, 0.5)
                    mb.box("f5_trim", ((a + b) / 2 - 0.9, -0.1, H + 3.6), ((a + b) / 2 + 0.9, 0.6, H + 3.95))
                    mb.box("f5_win", ((a + b) / 2 - 0.5, -0.05, H + 0.9), ((a + b) / 2 + 0.5, 0.0, H + 2.3))
                else:
                    for k in range(4):
                        inset = 0.95 * k
                        if b - a - 2 * inset < 1.2:
                            break
                        mb.box(brick, (a + inset, 0.0, H + 1.0 * k), (b - inset, 0.5, H + 1.0 * (k + 1)))
                        mb.box("f5_trim", (a + inset - 0.08, -0.08, H + 1.0 * (k + 1)), (b - inset + 0.08, 0.58, H + 1.0 * (k + 1) + 0.14))
                    mb.box("f5_win", ((a + b) / 2 - 0.5, -0.05, H + 0.7), ((a + b) / 2 + 0.5, 0.0, H + 2.0))
                mb.box("f5_roof", (a, 0.5, H), (b, 9.0, H + 2.2))
            a = b
    return mb.build(col)


def fence_run(mb, a, b, rnd, panel=3.4, gap=0.42, wobble=5.0):
    """Red-and-white roadworks fence (storyboard.build_barrier's panels) from a to b."""
    A, B = Vector(a), Vector(b)
    L = (B - A).length
    u = (B - A) / L
    ang = math.degrees(math.atan2(u.y, u.x))
    n = int((L + gap) / (panel + gap))
    nb = 8
    for i in range(n):
        c = A + u * (i * (panel + gap) + panel / 2)
        with mb.at((c.x + rnd.uniform(-0.25, 0.25) * abs(u.y), c.y + rnd.uniform(-0.25, 0.25) * abs(u.x), 0.0),
                   ang + rnd.uniform(-wobble, wobble)):
            for k in range(nb):
                mb.box("sb_red" if k % 2 == 0 else "sb_white", (-panel / 2 + k * panel / nb, -0.07, 0.95),
                       (-panel / 2 + (k + 1) * panel / nb, 0.07, 1.6))
            mb.box("sb_white", (-panel / 2, -0.05, 0.4), (panel / 2, 0.05, 0.58))
            for s in (-1, 1):
                px = s * (panel / 2 - 0.3)
                mb.box("sb_white", (px - 0.08, -0.08, 0), (px + 0.08, 0.08, 1.6))
                mb.box("sb_red", (px - 0.14, -0.55, 0), (px + 0.14, 0.55, 0.12))


def build_works(col, seed=4):
    """The builders' fences on the causeway, and the wire from the plunger box down the lane between them."""
    rnd = random.Random(seed)
    mb = ca.MB("works")
    for x in LANE:
        fence_run(mb, (x, -121.5), (x, BARRIER_Y - 1.2), rnd)
    fence_run(mb, (-23.4, BARRIER_Y), (GIRL_AT.x - 2.4, BARRIER_Y), rnd, wobble=3.0)
    fence_run(mb, (GIRL_AT.x + 2.6, BARRIER_Y), (23.6, BARRIER_Y), rnd, wobble=3.0)
    # the wire: off the box's terminals, a loose loop on the stones, then away down the lane to the crates
    p = PLUNGER_AT
    side = Vector((-KOOS_F.y, KOOS_F.x))        # Koos's left
    pts = [(p.x - KOOS_F.x * 0.25, p.y - KOOS_F.y * 0.25), (p.x + side.x * -0.9 + 0.2, p.y + side.y * -0.9 + 0.5),
           (p.x - 0.7, p.y + 1.9), (p.x + 0.5, p.y + 3.0), (p.x + 1.4, p.y + 2.2), (p.x + 0.9, p.y + 1.5),
           (p.x + 0.3, p.y + 2.6), (-6.6, -120.0), (-5.6, -115.0), (-6.4, -110.5), (-5.9, -107.6)]
    path = ca.Path(pts, n=8)
    for a, b in zip(path.pts, path.pts[1:]):
        mb.cyl("f5_wire", (a.x, a.y, 0.045), (b.x, b.y, 0.045), 0.04, segs=5, caps=False)
    mb.cyl("f5_wire", (p.x - KOOS_F.x * 0.25, p.y - KOOS_F.y * 0.25, 0.045), (p.x - KOOS_F.x * 0.1, p.y - KOOS_F.y * 0.1, 0.42),
           0.04, segs=5)
    ob = mb.build(col)
    for k, (x, y, rz) in enumerate(((-5.9, -106.8, 12), (-4.6, -107.4, -20), (-5.5, -105.9, 40))):
        c = sc.crate()
        c.location, c.rotation_euler, c.scale = (x, y, 0.0), (0, 0, math.radians(rz)), (sb.TOY * 1.3,) * 3
    return ob


def friday_square():
    """The square at dusk, the bridge still whole: storyboard.frame_bridge's light on the arrival film's set."""
    scene, cam = ca.reset_scene()
    col = ca.new_collection("station")
    ca.build_station(col)
    plaza = ca.new_collection("plaza")
    ca.build_plaza(plaza)
    tram = ca.build_tram(col)
    tram.location, tram.rotation_euler = (-88.0, ca.TRAM_Y[1], 0.0), (0, 0, math.pi)
    sb.build_lamp_glow(plaza)
    sb.build_haze(plaza, 0.0004, (0.9, 0.85, 1.0, 1.0))
    build_shops(plaza)
    lamp = ca.build_lamp(plaza)                    # two lamps in front of the shops, lit
    mb = ca.MB("shop_lamp_glow")
    for i, x in enumerate((11.0, 27.0)):
        if i == 0:
            lamp.location = (x, SHOPS_Y + 5.2, 0.0)
        else:
            ca.instance(lamp, plaza, (x, SHOPS_Y + 5.2, 0.0))
        for sx in (-1, 1):
            mb.box("sb_lamp", (x + sx * 0.62 - 0.22, SHOPS_Y + 5.04, 8.86), (x + sx * 0.62 + 0.22, SHOPS_Y + 5.36, 8.99))
        li = bpy.data.objects.new("shop_lamp", bpy.data.lights.new("shop_lamp", "POINT"))
        li.data.energy, li.data.color, li.data.shadow_soft_size = 1300.0, (1.0, 0.72, 0.42), 0.6
        li.location = (x, SHOPS_Y + 5.0, 8.4)
        scene.collection.objects.link(li)
    mb.build(plaza)
    build_works(plaza)
    sb.light_dusk(scene)
    bpy.data.objects.remove(cam)
    return scene, col, plaza, ca.new_collection("cast")


# --------------------------------------------------------------------------
# The film
# --------------------------------------------------------------------------

def cam3_at(t):
    """A slow creep while she speaks, then down and in as she looks at the plunger."""
    u = 0.04 * min(max((t - 13.0) / 1.6, 0.0), 1.0) + 0.96 * smooth((t - 14.4) / 4.9)
    v = 0.04 * min(max((t - 13.0) / 1.6, 0.0), 1.0) + 0.96 * smooth((t - 14.4) / 4.5)
    return CAM3_A[0].lerp(CAM3_B[0], u), CAM3_A[1].lerp(CAM3_B[1], v)


def build():
    scene, col, plaza, people = friday_square()
    rnd = random.Random(21)
    S = SimpleNamespace(scene=scene)

    # ---- shot 1: the cart, Henk, Greet ----
    cart = ca.cast("rapid_herring_cart", people, ca.CART_SCALE)
    cart.location, cart.rotation_euler = (CART.x, CART.y, 0.0), (0, 0, ca.heading(0.30, 0.95))
    henk = sc.henk(None, "count", mood="neutral", coins=1)
    henk_yaw = ca.heading(-VIEW1.x - 0.25 * RIGHT1.x, -VIEW1.y - 0.25 * RIGHT1.y)
    show(henk.root, HENK_AT, henk_yaw, sb.TOY)
    sc.Part.scale = sc.PART_SCALE               # the one coin, large enough to see, loose in the tray
    cp = sc.Part("coin")
    cp.rod("gold", (0, 0, 0.0), (0, 0, 0.022), 0.066, segs=12)
    cp.rod("brass", (0, 0, 0.022), (0, 0, 0.026), 0.045, segs=12)
    coin = cp.build(henk.cash_box)
    coin_at = Vector((0.045, -0.02, 0.04)) * sc.PART_SCALE
    g_fold = sc.greet(None, "hardhat", "arms_folded", mood="cross")
    g_stand = sc.greet(None, "hardhat", "stand", mood="cross")
    greet1_yaw = ca.heading(-VIEW1.x + 0.35 * RIGHT1.x * -1, -VIEW1.y + 0.35 * RIGHT1.y * -1)
    cam1 = camera(scene, "cam1", (CAM1_AT.x, CAM1_AT.y, 1.7), (HENK_AT.x + RIGHT1.x * 0.3, HENK_AT.y + RIGHT1.y * 0.3, 1.75),
                  50.0, focus=(HENK_AT.x, HENK_AT.y, 1.5), fstop=2.2)
    # two who still walk past the shops, far off
    strollers = []
    for k, (slug, x0, v) in enumerate((("wheelie_case_dragger", 1.5, -1.3),)):
        ob = ca.cast(slug, people, ca.HORDE_SCALE)
        strollers.append((ob, x0, v, SHOPS_Y + 3.4 + 1.6 * k))

    # ---- shots 2 and 3: Koos, the plunger, Greet at the water, the far side ----
    koos = sc.koos(None, "plunger", "kneel")
    koos_yaw = ca.heading(KOOS_F.x, KOOS_F.y)
    show(koos.root, KOOS_AT, koos_yaw, KOOS_SCALE)
    handle_z = koos.handle.location.z
    greet2_yaw = ca.heading(-KOOS_F.x, -KOOS_F.y)
    greet3_yaw = ca.heading(GIRL_AT.x - GREET3_AT.x, GIRL_AT.y - GREET3_AT.y)
    south = Vector((-KOOS_F.y, KOOS_F.x))           # square to the line from Koos to Greet, on its south side
    cam2_pos = KOOS_AT + KOOS_F * 6.3 + south * 2.3
    aim2 = KOOS_AT + south * -1.0 + KOOS_F * 0.3
    cam2 = camera(scene, "cam2", (cam2_pos.x, cam2_pos.y, 1.45), (aim2.x, aim2.y, 1.2), 42.0,
                  focus=(KOOS_AT.x, KOOS_AT.y, 1.2), fstop=2.0)
    cam3 = camera(scene, "cam3", CAM3_A[0], CAM3_A[1], 100.0, focus=(GREET3_AT.x, GREET3_AT.y, 1.5), fstop=8.0)
    S.cams = {1: cam1, 2: cam2, 3: cam3}

    heron = ca.cast("heron", people, 1.35)
    heron.location, heron.rotation_euler = (HERON_AT.x, HERON_AT.y, 0.0), (0, 0, ca.heading(1.0, -0.2))

    # the visitors arriving on the far side: they walk up to the fence and stand there
    frames2 = list(range(0, TOTAL, 2))
    spots = []
    while len(spots) < 30:
        x, y = rnd.uniform(-20.0, 19.0), BARRIER_Y + 1.5 + abs(rnd.gauss(0.0, 3.6))
        if abs(x - GIRL_AT.x) < 4.6 and y < BARRIER_Y + 13.0:     # a pocket of empty paving behind the Girl
            continue
        if all((x - q[0]) ** 2 + (y - q[1]) ** 2 > 2.0 ** 2 for q in spots):
            spots.append((x, y))
    spots.sort(key=lambda q: q[1])
    visitors = []
    pool = [s for s in f1.POOL if s not in ("walker_stag_party",)]
    for i, (x, y) in enumerate(spots):
        w = f1.Walker(ca.cast(rnd.choice(pool), people, ca.HORDE_SCALE * rnd.uniform(0.96, 1.08)), rnd, bounce=0.12)
        t_arrive = -6.0 + 21.0 * (i / len(spots)) ** 1.15 + rnd.uniform(-0.4, 0.4)
        v = rnd.uniform(1.5, 1.9)
        x_from = x * 0.5 + rnd.uniform(-3, 3)
        yaw_stand = ca.heading(rnd.uniform(-10, 0) - x, -127.0 - y)
        for f in frames2:
            t = f / FPS
            d = v * (t_arrive - t)              # metres still to go
            if d <= 0:
                w.rows.append((x, y, yaw_stand, 0.0, 0.0))
            else:
                u = min(d / 30.0, 1.0)
                wx, wy = x + (x_from - x) * u, y + d
                w.rows.append((wx, wy, ca.heading((x - x_from) / 30.0, -1.0), 1.0, 0.0))
        visitors.append(w)
    girl_walk = sc.girl(None, "walk")
    girl_wave = sc.girl(None, "wave")
    girl_scale = sb.TOY * 0.9
    girl_yaw = ca.heading(GREET3_AT.x - GIRL_AT.x + 3.0, GREET3_AT.y - GIRL_AT.y)
    girl_from = GIRL_AT + Vector((1.2, 9.5))
    T_GIRL = 13.7

    hl, hr = koos.arm_l.rotation_euler.copy(), koos.arm_r.rotation_euler.copy()

    def update(f):
        n = 1 if f < SHOTS[2][0] else (2 if f < SHOTS[3][0] else 3)
        f2 = (f // 2) * 2
        t = f2 / FPS

        # ---- shot 1 ----
        open_ = ramp(t, 0.85, 1.25)
        henk.lid.rotation_euler.x = math.radians(-108) * (open_ + 0.06 * f1.ring(t, 1.25, 3.0, 5.0))
        tip = ramp(t, 2.25, 2.75) - 0.75 * ramp(t, 4.9, 5.5)
        henk.cash_box.rotation_euler = (math.radians(46 * tip), 0.0, 0.0)
        slide = f1.snap(f / FPS, 2.45, 0.3) - ramp(t, 5.0, 5.4)          # the coin slides to the front of the tray
        coin.location = (coin_at.x - 0.03 * sc.PART_SCALE * slide, coin_at.y - 0.055 * sc.PART_SCALE * slide, coin_at.z)
        coin.rotation_euler = (0.0, 0.0, 2.0 * slide)
        look = track(t, [(0.0, 0), (2.9, 0), (3.4, 48), (5.2, 48), (5.8, 12)])
        nod = track(t, [(0.0, 20), (1.3, 24), (2.2, 24), (2.9, 20), (3.4, 2), (5.2, 2), (5.8, 16)])
        henk.head.rotation_euler = (math.radians(nod), 0.0, math.radians(look))
        henk.body.rotation_euler = (0.0, 0.0, math.radians(0.25 * look))
        sc.set_brows(henk, track(t, [(0.0, 8), (1.3, 8), (2.0, 19), (6.0, 19)]))
        sc.set_mouth(henk, "open" if talking(t, HENK_LINES) else "flat")
        g = g_fold if n == 1 else g_stand
        show(g_stand.root if n == 1 else g_fold.root, None)
        if n == 1:
            show(g.root, GREET1_AT, greet1_yaw, sb.HERO)
            turn = track(t, [(0.0, 16), (2.6, 16), (3.1, -38), (4.4, -38), (5.0, 22), (6.0, 22)])
            gnod = track(t, [(0.0, 0), (2.6, 0), (3.1, 14), (4.4, 14), (5.0, 3), (6.0, 3)])
            g.head.rotation_euler = (math.radians(gnod), 0.0, math.radians(turn))
            sc.set_brows(g, track(t, [(0.0, -14), (3.1, -14), (4.2, -6), (4.9, -22), (6.0, -22)]))
            sc.set_mouth(g, "flat" if t < 4.6 else "frown")
        for ob, x0, v, y in strollers:
            x = x0 + v * t
            ob.location = (x, y, 0.03 * abs(math.sin(math.pi * 1.6 * t))) if n == 1 else (0, 0, f1.FAR)
            ob.rotation_euler = (0.0, 0.0, ca.heading(v, 0.0))

        # ---- Koos ----
        k_look = track(t, [(6.0, 0), (6.35, 0), (6.7, 1), (12.6, 1), (13.0, 1), (17.5, 1), (18.2, 0), (20.0, 0)])
        talk_k = talking(t, KOOS_LINES)
        k_nod = 14 - 34 * k_look + (2.0 if talk_k else 0.0)
        k_turn = -8 * k_look + (6 * math.sin(2.2 * t) if 9.9 < t < 12.8 else 0.0)
        koos.head.rotation_euler = (math.radians(k_nod), math.radians(track(t, [(9.3, 0), (9.6, 9), (10.2, 9), (10.5, 0)])),
                                    math.radians(k_turn))
        sc.set_brows(koos, track(t, [(6.0, -26), (6.6, -12), (9.2, -12), (9.6, -30), (10.3, -30), (10.6, -8), (12.8, -8),
                                     (13.2, -20), (20.0, -20)]))
        sc.set_mouth(koos, "open" if talk_k else ("flat" if 6.6 < t < 13.0 else "frown"))
        # the handle sits a notch low until he arms it; his hands go with it
        fa = f / FPS
        up = snap(fa, T_ARM, 0.22)
        low = 0.075 * (1.0 - up) + 0.012 * math.sin(7.0 * t) * (1.0 if 6.0 <= t < 6.5 else 0.0)
        koos.handle.location.z = handle_z - low * sc.PART_SCALE
        droop = math.radians(5.2 * low / 0.075)
        koos.arm_l.rotation_euler = (hl.x + droop, hl.y, hl.z)
        koos.arm_r.rotation_euler = (hr.x + droop, hr.y, hr.z)
        koos.body.rotation_euler = (math.radians(3.0 * (1 - k_look) - 2.5 * up * (1 - ramp(fa, T_ARM + 0.2, T_ARM + 0.5))), 0.0, 0.0)

        # ---- Greet at the water ----
        if n == 2:
            show(g.root, GREET2_AT, greet2_yaw, sb.HERO)
            g.head.rotation_euler = (math.radians(16), 0.0, math.radians(track(t, [(6.0, 0), (9.4, 0), (9.9, -10), (13.0, -10)])))
        elif n == 3:
            show(g.root, GREET3_AT, greet3_yaw, sb.HERO)
            turn = track(t, [(13.0, -6), (14.0, 4), (16.2, 4), (16.9, -62), (20.0, -62)])
            gnod = track(t, [(13.0, 0), (15.5, 0), (16.0, 8), (16.2, 8), (16.9, 20), (20.0, 20)])
            if talking(t, GREET_LINES):
                gnod += 1.5
            g.head.rotation_euler = (math.radians(gnod), 0.0, math.radians(turn))
            g.body.rotation_euler = (math.radians(track(t, [(13.0, 0), (15.6, 0), (16.4, 3), (20.0, 3)])), 0.0, 0.0)
            sc.set_brows(g, -16)
            sc.set_mouth(g, "open" if talking(t, GREET_LINES) else "flat")

        # ---- the far side ----
        for w in visitors:
            w.pose(f2)
        if t < T_GIRL:
            u = ramp(t, T_GIRL - 5.5, T_GIRL)
            at = girl_from.lerp(GIRL_AT, u)
            show(girl_wave.root, None)
            show(girl_walk.root, at, ca.heading(GIRL_AT.x - girl_from.x, GIRL_AT.y - girl_from.y), girl_scale,
                 z=0.04 * abs(math.sin(math.pi * 2.0 * t)))
        else:
            show(girl_walk.root, None)
            show(girl_wave.root, GIRL_AT, girl_yaw, girl_scale)
            wave = math.sin(2 * math.pi * 1.5 * (t - T_GIRL)) * (1.0 if t < 18.6 else 0.35)
            girl_wave.arm_l.rotation_euler = (0.0, math.radians(30 * wave), 0.0)
            girl_wave.body.rotation_euler = (0.0, math.radians(5 * wave), 0.0)
            girl_wave.head.rotation_euler = (math.radians(-6), 0.0, 0.0)

        # ---- the third camera: down and in on the plunger, the focus with it (on ones) ----
        pos, target = cam3_at(fa)
        ca.aim(cam3, pos, target)
        d_greet = (Vector((GREET3_AT.x, GREET3_AT.y, 1.5)) - pos).length
        d_plunger = (Vector((PLUNGER_AT.x, PLUNGER_AT.y, 0.75)) - pos).length
        cam3.data.dof.focus_distance = d_greet + (d_plunger - d_greet) * smooth((fa - 16.3) / 2.2)

    S.update = update
    return S


def cues():
    c = [
        {"t": 0.0, "cue": "amb_dusk", "dur": 20.0, "fade_in": 0.4, "gain": 0.9},
        {"t": 0.0, "cue": "crowd", "dur": 20.0, "gain": 0.16, "far": 0.8, "fade_in": 1.0},
        {"t": 0.0, "cue": "organ", "dur": 6.0, "level": 1, "gain": 0.22, "far": 0.8, "pan": -0.4, "fade_out": 2.5},
        {"t": 0.85, "cue": "cash_box", "pan": -0.1},
        {"t": 2.45, "cue": "coin", "pan": -0.1},
        {"t": 3.55, "cue": "babble", "who": "henk", "dur": 1.5, "mood": "soft", "pan": -0.1},
        {"t": 6.75, "cue": "babble", "who": "koos", "dur": 3.1, "pan": 0.2},
        {"t": 10.45, "cue": "babble", "who": "koos", "dur": 2.2, "pan": 0.2},
        {"t": 13.2, "cue": "crowd", "dur": 6.8, "gain": 0.14, "far": 0.9, "fade_in": 1.2},
        {"t": 14.0, "cue": "babble", "who": "girl", "dur": 0.5, "mood": "cheerful", "far": 0.85, "gain": 0.5},
        {"t": 14.5, "cue": "babble", "who": "greet", "dur": 2.6, "mood": "soft", "pan": -0.25},
        {"t": round(T_ARM + 0.05, 2), "cue": "plunger_click", "pan": 0.15},
    ]
    return {"note": "Film 5, Friday: The last bridge. Shots 0-6 s at the cart, 6-13 s Koos and the plunger, 13-20 s "
                    "Greet looks across the water and the camera closes on the plunger. Captions: Henk 3.55 s, "
                    "Koos 6.75 s and 10.45 s, Greet 14.5 s; the handle clicks at 19.5 s.",
            "duration": 20.0, "shots": [0.0, 6.0, 13.0], "cues": c}


FILM = f1.Film("film_5_friday", SHOTS, build, STEP, SAMPLES, POSTER, cues, "film_5.json", grade=GRADE, doc=__doc__)

if __name__ == "__main__":
    f1.main(FILM)
