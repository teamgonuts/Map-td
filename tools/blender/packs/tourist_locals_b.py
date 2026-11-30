#!/usr/bin/env python3
"""Character pack "Tourist Season", locals batch 2: nine more very Dutch defenders.

    python tools/blender/packs/tourist_locals_b.py                 # build + check + render everything
    python tools/blender/packs/tourist_locals_b.py build [name..]  # -> assets/models/tourist/<name>.glb
    python tools/blender/packs/tourist_locals_b.py check           # verify the exported .glb conventions
    python tools/blender/packs/tourist_locals_b.py render          # -> assets/renders/sheet_tourist_locals_b.png
                                                                   #    assets/sprites/tourist/<name>.png

Same rig and conventions as packs/tourist.py (whose helpers this imports): Blender +Z up,
models face -Y, origin on the ground under the centre; exported +Y up, facing +Z.
"""
import argparse
import math
import os
import sys
import time

import bpy  # must come first: it registers bmesh/mathutils
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tourist as tp  # noqa: E402

bm, rs, Part = tp.bm, tp.rs, tp.Part
circle, front, cobble_base, cart_wheel = tp.circle, tp.front, tp.cobble_base, tp.cart_wheel
MODEL_DIR, SPRITE_DIR = tp.MODEL_DIR, tp.SPRITE_DIR
SHEET_PATH = os.path.join(bm.ROOT, "assets", "renders", "sheet_tourist_locals_b.png")
SHEET_TITLE = "TOURIST SEASON: LOCALS (2)"
TRI_BUDGET = 3500

# Extra flat colours for this batch (same tuple layout as build_models.MATERIALS).
bm.MATERIALS.update({
    "brick": ("#B4523A", 0.8, 0.0, 0.0),
    "brick_dark": ("#8F3E2C", 0.8, 0.0, 0.0),
    "bollard_red": ("#8C2E24", 0.45, 0.0, 0.0),
    "canal": ("#3F97BC", 0.25, 0.0, 0.0),
    "glass": ("#27364F", 0.3, 0.0, 0.0),
    "stone": ("#DAD4C6", 0.8, 0.0, 0.0),
    "sand": ("#EBCB8B", 0.8, 0.0, 0.0),
    "dirt": ("#7A5438", 0.85, 0.0, 0.0),
    "hole": ("#2B211C", 0.9, 0.0, 0.0),
    "door_green": ("#2C6B4B", 0.6, 0.0, 0.0),
    "lock_wood": ("#54361F", 0.75, 0.0, 0.0),
    "cat_orange": ("#F2983A", 0.7, 0.0, 0.0),
    "cat_stripe": ("#C96E1E", 0.7, 0.0, 0.0),
    "tram_blue": ("#2460C4", 0.45, 0.0, 0.0),
})


# --------------------------------------------------------------------------
# Shared bits
# --------------------------------------------------------------------------

def ring(p, mat, c, r, thick, axis="x", n=10, segs=5):
    """Hoop of radius r around c, lying in the plane perpendicular to `axis` (seam at the bottom)."""
    cx, cy, cz = c
    if axis == "x":
        pts = [(cx, cy + r * math.sin(a), cz - r * math.cos(a)) for a in circle(n)]
    elif axis == "y":
        pts = [(cx + r * math.sin(a), cy, cz - r * math.cos(a)) for a in circle(n)]
    else:
        pts = [(cx + r * math.cos(a), cy + r * math.sin(a), cz) for a in circle(n)]
    p.tube(mat, pts, thick, segs=segs, smooth=1)


def mini_bike(p, mat, crate=None):
    """Toy bicycle in the part's current frame: along Y (front at -Y), tyres resting on z = 0."""
    for cy in (-0.37, 0.37):
        ring(p, "black", (0, cy, 0.28), 0.245, 0.038, axis="x", n=10, segs=4)
        for a in (0.5, 0.5 + math.pi / 2):
            dy, dz = 0.22 * math.cos(a), 0.22 * math.sin(a)
            p.rod("steel", (0, cy - dy, 0.28 - dz), (0, cy + dy, 0.28 + dz), 0.014, segs=3)
    p.rod(mat, (0, 0.06, 0.30), (0, 0.15, 0.76), 0.042, segs=5)  # seat tube
    p.rod(mat, (0, -0.27, 0.68), (0, 0.06, 0.30), 0.042, segs=5)  # down tube
    p.rod(mat, (0, -0.27, 0.73), (0, 0.13, 0.68), 0.042, segs=5)  # top tube
    p.rod(mat, (0, 0.06, 0.30), (0, 0.37, 0.28), 0.03, segs=5)  # chain stay
    p.rod(mat, (0, 0.13, 0.66), (0, 0.37, 0.28), 0.03, segs=5)  # seat stay
    p.rod(mat, (0, -0.26, 0.80), (0, -0.37, 0.28), 0.034, segs=5)  # head tube and fork
    p.rod("steel", (0, -0.26, 0.78), (0, -0.23, 0.93), 0.024, segs=4)
    p.rod("bike_black", (-0.21, -0.20, 0.93), (0.21, -0.20, 0.93), 0.03, segs=5)  # handlebars
    p.box("brown", (0, 0.17, 0.80), (0.12, 0.25, 0.06))  # saddle
    if crate:
        p.box(crate, (0, -0.50, 0.70), (0.30, 0.22, 0.18))


def striped_board(p, length, z, n=5, h=0.18, t=0.05):
    """Red-and-white barrier board along the frame's X axis, centred on it."""
    seg = length / n
    for i in range(n):
        p.box(("awning_red", "white")[i % 2], (-length / 2 + seg * (i + 0.5), 0, z), (seg, t, h))


def barrier(p, a, b):
    """Road-works fence between two ground points: two posts on feet, two striped boards."""
    (ax, ay), (bx, by) = a, b
    length = math.hypot(bx - ax, by - ay)
    p.at(((ax + bx) / 2, (ay + by) / 2, 0), rot=(0, 0, math.degrees(math.atan2(by - ay, bx - ax))))
    for sx in (-1, 1):
        x = sx * (length / 2 - 0.08)
        p.box("white", (x, 0.045, 0.62), (0.07, 0.05, 1.04))
        p.box("bike_black", (x, 0.02, 0.115), (0.12, 0.40, 0.07))
    striped_board(p, length, 1.00)
    striped_board(p, length, 0.64)
    p.at()


# --------------------------------------------------------------------------
# Defenders (static, on a round base; moving bits are their own meshes)
# --------------------------------------------------------------------------

def street_organ(root):
    base = Part("base")
    cobble_base(base, 1.08)
    base.box("wood_dark", (0, 0.16, 0.50), (1.50, 0.86, 0.10))  # cart
    for sx in (-1, 1):
        cart_wheel(base, sx * 0.77, sx * 0.91, 0.16, 0.42, 0.34, hub="gold")
        base.box("shirt_teal", (sx * 0.735, 0.16, 1.14), (0.02, 0.54, 0.92))  # painted side panels
    base.box("cream", (0, 0.16, 1.14), (1.46, 0.72, 1.18))  # case
    base.box("wood_dark", (0, 0.14, 1.76), (1.62, 0.86, 0.07))  # roof
    f = -0.20  # the show front
    base.box("awning_red", (0, f - 0.03, 0.70), (1.54, 0.08, 0.32))  # plinth with gold studs
    for k in range(-2, 3):
        base.ball("gold", (k * 0.30, f - 0.07, 0.70), r=0.06, sub=1)
    base.box("glass", (0, f - 0.01, 1.22), (0.58, 0.04, 0.72))  # centre bay
    for sx in (-1, 1):
        base.box("shirt_teal", (sx * 0.54, f - 0.01, 1.22), (0.40, 0.04, 0.72))  # side bays
        base.box("white", (sx * 0.315, f - 0.03, 1.22), (0.07, 0.08, 0.72))  # pilasters
        base.box("white", (sx * 0.745, f - 0.03, 1.22), (0.05, 0.08, 0.72))
        base.ball("gold", (sx * 0.315, f - 0.07, 1.50), r=0.05, sub=1)
    base.box("party_yellow", (0, f - 0.03, 1.65), (1.54, 0.08, 0.14))  # frieze
    for k in range(-3, 4):  # rows of pipes: brass in the middle, tin at the sides
        h = 0.64 - 0.07 * abs(k)
        base.rod("gold", (k * 0.078, f - 0.06, 0.86), (k * 0.078, f - 0.06, 0.86 + h), 0.035, segs=6)
    for sx in (-1, 1):
        for k in range(4):
            x, h = sx * (0.40 + 0.092 * k), 0.60 - 0.10 * k
            base.rod("steel", (x, f - 0.06, 0.86), (x, f - 0.06, 0.86 + h), 0.037, segs=6)
    crown = [(-0.50, 0), (0.50, 0), (0.50, 0.16), (0.36, 0.36), (0.18, 0.50), (0, 0.55), (-0.18, 0.50),
             (-0.36, 0.36), (-0.50, 0.16)]
    base.prism("gold", crown, 0.07, loc=(0, f - 0.01, 1.72), rot=(90, 0, 0))  # carved crown
    base.prism("awning_red", [(x * 0.82, 0.03 + y * 0.80) for x, y in crown], 0.05, loc=(0, f - 0.05, 1.72),
               rot=(90, 0, 0))
    base.rod("party_yellow", (0, f - 0.06, 1.95), (0, f - 0.10, 1.95), 0.13, segs=10)  # medallion
    base.ball("delft_blue", (0, f - 0.10, 1.95), r=0.065, sub=1)
    base.ball("gold", (0, f - 0.01, 2.31), r=0.065, sub=1)
    for sx, dress, hat in ((-1, "sash_pink", "delft_blue"), (1, "delft_blue", "awning_red")):  # carved figures
        x, y, z = sx * 0.66, -0.14, 1.795
        base.rod("gold", (x, y, z - 0.01), (x, y, z + 0.04), 0.13, segs=7)
        base.rod(dress, (x, y, z + 0.04), (x, y, z + 0.33), 0.125, 0.055, segs=7)
        base.ball("skin", (x, y, z + 0.40), r=0.095, sub=1)
        base.rod(hat, (x, y, z + 0.45), (x, y, z + 0.58), 0.085, 0.0, segs=6)
        base.rod("skin", (x - sx * 0.04, y - 0.03, z + 0.27), (x - sx * 0.16, y - 0.09, z + 0.42), 0.026, segs=4)
        base.ball("gold", (x - sx * 0.17, y - 0.10, z + 0.45), r=0.048, sub=1)  # little bell
    base.build(root)

    c = (-0.84, 0.30, 1.16)
    crank = Part("crank", origin=(-0.74, 0.30, 1.16))  # turn about its X axle
    ring(crank, "bike_black", c, 0.27, 0.034, axis="x", n=10, segs=5)
    for a in (0.4, 0.4 + math.pi / 2):
        dy, dz = 0.27 * math.cos(a), 0.27 * math.sin(a)
        crank.rod("steel", (c[0], c[1] - dy, c[2] - dz), (c[0], c[1] + dy, c[2] + dz), 0.022, segs=4)
    crank.rod("grey_dark", (-0.73, 0.30, 1.16), (-0.89, 0.30, 1.16), 0.055, segs=6)
    crank.rod("awning_red", (-0.84, 0.11, 1.35), (-1.05, 0.11, 1.35), 0.042, segs=6)  # the handle
    crank.build(root)


def windmill(root):
    base = Part("base")
    cobble_base(base, 1.0)
    base.at((0, 0, 0), rot=(0, 0, 22.5))  # octagon with a flat side to the front
    base.rod("brick", (0, 0, 0.08), (0, 0, 1.56), 0.60, 0.37, segs=8)
    base.rod("wood", (0, 0, 0.66), (0, 0, 0.72), 0.78, 0.78, segs=8)  # gallery
    ring(base, "white", (0, 0, 0.90), 0.75, 0.022, axis="z", n=8, segs=4)
    for a in circle(8, closed=False):
        x, y = 0.75 * math.cos(a), 0.75 * math.sin(a)
        base.rod("white", (x, y, 0.72), (x, y, 0.90), 0.022, segs=4)
        base.rod("wood_dark", (x * 0.94, y * 0.94, 0.66), (x * 0.72, y * 0.72, 0.40), 0.022, segs=4)  # struts
    base.rod("white", (0, 0, 1.56), (0, 0, 1.64), 0.40, 0.40, segs=8)
    base.at()
    base.box("door_green", (0, -0.50, 0.33), (0.26, 0.12, 0.46))
    base.box("white", (0, -0.49, 0.585), (0.32, 0.12, 0.05))
    base.box("white", (0, -0.385, 1.20), (0.20, 0.08, 0.24))  # window
    base.box("glass", (0, -0.40, 1.20), (0.13, 0.08, 0.16))
    base.tube("wood_dark", [(0, 0, 1.64), (0, 0, 1.80), (0, 0, 1.96), (0, 0, 2.06)], [0.44, 0.46, 0.34, 0.08],
              segs=8, smooth=1, flat=1.15)  # wooden cap
    base.rod("wood_dark", (0, -0.30, 1.84), (0, -0.82, 1.84), 0.07, segs=6)  # wind shaft
    for sx in (-1, 1):  # tail pole
        base.rod("wood_dark", (sx * 0.20, 0.38, 1.80), (0, 0.96, 0.90), 0.028, segs=4)
    base.rod("wood_dark", (0, 0.40, 1.98), (0, 0.96, 0.90), 0.03, segs=4)
    base.build(root)

    hub = (0, -0.84, 1.84)
    sails = Part("sails", origin=hub)  # spin about the shaft (local Y)
    for k in range(4):
        sails.at(hub, rot=(0, 38 + 90 * k, 0))
        sails.rod("wood_dark", (0, 0, 0), (0, 0, 1.18), 0.04, segs=5)  # stock
        sails.box("white", (0.19, 0.005, 0.70), (0.32, 0.025, 0.88))  # sailcloth
        for z in (0.27, 0.56, 0.85, 1.14):
            sails.box("wood", (0.19, -0.015, z), (0.34, 0.03, 0.035))  # lattice
        sails.box("wood", (0.35, -0.015, 0.705), (0.035, 0.03, 0.90))
    sails.at()
    sails.rod("white", (0, -0.80, 1.84), (0, -0.92, 1.84), 0.10, 0.07, segs=8)
    sails.build(root)


def bollards(root):
    base = Part("base")
    cobble_base(base, 1.06)
    zs = (0, 0.10, 0.17, 1.26, 1.33, 1.42, 1.46, 1.58, 1.68, 1.73)
    rs_ = (0.29, 0.29, 0.24, 0.19, 0.245, 0.245, 0.185, 0.175, 0.11, 0.0)
    for x, rot in ((-0.66, (0, 0, 0)), (0.0, (0, 0, 0)), (0.66, (-3, 8, 0))):  # the last one met a van
        base.at((x, 0, 0.07), rot=rot)
        base.tube("bollard_red", [(0, 0, z) for z in zs], rs_, segs=10, smooth=1)
        for z in (0.44, 0.74, 1.04):  # three crosses, one above the other
            r = 0.24 - 0.05 * (z - 0.17) / 1.09
            for tilt in (-45, 45):
                base.box("white", (0, -r * math.cos(math.radians(18)), z), (0.19, 0.045, 0.05), rot=(0, tilt, 0))
    base.at()
    base.build(root)


def bike_rack(root):
    base = Part("base")
    cobble_base(base, 1.04)
    for y in (-0.66, -0.22, 0.22, 0.66):  # the rack itself, somewhere underneath
        base.tube("steel", [(-0.34, y, 0.08), (-0.34, y, 0.70), (0.34, y, 0.70), (0.34, y, 0.08)], 0.045, segs=5,
                  smooth=3)
    base.build(root)

    bikes = Part("bikes")
    parked = [  # colour, (x, y), yaw, lean, crate
        ("awning_red", (0.05, -0.54), 96, 14, "wood"),
        ("party_yellow", (-0.10, -0.30), -80, -16, None),
        ("shirt_teal", (0.12, -0.06), 84, -12, None),
        ("sash_pink", (-0.06, 0.20), -98, 18, None),
        ("delft_blue", (0.08, 0.46), 90, -10, None),
    ]
    for mat, (x, y), yaw, lean, crate in parked:
        bikes.at((x, y, 0.08), rot=(0, lean, yaw))
        mini_bike(bikes, mat, crate)
    bikes.at((-0.34, -0.02, 0.99), rot=(0, 78, 24))  # one thrown on top of the heap
    mini_bike(bikes, "dutch_orange")
    bikes.at((0.16, 0.72, 0.40), rot=(-42, 6, 78))  # one doing a wheelie against the pile
    mini_bike(bikes, "umbrella_green")
    bikes.at()
    bikes.build(root)


def road_works(root):
    base = Part("base")
    cobble_base(base, 1.12)
    base.rod("dirt", (0, 0.02, 0.08), (0, 0.02, 0.12), 0.52, 0.46, segs=10)  # the hole
    base.rod("hole", (0, 0.02, 0.12), (0, 0.02, 0.125), 0.38, segs=10)
    for a, r in ((0.3, 0.09), (1.5, 0.07), (2.6, 0.10), (4.0, 0.08), (5.2, 0.07)):
        base.ball("dirt", (0.46 * math.cos(a), 0.02 + 0.46 * math.sin(a), 0.12), r=r, sub=1)
    barrier(base, (-0.80, 0.70), (0.58, 0.70))
    barrier(base, (0.80, 0.62), (0.80, -0.62))
    base.rod("grey_dark", (0.80, 0.62, 1.14), (0.80, 0.62, 1.20), 0.05, segs=6)  # warning lamp
    base.ball("dutch_orange", (0.80, 0.62, 1.27), r=0.10, sub=1)
    # cone
    base.box("dutch_orange", (-0.60, -0.56, 0.10), (0.40, 0.40, 0.05))
    base.rod("dutch_orange", (-0.60, -0.56, 0.12), (-0.60, -0.56, 0.34), 0.16, 0.115, segs=8)
    base.rod("white", (-0.60, -0.56, 0.34), (-0.60, -0.56, 0.48), 0.115, 0.085, segs=8)
    base.rod("dutch_orange", (-0.60, -0.56, 0.48), (-0.60, -0.56, 0.70), 0.085, 0.035, segs=8)
    # sand heap with the shovel left in it
    base.rod("sand", (0.26, -0.64, 0.08), (0.26, -0.64, 0.40), 0.36, 0.04, segs=8)
    base.rod("wood", (0.24, -0.66, 0.30), (0.40, -0.74, 0.92), 0.028, segs=5)
    base.rod("wood", (0.33, -0.76, 0.93), (0.47, -0.72, 0.91), 0.03, segs=5)
    base.box("steel", (0.235, -0.655, 0.27), (0.16, 0.03, 0.22), rot=(8, -14, 0))
    # warning triangle on a post
    base.at((-0.66, 0.34, 0), rot=(0, 0, -16))
    base.rod("steel", (0, 0, 0.08), (0, 0, 1.30), 0.035, segs=6)
    base.box("bike_black", (0, 0, 0.11), (0.34, 0.34, 0.06))
    tri = [(-0.47, 0), (0.47, 0), (0, 0.81)]
    base.prism("awning_red", tri, 0.05, loc=(0, -0.04, 1.17), rot=(90, 0, 0))
    base.prism("white", [(x * 0.64, 0.105 + y * 0.64) for x, y in tri], 0.03, loc=(0, -0.065, 1.17), rot=(90, 0, 0))
    c = Vector((0.0, -0.085, 1.44))  # the shovel shape: blade, shaft, T grip
    up = Vector((-math.sin(math.radians(32)), 0, math.cos(math.radians(32))))
    base.box("black", c, (0.04, 0.02, 0.26), rot=(0, -32, 0))
    base.box("black", c - up * 0.17, (0.12, 0.02, 0.13), rot=(0, -32, 0))
    base.box("black", c + up * 0.13, (0.11, 0.02, 0.04), rot=(0, -32, 0))
    base.at()
    base.build(root)


def cat_in_window(root):
    base = Part("base")
    cobble_base(base, 1.0)
    base.box("brick", (0, 0.31, 1.10), (1.70, 0.32, 2.04))  # a slice of canal house
    for x, z in ((-0.72, 0.30), (0.72, 0.24), (-0.74, 0.90), (0.74, 1.20), (-0.73, 1.60), (0.73, 1.85),
                 (-0.30, 0.20), (0.30, 0.28)):
        base.box("brick_dark", (x, 0.148, z), (0.20, 0.02, 0.09))
    base.box("white", (0, 0.29, 2.16), (1.84, 0.42, 0.09))  # cornice
    base.box("glass", (0, 0.14, 1.28), (1.10, 0.03, 1.24))  # dark room behind
    base.box("white", (0, 0.10, 1.945), (1.30, 0.12, 0.10))  # frame
    for sx in (-1, 1):
        base.box("white", (sx * 0.60, 0.10, 1.30), (0.10, 0.12, 1.28))
        curtain = [(sx * 0.55, 0.66), (sx * 0.55, 1.90), (sx * 0.14, 1.90), (sx * 0.33, 1.58), (sx * 0.47, 1.28),
                   (sx * 0.41, 0.66)]
        base.prism("cream", curtain, 0.03, loc=(0, 0.11, 0), rot=(90, 0, 0))
        base.box("awning_red", (sx * 0.49, 0.085, 1.28), (0.14, 0.04, 0.07))  # tie-backs
    base.box("stone", (0, -0.05, 0.62), (1.38, 0.42, 0.08))  # sill
    base.box("door_green", (0, -0.36, 0.47), (1.14, 0.22, 0.22))  # flower box
    base.box("dirt", (0, -0.36, 0.585), (1.06, 0.16, 0.02))
    blooms = ("awning_red", "party_yellow", "sash_pink", "dutch_orange")
    for i, x in enumerate((-0.46, -0.29, -0.12, 0.05, 0.22, 0.39)):
        up = (0.10, 0.03, 0.07, 0.0, 0.04, 0.09)[i]
        base.rod("hose_green", (x, -0.36, 0.59), (x, -0.36, 0.69 + up), 0.02, segs=4)
        base.rod(blooms[i % 4], (x, -0.36, 0.67 + up), (x, -0.36, 0.82 + up), 0.045, 0.08, segs=6)
        base.ball("hose_green", (x + 0.07, -0.34, 0.62), scale=(0.07, 0.04, 0.05), sub=1)
    base.build(root)

    cx = 0.06
    cat = Part("cat", origin=(cx, -0.05, 0.66))  # smug, and not moving for anyone
    cat.ball("cat_orange", (cx, -0.04, 0.98), scale=(0.28, 0.23, 0.34))
    cat.ball("white", (cx, -0.20, 1.02), scale=(0.15, 0.08, 0.19), sub=1)
    for sx in (-1, 1):
        cat.ball("white", (cx + sx * 0.10, -0.23, 0.70), scale=(0.07, 0.09, 0.05), sub=1)
    c, r = (cx, -0.09, 1.42), 0.26
    cat.ball("cat_orange", c, r=r)
    for sx in (-1, 1):
        cat.rod("cat_orange", (cx + sx * 0.145, -0.07, 1.57), (cx + sx * 0.20, -0.07, 1.82), 0.10, 0.0, segs=4)
        x, y, z = front(c, r, sx * 0.11, 0.05, 0.004)
        cat.box("black", (x, y, z), (0.12, 0.03, 0.03), rot=(0, sx * 20, 0))  # eyes shut, content
        cat.ball("white", front(c, r, sx * 0.055, -0.08, -0.01), scale=(0.072, 0.045, 0.055), sub=1)  # muzzle
    cat.ball("hibiscus", front(c, r, 0, -0.04, 0.03), r=0.033, sub=1)
    for dx in (-0.065, 0.0, 0.065):
        x, y, z = front(c, r, dx, 0.19)
        cat.box("cat_stripe", (x, y, z), (0.035, 0.14, 0.035), rot=(43, 0, 0))
    cat.tube("cat_orange", [(cx + 0.22, -0.04, 0.76), (cx + 0.40, -0.14, 0.72), (cx + 0.47, -0.30, 0.64),
                            (cx + 0.46, -0.50, 0.48), (cx + 0.52, -0.51, 0.32)], 0.055, segs=6, smooth=3,
             tip=("white", 0.72))
    cat.build(root)


def drawbridge(root):
    base = Part("base")
    base.rod("canal", (0, 0, 0), (0, 0, 0.08), 1.24, 1.18, segs=16)  # stands in the canal
    ang, hy = 32, 0.34  # both leaves half raised; half the width between the frames
    for sx in (-1, 1):
        base.box("brick", (sx * 0.94, 0, 0.27), (0.46, 0.80, 0.38))  # abutment
        base.box("stone", (sx * 0.94, 0, 0.47), (0.50, 0.84, 0.04))
        base.box("wood", (sx * 0.94, 0, 0.50), (0.50, 0.60, 0.04))  # fixed deck
        for sy in (-1, 1):
            base.box("white", (sx * 0.74, sy * hy, 1.10), (0.10, 0.10, 1.22))  # balance frame posts
            base.rod("white", (sx * 1.14, sy * hy, 0.52), (sx * 0.76, sy * hy, 1.36), 0.035, segs=4)
            base.box("white", (sx * 0.97, sy * hy, 0.78), (0.42, 0.045, 0.045))  # railing
            base.box("white", (sx * 1.15, sy * hy, 0.64), (0.05, 0.05, 0.30))
        base.box("white", (sx * 0.74, 0, 1.66), (0.11, 2 * hy + 0.12, 0.09))
        base.rod("white", (sx * 0.74, -hy, 1.16), (sx * 0.74, 0, 1.62), 0.03, segs=4)
        base.rod("white", (sx * 0.74, hy, 1.16), (sx * 0.74, 0, 1.62), 0.03, segs=4)
    # the reason it is up: a little sloop squeezing through
    hull = [(-0.13, 0.34), (0.13, 0.34), (0.17, -0.10), (0, -0.44), (-0.17, -0.10)]
    base.prism("awning_red", hull, 0.14, loc=(0, -0.06, 0.14))
    base.prism("cream", [(x * 0.78, y * 0.82) for x, y in hull], 0.03, loc=(0, -0.06, 0.21))
    base.box("white", (0, 0.06, 0.27), (0.18, 0.22, 0.12))
    base.rod("wood", (0, -0.14, 0.20), (0, -0.14, 1.22), 0.022, segs=5)  # mast
    base.prism("dutch_orange", [(0, 0), (0.20, 0.05), (0, 0.10)], 0.02, loc=(0, -0.14, 1.10), rot=(90, 0, 0))
    base.build(root)

    for sx, side in ((-1, "l"), (1, "r")):
        d = -sx  # towards mid-channel
        hinge = (sx * 0.70, 0, 0.50)
        leaf = Part("leaf_" + side, origin=hinge).at(hinge, rot=(0, sx * ang, 0))
        leaf.box("wood", (d * 0.33, 0, 0), (0.66, 0.58, 0.05))
        for sy in (-1, 1):
            leaf.box("white", (d * 0.33, sy * 0.30, 0.0), (0.68, 0.06, 0.10))
            leaf.box("white", (d * 0.34, sy * 0.30, 0.27), (0.62, 0.04, 0.04))
            for x in (0.06, 0.34, 0.62):
                leaf.box("white", (d * x, sy * 0.30, 0.15), (0.04, 0.04, 0.24))
        leaf.build(root)

        pivot = (sx * 0.74, 0, 1.74)
        bal = Part("balance_" + side, origin=pivot).at(pivot, rot=(0, sx * ang, 0))
        for sy in (-1, 1):
            bal.box("white", (d * 0.11, sy * hy, 0), (1.14, 0.075, 0.10))  # from 0.68 inboard to 0.46 outboard
        bal.box("white", (d * 0.66, 0, 0), (0.07, 2 * hy + 0.08, 0.07))
        bal.box("stone", (-d * 0.38, 0, -0.02), (0.18, 2 * hy + 0.10, 0.18))  # counterweight
        bal.at()
        c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        for sy in (-1, 1):  # chains from the beam tip to the leaf tip
            top = (pivot[0] + d * 0.66 * c, sy * 0.31, pivot[2] + 0.66 * s)
            tip = (hinge[0] + d * 0.62 * c, sy * 0.31, hinge[2] + 0.62 * s)
            bal.rod("bike_black", top, tip, 0.018, segs=4)
        bal.build(root)


def lock_gate(root):
    base = Part("base")
    cobble_base(base, 1.30)
    base.box("canal", (0, 0.40, 0.20), (1.22, 0.70, 0.24))  # low water behind
    base.prism("canal", [(-0.60, -0.75), (0.60, -0.75), (0.60, 0.08), (0, -0.18), (-0.60, 0.08)], 0.58,
               loc=(0, 0, 0.37))  # held back in front of the gates
    for sx in (-1, 1):
        base.box("brick", (sx * 0.80, 0, 0.50), (0.40, 1.50, 0.84))  # quay walls
        base.box("stone", (sx * 0.80, 0, 0.95), (0.46, 1.56, 0.07))
        base.rod("bike_black", (sx * 0.82, -0.54, 0.98), (sx * 0.82, -0.54, 1.11), 0.055, segs=6)  # mooring post
        base.rod("bike_black", (sx * 0.82, -0.54, 1.11), (sx * 0.82, -0.54, 1.16), 0.095, 0.07, segs=6)
    ring(base, "awning_red", (0.80, -0.775, 0.56), 0.13, 0.05, axis="y", n=8, segs=5)  # lifebuoy
    base.build(root)

    length = 0.644  # the mitre points at the high water
    for sx, name, ang in ((-1, "gate_l", -25.8), (1, "gate_r", 205.8)):
        hinge = (sx * 0.58, 0.10, 0)
        gate = Part(name, origin=(hinge[0], hinge[1], 0.98)).at(hinge, rot=(0, 0, ang))
        gate.box("lock_wood", (length / 2, 0, 0.84), (length, 0.10, 1.28))
        for z in (0.84, 1.12, 1.40):
            gate.box("wood_dark", (length / 2, 0, z), (length, 0.16, 0.07))
        gate.box("lock_wood", (0, 0, 0.88), (0.13, 0.17, 1.36))  # heel post
        gate.box("lock_wood", (length - 0.04, 0, 0.88), (0.08, 0.16, 1.34))
        gate.box("white", (0.06, 0, 1.56), (1.12, 0.16, 0.17))  # balance beam
        gate.box("black", (-0.59, 0, 1.56), (0.18, 0.17, 0.18))
        gate.rod("grey_dark", (0.34, 0, 1.64), (0.34, 0, 1.98), 0.032, segs=5)  # sluice gear
        gate.rod("awning_red", (0.34, -0.065, 1.88), (0.34, 0.065, 1.88), 0.13, segs=8)
        gate.build(root)


def tram(root):
    base = Part("base")
    cobble_base(base, 1.28)
    for sx in (-1, 1):
        base.box("steel", (sx * 0.27, 0, 0.09), (0.05, 2.36, 0.03))  # rails
    base.build(root)

    body = Part("body")
    for sy in (-1, 1):  # two short sections
        yc = sy * 0.60
        body.box("tram_blue", (0, yc, 0.57), (0.80, 1.04, 0.50))
        body.box("white", (0, yc, 1.13), (0.78, 1.04, 0.62))
        body.box("sprinkler_grey", (0, yc, 1.47), (0.68, 0.96, 0.07))  # roof
        body.box("bike_black", (0, yc, 0.25), (0.62, 0.58, 0.16))  # bogie
        for dy in (-0.17, 0.17):
            body.rod("grey_dark", (-0.36, yc + dy, 0.21), (0.36, yc + dy, 0.21), 0.115, segs=8)
        for sx in (-1, 1):
            body.box("glass", (sx * 0.392, yc + sy * 0.13, 1.14), (0.02, 0.62, 0.36))  # windows
            body.box("tram_blue", (sx * 0.396, yc - sy * 0.33, 0.98), (0.02, 0.24, 0.80))  # door
            body.box("glass", (sx * 0.402, yc - sy * 0.33, 1.10), (0.02, 0.16, 0.42))
    body.box("grey_dark", (0, 0, 0.90), (0.66, 0.20, 1.12))  # bellows
    # cab end (front, -Y)
    body.box("glass", (0, -1.125, 1.12), (0.64, 0.03, 0.40))
    body.box("dutch_orange", (0, -1.125, 1.385), (0.38, 0.03, 0.07))  # blank destination blind
    body.box("grey_dark", (0, -1.14, 0.36), (0.72, 0.07, 0.10))
    for sx in (-1, 1):
        body.ball("party_yellow", (sx * 0.27, -1.125, 0.60), r=0.065, sub=1)
        body.ball("awning_red", (sx * 0.27, 1.125, 0.60), r=0.055, sub=1)
    body.box("glass", (0, 1.125, 1.14), (0.60, 0.03, 0.36))
    body.box("grey_dark", (0, 1.14, 0.36), (0.72, 0.07, 0.10))
    body.box("sprinkler_grey", (0, 0.62, 1.55), (0.46, 0.56, 0.10))  # roof box
    body.box("grey_dark", (0, -0.58, 1.53), (0.40, 0.46, 0.06))
    body.build(root)

    panto = Part("pantograph", origin=(0, -0.58, 1.56))
    for sx in (-1, 1):
        panto.rod("grey_dark", (sx * 0.13, -0.40, 1.56), (sx * 0.13, -0.80, 1.80), 0.028, segs=5)
        panto.rod("grey_dark", (sx * 0.13, -0.80, 1.80), (sx * 0.13, -0.50, 2.02), 0.028, segs=5)
    panto.rod("grey_dark", (-0.15, -0.80, 1.80), (0.15, -0.80, 1.80), 0.03, segs=5)
    panto.box("bike_black", (0, -0.50, 2.035), (0.60, 0.07, 0.045))  # contact strip
    for sx in (-1, 1):
        panto.box("bike_black", (sx * 0.33, -0.50, 2.01), (0.10, 0.07, 0.04), rot=(0, sx * 35, 0))
    panto.build(root)


# name: (builder, uniform scale, display name, role, role colour, sheet pose: hover height and yaw in degrees)
TOWER = tp.TOWER
MODELS = {
    "street_organ": (street_organ, 0.84, "STREET ORGAN", "TOWER", TOWER, 0.0, 0),
    "windmill": (windmill, 0.97, "WINDMILL", "TOWER", TOWER, 0.0, 0),
    "bollards": (bollards, 1.10, "BOLLARDS", "TOWER", TOWER, 0.0, 0),
    "bike_rack": (bike_rack, 1.30, "BIKE RACK", "TOWER", TOWER, 0.0, 0),
    "road_works": (road_works, 1.00, "ROAD WORKS", "TOWER", TOWER, 0.0, 0),
    "cat_in_window": (cat_in_window, 0.90, "CAT IN WINDOW", "TOWER", TOWER, 0.0, -12),
    "drawbridge": (drawbridge, 0.93, "DRAWBRIDGE", "TOWER", TOWER, 0.0, -18),
    "lock_gate": (lock_gate, 0.98, "LOCK GATE", "TOWER", TOWER, 0.0, 0),
    "tram": (tram, 0.95, "TRAM", "TOWER", TOWER, 0.0, 42),
}


# --------------------------------------------------------------------------
# Build / export / check (tourist.py's code, pointed at this batch)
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
    print(f"{name:16s} {tris:5d} tris  {os.path.getsize(path) / 1024:6.1f} KB  "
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
            print(f"{name:16s} MISSING")
            ok = False
            continue
        bpy.ops.wm.read_factory_settings(use_empty=True)
        blo, bhi = tp.blender_bounds(build_model(name))
        lo, hi, tris, clean, flat, root_at_origin = tp.glb_stats(path)
        # Blender (x, y, z) -> glTF (x, z, -y): Blender's -Y front must come out as glTF +Z
        want_lo, want_hi = (blo[0], blo[2], -bhi[1]), (bhi[0], bhi[2], -blo[1])
        axes = all(abs(lo[i] - want_lo[i]) < 2e-3 and abs(hi[i] - want_hi[i]) < 2e-3 for i in range(3))
        grounded = abs(lo[1]) < 0.03
        centred = abs(lo[0] + hi[0]) < 0.5 and abs(lo[2] + hi[2]) < 0.5
        good = axes and grounded and centred and clean and flat and root_at_origin and tris <= TRI_BUDGET
        ok = ok and good
        print(f"{name:16s} {tris:5d} tris  height(+Y) {hi[1]:.2f}  width(X) {hi[0] - lo[0]:.2f}  "
              f"z {lo[2]:+.2f}..{hi[2]:+.2f}  minY {lo[1]:+.3f}  axes={'ok' if axes else 'BAD'} "
              f"no-rot/scale={'ok' if clean else 'BAD'} flat-materials={'ok' if flat else 'BAD'} "
              f"{'OK' if good else 'FAIL'}")
    print("check:", "all conventions hold" if ok else "FAILED")
    return ok


# --------------------------------------------------------------------------
# Contact sheet (3x3) and sprites: tourist.render with this batch's title, size and models
# --------------------------------------------------------------------------

SHEET_SIZE, SPRITE_SIZE = (2400, 1600), 256
FRAME_W = 18.6  # sheet width in Blender units
COLUMN_X = (-5.9, 0.0, 5.9)
INK, TITLE_SIZE, NAME_SIZE, ROLE_SIZE = tp.INK, tp.TITLE_SIZE, tp.NAME_SIZE, tp.ROLE_SIZE


def render(sheet_samples=28, sprite_samples=28, sheet_path=SHEET_PATH, sprite_dir=SPRITE_DIR, sprite_size=SPRITE_SIZE,
           sheet_size=SHEET_SIZE, sheet=True, sprites=True, names=None):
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
        print("WARNING: sheet rows are cramped; raise FRAME_W")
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
            if names and m["name"] not in names:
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
    ap.add_argument("--preview", metavar="DIR", help="write a 1500px sheet and 384px sprites to DIR instead of assets/")
    args = ap.parse_args()
    if args.command in ("all", "build"):
        build(args.names)
    if args.command in ("all", "check"):
        if not check() and args.command == "check":
            sys.exit(1)
    if args.command in ("all", "render"):
        kw = dict(sheet_samples=args.samples, sprite_samples=args.sprite_samples, sheet=not args.sprites_only,
                  sprites=not args.sheet_only, names=args.names if args.command == "render" else None)
        if args.preview:
            os.makedirs(args.preview, exist_ok=True)
            kw.update(sheet_path=os.path.join(args.preview, "sheet.png"), sprite_dir=args.preview, sprite_size=384,
                      sheet_size=(1500, 1000))
        render(**kw)


if __name__ == "__main__":
    main()
