#!/usr/bin/env python3
"""Film 7, Sunday: "The first herring". 20 s. A gold morning; small, gentle movements; the first smile.

    python tools/blender/cutscene/film_7.py --out <scratch> preview          # animatic of every shot, encoded
    python tools/blender/cutscene/film_7.py --out <scratch> render [--shot N]   # final frames (resumable), encoded
    python tools/blender/cutscene/film_7.py --out <scratch> still 100 250    # single film frames, half size
    python tools/blender/cutscene/film_7.py --out <scratch> sheet            # contact sheet of what is rendered
    python tools/blender/cutscene/film_7.py cues                             # tools/audio/cues/film_7.json

Shots (24 fps, 480 frames; docs/story/screenplay.md, Film 7):
    1   0.0- 6.0 s  the plank footbridge across the gap; the Girl comes over it with the red suitcase
    2   6.0-13.0 s  at the cart (the storyboard's `herring` picture): she asks, Greet holds out a herring,
                    the Girl takes it, Greet smiles, Henk lifts the awning
    3  13.0-20.0 s  wider, rising: more visitors come over the plank, the heron stands by the cart, Greet
                    rings a bike bell at one who has wandered into the bike lane

The captions are the game's (Girl 7.2-10.3 s, Greet 11.3-12.4 s and 16.4-19.2 s); the lower third of
every shot is paving. Every shot has a locked-off camera and renders on twos; the slow push-ins and the
pull-back of shot 3 are cut in the comp from plates rendered larger than the film.
Cycles on the CPU, 960x540, 24-32 samples with OpenImageDenoise.
The set, the toys and the frame pipeline are in film_station_common.py; the cast is story_cast.py's.
"""
import math
import os
import random
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import film_station_common as fs  # noqa: E402

bpy = fs.bpy
if bpy is not None:
    from mathutils import Vector  # noqa: E402
    sb, ca, sc = fs.sb, fs.ca, fs.sc

FPS = fs.FPS
SHOTS = {1: (0, 144), 2: (144, 312), 3: (312, 480)}
CUES = os.path.join(fs.ROOT, "tools", "audio", "cues", "film_7.json")
WARM = dict(sat=1.05)
PUSH = 1.3                                               # how far shot 2 pushes in (the plate is rendered that much larger)

# the plank footbridge (storyboard.build_footbridge): from the near bank A to the far side B
BR_A, BR_B, BR_RISE = (22.0, -121.0), (4.0, -94.0), 1.4
BR_LEN = math.hypot(BR_B[0] - BR_A[0], BR_B[1] - BR_A[1])
# at the cart, as in the storyboard's picture
CART_C, CART_F = (4.0, -152.0), (0.929, -0.370)          # where it stands, the way it faces
HENK_AT = (CART_C[0] - CART_F[0] * 1.85, CART_C[1] - CART_F[1] * 1.85 + 0.1)
GREET_AT = (CART_C[0] + CART_F[0] * 2.1, CART_C[1] + CART_F[1] * 2.1 - 0.9)
GIRL_AT = (GREET_AT[0] + 2.05, GREET_AT[1] - 0.75)
HERON_AT = (-0.7, -151.9)
LANE = (-150.3, -148.2)                                  # the bike lane along the near side of the road (y)
GIRL_SCALE = 0.9

# shot 2, seconds into the film
T_STOP, T_ASK, T_ASKED = 7.1, 7.3, 10.3                  # she arrives; "Excuse me. Do you know ..."
T_FETCH, T_OFFER, T_TAKE = 10.5, 11.3, 12.0              # Greet finds a herring; holds it out; the Girl has it
T_SMILE, T_AWNING, T_SPRUNG = 12.2, 12.0, 12.85          # the first smile; Henk opens up
# shot 3
T_BELL_OUT, T_RING, T_HOP = 15.0, 16.3, 16.45            # Greet takes the bell from her apron; rings; he jumps
BABBLE = {"girl": (T_ASK, T_ASKED), "greet": (T_OFFER, 12.4), "greet2": (16.9, 19.4)}
WALK = 4.8                                               # metres a second: the visitors' stroll
STRAY_AT = (10.9, -149.3)                                # where the one with the map stands when the bell rings
# who comes over the plank after the Girl, and when each steps onto its far end. The first one strays.
VISITORS = [("map_reader", None, 0.0), ("wheelie_case_dragger", 4.8, 0.5), ("backpacker", 6.2, -0.5),
            ("swarm_selfie_tourist", 7.6, 0.4), ("influencer", 9.0, -0.3), ("cheese_sampler", 10.4, 0.5),
            ("wheelie_case_dragger", 11.8, -0.4), ("backpacker", 13.4, 0.3), ("tour_group", 15.0, 0.0)]


def twos(f):
    return f - f % 2


def bridge_point(x):
    """A point on the footbridge's deck, x metres from the near end."""
    u = min(max(x / BR_LEN, 0.0), 1.0)
    z = 0.11 + BR_RISE * math.sin(math.pi * u) if 0.0 <= x <= BR_LEN else 0.0
    return Vector((BR_A[0] + (BR_B[0] - BR_A[0]) * u, BR_A[1] + (BR_B[1] - BR_A[1]) * u, z))


def stroll(root, x, y, z, yaw, t, scale, freq=2.3, amp=0.07, phase=0.0, moving=1.0):
    """Sunday's walk: the toys bob again, but gently."""
    loc, rot, s = ca.toy_pose(x, y, yaw, t, scale, freq, amp, phase, moving * 0.6, waddle=4.0, pitch=2.5)
    root.location, root.rotation_euler, root.scale = (loc[0], loc[1], loc[2] + z), rot, s


def talking(fig, t, span, rest="smile", rate=5.0):
    """Toy speech: the mouth flaps open and shut while the caption runs."""
    a, b = span
    if a <= t < b:
        sc.set_mouth(fig, "open" if int((t - a) * rate) % 2 == 0 else "flat")
        return True
    sc.set_mouth(fig, rest)
    return False


# --------------------------------------------------------------------------
# The Sunday square
# --------------------------------------------------------------------------

def sunday(tram_x=86.0):
    """The gap, a plank footbridge over it, builders' scaffolding on the broken ends, a bike lane, gold light."""
    S = fs.station_set(trams=("west",), barrier=False, footbridge=True)
    fs.build_gap_scaffold(S.plaza)
    fs.build_bike_lane(S.plaza, *LANE)
    sb.build_haze(S.plaza, 0.0012, (1.0, 0.93, 0.82, 1.0), top=60.0)
    S.tram = ca.instance(bpy.data.objects["tram"], S.col, (tram_x, ca.TRAM_Y[0], 0.0))
    sb.light_morning(S.scene)
    return S


def people_at_cart(S):
    """The cart and the three of them, as in the storyboard's picture (Greet is Truus there, and wears no hat here)."""
    P = fs.SimpleNamespace()
    croot = fs.new_root("cart", CART_C[0], CART_C[1], ca.heading(*CART_F), ca.CART_SCALE)
    P.cart = fs.cart(croot)
    P.henk = sc.henk(fs.new_root("henk", HENK_AT[0], HENK_AT[1], ca.heading(0.72, -0.69), fs.TOY), "stand", mood="neutral")
    P.henk_arms = fs.henk_arms(P.henk)
    gyaw = ca.heading(GIRL_AT[0] - GREET_AT[0], GIRL_AT[1] - GREET_AT[1]) - math.radians(16)
    P.greet = sc.greet(fs.new_root("greet", GREET_AT[0], GREET_AT[1], gyaw, fs.HERO), "apron", "stand", mood="grumpy")
    P.greet_arms = fs.greet_arms(P.greet)
    P.greet_yaw = gyaw
    yaw = ca.heading(GREET_AT[0] - GIRL_AT[0], GREET_AT[1] - GIRL_AT[1]) + math.radians(12)
    P.girl_yaw = yaw
    P.girl = sc.girl(fs.new_root("girl", GIRL_AT[0], GIRL_AT[1], yaw, fs.TOY * GIRL_SCALE), "ask", mood="happy")
    P.girl_arms = fs.girl_arms(P.girl)
    P.girl_w = sc.girl(fs.new_root("girl_walking", GIRL_AT[0], GIRL_AT[1], yaw, fs.TOY * GIRL_SCALE), "walk", mood="happy")
    P.girl_w_arms = fs.girl_arms(P.girl_w)
    hroot = fs.new_root("heron", HERON_AT[0], HERON_AT[1], ca.heading(1.0, -0.3), 1.5)
    P.heron = fs.heron(hroot, lunch=True)
    fs.heron_pose(P.heron, 0.25, crouch=0.03)
    return P


def build_visitors(S):
    rnd = random.Random(7)
    V = []
    stray = _path("stray", STRAY_PATH)
    for slug, t0, off in VISITORS:
        if t0 is None:   # timed so that he is at STRAY_AT, in the lane, when Greet rings
            t0 = T_HOP - (BR_LEN + stray.length) / WALK
        ob = ca.cast(slug, S.people, fs.TOY * rnd.uniform(0.95, 1.05))
        V.append((ob, ob.scale[0], t0, off, rnd.random()))
    return V


AFTER_PATH = [BR_A, (21.4, -125.5), (19.6, -133.0), (16.6, -141.0), (13.0, -147.4), (11.4, -150.6), (10.9, -153.0)]
STRAY_PATH = [BR_A, (21.4, -125.5), (20.2, -133.0), (18.2, -141.5), (15.8, -147.4), (13.6, -149.2), STRAY_AT]
QUEUE_GAP = 2.4


def walk_visitors(V, t):
    """Everybody walks the same road: down the far square, over the plank, across the road to the cart, where
    they queue. The first one turns into the bike lane with his map, until the bell."""
    after, stray = _path("after", AFTER_PATH), _path("stray", STRAY_PATH)
    yaw_bridge = ca.heading(BR_A[0] - BR_B[0], BR_A[1] - BR_B[1])
    side = Vector((BR_B[1] - BR_A[1], -(BR_B[0] - BR_A[0]))).normalized()
    for k, (ob, scale, t0, off, ph) in enumerate(V):
        d = WALK * (t - t0)                                     # metres from the far end of the plank
        if d < 0.0:                                             # still coming down the square from the station
            stroll(ob, BR_B[0] + off * 0.6, BR_B[1] - d, 0.0, ca.heading(0.0, -1.0), t, scale, phase=ph)
        elif d <= BR_LEN:
            p = bridge_point(BR_LEN - d)
            stroll(ob, p.x + side.x * off, p.y + side.y * off, p.z, yaw_bridge, t, scale, phase=ph)
        elif k == 0:
            q0 = Vector(STRAY_AT)
            home = Vector((after.pts[-1].x, after.pts[-1].y))    # the head of the queue
            away = home - q0
            if t < T_HOP:
                q, tan = stray.at(d - BR_LEN)
                stroll(ob, q.x, q.y, 0.0, ca.heading(tan.x, tan.y), t, scale, phase=ph)
            elif t < T_HOP + 0.7:                               # he jumps where he stands, and turns round
                u = fs.ramp(t, T_HOP, T_HOP + 0.45)
                yaw = ca.heading(-1.0, 0.0) + (ca.heading(away.x, away.y) - ca.heading(-1.0, 0.0)) * u
                stroll(ob, q0.x, q0.y, 0.75 * math.sin(math.pi * min(1.0, (t - T_HOP) / 0.5)), yaw, t, scale, moving=0.0)
            else:                                               # and scuttles out of the lane, to the cart
                go = (t - T_HOP - 0.7) * 4.6
                q = q0 + away.normalized() * min(go, away.length)
                stroll(ob, q.x, q.y, 0.0, ca.heading(away.x, away.y) if go < away.length else ca.heading(-1.0, -0.1), t,
                       scale, freq=3.6, amp=0.15, phase=ph, moving=1.0 if go < away.length else 0.0)
        else:
            stop = after.length - 0.05 - k * QUEUE_GAP           # behind the one before
            s = min(d - BR_LEN, stop)
            q, tan = after.at(s)
            lane = off * 0.5 * (1.0 - fs.ramp(s, stop - 8.0, stop))
            stroll(ob, q.x + lane, q.y, 0.0, ca.heading(tan.x, tan.y), t, scale, phase=ph,
                   moving=1.0 if s < stop else 0.0)


_PATHS = {}


def _path(name, pts):
    if name not in _PATHS:
        _PATHS[name] = ca.Path(pts)
    return _PATHS[name]


# arm poses, in story_cast's numbers, for the left arm (mirrored for the right)
G = fs.GREET_S
GREET = {
    "down": [G, (0.49, -0.02, 0.97), (0.48, -0.08, 0.80)],
    "hip": [G, (0.60, 0.08, 1.00), (0.42, -0.04, 0.86)],
    "fold": [G, (0.50, -0.18, 0.98), (0.12, -0.40, 1.00)],
    "back": [G, (0.54, 0.08, 0.98), (0.50, 0.30, 0.88)],
    "offer": [G, (0.47, -0.30, 1.13), (0.43, -0.64, 1.25)],
    "pocket": [G, (0.52, -0.10, 0.98), (0.36, -0.30, 0.86)],
    "bell": [G, (0.52, -0.20, 1.12), (0.46, -0.42, 1.42)],
}
K = fs.GIRL_S
GIRL = {
    "down": [K, (0.50, -0.14, 1.00), (0.44, -0.30, 0.90)],
    "ask": [K, (0.56, -0.16, 1.18), (0.50, -0.30, 1.50)],
    "reach": [K, (0.50, -0.28, 1.14), (0.45, -0.60, 1.22)],
    "eat": [K, (0.52, -0.26, 1.36), (0.30, -0.46, 1.80)],
    "haul": [K, (0.56, 0.14, 1.14), (0.66, 0.33, 1.26)],
}
H = fs.HENK_S
HENK = {
    "down": [H, (0.50, -0.02, 1.00), (0.48, -0.10, 0.84)],
    "counter": [H, (0.50, -0.22, 1.02), (0.40, -0.50, 1.08)],
    "lift": [H, (0.52, -0.26, 1.36), (0.44, -0.52, 1.70)],
    "wave": [H, (0.58, 0.0, 1.34), (0.64, -0.05, 1.72)],
}


def blend(table, *steps):
    """Pose through a chain: blend(T, 'down', ('pocket', u1), ('bell', u2)) -> points."""
    pts = table[steps[0]]
    for name, u in steps[1:]:
        if u > 0.0:
            pts = fs.lerp_pts(pts, table[name], u)
    return pts


def finger(p, h, d):
    p.rod(fs.fa.TONES["light"][0], h, h + Vector((0, -0.01, 0.15)), 0.042, 0.034, segs=5)


def held_bell(p, h, d):
    """A bike bell with no bike: brass dome, thumb lever (tourist.knockback_bike_bell's)."""
    o = h + Vector((0, -0.02, 0.10))
    p.rod("steel", o + Vector((0, 0, -0.10)), o + Vector((0, 0, 0.02)), 0.035, segs=6)
    p.rod("brass_dark", o + Vector((0, 0, 0.0)), o + Vector((0, 0, 0.045)), 0.20, 0.235, segs=14)
    p.tube("brass", [tuple(o + Vector((0, 0, z))) for z in (0.045, 0.11, 0.17, 0.215, 0.24, 0.25)],
           [0.245, 0.24, 0.21, 0.155, 0.08, 0.02], segs=14, smooth=1)
    p.ball("brass_dark", tuple(o + Vector((0, 0, 0.255))), r=0.035, sub=1)
    p.rod("steel", o + Vector((-0.20, -0.04, 0.02)), o + Vector((-0.33, -0.10, 0.03)), 0.02, segs=5)
    p.ball("black", tuple(o + Vector((-0.34, -0.105, 0.03))), r=0.04, sub=1)


def act_cart(P, t):
    """What the four at the cart do, by the film's clock (shots 2 and 3)."""
    L = fs.lerp
    r = fs.ramp
    # ---- the Girl: walks in, stops, asks, takes the herring, eats it
    walking = t < T_STOP
    fs.figure_visible(P.girl_w, walking, P.girl_w_arms)
    fs.figure_visible(P.girl, not walking, P.girl_arms)
    if walking:
        k = (T_STOP - t)                                         # seconds to go: she comes from the bridge side
        d = 2.9 * k * (1.0 - 0.12 * k) if k < 1.3 else 2.9 * k * 0.844
        way = Vector((0.97, -0.10)).normalized()
        p = Vector(GIRL_AT) + way * d
        yaw = fs.lerp(P.girl_yaw, ca.heading(-way.x, -way.y), fs.ramp(k, 0.0, 0.5))
        stroll(P.girl_w.root, p.x, p.y, 0.0, yaw, t, fs.TOY * GIRL_SCALE, freq=2.5, amp=0.06, moving=min(1.0, k * 3))
        P.girl_w_arms.set("r", GIRL["haul"])
        P.girl_w_arms.set("l", GIRL["down"])
        P.girl_w.head.rotation_euler = (math.radians(-6), 0, math.radians(10))
    else:
        g = P.girl
        ask = r(t, T_STOP + 0.1, T_ASK + 0.15) * (1 - r(t, T_ASKED + 0.3, T_ASKED + 0.9))
        take = r(t, T_OFFER + 0.25, T_TAKE)
        eat = r(t, 13.6, 14.5)
        has = t >= T_TAKE
        pts = blend(GIRL, "down", ("ask", ask), ("reach", take), ("eat", eat))
        P.girl_arms.set("l", pts, held=fs.held_herring if has else (finger if ask > 0.5 and take <= 0 else None),
                        key="herring" if has else ("finger" if ask > 0.5 and take <= 0 else ""))
        P.girl_arms.set("r", GIRL["haul"])
        talk = talking(g, t, BABBLE["girl"], rest="smile")
        nod = -10 + (4 * math.sin(t * 9.0) if talk else 0) - 16 * eat + 6 * take * (1 - eat)
        g.head.rotation_euler = (math.radians(nod), 0, math.radians(L(8, 0, take)))
        sc.set_brows(g, L(8, 14, ask))
        bob = 0.05 * abs(math.sin(t * 7.0)) if talk else 0.0     # she is up on her toes while she asks
        g.root.location = (GIRL_AT[0], GIRL_AT[1], bob)
        g.root.rotation_euler = (0, 0, P.girl_yaw)
    # ---- Greet: arms folded; listens; finds a herring; holds it out; smiles; later the bell
    gr = P.greet
    unfold = r(t, T_ASKED - 0.5, T_ASKED + 0.2)
    fetch = r(t, T_FETCH, T_FETCH + 0.35)
    offer = r(t, T_FETCH + 0.4, T_OFFER)
    given = r(t, T_TAKE, T_TAKE + 0.5)
    pocket = r(t, T_BELL_OUT, T_BELL_OUT + 0.5)
    bell = r(t, T_BELL_OUT + 0.55, T_BELL_OUT + 1.1)
    ring = math.exp(-((t - T_RING) * 2.2) ** 2) + 0.8 * math.exp(-((t - T_RING - 0.45) * 2.4) ** 2) if t > T_RING - 0.6 else 0.0
    shake = math.sin(t * 38.0) * min(1.0, ring)
    right = blend(GREET, "fold", ("down", unfold), ("back", fetch), ("offer", offer), ("down", given),
                  ("pocket", pocket), ("bell", bell))
    if bell > 0.6:
        right = [right[0], right[1], (right[2][0] + 0.03 * shake, right[2][1], right[2][2] + 0.05 * abs(shake))]
    holding = "herring" if (offer > 0.0 and t < T_TAKE) else ("bell" if bell > 0.0 else "")
    P.greet_arms.set("r", right, key=holding,
                     held={"herring": fs.held_herring, "bell": held_bell, "": None}[holding])
    P.greet_arms.set("l", blend(GREET, "fold", ("hip", unfold)))
    mood = L(L(-20, -4, r(t, T_ASKED - 0.6, T_ASKED + 0.4)), 12, r(t, T_OFFER, T_SMILE))
    sc.set_brows(gr, mood - 14 * min(1.0, ring))
    smiled = t >= T_SMILE
    if not talking(gr, t, BABBLE["greet"], rest="smile" if smiled else "flat"):
        talking(gr, t, BABBLE["greet2"], rest="smile" if smiled else ("frown" if t < T_ASKED else "flat"))
    turn = r(t, T_BELL_OUT - 0.9, T_BELL_OUT - 0.2) - r(t, 18.8, 19.5)   # she looks round at the bike lane, and back
    to_lane = math.degrees(ca.heading(STRAY_AT[0] - GREET_AT[0], STRAY_AT[1] - GREET_AT[1]) - P.greet_yaw)
    to_lane = (to_lane + 180.0) % 360.0 - 180.0
    look = L(10, 0, r(t, T_STOP - 0.4, T_STOP + 0.2))
    gr.head.rotation_euler = (math.radians(L(2, -3, offer) - 4 * min(1.0, ring)), 0,
                              math.radians(look + to_lane * 0.38 * turn))
    gr.root.rotation_euler = (0, 0, P.greet_yaw + math.radians(to_lane * 0.45 * turn))
    gr.root.location = (GREET_AT[0], GREET_AT[1], 0.10 * min(1.0, ring) * abs(math.sin(t * 19.0)))
    # ---- Henk: watches from behind his shut cart; opens it; waves the next ones over
    hk = P.henk
    lift = r(t, T_AWNING, T_AWNING + 0.45)
    up = r(t, T_AWNING + 0.2, T_SPRUNG)
    done = r(t, T_SPRUNG + 0.1, T_SPRUNG + 0.7)
    wave = r(t, 14.0, 14.6)
    P.henk_arms.set("l", blend(HENK, "counter", ("lift", lift), ("counter", done)))
    P.henk_arms.set("r", blend(HENK, "counter", ("lift", lift), ("counter", done), ("wave", wave)))
    P.henk_arms.limbs["r"].ob.rotation_euler = (0, math.radians(14) * math.sin(t * 6.0) * wave, 0)
    sc.set_mood(hk, "cheerful" if t >= T_TAKE else "neutral")
    hk.head.rotation_euler = (math.radians(L(4, -6, lift) + 4 * done), 0, math.radians(L(-34, -8, r(t, T_TAKE, T_TAKE + 0.5))
                                                                                    + 30 * wave))
    boing = math.radians(16) * math.exp(-(t - T_SPRUNG) * 3.0) * math.sin((t - T_SPRUNG) * 16.0) if t > T_SPRUNG else 0.0
    fs.cart_open(P.cart, up, boing)
    # ---- the heron: turns its head to whatever happens
    P.heron.neck.rotation_euler = (0, 0, math.radians(L(L(-20, 16, r(t, T_OFFER, T_TAKE)), -30, r(t, 15.0, 16.0))))


# --------------------------------------------------------------------------
# Plates
# --------------------------------------------------------------------------

BRIDGE_CAM = ((26.7, -128.6, 2.1), (12.3, -105.8, 2.8))
BRIDGE_PUSH = 1.12


def plate_bridge():
    """Shot 1: from the near bank along the plank bridge; the Girl comes over the hump towards us. The camera
    is locked off (the slow push-in is cut from a larger plate), so the shot renders on twos."""
    S = sunday()
    cam = S.cam
    cam.data.lens = 30.0
    V = build_visitors(S)
    g = sc.girl(fs.new_root("girl_bridge", 0, 0, 0, fs.TOY * GIRL_SCALE), "walk", mood="happy")
    arms = fs.girl_arms(g)
    arms.set("r", GIRL["haul"])
    yaw = ca.heading(BR_A[0] - BR_B[0], BR_A[1] - BR_B[1])
    cam.data.dof.use_dof, cam.data.dof.aperture_fstop = True, 2.8
    pos = Vector(BRIDGE_CAM[0])
    ca.aim(cam, *BRIDGE_CAM)

    def update(f):
        t = f / FPS
        fs.water_time(S, t)
        tt = t
        walk_visitors(V, t)
        go = 1.0 - fs.ramp(tt, 5.0, 5.7)                        # she stops at the foot of the bridge and looks
        x = max(24.0 - 3.5 * tt + 1.75 * max(0.0, tt - 5.0) ** 2, 5.4)
        p = bridge_point(x)
        slope = bridge_point(x + 0.5).z - bridge_point(x - 0.5).z
        stroll(g.root, p.x, p.y, p.z, yaw, tt, fs.TOY * GIRL_SCALE, freq=2.5, amp=0.07, moving=go)
        g.root.rotation_euler[0] += slope * 0.5
        arms.set("l", GIRL["down"])
        arms.limbs["l"].ob.rotation_euler = (math.radians(16) * math.sin(tt * 7.8) * go, 0, 0)
        g.head.rotation_euler = (math.radians(-4 - 8 * (1 - go)), 0,
                                 math.radians(22 * math.sin(tt * 0.9 + 0.4) * go - 14 * (1 - go)))
        cam.data.dof.focus_distance = max(4.0, (p + Vector((0, 0, 1.6)) - pos).length)
    return S.scene, update


CART_CAM = ((4.7, -165.2, 3.0), (5.3, -100.0, -4.1))


def plate_cart():
    """Shot 2: the storyboard's `herring` picture, tilted down a little so that the lower third is paving."""
    S = sunday()
    P = people_at_cart(S)
    V = build_visitors(S)
    cam = S.cam
    cam.data.lens = 36.0
    ca.aim(cam, *CART_CAM)
    cam.data.dof.use_dof, cam.data.dof.aperture_fstop = True, 0.8
    cam.data.dof.focus_distance = (Vector((GREET_AT[0], GREET_AT[1], 1.5)) - Vector(CART_CAM[0])).length

    def update(f):
        t = f / FPS
        fs.water_time(S, t)
        act_cart(P, t)
        walk_visitors(V, t)
    return S.scene, update


WIDE_PULL = 1.2                                          # shot 3 opens on shot 2's framing and widens by this much


def plate_wide():
    """Shot 3: the cart shot's camera with a wider lens. The comp starts on shot 2's framing and pulls back
    (a zoom out, cut from the larger plate), so the camera is locked off and the shot renders on twos."""
    S = sunday(tram_x=40.0)
    P = people_at_cart(S)
    V = build_visitors(S)
    cam = S.cam
    cam.data.lens = 36.0 / WIDE_PULL
    ca.aim(cam, *CART_CAM)
    cam.data.dof.use_dof = True
    cam.data.dof.focus_distance = (Vector((GREET_AT[0], GREET_AT[1], 1.5)) - Vector(CART_CAM[0])).length

    def update(f):
        t = f / FPS
        fs.water_time(S, t)
        cam.data.dof.aperture_fstop = fs.lerp(0.8, 2.8, fs.ramp(t, 13.0, 15.5))
        act_cart(P, t)
        walk_visitors(V, t)
        S.tram.location.x = 40.0 + 46.0 * (1 - (1 - min((t - 13.0) / 7.5, 1.0)) ** 2)   # a tram draws up at its stop
    return S.scene, update


PLATES = {
    "bridge": dict(build=plate_bridge, samples=16, scale=BRIDGE_PUSH),
    "cart": dict(build=plate_cart, samples=20, scale=PUSH),
    "wide": dict(build=plate_wide, samples=16, scale=WIDE_PULL),
}


def layers(f):
    t = f / FPS
    if f < SHOTS[1][1]:   # a slow push-in along the bridge, towards where she is coming from
        z = fs.lerp(1.0, BRIDGE_PUSH, fs.smooth(t / 6.0))
        return [("bridge", twos(f), 1.0, dict(WARM, zoom=z, centre=(0.42, 0.42)))]
    if f < SHOTS[2][1]:   # a slow push-in on the two of them; back out as Henk opens up
        z = fs.lerp(1.0, PUSH, fs.ramp(t, 6.3, 11.6)) - (PUSH - 1.0) * fs.ramp(t, 12.0, 13.0)
        return [("cart", twos(f), 1.0, dict(WARM, zoom=z, centre=(0.60, 0.50)))]
    u = fs.smooth((t - 13.0) / 6.6)                             # shot 3 widens, and drifts right to where they come from
    return [("wide", twos(f), 1.0, dict(WARM, zoom=fs.lerp(WIDE_PULL, 1.0, u), centre=(fs.lerp(0.5, 0.56, u), 0.5)))]


FILM = fs.Film("film_7", "sunday", 20.0, SHOTS, PLATES, layers, poster=300, doc=__doc__)


# --------------------------------------------------------------------------
# Sound
# --------------------------------------------------------------------------

def cmd_cues(args, out):
    def say(who, key, mood, **kw):
        a, b = BABBLE[key]
        return {"t": a, "cue": "babble", "who": who, "dur": round(b - a, 2), "mood": mood, **kw}
    cues = [
        {"t": 0.0, "cue": "amb_street_morning", "dur": 20.0, "gain": 0.45, "fade_in": 0.8},
        {"t": 0.3, "cue": "footsteps", "dur": 5.2, "rate": 2.5, "gain": 0.6, "pan": [-0.3, 0.0]},   # the Girl on the planks
        {"t": 0.3, "cue": "wheelie_cases", "dur": 5.2, "count": 1, "gain": 0.3, "pan": [-0.3, 0.0]},
        {"t": 6.0, "cue": "footsteps", "dur": 1.1, "rate": 2.5, "gain": 0.4, "pan": 0.5},
        say("girl", "girl", "cheerful", pan=0.35),                  # "Excuse me. Do you know where I can get a herring? ..."
        say("greet", "greet", "soft", pan=0.1),                     # "First one is free."
        {"t": T_TAKE, "cue": "coin", "gain": 0.8, "pan": 0.2},      # the herring changes hands
        # the street organ comes back: one note with the coin, then an instrument more every two seconds
        {"t": T_TAKE, "cue": "organ", "dur": 2.0, "level": 0, "gain": 0.5, "far": 0.6},
        {"t": 14.0, "cue": "organ", "dur": 2.0, "level": 1, "offset": 2.0, "gain": 0.6, "far": 0.45},
        {"t": 16.0, "cue": "organ", "dur": 2.0, "level": 2, "offset": 4.0, "gain": 0.7, "far": 0.3},
        {"t": 18.0, "cue": "organ", "dur": 2.0, "level": 3, "offset": 6.0, "gain": 0.8, "far": 0.15},
        {"t": T_AWNING + 0.2, "cue": "whoosh", "gain": 0.35, "pan": -0.3},             # the awning goes up
        {"t": 13.0, "cue": "footsteps", "dur": 7.0, "rate": 3.0, "gain": 0.3, "far": 0.4, "pan": 0.4},   # more of them on the planks
        {"t": 13.5, "cue": "wheelie_cases", "dur": 6.5, "count": 2, "gain": 0.2, "far": 0.5, "pan": 0.4},
        {"t": 14.0, "cue": "crowd", "dur": 6.0, "gain": 0.25, "fade_in": 2.0, "pan": 0.3},
        {"t": T_RING, "cue": "bike_bell", "gain": 0.9, "pan": 0.1},                    # Greet's bell, twice
        {"t": round(T_RING + 0.45, 2), "cue": "bike_bell", "gain": 0.8, "pan": 0.1},
        say("greet", "greet2", "cheerful", pan=0.1),                # "Welcome to Amsterdam. Stay out of the bike lane."
        {"t": 18.4, "cue": "tram_bell", "gain": 0.3, "far": 0.7, "pan": 0.6},
    ]
    fs.write_cues(CUES, 20.0, cues,
                  note="Film 7, Sunday. Written by tools/blender/cutscene/film_7.py cues; the captions run at the babble times.")


if __name__ == "__main__":
    fs.main(FILM, os.path.abspath(__file__), {"cues": (lambda p: None, cmd_cues)})
