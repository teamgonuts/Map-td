#!/usr/bin/env python3
"""Character pack "Return to Sender": two friends spam each other's houses
with unwanted deliveries.

    python tools/blender/packs/delivery.py                 # build .glb + sheet + sprites
    python tools/blender/packs/delivery.py --no-render      # models only
    python tools/blender/packs/delivery.py --no-build       # renders only
    python tools/blender/packs/delivery.py --preview DIR    # quick low-sample sheet into DIR
    python tools/blender/packs/delivery.py walker_box_courier ...   # rebuild only some models

Writes assets/models/delivery/<name>.glb, assets/sprites/delivery/<name>.png
and assets/renders/sheet_delivery.png. Same conventions as build_models.py:
Blender +Z up, characters face -Y, origin on the ground under the centre;
exported with +Y up so models face +Z in three.js. Every model is a root
empty with named child meshes whose origins sit on their pivot.
"""
import json
import math
import os
import struct
import sys
import time

import bpy  # must come first: it registers bmesh/mathutils
from mathutils import Vector

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")))
import build_models as bm  # noqa: E402
import render_sheet as rs  # noqa: E402

Part = bm.Part
ROOT = bm.ROOT
PACK = "delivery"
OUT_DIR = os.path.join(ROOT, "assets", "models", PACK)
SPRITE_DIR = os.path.join(ROOT, "assets", "sprites", PACK)
SHEET_PATH = os.path.join(ROOT, "assets", "renders", "sheet_%s.png" % PACK)
TITLE = "RETURN TO SENDER"

SHEET_SIZE, SPRITE_SIZE = (1800, 1200), 256
SHEET_SAMPLES, SPRITE_SAMPLES = 40, 40

# name: (hex, roughness, metallic, emission strength); added to the house palette
bm.MATERIALS.update({
    "cardboard": ("#D2A262", 0.85, 0.0, 0.0),
    "cardboard_dark": ("#B98749", 0.85, 0.0, 0.0),
    "cardboard_light": ("#E2BB7E", 0.85, 0.0, 0.0),
    "sticker_red": ("#E23A2E", 0.5, 0.0, 0.0),
    "mat_coir": ("#C28D4C", 0.9, 0.0, 0.0),
    "mat_stripe": ("#9C6A34", 0.9, 0.0, 0.0),
    "mat_rubber": ("#3A3D42", 0.7, 0.0, 0.0),
    "glue": ("#FAF3C8", 0.15, 0.0, 0.0),
    "tub_blue": ("#2F7FE0", 0.5, 0.0, 0.0),
    "bristle": ("#E9C46A", 0.8, 0.0, 0.0),
    "spring_grey": ("#C3C9D1", 0.35, 0.0, 0.0),
    "mailbox_blue": ("#3F78D8", 0.5, 0.0, 0.0),
    "mailbox_dark": ("#2C57A8", 0.5, 0.0, 0.0),
    "glove_red": ("#E3362F", 0.45, 0.0, 0.0),
    "glove_shade": ("#B5252A", 0.45, 0.0, 0.0),
    "dog_tan": ("#E6B270", 0.7, 0.0, 0.0),
    "dog_cream": ("#F8E6C4", 0.7, 0.0, 0.0),
    "dog_pink": ("#F29AA8", 0.6, 0.0, 0.0),
    "collar_red": ("#D9303A", 0.5, 0.0, 0.0),
    "mouth_dark": ("#5A1F2A", 0.6, 0.0, 0.0),
    "cam_body": ("#2B2F36", 0.35, 0.0, 0.0),
    "concrete": ("#C6CACE", 0.8, 0.0, 0.0),
    "lens_glow": ("#5FE0FF", 0.2, 0.0, 2.5),
    "ring_glow": ("#3FA7FF", 0.3, 0.0, 2.0),
    "moped_red": ("#E5402F", 0.4, 0.0, 0.0),
    "rider_green": ("#35A85A", 0.7, 0.0, 0.0),
    "navy": ("#2E3A5C", 0.7, 0.0, 0.0),
    "headlight": ("#FFE27A", 0.3, 0.0, 1.5),
    "pizza_box": ("#F6ECD6", 0.8, 0.0, 0.0),
    "cheese": ("#F7C948", 0.6, 0.0, 0.0),
    "crust": ("#D9954A", 0.7, 0.0, 0.0),
    "uniform_teal": ("#17A3A0", 0.7, 0.0, 0.0),
    "drone_white": ("#F4F5F2", 0.4, 0.0, 0.0),
    "drone_orange": ("#F2852B", 0.45, 0.0, 0.0),
    "drone_dark": ("#3A3F47", 0.45, 0.0, 0.0),
    "fur": ("#3D3638", 0.9, 0.0, 0.0),
    "fur_light": ("#857B7E", 0.8, 0.0, 0.0),
    "balloon_red": ("#F0453A", 0.25, 0.0, 0.0),
    "balloon_yellow": ("#F7C92E", 0.25, 0.0, 0.0),
    "balloon_blue": ("#3E8BEB", 0.25, 0.0, 0.0),
    "balloon_pink": ("#F272B0", 0.25, 0.0, 0.0),
})


# --------------------------------------------------------------------------
# Small shape helpers
# --------------------------------------------------------------------------

def arch(w, h, n=6, s=1.0):
    """Mailbox cross-section: straight sides of height h under a half circle of radius w."""
    pts = [(-w, 0.0), (w, 0.0)] + [(w * math.cos(math.pi * k / n), h + w * math.sin(math.pi * k / n))
                                    for k in range(n + 1)]
    cy = (h + w) / 2
    return [(x * s, cy + (y - cy) * s) for x, y in pts]


def rounded_rect(w, h, r, n=3):
    """Rounded rectangle, half-width w, from y=0 to y=h."""
    pts = []
    for cx, cy, a0 in ((w - r, r, -90), (w - r, h - r, 0), (-w + r, h - r, 90), (-w + r, r, 180)):
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def taped_box(part, mat, loc, size, rot=(0, 0, 0), tape="tape", sticker=None, label=False):
    """Cardboard box with a band of tape over the top; optional blank sticker / address label on the front."""
    w, d, h = size
    part.at(loc, rot)
    part.box(mat, (0, 0, 0), size)
    part.box(tape, (0, 0, 0), (min(0.11, w * 0.2), d + 0.014, h + 0.014))
    if sticker:
        part.box("sticker_red", (w * 0.26, -d / 2 - 0.004, -h * 0.08), (w * 0.3, 0.012, h * 0.34), rot=(0, sticker, 0))
    if label:
        part.box("white", (-w * 0.27, -d / 2 - 0.004, h * 0.05), (w * 0.32, 0.012, h * 0.36))
        for k in range(3):
            part.box("ink", (-w * 0.27, -d / 2 - 0.008, h * (0.14 - 0.09 * k)), (w * (0.24 - 0.05 * (k % 2)), 0.012, h * 0.04))
    part.at()


def doormat(part, w, d, stripes=True):
    part.box("mat_rubber", (0, 0, 0.035), (w + 0.12, d + 0.12, 0.07))
    part.box("mat_coir", (0, 0, 0.085), (w, d, 0.08))
    if stripes:
        for sy in (-1, 1):
            part.box("mat_stripe", (0, sy * (d / 2 - 0.13), 0.1265), (w - 0.2, 0.07, 0.005))
        for sx in (-1, 1):
            part.box("mat_stripe", (sx * (w / 2 - 0.13), 0, 0.1265), (0.07, d - 0.33, 0.005))


# --------------------------------------------------------------------------
# Defenders
# --------------------------------------------------------------------------

def rapid_guard_chihuahua(root):
    base = Part("base")
    doormat(base, 1.16, 0.90)
    base.build(root)

    body = Part("body")
    body.ball("dog_tan", (0, 0.14, 0.56), scale=(0.23, 0.37, 0.21))
    body.ball("dog_cream", (0, -0.13, 0.53), scale=(0.17, 0.16, 0.18))
    for sx in (-1, 1):
        for y, splay in ((-0.14, 0.05), (0.38, 0.02)):  # stiff, planted little legs
            body.rod("dog_tan", (sx * 0.13, y, 0.50), (sx * (0.15 + splay), y - 0.03, 0.17), 0.065, 0.05, segs=6)
            body.ball("dog_cream", (sx * (0.15 + splay), y - 0.07, 0.155), scale=(0.08, 0.11, 0.05), sub=1)
    body.tube("dog_tan", [(0, 0.46, 0.64), (0, 0.66, 0.88), (0, 0.54, 1.10)], [0.065, 0.05, 0.02], segs=6, smooth=3)
    body.rod("dog_tan", (0, -0.10, 0.60), (0, -0.25, 0.90), 0.13, 0.12, segs=8)
    # spiked collar
    axis = Vector((0, -0.15, 0.30)).normalized()
    u, c = Vector((1, 0, 0)), Vector((0, -0.165, 0.73))
    v = axis.cross(u)
    body.rod("collar_red", c - axis * 0.045, c + axis * 0.045, 0.17, segs=10)
    for k in range(8):
        a = 2 * math.pi * (k + 0.5) / 8
        r = math.cos(a) * u + math.sin(a) * v
        body.rod("steel", c + r * 0.15, c + r * 0.35, 0.06, 0.0, segs=4)
    body.build(root)

    head = Part("head", origin=(0, -0.22, 0.84))
    head.ball("dog_tan", (0, -0.36, 1.10), r=0.30, scale=(1, 1, 0.95), sub=3)
    head.rod("dog_cream", (0, -0.52, 1.05), (0, -0.82, 1.07), 0.15, 0.085, segs=8, flat=0.7)  # upper jaw
    head.ball("black", (0, -0.84, 1.11), r=0.06, sub=1)
    head.rod("dog_cream", (0, -0.52, 0.95), (0, -0.74, 0.80), 0.12, 0.06, segs=6, flat=0.5)  # lower jaw: YAP
    head.ball("mouth_dark", (0, -0.58, 0.96), scale=(0.10, 0.13, 0.07), sub=1)
    head.ball("tongue", (0, -0.69, 0.875), scale=(0.055, 0.10, 0.03), rot=(-32, 0, 0), sub=1)
    for sx in (-1, 1):
        head.rod("white", (sx * 0.075, -0.76, 1.02), (sx * 0.075, -0.77, 0.94), 0.028, 0.0, segs=4)  # fang
        head.ball("white", (sx * 0.16, -0.60, 1.18), r=0.10)
        head.ball("black", (sx * 0.17, -0.685, 1.175), r=0.052, sub=1)
        head.box("brown", (sx * 0.15, -0.645, 1.295), (0.22, 0.07, 0.06), rot=(0, sx * -26, 0))  # furious brow
        head.at((sx * 0.20, -0.30, 1.25), rot=(80, sx * 28, 0))  # huge bat ears
        head.prism("dog_tan", [(sx * -0.17, 0), (sx * 0.15, 0), (sx * 0.05, 0.52)], 0.06)
        head.prism("dog_pink", [(sx * -0.09, 0.05), (sx * 0.09, 0.05), (sx * 0.035, 0.38)], 0.03, loc=(0, 0, 0.035))
        head.at()
    head.build(root)


def slow_sticky_doormat(root):
    base = Part("base")
    doormat(base, 1.80, 1.30)
    puddle = [(-0.62, -0.30), (-0.48, -0.52), (-0.18, -0.60), (0.10, -0.50), (0.36, -0.56), (0.62, -0.36),
              (0.66, -0.08), (0.46, 0.10), (0.22, 0.14), (0.06, 0.24), (-0.20, 0.20), (-0.40, 0.06),
              (-0.60, 0.0), (-0.72, -0.14)]
    base.prism("glue", puddle, 0.05, loc=(0, 0, 0.15))
    for x, y, sx_, sy_ in ((0.02, -0.04, 0.34, 0.30), (-0.30, -0.22, 0.30, 0.24), (0.30, -0.30, 0.26, 0.2),
                           (-0.10, -0.42, 0.24, 0.16)):
        base.ball("glue", (x, y, 0.165), scale=(sx_, sy_, 0.075))
    base.ball("glue", (0.07, -0.02, 0.24), scale=(0.25, 0.24, 0.11))  # glug out of the tub
    base.tube("glue", [(-0.15, -0.46, 0.15), (-0.15, -0.70, 0.14), (-0.15, -0.80, 0.075)], [0.10, 0.085, 0.06],
              segs=6, smooth=3)  # drip over the front edge
    base.ball("glue", (-0.15, -0.84, 0.032), scale=(0.17, 0.11, 0.03), sub=1)
    base.rod("tub_blue", (-0.55, 0.38, 0.125), (-0.55, 0.38, 0.165), 0.33, 0.33, segs=14)  # the lid
    base.rod("tub_blue", (-0.55, 0.38, 0.165), (-0.55, 0.38, 0.185), 0.26, 0.25, segs=14)
    base.build(root)

    # tub lying on its side, mouth towards the front-left
    tub = Part("tub", origin=(0.52, 0.34, 0.425)).at((0.52, 0.34, 0.425), rot=(86.3, 0, -50))
    tub.rod("white", (0, 0, 0), (0, 0, 0.62), 0.30, 0.34, segs=14)
    tub.rod("tub_blue", (0, 0, 0.15), (0, 0, 0.43), 0.318, 0.336, segs=14)
    tub.rod("white", (0, 0, 0.58), (0, 0, 0.645), 0.37, 0.37, segs=14)
    tub.rod("glue", (0, 0, 0.60), (0, 0, 0.652), 0.315, 0.315, segs=14)
    tub.build(root)

    # brush left standing in the puddle: that is how sticky it is
    brush = Part("brush", origin=(-0.30, -0.22, 0.14)).at((-0.30, -0.22, 0.14), rot=(-12, -30, 25))
    brush.box("glue", (0, 0, 0.06), (0.38, 0.13, 0.16))
    brush.box("bristle", (0, 0, 0.19), (0.35, 0.10, 0.34))
    brush.box("spring_grey", (0, 0, 0.42), (0.38, 0.13, 0.15))
    brush.rod("wood", (0, 0, 0.49), (0, 0, 1.16), 0.10, 0.065, segs=6, flat=0.6)
    brush.ball("wood", (0, 0, 1.16), r=0.075, scale=(1, 0.6, 1), sub=1)
    brush.build(root)


def knockback_mailbox_cannon(root):
    base = Part("base")
    base.rod("lawn_green", (0, 0, 0), (0, 0, 0.13), 0.50, 0.42, segs=12)
    for a in range(5):
        x, y = 0.30 * math.cos(a * 1.9 + 1.1), 0.30 * math.sin(a * 1.9 + 1.1)
        base.rod("lawn_green", (x, y, 0.11), (x * 1.15, y * 1.15, 0.29), 0.06, 0.01, segs=4)
    base.box("wood", (0, 0, 0.70), (0.17, 0.17, 1.20))
    base.box("wood", (0, 0, 1.32), (0.34, 0.74, 0.06))
    base.box("wood", (0, -0.20, 1.14), (0.10, 0.44, 0.08), rot=(42, 0, 0))  # brace
    base.build(root)

    Z = 1.35
    box = Part("box", origin=(0, 0, Z))  # yaw this to aim
    box.prism("mailbox_blue", arch(0.27, 0.26), 0.95, loc=(0, 0, Z), rot=(90, 0, 0))
    box.prism("mailbox_dark", arch(0.27, 0.26, s=1.07), 0.06, loc=(0, -0.45, Z), rot=(90, 0, 0))
    box.prism("mailbox_dark", arch(0.27, 0.26, s=1.07), 0.05, loc=(0, 0.46, Z), rot=(90, 0, 0))
    box.prism("black", arch(0.27, 0.26, s=0.88), 0.02, loc=(0, -0.49, Z), rot=(90, 0, 0))  # the dark inside
    box.at((0, -0.50, Z + 0.01), rot=(-112, 0, 0))  # door knocked open, hanging off its hinge
    box.prism("mailbox_blue", arch(0.27, 0.26), 0.035)
    box.rod("steel", (0, 0.42, -0.02), (0, 0.42, -0.07), 0.035, segs=6)
    box.at()
    box.box("glove_red", (-0.295, 0.20, Z + 0.42), (0.03, 0.06, 0.52))  # the little flag, up
    box.box("glove_red", (-0.295, 0.10, Z + 0.60), (0.03, 0.26, 0.17))
    box.rod("steel", (-0.27, 0.20, Z + 0.18), (-0.325, 0.20, Z + 0.18), 0.04, segs=6)
    box_obj = box.build(root)

    zc = Z + 0.27
    glove = Part("glove", origin=(0, -0.48, zc))  # slide along local forward to punch
    turns, n = 4.5, 36
    helix = [(0.135 * math.cos(2 * math.pi * turns * k / n), -0.44 - 0.52 * k / n,
              zc + 0.135 * math.sin(2 * math.pi * turns * k / n)) for k in range(n + 1)]
    glove.tube("spring_grey", helix, 0.032, segs=5, smooth=0)
    glove.rod("white", (0, -0.93, zc), (0, -1.10, zc), 0.17, 0.20, segs=10)  # cuff
    glove.rod("glove_shade", (0, -1.09, zc), (0, -1.135, zc), 0.215, 0.235, segs=10)
    glove.ball("glove_red", (0.04, -1.38, zc + 0.03), scale=(0.27, 0.33, 0.30), sub=3)  # mitt
    glove.tube("glove_red", [(-0.20, -1.10, zc - 0.05), (-0.42, -1.24, zc - 0.06), (-0.44, -1.44, zc - 0.03),
                             (-0.32, -1.57, zc)], [0.11, 0.125, 0.115, 0.09], segs=6, smooth=3)  # thumb
    glove.build(box_obj, parent_origin=box.origin)


def sniper_doorbell_cam(root):
    base = Part("base")
    base.rod("concrete", (0, 0, 0), (0, 0, 0.11), 0.48, 0.46, segs=12)
    base.rod("concrete", (0, 0, 0.11), (0, 0, 0.22), 0.31, 0.27, segs=12)
    base.rod("white", (0, 0, 0.22), (0, 0, 1.10), 0.075, segs=8)
    base.rod("grey_dark", (0, 0, 1.02), (0, 0, 1.12), 0.11, segs=8)
    base.build(root)

    Z = 1.12
    shell = rounded_rect(0.35, 1.06, 0.15)
    head = Part("head", origin=(0, 0, Z))  # yaw this to aim
    head.prism("cam_body", shell, 0.26, loc=(0, 0, Z), rot=(90, 0, 0))
    head.prism("white", [(x * 0.84, 0.07 + y * 0.50) for x, y in shell], 0.03, loc=(0, -0.135, Z), rot=(90, 0, 0))
    zl = Z + 0.72
    head.rod("black", (0, -0.12, zl), (0, -0.20, zl), 0.275, 0.26, segs=14)  # lens housing
    head.rod("lens_glow", (0, -0.20, zl), (0, -0.235, zl), 0.20, 0.17, segs=14)  # the big glowing lens
    head.rod("black", (0, -0.235, zl), (0, -0.25, zl), 0.075, segs=10)
    head.ball("white", (-0.09, -0.25, zl + 0.09), r=0.035, sub=1)
    head.box("cam_body", (0, -0.21, zl + 0.29), (0.62, 0.22, 0.055), rot=(10, 0, 0))  # suspicious brow
    zb = Z + 0.23
    head.rod("ring_glow", (0, -0.14, zb), (0, -0.153, zb), 0.10, segs=12)  # the button, in a thin lit ring
    head.rod("cam_body", (0, -0.153, zb), (0, -0.17, zb), 0.078, segs=12)
    for k in range(2):
        head.box("ink", (0, -0.151, Z + 0.385 + 0.045 * k), (0.22, 0.012, 0.02))  # speaker slots
    head.rod("grey_dark", (0.20, 0.0, Z + 1.04), (0.23, 0.0, Z + 1.44), 0.022, segs=5)  # antenna
    head.ball("led_red", (0.23, 0.0, Z + 1.46), r=0.055, sub=1)
    head.build(root)


# --------------------------------------------------------------------------
# Nuisances
# --------------------------------------------------------------------------

def swarm_pizza_moped(root):
    yf, yr, wr = -0.72, 0.56, 0.23
    body = Part("body")
    body.box("moped_red", (0, -0.12, 0.31), (0.38, 0.66, 0.08))  # floorboard
    body.box("moped_red", (0, -0.47, 0.68), (0.46, 0.07, 0.74), rot=(-12, 0, 0))  # leg shield
    body.rod("grey_dark", (0, yf, wr), (0, -0.50, 1.14), 0.05, segs=6)  # fork
    body.ball("moped_red", (0, yf, 0.45), scale=(0.11, 0.26, 0.085))  # fender
    body.ball("moped_red", (0, -0.52, 1.12), scale=(0.15, 0.13, 0.13))
    body.ball("headlight", (0, -0.635, 1.12), r=0.08, sub=1)
    body.rod("grey_dark", (-0.36, -0.47, 1.19), (0.36, -0.47, 1.19), 0.035, segs=6)  # handlebar
    for sx in (-1, 1):
        body.rod("black", (sx * 0.28, -0.47, 1.19), (sx * 0.41, -0.47, 1.19), 0.05, segs=6)
    body.ball("moped_red", (0, 0.42, 0.52), scale=(0.25, 0.48, 0.27))  # engine cowl
    body.ball("black", (0, 0.26, 0.81), scale=(0.18, 0.33, 0.08))  # seat
    body.box("led_red", (0, 0.895, 0.56), (0.14, 0.04, 0.07))
    body.rod("sprinkler_grey", (-0.24, 0.30, 0.30), (-0.25, 0.88, 0.35), 0.055, 0.065, segs=6)  # exhaust
    body.box("grey_dark", (0, 0.80, 0.80), (0.52, 0.52, 0.04))  # rack
    for sx in (-1, 1):
        body.rod("grey_dark", (sx * 0.20, 0.62, 0.62), (sx * 0.22, 0.86, 0.80), 0.025, segs=4)
    body.build(root)

    for name, y in (("wheel_f", yf), ("wheel_r", yr)):
        wheel = Part(name, origin=(0, y, wr))
        wheel.rod("black", (-0.075, y, wr), (0.075, y, wr), wr, segs=12)
        wheel.rod("sprinkler_grey", (-0.085, y, wr), (0.085, y, wr), 0.10, segs=8)
        wheel.build(root)

    rider = Part("rider", origin=(0, 0.24, 0.86))
    rider.ball("navy", (0, 0.22, 0.92), scale=(0.21, 0.21, 0.14))
    for sx in (-1, 1):
        rider.rod("navy", (sx * 0.12, 0.20, 0.92), (sx * 0.20, -0.14, 0.88), 0.10, 0.085, segs=6)
        rider.rod("navy", (sx * 0.20, -0.14, 0.88), (sx * 0.18, -0.22, 0.42), 0.085, 0.07, segs=6)
        rider.ball("black", (sx * 0.18, -0.27, 0.40), scale=(0.085, 0.16, 0.065), sub=1)
        rider.tube("rider_green", [(sx * 0.25, 0.07, 1.44), (sx * 0.36, -0.20, 1.27), (sx * 0.34, -0.45, 1.21)],
                   0.08, segs=6, smooth=2)
        rider.ball("skin", (sx * 0.34, -0.47, 1.21), r=0.09, sub=1)
        rider.ball("black", (sx * 0.10, -0.232, 1.71), r=0.04, sub=1)
        rider.box("brown", (sx * 0.10, -0.23, 1.775), (0.13, 0.04, 0.035), rot=(0, sx * -20, 0))  # late-for-delivery glare
    rider.rod("rider_green", (0, 0.22, 0.92), (0, 0.07, 1.50), 0.20, 0.24, segs=8, flat=0.75)
    rider.ball("skin", (0, 0.0, 1.72), r=0.25)
    rider.ball("white", (0, 0.06, 1.82), scale=(0.285, 0.295, 0.245), sub=3)  # helmet
    rider.tube("moped_red", [(0, -0.21, 1.925), (0, 0.06, 2.07), (0, 0.33, 1.925)], 0.05, segs=6, smooth=3, flat=0.45)
    rider.box("moped_red", (0, -0.28, 1.865), (0.38, 0.17, 0.035), rot=(12, 0, 0))  # peak
    rider.box("skin_shade", (0, -0.245, 1.61), (0.09, 0.03, 0.025))
    rider.build(root)

    pizzas = Part("pizzas", origin=(0, 0.80, 0.82))  # the wobbling stack
    z = 0.82
    for k, (dx, yaw) in enumerate(((0, 4), (0.03, -9), (-0.03, 11), (0.02, -5), (-0.02, 8), (0.03, -12))):
        pizzas.at((dx, 0.80, z + 0.05), rot=(0, 0, yaw))
        pizzas.box("pizza_box", (0, 0, 0), (0.62, 0.62, 0.10))
        pizzas.box("moped_red", (0, 0, 0), (0.632, 0.632, 0.03))
        z += 0.10
    # top box is open: there is the pizza
    pizzas.at((0.03, 0.80, z), rot=(0, 0, -12))
    pizzas.rod("crust", (0, 0, 0.0), (0, 0, 0.025), 0.275, segs=12)
    pizzas.rod("cheese", (0, 0, 0.025), (0, 0, 0.04), 0.235, segs=12)
    for a in range(5):
        x, y = 0.13 * math.cos(a * 1.26 + 0.3), 0.13 * math.sin(a * 1.26 + 0.3)
        pizzas.rod("sticker_red", (x, y, 0.04), (x, y, 0.05), 0.05, segs=6)
    pizzas.at((0.03, 0.80, z), rot=(0, 0, -12))
    pizzas.box("pizza_box", (0, 0.40, 0.25), (0.62, 0.03, 0.62), rot=(-22, 0, 0))  # lid flung back
    pizzas.at()
    pizzas.build(root)


def walker_box_courier(root):
    body = Part("body")
    for sx in (-1, 1):
        body.ball("black", (sx * 0.17, -0.09, 0.082), scale=(0.115, 0.22, 0.08))
        body.rod("white", (sx * 0.17, 0, 0.09), (sx * 0.17, 0, 0.27), 0.08, segs=8)
        body.rod("skin", (sx * 0.17, 0, 0.25), (sx * 0.16, 0, 0.74), 0.075, 0.105, segs=8)
        body.rod("navy", (sx * 0.165, 0, 0.60), (sx * 0.15, 0, 0.96), 0.15, 0.18, segs=8)  # shorts
        body.tube("uniform_teal", [(sx * 0.39, 0, 1.44), (sx * 0.48, -0.16, 1.16), (sx * 0.38, -0.44, 0.98)],
                  0.10, segs=6, smooth=3, tip=("skin", 0.45))
        body.ball("skin", (sx * 0.36, -0.48, 0.96), r=0.105)
    body.rod("navy", (0, 0, 0.84), (0, 0, 1.00), 0.33, 0.35, segs=10, flat=0.7)
    body.rod("uniform_teal", (0, 0, 0.98), (0, 0, 1.54), 0.35, 0.40, segs=10, flat=0.68)
    body.rod("skin", (0, 0, 1.52), (0, 0, 1.64), 0.10, segs=8)
    body.build(root)

    head = Part("head", origin=(0, 0, 1.58))
    head.ball("skin", (0, -0.02, 1.86), r=0.29, sub=3)
    head.ball("uniform_teal", (0, 0.02, 1.97), scale=(0.315, 0.325, 0.215), sub=3)  # cap
    head.box("uniform_teal", (0, -0.36, 1.955), (0.42, 0.28, 0.04), rot=(8, 0, 0))
    head.ball("white", (0, 0.02, 2.185), r=0.045, sub=1)
    for sx in (-1, 1):
        head.ball("skin", (sx * 0.29, 0, 1.83), r=0.075, sub=1)
        head.ball("black", (sx * 0.11, -0.29, 1.85), r=0.04, sub=1)
        head.box("brown", (sx * 0.11, -0.285, 1.915), (0.13, 0.04, 0.035), rot=(0, sx * 18, 0))  # worried
    head.ball("water", (-0.34, -0.14, 2.02), r=0.05, sub=1)  # bead of sweat
    head.rod("water", (-0.34, -0.14, 2.04), (-0.36, -0.13, 2.15), 0.04, 0.0, segs=5)
    head.build(root)

    boxes = Part("boxes", origin=(0, -0.48, 0.94))  # wobble this; it hides the face from the front
    taped_box(boxes, "cardboard", (0, -0.50, 1.16), (0.72, 0.52, 0.44), rot=(0, 0, 4), label=True)
    taped_box(boxes, "cardboard_dark", (0.07, -0.50, 1.57), (0.62, 0.48, 0.38), rot=(0, -3, 14), sticker=-8)
    taped_box(boxes, "cardboard_light", (-0.08, -0.49, 1.93), (0.52, 0.42, 0.34), rot=(0, 4, -16))
    taped_box(boxes, "cardboard", (0.10, -0.47, 2.28), (0.40, 0.34, 0.28), rot=(8, -14, 24), label=True)
    boxes.build(root)


def tank_giant_parcel(root):
    body = Part("body", origin=(0, 0, 0.66))
    body.box("cardboard", (0, 0, 1.40), (1.60, 1.30, 1.50))  # z 0.65 .. 2.15
    for sx in (-1, 1):  # top flaps, not quite shut
        body.box("cardboard_light", (sx * 0.40, 0, 2.185), (0.82, 1.30, 0.035), rot=(0, sx * 5, 0))
    body.box("tape", (0, 0, 2.225), (0.20, 1.315, 0.04))
    for sy in (-1, 1):
        body.box("tape", (0, sy * 0.652, 2.02), (0.20, 0.014, 0.40))
    F = -0.652  # front face
    body.box("black", (0, F, 1.60), (0.56, 0.014, 0.15))  # hand-hole... with somebody looking out
    for sx in (-1, 1):
        body.ball("white", (sx * 0.12, F - 0.004, 1.60), r=0.06, sub=1)
        body.ball("black", (sx * 0.12, F - 0.045, 1.60), r=0.032, sub=1)
    body.box("sticker_red", (0.40, F - 0.002, 1.08), (0.54, 0.014, 0.36), rot=(0, -7, 0))  # the blank FRAGILE sticker
    arrow = [(-0.06, 0), (0.06, 0), (0.06, 0.17), (0.14, 0.17), (0, 0.34), (-0.14, 0.17), (-0.06, 0.17)]
    for x in (-0.56, -0.24):  # this way up
        body.prism("ink", arrow, 0.014, loc=(x, F - 0.002, 0.93), rot=(90, 0, 0))
    body.box("ink", (-0.40, F - 0.002, 0.87), (0.58, 0.014, 0.04))
    body.box("white", (-0.802, 0.12, 1.50), (0.014, 0.52, 0.36))  # address label on the side
    for k in range(3):
        body.box("ink", (-0.808, 0.12 + 0.04 * (k % 2), 1.58 - 0.09 * k), (0.012, 0.38 - 0.08 * (k % 2), 0.035))
    body.build(root)

    for sx, name in ((1, "leg_l"), (-1, "leg_r")):
        leg = Part(name, origin=(sx * 0.30, 0, 0.66))
        leg.tube("skin", [(sx * 0.30, 0, 0.72), (sx * 0.42, -0.04, 0.48), (sx * 0.36, 0, 0.26)], 0.10, segs=6, smooth=3)
        leg.rod("white", (sx * 0.36, 0, 0.30), (sx * 0.36, 0, 0.12), 0.105, segs=8)
        leg.ball("glove_red", (sx * 0.37, -0.10, 0.09), scale=(0.14, 0.27, 0.09))
        leg.ball("white", (sx * 0.37, -0.29, 0.07), scale=(0.11, 0.09, 0.065), sub=1)  # toe cap
        leg.build(root)


def flyer_delivery_drone(root):
    H = 1.05  # hover height of the hull
    body = Part("body", origin=(0, 0, H))
    body.ball("drone_white", (0, 0, H), scale=(0.31, 0.38, 0.16))
    body.ball("drone_orange", (0, 0.05, H + 0.10), scale=(0.18, 0.22, 0.09))
    A = 0.56
    for sx in (-1, 1):
        for sy in (-1, 1):
            body.rod("drone_dark", (sx * 0.12, sy * 0.14, H + 0.02), (sx * A, sy * A, H + 0.05), 0.05, 0.04, segs=6)
            body.rod("drone_white", (sx * A, sy * A, H - 0.04), (sx * A, sy * A, H + 0.13), 0.08, segs=8)
            body.rod("drone_orange", (sx * A, sy * A, H - 0.07), (sx * A, sy * A, H - 0.04), 0.05, 0.08, segs=8)
        # skids
        body.rod("drone_dark", (sx * 0.20, -0.18, H - 0.08), (sx * 0.36, -0.22, H - 0.34), 0.03, segs=5)
        body.rod("drone_dark", (sx * 0.20, 0.18, H - 0.08), (sx * 0.36, 0.22, H - 0.34), 0.03, segs=5)
        body.rod("drone_dark", (sx * 0.36, -0.34, H - 0.34), (sx * 0.36, 0.34, H - 0.34), 0.035, segs=5)
    body.rod("drone_dark", (0.10, 0.20, H + 0.14), (0.12, 0.26, H + 0.40), 0.015, segs=4)  # antenna
    body.ball("drone_orange", (0.12, 0.26, H + 0.41), r=0.035, sub=1)
    body_obj = body.build(root)

    eye = Part("eye", origin=(0, -0.30, H - 0.02))  # camera pod on the nose
    eye.ball("drone_dark", (0, -0.33, H - 0.02), r=0.12)
    eye.ball("led_red", (0, -0.425, H - 0.02), r=0.06, sub=1)
    eye.build(body_obj, parent_origin=body.origin)

    k = 0
    for sx in (-1, 1):
        for sy in (-1, 1):
            prop = Part("prop_%d" % (k + 1), origin=(sx * A, sy * A, H + 0.13))  # spin around local up
            prop.rod("drone_dark", (sx * A, sy * A, H + 0.13), (sx * A, sy * A, H + 0.19), 0.035, 0.02, segs=6)
            prop.box("grey_dark", (sx * A, sy * A, H + 0.165), (0.52, 0.095, 0.018), rot=(0, 0, 25 + 50 * k))
            prop.build(body_obj, parent_origin=body.origin)
            k += 1

    parcel = Part("parcel", origin=(0, 0, H - 0.14))  # swings under the hull
    parcel.rod("drone_dark", (0, 0, H - 0.12), (0, 0, H - 0.22), 0.04, segs=6)
    top = 0.70
    for sx in (-1, 1):
        for sy in (-1, 1):
            parcel.rod("white", (0, 0, H - 0.20), (sx * 0.17, sy * 0.17, top), 0.014, segs=4)
    taped_box(parcel, "cardboard", (0, 0, top - 0.17), (0.48, 0.48, 0.34), rot=(0, 0, 8), sticker=-8)
    parcel.at((0, 0, top - 0.17), rot=(0, 0, 8))
    parcel.box("tape", (0, 0, 0), (0.494, 0.10, 0.354))
    parcel.at()
    parcel.build(body_obj, parent_origin=body.origin)


def _note(part, x, y, z, s):
    part.ball("black", (x, y, z), scale=(0.095 * s, 0.05 * s, 0.07 * s), rot=(0, -20, 0), sub=1)
    part.rod("black", (x + 0.08 * s, y, z + 0.01 * s), (x + 0.08 * s, y, z + 0.36 * s), 0.018 * s, segs=4)
    part.rod("black", (x + 0.08 * s, y, z + 0.35 * s), (x + 0.22 * s, y, z + 0.22 * s), 0.03 * s, 0.012 * s, segs=4, flat=1.6)


def boss_singing_gorilla(root):
    body = Part("body")
    for sx in (-1, 1):
        body.ball("white", (sx * 0.30, -0.13, 0.095), scale=(0.17, 0.31, 0.095))  # sneakers give the game away
        body.box("moped_red", (sx * 0.30, -0.16, 0.06), (0.345, 0.50, 0.035))
        body.rod("fur", (sx * 0.30, 0, 0.13), (sx * 0.26, 0, 0.88), 0.20, 0.25, segs=8)
    body.ball("fur", (0, 0.02, 1.38), scale=(0.64, 0.50, 0.68), sub=3)
    body.ball("fur_light", (0, -0.27, 1.30), scale=(0.40, 0.26, 0.44))
    body.tube("spring_grey", [(0, -0.44, 1.68), (0, -0.535, 1.42), (0, -0.53, 1.14), (0, -0.42, 0.92)], 0.022,
              segs=4, smooth=3)  # the zip
    body.box("gold", (0, -0.545, 1.44), (0.07, 0.03, 0.10))
    # bow tie
    for sx in (-1, 1):
        body.prism("sticker_red", [(0, 0), (sx * 0.32, 0.17), (sx * 0.32, -0.17)], 0.08, loc=(0, -0.50, 1.67),
                   rot=(90, 0, 0))
    body.ball("glove_shade", (0, -0.53, 1.67), r=0.085, sub=1)
    body.build(root)

    head = Part("head", origin=(0, 0, 1.90))
    head.ball("fur", (0, -0.02, 2.14), r=0.40, sub=3)
    head.ball("fur", (0, 0.04, 2.42), scale=(0.25, 0.30, 0.24))
    head.ball("fur_light", (0, -0.27, 2.10), scale=(0.30, 0.20, 0.28))
    head.ball("fur_light", (0, -0.40, 1.98), scale=(0.23, 0.16, 0.17))
    head.rod("fur", (-0.25, -0.43, 2.26), (0.25, -0.43, 2.26), 0.075, segs=6)  # brow ridge
    for sx in (-1, 1):
        head.ball("white", (sx * 0.125, -0.455, 2.165), r=0.078, sub=1)
        head.ball("black", (sx * 0.125, -0.52, 2.165), r=0.04, sub=1)
        head.ball("black", (sx * 0.05, -0.552, 2.04), r=0.022, sub=1)
        head.ball("fur_light", (sx * 0.41, -0.02, 2.16), scale=(0.07, 0.10, 0.12), sub=1)
    head.ball("mouth_dark", (0, -0.535, 1.925), scale=(0.135, 0.055, 0.10), sub=1)  # mid high note
    head.ball("tongue", (0, -0.556, 1.885), scale=(0.085, 0.04, 0.04), sub=1)
    head_obj = head.build(root)

    notes = Part("notes", origin=(0, 0, 1.90))  # optional FX, child of head
    _note(notes, 0.72, -0.34, 2.36, 1.0)
    _note(notes, 1.08, -0.30, 2.74, 0.8)
    notes.build(head_obj, parent_origin=head.origin)

    arm_r = Part("arm_r", origin=(-0.56, 0, 1.72))  # holds the balloons
    arm_r.tube("fur", [(-0.55, 0, 1.72), (-0.98, -0.06, 1.60), (-1.08, -0.20, 1.98)], [0.20, 0.17, 0.15], segs=8, smooth=3)
    arm_r.ball("fur_light", (-1.08, -0.22, 2.04), r=0.16)
    arm_obj = arm_r.build(root)

    hand = Vector((-1.08, -0.22, 2.12))
    balloons = Part("balloons", origin=hand)
    for mat, (x, y, z) in (("balloon_red", (-1.47, -0.20, 2.68)), ("balloon_yellow", (-1.05, -0.38, 2.82)),
                           ("balloon_blue", (-0.74, -0.12, 2.70)), ("balloon_pink", (-1.14, 0.08, 2.86))):
        balloons.ball(mat, (x, y, z), r=0.27, scale=(1, 1, 1.18))
        balloons.rod(mat, (x, y, z - 0.30), (x, y, z - 0.37), 0.02, 0.05, segs=5)
        balloons.rod("white", hand, (x, y, z - 0.36), 0.012, segs=4)
    balloons.build(arm_obj, parent_origin=arm_r.origin)

    arm_l = Part("arm_l", origin=(0.56, 0, 1.72))  # ta-daa
    arm_l.tube("fur", [(0.55, 0, 1.72), (1.00, -0.08, 1.55), (1.28, -0.26, 1.82)], [0.20, 0.17, 0.15], segs=8, smooth=3)
    arm_l.ball("fur_light", (1.30, -0.28, 1.88), r=0.16)
    arm_l.build(root)


# name: (builder, uniform scale, part that sits on the model's front half)
MODELS = {
    "rapid_guard_chihuahua": (rapid_guard_chihuahua, 0.85, "head"),
    "slow_sticky_doormat": (slow_sticky_doormat, 1.20, "base"),
    "knockback_mailbox_cannon": (knockback_mailbox_cannon, 1.00, "glove"),
    "sniper_doorbell_cam": (sniper_doorbell_cam, 0.85, "head"),
    "swarm_pizza_moped": (swarm_pizza_moped, 0.92, "wheel_f"),
    "walker_box_courier": (walker_box_courier, 0.85, "boxes"),
    "tank_giant_parcel": (tank_giant_parcel, 1.00, "leg_l"),
    "flyer_delivery_drone": (flyer_delivery_drone, 1.00, "eye"),
    "boss_singing_gorilla": (boss_singing_gorilla, 0.92, "head"),
}

# sheet order, row by row: (model, label, role, role colour)
SHEET = [
    ("rapid_guard_chihuahua", "GUARD CHIHUAHUA", "TOWER", "#2F9E55"),
    ("slow_sticky_doormat", "STICKY DOORMAT", "TOWER", "#2F9E55"),
    ("knockback_mailbox_cannon", "MAILBOX CANNON", "TOWER", "#2F9E55"),
    ("sniper_doorbell_cam", "DOORBELL CAM", "TOWER", "#2F9E55"),
    ("swarm_pizza_moped", "PIZZA MOPED", "ENEMY", "#E2622B"),
    ("walker_box_courier", "BOX COURIER", "ENEMY", "#E2622B"),
    ("tank_giant_parcel", "GIANT PARCEL", "ENEMY", "#E2622B"),
    ("flyer_delivery_drone", "DELIVERY DRONE", "FLYER", "#2F7FD0"),
    ("boss_singing_gorilla", "SINGING GORILLA", "BOSS", "#C62F4A"),
]


# --------------------------------------------------------------------------
# Build + export
# --------------------------------------------------------------------------

def export_model(name):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    builder, Part.scale, _ = MODELS[name]
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    builder(root)
    bpy.context.view_layer.update()
    tris = bm.triangle_count(root)
    path = os.path.join(OUT_DIR, name + ".glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_yup=True, export_apply=True,
                              export_animations=False, export_cameras=False, export_lights=False,
                              export_extras=False)
    return tris


def glb_report(name):
    """Read the exported file back (plain glTF parsing, no Blender) and check the engine conventions."""
    with open(os.path.join(OUT_DIR, name + ".glb"), "rb") as f:
        data = f.read()
    (length,) = struct.unpack_from("<I", data, 12)
    gltf = json.loads(data[20:20 + length])
    nodes, lo, hi, tris, parts, clean = gltf["nodes"], [1e9] * 3, [-1e9] * 3, 0, {}, True

    def walk(i, offset):
        nonlocal tris, clean
        node = nodes[i]
        clean = clean and "rotation" not in node and "scale" not in node and "matrix" not in node
        t = [a + b for a, b in zip(offset, node.get("translation", (0, 0, 0)))]
        if "mesh" in node:
            plo, phi = [1e9] * 3, [-1e9] * 3
            for prim in gltf["meshes"][node["mesh"]]["primitives"]:
                acc = gltf["accessors"][prim["attributes"]["POSITION"]]
                tris += gltf["accessors"][prim["indices"]]["count"] // 3
                for k in range(3):
                    plo[k], phi[k] = min(plo[k], acc["min"][k] + t[k]), max(phi[k], acc["max"][k] + t[k])
            parts[node["name"]] = (plo, phi)
            for k in range(3):
                lo[k], hi[k] = min(lo[k], plo[k]), max(hi[k], phi[k])
        for c in node.get("children", ()):
            walk(c, t)

    roots = gltf["scenes"][gltf.get("scene", 0)]["nodes"]
    for r in roots:
        walk(r, (0, 0, 0))
    flat = all("baseColorTexture" not in m.get("pbrMetallicRoughness", {}) for m in gltf.get("materials", ()))
    flat = flat and not gltf.get("textures") and not gltf.get("images")
    plo, phi = parts[MODELS[name][2]]
    return {
        "tris": tris, "lo": lo, "hi": hi, "parts": list(parts),
        "root_at_origin": len(roots) == 1 and "translation" not in nodes[roots[0]],
        "no_rot_scale": clean, "flat_materials": flat,
        "front_z": (plo[2] + phi[2]) / 2,  # centre of the front-marker part: must be > 0 (front = +Z)
    }


def build(names):
    os.makedirs(OUT_DIR, exist_ok=True)
    ok = True
    for name in names:
        export_model(name)
        r = glb_report(name)
        lo, hi = r["lo"], r["hi"]
        checks = {
            "tris<=3000": r["tris"] <= 3000,
            "front=+Z": r["front_z"] > 0.01,
            "on-ground": -0.002 <= lo[1] <= (0.6 if name.startswith("flyer") else 0.002),
            "centred": abs(lo[0] + hi[0]) < 0.9 and r["root_at_origin"],
            "no-rot/scale": r["no_rot_scale"],
            "flat-mats": r["flat_materials"],
        }
        bad = [k for k, v in checks.items() if not v]
        ok = ok and not bad
        print(f"{name:26s} {r['tris']:5d} tris  {os.path.getsize(os.path.join(OUT_DIR, name + '.glb')) / 1024:6.1f} KB"
              f"  height(+Y) {hi[1]:.2f}  width(X) {hi[0] - lo[0]:.2f}  depth(Z) {lo[2]:+.2f}..{hi[2]:+.2f}"
              f"  minY {lo[1]:.3f}  front-part z {r['front_z']:+.2f}  [{', '.join(r['parts'])}]"
              + (f"  FAILED: {', '.join(bad)}" if bad else "  ok"))
    print("wrote", OUT_DIR)
    return ok


# --------------------------------------------------------------------------
# Renders
# --------------------------------------------------------------------------

def import_model(name):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(OUT_DIR, name + ".glb"))
    objs = [o for o in bpy.data.objects if o not in before]
    return next(o for o in objs if o.parent is None), objs


def render_all(sheet_path=SHEET_PATH, sheet_samples=SHEET_SAMPLES, sprites=True):
    start = time.time()
    os.makedirs(os.path.dirname(sheet_path), exist_ok=True)
    scene, cam, ground = rs.setup_scene()
    right, away = rs.ground_axes(cam)
    lift = 1 / math.sin(math.radians(rs.ELEVATION))  # ground distance per unit of screen height

    # Measure every model at the origin (= centre of the screen) so the grid can be packed row by row.
    items = []
    for name, title, role, colour in SHEET:
        root, objs = import_model(name)
        items.append((name, title, role, colour, root, objs, rs.screen_bounds(cam, objs)))
    rows = [items[i:i + 3] for i in range(0, len(items), 3)]
    tops = [max(it[6][3] for it in row) for row in rows]
    bots = [max(-it[6][2] for it in row) for row in rows]

    # Bands, as fractions of the frame width W (frame height is 2/3 W).
    TITLE_SIZE, NAME_SIZE, ROLE_SIZE, CAPS = 0.0280, 0.0185, 0.0114, 0.73
    TITLE_TOP = 0.017
    TITLE_BAND = TITLE_TOP + TITLE_SIZE * CAPS + 0.013
    GAP_NAME, GAP_ROLE, GAP_ROW = 0.011, 0.008, 0.014
    CAPTION_BAND = GAP_NAME + NAME_SIZE * CAPS + GAP_ROLE + ROLE_SIZE * CAPS + GAP_ROW
    W = (sum(tops) + sum(bots)) / (2 / 3 - TITLE_BAND - len(rows) * CAPTION_BAND)
    W = max(W, 3 * 1.1 * max(it[6][1] - it[6][0] for it in items))
    half_w, half_h = W / 2, W / 3
    print(f"sheet frame {W:.2f} x {2 * half_h:.2f} units ({SHEET_SIZE[0] / W:.0f} px per unit)")

    centre = Vector((0, 0, 0))
    labels = [rs.add_label(cam, TITLE, TITLE_SIZE * W, "#2B3A33", centre, -(half_h - (TITLE_TOP + TITLE_SIZE * CAPS) * W))]
    labels[0].data.space_character = 1.3
    models, y = {}, half_h - TITLE_BAND * W
    for row, top, bot in zip(rows, tops, bots):
        feet_y = y - top
        for col, (name, title, role, colour, root, objs, (x0, x1, _, _)) in enumerate(row):
            col_x = (col - 1) * W / 3
            anchor = right * col_x + away * feet_y * lift
            root.location = anchor - right * (x0 + x1) / 2  # centre the silhouette over its caption
            models[name] = objs
            drop = bot + (GAP_NAME + NAME_SIZE * CAPS) * W
            labels.append(rs.add_label(cam, title, NAME_SIZE * W, "#2B3A33", anchor, drop))
            labels.append(rs.add_label(cam, role, ROLE_SIZE * W, colour, anchor, drop + (GAP_ROLE + ROLE_SIZE * CAPS) * W))
        y = feet_y - bot - CAPTION_BAND * W
    cam.data.ortho_scale = W
    x0, x1, y0, y1 = rs.screen_bounds(cam, [o for objs in models.values() for o in objs])
    print(f"sheet bounds x {x0:.2f}..{x1:.2f} (of +-{half_w:.2f}), y {y0:.2f}..{y1:.2f} (of +-{half_h:.2f})")
    if x0 < -half_w or x1 > half_w or y0 < -half_h or y1 > half_h:
        print("WARNING: sheet models overflow the frame")
    rs.render(scene, sheet_path, SHEET_SIZE, sheet_samples, transparent=False)

    if sprites:  # one model at a time, transparent film, no ground or captions
        os.makedirs(SPRITE_DIR, exist_ok=True)
        for obj in [ground] + labels:
            obj.hide_render = True
        for name, objs in models.items():
            for other in models.values():
                for o in other:
                    o.hide_render = other is not objs
            rs.frame(cam, objs)
            rs.render(scene, os.path.join(SPRITE_DIR, name + ".png"), (SPRITE_SIZE, SPRITE_SIZE), SPRITE_SAMPLES,
                      transparent=True)
    print(f"render total {time.time() - start:.1f}s")


def main(argv):
    flags = [a for a in argv if a.startswith("--")]
    preview = None
    if "--preview" in argv:
        preview = argv[argv.index("--preview") + 1]
    names = [a for a in argv if not a.startswith("--") and a != preview]
    for n in names:
        if n not in MODELS:
            sys.exit(f"unknown model '{n}'; choose from: {', '.join(MODELS)}")
    if "--no-build" not in flags:
        if not build(names or list(MODELS)):
            sys.exit("model checks failed")
    if preview:
        render_all(os.path.join(preview, "sheet_%s_preview.png" % PACK), 10, sprites=False)
    elif "--no-render" not in flags:
        render_all()


if __name__ == "__main__":
    main(sys.argv[1:])
