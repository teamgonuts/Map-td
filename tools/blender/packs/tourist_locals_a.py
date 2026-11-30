#!/usr/bin/env python3
"""Character pack "Tourist Season", locals batch 1: nine more street defenders.

    python tools/blender/packs/tourist_locals_a.py                 # build + check + render everything
    python tools/blender/packs/tourist_locals_a.py build [name..]  # -> assets/models/tourist/<name>.glb
    python tools/blender/packs/tourist_locals_a.py check           # verify the exported .glb conventions
    python tools/blender/packs/tourist_locals_a.py render [name..] # -> assets/renders/sheet_tourist_locals_a.png
                                                                   #    assets/sprites/tourist/<name>.png

Same pipeline and conventions as packs/tourist.py, whose helpers this imports (Blender +Z up,
models face -Y, origin on the ground under the centre; exported +Y up, facing +Z). Every
defender sits on the round cobble base; the part the game animates is its own mesh.
"""
import argparse
import math
import os
import random
import sys
import time

import bpy  # must come first: it registers bmesh/mathutils
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..")))
import build_models as bm  # noqa: E402
import render_sheet as rs  # noqa: E402
import tourist as tp  # noqa: E402  (also registers the pack's shared materials)

Part = bm.Part
MODEL_DIR, SPRITE_DIR = tp.MODEL_DIR, tp.SPRITE_DIR
SHEET_PATH = os.path.join(bm.ROOT, "assets", "renders", "sheet_tourist_locals_a.png")
SHEET_TITLE = "TOURIST SEASON: LOCALS (1)"

bm.MATERIALS.update({
    "clog_yellow": ("#FFC928", 0.55, 0.0, 0.0),
    "clog_shade": ("#E3A616", 0.6, 0.0, 0.0),
    "clog_dark": ("#6B3F14", 0.7, 0.0, 0.0),
    "broom_straw": ("#E8B745", 0.75, 0.0, 0.0),
    "frites": ("#F7C846", 0.6, 0.0, 0.0),
    "frites_dark": ("#E2A32C", 0.6, 0.0, 0.0),
    "drop_fill": ("#2B2E34", 0.35, 0.0, 0.0),
    "croquette": ("#C9792B", 0.75, 0.0, 0.0),
    "croquette_dark": ("#AC6220", 0.75, 0.0, 0.0),
    "mustard": ("#E0B21A", 0.45, 0.0, 0.0),
    "glass": ("#C2E7F6", 0.2, 0.0, 0.0),
    "brick": ("#B5553E", 0.8, 0.0, 0.0),
    "brick_dark": ("#974432", 0.8, 0.0, 0.0),
    "roof_slate": ("#4E5868", 0.6, 0.0, 0.0),
    "oma_dress": ("#A77BE0", 0.7, 0.0, 0.0),
    "oma_hair": ("#DDE3EA", 0.6, 0.0, 0.0),
    "bucket_teal": ("#17A99C", 0.45, 0.0, 0.0),
    "paper": ("#FFFDF6", 0.7, 0.0, 0.0),
    "mayo": ("#FFF1C4", 0.3, 0.0, 0.0),
    "chip_dark": ("#EDBB3C", 0.6, 0.0, 0.0),
    "drop_red": ("#E2332B", 0.4, 0.0, 0.0),
    "drop_shine": ("#3B3F47", 0.3, 0.0, 0.0),
    "leaf_green": ("#46AE5C", 0.6, 0.0, 0.0),
    "soil": ("#4E3524", 0.9, 0.0, 0.0),
})


# --------------------------------------------------------------------------
# Shared bits
# --------------------------------------------------------------------------

def side_prism(p, mat, yz, thick, x=0.0):
    """Extrude a (y, z) outline along X."""
    p.prism(mat, [(-z, y) for y, z in yz], thick, loc=(x, 0, 0), rot=(0, 90, 0))


def front_prism(p, mat, xz, thick, y=0.0):
    """Extrude an (x, z) outline along Y."""
    p.prism(mat, xz, thick, loc=(0, y, 0), rot=(90, 0, 0))


def lathe(p, mat, centre, profile, segs=10):
    """Solid of revolution about a vertical axis; profile is (height, radius) pairs."""
    x, y, z = centre
    p.tube(mat, [(x, y, z + h) for h, _ in profile], [r for _, r in profile], segs=segs, smooth=1)


def croquette(p, mat, x, y, z, length, r, segs=6, skew=0.0):
    """Crumbed log lying along X."""
    h = length / 2
    stations = ((-h, 0.38), (-h * 0.72, 1.0), (h * 0.72, 1.0), (h, 0.38))
    p.tube(mat, [(x + s, y + skew * s, z) for s, _ in stations], [r * k for _, k in stations], segs=segs, smooth=1)


def gouda(p, r, w, segs=16):
    """Cheese wheel on its rim: axis along the part frame's Z, centred on the frame origin."""
    b = w * 0.28
    p.tube("cheese_wax", [(0, 0, -w / 2), (0, 0, -w / 2 + b), (0, 0, w / 2 - b), (0, 0, w / 2)],
           [r * 0.90, r, r, r * 0.90], segs=segs, smooth=1)
    for s in (-1, 1):
        p.rod("cheese", (0, 0, s * w / 2), (0, 0, s * (w / 2 + 0.018)), r * 0.82, r * 0.80, segs=segs)


def clog(p, s):
    """Wooden shoe in the part's frame: toe towards -Y and turned up, foot hole on top at the back."""
    def at(y, z, x=0.0):
        return (x * s, y * s, z * s)

    spine = [(0.72, 0.04, 0.27), (0.58, 0.05, 0.36), (0.20, 0.03, 0.37), (-0.22, 0.07, 0.43), (-0.60, 0.06, 0.38),
             (-0.86, 0.11, 0.25), (-0.99, 0.23, 0.12), (-1.04, 0.38, 0.03)]
    p.tube("clog_yellow", [at(y, z) for y, z, _ in spine], [r * s for *_, r in spine], segs=10, smooth=2, flat=0.9)
    p.box("clog_shade", at(-0.28, -0.33), (0.52 * s, 0.86 * s, 0.10 * s))  # sole and heel
    p.box("clog_shade", at(0.46, -0.31), (0.50 * s, 0.34 * s, 0.16 * s))
    p.rod("awning_red", at(-0.14, 0.065), at(-0.30, 0.07), 0.445 * s, segs=10, flat=0.9)  # painted band
    for sx in (-1, 1):
        p.ball("white", at(-0.22, 0.30, sx * 0.30), r=0.05 * s, sub=1)
    p.ball("white", at(-0.22, 0.47), r=0.05 * s, sub=1)
    hole = [at(0.36 + 0.31 * math.sin(a), 0.16 + 0.215 * math.sqrt(max(1 - (0.31 * math.cos(a) / 0.325) ** 2, 0)),
               0.31 * math.cos(a)) for a in tp.circle(10)]
    p.tube("clog_yellow", hole, 0.05 * s, segs=5, smooth=2)  # rim of the foot hole
    p.ball("clog_dark", at(0.36, 0.16), scale=(0.31 * s, 0.30 * s, 0.20 * s))
    p.ball("black", at(0.40, 0.33), r=0.17 * s)  # loaded
    p.tube("rope", [at(0.70, 0.14), at(0.86, 0.30), at(0.82, 0.48)], 0.028 * s, segs=5, smooth=2)  # fuse
    p.ball("dutch_orange", at(0.82, 0.51), r=0.08 * s, sub=1)
    p.ball("party_yellow", at(0.82, 0.57), r=0.045 * s, sub=1)


# --------------------------------------------------------------------------
# Defenders
# --------------------------------------------------------------------------

def clog_cannon(root):
    base = Part("base")
    tp.cobble_base(base, 1.0)
    cheek = [(-0.62, 0.30), (-0.62, 0.86), (-0.12, 0.86), (-0.12, 0.72), (0.30, 0.72), (0.30, 0.58), (0.72, 0.58),
             (0.72, 0.30)]
    for sx in (-1, 1):  # stepped ship's-gun carriage
        side_prism(base, "wood", cheek, 0.13, x=sx * 0.34)
        for y in (-0.40, 0.48):
            base.rod("wood_dark", (sx * 0.43, y, 0.28), (sx * 0.56, y, 0.28), 0.20, segs=12)
            base.rod("brass", (sx * 0.43, y, 0.28), (sx * 0.595, y, 0.28), 0.075, segs=8)
    base.box("wood_dark", (0, 0.05, 0.37), (0.58, 1.30, 0.10))
    for y in (-0.40, 0.48):
        base.rod("wood_dark", (-0.44, y, 0.28), (0.44, y, 0.28), 0.05, segs=6)
    for x, z in ((-0.14, 0.21), (0.14, 0.21), (0, 0.44)):  # spare shot
        base.ball("black", (x, -0.82, z), r=0.13)
    base.build(root)

    pivot = (0, 0.0, 1.08)
    gun = Part("clog", origin=pivot).at(pivot, rot=(-20, 0, 0))  # yaw to aim, kick back to fire
    clog(gun, 1.12)
    gun.build(root)


def snack_wall(root):
    base = Part("base")
    tp.cobble_base(base, 0.98)
    base.box("awning_red", (0, 0.13, 0.18), (1.56, 0.62, 0.20))  # plinth
    base.box("white", (0, 0.31, 0.90), (1.50, 0.24, 1.28))  # back
    base.box("party_yellow", (0.18, 0.18, 0.90), (1.08, 0.03, 1.20))  # heat-lamp glow
    for x in (-0.36, 0.0, 0.36, 0.72):
        base.box("steel", (x, 0.02, 0.90), (0.05, 0.34, 1.25))
    for z in (0.30, 0.60, 0.90, 1.20, 1.50):
        base.box("steel", (0.18, 0.02, z), (1.13, 0.34, 0.05))
    for i in range(3):
        for j in range(4):
            cx, cz = -0.18 + 0.36 * i, 0.45 + 0.30 * j
            base.box("paper", (cx, 0.0, cz - 0.118), (0.28, 0.22, 0.016))
            croquette(base, "croquette" if (i + j) % 2 else "croquette_dark", cx, -0.01, cz - 0.04, 0.27, 0.078,
                      skew=0.18 if (i + 2 * j) % 3 == 0 else -0.10)
            if (i, j) == (2, 2):
                continue  # this hatch is open
            front_prism(base, "glass", [(cx - 0.15, cz - 0.04), (cx - 0.15, cz + 0.03), (cx - 0.06, cz + 0.12),
                                        (cx + 0.01, cz + 0.12)], 0.012, y=-0.152)  # glint on the glass
            base.box("grey_dark", (cx + 0.125, -0.165, cz), (0.03, 0.03, 0.09))  # door pull
    # coin column
    base.box("awning_red", (-0.565, 0.02, 0.90), (0.37, 0.34, 1.25))
    base.box("steel", (-0.565, -0.155, 1.16), (0.25, 0.02, 0.42))
    base.box("black", (-0.565, -0.162, 1.23), (0.045, 0.02, 0.22))
    base.rod("gold", (-0.580, -0.275, 1.23), (-0.550, -0.275, 1.23), 0.115, segs=10)  # a coin going in
    base.rod("white", (-0.565, -0.15, 1.03), (-0.565, -0.19, 1.03), 0.05, segs=8)
    base.box("black", (-0.565, -0.152, 0.62), (0.21, 0.02, 0.13))  # change cup
    base.box("steel", (-0.565, -0.175, 0.55), (0.25, 0.07, 0.03))
    # header, with the house speciality on top
    base.box("awning_red", (0, 0.13, 1.64), (1.56, 0.62, 0.22))
    base.box("white", (0, -0.185, 1.64), (1.44, 0.02, 0.07))
    for sx in (-1, 1):
        base.box("steel", (sx * 0.32, 0.13, 1.78), (0.07, 0.32, 0.08))
    x0, y0, z0, r0 = 0.0, 0.13, 1.99, 0.22
    stations = ((-0.64, 0.25), (-0.57, 0.70), (-0.44, 1.0), (0.44, 1.0), (0.57, 0.70), (0.64, 0.25))
    base.tube("croquette", [(x0 + s, y0, z0) for s, _ in stations], [r0 * k for _, k in stations], segs=8, smooth=1)
    top = z0 + math.sqrt(r0 * r0 - 0.07 * 0.07) + 0.012
    base.tube("mustard", [(-0.39 + 0.13 * k, y0 + (0.07 if k % 2 else -0.07), top) for k in range(7)], 0.034,
              segs=4, smooth=2)
    base.build(root)

    hinge = (0.72, -0.165, 1.05)
    door = Part("door", origin=hinge).at(hinge, rot=(0, 0, 105))  # swing about Z; 0 degrees is shut
    door.box("glass", (-0.17, 0, 0), (0.30, 0.012, 0.25))
    for sz in (-1, 1):
        door.box("steel", (-0.17, 0, sz * 0.1275), (0.335, 0.03, 0.025))
    door.box("steel", (-0.325, 0, 0), (0.025, 0.03, 0.28))
    door.box("steel", (-0.012, 0, 0), (0.025, 0.03, 0.28))
    door.box("grey_dark", (-0.285, -0.03, 0), (0.03, 0.05, 0.09))
    door.build(root)


def bitterballen_mortar(root):
    base = Part("base")
    tp.cobble_base(base, 0.95)
    base.rod("grey_dark", (0, 0.24, 0.08), (0, 0.24, 0.16), 0.42, 0.38, segs=10)  # base plate
    for sx in (-1, 1):  # bipod
        base.rod("steel", (sx * 0.30, -0.12, 0.98), (sx * 0.56, -0.62, 0.09), 0.035, segs=5)
        base.rod("grey_dark", (sx * 0.56, -0.62, 0.08), (sx * 0.56, -0.62, 0.12), 0.09, segs=6)
    pot = (-0.66, 0.08, 0.08)  # mustard
    lathe(base, "white", pot, [(0, 0.20), (0.09, 0.26), (0.38, 0.26), (0.46, 0.22)])
    base.rod("delft_blue", (pot[0], pot[1], 0.27), (pot[0], pot[1], 0.35), 0.265, segs=10)
    base.rod("mustard", (pot[0], pot[1], 0.54), (pot[0], pot[1], 0.57), 0.19, segs=10)
    base.ball("mustard", (pot[0] + 0.03, pot[1], 0.575), scale=(0.14, 0.14, 0.07), sub=1)
    base.rod("wood", (pot[0] + 0.02, pot[1] - 0.02, 0.56), (pot[0] - 0.13, pot[1] - 0.20, 0.96), 0.028, segs=5)
    base.ball("wood", (pot[0] - 0.14, pot[1] - 0.21, 0.98), scale=(0.07, 0.05, 0.085), sub=1)
    base.rod("paper", (0.62, -0.16, 0.08), (0.62, -0.16, 0.105), 0.23, segs=8)  # seconds
    base.ball("croquette", (0.54, -0.22, 0.21), r=0.115)
    base.ball("croquette_dark", (0.71, -0.11, 0.21), r=0.115)
    base.build(root)

    pivot = (0, 0.24, 0.30)
    tube = Part("tube", origin=pivot).at(pivot, rot=(28, 0, 0))  # yaw to aim, hop to fire
    lathe(tube, "delft_blue", (0, 0, 0), [(-0.12, 0.16), (-0.04, 0.30), (0.10, 0.37), (0.95, 0.37), (1.05, 0.42)],
          segs=12)
    for z in (0.28, 0.76):
        tube.rod("white", (0, 0, z), (0, 0, z + 0.09), 0.388, segs=12)
    tube.rod("black", (0, 0, 1.04), (0, 0, 1.057), 0.35, segs=12)
    for k, a in enumerate((90, 210, 330)):
        tube.ball(("croquette", "croquette_dark")[k % 2],
                  (0.165 * math.cos(math.radians(a)), 0.165 * math.sin(math.radians(a)), 1.12), r=0.18)
    tube.ball("croquette", (0, 0, 1.37), r=0.18)
    tube.rod("straw", (0, 0, 1.46), (0, 0, 1.80), 0.016, segs=4)  # cocktail stick and flag
    for k, mat in enumerate(("awning_red", "white", "delft_blue")):
        tube.box(mat, (0.145, 0, 1.76 - 0.06 * k), (0.27, 0.018, 0.06))
    tube.build(root)


def gouda_roller(root):
    base = Part("base")
    tp.cobble_base(base, 1.08)
    slope = math.degrees(math.atan2(0.76, 0.94))
    base.at((0, -0.45, 0.48), rot=(slope, 0, 0))  # the ramp
    base.box("wood", (0, 0, 0), (0.72, 1.21, 0.07))
    for sx in (-1, 1):
        base.box("wood_dark", (sx * 0.40, 0, 0.04), (0.08, 1.21, 0.22))
        base.box("wood_dark", (sx * 0.12, 0, 0.004), (0.02, 1.21, 0.07))
    base.at()
    base.box("wood", (0, 0.27, 0.84), (0.88, 0.52, 0.08))  # launch platform
    base.box("wood_dark", (0, 0.53, 0.97), (0.88, 0.08, 0.30))
    for sx in (-1, 1):
        base.box("wood_dark", (sx * 0.40, 0.27, 0.92), (0.08, 0.52, 0.20))
        for y in (0.08, 0.46):
            base.box("wood_dark", (sx * 0.36, y, 0.45), (0.10, 0.10, 0.74))
        base.box("wood_dark", (sx * 0.36, -0.44, 0.27), (0.08, 0.08, 0.38))
        base.rod("wood", (sx * 0.37, 0.08, 0.20), (sx * 0.37, 0.46, 0.74), 0.04, segs=5)  # brace
    side_prism(base, "awning_red", [(-0.14, 0.88), (0.05, 0.88), (0.05, 1.02)], 0.26)  # chock
    base.rod("wood", (-0.47, 0.06, 0.86), (-0.56, -0.10, 1.30), 0.035, segs=5)  # release lever
    base.ball("awning_red", (-0.565, -0.11, 1.33), r=0.085, sub=1)
    for k in range(4):  # the next ones in the queue
        base.at((-0.10 + 0.03 * (k % 2), 0.83 - 0.02 * (k % 3), 0.08 + 0.185 * k), rot=(0, 0, 25 * k))
        tp.cheese_wheel(base, 0.265, 0.17)
    base.at()
    base.build(root)

    centre = (0, 0.24, 0.88 + 0.50)
    wheel = Part("wheel", origin=centre).at(centre, rot=(0, 90, 0))  # roll it about X, down the ramp
    gouda(wheel, 0.50, 0.30)
    wheel.build(root)


def hoist_beam(root):
    base = Part("base")
    tp.cobble_base(base, 1.0)
    y, d = 0.38, 0.36  # facade centre and thickness; its face is at y = 0.20
    base.box("brick", (0, y, 0.58), (1.10, d, 1.00))
    for k, w in enumerate((0.86, 0.62, 0.38)):  # stepped gable
        z = 1.08 + 0.22 * k
        base.box("brick", (0, y, z + 0.11), (w, d, 0.22))
        for sx in (-1, 1):
            base.box("white", (sx * (w / 2 + 0.065), y, z + 0.025), (0.15, d + 0.05, 0.05))
    for sx in (-1, 1):
        base.box("white", (sx * 0.145, y, 1.765), (0.11, d + 0.05, 0.05))
    base.box("brick", (0, y, 1.81), (0.20, d, 0.14))
    base.box("white", (0, y, 1.905), (0.26, d + 0.05, 0.05))
    for z in (0.32, 0.96):  # sandstone bands
        base.box("white", (0, y, z), (1.115, d + 0.015, 0.045))
    for bx, bz in ((-0.42, 0.50), (0.44, 0.66), (-0.46, 0.84), (0.02, 0.44), (0.0, 0.80), (-0.30, 1.16),
                   (0.33, 1.20), (0.22, 1.40)):
        base.box("brick_dark", (bx, 0.20, bz), (0.13, 0.012, 0.06))
    for sx in (-1, 1):  # windows
        base.box("white", (sx * 0.27, 0.195, 0.64), (0.31, 0.03, 0.48))
        base.box("glass", (sx * 0.27, 0.186, 0.64), (0.24, 0.03, 0.41))
        base.box("white", (sx * 0.27, 0.183, 0.64), (0.035, 0.03, 0.41))
        base.box("white", (sx * 0.27, 0.183, 0.70), (0.24, 0.03, 0.035))
    base.box("white", (0, 0.195, 1.30), (0.32, 0.03, 0.40))  # attic loading hatch
    base.box("hose_green", (0, 0.186, 1.30), (0.25, 0.03, 0.33))
    base.box("white", (0, 0.182, 1.30), (0.025, 0.03, 0.33))
    base.box("brick", (0, 0.70, 0.54), (1.04, 0.28, 0.92))  # a slice of the house behind
    front_prism(base, "roof_slate", [(-0.58, 0.98), (0.58, 0.98), (0, 1.56)], 0.28, y=0.70)
    base.box("wood_dark", (0, -0.25, 1.62), (0.12, 1.14, 0.14))  # the hoisting beam
    base.box("grey_dark", (0, -0.64, 1.53), (0.05, 0.10, 0.10))
    base.rod("steel", (-0.06, -0.64, 1.49), (0.06, -0.64, 1.49), 0.085, segs=8)
    base.build(root)

    hook = (0, -0.64, 1.46)
    piano = Part("piano", origin=hook).at(hook, rot=(0, 9, 0))  # swings from the hook
    piano.rod("rope", (0, 0, 0.02), (0, 0, -0.20), 0.024, segs=5)
    piano.ball("rope", (0, 0, -0.20), r=0.055, sub=1)
    for sx in (-1, 1):  # sling
        piano.rod("rope", (0, 0, -0.20), (sx * 0.445, 0.02, -0.34), 0.022, segs=4)
        piano.rod("rope", (sx * 0.445, 0.02, -0.34), (sx * 0.445, 0.02, -1.02), 0.022, segs=4)
    piano.rod("rope", (-0.445, 0.02, -1.02), (0.445, 0.02, -1.02), 0.022, segs=4)
    piano.box("black", (0, 0.02, -0.69), (0.84, 0.30, 0.62))
    piano.box("bike_black", (0, 0.02, -0.36), (0.88, 0.34, 0.05))
    piano.box("bike_black", (0, -0.21, -0.72), (0.84, 0.19, 0.07))  # key bed
    piano.box("white", (0, -0.225, -0.676), (0.76, 0.14, 0.025))
    for k in range(10):
        if k % 5 in (2, 4):
            continue
        piano.box("black", (-0.315 + 0.07 * k, -0.19, -0.655), (0.04, 0.075, 0.03))
    piano.box("grey_dark", (0, -0.133, -0.52), (0.64, 0.012, 0.20))  # front panel and sheet music
    piano.box("paper", (0, -0.142, -0.55), (0.24, 0.012, 0.17), rot=(-8, 0, 0))
    for sx in (-1, 1):
        piano.box("bike_black", (sx * 0.375, -0.265, -0.875), (0.07, 0.07, 0.25))
        piano.box("gold", (sx * 0.06, -0.17, -0.985), (0.05, 0.09, 0.02))
    piano.build(root)


def balcony_oma(root):
    base = Part("base")
    tp.cobble_base(base, 0.98)
    base.box("brick", (0, 0.56, 1.00), (1.30, 0.22, 1.84))  # the house front
    base.box("white", (0, 0.56, 1.95), (1.40, 0.30, 0.07))
    base.box("white", (0, 0.44, 1.08), (0.76, 0.03, 1.38))  # balcony doors
    base.box("glass", (0, 0.432, 1.08), (0.62, 0.03, 1.24))
    base.box("white", (0, 0.428, 1.08), (0.04, 0.03, 1.24))
    for z in (0.86, 1.36):
        base.box("white", (0, 0.428, z), (0.62, 0.03, 0.035))
    base.box("white", (0, 0.12, 0.35), (1.34, 0.66, 0.10))  # balcony slab on scroll brackets
    for sx in (-1, 1):
        side_prism(base, "white", [(0.45, 0.31), (-0.13, 0.31), (-0.13, 0.25), (0.28, 0.09), (0.45, 0.09)], 0.10,
                   x=sx * 0.48)
    rail = "bike_black"
    for k in range(7):
        base.box(rail, (-0.60 + 0.20 * k, -0.18, 0.62), (0.03, 0.03, 0.44))
    for sx in (-1, 1):
        for y in (0.02, 0.22):
            base.box(rail, (sx * 0.60, y, 0.62), (0.03, 0.03, 0.44))
        for z in (0.45, 0.83):
            base.box(rail, (sx * 0.60, 0.13, z), (0.045, 0.64, 0.04))
    for z in (0.45, 0.83):
        base.box(rail, (0, -0.18, z), (1.245, 0.045, 0.04))
    base.build(root)

    oma = Part("oma", origin=(0, 0.06, 0.40)).at((0, 0.06, 0))  # she leans, sweeps and pours
    for sx in (-1, 1):
        oma.ball("sash_pink", (sx * 0.15, -0.14, 0.45), scale=(0.11, 0.20, 0.07), sub=1)  # slippers
    oma.rod("oma_dress", (0, 0, 0.42), (0, 0, 1.14), 0.44, 0.30, segs=10, flat=0.8)
    oma.rod("oma_dress", (0, 0, 1.14), (0, 0, 1.21), 0.30, 0.16, segs=10, flat=0.8)
    oma.box("white", (0, -0.312, 0.72), (0.38, 0.03, 0.52), rot=(-9, 0, 0))  # apron
    oma.rod("white", (0, 0, 0.97), (0, 0, 1.03), 0.342, 0.330, segs=10, flat=0.8)
    oma.rod("white", (0, 0, 1.17), (0, 0, 1.24), 0.21, 0.16, segs=8, flat=0.85)  # collar
    oma.rod("skin", (0, 0, 1.20), (0, 0, 1.30), 0.11, segs=6)
    c, r = (0, -0.02, 1.50), 0.34
    oma.ball("skin", c, r=r, sub=3)
    oma.ball("oma_hair", (0, 0.04, 1.58), scale=(0.365, 0.355, 0.30))
    oma.ball("oma_hair", (0, 0.07, 1.90), r=0.15, sub=1)  # bun
    for sx in (-1, 1):
        ex, ey, ez = tp.front(c, r, sx * 0.13, 0.04)
        oma.ball("black", (ex, ey, ez), r=0.045, sub=1)
        ring = [(ex + 0.09 * math.cos(a), ey - 0.02, ez + 0.09 * math.sin(a)) for a in tp.circle(8)]
        oma.tube("gold", ring, 0.014, segs=4, smooth=1)  # spectacles
        x, y, z = tp.front(c, r, sx * 0.135, 0.16, 0.012)
        oma.box("oma_hair", (x, y, z), (0.14, 0.04, 0.035), rot=(0, sx * -20, 0))  # not amused
        oma.ball("sunburn", tp.front(c, r, sx * 0.24, -0.08, -0.02), scale=(0.07, 0.04, 0.05), sub=1)
    oma.box("gold", (0, c[1] - 0.335, 1.55), (0.09, 0.02, 0.02))
    oma.ball("skin_shade", tp.front(c, r, 0, -0.03, 0.01), r=0.055, sub=1)
    tp.smile(oma, "mouth", c, r, -0.13, w=0.10)
    # right arm: the broom, held like a halberd
    oma.tube("oma_dress", [(-0.26, 0, 1.12), (-0.50, -0.10, 1.00), (-0.56, -0.28, 1.16)], 0.09, segs=6, smooth=2,
             tip=("skin", 0.45))
    hand = (-0.57, -0.30, 1.21)
    oma.ball("skin", hand, r=0.10, sub=1)
    oma.frame = bm._xf((0, 0.06, 0)) @ bm._xf(hand, rot=(4, -25, 0))
    oma.rod("wood", (0, 0, -0.30), (0, 0, 0.66), 0.03, segs=5)
    oma.rod("awning_red", (0, 0, 0.60), (0, 0, 0.70), 0.085, 0.10, segs=6)
    front_prism(oma, "broom_straw", [(-0.08, 0.68), (0.08, 0.68), (0.28, 1.08), (-0.28, 1.08)], 0.15)
    # left arm: a full bucket, already tipping
    oma.at((0, 0.06, 0))
    oma.tube("oma_dress", [(0.26, 0, 1.12), (0.54, -0.08, 1.08), (0.62, -0.30, 1.26)], 0.09, segs=6, smooth=2,
             tip=("skin", 0.45))
    grip = (0.63, -0.33, 1.32)
    oma.ball("skin", grip, r=0.10, sub=1)
    oma.frame = bm._xf((0, 0.06, 0)) @ bm._xf(grip, rot=(32, 0, 0))
    oma.rod("bucket_teal", (0, 0, -0.44), (0, 0, -0.10), 0.16, 0.23, segs=10)
    oma.rod("white", (0, 0, -0.12), (0, 0, -0.085), 0.24, segs=10)
    oma.rod("water", (0, 0, -0.085), (0, 0, -0.07), 0.205, segs=10)
    oma.ball("water", (0, -0.13, -0.06), scale=(0.11, 0.09, 0.07), sub=1)
    oma.tube("grey_dark", [(-0.23, 0, -0.10), (-0.16, 0, 0.0), (0, 0, 0.03), (0.16, 0, 0.0), (0.23, 0, -0.10)],
             0.016, segs=4, smooth=2)
    oma.build(root)


def frites_stand(root):
    base = Part("base")
    tp.cobble_base(base, 0.95)
    base.box("hose_green", (0, 0.15, 0.39), (1.10, 0.70, 0.62))  # kiosk
    base.box("party_yellow", (0, 0.13, 0.74), (1.26, 0.86, 0.08))
    base.box("grey_dark", (0, -0.205, 0.46), (0.64, 0.02, 0.26))  # serving hatch
    base.box("white", (0, -0.27, 0.31), (0.78, 0.16, 0.045))
    for i in range(4):
        base.box(("party_yellow", "white")[i % 2], (-0.30 + 0.20 * i, -0.33, 0.65), (0.20, 0.30, 0.035), rot=(24, 0, 0))
    for sx in (-1, 1):
        base.box("white", (sx * 0.555, 0.15, 0.40), (0.012, 0.50, 0.38))  # side panels
    base.rod("grey_dark", (0, 0.12, 0.78), (0, 0.12, 0.91), 0.21, 0.26, segs=10)  # cone holder
    for x, y, s, sub in ((0.05, -0.64, (0.40, 0.23, 0.04), 2), (-0.36, -0.66, (0.18, 0.13, 0.035), 1),
                         (0.42, -0.52, (0.15, 0.12, 0.03), 1)):
        base.ball("mayo", (x, y, 0.085), scale=s, sub=sub)  # mayonnaise on the street
    base.box("frites", (0.12, -0.66, 0.16), (0.11, 0.38, 0.11), rot=(0, 0, 58))  # casualties
    base.box("frites_dark", (-0.14, -0.58, 0.15), (0.11, 0.32, 0.11), rot=(0, 0, -24))
    base.build(root)

    foot = (0, 0.12, 0.82)
    cone = Part("cone", origin=foot)  # wobble / spin this
    tilt = bm._xf(foot, rot=(9, 0, 0))
    cone.frame = tilt
    h, r = 1.0, 0.58
    cone.rod("paper", (0, 0, 0), (0, 0, h), 0.07, r, segs=10)
    for z0, z1 in ((0.30, 0.41), (0.60, 0.75)):  # red stripes
        cone.rod("awning_red", (0, 0, z0), (0, 0, z1), 0.07 + (r - 0.07) * z0 / h + 0.006,
                 0.07 + (r - 0.07) * z1 / h + 0.006, segs=10)
    cone.rod("frites_dark", (0, 0, h - 0.03), (0, 0, h + 0.01), r - 0.03, segs=10)
    fries = [(0.0, 0, 0.74, 0), (0.22, 50, 0.66, 12), (0.24, 120, 0.58, 14), (0.23, 190, 0.70, 12),
             (0.25, 250, 0.56, 16), (0.22, 315, 0.64, 14), (0.43, 15, 0.48, 22), (0.43, 80, 0.56, 20),
             (0.44, 150, 0.46, 24), (0.42, 215, 0.60, 20), (0.43, 280, 0.50, 24), (0.43, 335, 0.54, 22)]
    for k, (rho, deg, length, lean) in enumerate(fries):
        a = math.radians(deg)
        cone.frame = tilt @ bm._xf((rho * math.cos(a), rho * math.sin(a), h + 0.06),
                                   rot=(-lean * math.sin(a), lean * math.cos(a), 31 * k))
        cone.box("frites" if k % 3 else "frites_dark", (0, 0, 0), (0.135, 0.135, length))
    cone.frame = tilt
    cone.ball("mayo", (-0.14, -0.34, h + 0.13), scale=(0.23, 0.19, 0.12))  # a good dollop
    cone.ball("mayo", (-0.14, -0.34, h + 0.22), scale=(0.13, 0.11, 0.08), sub=1)
    cone.tube("mayo", [(-0.10, -0.48, h + 0.08), (-0.10, -0.585, h - 0.04), (-0.10, -0.50, h - 0.22)],
              [0.075, 0.06, 0.045], segs=6, smooth=2)
    cone.ball("mayo", (-0.10, -0.50, h - 0.23), r=0.065, sub=1)
    cone.frame = tilt @ bm._xf((0.30, 0.16, h - 0.16), rot=(-8, 24, -20))  # the little fork, not so little
    cone.box("shirt_teal", (0, 0, 0.28), (0.085, 0.035, 0.56))
    cone.box("shirt_teal", (0, 0, 0.59), (0.17, 0.035, 0.11))
    for sx in (-1, 1):
        cone.box("shirt_teal", (sx * 0.062, 0, 0.71), (0.046, 0.035, 0.17))
    cone.build(root)


def drop_dispenser(root):
    base = Part("base")
    tp.cobble_base(base, 0.90)
    base.rod("drop_red", (0, 0, 0.08), (0, 0, 0.21), 0.48, 0.38, segs=12)
    base.rod("drop_red", (0, 0, 0.21), (0, 0, 0.66), 0.13, segs=8)
    lathe(base, "drop_red", (0, 0, 0), [(0.60, 0.26), (0.68, 0.43), (0.92, 0.43), (1.00, 0.34)], segs=12)
    base.box("steel", (0, -0.42, 0.82), (0.34, 0.04, 0.22))  # coin mechanism
    base.rod("grey_dark", (0, -0.43, 0.83), (0, -0.50, 0.83), 0.075, segs=8)
    base.box("black", (0, -0.52, 0.83), (0.24, 0.045, 0.06), rot=(0, 35, 0))
    base.box("steel", (0, -0.40, 0.655), (0.26, 0.14, 0.10))  # chute
    base.box("black", (0, -0.472, 0.655), (0.19, 0.01, 0.065))
    spilled = ((-0.30, -0.66, 20), (0.06, -0.72, 75), (0.40, -0.60, -30), (-0.58, -0.40, 50))
    for x, y, yaw in spilled:
        base.prism("black", [(0.12, 0), (0, 0.075), (-0.12, 0), (0, -0.075)], 0.07, loc=(x, y, 0.115), rot=(0, 0, yaw))
    base.build(root)

    centre, rad = Vector((0, 0, 1.50)), 0.56
    globe = Part("globe", origin=(0, 0, 0.98))  # rattle it
    globe.ball("glass", centre, r=rad, sub=3)
    level, rf = 0.36, rad + 0.006  # filled to here (fraction of the radius above the middle)
    heights = [-rf * math.cos(math.radians(t)) for t in (12, 30, 50, 70, 90)] + [rf * level * 0.5, rf * level]
    lathe(globe, "drop_fill", centre, [(-rf + 0.002, 0.02)] + [(hh, math.sqrt(rf * rf - hh * hh)) for hh in heights],
          segs=14)
    rng, n = random.Random(11), 112
    for k in range(n):
        zn = -0.93 + (level + 0.10 + 0.93) * (k + 0.5) / n
        a = k * 2.399963 + rng.uniform(-0.2, 0.2)
        d = Vector((math.sqrt(1 - zn * zn) * math.cos(a), math.sqrt(1 - zn * zn) * math.sin(a), zn))
        globe.frame = (Matrix.Translation(centre + d * (rad - 0.012))
                       @ Vector((0, 0, 1)).rotation_difference(d).to_matrix().to_4x4()
                       @ Matrix.Rotation(rng.uniform(0, math.tau), 4, "Z"))
        mat = "drop_shine" if k % 6 == 3 else "black"
        if k % 3 == 0:  # salmiak diamond
            globe.prism(mat, [(0.125, 0), (0, 0.075), (-0.125, 0), (0, -0.075)], 0.07)
        elif k % 3 == 1:  # coin
            globe.rod(mat, (0, 0, -0.035), (0, 0, 0.035), 0.08, segs=6)
        else:  # block
            globe.box(mat, (0, 0, 0), (0.13, 0.12, 0.07))
    d = Vector((-0.38, -0.50, 0.78)).normalized()  # glint
    globe.frame = Matrix.Translation(centre + d * rad) @ Vector((0, 0, 1)).rotation_difference(d).to_matrix().to_4x4()
    globe.ball("white", (0, 0, 0), scale=(0.13, 0.055, 0.02), rot=(0, 0, 40), sub=1)
    globe.at()
    globe.rod("drop_red", (0, 0, 0.96), (0, 0, 1.06), 0.40, 0.30, segs=12)
    globe.rod("drop_red", (0, 0, 1.955), (0, 0, 2.09), 0.34, 0.22, segs=12)
    globe.ball("drop_red", (0, 0, 2.11), r=0.085, sub=1)
    globe.build(root)


def tulip_bed(root):
    base = Part("base")
    tp.cobble_base(base, 1.0)
    base.box("wood", (0, 0, 0.28), (1.36, 0.80, 0.40))  # plank planter
    base.box("wood_dark", (0, 0, 0.28), (1.368, 0.808, 0.022))
    for sx in (-1, 1):
        for sy in (-1, 1):
            base.box("wood_dark", (sx * 0.665, sy * 0.385, 0.31), (0.10, 0.10, 0.46))
        base.box("wood_dark", (sx * 0.665, 0, 0.50), (0.07, 0.72, 0.05))
        base.box("wood_dark", (0, sx * 0.385, 0.50), (1.26, 0.07, 0.05))
    base.box("soil", (0, 0, 0.475), (1.28, 0.72, 0.04))
    base.build(root)

    tulips = Part("tulips", origin=(0, 0, 0.48))  # sway these
    rng = random.Random(5)
    colours = ("awning_red", "party_yellow", "sash_pink", "bag_purple")
    for j, row_y in enumerate((-0.25, 0.0, 0.25)):
        for i in range(5):
            x = -0.50 + 0.25 * i + rng.uniform(-0.03, 0.03) + (0.06 if j == 1 else 0)
            y = row_y + rng.uniform(-0.03, 0.03)
            top = 1.20 + 0.19 * j + rng.uniform(-0.07, 0.09)
            lean_x, lean_y = (x * 0.22 + rng.uniform(-0.04, 0.04)), (-0.10 + 0.08 * j + rng.uniform(-0.03, 0.03))
            hx, hy = x + lean_x, y + lean_y
            tulips.at()
            tulips.tube("hose_green", [(x, y, 0.48), (x + lean_x * 0.25, y + lean_y * 0.25, 0.48 + (top - 0.48) * 0.55),
                                       (hx, hy, top + 0.03)], 0.024, segs=4, smooth=2)
            for s in (-1, 1):  # leaves
                tulips.at((x + s * 0.02, y, 0.48), rot=(16 + 10 * rng.random(), 0, s * 90 + rng.uniform(-35, 35)))
                tulips.prism("leaf_green", [(-0.055, 0), (0.055, 0), (0.08, 0.30), (0.0, 0.50 + 0.12 * j),
                                            (-0.07, 0.32)], 0.02, rot=(90, 0, 0))
            tulips.at((hx, hy, top), rot=(-math.degrees(lean_y) * 0.8, math.degrees(lean_x) * 0.8, 40 * i))
            mat = colours[(i + 2 * j + (i * j) % 2) % 4]
            lathe(tulips, mat, (0, 0, 0), [(0, 0.05), (0.07, 0.13), (0.20, 0.145), (0.30, 0.11)], segs=6)
            for k in range(3):  # petal tips
                a = math.radians(120 * k)
                tulips.rod(mat, (0.075 * math.cos(a), 0.075 * math.sin(a), 0.27),
                           (0.105 * math.cos(a), 0.105 * math.sin(a), 0.40), 0.065, 0.0, segs=4)
    tulips.at()
    tulips.build(root)


# name: (builder, uniform scale, display name, role, role colour, sheet pose: hover height and yaw in degrees)
TOWER = tp.TOWER
MODELS = {
    "clog_cannon": (clog_cannon, 1.06, "CLOG CANNON", "TOWER", TOWER, 0.0, 40),
    "snack_wall": (snack_wall, 0.90, "SNACK WALL", "TOWER", TOWER, 0.0, 0),
    "bitterballen_mortar": (bitterballen_mortar, 1.04, "BITTERBALLEN MORTAR", "TOWER", TOWER, 0.0, 20),
    "gouda_roller": (gouda_roller, 1.04, "GOUDA ROLLER", "TOWER", TOWER, 0.0, 40),
    "hoist_beam": (hoist_beam, 1.02, "HOIST BEAM", "TOWER", TOWER, 0.0, 25),
    "balcony_oma": (balcony_oma, 0.90, "BALCONY OMA", "TOWER", TOWER, 0.0, 0),
    "frites_stand": (frites_stand, 0.85, "FRITES STAND", "TOWER", TOWER, 0.0, 0),
    "drop_dispenser": (drop_dispenser, 0.90, "DROP DISPENSER", "TOWER", TOWER, 0.0, 0),
    "tulip_bed": (tulip_bed, 0.96, "TULIP BED", "TOWER", TOWER, 0.0, 0),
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
    print(f"{name:24s} {tris:5d} tris  {os.path.getsize(path) / 1024:6.1f} KB  "
          f"w {hi[0] - lo[0]:.2f}  d {hi[1] - lo[1]:.2f}  h {hi[2]:.2f}  [{parts}]")
    if tris > 3000:
        print(f"  WARNING: {name} is over the 3k triangle budget")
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
            print(f"{name:24s} MISSING")
            ok = False
            continue
        bpy.ops.wm.read_factory_settings(use_empty=True)
        blo, bhi = tp.blender_bounds(build_model(name))
        lo, hi, tris, clean, flat, root_at_origin = tp.glb_stats(path)
        # Blender (x, y, z) -> glTF (x, z, -y): Blender's -Y front must come out as glTF +Z
        want_lo, want_hi = (blo[0], blo[2], -bhi[1]), (bhi[0], bhi[2], -blo[1])
        axes = all(abs(lo[i] - want_lo[i]) < 2e-3 and abs(hi[i] - want_hi[i]) < 2e-3 for i in range(3))
        grounded = abs(lo[1]) < 0.03
        height = 1.8 <= hi[1] <= 2.2
        good = axes and grounded and clean and flat and root_at_origin and tris <= 3000 and height
        ok = ok and good
        print(f"{name:24s} {tris:5d} tris  height(+Y) {hi[1]:.2f}  width(X) {hi[0] - lo[0]:.2f}  "
              f"z {lo[2]:+.2f}..{hi[2]:+.2f}  minY {lo[1]:+.3f}  axes={'ok' if axes else 'BAD'} "
              f"no-rot/scale={'ok' if clean else 'BAD'} flat-materials={'ok' if flat else 'BAD'} "
              f"{'OK' if good else 'FAIL'}")
    print("check:", "all conventions hold" if ok else "FAILED")
    return ok


# --------------------------------------------------------------------------
# Contact sheet (3x3) and sprites: tourist.py's layout on render_sheet's rig
# --------------------------------------------------------------------------

SHEET_SIZE, SPRITE_SIZE = (2400, 1600), 256
FRAME_W, COLUMN_X, INK = tp.FRAME_W, tp.COLUMN_X, tp.INK
TITLE_SIZE, NAME_SIZE, ROLE_SIZE = tp.TITLE_SIZE, tp.NAME_SIZE, tp.ROLE_SIZE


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
    ap.add_argument("--preview", metavar="DIR", help="write a half-size sheet and 512px sprites to DIR, not assets/")
    args = ap.parse_args()
    if args.command in ("all", "build"):
        build(args.names)
    if args.command in ("all", "check"):
        if not check() and args.command == "check":
            sys.exit(1)
    if args.command in ("all", "render"):
        kw = dict(sheet_samples=args.samples, sprite_samples=args.sprite_samples, sheet=not args.sprites_only,
                  sprites=not args.sheet_only, names=args.names)
        if args.preview:
            os.makedirs(args.preview, exist_ok=True)
            kw.update(sheet_path=os.path.join(args.preview, "sheet.png"), sprite_dir=args.preview, sprite_size=512,
                      sheet_size=(1200, 800))
        render(**kw)


if __name__ == "__main__":
    main()
