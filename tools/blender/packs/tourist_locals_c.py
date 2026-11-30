#!/usr/bin/env python3
"""Character pack "Tourist Season", locals batch 3: nine more defenders for the canal street.

    python tools/blender/packs/tourist_locals_c.py                 # build + check + render everything
    python tools/blender/packs/tourist_locals_c.py build [name..]  # -> assets/models/tourist/<name>.glb
    python tools/blender/packs/tourist_locals_c.py check           # verify the exported .glb conventions
    python tools/blender/packs/tourist_locals_c.py render          # -> assets/renders/sheet_tourist_locals_c.png
                                                                   #    assets/sprites/tourist/<name>.png

Same conventions and render rig as packs/tourist.py (Blender +Z up, models face -Y, origin on the
ground or waterline under the centre; exported +Y up, facing +Z). Helpers are imported from
tourist.py, build_models.py and render_sheet.py; nothing in those files is changed.
"""
import argparse
import math
import os
import sys
import time

import bpy  # must come first: it registers bmesh/mathutils
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..")))
import build_models as bm  # noqa: E402
import render_sheet as rs  # noqa: E402
import tourist as tp  # noqa: E402  (also registers the pack's shared colours)

Part = bm.Part
front, circle, cobble_base, cart_wheel, smile = tp.front, tp.circle, tp.cobble_base, tp.cart_wheel, tp.smile
MODEL_DIR, SPRITE_DIR = tp.MODEL_DIR, tp.SPRITE_DIR
SHEET_PATH = os.path.join(bm.ROOT, "assets", "renders", "sheet_tourist_locals_c.png")
SHEET_TITLE = "TOURIST SEASON: LOCALS (3)"
TRI_BUDGET = 3500

# Extra flat colours for this batch (same tuple layout as build_models.MATERIALS).
bm.MATERIALS.update({
    "bike_path": ("#CC4B3A", 0.8, 0.0, 0.0),
    "canal": ("#3F9EC6", 0.3, 0.0, 0.0),
    "canal_light": ("#8FD3EA", 0.3, 0.0, 0.0),
    "hull_black": ("#2B3038", 0.5, 0.0, 0.0),
    "boat_green": ("#3E9468", 0.6, 0.0, 0.0),
    "robe_red": ("#B2414F", 0.7, 0.0, 0.0),
    "hair_grey": ("#D5D9DE", 0.6, 0.0, 0.0),
    "uniform_navy": ("#27324F", 0.7, 0.0, 0.0),
    "hivis": ("#DDEE2C", 0.6, 0.0, 0.0),
    "reflect": ("#E6EAEE", 0.3, 0.0, 0.0),
    "awning_green": ("#2F7D55", 0.6, 0.0, 0.0),
    "cafe_brown": ("#5E3B26", 0.7, 0.0, 0.0),
    "lamp_warm": ("#FFDD8C", 0.4, 0.0, 3.0),
    "window_glow": ("#FFC65C", 0.4, 0.0, 1.2),
    "rust": ("#C05A2A", 0.8, 0.0, 0.0),
    "rust_dark": ("#84401F", 0.8, 0.0, 0.0),
    "weed": ("#6FAE3A", 0.7, 0.0, 0.0),
    "crane_yellow": ("#F5B81E", 0.5, 0.0, 0.0),
    "zinc": ("#BCC6CF", 0.4, 0.0, 0.0),
    "sign_red": ("#DB2F2B", 0.5, 0.0, 0.0),
    "skin_brown": ("#A8704A", 0.7, 0.0, 0.0),
    "skin_brown_shade": ("#8C5837", 0.7, 0.0, 0.0),
    "hair_black": ("#2A2523", 0.6, 0.0, 0.0),
    "hair_ginger": ("#D9772B", 0.6, 0.0, 0.0),
})


# --------------------------------------------------------------------------
# Shared bits
# --------------------------------------------------------------------------

def X(loc=(0, 0, 0), rot=(0, 0, 0), s=1.0):
    """Frame matrix with a uniform scale, for Part.frame (so small figures reuse full-size numbers)."""
    return bm._xf(loc, rot, (s, s, s))


def water_base(p, r):
    """Round patch of canal: the waterline is the model origin."""
    p.rod("canal", (0, 0, 0), (0, 0, 0.06), r, r * 0.96, segs=16)


def ripple(p, x, y, w, rot=0):
    p.ball("canal_light", (x, y, 0.056), scale=(w, w * 0.30, 0.02), rot=(0, 0, rot), sub=1)


def face(p, c, r, skin="skin", shade="skin_shade", brow=None, brow_mat="hair_brown", mouth=None, sub=3, ears=True):
    """Head with the pack's face: dot eyes, button nose, optional brows (negative angle = angry) and mouth."""
    k = r / 0.36
    p.ball(skin, c, r=r, sub=sub)
    for sx in (-1, 1):
        p.ball("black", front(c, r, sx * 0.135 * k, 0.04 * k), r=0.048 * k, sub=1)
        if ears:
            p.ball(skin, (c[0] + sx * r, c[1] + 0.02 * k, c[2] - 0.02 * k), r=0.09 * k, sub=1)
        if brow is not None:
            x, y, z = front(c, r, sx * 0.135 * k, 0.15 * k, 0.01 * k)
            p.box(brow_mat, (x, y, z), (0.16 * k, 0.04 * k, 0.045 * k), rot=(0, sx * brow, 0))
    p.ball(shade, front(c, r, 0, -0.03 * k, 0.01 * k), r=0.055 * k, sub=1)
    x, y, z = front(c, r, 0, -0.15 * k)
    if mouth == "flat":
        p.box("mouth", (x, y, z), (0.15 * k, 0.04 * k, 0.035 * k))
    elif mouth == "frown":
        for sx in (-1, 1):
            xx, yy, zz = front(c, r, sx * 0.055 * k, -0.17 * k)
            p.box("mouth", (xx, yy, zz), (0.115 * k, 0.04 * k, 0.04 * k), rot=(0, sx * 26, 0))
    elif mouth == "smile":
        smile(p, "mouth", c, r, -0.12 * k, w=0.12 * k)
    elif mouth == "open":
        p.rod("mouth", (x, y + 0.03 * k, z), (x, y - 0.012 * k, z), 0.085 * k, segs=8)


def stripes(p, mats, n, w, length, valance=0.16, thick=0.06):
    """Striped awning slope in the current frame: runs from y = 0 down to y = -length."""
    for i in range(n):
        mat, x = mats[i % 2], (i - (n - 1) / 2) * w
        p.box(mat, (x, -length / 2, 0), (w, length, thick))
        if valance:
            p.box(mat, (x, -length, -valance / 2 - 0.01), (w, 0.05, valance))


def ring_yz(p, mat, c, r, thick, n=10, segs=4):
    """Bike wheel / hoop standing in the YZ plane."""
    p.tube(mat, [(c[0], c[1] + r * math.sin(a), c[2] - r * math.cos(a)) for a in circle(n)], thick, segs=segs,
           smooth=0)


def ring_xz(p, mat, c, r, thick, n=10, segs=4):
    p.tube(mat, [(c[0] + r * math.sin(a), c[1], c[2] - r * math.cos(a)) for a in circle(n)], thick, segs=segs,
           smooth=0)


def beam(p, mat, a, b, w, h):
    """Square beam between two points in the YZ plane."""
    a, b = Vector(a), Vector(b)
    d = b - a
    p.box(mat, (a + b) / 2, (w, d.length, h), rot=(math.degrees(math.atan2(d.z, d.y)), 0, 0))


# --------------------------------------------------------------------------
# 1. Bike lane stream: three commuters, heads down, on a strip of red cycle path
# --------------------------------------------------------------------------

def commuter(p, M, coat, trousers, bike_mat, look):
    """One hunched rider on a stubby city bike heading -Y (authored full size, placed by M)."""
    p.frame = M
    wr, cz = 0.28, 0.33
    for cy in (-0.40, 0.40):
        ring_yz(p, "black", (0, cy, cz), wr, 0.05)
        p.rod("sprinkler_grey", (0, cy - wr, cz), (0, cy + wr, cz), 0.014, segs=3)
        p.rod("sprinkler_grey", (0, cy, cz - wr), (0, cy, cz + wr), 0.014, segs=3)
    for a, b, r in (((0, 0.08, 0.33), (0, 0.22, 0.90), 0.04), ((0, -0.30, 0.84), (0, 0.08, 0.33), 0.04),
                    ((0, -0.30, 0.80), (0, -0.40, 0.33), 0.035), ((0, 0.08, 0.33), (0, 0.40, 0.33), 0.03),
                    ((0, 0.20, 0.82), (0, 0.40, 0.33), 0.03), ((0, -0.31, 0.78), (0, -0.26, 1.08), 0.04)):
        p.rod(bike_mat, a, b, r, segs=4)
    p.rod("steel", (-0.25, -0.27, 1.09), (0.25, -0.27, 1.09), 0.03, segs=4)
    p.ball("brown", (0, 0.25, 0.94), scale=(0.11, 0.17, 0.06), sub=1)
    # legs mid-pedal
    p.tube(trousers, [(0.13, 0.26, 1.00), (0.17, -0.06, 0.86), (0.16, 0.00, 0.50)], 0.10, segs=5, smooth=2)
    p.ball("black", (0.16, -0.04, 0.45), scale=(0.09, 0.17, 0.07), sub=1)
    p.tube(trousers, [(-0.13, 0.26, 1.00), (-0.17, 0.08, 0.66), (-0.16, 0.18, 0.27)], 0.10, segs=5, smooth=2)
    p.ball("black", (-0.16, 0.14, 0.22), scale=(0.09, 0.17, 0.07), sub=1)
    # torso leaning into the wind
    p.rod(coat, (0, 0.28, 0.94), (0, -0.04, 1.46), 0.36, 0.29, segs=8, flat=0.8)
    p.rod(coat, (0, -0.04, 1.46), (0, -0.08, 1.54), 0.29, 0.15, segs=8, flat=0.8)
    for sx in (-1, 1):
        p.tube(coat, [(sx * 0.27, -0.02, 1.40), (sx * 0.33, -0.20, 1.26), (sx * 0.24, -0.27, 1.14)], 0.09, segs=5,
               smooth=2)
        p.ball("skin" if look != "scarf" else "skin_brown", (sx * 0.24, -0.28, 1.11), r=0.095, sub=1)
    c, r = (0, 0, 0), 0.34
    p.frame = M @ X((0, -0.22, 1.80), rot=(30, 0, 0))  # head down
    if look == "scarf":
        face(p, c, r, skin="skin_brown", shade="skin_brown_shade", brow=-18, brow_mat="hair_black", sub=2)
        p.ball("hair_black", (0, 0.06, 0.08), scale=(0.36, 0.35, 0.32))
    elif look == "hood":
        face(p, c, r, brow=-18, brow_mat="hair_brown", sub=2, ears=False)
        p.ball(coat, (0, 0.10, 0.05), scale=(0.40, 0.38, 0.40))
    else:
        face(p, c, r, brow=-18, brow_mat="hair_brown", sub=2)
        p.ball("delft_blue", (0, 0.03, 0.10), scale=(0.365, 0.36, 0.31))  # beanie
        p.rod("delft_blue", (0, 0.03, 0.05), (0, 0.03, 0.14), 0.37, 0.365, segs=10)
        p.ball("white", (0, 0.03, 0.44), r=0.09, sub=1)
    p.frame = M
    if look == "scarf":  # streaming out behind
        p.rod("party_yellow", (0, -0.08, 1.50), (0, -0.10, 1.60), 0.22, 0.20, segs=8, flat=0.85)
        p.tube("party_yellow", [(0.05, 0.02, 1.56), (0.10, 0.34, 1.62), (0.08, 0.66, 1.72), (0.12, 0.94, 1.64)],
               [0.10, 0.09, 0.08, 0.06], segs=5, smooth=2, flat=0.45)


def bike_lane_stream(root):
    base = Part("base")
    L, W, c = 1.50, 0.70, 0.16

    def slab(grow):
        l, w = L + grow, W + grow
        return [(-w + c, -l), (w - c, -l), (w, -l + c), (w, l - c), (w - c, l), (-w + c, l), (-w, l - c), (-w, -l + c)]

    base.prism("cobble", slab(0.07), 0.06, loc=(0, 0, 0.03))  # kerb
    base.prism("bike_path", slab(0.0), 0.05, loc=(0, 0, 0.075))  # red asphalt
    for sx in (-1, 1):
        base.box("white", (sx * (W - 0.09), 0, 0.101), (0.05, 2 * L - 0.44, 0.006))
    for y in (-0.92, 0.0, 0.92):  # worn direction chevrons, no pictograms
        base.prism("white", [(-0.13, 0.10), (0, -0.04), (0.13, 0.10), (0.13, 0.02), (0, -0.12), (-0.13, 0.02)], 0.006,
                   loc=(0, y - 0.42, 0.101))
    base.build(root)

    riders = ((0.15, -0.86, "dutch_orange", "trouser_navy", "bike_black", "beanie"),
              (-0.16, 0.00, "party_yellow", "ink", "delft_blue", "hood"),
              (0.15, 0.86, "shirt_teal", "trouser_navy", "awning_red", "scarf"))
    for i, (x, y, coat, trousers, bike_mat, look) in enumerate(riders):
        rider = Part(f"rider_{i + 1}", origin=(x, y, 0.10))  # bob / slide these along the lane
        commuter(rider, X((x, y, 0.10), s=0.74), coat, trousers, bike_mat, look)
        rider.build(root)


# --------------------------------------------------------------------------
# 2. Houseboat grump
# --------------------------------------------------------------------------

def houseboat_grump(root):
    base = Part("base")
    water_base(base, 1.28)
    for x, y, w, rot in ((-0.86, -0.62, 0.20, 40), (0.90, -0.30, 0.18, -30), (0.78, 0.86, 0.16, 20),
                         (-0.92, 0.50, 0.15, -20), (0.30, -1.16, 0.14, 0)):
        ripple(base, x, y, w, rot)
    hull = [(-0.60, 0.95), (0.60, 0.95), (0.64, -0.35), (0.42, -0.85), (0, -1.05), (-0.42, -0.85), (-0.64, -0.35)]
    base.prism("hull_black", hull, 0.38, loc=(0, 0, 0.23))
    base.prism("awning_red", [(x * 1.04, y * 1.03) for x, y in hull], 0.07, loc=(0, 0, 0.42))  # rubbing strake
    base.prism("barrel_wood", [(x * 0.93, y * 0.94) for x, y in hull], 0.04, loc=(0, 0, 0.455))  # deck
    # cabin
    base.box("boat_green", (0, 0.44, 0.84), (0.98, 0.90, 0.74))
    base.box("white", (0, 0.44, 1.24), (1.12, 1.04, 0.07))
    base.box("cream", (0, 0.44, 0.50), (1.00, 0.92, 0.06))
    for sx in (-1, 1):  # side windows with shutters half closed
        base.box("white", (sx * 0.492, 0.44, 0.90), (0.02, 0.56, 0.36))
        base.box("water", (sx * 0.50, 0.44, 0.90), (0.02, 0.48, 0.28))
        base.box("white", (sx * 0.505, 0.44, 0.90), (0.02, 0.04, 0.28))
    base.box("wood_dark", (-0.22, -0.015, 0.80), (0.30, 0.02, 0.60))  # door
    base.ball("gold", (-0.12, -0.03, 0.80), r=0.03, sub=1)
    base.box("white", (0.22, -0.012, 0.92), (0.36, 0.02, 0.36))
    base.box("water", (0.22, -0.02, 0.92), (0.28, 0.02, 0.28))
    ring_yz(base, "dutch_orange", (-0.51, 0.80, 0.86), 0.12, 0.05, n=8)  # life ring
    # roof garden and stove pipe
    base.box("wood", (0.18, 0.20, 1.33), (0.56, 0.18, 0.12))
    for k, mat in enumerate(("awning_red", "sash_pink", "awning_red")):
        base.ball("hose_green", (0.0 + 0.18 * k, 0.20, 1.41), scale=(0.11, 0.10, 0.07), sub=1)
        base.ball(mat, (0.0 + 0.18 * k, 0.19, 1.47), r=0.07, sub=1)
    base.rod("grey_dark", (-0.30, 0.66, 1.27), (-0.30, 0.66, 1.56), 0.06, segs=6)
    base.rod("grey_dark", (-0.30, 0.66, 1.56), (-0.30, 0.66, 1.61), 0.11, 0.03, segs=6)
    base.build(root)

    spot = (0, -0.46, 0.475)
    man = Part("resident", origin=spot)  # yaw to aim the hose
    man.frame = M = X(spot, s=0.74)
    for sx in (-1, 1):
        man.ball("hibiscus", (sx * 0.17, -0.08, 0.07), scale=(0.15, 0.26, 0.09))  # fluffy slippers
        man.rod("skin", (sx * 0.16, 0, 0.08), (sx * 0.16, 0, 0.42), 0.085, segs=6)
    man.rod("robe_red", (0, 0, 0.34), (0, 0, 1.24), 0.45, 0.31, segs=10, flat=0.8)  # dressing gown
    man.rod("robe_red", (0, 0, 1.24), (0, 0, 1.31), 0.31, 0.16, segs=10, flat=0.8)
    man.rod("cream", (0, 0, 0.78), (0, 0, 0.87), 0.392, 0.378, segs=10, flat=0.8)  # cord
    man.prism("cream", [(-0.15, 0), (0.15, 0), (0, -0.36)], 0.05, loc=(0, -0.252, 1.27), rot=(90, 0, 0))
    man.tube("robe_red", [(-0.30, 0, 1.18), (-0.46, -0.20, 1.02), (-0.18, -0.44, 1.07)], 0.10, segs=6, smooth=2)
    man.ball("skin", (-0.13, -0.48, 1.08), r=0.105)
    man.tube("robe_red", [(0.30, 0, 1.18), (0.48, -0.26, 1.08), (0.16, -0.62, 1.13)], 0.10, segs=6, smooth=2)
    man.ball("skin", (0.11, -0.65, 1.14), r=0.105)
    # the hose: coil at his feet, brass nozzle, jet of canal water
    man.tube("hose_green", [(-0.02, -0.40, 1.06), (-0.26, -0.32, 0.80), (-0.46, -0.16, 0.40), (-0.56, -0.02, 0.07)],
             0.055, segs=5, smooth=3)
    man.tube("hose_green", [(-0.52 + 0.17 * math.cos(a), -0.14 + 0.17 * math.sin(a), 0.06) for a in circle(8, 0.7)],
             0.055, segs=5, smooth=0)
    man.rod("brass", (0, -0.38, 1.07), (0, -0.84, 1.17), 0.055, segs=6)
    man.rod("brass_dark", (0, -0.84, 1.17), (0, -0.96, 1.195), 0.07, 0.095, segs=6)
    for k in range(1, 5):
        man.ball("water", (0, -0.96 - 0.17 * k, 1.195 + 0.09 * k - 0.04 * k * k), r=0.105 - 0.012 * k, sub=1)
    c, r = (0, -0.02, 1.56), 0.36
    face(man, c, r, brow=-26, brow_mat="grey_dark", mouth="frown")
    for sx in (-1, 1):  # bald on top, tufts over the ears
        man.ball("hair_grey", (sx * 0.31, 0.10, 1.60), scale=(0.13, 0.24, 0.17))
    man.ball("hair_grey", (0, 0.27, 1.56), scale=(0.28, 0.14, 0.17))
    man.build(root)


# --------------------------------------------------------------------------
# 3. Grumpy swan
# --------------------------------------------------------------------------

def grumpy_swan(root):
    base = Part("base")
    cobble_base(base, 0.86)
    base.build(root)

    body = Part("body")
    web = [(-0.10, 0.10), (0.10, 0.10), (0.21, -0.30), (0.07, -0.24), (0, -0.33), (-0.07, -0.24), (-0.21, -0.30)]
    for sx in (-1, 1):
        body.rod("ink", (sx * 0.21, 0.12, 0.66), (sx * 0.23, 0.06, 0.12), 0.06, segs=6)
        body.prism("ink", web, 0.05, loc=(sx * 0.23, 0.0, 0.105), rot=(0, 0, sx * -12))
    body.ball("goose_white", (0, 0.14, 1.00), scale=(0.52, 0.78, 0.47), sub=3)
    body.ball("goose_white", (0, -0.36, 1.08), scale=(0.37, 0.34, 0.38))
    body.rod("goose_white", (0, 0.70, 1.10), (0, 1.14, 1.46), 0.27, 0.03, segs=6, flat=0.6)  # tail up
    body.build(root)

    # wings half raised like sails: outline is (toward the tail, up), leaned outwards; flap about the root
    wing_pts = [(-0.30, -0.02), (-0.14, 0.42), (0.18, 0.68), (0.60, 0.76), (1.02, 0.66), (0.86, 0.52), (1.06, 0.42),
                (0.86, 0.30), (1.00, 0.14), (0.78, 0.08), (0.86, -0.12), (0.60, -0.12), (0.30, -0.24), (-0.10, -0.20)]
    shade_pts = [(-0.14, 0.02), (-0.02, 0.36), (0.24, 0.54), (0.58, 0.58), (0.74, 0.44), (0.56, 0.18), (0.20, 0.0)]
    for sx, name in ((1, "wing_l"), (-1, "wing_r")):
        pivot = (sx * 0.40, -0.16, 1.14)
        wing = Part(name, origin=pivot).at(pivot, rot=(90 + sx * 24, 0, 90 - sx * 14))
        wing.prism("goose_white", wing_pts, 0.09)
        wing.prism("goose_shade", shade_pts, 0.05, loc=(0, 0, sx * 0.055))
        wing.build(root)

    head = Part("neck_head", origin=(0, -0.42, 1.12))
    head.tube("goose_white", [(0, -0.40, 1.10), (0, -0.88, 1.40), (0, -0.54, 1.82), (0, -0.32, 2.14),
                              (0, -0.52, 2.42), (0, -0.80, 2.40)], [0.17, 0.125, 0.10, 0.095, 0.10, 0.12], segs=8,
              smooth=3)
    c = (0, -0.86, 2.36)
    head.ball("goose_white", c, r=0.225, scale=(1, 1.15, 0.95), sub=3)
    head.rod("beak_orange", (0, -1.02, 2.36), (0, -1.46, 2.33), 0.125, 0.045, segs=6, flat=0.5)  # hissing
    head.rod("beak_orange", (0, -1.02, 2.29), (0, -1.34, 2.12), 0.105, 0.035, segs=6, flat=0.4)
    head.ball("tongue", (0, -1.16, 2.265), scale=(0.05, 0.12, 0.03), rot=(14, 0, 0), sub=1)
    head.ball("black", (0, -1.07, 2.455), r=0.085, sub=1)  # the knob
    head.ball("black", (0, -1.46, 2.33), r=0.05, sub=1)
    for sx in (-1, 1):
        head.ball("black", (sx * 0.165, -1.0, 2.43), r=0.052, sub=1)
        head.box("black", (sx * 0.15, -1.03, 2.52), (0.19, 0.06, 0.055), rot=(0, sx * -30, 0))  # angry brow
    head.build(root)


# --------------------------------------------------------------------------
# 4. Brown cafe terrace
# --------------------------------------------------------------------------

def chair(p, x, y, yaw):
    p.at((x, y, 0.08), rot=(0, 0, yaw))  # seat faces local -Y
    for sx in (-1, 1):
        p.rod("wood_dark", (sx * 0.15, -0.15, 0), (sx * 0.15, -0.15, 0.40), 0.028, segs=4)
        p.rod("wood_dark", (sx * 0.15, 0.15, 0), (sx * 0.15, 0.17, 0.86), 0.028, segs=4)
    p.box("straw", (0, 0, 0.42), (0.38, 0.38, 0.06))
    p.box("straw", (0, 0.165, 0.74), (0.38, 0.05, 0.24))
    p.at()


def brown_cafe_terrace(root):
    base = Part("base")
    cobble_base(base, 1.06)
    base.box("cafe_brown", (0, 0.66, 1.03), (1.72, 0.18, 1.90))  # a slice of the facade
    base.box("cream", (0, 0.66, 2.01), (1.84, 0.26, 0.09))
    base.box("wood_dark", (0, 0.555, 0.34), (1.60, 0.03, 0.44))
    base.box("cream", (0, 0.562, 1.08), (1.26, 0.03, 0.78))  # window, lit from inside
    base.box("window_glow", (0, 0.552, 1.08), (1.14, 0.03, 0.66))
    base.box("cream", (0, 0.542, 1.08), (0.05, 0.03, 0.66))
    base.box("cream", (0, 0.542, 1.22), (1.14, 0.03, 0.05))
    # table for two, beers poured
    ty = -0.34
    base.rod("grey_dark", (0, ty, 0.08), (0, ty, 0.12), 0.20, 0.17, segs=10)
    base.rod("grey_dark", (0, ty, 0.10), (0, ty, 0.74), 0.045, segs=6)
    base.rod("wood_dark", (0, ty, 0.74), (0, ty, 0.80), 0.36, segs=12)
    for x, y in ((-0.14, ty - 0.03), (0.14, ty + 0.05)):
        base.rod("beer", (x, y, 0.80), (x, y, 1.02), 0.075, 0.095, segs=7)
        base.rod("white", (x, y, 1.02), (x, y, 1.08), 0.10, 0.085, segs=7)
        base.ball("white", (x, y, 1.085), scale=(0.07, 0.07, 0.035), sub=1)
    chair(base, -0.66, ty + 0.04, 72)
    chair(base, 0.66, ty + 0.04, -72)
    base.build(root)

    awn = Part("awning", origin=(0, 0.56, 1.80))
    awn.at((0, 0.56, 1.80), rot=(22, 0, 0))
    stripes(awn, ("awning_green", "cream"), 6, 0.29, 0.74, valance=0.17)
    for sx in (-1, 1):
        awn.rod("grey_dark", (sx * 0.84, -0.02, -0.02), (sx * 0.84, -0.74, -0.02), 0.022, segs=4)
    for k in range(5):  # fairy lights along the edge
        awn.ball("lamp_warm", (-0.60 + 0.30 * k, -0.775, -0.22), r=0.05, sub=1)
    awn.at()
    lx, ly = 0.0, -0.10
    awn.rod("black", (lx, ly, 1.52), (lx, ly, 1.36), 0.014, segs=4)  # the warm lamp over the table
    awn.rod("brass_dark", (lx, ly, 1.38), (lx, ly, 1.30), 0.04, 0.15, segs=8)
    awn.ball("lamp_warm", (lx, ly, 1.25), r=0.115)
    awn.build(root)


# --------------------------------------------------------------------------
# 5. Flower stall
# --------------------------------------------------------------------------

def bucket(p, x, y, z, colour, r=0.13, h=0.22, n=5, turn=0.0):
    p.rod("zinc", (x, y, z), (x, y, z + h), r * 0.78, r, segs=8)
    p.ball("hose_green", (x, y, z + h + 0.02), scale=(r * 0.95, r * 0.95, 0.08), sub=1)
    for k in range(n):
        a, rr = turn + 2 * math.pi * k / (n - 1), (0.0 if k == n - 1 else r * 0.62)
        up = 0.15 + 0.05 * ((k * 2 + int(turn * 3)) % 3) + (0.06 if k == n - 1 else 0)
        dx, dy = rr * math.cos(a), rr * math.sin(a)
        p.rod("hose_green", (x + dx, y + dy, z + h), (x + dx * 1.3, y + dy * 1.3, z + h + up), 0.018, segs=3)
        p.rod(colour, (x + dx * 1.3, y + dy * 1.3, z + h + up - 0.02), (x + dx * 1.45, y + dy * 1.45, z + h + up + 0.13),
              0.038, 0.07, segs=5)


def flower_stall(root):
    base = Part("base")
    cobble_base(base, 1.08)
    base.box("barrel_wood", (0, 0.42, 0.44), (1.40, 0.50, 0.72))  # stepped display
    base.box("barrel_wood", (0, -0.03, 0.26), (1.40, 0.42, 0.36))
    base.box("wood_dark", (0, 0.42, 0.81), (1.46, 0.54, 0.035))
    base.box("wood_dark", (0, -0.04, 0.445), (1.46, 0.44, 0.035))
    for sx in (-1, 1):
        base.rod("white", (sx * 0.76, -0.20, 0.08), (sx * 0.76, -0.20, 1.72), 0.035, segs=5)
        base.rod("white", (sx * 0.76, 0.72, 0.08), (sx * 0.76, 0.72, 1.72), 0.035, segs=5)
    rows = ((0.08, -0.50, 0.16, (-0.48, 0.0, 0.48), ("awning_red", "party_yellow", "sash_pink")),
            (0.46, -0.04, 0.125, (-0.51, -0.17, 0.17, 0.51), ("dutch_orange", "bag_purple", "white", "awning_red")),
            (0.83, 0.42, 0.125, (-0.51, -0.17, 0.17, 0.51), ("party_yellow", "sash_pink", "dutch_orange", "bag_purple")))
    for z, y, r, xs, cols in rows:
        for k, (x, col) in enumerate(zip(xs, cols)):
            bucket(base, x, y, z, col, r=r, h=0.24 if r > 0.14 else 0.20, turn=0.7 * k + z)
    base.build(root)

    roof = Part("awning", origin=(0, 0.26, 1.72))
    ridge, slope, ang = (0, 0.26, 2.00), 0.62, 25
    roof.at(ridge, rot=(ang, 0, 0))
    stripes(roof, ("sash_pink", "white"), 6, 0.29, slope, valance=0.17)
    roof.at(ridge, rot=(0, 0, 180))
    roof.frame = roof.frame @ bm._xf(rot=(ang, 0, 0))
    stripes(roof, ("white", "sash_pink"), 6, 0.29, slope, valance=0.0)
    roof.at()
    roof.rod("white", (-0.90, ridge[1], ridge[2] + 0.02), (0.90, ridge[1], ridge[2] + 0.02), 0.05, segs=6)
    for sx in (-1, 1):  # gable ends
        roof.prism("white", [(-0.56, 0), (0.56, 0), (0, 0.26)], 0.03, loc=(sx * 0.87, ridge[1], 1.735),
                   rot=(90, 0, 90))
        roof.ball("party_yellow", (sx * 0.92, ridge[1], ridge[2] + 0.02), r=0.075, sub=1)
    roof.build(root)


# --------------------------------------------------------------------------
# 6. Enforcement officer
# --------------------------------------------------------------------------

def enforcement_officer(root):
    base = Part("base")
    cobble_base(base, 0.66)
    base.build(root)
    up = 0.08

    body = Part("body")
    body.at((0, 0, up))
    for sx in (-1, 1):
        body.ball("black", (sx * 0.17, -0.08, 0.07), scale=(0.13, 0.25, 0.08))
        body.rod("uniform_navy", (sx * 0.17, 0, 0.08), (sx * 0.15, 0, 0.80), 0.115, 0.17, segs=8)
    body.rod("uniform_navy", (0, 0, 0.70), (0, 0, 0.84), 0.40, 0.41, segs=10, flat=0.8)
    body.rod("hivis", (0, 0, 0.80), (0, 0, 1.24), 0.425, 0.325, segs=10, flat=0.8)  # hi-vis vest
    body.rod("hivis", (0, 0, 1.24), (0, 0, 1.31), 0.325, 0.17, segs=10, flat=0.8)
    for z in (0.90, 1.06):
        r = 0.425 - (z - 0.80) / 0.44 * 0.10
        body.rod("reflect", (0, 0, z), (0, 0, z + 0.07), r + 0.012, r - 0.004, segs=10, flat=0.8)
    body.box("uniform_navy", (0, -0.262, 1.16), (0.05, 0.03, 0.26))  # zip
    body.box("black", (0.17, -0.285, 1.19), (0.11, 0.05, 0.15))  # radio
    body.rod("black", (0, 0, 0.74), (0, 0, 0.81), 0.425, 0.425, segs=10, flat=0.8)  # belt
    body.box("gold", (0, -0.345, 0.775), (0.10, 0.03, 0.07))
    body.build(root)

    head = Part("head", origin=(0, 0, 1.28 + up))
    head.at((0, 0, up))
    c, r = (0, -0.02, 1.56), 0.36
    face(head, c, r, brow=-24, brow_mat="hair_black", mouth="frown")
    head.ball("hair_black", (0, 0.07, 1.58), scale=(0.365, 0.33, 0.30))
    head.at((0, -0.02, 1.56 + up), rot=(2, 0, 0))  # peaked cap
    head.rod("reflect", (0, 0, 0.215), (0, 0, 0.30), 0.325, 0.345, segs=12)
    head.rod("uniform_navy", (0, 0, 0.30), (0, 0, 0.45), 0.35, 0.45, segs=12)
    head.rod("uniform_navy", (0, 0, 0.45), (0, 0, 0.50), 0.45, 0.40, segs=12)
    head.box("black", (0, -0.385, 0.245), (0.48, 0.22, 0.04), rot=(6, 0, 0))
    head.ball("gold", (0, -0.375, 0.385), r=0.06, sub=1)
    head.build(root)

    arm_l = Part("arm_point", origin=(0.30, 0, 1.18 + up))  # the stern finger
    arm_l.at((0, 0, up))
    arm_l.tube("uniform_navy", [(0.30, 0, 1.18), (0.50, -0.24, 1.25), (0.64, -0.60, 1.38)], 0.10, segs=6, smooth=2)
    arm_l.ball("skin", (0.66, -0.67, 1.40), r=0.12)
    arm_l.rod("skin", (0.67, -0.72, 1.42), (0.74, -1.02, 1.50), 0.055, 0.048, segs=6)
    arm_l.build(root)

    arm_r = Part("arm_pad", origin=(-0.30, 0, 1.18 + up))
    arm_r.at((0, 0, up))
    arm_r.tube("uniform_navy", [(-0.30, 0, 1.18), (-0.52, -0.10, 0.98), (-0.44, -0.36, 0.98)], 0.10, segs=6, smooth=2)
    arm_r.ball("skin", (-0.43, -0.40, 0.99), r=0.11)
    arm_r.at((-0.40, -0.50, 1.10 + up), rot=(-24, 0, -14))  # ticket pad, top sheet already curling off
    arm_r.box("black", (0, 0.02, 0), (0.34, 0.04, 0.44))
    arm_r.box("white", (0, -0.01, -0.01), (0.29, 0.03, 0.38))
    arm_r.box("party_yellow", (0, -0.03, 0.10), (0.29, 0.012, 0.13))
    for k in range(3):
        arm_r.box("ink", (-0.02 if k % 2 else 0, -0.03, -0.02 - 0.065 * k), (0.17 if k % 2 else 0.21, 0.012, 0.026))
    arm_r.box("white", (0.03, -0.07, 0.21), (0.29, 0.02, 0.14), rot=(-50, 0, 0))
    arm_r.build(root)


# --------------------------------------------------------------------------
# 7. Stern notice
# --------------------------------------------------------------------------

BOTTLE = [(-0.10, -0.23), (0.10, -0.23), (0.10, 0.0), (0.04, 0.09), (0.04, 0.23), (-0.04, 0.23), (-0.04, 0.09),
          (-0.10, 0.0)]
MEGAPHONE = [(-0.23, -0.045), (-0.15, -0.05), (0.10, -0.18), (0.10, -0.21), (0.16, -0.21), (0.16, 0.21), (0.10, 0.21),
             (0.10, 0.18), (-0.15, 0.05), (-0.23, 0.045)]


def roundel(p, x, z, y, shape, sign=1):
    """Prohibition sign on the board face at depth y; sign=-1 puts it on the back."""
    s = sign
    p.rod("sign_red", (x, y, z), (x, y - s * 0.03, z), 0.385, segs=14)
    p.rod("white", (x, y - s * 0.03, z), (x, y - s * 0.042, z), 0.295, segs=14)
    if shape is MEGAPHONE:  # held up at an angle, pistol grip underneath
        ca, sa = math.cos(math.radians(20)), math.sin(math.radians(20))
        shape = [(px * ca - pz * sa, px * sa + pz * ca) for px, pz in shape]
        p.box("black", (x - s * 0.03, y - s * 0.05, z - 0.15), (0.065, 0.02, 0.16), rot=(0, s * -20, 0))
    p.prism("black", [(s * px, pz) for px, pz in shape], 0.02, loc=(x, y - s * 0.05, z), rot=(90, 0, 0))
    p.box("sign_red", (x, y - s * 0.066, z), (0.68, 0.022, 0.07), rot=(0, s * 45, 0))


def stern_notice(root):
    base = Part("base")
    cobble_base(base, 0.72)
    base.rod("cobble", (0, 0, 0.08), (0, 0, 0.20), 0.20, 0.14, segs=8)
    base.rod("sprinkler_grey", (0, 0, 0.14), (0, 0, 1.10), 0.075, segs=8)
    base.build(root)

    board = Part("board", origin=(0, 0, 1.00))  # wobble this when it tells someone off
    zc, zr = 1.56, 1.42
    board.box("delft_blue", (0, 0, zc), (1.84, 0.11, 1.24))
    for s in (1, -1):
        board.box("white", (0, -s * 0.056, zc), (1.68, 0.02, 1.08))
        roundel(board, -s * 0.42, zr, -s * 0.066, BOTTLE, s)
        roundel(board, s * 0.42, zr, -s * 0.066, MEGAPHONE, s)
        for sx in (-1, 1):  # the notice scowls
            board.box("delft_blue", (sx * 0.42, -s * 0.075, zr + 0.50), (0.62, 0.03, 0.10), rot=(0, s * sx * -15, 0))
    for sx in (-1, 1):
        for sz in (-1, 1):
            board.ball("steel", (sx * 0.83, -0.06, zc + sz * 0.53), r=0.035, sub=1)
    board.rod("sprinkler_grey", (0, 0, zc + 0.62), (0, 0, zc + 0.70), 0.085, 0.05, segs=8)
    board.build(root)


# --------------------------------------------------------------------------
# 8. Canal crane
# --------------------------------------------------------------------------

def rusty_bike(p, M, wheel="rust_dark"):
    """Fished-up bike standing in the local XZ plane, centred between its wheels."""
    p.frame = M
    ring_xz(p, wheel, (0.31, 0, -0.12), 0.21, 0.035, n=10)
    p.frame = M @ X((-0.31, 0, -0.12), rot=(0, 0, 24))  # buckled front wheel
    ring_xz(p, wheel, (0, 0, 0), 0.21, 0.035, n=10)
    p.frame = M
    for a, b in (((0.02, 0, -0.12), (0.10, 0, 0.20)), ((0.09, 0, 0.16), (-0.24, 0, 0.17)),
                 ((-0.25, 0, 0.10), (0.02, 0, -0.12)), ((0.02, 0, -0.12), (0.31, 0, -0.12)),
                 ((0.09, 0, 0.15), (0.31, 0, -0.12)), ((-0.23, 0, 0.26), (-0.31, 0, -0.12))):
        p.rod("rust", a, b, 0.035, segs=4)
    p.rod("rust", (-0.23, -0.16, 0.27), (-0.23, 0.16, 0.27), 0.03, segs=4)
    p.ball("rust_dark", (0.11, 0, 0.23), scale=(0.11, 0.07, 0.04), sub=1)


def canal_crane(root):
    base = Part("base")
    water_base(base, 1.26)
    for x, y, w, rot in ((-0.92, -0.50, 0.18, 30), (0.94, 0.30, 0.18, -30), (-0.90, 0.70, 0.15, -25),
                         (0.36, -1.08, 0.16, 10), (-0.30, -1.02, 0.12, -10)):
        ripple(base, x, y, w, rot)
    hull = [(-0.62, 0.90), (-0.52, 1.00), (0.52, 1.00), (0.62, 0.90), (0.62, -0.70), (0.52, -0.80), (-0.52, -0.80),
            (-0.62, -0.70)]
    base.prism("hull_black", hull, 0.34, loc=(0, 0.0, 0.21))
    base.prism("dutch_orange", [(x * 1.04, y * 1.03) for x, y in hull], 0.07, loc=(0, 0, 0.38))
    base.prism("grey_dark", [(x * 0.93, y * 0.95) for x, y in hull], 0.04, loc=(0, 0, 0.415))
    for sx in (-1, 1):  # tyre fenders
        for y in (-0.36, 0.52):
            base.rod("black", (sx * 0.62, y, 0.26), (sx * 0.71, y, 0.26), 0.13, segs=8)
    base.rod("grey_dark", (0, 0.36, 0.43), (0, 0.36, 0.53), 0.40, 0.36, segs=10)  # slew ring
    # the morning's catch, stacked on the foredeck
    base.at((0.30, -0.44, 0.47), rot=(0, 0, 25))
    ring_xz(base, "rust_dark", (0, 0, 0), 0.19, 0.04, n=8)
    base.at((0.28, -0.40, 0.51), rot=(90, 0, 60))
    ring_xz(base, "rust", (0, 0, 0), 0.19, 0.04, n=8)
    base.at()
    base.rod("rust", (0.06, -0.52, 0.47), (0.46, -0.24, 0.60), 0.03, segs=4)
    base.build(root)

    pivot = (0, 0.36, 0.53)
    crane = Part("crane", origin=pivot)  # yaw to swing the boom
    crane.box("crane_yellow", (0, 0.46, 0.86), (0.66, 0.74, 0.62))  # cab
    crane.box("grey_dark", (0, 0.46, 1.19), (0.72, 0.80, 0.06))
    crane.box("grey_dark", (0, 0.90, 0.78), (0.58, 0.16, 0.40))  # counterweight
    crane.box("water", (-0.14, 0.085, 0.92), (0.30, 0.02, 0.36))  # windscreen
    for sx in (-1, 1):
        crane.box("water", (sx * 0.335, 0.34, 0.92), (0.02, 0.36, 0.34))
    crane.rod("grey_dark", (0.24, 0.72, 1.20), (0.24, 0.72, 1.46), 0.045, segs=6)  # exhaust
    crane.ball("led_red", (-0.22, 0.20, 1.26), r=0.06, sub=1)  # beacon
    A, B, C = (0.12, 0.16, 1.02), (0.12, -0.22, 2.06), (0.12, -0.84, 1.92)
    beam(crane, "crane_yellow", (A[0], A[1] + 0.06, A[2] - 0.12), B, 0.17, 0.17)
    beam(crane, "crane_yellow", B, C, 0.13, 0.13)
    crane.rod("grey_dark", (0.02, B[1], B[2]), (0.22, B[1], B[2]), 0.115, segs=8)
    crane.rod("steel", (0.12, 0.02, 1.02), (0.12, -0.12, 1.66), 0.04, segs=5)  # ram
    crane.rod("grey_dark", (0.03, C[1], C[2]), (0.21, C[1], C[2]), 0.085, segs=8)
    hub = Vector((0.12, -0.84, 1.56))
    crane.rod("black", C, hub, 0.018, segs=4)
    crane.rod("grey_dark", hub + Vector((0, 0, 0.06)), hub - Vector((0, 0, 0.08)), 0.07, 0.13, segs=8)
    for a in (40, 140, 220, 320):  # the claw
        cx, cy = math.cos(math.radians(a)), math.sin(math.radians(a))
        crane.tube("grey_dark", [hub + Vector((0.08 * cx, 0.08 * cy, -0.04)), hub + Vector((0.27 * cx, 0.27 * cy, -0.12)),
                                 hub + Vector((0.30 * cx, 0.30 * cy, -0.34)), hub + Vector((0.12 * cx, 0.12 * cy, -0.50))],
                   [0.05, 0.045, 0.04, 0.02], segs=4, smooth=2)
    M = X(hub + Vector((0, 0.02, -0.50)), rot=(0, -10, 90), s=1.2)  # local x runs back along the boom
    rusty_bike(crane, M)
    for x, z, length in ((0.42, -0.30, 0.30), (0.20, -0.12, 0.22), (-0.14, -0.06, 0.34), (-0.40, -0.28, 0.26)):
        crane.tube("weed", [(x, 0.02, z + 0.04), (x + 0.03, -0.03, z - length * 0.5), (x - 0.02, 0.02, z - length)],
                   [0.035, 0.03, 0.012], segs=4, smooth=2)  # canal weed, still dripping
    for x, z in ((0.40, -0.72), (-0.12, -0.56), (-0.40, -0.68)):
        crane.tube("water", [(x, 0, z + 0.07), (x, 0, z)], [0.008, 0.04], segs=5, smooth=0)
        crane.ball("water", (x, 0, z - 0.01), r=0.04, sub=1)
    crane.build(root)


# --------------------------------------------------------------------------
# 9. Cargo bike parent
# --------------------------------------------------------------------------

def child(p, M, coat, look):
    p.frame = M
    p.rod(coat, (0, 0, 0.40), (0, 0, 0.95), 0.36, 0.29, segs=8, flat=0.85)
    p.rod(coat, (0, 0, 0.95), (0, 0, 1.02), 0.29, 0.15, segs=8, flat=0.85)
    c, r = (0, -0.02, 1.28), 0.36
    if look == "cheer":  # both arms up
        face(p, c, r, mouth="open", sub=2)
        p.ball("hair_ginger", (0, 0.05, 1.37), scale=(0.37, 0.36, 0.30))
        for sx in (-1, 1):
            p.tube(coat, [(sx * 0.27, 0, 0.90), (sx * 0.50, -0.04, 1.06), (sx * 0.58, -0.08, 1.40)], 0.09, segs=5,
                   smooth=2)
            p.ball("skin", (sx * 0.59, -0.09, 1.46), r=0.10, sub=1)
            p.ball("hair_ginger", (sx * 0.34, 0.10, 1.34), r=0.12, sub=1)  # bunches
    else:  # hood up, holding a toy windmill out over the side
        face(p, c, r, skin="skin_brown", shade="skin_brown_shade", mouth="smile", sub=2, ears=False)
        p.ball(coat, (0, 0.09, 1.31), scale=(0.41, 0.39, 0.41))
        p.tube(coat, [(-0.27, 0, 0.90), (-0.44, -0.22, 0.98), (-0.48, -0.38, 1.16)], 0.09, segs=5, smooth=2)
        p.ball("skin_brown", (-0.48, -0.40, 1.21), r=0.10, sub=1)
        p.rod("white", (-0.48, -0.40, 1.10), (-0.50, -0.54, 2.14), 0.028, segs=4)
        hub = (-0.54, -0.54, 2.14)
        for k, mat in enumerate(("awning_red", "party_yellow", "lanyard_blue", "umbrella_green")):
            ca, sa = math.cos(math.radians(90 * k + 15)), math.sin(math.radians(90 * k + 15))
            blade = [(0, 0), (0.44, 0.06), (0.24, 0.30)]
            p.prism(mat, [(x * ca - y * sa, x * sa + y * ca) for x, y in blade], 0.03, loc=hub, rot=(0, 90, 0))
        p.ball("white", (hub[0] - 0.03, hub[1], hub[2]), r=0.055, sub=1)


def cargo_bike_parent(root):
    base = Part("base")
    cobble_base(base, 1.16)
    base.build(root)
    up = 0.08

    bike = Part("bike")
    bike.at((0, 0, up))
    fr = "bike_black"
    ring_yz(bike, "black", (0, 0.80, 0.37), 0.33, 0.055, n=10, segs=5)  # rear wheel
    for k in range(3):
        a = math.pi * k / 3 + 0.3
        dy, dz = 0.33 * math.cos(a), 0.33 * math.sin(a)
        bike.rod("sprinkler_grey", (0, 0.80 - dy, 0.37 - dz), (0, 0.80 + dy, 0.37 + dz), 0.012, segs=3)
    guard = [(0, 0.80 + 0.41 * math.sin(math.radians(d)), 0.37 - 0.41 * math.cos(math.radians(d)))
             for d in (95, 130, 165, 200)]
    bike.tube(fr, guard, 0.055, segs=5, smooth=2, flat=0.35)
    for sx in (-1, 1):  # two front wheels flank the box
        cart_wheel(bike, sx * 0.50, sx * 0.61, -0.52, 0.28, 0.28, hub="steel")
        bike.rod(fr, (sx * 0.05, 0.30, 0.37), (sx * 0.05, 0.80, 0.37), 0.028, segs=5)
        bike.rod(fr, (sx * 0.05, 0.42, 1.00), (sx * 0.05, 0.80, 0.37), 0.026, segs=5)
        bike.rod("steel", (0, 0.30, 0.37), (sx * 0.14, 0.30 - sx * 0.09, 0.37 + sx * 0.11), 0.022, segs=4)  # cranks
        bike.box("grey_dark", (sx * 0.18, 0.30 - sx * 0.09, 0.37 + sx * 0.11), (0.12, 0.09, 0.035))
        bike.rod(fr, (sx * 0.34, -0.05, 0.80), (sx * 0.34, 0.03, 1.24), 0.03, segs=5)  # push-bar posts
        bike.rod("brown", (sx * 0.24, 0.03, 1.24), (sx * 0.44, 0.03, 1.24), 0.045, segs=6)
    bike.rod(fr, (-0.50, -0.52, 0.28), (0.50, -0.52, 0.28), 0.035, segs=5)  # axle
    bike.rod(fr, (0, -0.10, 0.34), (0, 0.30, 0.37), 0.05, segs=6)
    bike.rod(fr, (0, 0.30, 0.37), (0, 0.44, 1.04), 0.04, segs=6)  # seat tube
    bike.box(fr, (-0.09, 0.54, 0.38), (0.04, 0.56, 0.15))  # chain case
    bike.ball("brown", (0, 0.46, 1.08), scale=(0.15, 0.22, 0.07))
    bike.rod(fr, (-0.34, 0.03, 1.24), (0.34, 0.03, 1.24), 0.028, segs=5)
    # the box
    wood, trim = "barrel_wood", "delft_blue"
    bike.box("wood_dark", (0, -0.52, 0.33), (0.86, 0.94, 0.05))
    bike.box(wood, (0, -0.98, 0.60), (0.90, 0.05, 0.54), rot=(-9, 0, 0))
    bike.box(wood, (0, -0.07, 0.60), (0.90, 0.05, 0.54))
    for sx in (-1, 1):
        bike.box(wood, (sx * 0.43, -0.52, 0.60), (0.05, 0.94, 0.54))
        bike.box(trim, (sx * 0.43, -0.52, 0.885), (0.075, 1.00, 0.05))
    bike.box(trim, (0, -1.02, 0.885), (0.92, 0.075, 0.05))
    bike.box(trim, (0, -0.07, 0.885), (0.92, 0.075, 0.05))
    bike.ball("party_yellow", (0, -1.03, 0.66), r=0.07, sub=1)  # headlight
    bike.build(root)

    kids = Part("kids", origin=(0, -0.52, 0.36 + up))
    child(kids, X((-0.12, -0.80, 0.38 + up), s=0.60), "party_yellow", "windmill")
    child(kids, X((0.10, -0.31, 0.54 + up), s=0.62), "awning_red", "cheer")
    kids.build(root)

    rider = Part("parent", origin=(0, 0.44, 1.08 + up))
    rider.at((0, 0, up))
    coat, trousers = "shirt_teal", "trouser_navy"
    rider.tube(trousers, [(0.15, 0.44, 1.08), (0.20, 0.10, 0.96), (0.18, 0.20, 0.56)], 0.11, segs=6, smooth=2)
    rider.ball("brown", (0.18, 0.16, 0.50), scale=(0.10, 0.20, 0.08), sub=1)
    rider.tube(trousers, [(-0.15, 0.44, 1.08), (-0.20, 0.22, 0.76), (-0.18, 0.40, 0.32)], 0.11, segs=6, smooth=2)
    rider.ball("brown", (-0.18, 0.36, 0.27), scale=(0.10, 0.20, 0.08), sub=1)
    rider.rod(coat, (0, 0.46, 1.04), (0, 0.32, 1.62), 0.40, 0.31, segs=10, flat=0.8)
    rider.rod(coat, (0, 0.32, 1.62), (0, 0.30, 1.69), 0.31, 0.16, segs=10, flat=0.8)
    for sx in (-1, 1):
        rider.tube(coat, [(sx * 0.30, 0.30, 1.58), (sx * 0.42, 0.12, 1.40), (sx * 0.35, 0.04, 1.28)], 0.095, segs=6,
                   smooth=2)
        rider.ball("skin", (sx * 0.35, 0.03, 1.26), r=0.105, sub=1)
    rider.rod("cream", (0, 0.30, 1.66), (0, 0.29, 1.76), 0.24, 0.22, segs=8, flat=0.85)  # scarf
    rider.tube("cream", [(0.10, 0.40, 1.72), (0.16, 0.66, 1.74), (0.12, 0.92, 1.84), (0.18, 1.12, 1.76)],
               [0.10, 0.09, 0.08, 0.06], segs=5, smooth=2, flat=0.45)
    c, r = (0, 0.26, 1.98), 0.36
    face(rider, c, r, mouth="smile")
    rider.ball("hair_brown", (0, 0.33, 2.07), scale=(0.37, 0.35, 0.31))
    rider.ball("hair_brown", (0, 0.66, 2.16), r=0.15)  # bun
    rider.build(root)


# name: (builder, uniform scale, display name, role, role colour, sheet pose: hover height and yaw in degrees)
TOWER = tp.TOWER
MODELS = {
    "bike_lane_stream": (bike_lane_stream, 0.98, "BIKE LANE STREAM", "TOWER", TOWER, 0.0, 52),
    "houseboat_grump": (houseboat_grump, 1.02, "HOUSEBOAT GRUMP", "TOWER", TOWER, 0.0, 30),
    "grumpy_swan": (grumpy_swan, 0.78, "GRUMPY SWAN", "TOWER", TOWER, 0.0, 30),
    "brown_cafe_terrace": (brown_cafe_terrace, 0.94, "BROWN CAFE TERRACE", "TOWER", TOWER, 0.0, 0),
    "flower_stall": (flower_stall, 0.92, "FLOWER STALL", "TOWER", TOWER, 0.0, 0),
    "enforcement_officer": (enforcement_officer, 0.94, "ENFORCEMENT OFFICER", "TOWER", TOWER, 0.0, 0),
    "stern_notice": (stern_notice, 0.88, "STERN NOTICE", "TOWER", TOWER, 0.0, 0),
    "canal_crane": (canal_crane, 0.92, "CANAL CRANE", "TOWER", TOWER, 0.0, 38),
    "cargo_bike_parent": (cargo_bike_parent, 0.82, "CARGO BIKE PARENT", "TOWER", TOWER, 0.0, 42),
}


# --------------------------------------------------------------------------
# Build / export / check (same exporter settings and checks as packs/tourist.py)
# --------------------------------------------------------------------------

def build_model(name):
    builder, Part.scale = MODELS[name][:2]
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    builder(root)
    return root


def export_model(name):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    root = build_model(name)
    lo, hi = tp.blender_bounds(root)
    tris = bm.triangle_count(root)
    path = os.path.join(MODEL_DIR, name + ".glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_yup=True, export_apply=True,
                              export_animations=False, export_cameras=False, export_lights=False,
                              export_extras=False)
    parts = ", ".join(o.name for o in root.children_recursive)
    print(f"{name:22s} {tris:5d} tris  {os.path.getsize(path) / 1024:6.1f} KB  "
          f"w {hi[0] - lo[0]:.2f}  d {hi[1] - lo[1]:.2f}  h {hi[2]:.2f}  [{parts}]")
    if tris > TRI_BUDGET:
        print(f"  WARNING: {name} is over the {TRI_BUDGET} triangle budget")
    return tris


def build(names=None):
    os.makedirs(MODEL_DIR, exist_ok=True)
    for name in names or MODELS:
        if name not in MODELS:
            sys.exit(f"unknown model '{name}'; choose from: {', '.join(MODELS)}")
        export_model(name)
    print("wrote", MODEL_DIR)


def check():
    """Rebuild each model in Blender and compare with what the .glb actually contains."""
    ok = True
    for name in MODELS:
        path = os.path.join(MODEL_DIR, name + ".glb")
        if not os.path.exists(path):
            print(f"{name:22s} MISSING")
            ok = False
            continue
        bpy.ops.wm.read_factory_settings(use_empty=True)
        blo, bhi = tp.blender_bounds(build_model(name))
        lo, hi, tris, clean, flat, root_at_origin = tp.glb_stats(path)
        # Blender (x, y, z) -> glTF (x, z, -y): Blender's -Y front must come out as glTF +Z
        want_lo, want_hi = (blo[0], blo[2], -bhi[1]), (bhi[0], bhi[2], -blo[1])
        axes = all(abs(lo[i] - want_lo[i]) < 2e-3 and abs(hi[i] - want_hi[i]) < 2e-3 for i in range(3))
        grounded = abs(lo[1]) < 0.03
        centred = abs(lo[0] + hi[0]) < 0.5 and abs(lo[2] + hi[2]) < 0.9
        good = axes and grounded and centred and clean and flat and root_at_origin and tris <= TRI_BUDGET
        ok = ok and good
        print(f"{name:22s} {tris:5d} tris  height(+Y) {hi[1]:.2f}  width(X) {hi[0] - lo[0]:.2f}  "
              f"z {lo[2]:+.2f}..{hi[2]:+.2f}  minY {lo[1]:+.3f}  axes={'ok' if axes else 'BAD'} "
              f"no-rot/scale={'ok' if clean else 'BAD'} flat-materials={'ok' if flat else 'BAD'} "
              f"{'OK' if good else 'FAIL'}")
    print("check:", "all conventions hold" if ok else "FAILED")
    return ok


# --------------------------------------------------------------------------
# Contact sheet (3x3) and sprites: the layout of packs/tourist.py on render_sheet's rig
# --------------------------------------------------------------------------

SHEET_SIZE, SPRITE_SIZE = (2400, 1600), 256
FRAME_W = tp.FRAME_W  # sheet width in Blender units, so type and models keep the pack's proportions
COLUMN_X, INK = tp.COLUMN_X, tp.INK
TITLE_SIZE, NAME_SIZE, ROLE_SIZE = tp.TITLE_SIZE, tp.NAME_SIZE, tp.ROLE_SIZE


def render(sheet_samples=28, sprite_samples=28, sheet_path=SHEET_PATH, sprite_dir=SPRITE_DIR, sprite_size=SPRITE_SIZE,
           sheet_size=SHEET_SIZE, sheet=True, sprites=True, only=None):
    start = time.time()
    os.makedirs(os.path.dirname(sheet_path), exist_ok=True)
    os.makedirs(sprite_dir, exist_ok=True)
    scene, cam, ground = rs.setup_scene()
    cam.data.ortho_scale = FRAME_W
    right, away = rs.ground_axes(cam)
    lift = 1 / math.sin(math.radians(rs.ELEVATION))  # ground distance per unit of screen height
    half_w, half_h = FRAME_W / 2, FRAME_W * sheet_size[1] / sheet_size[0] / 2

    # measure every silhouette at the origin, then lay rows out top-down in screen space
    items = []
    for name, (_, _, title, role, colour, hover, yaw) in MODELS.items():
        root, objs = tp.import_model(name)
        root.location = (0, 0, hover)
        root.rotation_mode = "XYZ"
        root.rotation_euler = (0, 0, math.radians(yaw))  # presentation only; the .glb itself faces +Z
        x0, x1, y0, y1 = rs.screen_bounds(cam, objs)
        items.append(dict(name=name, title=title, role=role, colour=colour, hover=hover, root=root, objs=objs,
                          cx=(x0 + x1) / 2, up=y1, down=max(-y0, 0.12)))
    rows = [items[i:i + 3] for i in range(0, len(items), 3)]
    title_band, name_gap, role_gap, foot = 1.20, 0.24, 0.17, 0.30
    caption = name_gap + NAME_SIZE * 0.72 + role_gap + ROLE_SIZE * 0.72
    used = title_band + foot + sum(max(m["up"] for m in row) + max(m["down"] for m in row) + caption for row in rows)
    spare = (2 * half_h - used) / len(rows)
    print(f"sheet layout: {used:.2f} of {2 * half_h:.2f} units used, {spare:.2f} spare per row")
    if spare < 0.1:
        print("WARNING: sheet rows are cramped")
    labels = [rs.add_label(cam, SHEET_TITLE, TITLE_SIZE, INK, away * (half_h - 0.92) * lift, 0.0)]
    y = half_h - title_band
    for row in rows:
        feet = y - spare * 0.65 - max(m["up"] for m in row)
        name_y = feet - max(m["down"] for m in row) - name_gap - NAME_SIZE * 0.72
        role_y = name_y - role_gap - ROLE_SIZE * 0.72
        y = role_y - spare * 0.35
        for m, col_x in zip(row, COLUMN_X):
            anchor = right * col_x + away * feet * lift
            m["root"].location = anchor - right * m["cx"] + Vector((0, 0, m["hover"]))
            labels.append(rs.add_label(cam, m["title"], NAME_SIZE, INK, anchor, feet - name_y))
            labels.append(rs.add_label(cam, m["role"], ROLE_SIZE, m["colour"], anchor, feet - role_y))
    x0, x1, y0, y1 = rs.screen_bounds(cam, [o for m in items for o in m["objs"]])
    print(f"sheet bounds x {x0:.2f}..{x1:.2f} (of +-{half_w:.2f}), y {y0:.2f}..{y1:.2f} (of +-{half_h:.2f})")
    if x0 < -half_w or x1 > half_w or y0 < -half_h or y1 > half_h:
        print("WARNING: sheet models overflow the frame")
    if sheet:
        rs.render(scene, sheet_path, sheet_size, sheet_samples, transparent=False)

    # sprites: one model at a time, transparent film, no ground or captions
    if sprites:
        for obj in [ground] + labels:
            obj.hide_render = True
        for m in items:
            if only and m["name"] not in only:
                continue
            for other in items:
                for o in other["objs"]:
                    o.hide_render = other is not m
            rs.frame(cam, m["objs"], margin=1.08)
            rs.render(scene, os.path.join(sprite_dir, m["name"] + ".png"), (sprite_size, sprite_size), sprite_samples,
                      transparent=True)
    print(f"render total {time.time() - start:.1f}s")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("command", nargs="?", default="all", choices=["all", "build", "check", "render"])
    ap.add_argument("names", nargs="*", help="models to build / sprites to render (default: all)")
    ap.add_argument("--samples", type=int, default=28, help="Cycles samples for the sheet")
    ap.add_argument("--sprite-samples", type=int, default=28)
    ap.add_argument("--sheet-only", action="store_true")
    ap.add_argument("--sprites-only", action="store_true")
    ap.add_argument("--preview", metavar="DIR", help="write a half-size sheet and 512px sprites to DIR instead of assets/")
    args = ap.parse_args()
    if args.command in ("all", "build"):
        build(args.names)
    if args.command in ("all", "check"):
        if not check() and args.command == "check":
            sys.exit(1)
    if args.command in ("all", "render"):
        kw = dict(sheet_samples=args.samples, sprite_samples=args.sprite_samples, sheet=not args.sprites_only,
                  sprites=not args.sheet_only, only=args.names if args.command == "render" else None)
        if args.preview:
            os.makedirs(args.preview, exist_ok=True)
            kw.update(sheet_path=os.path.join(args.preview, "sheet.png"), sprite_dir=args.preview, sprite_size=512,
                      sheet_size=(SHEET_SIZE[0] // 2, SHEET_SIZE[1] // 2))
        render(**kw)


if __name__ == "__main__":
    main()
