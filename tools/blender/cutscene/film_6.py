#!/usr/bin/env python3
"""Film 6, Saturday: "Quiet". 35 s, no captions, no music. The square after the blast: cold, grey, still.

    python tools/blender/cutscene/film_6.py --out <scratch> photo            # the 1962 photograph -> poc/story/photo_1962.jpg
    python tools/blender/cutscene/film_6.py --out <scratch> preview          # animatic of every shot, encoded
    python tools/blender/cutscene/film_6.py --out <scratch> render [--shot N]   # final frames (resumable), encoded
    python tools/blender/cutscene/film_6.py --out <scratch> still 300 700    # single film frames, half size
    python tools/blender/cutscene/film_6.py --out <scratch> sheet            # contact sheet of what is rendered
    python tools/blender/cutscene/film_6.py cues                             # tools/audio/cues/film_6.json

Shots (24 fps, 840 frames; docs/story/screenplay.md, Film 6):
    1   0.0- 5.0 s  the poster camera: dust settles over the cut causeway, Friday's dusk drains to grey
    2   5.0-12.0 s  the same camera, held: the empty square; a flag rope ticks against its pole
    3  12.0-17.0 s  close: Henk's cart, shut, the fish slack on its spring; one coin on the paving
    4  17.0-22.0 s  the station clock turns to 09:14; tilt down to the doors: nobody comes out
    5  22.0-28.0 s  the heron walks slowly across the empty tram tracks, close to the camera
    6  28.0-35.0 s  Greet and Henk on a bench by the cart, from behind. She takes a photograph from her
                    apron (insert: the photograph of 1962). She looks up: across the gap the Girl sits alone
                    on her red suitcase.

Nothing bounces. Only dust, the rope, the water, a clock hand, the heron and Greet's hands move. Shots 1 and 2
are one locked-off camera: the dusk plate and the grey plate are dissolved in the comp, so the light drains
without re-lighting a frame. Locked-off plates render on twos; holds are rendered once.
Cycles on the CPU, 960x540, 16-24 samples with OpenImageDenoise: about 5-12 s a frame on 4 free cores.
The set, the toys and the frame pipeline are in film_station_common.py.
"""
import math
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import film_station_common as fs  # noqa: E402

bpy = fs.bpy
if bpy is not None:
    from mathutils import Vector  # noqa: E402
    sb, ca, sc = fs.sb, fs.ca, fs.sc

FPS = fs.FPS
SHOTS = {1: (0, 120), 2: (120, 288), 3: (288, 408), 4: (408, 528), 5: (528, 672), 6: (672, 840)}
PHOTO = os.path.join(fs.STORY_DIR, "photo_1962.jpg")
CUES = os.path.join(fs.ROOT, "tools", "audio", "cues", "film_6.json")

# when the loose rope falls back against the flagpole (seconds): what little rhythm the film has
ROPE_TICKS = [0.6, 1.9, 2.8, 4.3, 5.5, 6.6, 7.4, 8.9, 9.8, 11.2, 12.5]
DISSOLVE = (1.3, 4.3)           # the dusk plate gives way to the grey one
DUST_GONE = 9.0
CART_AT, CART_YAW = ca.CART_AT if bpy is not None else (7.4, -152.6), math.pi + math.radians(4)
BENCH_AT = (2.0, -150.2)
GREET_AT, HENK_AT = (2.66, -150.2), (1.30, -150.2)   # she sits on his right, nearer the cart
GIRL_AT = (-6.0, -96.2)        # across the gap, on the broken end of the far side
HERON_AT = (-28.0, -125.8)      # where it stands in the wide shots

GREY = dict(sat=0.40, contrast=0.98, lift=(0.0, 0.004, 0.016))
DUSK = dict(sat=1.0, bright=0.97)
INSERT = dict(sat=0.8, contrast=1.0)
BENCH_PUSH = 1.22               # the slow push at the end of shot 6 (the plate is rendered that much larger)


def twos(f):
    return f - f % 2


# --------------------------------------------------------------------------
# What every plate of the Saturday square shares
# --------------------------------------------------------------------------

PUFFS = [  # location, half-size, density: storyboard.build_dust plus a low skirt over the water
    ((4.0, -108.0, 1.6), (21.0, 12.0, 3.2), 0.30), ((9.0, -107.0, 2.5), (16.0, 11.0, 5.5), 0.26),
    ((12.0, -106.0, 9.0), (10.0, 8.0, 9.0), 0.22), ((17.0, -105.0, 20.0), (9.0, 7.0, 11.0), 0.15),
    ((24.0, -104.0, 33.0), (11.0, 8.0, 11.0), 0.08)]


def build_dust(col, colour):
    import bmesh
    puffs = []
    for k, (loc, scale, density) in enumerate(PUFFS):
        me = bpy.data.meshes.new("dust")
        b = bmesh.new()
        bmesh.ops.create_icosphere(b, subdivisions=2, radius=1.0)
        b.to_mesh(me)
        b.free()
        mat = sb.volume_material(f"f6_dust_{k}", colour, density, blob=True)
        me.materials.append(mat)
        vol = next(n for n in mat.node_tree.nodes if n.bl_idname == "ShaderNodeVolumeScatter")
        sock = vol.inputs["Density"].links[0].from_node.inputs[1]
        ob = bpy.data.objects.new("dust", me)
        ob.rotation_euler = (0, 0, 0.7 * k)
        col.objects.link(ob)
        puffs.append((ob, sock, loc, scale, density))
    return puffs


def dust_state(puffs, t):
    """The plume after the blast: the top drifts off east and thins, the foot sinks and spreads over the water."""
    fade = max(0.0, 1.0 - fs.smooth(t / DUST_GONE)) ** 1.6
    for k, (ob, sock, loc, scale, density) in enumerate(puffs):
        low = k < 2
        if low:
            ob.location = (loc[0] + 0.5 * t, loc[1], loc[2] * (1.0 - 0.4 * fs.smooth(t / 6.0)))
            ob.scale = (scale[0] * (1 + 0.07 * t), scale[1] * (1 + 0.06 * t), scale[2] * (1 - 0.3 * fs.smooth(t / 6.0)))
        else:
            ob.location = (loc[0] + (1.0 + 0.5 * k) * t, loc[1], loc[2] - (0.5 + 0.25 * k) * t)
            ob.scale = (scale[0] * (1 + 0.09 * t), scale[1] * (1 + 0.07 * t), scale[2] * (1 + 0.02 * t))
        sock.default_value = density * 1.2 * fade * (1.0 if low else max(0.0, 1.0 - t / 6.5))
        fs._hide(ob, sock.default_value < 1e-4)


def saturday(light="grey", heron=True, cart=True, bench=True):
    """The square on Saturday: gap, barrier, scaffolding, one tram, the shut cart, a bench, a flagpole, a coin."""
    S = fs.station_set(trams=("west",))
    S.rope = fs.build_flagpole(S.plaza)
    if bench:
        S.bench = sc.bench(width=2.4)
        S.bench.location, S.bench.rotation_euler, S.bench.scale = (*BENCH_AT, 0.0), (0, 0, math.pi), (fs.HERO,) * 3
    if cart:
        root = fs.new_root("cart", CART_AT[0], CART_AT[1], CART_YAW, ca.CART_SCALE)
        S.cart = fs.cart(root)
        S.coin = fs.build_coin(S.plaza, (4.55, -153.75))
    if heron:
        S.heron = ca.cast("heron", S.people, 1.6)
        S.heron.location, S.heron.rotation_euler = (*HERON_AT, 0.0), (0, 0, ca.heading(1.0, 0.25))
    if light == "grey":
        sb.lights_out("hall_glow", "lamp_white")
        sb.light_overcast(S.scene)
    else:
        sb.build_lamp_glow(S.plaza)
        sb.build_haze(S.plaza, 0.0004, (0.9, 0.85, 1.0, 1.0))
        sb.light_dusk(S.scene)
    return S


def common_update(S, t):
    fs.water_time(S, t)
    S.rope(fs.rope_swing(t, ROPE_TICKS), sway=0.05 * math.sin(1.7 * t))


# --------------------------------------------------------------------------
# Plates
# --------------------------------------------------------------------------

def plate_dusk():
    """Shot 1, first layer: Friday's dusk, the plume still hanging over the gap."""
    S = saturday("dusk")
    puffs = build_dust(S.plaza, (0.80, 0.74, 0.66, 1.0))

    def update(f):
        t = f / FPS
        common_update(S, t)
        dust_state(puffs, t)
    return S.scene, update


def plate_grey():
    """Shots 1 and 2: the storyboard's `quiet` picture, held. Dust, rope and water are all that moves."""
    S = saturday("grey")
    puffs = build_dust(S.plaza, (0.62, 0.62, 0.62, 1.0))

    def update(f):
        t = f / FPS
        common_update(S, t)
        dust_state(puffs, t)
    return S.scene, update


def plate_cart():
    """Shot 3: low and close on the shut cart from the south-west; the coin lies between us and it."""
    S = saturday("grey", heron=False)
    cam = S.cam
    cam.data.lens = 45.0
    pos = Vector((1.2, -159.2, 1.7))
    ca.aim(cam, pos, (6.0, -153.3, 1.2))
    cam.data.dof.use_dof, cam.data.dof.aperture_fstop = True, 4.0
    cam.data.dof.focus_distance = (Vector((CART_AT[0] - 0.8, CART_AT[1] - 1.0, 0.8)) - pos).length
    a = SHOTS[3][0]

    def update(f):
        t = (f - a) / FPS
        common_update(S, f / FPS)
        # the fish on its slack spring stirs in the wind, and settles
        S.cart.fish_dn.rotation_euler = (math.radians(2.2) * math.sin(1.9 * t) * math.exp(-0.25 * t)
                                         + math.radians(0.8) * math.sin(0.9 * t + 1.0), 0,
                                         math.radians(1.2) * math.sin(1.3 * t))
    return S.scene, update


CLOCK_TICK, TILT = 0.9, (1.8, 3.6)   # seconds into shot 4


def cam4(t):
    u = fs.ramp(t, *TILT)
    pos = Vector((9.0, -40.0, 1.7))
    tgt = Vector((20.2, 0.0, 24.9)).lerp(Vector((3.2, 1.5, 3.1)), u)
    return pos, tgt, fs.lerp(62.0, 40.0, u)


def plate_clock():
    """Shot 4: the tower clock goes to 09:14, the camera tilts down to the five doors. Nobody."""
    S = saturday("grey", heron=False)
    cam = S.cam
    cam.data.lens = 42.0
    a = SHOTS[4][0]
    # the Preacher, alone on his crate, the megaphone lowered. Nobody to talk to
    P = sc.preacher(fs.new_root("preacher", 8.7, -21.5, ca.heading(-0.05, -1.0), fs.TOY), "lowered")
    # a few blank leaflets left lying before the doors; one stirs
    sheets = []
    for k, (x, y, rz) in enumerate(((-3.2, -9.5, 0.3), (-1.6, -11.0, 1.2), (2.9, -8.4, -0.5), (0.4, -13.2, 2.1),
                                    (5.6, -11.8, 0.9))):
        mb = ca.MB("leaflet")
        mb.box("sc_leaflet" if k % 2 else "fs_paper", (-0.42, -0.6, 0.0), (0.42, 0.0, 0.02))
        ob = mb.build(S.plaza, loc=(x, y, 0.01))
        ob.rotation_mode = "XYZ"
        ob.rotation_euler = (0, 0, rz)
        sheets.append((ob, rz))

    def update(f):
        t = (f - a) / FPS
        common_update(S, f / FPS)
        pos, tgt, cam.data.lens = cam4(t)
        ca.aim(cam, pos, tgt)
        # the minute hand: a mechanical step with a small overshoot
        k = (t - CLOCK_TICK) * FPS
        m = 13.0 if k < 0 else 14.0 + 0.5 * math.exp(-k / 2.2) * math.cos(k * 1.5)
        S.minute.rotation_euler = (0, fs.minute_angle(m), 0)
        ob, rz = sheets[3]
        lift = math.radians(26) * math.exp(-((t - 4.25) / 0.28) ** 2) + math.radians(14) * math.exp(-((t - 4.7) / 0.18) ** 2)
        ob.rotation_euler = (lift, 0, rz)
        P.head.rotation_euler = (math.radians(fs.lerp(3, 19, fs.ramp(t, 3.8, 4.9))), 0, 0)   # his head sinks
    return S.scene, update


def clock_src(f):
    a = SHOTS[4][0]
    t = (f - a) / FPS
    if t < CLOCK_TICK:
        return a
    if t < CLOCK_TICK + 0.5:
        return f                                   # the tick, on ones
    if t < TILT[0]:
        return a + int((CLOCK_TICK + 0.5) * FPS)
    if t < TILT[1]:
        return f                                   # the tilt, on ones
    if t < 3.9:
        return a + int(round(TILT[1] * FPS))
    return twos(f)                                 # the leaflet stirs, on twos


HERON_SPEED, HERON_SCALE = 0.62, 1.6   # model units a second; one slow step takes 0.8 s


def plate_heron():
    """Shot 5: low on the road. The heron stalks across the empty tram tracks, towards us and to the left."""
    S = saturday("grey", heron=False)
    cam = S.cam
    cam.data.lens = 35.0
    pos = Vector((10.5, -147.6, 0.75))
    ca.aim(cam, pos, (-9.0, -141.4, 2.35))
    start = Vector((2.3, -141.3))
    way = Vector((-0.12, -1.0)).normalized()
    root = fs.new_root("heron", start.x, start.y, ca.heading(way.x, way.y), HERON_SCALE)
    Hn = fs.heron(root)
    cam.data.dof.use_dof, cam.data.dof.aperture_fstop = True, 2.4
    cam.data.dof.focus_distance = ((start + way * 2.0).to_3d() - pos).length
    a = SHOTS[5][0]

    def update(f):
        t = (f - a) / FPS
        common_update(S, f / FPS)
        # it is already walking when we cut in; it stops once, looks, and goes on
        s = HERON_SPEED * (t + 0.9 - pause_area(t))
        p = start + way * (s * 0.80 * HERON_SCALE)
        root.location = (p.x, p.y, 0.0)
        fs.heron_pose(Hn, s)
        look = fs.ramp(t, 3.0, 3.4) - fs.ramp(t, 4.0, 4.4)   # it turns its head to the empty square
        Hn.neck.rotation_euler = (Hn.neck.rotation_euler[0], 0, math.radians(-38) * look)
    return S.scene, update


def pause_area(t):
    """Seconds of walking lost to the heron's stop (it eases out of its stride at 2.9 s and back in at 4.1 s)."""
    lost, dt = 0.0, 1.0 / 48
    x = 0.0
    while x < t:
        lost += dt * (fs.ramp(x, 2.7, 3.1) - fs.ramp(x, 3.9, 4.3))
        x += dt
    return lost


BENCH_CAM = (8.1, -171.2, 5.0)


def bench_people(S):
    """Greet and Henk on the bench, their backs to us; the Girl across the gap on her suitcase."""
    north = math.pi
    G = sc.greet(fs.new_root("greet", GREET_AT[0], GREET_AT[1], north, fs.HERO), "apron", "sit", mood="sad")
    G.arms = fs.greet_arms(G)
    H = sc.henk(fs.new_root("henk", HENK_AT[0], HENK_AT[1], north - math.radians(4), fs.TOY), "sit", mood="sad")
    H.root.location.z = 0.40 * fs.PART_SCALE * (fs.HERO - fs.TOY)       # the bench is Greet's size
    H.head.rotation_euler = (math.radians(15), 0, math.radians(3))
    Gl = sc.girl(fs.new_root("girl", GIRL_AT[0], GIRL_AT[1], ca.heading(0.25, -1.0), fs.TOY), "sit_on_case", mood="sad")
    arms = fs.girl_arms(Gl)
    for which in "lr":   # elbows on her knees, chin on her fists
        arms.set(which, [fs.GIRL_S, (0.26, -0.40, 1.00), (0.13, -0.34, 1.36)])
    Gl.head.rotation_euler = (math.radians(12), 0, 0)
    card = fs.photo_card(S.people, PHOTO, w=0.30, h=0.225, border=0.02, sat=1.15)
    card.parent = G.body
    return G, H, Gl, card


SIT_LAP = [fs.GREET_S, (0.47, -0.20, 1.02), (0.17, -0.40, 1.14)]            # story_cast's sitting Greet
SIT_POCKET = [fs.GREET_S, (0.64, 0.02, 1.02), (0.42, -0.26, 1.11)]          # a hand in the apron's pocket: elbow out
SIT_SHOW = [fs.GREET_S, (0.58, -0.06, 0.98), (0.66, -0.30, 1.24)]           # the card, out at her side where we see it
SIT_PHOTO = [fs.GREET_S, (0.50, -0.20, 0.98), (0.26, -0.44, 1.10)]          # the photograph, in both hands
SIT_LOW = [fs.GREET_S, (0.50, -0.20, 0.98), (0.26, -0.43, 1.08)]            # ... sunk to her lap
G_SIT = 0.44                                                                # story_cast: her numbers stand 0.44 up


def greet_photo_pose(G, card, t):
    """Shot 6, Greet's hands. t: seconds into the shot (the insert, 2.5-5.0, is another plate)."""
    u1 = fs.ramp(t, 0.4, 1.0)           # her right hand goes to the apron pocket
    u2 = fs.ramp(t, 1.1, 1.7)           # and comes out with a small card, at her side
    u3 = fs.ramp(t, 2.0, 2.5)           # she brings it in front of her; the left hand joins it
    u4 = fs.ramp(t, 5.3, 6.0)           # she looks up; her hands sink a little
    r = fs.lerp_pts(fs.lerp_pts(fs.lerp_pts(fs.lerp_pts(SIT_LAP, SIT_POCKET, u1), SIT_SHOW, u2), SIT_PHOTO, u3), SIT_LOW, u4)
    l = fs.lerp_pts(fs.lerp_pts(SIT_LAP, SIT_PHOTO, fs.ramp(t, 2.0, 2.5)), SIT_LOW, u4)
    G.arms.set("r", r)
    G.arms.set("l", l)
    nod = fs.lerp(fs.lerp(8, 20, fs.ramp(t, 1.2, 1.9)), -4, fs.ramp(t, 5.2, 5.9))
    turn = 16 * fs.ramp(t, 1.2, 1.8) * (1 - u3) - 6 * fs.ramp(t, 5.3, 6.0)     # to the card at her right, then up and out
    G.head.rotation_euler = (math.radians(nod + 5 * u3 * (1 - u4)), 0, math.radians(turn))
    fs._hide(card, t < 1.0)
    wrist, elbow = Vector((-r[2][0], r[2][1], r[2][2])), Vector((-r[1][0], r[1][1], r[1][2]))
    fist = wrist + (wrist - elbow).normalized() * 0.05
    held = Vector((0.0, -0.545, 1.25)).lerp(Vector((0.0, -0.535, 1.22)), u4)
    c = (fist + Vector((0.0, -0.02, 0.13))).lerp(held, u3)
    card.location = (c - Vector((0, 0, G_SIT))) * fs.PART_SCALE
    card.rotation_euler = (math.radians(fs.lerp(fs.lerp(78, 50, u3), 38, u4)), 0, math.pi + math.radians(48) * (1 - u3))


def plate_bench():
    """Shot 6, the wide: over the two of them to the gap. Focus on them, and at the end on the Girl."""
    S = saturday("grey", heron=False)
    G, H, Gl, card = bench_people(S)
    cam = S.cam
    cam.data.lens = 95.0
    pos = Vector(BENCH_CAM)
    far = Vector((GIRL_AT[0], GIRL_AT[1], 1.4))
    ca.aim(cam, pos, (-8.3, -96.2, -4.3))
    near_d = (Vector((2.0, BENCH_AT[1], 2.0)) - pos).length
    far_d = (far - pos).length
    cam.data.dof.use_dof, cam.data.dof.aperture_fstop = True, 1.2
    a = SHOTS[6][0]

    def update(f):
        t = (f - a) / FPS
        common_update(S, f / FPS)
        greet_photo_pose(G, card, (twos(f) - a) / FPS)         # the toys on twos, the focus pull on ones
        u = fs.ramp(t, 5.5, 6.5)
        cam.data.dof.focus_distance = 1.0 / fs.lerp(1.0 / near_d, 1.0 / far_d, u)
        Gl.head.rotation_euler = (math.radians(fs.lerp(12, -5, fs.ramp((twos(f) - a) / FPS, 6.0, 6.6))), 0, 0)   # she looks up too
    return S.scene, update


def bench_src(f):
    a = SHOTS[6][0]
    t = (f - a) / FPS
    if t < 0.5:
        return a
    if t < 2.5:
        return twos(f)
    if t < 5.2:
        return a + int(5.2 * FPS) - (a + int(5.2 * FPS)) % 2
    if t < 5.5:
        return twos(f)
    if t < 6.5:
        return f
    if t < 6.7:
        return twos(f)
    return a + int(6.7 * FPS) + 1


def plate_photo():
    """Shot 6, the insert: over her shoulder, the photograph in her hands."""
    S = saturday("grey", heron=False)
    G, H, Gl, card = bench_people(S)
    greet_photo_pose(G, card, 3.0)
    for o in (G.head, *G.head.children_recursive):   # her point of view: the camera is where her eyes are
        fs._hide(o, True)
    cam = S.cam
    cam.data.lens = 31.0
    bpy.context.view_layer.update()
    M = G.root.matrix_world.copy()
    eye = M @ (Vector((0.0, -0.215, 1.115)) * fs.PART_SCALE)
    look = M @ (Vector((0.0, -0.55, 0.80)) * fs.PART_SCALE)
    ca.aim(cam, eye, look)
    cam.data.clip_start = 0.02
    cam.data.dof.use_dof, cam.data.dof.aperture_fstop = True, 2.8
    cam.data.dof.focus_distance = (look - eye).length

    def update(f):
        common_update(S, f / FPS)
    return S.scene, update


PLATES = {
    "dusk": dict(build=plate_dusk, samples=20),
    "grey": dict(build=plate_grey, samples=16),
    "cart": dict(build=plate_cart, samples=24, scale=1.05),
    "clock": dict(build=plate_clock, samples=16),
    "heron": dict(build=plate_heron, samples=24),
    "bench": dict(build=plate_bench, samples=24, scale=BENCH_PUSH),
    "photo": dict(build=plate_photo, samples=64, scale=1.06),
}


def layers(f):
    t = f / FPS
    if f < SHOTS[2][1]:
        w = fs.ramp(t, *DISSOLVE)
        out = []
        if w < 1.0:
            out.append(("dusk", twos(f), 1.0 - w, DUSK))
        if w > 0.0:
            out.append(("grey", twos(f), w, GREY))
        return out
    if f < SHOTS[3][1]:
        u = (f - SHOTS[3][0]) / 120.0
        return [("cart", twos(f), 1.0, dict(GREY, zoom=1.0 + 0.045 * u, centre=(0.58, 0.5)))]
    if f < SHOTS[4][1]:
        return [("clock", clock_src(f), 1.0, GREY)]
    if f < SHOTS[5][1]:
        return [("heron", twos(f), 1.0, GREY)]
    a = SHOTS[6][0]
    ts = (f - a) / FPS
    if 2.5 <= ts < 5.0:
        u = (ts - 2.5) / 2.5
        return [("photo", a + 60, 1.0, dict(INSERT, zoom=1.0 + 0.055 * u, centre=(0.5, 0.5)))]
    z = 1.0 + (BENCH_PUSH - 1.0) * fs.ramp(ts, 5.3, 6.9)    # as she looks up, we lean in towards the far side
    return [("bench", bench_src(f), 1.0, dict(GREY, sat=0.5, zoom=z, centre=(0.47, 0.30)))]


FILM = fs.Film("film_6", "saturday", 35.0, SHOTS, PLATES, layers, poster=200, doc=__doc__)


# --------------------------------------------------------------------------
# The photograph of 1962
# --------------------------------------------------------------------------

def fa_pose(name):
    return fs.fa.POSES[name]


def photo_scene():
    """This square, whole, on a bright day in 1962: a young woman with one small suitcase, a young man at a
    herring cart, both smiling at whoever holds the camera."""
    scene, cam = ca.reset_scene()
    col = ca.new_collection("station")
    ca.build_station(col)
    ca.build_plaza(ca.new_collection("plaza"))
    fs.build_clock_0914(col)
    ca.exterior_light(scene, sky_strength=0.9, sun_energy=6.0)
    scene.view_settings.exposure = 0.1
    C = Vector((1.3, -152.0))
    root = fs.new_root("cart", C.x, C.y, ca.heading(-0.12, -1.0), ca.CART_SCALE)
    cart = fs.cart(root)
    fs.cart_open(cart, 1.0)
    hroot = fs.new_root("henk", C.x + 2.25, C.y - 0.3, ca.heading(-0.25, -1.0), fs.TOY * 1.04)
    hhead, harms = fs.henk_1962(hroot)
    harms.set("l", fa_pose("up"))
    harms.set("r", [(0.30, 0, 1.18), (0.56, -0.12, 1.02), (0.70, -0.30, 1.06)])   # a hand on his cart
    hhead.rotation_euler = (0, math.radians(5), math.radians(8))
    groot = fs.new_root("greet", C.x - 2.7, C.y - 0.5, ca.heading(0.22, -1.0), fs.HERO * 0.97)
    ghead, garms = fs.greet_1962(groot)

    def suitcase(p, hand, d):   # one small suitcase
        o = hand + Vector((0, 0.0, -0.36))
        p.box("fs_case_brown", tuple(o), (0.52, 0.17, 0.36))
        p.box("fs_case_dark", tuple(o), (0.535, 0.05, 0.37))
        for sx in (-1, 1):
            p.box("fs_case_dark", (o.x + sx * 0.20, o.y, o.z), (0.05, 0.18, 0.37))
        p.tube("fs_case_dark", [(o.x - 0.10, o.y, o.z + 0.18), (o.x - 0.07, o.y, o.z + 0.27), (o.x + 0.07, o.y, o.z + 0.27),
                                (o.x + 0.10, o.y, o.z + 0.18)], 0.022, segs=5, smooth=2)
    garms.set("r", [(0.26, 0, 0.74), (0.49, -0.02, 0.59), (0.48, -0.08, 0.42)], held=suitcase, key="case")
    garms.set("l", [(0.26, 0, 0.74), (0.52, -0.06, 0.80), (0.60, -0.14, 1.08)])   # a small wave
    ghead.rotation_euler = (0, math.radians(6), math.radians(6))
    cam.data.lens = 40.0
    cam.data.sensor_fit = "HORIZONTAL"
    pos = Vector((1.25, -161.4, 1.8))
    ca.aim(cam, pos, (1.25, -100.0, 6.0))
    cam.data.dof.use_dof, cam.data.dof.aperture_fstop = True, 2.0
    cam.data.dof.focus_distance = (Vector((C.x, C.y, 1.8)) - pos).length
    return scene


def sepia(src, dst):
    """Black and white print, toned brown, a little soft, darker towards the corners, the blacks faded."""
    import numpy as np
    from PIL import Image, ImageFilter
    im = Image.open(src).convert("RGB").resize((800, 600), Image.LANCZOS)
    im = im.filter(ImageFilter.GaussianBlur(0.7))
    a = np.asarray(im, dtype=np.float32) / 255.0
    y = a @ np.array([0.30, 0.59, 0.11], dtype=np.float32)
    y = np.clip((y - 0.5) * 1.12 + 0.5, 0, 1) ** 0.92
    rnd = np.random.default_rng(1962)
    y = np.clip(y + rnd.normal(0.0, 0.018, y.shape).astype(np.float32), 0, 1)
    hh, ww = y.shape
    yy, xx = np.mgrid[0:hh, 0:ww]
    r = np.hypot((xx - ww / 2) / (ww / 2), (yy - hh / 2) / (hh / 2))
    y *= 1.0 - 0.5 * np.clip((r - 0.40) / 0.95, 0, 1) ** 1.7
    y = 0.07 + 0.90 * y                                      # faded blacks, paper-white highlights
    dark, light = np.array([0.20, 0.12, 0.06]), np.array([1.0, 0.93, 0.78])
    rgb = dark + (light - dark) * y[..., None] ** np.array([0.92, 1.0, 1.12])
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    Image.fromarray((np.clip(rgb, 0, 1) * 255 + 0.5).astype(np.uint8)).save(dst, quality=90)
    print("wrote", dst)


def cmd_photo(args, out):
    png = os.path.join(out, "photo_1962.png")
    if bpy is not None and not args.tone_only:
        scene = photo_scene()
        ca.set_quality(scene, args.samples, (1200, 900), motion_blur=False)
        if os.path.exists(png):
            os.remove(png)
        print(f"photograph: {ca.render_frame(scene, png):.0f} s")
    try:
        import PIL  # noqa: F401
    except ImportError:
        return fs.other_python(os.path.abspath(__file__), ["--out", out, "photo", "--tone-only"])
    sepia(png, PHOTO)


# --------------------------------------------------------------------------
# Sound: natural sound only
# --------------------------------------------------------------------------

def cmd_cues(args, out):
    s4, s5, s6 = (SHOTS[n][0] / FPS for n in (4, 5, 6))
    cues = [
        {"t": 0.0, "cue": "amb_quiet", "dur": 35.0, "gain": 0.8, "fade_in": 1.5},
        {"t": 0.0, "cue": "dust_settle", "dur": 6.5, "gain": 0.9},
        {"t": 13.6, "cue": "heron_croak", "gain": 0.4, "far": 0.8, "pan": -0.5},        # far off, over the shut cart
        {"t": s4 + CLOCK_TICK, "cue": "plunger_click", "gain": 0.3, "far": 0.4},        # the minute hand: 09:14
        {"t": round(s4 + 4.25, 2), "cue": "paper_rustle", "gain": 0.3, "far": 0.4},     # a leaflet stirs before the doors
        {"t": round(s6 + 0.5, 2), "cue": "paper_rustle", "gain": 0.6, "pan": 0.1},      # her hand in the apron pocket
        {"t": round(s6 + 1.3, 2), "cue": "paper_rustle", "gain": 0.5, "pan": 0.1},      # the photograph comes out
        {"t": round(s6 + 2.2, 2), "cue": "paper_rustle", "gain": 0.35},                 # in both hands
    ]
    for k in ROPE_TICKS:   # the pole stands left of the middle in shots 1 and 2
        if k < 12.0:
            cues.append({"t": k, "cue": "flag_rope", "gain": 0.5 if k < 5.0 else 0.8, "pan": -0.4})
    for k in (17.4, 19.3, 21.6, 24.0, 29.2, 31.9, 34.1):                                # the rope, off screen, in the later shots
        cues.append({"t": k, "cue": "flag_rope", "gain": 0.5, "far": 0.7})
    # the heron: one unhurried step at a time, a stop in the middle; it crosses from right to left
    t, n = 0.0, 0
    while t < 6.0:
        nxt = (math.floor(HERON_SPEED * (t + 0.9 - pause_area(t)) / 0.50) + 1) * 0.50
        while t < 6.0 and HERON_SPEED * (t + 0.9 - pause_area(t)) < nxt:
            t += 1.0 / 48
        if t < 5.9:
            cues.append({"t": round(s5 + t, 2), "cue": "footsteps", "dur": 0.25, "gain": 0.5,
                         "pan": round(0.5 - 0.15 * n, 2)})
            n += 1
    fs.write_cues(CUES, 35.0, cues, target_lufs=-30,
                  note="Film 6, Saturday: natural sound only. Written by tools/blender/cutscene/film_6.py cues.")


def _photo_args(p):
    p.add_argument("--samples", type=int, default=64)
    p.add_argument("--tone-only", action="store_true")


if __name__ == "__main__":
    fs.main(FILM, os.path.abspath(__file__), {"photo": (_photo_args, cmd_photo), "cues": (lambda p: None, cmd_cues)})
