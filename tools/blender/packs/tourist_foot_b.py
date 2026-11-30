#!/usr/bin/env python3
"""Character pack "Tourist Season", batch "foot b": more visitors on foot, and in the air.

    python tools/blender/packs/tourist_foot_b.py                 # build + check + render everything
    python tools/blender/packs/tourist_foot_b.py build [name..]  # -> assets/models/tourist/<name>.glb
    python tools/blender/packs/tourist_foot_b.py check           # verify the exported .glb conventions
    python tools/blender/packs/tourist_foot_b.py render          # -> assets/renders/sheet_tourist_foot_b.png
                                                                 #    assets/sprites/tourist/<name>.png

Same style, conventions and render rig as packs/tourist.py (which this imports): Blender +Z up,
models face -Y, origin on the ground under the centre; exported +Y up, facing +Z. The two flyers
carry their own hover height: origin on the ground, the model about 1.0 above it.
"""
import argparse
import math
import os
import sys
import time

import bpy  # must come first: it registers bmesh/mathutils
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tourist as tp  # noqa: E402  (registers the pack's shared colours)

bm, rs, Part = tp.bm, tp.rs, tp.Part
front, circle, smile = tp.front, tp.circle, tp.smile
MODEL_DIR, SPRITE_DIR = tp.MODEL_DIR, tp.SPRITE_DIR
SHEET_PATH = os.path.join(bm.ROOT, "assets", "renders", "sheet_tourist_foot_b.png")
TITLE = "TOURIST SEASON: VISITORS ON FOOT (2) AND IN THE AIR"

# Extra flat colours for this batch (same tuple layout as build_models.MATERIALS).
bm.MATERIALS.update({
    "coat_tan": ("#C9984E", 0.75, 0.0, 0.0),
    "clog_yellow": ("#FFD21F", 0.45, 0.0, 0.0),
    "clog_shade": ("#D89B0C", 0.5, 0.0, 0.0),
    "statue_silver": ("#C9D1DB", 0.32, 0.5, 0.0),
    "statue_dark": ("#8A94A3", 0.35, 0.5, 0.0),
    "plinth_stone": ("#DAD4C7", 0.8, 0.0, 0.0),
    "orange_deep": ("#DE5A12", 0.6, 0.0, 0.0),
    "crown_gold": ("#FFC531", 0.25, 0.0, 0.0),
    "heron_grey": ("#93A2B5", 0.7, 0.0, 0.0),
    "heron_dark": ("#5F6E84", 0.7, 0.0, 0.0),
    "heron_leg": ("#D8A63A", 0.6, 0.0, 0.0),
    "pigeon_grey": ("#97A2B2", 0.7, 0.0, 0.0),
    "pigeon_light": ("#BDC6D1", 0.7, 0.0, 0.0),
    "pigeon_dark": ("#566379", 0.7, 0.0, 0.0),
    "sheen_green": ("#2FA67E", 0.4, 0.0, 0.0),
})


# --------------------------------------------------------------------------
# Shared bits (people use the proportions of tourist.walker_stag_party)
# --------------------------------------------------------------------------

def legs(p, shoe, trouser, hip=0.88):
    for sx in (-1, 1):
        p.ball(shoe, (sx * 0.18, -0.09, 0.07), scale=(0.13, 0.25, 0.08))
        p.rod(trouser, (sx * 0.18, 0, 0.08), (sx * 0.16, 0, hip), 0.115, 0.17, segs=8)


def torso(p, mat, z0=0.84, z1=1.34, r0=0.37, r1=0.35, flat=0.75, neck="skin"):
    p.rod(mat, (0, 0, z0), (0, 0, z1), r0, r1, segs=10, flat=flat)
    p.rod(mat, (0, 0, z1), (0, 0, z1 + 0.06), r1, 0.16, segs=10, flat=flat)
    if neck:
        p.rod(neck, (0, 0, z1 + 0.02), (0, 0, z1 + 0.14), 0.12, segs=8)


def face(p, c, r, skin="skin", eyes="dot", cheeks="sunburn", nose="sunburn", ears=True, eye_dz=0.04):
    """Head ball with the pack's face: dot eyes, rosy cheeks, button nose."""
    p.ball(skin, c, r=r, sub=3)
    for sx in (-1, 1):
        if eyes == "dot":
            p.ball("black", front(c, r, sx * 0.135, eye_dz), r=0.048, sub=1)
        elif eyes == "shut":
            x, y, z = front(c, r, sx * 0.135, eye_dz + 0.01)
            p.box("black", (x, y, z), (0.13, 0.04, 0.04), rot=(0, sx * 18, 0))
        if cheeks:
            p.ball(cheeks, front(c, r, sx * 0.23, -0.06, -0.02), scale=(0.075, 0.04, 0.055), sub=1)
        if ears:
            p.ball(skin, (c[0] + sx * r, c[1] + 0.02, c[2] - 0.02), r=0.085, sub=1)
    if nose:
        p.ball(nose, front(c, r, 0, -0.02, 0.01), r=0.06, sub=1)


def brows(p, mat, c, r, tilt, dz=0.15, lift=(0.0, 0.0)):
    """Eyebrow bars. tilt > 0 droops the outer ends (worried), < 0 raises them (cross)."""
    for sx, up in zip((-1, 1), lift):
        x, y, z = front(c, r, sx * 0.135, dz, 0.01)
        p.box(mat, (x, y, z + up), (0.14, 0.04, 0.035), rot=(0, sx * tilt, 0))


def mini_windmill(p, x, y, z, h=0.30, spin=22):
    p.rod("white", (x, y, z), (x, y, z + h), 0.10, 0.065, segs=6)
    p.rod("delft_blue", (x, y, z + h), (x, y, z + h + 0.10), 0.09, 0.02, segs=6)
    hub = (x, y - 0.11, z + h - 0.02)
    p.rod("grey_dark", (x, y - 0.04, z + h - 0.02), hub, 0.025, segs=4)
    for a in (spin, spin + 90):
        p.box("awning_red", hub, (0.46, 0.025, 0.08), rot=(0, a, 0))
    p.ball("gold", (hub[0], hub[1] - 0.02, hub[2]), r=0.04, sub=1)


# --------------------------------------------------------------------------
# Visitors on foot
# --------------------------------------------------------------------------

def souvenir_hawker(root):
    body = Part("body")
    legs(body, "brown", "trouser_navy")
    body.rod("coat_tan", (0, 0.15, 0.40), (0, 0.15, 1.36), 0.47, 0.38, segs=10, flat=0.48)  # coat, hanging behind
    torso(body, "white")
    body.rod("coat_tan", (0, 0.06, 1.33), (0, 0.06, 1.46), 0.37, 0.21, segs=10, flat=0.7)  # collar
    trinkets = ((0.50, 1.10, "delft_blue"), (0.74, 1.08, "party_yellow"), (0.50, 0.82, "white"),
                (0.74, 0.80, "umbrella_green"), (0.62, 0.60, "party_yellow"))
    for sx in (-1, 1):  # the coat held wide open: red lining hung with keyrings
        body.at((0, 0, 0), rot=(0, 0, sx * -20))
        body.prism("coat_tan", [(sx * 0.26, 1.38), (sx * 1.02, 1.30), (sx * 0.94, 0.42), (sx * 0.30, 0.40)], 0.05,
                   loc=(0, 0.10, 0), rot=(90, 0, 0))
        body.prism("awning_red", [(sx * 0.34, 1.30), (sx * 0.95, 1.23), (sx * 0.88, 0.49), (sx * 0.37, 0.47)], 0.03,
                   loc=(0, 0.065, 0), rot=(90, 0, 0))
        for x, z, mat in trinkets:
            body.rod("gold", (sx * x, 0.04, z + 0.02), (sx * x, 0.03, z - 0.10), 0.016, segs=4)
            body.ball(mat, (sx * x, 0.02, z - 0.14), r=0.065, sub=1)
        body.at()
        body.tube("coat_tan", [(sx * 0.34, 0, 1.28), (sx * 0.68, -0.10, 1.38), (sx * 0.97, -0.25, 1.33)], 0.10,
                  segs=6, smooth=2)
        body.ball("skin", (sx * 1.00, -0.27, 1.31), r=0.115)
    body.build(root)

    tray = Part("tray", origin=(0, -0.30, 1.00))  # neck tray of souvenirs
    tray.box("wood", (0, -0.62, 0.99), (1.06, 0.56, 0.06))
    for y in (-0.90, -0.34):
        tray.box("delft_blue", (0, y, 1.005), (1.12, 0.05, 0.10))
    for sx in (-1, 1):
        tray.box("delft_blue", (sx * 0.535, -0.62, 1.005), (0.05, 0.56, 0.10))
        tray.rod("awning_red", (sx * 0.47, -0.37, 1.04), (sx * 0.13, -0.10, 1.42), 0.03, segs=5)  # neck strap
        mini_windmill(tray, sx * 0.30, -0.52, 1.02, spin=22 + sx * 12)
        for x in (0.19, 0.39):  # tiny clogs, in pairs
            tray.ball("clog_yellow", (sx * x, -0.78, 1.08), scale=(0.075, 0.13, 0.06), sub=1)
            tray.ball("clog_yellow", (sx * x, -0.90, 1.11), r=0.04, sub=1)
    for x, y, mat, up in ((-0.07, -0.44, "sash_pink", 0.04), (0.07, -0.46, "awning_red", 0.0),
                          (0.0, -0.55, "party_yellow", -0.04)):  # tulips
        tray.rod("hose_green", (x, y, 1.02), (x, y, 1.26 + up), 0.02, segs=4)
        tray.rod(mat, (x, y, 1.24 + up), (x, y, 1.39 + up), 0.04, 0.08, segs=6)
    tray.rod("white", (0, -0.78, 1.02), (0, -0.78, 1.07), 0.09, 0.08, segs=8)  # snow globe
    tray.ball("water", (0, -0.78, 1.14), r=0.095, sub=1)
    tray.build(root)

    head = Part("head", origin=(0, 0, 1.42))
    c, r = (0, -0.02, 1.70), 0.34
    face(head, c, r)
    head.ball("hair_brown", (0, 0.07, 1.66), scale=(0.35, 0.33, 0.36))
    brows(head, "hair_brown", c, r, -12, lift=(0.0, 0.035))  # one eyebrow cocked: "special price"
    for sx in (-1, 1):
        head.ball("hair_brown", front(c, r, sx * 0.085, -0.085, 0.012), scale=(0.10, 0.035, 0.045),
                  rot=(0, sx * 14, 0), sub=1)  # moustache
    smile(head, "mouth", c, r, -0.13, w=0.13, teeth=True)
    head.at(c, rot=(-8, 0, 0))  # flat cap
    head.ball("umbrella_green", (0, -0.02, 0.25), scale=(0.37, 0.40, 0.15))
    head.box("umbrella_green", (0, -0.40, 0.21), (0.44, 0.22, 0.045))
    head.ball("umbrella_green", (0, -0.02, 0.40), r=0.045, sub=1)
    head.build(root)


def key_box_hunter(root):
    body = Part("body")
    legs(body, "white", "trouser_navy")
    torso(body, "lanyard_blue")
    body.ball("lanyard_blue", (0, 0.20, 1.40), scale=(0.27, 0.17, 0.13))  # hood
    for sx in (-1, 1):
        body.rod("white", (sx * 0.07, -0.265, 1.34), (sx * 0.08, -0.285, 1.10), 0.02, segs=4)  # drawstrings
    body.box("bag_purple", (0, 0.36, 1.10), (0.52, 0.26, 0.58))  # backpack
    body.box("hibiscus", (0, 0.495, 1.00), (0.36, 0.04, 0.24))
    body.tube("lanyard_blue", [(-0.36, 0, 1.30), (-0.54, -0.20, 1.06), (-0.30, -0.42, 1.14)], 0.10, segs=6,
              smooth=2)  # right arm: the phone with the check-in instructions
    body.ball("skin", (-0.28, -0.46, 1.18), r=0.115)
    body.at((-0.25, -0.55, 1.34), rot=(48, 0, 8))
    body.box("black", (0, 0, 0), (0.25, 0.045, 0.44))
    body.box("water", (0, 0.024, 0), (0.21, 0.012, 0.38))
    body.at()
    body.build(root)

    bag = Part("trolley", origin=(-0.70, 0.24, 0))
    bag.box("party_yellow", (-0.70, 0.24, 0.45), (0.48, 0.32, 0.66))
    for k in (-1, 0, 1):
        bag.box("beer", (-0.70 + k * 0.14, 0.075, 0.45), (0.04, 0.02, 0.58))  # hard-shell ribs
    for sx in (-1, 1):
        bag.rod("black", (-0.70 + sx * 0.17, 0.32, 0.07), (-0.70 + sx * 0.25, 0.32, 0.07), 0.07, segs=8)
        bag.rod("steel", (-0.70 + sx * 0.13, 0.34, 0.76), (-0.70 + sx * 0.13, 0.34, 1.20), 0.024, segs=4)
    bag.rod("black", (-0.87, 0.34, 1.20), (-0.53, 0.34, 1.20), 0.042, segs=6)
    bag.box("black", (-0.70, 0.22, 0.795), (0.22, 0.07, 0.035))
    bag.build(root)

    head = Part("head", origin=(0, 0, 1.42))
    r, c0 = 0.34, (0, 0, 0)
    head.at((0, -0.05, 1.69), rot=(13, 0, 0))  # nose in the phone
    head.ball("skin", c0, r=r, sub=3)
    for sx in (-1, 1):
        head.ball("black", front(c0, r, sx * 0.135, 0.0), r=0.048, sub=1)
        x, y, z = front(c0, r, sx * 0.135, 0.06, 0.014)
        head.box("skin_shade", (x, y, z), (0.14, 0.04, 0.05))  # heavy lids
        head.ball("skin", (sx * r, 0.02, -0.02), r=0.085, sub=1)
    brows(head, "hair_brown", c0, r, 14, dz=0.125, lift=(0.03, 0.0))
    head.ball("skin_shade", front(c0, r, 0, -0.06, 0.01), r=0.055, sub=1)
    x, y, z = front(c0, r, 0.02, -0.18)
    head.box("mouth", (x, y + 0.005, z), (0.11, 0.04, 0.035), rot=(0, 12, 0))  # "it says the blue door?"
    head.ball("hair_brown", (0, 0.07, -0.04), scale=(0.35, 0.33, 0.36))
    head.ball("hibiscus", (0, 0.04, 0.20), scale=(0.34, 0.34, 0.26))  # beanie
    head.rod("sash_pink", (0, 0.04, 0.20), (0, 0.04, 0.29), 0.342, 0.32, segs=12)
    head.ball("white", (0, 0.04, 0.50), r=0.10, sub=1)
    head.build(root)

    arm = Part("arm_key", origin=(0.36, 0, 1.30))  # left arm: THE KEY, held up in triumph
    arm.tube("lanyard_blue", [(0.36, 0, 1.30), (0.64, -0.02, 1.48), (0.68, -0.08, 1.84)], 0.10, segs=6, smooth=2)
    arm.ball("skin", (0.68, -0.09, 1.91), r=0.115)
    arm.at((0.68, -0.10, 1.93), rot=(0, 22, 0))
    arm.tube("gold", [(0.16 * math.sin(a), 0, 0.21 + 0.16 * math.cos(a)) for a in circle(8)], 0.05, segs=5, smooth=2)
    arm.rod("gold", (0, 0, 0.35), (0, 0, 0.88), 0.055, segs=6)
    arm.box("gold", (0.11, 0, 0.82), (0.20, 0.08, 0.09))
    arm.box("gold", (0.09, 0, 0.67), (0.15, 0.08, 0.09))
    arm.at()
    arm.rod("rope", (0.90, -0.10, 2.05), (1.06, -0.10, 1.80), 0.022, segs=4)  # cord
    arm.at((1.06, -0.10, 1.82), rot=(0, -8, 0))  # the big tag
    arm.prism("awning_red", [(-0.10, 0), (0.10, 0), (0.20, -0.10), (0.20, -0.54), (0.15, -0.60), (-0.15, -0.60),
                             (-0.20, -0.54), (-0.20, -0.10)], 0.07, rot=(90, 0, 0))
    arm.box("white", (0, 0, -0.38), (0.28, 0.085, 0.26))
    arm.rod("steel", (0, 0.045, -0.06), (0, -0.045, -0.06), 0.04, segs=6)
    arm.build(root)


def clog_tourist(root):
    body = Part("body")
    for sx in (-1, 1):
        body.at((sx * 0.31, 0, 0), rot=(0, 0, sx * 14))  # giant clogs, toes out
        body.tube("clog_yellow", [(0, 0.36, 0.15), (0, 0.16, 0.18), (0, -0.20, 0.18), (0, -0.48, 0.21),
                                  (0, -0.63, 0.38)], [0.13, 0.20, 0.215, 0.15, 0.03], segs=8, smooth=2, flat=0.85)
        body.rod("clog_shade", (0, 0.13, 0.30), (0, 0.13, 0.375), 0.165, 0.155, segs=8)
        body.ball("awning_red", (0, -0.26, 0.345), scale=(0.09, 0.11, 0.035), sub=1)  # painted tulip
        body.rod("white", (0, 0.13, 0.34), (0, 0.13, 0.52), 0.10, segs=6)  # sock
        body.at()
        body.tube("skin", [(sx * 0.28, 0.12, 0.48), (sx * 0.47, 0.02, 0.70), (sx * 0.20, 0, 0.94)], 0.10, segs=6,
                  smooth=3)  # bowed knees
        body.rod("delft_blue", (sx * 0.34, 0.01, 0.78), (sx * 0.15, 0, 1.00), 0.165, 0.21, segs=8)
    body.rod("white", (0, 0, 0.92), (0, 0, 1.42), 0.37, 0.35, segs=10, flat=0.75)  # striped shirt
    body.rod("white", (0, 0, 1.42), (0, 0, 1.48), 0.35, 0.16, segs=10, flat=0.75)
    for z in (0.98, 1.12, 1.26):
        rad = 0.37 - (z + 0.03 - 0.92) / 0.5 * 0.02 + 0.008
        body.rod("delft_blue", (0, 0, z), (0, 0, z + 0.06), rad, rad, segs=10, flat=0.75)
    body.rod("skin", (0, 0, 1.44), (0, 0, 1.56), 0.12, segs=8)
    body.tube("white", [(0.36, 0, 1.38), (0.70, -0.02, 1.52), (1.00, -0.06, 1.44)], 0.10, segs=6, smooth=2,
              tip=("skin", 0.4))  # arms out for balance
    body.ball("skin", (1.05, -0.07, 1.43), r=0.115)
    body.tube("white", [(-0.36, 0, 1.38), (-0.68, -0.04, 1.30), (-0.92, -0.12, 1.56)], 0.10, segs=6, smooth=2,
              tip=("skin", 0.4))
    body.ball("skin", (-0.95, -0.13, 1.62), r=0.115)
    body.build(root)

    head = Part("head", origin=(0, 0, 1.50))
    c, r = (0, -0.02, 1.78), 0.34
    face(head, c, r)
    brows(head, "hair_brown", c, r, 22, dz=0.16)
    x, y, z = front(c, r, 0, -0.16)
    head.box("mouth", (x, y + 0.005, z), (0.22, 0.04, 0.10))  # gritted teeth
    head.box("white", (x, y - 0.005, z), (0.17, 0.04, 0.05))
    head.ball("water", (0.30, -0.24, 1.98), scale=(0.045, 0.045, 0.07), sub=1)  # sweat
    head.ball("water", (0.40, -0.12, 1.88), scale=(0.035, 0.035, 0.055), sub=1)
    head.ball("hair_brown", (0, 0.07, 1.74), scale=(0.35, 0.33, 0.36))
    head.at(c, rot=(-6, 0, 0))  # bucket hat
    head.rod("awning_red", (0, 0, 0.17), (0, 0, 0.23), 0.52, 0.42, segs=12)
    head.rod("awning_red", (0, 0, 0.21), (0, 0, 0.46), 0.33, 0.27, segs=12)
    head.rod("white", (0, 0, 0.23), (0, 0, 0.29), 0.335, 0.322, segs=12)
    head.build(root)


def living_statue(root):
    S, D, Z = "statue_silver", "statue_dark", 0.36

    def up(x, y, z):
        return (x, y, z + Z)

    base = Part("base")
    base.box("cobble", (0, 0, 0.04), (1.00, 1.00, 0.08))
    base.box("plinth_stone", (0, 0, 0.19), (0.84, 0.84, 0.22))
    base.box("cobble", (0, 0, 0.33), (0.96, 0.96, 0.06))
    hx, hy = 0.12, -0.92  # upturned hat for the coins
    base.rod("black", (hx, hy, 0.0), (hx, hy, 0.22), 0.17, 0.25, segs=10)
    base.rod("awning_red", (hx, hy, 0.13), (hx, hy, 0.20), 0.232, 0.258, segs=10)
    base.rod("black", (hx, hy, 0.20), (hx, hy, 0.235), 0.37, 0.37, segs=12)
    base.rod("gold", (hx, hy, 0.235), (hx, hy, 0.255), 0.22, 0.20, segs=10)
    for dx, dy, tilt in ((-0.06, 0.03, 50), (0.08, -0.05, -40), (0.02, 0.10, 70)):
        base.at((hx + dx, hy + dy, 0.27), rot=(tilt, 0, tilt))
        base.rod("gold", (0, 0, -0.012), (0, 0, 0.012), 0.065, segs=8)
    base.at()
    for dx, dy in ((-0.50, 0.16), (0.44, 0.06), (-0.34, -0.30)):
        base.rod("gold", (hx + dx, hy + dy, 0.0), (hx + dx, hy + dy, 0.022), 0.065, segs=8)
    base.build(root)

    body = Part("body")
    for sx in (-1, 1):
        body.ball(S, up(sx * 0.18, -0.09, 0.07), scale=(0.13, 0.25, 0.08))
        body.rod(S, up(sx * 0.18, 0, 0.08), up(sx * 0.16, 0, 0.60), 0.115, 0.15, segs=8)
        body.rod(D, up(0, -0.29, 1.33), up(sx * 0.15, -0.30, 1.33), 0.02, 0.075, segs=5)  # bow tie
    body.rod(S, up(0, 0, 0.46), up(0, 0, 0.90), 0.42, 0.385, segs=10, flat=0.72)  # frock coat
    torso(body, S, z0=0.86 + Z, z1=1.36 + Z, r0=0.385, r1=0.36, flat=0.74, neck=S)
    body.prism(D, [(-0.16, 0), (0.16, 0), (0, -0.40)], 0.06, loc=up(0, -0.252, 1.36), rot=(90, 0, 0))
    for z in (0.98, 0.80, 0.62):
        body.ball(D, up(0, -0.30, z), r=0.04, sub=1)
    body.tube(S, [up(-0.37, 0, 1.30), up(-0.58, -0.06, 1.08), up(-0.58, -0.26, 0.94)], 0.10, segs=6, smooth=2)
    body.ball(S, up(-0.58, -0.30, 0.93), r=0.115)
    body.rod(D, up(-0.58, -0.33, 1.02), up(-0.50, -0.40, 0.0), 0.03, segs=5)  # cane
    body.ball(S, up(-0.58, -0.33, 1.05), r=0.07, sub=1)
    body.build(root)

    head = Part("head", origin=up(0, 0, 1.42))
    c, r = up(0, -0.02, 1.70), 0.34
    face(head, c, r, skin=S, eyes=None, cheeks=None, nose=S)
    for sx in (-1, 1):  # only the eyes move: a side glance at the takings
        head.ball("white", front(c, r, sx * 0.135, 0.04, -0.012), r=0.07, sub=1)
        head.ball("black", front(c, r, sx * 0.135 + 0.028, 0.022, 0.045), r=0.036, sub=1)
        head.ball(D, front(c, r, sx * 0.10, -0.09, 0.012), scale=(0.12, 0.035, 0.045), rot=(0, sx * -16, 0), sub=1)
    brows(head, D, c, r, 0, dz=0.14)
    x, y, z = front(c, r, 0, -0.17)
    head.box(D, (x, y + 0.005, z), (0.12, 0.04, 0.03))
    head.rod(S, (c[0], c[1], c[2] + 0.22), (c[0], c[1], c[2] + 0.26), 0.47, 0.47, segs=14)  # top hat
    head.rod(S, (c[0], c[1], c[2] + 0.25), (c[0], c[1], c[2] + 0.62), 0.28, 0.31, segs=12)
    head.rod(D, (c[0], c[1], c[2] + 0.26), (c[0], c[1], c[2] + 0.35), 0.288, 0.296, segs=12)
    head.build(root)

    arm = Part("arm", origin=up(0.37, 0, 1.30))  # frozen mid-flourish
    arm.tube(S, [up(0.37, 0, 1.30), up(0.66, -0.02, 1.50), up(0.74, -0.08, 1.92)], 0.10, segs=6, smooth=2)
    arm.ball(S, up(0.75, -0.09, 2.00), r=0.115)
    arm.rod(S, up(0.75, -0.10, 2.04), up(0.80, -0.12, 2.26), 0.04, 0.035, segs=5)
    arm.build(root)


def orange_legion(root):
    body = Part("body")
    for sx in (-1, 1):
        body.ball("black", (sx * 0.18, -0.09, 0.08), scale=(0.13, 0.25, 0.09))
        body.rod("dutch_orange", (sx * 0.18, 0, 0.10), (sx * 0.18, 0, 0.46), 0.105, 0.118, segs=6)  # socks
        body.rod("skin", (sx * 0.18, 0, 0.44), (sx * 0.18, 0, 0.62), 0.10, 0.13, segs=6)
        body.rod("orange_deep", (sx * 0.17, 0, 0.54), (sx * 0.16, 0, 0.88), 0.17, 0.21, segs=8)
        body.tube("dutch_orange", [(sx * 0.36, 0, 1.30), (sx * 0.62, -0.02, 1.64), (sx * 0.66, -0.07, 2.08)], 0.10,
                  segs=6, smooth=2, tip=("skin", 0.4))  # both arms up
    torso(body, "dutch_orange")
    body.rod("white", (0, 0, 1.385), (0, 0, 1.43), 0.20, 0.15, segs=10, flat=0.75)  # collar
    body.rod("orange_deep", (0, 0, 0.84), (0, 0, 0.90), 0.378, 0.376, segs=10, flat=0.75)
    body.ball("skin", (-0.66, -0.08, 2.16), r=0.115)
    body.build(root)

    scarf = Part("scarf", origin=(0, -0.10, 2.22))  # held taut overhead
    n = 7
    for k in range(n):
        x = -0.72 + 1.44 * (k + 0.5) / n
        z = 2.22 + 0.07 * (1 - (x / 0.72) ** 2)
        slope = math.degrees(math.atan(-2 * 0.07 * x / 0.72 ** 2))
        scarf.box(("dutch_orange", "white")[k % 2], (x, -0.10, z), (1.44 / n + 0.012, 0.10, 0.28),
                  rot=(28, -slope, 0))
    scarf.box("dutch_orange", (-0.86, -0.10, 2.10), (0.25, 0.09, 0.25), rot=(28, -62, 0))  # loose end
    scarf.box("white", (-0.95, -0.10, 1.92), (0.25, 0.09, 0.16), rot=(28, -72, 0))
    for k in range(4):
        scarf.box("white", (-1.06 + 0.05 * k, -0.07 - 0.03 * k, 1.80), (0.03, 0.03, 0.14), rot=(0, 18, 0))  # fringe
    scarf.build(root)

    hand = Part("foam_hand", origin=(0.66, -0.08, 2.10)).at((0.66, -0.09, 2.00), rot=(0, 20, 0))
    f = 0.94
    outline = [(-0.20, 0), (0.20, 0), (0.26, 0.08), (0.26, 0.20), (0.40, 0.30), (0.44, 0.42), (0.36, 0.48),
               (0.26, 0.42), (0.26, 0.50), (0.20, 0.56), (0.10, 0.56), (0.10, 0.94), (0.04, 1.00), (-0.06, 1.00),
               (-0.12, 0.94), (-0.12, 0.56), (-0.20, 0.56), (-0.26, 0.50), (-0.26, 0.08)]
    hand.prism("lanyard_blue", [(x * f, z * f) for x, z in outline], 0.17, rot=(90, 0, 0))
    for x in (-0.19, 0.17, 0.03):  # creases between the curled fingers
        hand.box("delft_blue", (x * f, -0.088, 0.40 * f), (0.022, 0.02, 0.24 * f))
    hand.box("white", (0, 0, 0.05), (0.42, 0.19, 0.08))
    hand.build(root)

    head = Part("head", origin=(0, 0, 1.42))
    c, r = (0, -0.02, 1.70), 0.34
    face(head, c, r, eyes="shut", cheeks=None)
    for sx in (-1, 1):  # face paint
        for dz in (-0.045, -0.105):
            x, y, z = front(c, r, sx * 0.225, dz, 0.004)
            head.box("dutch_orange", (x, y, z), (0.11, 0.03, 0.035), rot=(0, 0, sx * -38))
    x, y, z = front(c, r, 0, -0.165)
    head.rod("mouth", (x, y + 0.03, z), (x, y - 0.012, z), 0.11, segs=8)  # roaring the chorus
    head.box("white", (x, y - 0.008, z + 0.075), (0.15, 0.03, 0.04))
    head.ball("tongue", (x, y - 0.005, z - 0.05), scale=(0.06, 0.02, 0.035), sub=1)
    head.ball("dutch_orange", (0, 0.03, 1.80), scale=(0.40, 0.39, 0.30))  # orange wig
    for k in range(8):
        a = math.radians(-22 + 224 * k / 7)
        head.ball("dutch_orange", (0.40 * math.cos(a), 0.03 + 0.37 * math.sin(a), 1.80 + 0.04 * (k % 2)), r=0.15, sub=1)
    for x, y in ((-0.20, -0.24), (0.20, -0.24), (0.0, -0.30), (-0.16, 0.10), (0.18, 0.12)):
        head.ball("dutch_orange", (x, y, 1.98 - abs(x) * 0.2), r=0.14, sub=1)
    head.build(root)


def kings_day_reveller(root):
    body = Part("body")
    legs(body, "white", "dutch_orange")
    body.rod("orange_deep", (0, 0, 0.92), (0, 0, 0.72), 0.36, 0.70, segs=12)  # tutu
    body.rod("crown_gold", (0, 0, 0.94), (0, 0, 0.82), 0.37, 0.56, segs=12)
    torso(body, "dutch_orange")
    body.tube("dutch_orange", [(0.36, 0, 1.30), (0.66, 0, 1.40), (0.76, -0.05, 1.78)], 0.10, segs=6, smooth=2,
              tip=("skin", 0.35))  # left arm waves at everyone
    body.ball("skin", (0.77, -0.06, 1.85), r=0.115)
    for dx in (-0.07, 0.0, 0.07):
        body.rod("skin", (0.77 + dx * 0.5, -0.07, 1.90), (0.77 + dx * 1.6, -0.08, 2.05), 0.032, segs=4)
    body.tube("dutch_orange", [(-0.36, 0, 1.30), (-0.72, 0.06, 1.14), (-0.44, -0.10, 0.98)], 0.10, segs=6, smooth=2,
              tip=("skin", 0.35))  # right hand on hip
    body.ball("skin", (-0.41, -0.14, 0.97), r=0.115)
    body.build(root)

    boa = Part("boa", origin=(0, 0, 1.40))  # feather boa
    ctrl = [(0.44, -0.34, 0.74), (0.34, -0.32, 1.06), (0.30, -0.14, 1.40), (0.0, 0.24, 1.46), (-0.30, -0.14, 1.40),
            (-0.30, -0.33, 1.12), (-0.16, -0.40, 0.90)]
    pts, _ = bm._spline(ctrl, [0.0] * len(ctrl), 4)
    for k, p in enumerate(pts):
        boa.ball(("sash_pink", "hibiscus")[k % 2], p, r=0.115 + 0.02 * ((k * 7) % 3), sub=1)
    boa.build(root)

    head = Part("head", origin=(0, 0, 1.42))
    c, r = (0, -0.02, 1.70), 0.34
    face(head, c, r, eyes=None)
    smile(head, "mouth", c, r, -0.11, w=0.14, teeth=True)
    head.ball("hair_brown", (0, 0.08, 1.68), scale=(0.36, 0.34, 0.37))
    head.ball("hair_brown", (0, 0.24, 1.42), scale=(0.29, 0.15, 0.28))
    for sx in (-1, 1):  # orange sunglasses
        x, y, z = front(c, r, sx * 0.145, 0.05)
        head.rod("orange_deep", (x, y + 0.03, z), (x, y - 0.025, z), 0.125, segs=10)
        head.rod("black", (x, y - 0.025, z), (x, y - 0.035, z), 0.092, segs=10)
        head.box("orange_deep", (sx * 0.315, -0.16, z), (0.03, 0.30, 0.035))
    head.box("orange_deep", (0, y - 0.005, z + 0.02), (0.10, 0.04, 0.035))
    head.at((0, -0.01, 1.93), rot=(4, 9, 0))  # inflatable crown, slightly too big
    head.tube("crown_gold", [(0.31 * math.cos(a), 0.31 * math.sin(a), 0) for a in circle(8)], 0.09, segs=6, smooth=2)
    for a in circle(5, start=math.radians(-90), closed=False):
        ca, sa = math.cos(a), math.sin(a)
        head.rod("crown_gold", (0.31 * ca, 0.31 * sa, 0.03), (0.36 * ca, 0.36 * sa, 0.44), 0.115, 0.04, segs=6)
        head.ball("orange_deep", (0.365 * ca, 0.365 * sa, 0.47), r=0.075, sub=1)
    head.rod("white", (0.20, 0.30, 0.0), (0.26, 0.40, 0.03), 0.03, segs=5)  # valve
    head.build(root)


def heron(root):
    body = Part("body")
    leg = "heron_leg"
    x = 0.07  # the standing leg
    body.tube(leg, [(x, 0.12, 0.03), (x, 0.18, 0.56), (x, 0.10, 1.06)], 0.036, segs=5, smooth=1)
    body.ball(leg, (x, 0.18, 0.56), r=0.06, sub=1)
    for ang in (-32, 0, 32):
        a = math.radians(ang)
        body.rod(leg, (x, 0.12, 0.03), (x + 0.32 * math.sin(a), 0.12 - 0.32 * math.cos(a), 0.02), 0.032, 0.016, segs=4)
    body.rod(leg, (x, 0.12, 0.03), (x, 0.28, 0.02), 0.032, 0.016, segs=4)
    x = -0.09  # the other one, tucked up
    body.tube(leg, [(x, 0.10, 1.04), (x, -0.16, 0.86), (x, 0.06, 0.70)], 0.034, segs=5, smooth=1)
    body.ball(leg, (x, -0.16, 0.86), r=0.055, sub=1)
    for ang in (-28, 0, 28):
        a = math.radians(ang)
        body.rod(leg, (x, 0.06, 0.70), (x + 0.14 * math.sin(a), 0.06 - 0.10 * math.cos(a), 0.55), 0.028, 0.012, segs=4)
    body.ball("heron_grey", (0, 0.14, 1.24), scale=(0.29, 0.50, 0.30), rot=(-28, 0, 0), sub=3)
    body.ball("white", (0, -0.17, 1.31), scale=(0.21, 0.25, 0.26), rot=(-28, 0, 0))
    body.rod("heron_dark", (0, 0.46, 1.04), (0, 0.80, 0.80), 0.15, 0.04, segs=6, flat=0.5)  # tail
    for dx in (-0.09, 0, 0.09):  # shaggy chest plumes
        body.rod("white", (dx, -0.34, 1.32), (dx * 1.4, -0.40, 1.02), 0.055, 0.01, segs=4)
    body.build(root)

    for sx, name in ((1, "wing_l"), (-1, "wing_r")):
        wing = Part(name, origin=(sx * 0.24, -0.10, 1.40))
        wing.ball("heron_dark", (sx * 0.27, 0.18, 1.22), scale=(0.075, 0.48, 0.23), rot=(-28, 0, sx * -6))
        wing.ball("black", (sx * 0.275, 0.50, 1.05), scale=(0.06, 0.21, 0.12), rot=(-28, 0, sx * -6), sub=1)
        wing.ball("black", (sx * 0.26, -0.17, 1.42), scale=(0.065, 0.11, 0.10), sub=1)
        wing.build(root)

    nh = Part("neck_head", origin=(0, -0.26, 1.42))
    nh.tube("white", [(0, -0.22, 1.40), (0, -0.60, 1.60), (0, -0.56, 1.90), (0, -0.22, 2.00), (0, -0.14, 2.20),
                      (0, -0.32, 2.34)], [0.12, 0.095, 0.08, 0.075, 0.075, 0.085], segs=8, smooth=4)
    nh.ball("white", (0, -0.38, 2.36), r=0.18, scale=(1, 1.2, 0.95), sub=3)
    for sx in (-1, 1):
        nh.tube("black", [(sx * 0.115, -0.51, 2.445), (sx * 0.14, -0.30, 2.475), (sx * 0.08, -0.10, 2.45),
                          (sx * 0.03, 0.20, 2.28)], [0.035, 0.05, 0.04, 0.008], segs=5, smooth=2)  # brow and plume
        nh.ball("party_yellow", (sx * 0.155, -0.46, 2.385), r=0.06, sub=1)
        nh.ball("black", (sx * 0.19, -0.49, 2.385), r=0.032, sub=1)
    nh.rod("beak_yellow", (0, -0.54, 2.37), (0, -1.22, 2.32), 0.09, 0.012, segs=6, flat=0.7)
    nh.rod("beak_yellow", (0, -0.54, 2.32), (0, -1.12, 2.21), 0.07, 0.012, segs=6, flat=0.6)
    nh.at((0.03, -0.90, 2.28), rot=(0, 16, -30))  # lunch
    nh.ball("herring_blue", (0, 0, 0.015), scale=(0.42, 0.10, 0.14))
    nh.ball("herring_silver", (0, 0, -0.04), scale=(0.40, 0.094, 0.115))
    nh.prism("herring_blue", [(0.36, 0), (0.64, 0.20), (0.54, 0), (0.64, -0.20)], 0.05, rot=(90, 0, 0))
    nh.ball("white", (-0.27, -0.075, 0.04), r=0.052, sub=1)
    nh.ball("black", (-0.285, -0.112, 0.04), r=0.028, sub=1)
    nh.build(root)


# --------------------------------------------------------------------------
# Visitors in the air (origin on the ground, the model about 1.0 above it)
# --------------------------------------------------------------------------

def pigeon(p, pos, yaw, roll, flap):
    base = bm._xf(pos, (0, roll, yaw))

    def frame(loc=(0, 0, 0), rot=(0, 0, 0)):
        p.frame = base @ bm._xf(loc, rot)

    frame()
    p.ball("pigeon_grey", (0, 0.04, 0), scale=(0.18, 0.27, 0.165))
    p.ball("pigeon_dark", (0, -0.25, 0.10), r=0.118)
    p.ball("sheen_green", (0, -0.175, 0.045), scale=(0.14, 0.10, 0.10), sub=1)  # shiny collar
    p.ball("bag_purple", (0, -0.115, -0.02), scale=(0.155, 0.11, 0.10), sub=1)
    p.rod("grey_dark", (0, -0.34, 0.095), (0, -0.47, 0.07), 0.036, 0.012, segs=5)
    p.ball("white", (0, -0.36, 0.125), r=0.03, sub=1)
    for sx in (-1, 1):
        p.ball("dutch_orange", (sx * 0.092, -0.30, 0.135), r=0.042, sub=1)  # the vacant stare
        p.ball("black", (sx * 0.12, -0.317, 0.135), r=0.02, sub=1)
        p.ball("hibiscus", (sx * 0.06, 0.12, -0.155), scale=(0.03, 0.055, 0.025), sub=1)
    p.prism("pigeon_dark", [(-0.08, 0.24), (0.08, 0.24), (0.16, 0.50), (-0.16, 0.50)], 0.035, loc=(0, 0, -0.01),
            rot=(-6, 0, 0))
    p.prism("black", [(-0.135, 0.43), (0.135, 0.43), (0.165, 0.51), (-0.165, 0.51)], 0.045, loc=(0, 0, -0.01),
            rot=(-6, 0, 0))
    for sx in (-1, 1):
        frame((sx * 0.13, 0.0, 0.06), (0, sx * -flap, 0))
        p.prism("pigeon_light", [(0, -0.15), (sx * 0.24, -0.20), (sx * 0.46, 0.0), (sx * 0.26, 0.15), (0, 0.18)], 0.035)
        p.prism("pigeon_dark", [(sx * 0.10, 0.02), (sx * 0.30, -0.01), (sx * 0.30, 0.035), (sx * 0.10, 0.065)], 0.045)
        p.prism("pigeon_dark", [(sx * 0.08, 0.10), (sx * 0.26, 0.075), (sx * 0.26, 0.12), (sx * 0.08, 0.145)], 0.045)
        p.prism("black", [(sx * 0.33, -0.115), (sx * 0.47, 0.0), (sx * 0.34, 0.085)], 0.045)


def pigeon_flock(root):
    for name, pos, yaw, roll, flap in (("pigeon_a", (0, -0.42, 1.30), 0, 0, 26),
                                       ("pigeon_b", (-0.72, 0.34, 1.14), 10, -8, -14),
                                       ("pigeon_c", (0.74, 0.40, 1.42), -8, 6, 8)):
        bird = Part(name, origin=pos)
        pigeon(bird, pos, yaw, roll, flap)
        bird.build(root)


def camera_drone(root):
    Z = 1.04
    body = Part("body", origin=(0, 0, Z))
    body.ball("white", (0, 0, Z), scale=(0.33, 0.46, 0.17), sub=3)
    body.ball("grey_dark", (0, 0.12, Z + 0.10), scale=(0.20, 0.24, 0.10))  # battery
    body.rod("black", (0, -0.20, Z + 0.12), (0, -0.20, Z + 0.18), 0.085, 0.075, segs=8)
    body.ball("led_red", (0, -0.20, Z + 0.22), r=0.09)  # recording
    for sx in (-1, 1):
        for sy in (-1, 1):
            mx, my = sx * 0.62, sy * 0.60
            body.rod("grey_dark", (sx * 0.18, sy * 0.22, Z + 0.02), (mx, my, Z + 0.04), 0.055, 0.045, segs=6)
            body.rod("grey_dark", (mx, my, Z - 0.06), (mx, my, Z + 0.12), 0.085, 0.075, segs=8)
            body.tube("bike_black", [(mx + 0.37 * math.cos(a), my + 0.37 * math.sin(a), Z + 0.10) for a in circle(10)],
                      0.03, segs=5, smooth=1)  # prop guard
            body.rod("bike_black", (mx, my, Z + 0.05), (mx + sx * 0.26, my + sy * 0.26, Z + 0.10), 0.022, segs=4)
        body.rod("bike_black", (sx * 0.42, -0.30, 0.42), (sx * 0.42, 0.38, 0.42), 0.035, segs=5)  # skids
        for y in (-0.16, 0.26):
            body.rod("grey_dark", (sx * 0.22, y, Z - 0.08), (sx * 0.42, y, 0.42), 0.028, segs=4)
    body.rod("grey_dark", (0, -0.02, Z - 0.10), (0, -0.02, Z - 0.20), 0.11, segs=6)  # gimbal
    body.build(root)

    cam = Part("camera", origin=(0, -0.02, Z - 0.16)).at((0, -0.16, 0.68), rot=(14, 0, 0))  # the all-seeing lens
    cam.box("grey_dark", (0, 0.20, 0.02), (0.42, 0.26, 0.40))
    cam.rod("black", (0, 0.10, 0), (0, -0.36, 0), 0.27, 0.30, segs=12)
    cam.rod("steel", (0, -0.36, 0), (0, -0.43, 0), 0.315, 0.325, segs=12)
    cam.rod("water", (0, -0.43, 0), (0, -0.45, 0), 0.27, 0.25, segs=12)
    cam.rod("black", (0, -0.45, 0), (0, -0.465, 0), 0.13, 0.12, segs=10)
    cam.ball("white", (0.10, -0.46, 0.11), r=0.05, sub=1)
    cam.box("grey_dark", (0, -0.30, 0.345), (0.58, 0.38, 0.05), rot=(-6, 0, 0))  # lens hood, like a brow
    cam.build(root)

    for sx, sy, name, yaw in ((1, -1, "rotor_fl", 20), (-1, -1, "rotor_fr", 75), (1, 1, "rotor_bl", 130),
                              (-1, 1, "rotor_br", -15)):  # spin each about its local up axis
        mx, my = sx * 0.62, sy * 0.60
        rotor = Part(name, origin=(mx, my, Z + 0.12)).at((mx, my, Z + 0.13), rot=(0, 0, yaw))
        rotor.box("sprinkler_grey", (0, 0, 0.015), (0.64, 0.08, 0.02))
        for e in (-1, 1):
            rotor.box("dutch_orange", (e * 0.275, 0, 0.015), (0.10, 0.084, 0.024))
        rotor.rod("black", (0, 0, 0), (0, 0, 0.05), 0.04, 0.03, segs=6)
        rotor.build(root)


# name: (builder, uniform scale, display name, role, role colour, minimum height above the ground, sheet yaw)
ENEMY, FLYER = tp.ENEMY, tp.FLYER
MODELS = {
    "souvenir_hawker": (souvenir_hawker, 0.86, "SOUVENIR HAWKER", "ENEMY", ENEMY, 0.0, 0),
    "key_box_hunter": (key_box_hunter, 0.86, "KEY BOX HUNTER", "ENEMY", ENEMY, 0.0, 0),
    "clog_tourist": (clog_tourist, 0.86, "CLOG TOURIST", "ENEMY", ENEMY, 0.0, 0),
    "living_statue": (living_statue, 0.80, "LIVING STATUE", "ENEMY", ENEMY, 0.0, 0),
    "orange_legion": (orange_legion, 0.84, "ORANGE LEGION", "ENEMY", ENEMY, 0.0, 0),
    "kings_day_reveller": (kings_day_reveller, 0.84, "KING'S DAY REVELLER", "ENEMY", ENEMY, 0.0, 0),
    "heron": (heron, 0.80, "HERON", "ENEMY", ENEMY, 0.0, 25),
    "pigeon_flock": (pigeon_flock, 0.80, "PIGEON FLOCK", "FLYER", FLYER, 0.2, 0),
    "camera_drone": (camera_drone, 1.00, "CAMERA DRONE", "FLYER", FLYER, 0.2, 0),
}


# --------------------------------------------------------------------------
# Build / export / check (same exporter settings and tests as packs/tourist.py)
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
    print(f"{name:20s} {tris:5d} tris  {os.path.getsize(path) / 1024:6.1f} KB  "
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
    for name, spec in MODELS.items():
        path = os.path.join(MODEL_DIR, name + ".glb")
        if not os.path.exists(path):
            print(f"{name:20s} MISSING")
            ok = False
            continue
        bpy.ops.wm.read_factory_settings(use_empty=True)
        blo, bhi = tp.blender_bounds(build_model(name))
        lo, hi, tris, clean, flat, root_at_origin = tp.glb_stats(path)
        # Blender (x, y, z) -> glTF (x, z, -y): Blender's -Y front must come out as glTF +Z
        want_lo, want_hi = (blo[0], blo[2], -bhi[1]), (bhi[0], bhi[2], -blo[1])
        axes = all(abs(lo[i] - want_lo[i]) < 2e-3 and abs(hi[i] - want_hi[i]) < 2e-3 for i in range(3))
        grounded = lo[1] > spec[5] if spec[5] else abs(lo[1]) < 0.03  # flyers hover over their origin
        centred = abs(lo[0] + hi[0]) < 0.8 and abs(lo[2] + hi[2]) < 0.8
        good = axes and grounded and centred and clean and flat and root_at_origin and tris <= 3000
        ok = ok and good
        print(f"{name:20s} {tris:5d} tris  height(+Y) {hi[1]:.2f}  width(X) {hi[0] - lo[0]:.2f}  "
              f"z {lo[2]:+.2f}..{hi[2]:+.2f}  minY {lo[1]:+.3f}  axes={'ok' if axes else 'BAD'} "
              f"no-rot/scale={'ok' if clean else 'BAD'} flat-materials={'ok' if flat else 'BAD'} "
              f"{'OK' if good else 'FAIL'}")
    print("check:", "all conventions hold" if ok else "FAILED")
    return ok


# --------------------------------------------------------------------------
# Contact sheet (3x3) and sprites: the layout of tourist.render at 2400x1600
# --------------------------------------------------------------------------

SHEET_SIZE, SPRITE_SIZE = (2400, 1600), 256
FRAME_W, COLUMN_X, INK = tp.FRAME_W, tp.COLUMN_X, tp.INK
TITLE_SIZE, NAME_SIZE, ROLE_SIZE = tp.TITLE_SIZE, tp.NAME_SIZE, tp.ROLE_SIZE


def render(sheet_samples=28, sprite_samples=24, sheet_path=SHEET_PATH, sprite_dir=SPRITE_DIR, sprite_size=SPRITE_SIZE,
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
    for name, (_, _, title, role, colour, _, yaw) in MODELS.items():
        root, objs = tp.import_model(name)
        root.rotation_mode = "XYZ"
        root.rotation_euler = (0, 0, math.radians(yaw))  # presentation only; the .glb itself faces +Z
        x0, x1, y0, y1 = rs.screen_bounds(cam, objs)
        items.append(dict(name=name, title=title, role=role, colour=colour, root=root, objs=objs,
                          cx=(x0 + x1) / 2, up=y1, down=max(-y0, 0.12)))
    rows = [items[i:i + 3] for i in range(0, len(items), 3)]
    title_band, name_gap, role_gap, foot = 1.20, 0.24, 0.17, 0.30
    caption = name_gap + NAME_SIZE * 0.72 + role_gap + ROLE_SIZE * 0.72
    used = title_band + foot + sum(max(m["up"] for m in row) + max(m["down"] for m in row) + caption for row in rows)
    spare = (2 * half_h - used) / len(rows)
    print(f"sheet layout: {used:.2f} of {2 * half_h:.2f} units used, {spare:.2f} spare per row")
    if spare < 0.1:
        print("WARNING: sheet rows are cramped")
    heading = rs.add_label(cam, TITLE, TITLE_SIZE, INK, away * (half_h - 0.92) * lift, 0.0)
    bpy.context.view_layer.update()
    if heading.dimensions.x > FRAME_W * 0.84:  # a long title line: shrink it to fit the frame
        heading.data.size *= FRAME_W * 0.84 / heading.dimensions.x
    labels = [heading]
    y = half_h - title_band
    for row in rows:
        feet = y - spare * 0.65 - max(m["up"] for m in row)
        name_y = feet - max(m["down"] for m in row) - name_gap - NAME_SIZE * 0.72
        role_y = name_y - role_gap - ROLE_SIZE * 0.72
        y = role_y - spare * 0.35
        for m, col_x in zip(row, COLUMN_X):
            anchor = right * col_x + away * feet * lift
            m["root"].location = anchor - right * m["cx"]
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
    ap.add_argument("--sprite-samples", type=int, default=24)
    ap.add_argument("--sheet-only", action="store_true")
    ap.add_argument("--sprites-only", action="store_true")
    ap.add_argument("--preview", metavar="DIR", help="write a half-size sheet and 384px sprites to DIR, not assets/")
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
            kw.update(sheet_path=os.path.join(args.preview, "sheet.png"), sprite_dir=args.preview, sprite_size=384,
                      sheet_size=(SHEET_SIZE[0] // 2, SHEET_SIZE[1] // 2))
        render(**kw)


if __name__ == "__main__":
    main()
