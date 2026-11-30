#!/usr/bin/env python3
"""Character pack "Tourist Season": locals defend their canal street from tourists.

    python tools/blender/packs/tourist.py                 # build + check + render everything
    python tools/blender/packs/tourist.py build [name..]  # -> assets/models/tourist/<name>.glb
    python tools/blender/packs/tourist.py check           # verify the exported .glb conventions
    python tools/blender/packs/tourist.py render          # -> assets/renders/sheet_tourist.png
                                                          #    assets/sprites/tourist/<name>.png

Reuses the primitives, materials, export settings and render rig of
tools/blender/build_models.py and render_sheet.py (same conventions: Blender +Z up,
models face -Y, origin on the ground under the centre; exported +Y up, facing +Z).
"""
import argparse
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
PACK = "tourist"
MODEL_DIR = os.path.join(bm.ROOT, "assets", "models", PACK)
SPRITE_DIR = os.path.join(bm.ROOT, "assets", "sprites", PACK)
SHEET_PATH = os.path.join(bm.ROOT, "assets", "renders", "sheet_" + PACK + ".png")

# Extra flat colours for this pack (same tuple layout as build_models.MATERIALS).
bm.MATERIALS.update({
    "cobble": ("#B9B4AA", 0.8, 0.0, 0.0),
    "awning_red": ("#E0453A", 0.6, 0.0, 0.0),
    "dutch_orange": ("#F58A1F", 0.55, 0.0, 0.0),
    "delft_blue": ("#2F5FB3", 0.6, 0.0, 0.0),
    "herring_blue": ("#4F86B8", 0.35, 0.0, 0.0),
    "herring_silver": ("#D7E2EA", 0.3, 0.0, 0.0),
    "waffle": ("#E6A64E", 0.7, 0.0, 0.0),
    "waffle_dark": ("#B9722A", 0.7, 0.0, 0.0),
    "syrup": ("#A4500F", 0.15, 0.0, 0.0),
    "cheese": ("#F9CF45", 0.5, 0.0, 0.0),
    "cheese_wax": ("#D93A2B", 0.35, 0.0, 0.0),
    "bike_black": ("#262A30", 0.4, 0.0, 0.0),
    "rope": ("#E6D6AA", 0.8, 0.0, 0.0),
    "wood_dark": ("#7B4C28", 0.7, 0.0, 0.0),
    "barrel_wood": ("#BC7A3E", 0.65, 0.0, 0.0),
    "beer": ("#F5B32B", 0.25, 0.0, 0.0),
    "straw": ("#F3DE9C", 0.75, 0.0, 0.0),
    "shirt_teal": ("#1FB5A6", 0.7, 0.0, 0.0),
    "hibiscus": ("#FF7A96", 0.6, 0.0, 0.0),
    "shorts_khaki": ("#CDBB8C", 0.75, 0.0, 0.0),
    "bag_purple": ("#8A55D6", 0.55, 0.0, 0.0),
    "phone_pink": ("#FF5FA2", 0.4, 0.0, 0.0),
    "sunburn": ("#F28E7C", 0.7, 0.0, 0.0),
    "mouth": ("#7A2430", 0.6, 0.0, 0.0),
    "hair_brown": ("#6A4428", 0.6, 0.0, 0.0),
    "shorts_blue": ("#3F78D8", 0.7, 0.0, 0.0),
    "sash_pink": ("#F0469A", 0.5, 0.0, 0.0),
    "party_yellow": ("#FFD23F", 0.5, 0.0, 0.0),
    "gull_grey": ("#A7B3C0", 0.7, 0.0, 0.0),
    "beak_yellow": ("#F7A81E", 0.5, 0.0, 0.0),
    "chip": ("#F8DA6A", 0.6, 0.0, 0.0),
    "guide_red": ("#E23B3B", 0.6, 0.0, 0.0),
    "trouser_navy": ("#34415E", 0.7, 0.0, 0.0),
    "lanyard_blue": ("#2D7FE0", 0.5, 0.0, 0.0),
    "umbrella_green": ("#4CB963", 0.5, 0.0, 0.0),
})


# --------------------------------------------------------------------------
# Shared bits
# --------------------------------------------------------------------------

def front(c, r, dx, dz, out=0.0):
    """Point on the front (-Y) of a sphere at centre c, offset dx/dz from its middle."""
    return (c[0] + dx, c[1] - math.sqrt(max(r * r - dx * dx - dz * dz, 0.0)) - out, c[2] + dz)


def circle(n, start=0.0, closed=True):
    return [start + 2 * math.pi * k / n for k in range(n + (1 if closed else 0))]


def cobble_base(p, r):
    p.rod("cobble", (0, 0, 0), (0, 0, 0.08), r, r * 0.95, segs=14)


def cart_wheel(p, x0, x1, y, z, r, hub="dutch_orange"):
    """Solid toy wheel on an X axle; the hub pokes out on the x1 side."""
    p.rod("black", (x0, y, z), (x1, y, z), r, segs=12)
    p.rod(hub, (x0, y, z), (x1 + (0.025 if x1 > x0 else -0.025), y, z), r * 0.45, segs=8)


def cheese_wheel(p, r, h, z0=0.0):
    """Gouda in the part's current frame: red wax rim, yellow face."""
    b = h * 0.28
    p.tube("cheese_wax", [(0, 0, z0), (0, 0, z0 + b), (0, 0, z0 + h - b), (0, 0, z0 + h)],
           [r * 0.90, r, r, r * 0.90], segs=12, smooth=1)
    p.rod("cheese", (0, 0, z0 + h), (0, 0, z0 + h + 0.015), r * 0.84, r * 0.82, segs=12)


def smile(p, mat, c, r, dz, w=0.12, teeth=False):
    """Open half-moon grin on the front of a head."""
    pts = [(-w, 0), (w, 0), (w * 0.7, -w * 0.7), (0, -w), (-w * 0.7, -w * 0.7)]
    x, y, z = front(c, r, 0, dz)
    p.prism(mat, pts, 0.06, loc=(x, y + 0.012, z), rot=(90, 0, 0))
    if teeth:
        p.box("white", (x, y - 0.012, z - 0.022), (w * 1.5, 0.03, 0.04))


def canopy(p, colours, apex, r, h, thick=0.04):
    """Open umbrella: one closed shell, one flat colour per panel."""
    n, mesh = len(colours), p.bm
    ax, ay, az = apex

    def ring(rad, z):
        return [mesh.verts.new((ax + rad * math.cos(a), ay + rad * math.sin(a), z)) for a in circle(n, closed=False)]

    top, bot = mesh.verts.new((ax, ay, az)), mesh.verts.new((ax, ay, az - thick))
    mo, ro = ring(r * 0.60, az - h * 0.36), ring(r, az - h)
    mi, ri = ring(r * 0.60, az - h * 0.36 - thick), ring(r * 0.97, az - h - thick * 0.5)
    under = []
    for k in range(n):
        j = (k + 1) % n
        faces = [mesh.faces.new((top, mo[k], mo[j])), mesh.faces.new((mo[k], ro[k], ro[j], mo[j])),
                 mesh.faces.new((ro[k], ri[k], ri[j], ro[j]))]
        under += [mesh.faces.new((bot, mi[j], mi[k])), mesh.faces.new((mi[k], mi[j], ri[j], ri[k]))]
        p._done([], colours[k], faces)
    p._done([top, bot] + mo + ro + mi + ri, "grey_dark", under)


# --------------------------------------------------------------------------
# Defenders (static, on a cobble base; the moving part is its own mesh)
# --------------------------------------------------------------------------

def rapid_herring_cart(root):
    base = Part("base")
    cobble_base(base, 0.95)
    base.box("delft_blue", (0, 0.05, 0.63), (1.30, 0.70, 0.50))
    base.box("white", (0, 0.05, 0.91), (1.42, 0.82, 0.06))  # counter
    fish = [(-0.34, 0), (-0.20, 0.10), (0.04, 0.11), (0.20, 0.03), (0.34, 0.13), (0.34, -0.13), (0.20, -0.03),
            (0.04, -0.11), (-0.20, -0.10)]
    base.prism("white", fish, 0.03, loc=(0, -0.305, 0.63), rot=(90, 0, 0))  # shop sign
    base.ball("delft_blue", (-0.19, -0.325, 0.655), r=0.03, sub=1)
    for sx in (-1, 1):
        cart_wheel(base, sx * 0.66, sx * 0.78, 0.12, 0.38, 0.30)
        base.rod("wood", (sx * 0.50, -0.24, 0.40), (sx * 0.50, -0.24, 0.08), 0.045, segs=6)  # front legs
        base.rod("wood", (sx * 0.42, 0.36, 0.78), (sx * 0.42, 0.88, 0.90), 0.04, segs=6)  # push handles
        base.rod("white", (sx * 0.64, -0.30, 0.92), (sx * 0.64, -0.30, 1.36), 0.03, segs=5)  # awning posts
        base.rod("white", (sx * 0.64, 0.40, 0.92), (sx * 0.64, 0.40, 1.50), 0.03, segs=5)
    base.box("steel", (-0.30, -0.04, 0.955), (0.56, 0.40, 0.04))  # tray of fresh herring
    for k in range(3):
        base.ball("herring_blue", (-0.48 + 0.18 * k, -0.04, 0.99), scale=(0.055, 0.17, 0.04), sub=1)
    base.rod("hose_green", (0.36, -0.02, 0.94), (0.36, -0.02, 1.14), 0.10, segs=8)  # jar of pickles
    base.rod("white", (0.36, -0.02, 1.14), (0.36, -0.02, 1.18), 0.105, segs=8)
    base.at((0, 0.05, 1.45), rot=(11, 0, 0))  # striped awning, sloping to the street
    for i in range(6):
        mat, x = ("awning_red", "white")[i % 2], -0.75 + 0.30 * i
        base.box(mat, (x, 0, 0), (0.30, 1.06, 0.06))
        base.box(mat, (x, -0.53, -0.09), (0.30, 0.05, 0.16))
    base.at()
    base.rod("grey_dark", (0, 0.05, 1.46), (0, 0.05, 1.56), 0.16, 0.13, segs=8)  # launcher mount
    base.build(root)

    arm = Part("arm", origin=(0, 0.05, 1.50))  # the fish flinger: yaw to aim, bend to fire
    coil = []
    for k in range(31):  # spring, cocked back
        t, a = k / 30, k / 30 * 2 * math.pi * 5
        axis = Vector((0, 0.05 + 0.18 * t * t, 1.52 + 0.40 * t))
        nrm = Vector((0, 0.40, -0.36 * t)).normalized()
        coil.append(axis + 0.10 * (math.cos(a) * Vector((1, 0, 0)) + math.sin(a) * nrm))
    arm.tube("steel", coil, 0.028, segs=5, smooth=1)
    arm.at((0, 0.23, 1.92), rot=(-40, 0, 0))
    arm.rod("grey_dark", (0, 0, -0.02), (0, 0, 0.03), 0.15, 0.17, segs=8)  # cup
    arm.ball("herring_blue", (0, -0.02, 0.17), scale=(0.13, 0.48, 0.155), sub=2)  # the herring
    arm.ball("herring_silver", (0, -0.04, 0.12), scale=(0.12, 0.44, 0.13), sub=2)
    arm.prism("herring_blue", [(-0.02, 0.38), (0.20, 0.68), (0.0, 0.58), (-0.20, 0.68)], 0.045,
              loc=(0, 0, 0.15), rot=(0, 90, 0))  # tail
    arm.prism("herring_blue", [(-0.13, 0.02), (-0.20, 0.14), (-0.12, 0.22)], 0.03, loc=(0, 0, 0.15), rot=(0, 90, 0))
    for sx in (-1, 1):
        arm.ball("white", (sx * 0.095, -0.33, 0.18), r=0.055, sub=1)
        arm.ball("black", (sx * 0.128, -0.347, 0.18), r=0.03, sub=1)
    arm.build(root)


def slow_stroopwafel_stand(root):
    base = Part("base")
    cobble_base(base, 0.95)
    base.box("cream", (0, 0.20, 0.55), (1.10, 0.70, 0.94))  # kiosk
    for i in range(5):
        base.box("dutch_orange", (-0.44 + 0.22 * i, -0.155, 0.52), (0.11, 0.02, 0.88))
    base.box("wood", (0, 0.18, 1.05), (1.24, 0.84, 0.07))  # counter
    base.rod("grey_dark", (-0.34, 0.02, 1.085), (-0.34, 0.02, 1.13), 0.21, segs=10)  # waffle iron
    base.rod("waffle", (-0.34, 0.02, 1.13), (-0.34, 0.02, 1.16), 0.16, segs=10)
    for k in range(4):  # stack of fresh ones
        base.rod("waffle" if k % 2 == 0 else "syrup", (0.38, 0.0, 1.085 + 0.04 * k), (0.38, 0.0, 1.125 + 0.04 * k),
                 0.15 if k % 2 == 0 else 0.135, segs=10)
    base.rod("waffle", (0.38, 0.0, 1.245), (0.38, 0.0, 1.285), 0.15, segs=10)
    base.rod("wood", (0, 0.52, 1.08), (0, 0.22, 1.60), 0.06, segs=6)  # sign post
    # syrup: drips off the giant waffle into a sticky puddle on the street
    for x, length in ((-0.30, 0.22), (0.30, 0.30)):
        yl = -math.sqrt(0.36 - x * x)
        y, z = 0.10 + yl * math.cos(math.radians(55)), 1.66 + yl * math.sin(math.radians(55))
        base.tube("syrup", [(x, y, z + 0.05), (x, y - 0.01, z - length)], [0.065, 0.04], segs=6, smooth=1)
        base.ball("syrup", (x, y - 0.01, z - length), r=0.065, sub=1)
    base.tube("syrup", [(0.02, -0.235, 1.22), (0.02, -0.29, 0.95), (0.02, -0.33, 0.50), (0.02, -0.40, 0.10)],
              [0.08, 0.045, 0.035, 0.07], segs=6, smooth=2)
    base.ball("syrup", (0.03, -0.50, 0.085), scale=(0.46, 0.30, 0.04))
    base.ball("syrup", (-0.36, -0.60, 0.085), scale=(0.20, 0.15, 0.035), sub=1)
    base.ball("syrup", (0.42, -0.36, 0.085), scale=(0.16, 0.13, 0.03), sub=1)
    base.build(root)

    waffle = Part("waffle", origin=(0, 0.10, 1.66)).at((0, 0.10, 1.66), rot=(55, 0, 0))  # wobble / spin this
    waffle.rod("waffle", (0, 0, -0.075), (0, 0, -0.02), 0.60, segs=16)
    waffle.rod("syrup", (0, 0, -0.02), (0, 0, 0.02), 0.57, segs=16)
    waffle.rod("waffle", (0, 0, 0.02), (0, 0, 0.075), 0.60, segs=16)
    for sign in (-1, 1):  # diamond grid
        for i in range(-2, 3):
            d = i * 0.21
            half = math.sqrt(0.56 ** 2 - d * d)
            c, s = math.cos(math.radians(45 * sign)), math.sin(math.radians(45 * sign))
            waffle.box("waffle_dark", (-s * d, c * d, 0.08), (2 * half, 0.045, 0.025), rot=(0, 0, 45 * sign))
    waffle.build(root)


def knockback_bike_bell(root):
    base = Part("base")
    cobble_base(base, 1.02)
    base.tube("steel", [(0.17, -0.20, 0.08), (0.17, -0.20, 0.72), (0.17, 0.30, 0.72), (0.17, 0.30, 0.08)],
              0.035, segs=6, smooth=3)  # the bike rack it is locked to
    base.build(root)

    bike = Part("bike")
    wr, fr = 0.36, "bike_black"
    for cy in (-0.56, 0.56):
        cz = 0.485
        bike.tube("black", [(0, cy + wr * math.sin(a), cz - wr * math.cos(a)) for a in circle(10)], 0.045,
                  segs=6, smooth=2)
        for k in range(3):
            a = math.pi * k / 3 + 0.3
            dy, dz = wr * math.cos(a), wr * math.sin(a)
            bike.rod("sprinkler_grey", (0, cy - dy, cz - dz), (0, cy + dy, cz + dz), 0.012, segs=3)
        bike.rod("grey_dark", (-0.05, cy, cz), (0.05, cy, cz), 0.045, segs=6)
        guard = [(0, cy + (wr + 0.075) * math.sin(math.radians(d)), cz - (wr + 0.075) * math.cos(math.radians(d)))
                 for d in (100, 140, 180, 220, 260)]
        bike.tube(fr, guard, 0.055, segs=5, smooth=2, flat=0.35)
    bike.rod(fr, (0, 0.10, 0.50), (0, 0.27, 1.12), 0.04, segs=6)  # seat tube
    bike.rod(fr, (0, -0.40, 0.98), (0, -0.36, 1.24), 0.045, segs=6)  # head tube
    bike.tube(fr, [(0, -0.39, 1.04), (0, -0.20, 0.70), (0, 0.10, 0.50)], 0.04, segs=6, smooth=3)  # step-through
    bike.tube(fr, [(0, -0.38, 1.14), (0, -0.14, 0.86), (0, 0.20, 0.84)], 0.035, segs=6, smooth=3)
    for sx in (-1, 1):
        bike.tube(fr, [(sx * 0.06, -0.40, 0.98), (sx * 0.06, -0.47, 0.74), (sx * 0.06, -0.56, 0.485)], 0.028,
                  segs=5, smooth=2)  # fork
        bike.rod(fr, (sx * 0.06, 0.10, 0.50), (sx * 0.06, 0.56, 0.485), 0.026, segs=5)
        bike.rod(fr, (sx * 0.06, 0.25, 1.02), (sx * 0.06, 0.56, 0.485), 0.024, segs=5)
        bike.rod("steel", (sx * 0.07, 0.82, 0.92), (sx * 0.06, 0.56, 0.485), 0.018, segs=4)  # rack struts
        bike.rod("steel", (0, 0.10, 0.50), (sx * 0.13, 0.10 + sx * 0.10, 0.50 - sx * 0.10), 0.022, segs=4)  # cranks
        bike.box("grey_dark", (sx * 0.17, 0.10 + sx * 0.10, 0.50 - sx * 0.10), (0.12, 0.09, 0.035))
        bike.rod("brown", (sx * 0.36, -0.06, 1.40), (sx * 0.36, 0.10, 1.39), 0.042, segs=6)  # grips
    bike.box(fr, (-0.09, 0.33, 0.50), (0.04, 0.58, 0.16))  # chain case
    bike.ball("brown", (0, 0.29, 1.17), scale=(0.14, 0.23, 0.075))  # saddle
    bike.rod("steel", (0, -0.36, 1.24), (0, -0.35, 1.42), 0.03, segs=6)
    bike.tube("steel", [(-0.36, -0.06, 1.40), (-0.33, -0.30, 1.43), (0, -0.36, 1.42), (0.33, -0.30, 1.43),
                        (0.36, -0.06, 1.40)], 0.028, segs=5, smooth=3)
    bike.box("grey_dark", (0, 0.64, 0.93), (0.22, 0.50, 0.03))  # rack, crate of tulips
    bike.box("wood", (0, 0.66, 1.05), (0.42, 0.46, 0.22))
    bike.box("brown", (0, 0.66, 1.165), (0.36, 0.40, 0.02))
    tulips = [(-0.11, 0.54, "awning_red", 0.04), (0.10, 0.57, "party_yellow", 0.0), (0.0, 0.69, "sash_pink", 0.08),
              (-0.12, 0.80, "dutch_orange", 0.02), (0.12, 0.80, "awning_red", 0.06)]
    for x, y, mat, up in tulips:
        bike.rod("hose_green", (x, y, 1.16), (x, y, 1.36 + up), 0.02, segs=4)
        bike.rod(mat, (x, y, 1.34 + up), (x, y, 1.50 + up), 0.04, 0.075, segs=6)
    bike.build(root)

    pivot = (0, -0.38, 1.42)
    bell = Part("bell", origin=pivot).at(pivot, rot=(10, 0, 0))  # ring it: scale / shake
    bell.rod("steel", (0, 0, -0.02), (0, 0, 0.12), 0.055, segs=6)
    bell.rod("brass_dark", (0, 0, 0.10), (0, 0, 0.17), 0.33, 0.385, segs=14)
    bell.tube("brass", [(0, 0, 0.17), (0, 0, 0.28), (0, 0, 0.38), (0, 0, 0.45), (0, 0, 0.49), (0, 0, 0.51)],
              [0.40, 0.39, 0.34, 0.25, 0.13, 0.03], segs=14, smooth=1)
    bell.ball("brass_dark", (0, 0, 0.52), r=0.055, sub=1)
    bell.rod("steel", (-0.34, -0.06, 0.135), (-0.56, -0.18, 0.15), 0.03, segs=5)  # thumb lever
    bell.ball("black", (-0.58, -0.19, 0.15), r=0.065, sub=1)
    bell.build(root)


def sniper_cheese_catapult(root):
    base = Part("base")
    cobble_base(base, 1.02)
    for sx in (-1, 1):
        base.box("wood", (sx * 0.40, 0.05, 0.30), (0.14, 1.60, 0.14))  # rails
        for y in (-0.52, 0.64):
            cart_wheel(base, sx * 0.48, sx * 0.60, y, 0.27, 0.19, hub="wood")
        base.rod("wood", (sx * 0.40, -0.62, 0.36), (sx * 0.40, -0.25, 1.30), 0.065, segs=6)  # A-frame
        base.rod("wood", (sx * 0.40, 0.14, 0.36), (sx * 0.40, -0.25, 1.30), 0.065, segs=6)
    base.box("wood", (0, -0.70, 0.30), (0.94, 0.14, 0.14))
    base.box("wood", (0, 0.80, 0.30), (0.94, 0.14, 0.14))
    base.rod("wood_dark", (-0.52, -0.25, 1.30), (0.52, -0.25, 1.30), 0.075, segs=8)  # stop bar, padded
    base.rod("rope", (-0.28, -0.25, 1.30), (0.28, -0.25, 1.30), 0.105, segs=8)
    base.rod("wood_dark", (-0.52, 0.10, 0.50), (0.52, 0.10, 0.50), 0.06, segs=8)  # axle and rope skein
    base.rod("rope", (-0.24, 0.10, 0.50), (0.24, 0.10, 0.50), 0.14, segs=8)
    base.rod("rope", (0, 0.86, 1.13), (0, 0.80, 0.37), 0.025, segs=5)  # trigger rope
    base.at((0, -0.36, 0.08))  # spare ammunition
    cheese_wheel(base, 0.25, 0.17)
    base.at((0.03, -0.38, 0.265), rot=(0, 0, 20))
    cheese_wheel(base, 0.23, 0.16)
    base.at()
    base.build(root)

    arm = Part("arm", origin=(0, 0.10, 0.50)).at((0, 0.10, 0.50), rot=(40, 0, 0))  # pitch about X to fire
    arm.box("wood", (0, 0.62, 0), (0.12, 1.56, 0.11))
    arm.rod("rope", (-0.075, 1.02, 0), (0.075, 1.02, 0), 0.085, segs=6)
    arm.rod("wood_dark", (0, 1.40, 0.02), (0, 1.40, 0.12), 0.26, 0.38, segs=10)  # cup
    arm.at((0, 0.10, 0.50), rot=(40, 0, 0))
    arm.frame = arm.frame @ bm._xf((0, 1.40, 0.12))
    cheese_wheel(arm, 0.37, 0.25)
    arm.build(root)


# --------------------------------------------------------------------------
# Nuisances
# --------------------------------------------------------------------------

def swarm_selfie_tourist(root):
    body = Part("body")
    for sx in (-1, 1):
        body.ball("brown", (sx * 0.17, -0.08, 0.06), scale=(0.13, 0.25, 0.06))  # sandals...
        body.rod("white", (sx * 0.17, 0, 0.08), (sx * 0.17, 0, 0.30), 0.105, segs=6)  # ...with socks
        body.rod("skin", (sx * 0.17, 0, 0.30), (sx * 0.17, 0, 0.56), 0.09, 0.11, segs=6)
        body.rod("shorts_khaki", (sx * 0.17, 0, 0.50), (sx * 0.15, 0, 0.80), 0.15, 0.20, segs=8)
    body.rod("shirt_teal", (0, 0, 0.74), (0, 0, 1.24), 0.41, 0.31, segs=10, flat=0.8)
    body.rod("shirt_teal", (0, 0, 1.24), (0, 0, 1.31), 0.31, 0.16, segs=10, flat=0.8)
    for x, y, z, mat in ((-0.20, -0.275, 1.02, "hibiscus"), (0.19, -0.265, 1.10, "party_yellow"),
                         (0.22, -0.275, 0.94, "hibiscus"), (-0.05, -0.30, 0.95, "party_yellow"),
                         (-0.31, -0.13, 1.12, "party_yellow"), (-0.36, -0.10, 0.94, "hibiscus")):
        body.ball(mat, (x, y, z), r=0.055, sub=1)  # loud shirt
    body.rod("bag_purple", (0, 0, 0.76), (0, 0, 0.85), 0.42, 0.405, segs=10, flat=0.8)  # bum bag
    body.ball("bag_purple", (0.02, -0.36, 0.80), scale=(0.25, 0.14, 0.15))
    body.box("gold", (0.02, -0.485, 0.85), (0.30, 0.025, 0.03))
    body.box("black", (0.0, -0.33, 1.13), (0.22, 0.11, 0.15))  # camera on a strap
    body.rod("grey_dark", (0, -0.38, 1.13), (0, -0.46, 1.13), 0.06, segs=8)
    body.tube("shirt_teal", [(0.30, 0, 1.18), (0.58, -0.04, 1.12), (0.66, -0.14, 1.40)], 0.095, segs=6, smooth=2,
              tip=("skin", 0.45))  # left arm: peace sign
    body.ball("skin", (0.67, -0.16, 1.46), r=0.105)
    body.rod("skin", (0.65, -0.17, 1.50), (0.59, -0.18, 1.68), 0.035, segs=5)
    body.rod("skin", (0.69, -0.17, 1.50), (0.76, -0.18, 1.67), 0.035, segs=5)
    body.build(root)

    head = Part("head", origin=(0, 0, 1.28))
    c, r = (0, -0.02, 1.56), 0.36
    head.ball("skin", c, r=r, sub=3)
    for sx in (-1, 1):
        head.ball("black", front(c, r, sx * 0.135, 0.04), r=0.048, sub=1)
        head.ball("sunburn", front(c, r, sx * 0.24, -0.07, -0.02), scale=(0.07, 0.04, 0.05), sub=1)
        head.ball("skin", (sx * 0.36, 0.0, 1.54), r=0.09, sub=1)
    head.ball("sunburn", front(c, r, 0, -0.03, 0.01), r=0.06, sub=1)  # sunburnt nose
    smile(head, "mouth", c, r, -0.12)
    head.at(c, rot=(-13, 0, 0))  # sunhat, pushed back
    head.rod("straw", (0, 0, 0.19), (0, 0, 0.235), 0.60, 0.56, segs=14)
    head.rod("straw", (0, 0, 0.22), (0, 0, 0.50), 0.34, 0.27, segs=12)
    head.rod("awning_red", (0, 0, 0.235), (0, 0, 0.32), 0.347, 0.332, segs=12)
    head.build(root)

    arm = Part("arm_stick", origin=(-0.30, 0, 1.18))  # right arm and the selfie stick
    arm.tube("shirt_teal", [(-0.30, 0, 1.18), (-0.54, -0.16, 1.08), (-0.58, -0.38, 1.28)], 0.095, segs=6, smooth=2,
             tip=("skin", 0.45))
    arm.ball("skin", (-0.58, -0.40, 1.33), r=0.105)
    arm.rod("black", (-0.53, -0.36, 1.26), (-0.63, -0.44, 1.41), 0.045, segs=6)
    arm.rod("steel", (-0.63, -0.44, 1.41), (-1.13, -0.79, 2.08), 0.026, segs=5)
    arm.at((-1.15, -0.80, 2.14), rot=(-22, 0, -56))
    arm.box("phone_pink", (0, 0, 0), (0.25, 0.045, 0.44))
    arm.box("water", (0, 0.024, 0), (0.21, 0.01, 0.38))
    arm.rod("black", (-0.06, -0.02, 0.13), (-0.06, -0.035, 0.13), 0.045, segs=8)
    arm.build(root)


def walker_stag_party(root):
    body = Part("body")
    for sx in (-1, 1):
        body.ball("white", (sx * 0.18, -0.09, 0.08), scale=(0.13, 0.25, 0.09))  # trainers
        body.rod("skin", (sx * 0.18, 0, 0.10), (sx * 0.18, 0, 0.62), 0.10, 0.14, segs=6)
        body.rod("shorts_blue", (sx * 0.17, 0, 0.52), (sx * 0.16, 0, 0.88), 0.17, 0.21, segs=8)
    body.rod("white", (0, 0, 0.84), (0, 0, 1.34), 0.37, 0.35, segs=10, flat=0.75)  # stag-do T-shirt
    body.rod("white", (0, 0, 1.34), (0, 0, 1.40), 0.35, 0.16, segs=10, flat=0.75)
    body.tube("sash_pink", [(-0.27, -0.17, 1.36), (-0.10, -0.275, 1.22), (0.10, -0.275, 1.08), (0.27, -0.18, 0.96)],
              0.06, segs=6, smooth=2)  # groom's sash
    body.rod("skin", (0, 0, 1.36), (0, 0, 1.48), 0.12, segs=8)
    body.tube("white", [(0.36, 0, 1.30), (0.66, 0.0, 1.38), (0.74, -0.05, 1.74)], 0.10, segs=6, smooth=2,
              tip=("skin", 0.35))  # left arm punches the air
    body.ball("skin", (0.75, -0.06, 1.80), r=0.115)
    body.build(root)

    ring = Part("ring", origin=(0, 0, 0.88))  # inflatable flamingo
    ring.tube("flamingo_pink", [(0.50 * math.sin(a), 0.50 * math.cos(a), 0.88) for a in circle(12)], 0.175,
              segs=8, smooth=2)
    ring.tube("flamingo_pink", [(0, -0.56, 0.96), (0, -0.92, 1.12), (0, -0.84, 1.36), (0, -0.92, 1.44)],
              [0.14, 0.105, 0.09, 0.09], segs=7, smooth=3)
    ring.ball("flamingo_pink", (0, -0.95, 1.46), r=0.15, scale=(1, 1.1, 1))
    ring.tube("cream", [(0, -1.05, 1.46), (0, -1.24, 1.41), (0, -1.30, 1.24)], [0.085, 0.07, 0.025], segs=6,
              smooth=3, tip=("black", 0.5))
    for sx in (-1, 1):
        ring.ball("white", (sx * 0.115, -1.01, 1.51), r=0.05, sub=1)
        ring.ball("black", (sx * 0.145, -1.035, 1.51), r=0.028, sub=1)
        ring.ball("flamingo_shade", (sx * 0.62, 0.10, 0.96), scale=(0.09, 0.30, 0.16), rot=(8, 0, sx * -10))
    ring.rod("flamingo_pink", (0, 0.58, 0.94), (0, 0.92, 1.16), 0.15, 0.02, segs=6, flat=0.6)  # tail
    ring.build(root)

    head = Part("head", origin=(0, 0, 1.42))
    c, r = (0, -0.02, 1.70), 0.34
    head.ball("skin", c, r=r, sub=3)
    head.ball("hair_brown", (0, 0.03, 1.80), scale=(0.36, 0.35, 0.30))
    for sx in (-1, 1):
        x, y, z = front(c, r, sx * 0.135, 0.05)
        head.box("black", (x, y, z), (0.13, 0.04, 0.04), rot=(0, sx * 18, 0))  # eyes squeezed shut, laughing
        head.ball("sunburn", front(c, r, sx * 0.23, -0.06, -0.02), scale=(0.075, 0.04, 0.055), sub=1)
        head.ball("skin", (sx * 0.34, 0.0, 1.68), r=0.085, sub=1)
    head.ball("sunburn", front(c, r, 0, -0.02, 0.01), r=0.06, sub=1)
    smile(head, "mouth", c, r, -0.10, w=0.14, teeth=True)
    head.at((0.10, 0.0, 1.98), rot=(0, 18, 0))  # party hat, at a jaunty angle
    head.rod("party_yellow", (0, 0, 0), (0, 0, 0.44), 0.19, 0.0, segs=8)
    head.rod("sash_pink", (0, 0, -0.02), (0, 0, 0.07), 0.20, 0.165, segs=8)
    head.ball("sash_pink", (0, 0, 0.45), r=0.07, sub=1)
    head.build(root)

    arm = Part("arm_pint", origin=(-0.36, 0, 1.30))  # right arm raises the pint
    arm.tube("white", [(-0.36, 0, 1.30), (-0.66, -0.12, 1.20), (-0.70, -0.34, 1.46)], 0.10, segs=6, smooth=2,
             tip=("skin", 0.35))
    arm.ball("skin", (-0.70, -0.36, 1.52), r=0.115)
    arm.rod("beer", (-0.71, -0.42, 1.44), (-0.71, -0.42, 1.80), 0.10, 0.135, segs=8)
    arm.rod("white", (-0.71, -0.42, 1.80), (-0.71, -0.42, 1.87), 0.145, 0.13, segs=8)  # foam
    arm.ball("white", (-0.71, -0.42, 1.88), scale=(0.12, 0.12, 0.06), sub=1)
    arm.ball("white", (-0.80, -0.50, 1.77), scale=(0.05, 0.05, 0.08), sub=1)
    arm.build(root)


def tank_beer_bike(root):
    body = Part("body")
    body.box("grey_dark", (0, 0, 0.36), (1.36, 2.34, 0.10))  # deck
    for sx in (-1, 1):
        for y in (-0.80, 0.80):
            cart_wheel(body, sx * 0.70, sx * 0.86, y, 0.27, 0.27)
        for y in (-0.38, 0.14, 0.66):  # bar stools and pedals
            body.rod("steel", (sx * 0.52, y, 0.40), (sx * 0.52, y, 0.80), 0.035, segs=5)
            body.rod("awning_red", (sx * 0.52, y, 0.80), (sx * 0.52, y, 0.89), 0.14, segs=8)
            body.box("black", (sx * 0.36, y - 0.14, 0.50), (0.12, 0.09, 0.04))
        for y in (-1.05, 1.05):
            body.rod("wood", (sx * 0.62, y, 0.40), (sx * 0.62, y, 1.68), 0.04, segs=6)  # roof posts
    body.box("wood", (0, 0.14, 0.74), (0.46, 1.60, 0.68))  # the bar
    body.box("wood_dark", (0, 0.14, 1.10), (0.66, 1.74, 0.07))
    for x, y in ((-0.18, 0.02), (0.17, 0.30), (-0.16, 0.62), (0.18, 0.84)):  # pints left on the bar
        body.rod("beer", (x, y, 1.135), (x, y, 1.30), 0.065, 0.08, segs=6)
        body.rod("white", (x, y, 1.30), (x, y, 1.345), 0.085, 0.07, segs=6)
    # the keg up front
    body.box("wood_dark", (0, -0.44, 1.17), (0.40, 0.36, 0.08))
    body.tube("barrel_wood", [(-0.36, -0.50, 1.42), (-0.18, -0.50, 1.42), (0.18, -0.50, 1.42), (0.36, -0.50, 1.42)],
              [0.19, 0.25, 0.25, 0.19], segs=10, smooth=1)
    for sx in (-1, 1):
        body.rod("brass_dark", (sx * 0.16, -0.50, 1.42), (sx * 0.22, -0.50, 1.42), 0.26, 0.248, segs=10)
        body.rod("wood_dark", (sx * 0.36, -0.50, 1.42), (sx * 0.37, -0.50, 1.42), 0.16, segs=10)
    body.rod("brass", (0, -0.72, 1.36), (0, -0.86, 1.36), 0.035, segs=6)  # tap
    body.rod("brass", (0, -0.84, 1.36), (0, -0.84, 1.26), 0.03, segs=6)
    body.rod("awning_red", (0, -0.80, 1.38), (0, -0.80, 1.52), 0.03, 0.045, segs=6)
    # steering column, wheel, headlight, bumper
    body.rod("grey_dark", (0, -1.06, 0.40), (0, -0.96, 1.02), 0.04, segs=6)
    body.at((0, -0.95, 1.06), rot=(-64, 0, 0))
    body.tube("black", [(0.17 * math.cos(a), 0.17 * math.sin(a), 0) for a in circle(8)], 0.032, segs=5, smooth=2)
    body.rod("grey_dark", (-0.17, 0, 0), (0.17, 0, 0), 0.02, segs=4)
    body.at()
    body.box("black", (0, -1.19, 0.36), (1.20, 0.07, 0.12))
    for sx in (-1, 1):
        body.ball("party_yellow", (sx * 0.42, -1.21, 0.37), r=0.07, sub=1)
    body.build(root)

    roof = Part("roof", origin=(0, 0, 1.68))  # striped party roof with a giant pint for a sign
    gable = [(-0.86, 0), (0.86, 0), (0.86, 0.06), (0, 0.26), (-0.86, 0.06)]
    for i in range(6):
        roof.prism(("dutch_orange", "white")[i % 2], gable, 0.40, loc=(0, -1.0 + 0.40 * i, 1.68), rot=(90, 0, 0))
    x, y, z = 0, -0.86, 1.90
    roof.rod("beer", (x, y, z), (x, y, z + 0.36), 0.17, 0.20, segs=10)
    roof.rod("white", (x, y, z + 0.36), (x, y, z + 0.44), 0.22, 0.20, segs=10)
    roof.ball("white", (x + 0.05, y, z + 0.45), scale=(0.15, 0.15, 0.07), sub=1)
    roof.ball("white", (x - 0.17, y - 0.12, z + 0.33), scale=(0.07, 0.07, 0.10), sub=1)
    roof.tube("beer", [(x - 0.17, y, z + 0.30), (x - 0.33, y, z + 0.28), (x - 0.33, y, z + 0.12), (x - 0.16, y, z + 0.08)],
              0.035, segs=5, smooth=2)
    roof.build(root)


def flyer_seagull(root):
    body = Part("body")
    body.ball("goose_white", (0, 0.05, 0.36), scale=(0.30, 0.44, 0.26), sub=3)
    body.ball("gull_grey", (0, 0.11, 0.41), scale=(0.265, 0.36, 0.225))  # grey saddle
    body.ball("goose_white", (0, -0.27, 0.48), scale=(0.21, 0.24, 0.22))
    body.prism("goose_white", [(-0.13, 0.36), (0.13, 0.36), (0.24, 0.68), (0.08, 0.62), (0, 0.66), (-0.08, 0.62),
                               (-0.24, 0.68)], 0.05, loc=(0, 0, 0.40), rot=(-8, 0, 0))  # tail
    for sx in (-1, 1):  # feet tucked up
        body.rod("beak_orange", (sx * 0.10, 0.20, 0.16), (sx * 0.11, 0.38, 0.08), 0.03, segs=5)
        body.ball("beak_orange", (sx * 0.11, 0.42, 0.06), scale=(0.07, 0.10, 0.03), sub=1)
    body.build(root)

    head = Part("head", origin=(0, -0.34, 0.52))
    c, r = (0, -0.42, 0.62), 0.19
    head.ball("goose_white", c, r=r)
    head.rod("beak_yellow", (0, -0.56, 0.62), (0, -0.83, 0.585), 0.085, 0.05, segs=6, flat=0.8)
    head.ball("beak_yellow", (0, -0.835, 0.57), r=0.052, sub=1)  # hooked tip
    head.ball("gnome_red", (0, -0.76, 0.535), r=0.03, sub=1)
    head.box("chip", (0.02, -0.80, 0.625), (0.62, 0.085, 0.085), rot=(8, 0, 14))  # one stolen chip
    for sx in (-1, 1):
        head.ball("black", front(c, r, sx * 0.14, 0.065, 0.005), r=0.042, sub=1)
        x, y, z = front(c, r, sx * 0.125, 0.135, 0.01)
        head.box("grey_dark", (x, y, z), (0.14, 0.045, 0.04), rot=(0, sx * -26, 0))  # scheming brow
    head.build(root)

    for sx, name in ((1, "wing_l"), (-1, "wing_r")):  # flap about the local Y axis
        wing = Part(name, origin=(sx * 0.22, 0.02, 0.50)).at((sx * 0.22, 0.02, 0.50), rot=(0, sx * -14, 0))
        wing.prism("gull_grey", [(0, -0.22), (sx * 0.50, -0.36), (sx * 1.18, 0.0), (sx * 0.62, 0.20), (0, 0.28)], 0.055)
        wing.prism("black", [(sx * 0.82, -0.19), (sx * 1.20, 0.0), (sx * 0.84, 0.125)], 0.07)
        wing.prism("white", [(sx * 0.10, 0.24), (sx * 0.62, 0.17), (sx * 0.62, 0.215), (sx * 0.10, 0.29)], 0.065)
        wing.build(root)


def boss_tour_guide(root):
    body = Part("body")
    for sx in (-1, 1):
        body.ball("brown", (sx * 0.17, -0.09, 0.07), scale=(0.12, 0.24, 0.08))
        body.rod("trouser_navy", (sx * 0.17, 0, 0.08), (sx * 0.16, 0, 1.02), 0.115, 0.16, segs=8)
        body.ball("guide_red", (sx * 0.40, 0, 1.70), scale=(0.15, 0.20, 0.12))
    body.rod("guide_red", (0, 0, 0.90), (0, 0, 1.74), 0.40, 0.44, segs=10, flat=0.66)  # tour-company jacket
    body.box("white", (0, -0.285, 1.30), (0.035, 0.03, 0.80))  # zip
    body.rod("skin", (0, 0, 1.72), (0, 0, 1.92), 0.11, segs=8)
    body.rod("lanyard_blue", (-0.13, -0.17, 1.78), (-0.02, -0.325, 1.38), 0.03, segs=5)  # lanyard and pass
    body.rod("lanyard_blue", (0.13, -0.17, 1.78), (0.02, -0.325, 1.38), 0.03, segs=5)
    body.box("white", (0, -0.33, 1.25), (0.24, 0.03, 0.30))
    body.box("lanyard_blue", (0, -0.35, 1.355), (0.24, 0.012, 0.07))
    body.box("skin", (0, -0.35, 1.25), (0.09, 0.012, 0.09))
    for z in (1.17, 1.13):
        body.box("ink", (0, -0.35, z), (0.16, 0.012, 0.02))
    body.build(root)

    head = Part("head", origin=(0, 0, 1.84))
    c, r = (0, -0.02, 2.16), 0.34
    head.ball("skin", c, r=r, sub=3)
    head.ball("hair_brown", (0, 0.07, 2.12), scale=(0.35, 0.33, 0.36))
    for sx in (-1, 1):
        head.ball("black", front(c, r, sx * 0.13, 0.04), r=0.045, sub=1)
        x, y, z = front(c, r, sx * 0.135, 0.15, 0.01)
        head.box("hair_brown", (x, y, z), (0.14, 0.04, 0.035), rot=(0, sx * 14, 0))  # keen eyebrows
        head.ball("skin", (sx * 0.34, 0.0, 2.14), r=0.085, sub=1)
    head.ball("skin_shade", front(c, r, 0, -0.03, 0.01), r=0.055, sub=1)
    x, y, z = front(c, r, 0, -0.15)
    head.rod("mouth", (x, y + 0.03, z), (x, y - 0.012, z), 0.085, segs=8)  # "THIS WAY PLEASE"
    head.ball("tongue", (x, y - 0.005, z - 0.035), scale=(0.05, 0.02, 0.03), sub=1)
    head.ball("guide_red", (0, 0.0, 2.33), scale=(0.355, 0.36, 0.24))  # company cap
    head.box("guide_red", (0, -0.42, 2.34), (0.42, 0.30, 0.045), rot=(-6, 0, 0))
    head.ball("white", (0, -0.32, 2.42), r=0.06, sub=1)
    head.build(root)

    arm_l = Part("arm_megaphone", origin=(0.44, 0, 1.68))
    arm_l.tube("guide_red", [(0.44, 0, 1.68), (0.70, -0.20, 1.52), (0.52, -0.52, 1.82)], 0.105, segs=6, smooth=2)
    arm_l.ball("skin", (0.50, -0.56, 1.86), r=0.11)
    a, b = Vector((0.26, -0.40, 2.00)), Vector((0.62, -1.16, 2.16))
    arm_l.rod("grey_dark", a - (b - a) * 0.10, a, 0.085, 0.075, segs=8)
    arm_l.rod("white", a, b, 0.07, 0.31, segs=10)
    arm_l.rod("guide_red", b, b + (b - a) * 0.06, 0.31, 0.335, segs=10)
    arm_l.rod("grey_dark", a + (b - a) * 0.22, Vector((0.50, -0.56, 1.84)), 0.04, segs=5)  # pistol grip
    arm_l.build(root)

    arm_r = Part("arm_umbrella", origin=(-0.44, 0, 1.68))  # held high so the group can follow
    arm_r.tube("guide_red", [(-0.44, 0, 1.68), (-0.74, -0.04, 1.84), (-0.70, -0.12, 2.20)], 0.105, segs=6, smooth=2)
    arm_r.ball("skin", (-0.70, -0.13, 2.26), r=0.11)
    arm_r.tube("wood", [(-0.60, -0.13, 2.02), (-0.66, -0.13, 1.96), (-0.71, -0.13, 2.04), (-0.70, -0.13, 2.20)],
               0.035, segs=5, smooth=2)  # crook handle
    arm_r.rod("steel", (-0.70, -0.13, 2.20), (-0.62, -0.10, 3.12), 0.022, segs=5)
    canopy(arm_r, ["awning_red", "dutch_orange", "party_yellow", "umbrella_green", "shirt_teal", "lanyard_blue",
                   "bag_purple", "sash_pink"], (-0.62, -0.10, 3.12), 0.88, 0.34)
    arm_r.rod("steel", (-0.62, -0.10, 3.11), (-0.62, -0.10, 3.24), 0.03, 0.012, segs=5)
    arm_r.build(root)


# name: (builder, uniform scale, display name, role, role colour, sheet pose: hover height and yaw in degrees)
TOWER, ENEMY, FLYER, BOSS = "#2F9E55", "#E2622B", "#2F7FC6", "#C62F4A"
MODELS = {
    "rapid_herring_cart": (rapid_herring_cart, 0.86, "HERRING CART", "TOWER", TOWER, 0.0, 0),
    "slow_stroopwafel_stand": (slow_stroopwafel_stand, 0.92, "STROOPWAFEL STAND", "TOWER", TOWER, 0.0, 0),
    "knockback_bike_bell": (knockback_bike_bell, 1.00, "BIKE BELL", "TOWER", TOWER, 0.0, 42),
    "sniper_cheese_catapult": (sniper_cheese_catapult, 1.04, "CHEESE CATAPULT", "TOWER", TOWER, 0.0, 48),
    "swarm_selfie_tourist": (swarm_selfie_tourist, 0.86, "SELFIE TOURIST", "ENEMY", ENEMY, 0.0, 0),
    "walker_stag_party": (walker_stag_party, 0.84, "STAG PARTY", "ENEMY", ENEMY, 0.0, 0),
    "tank_beer_bike": (tank_beer_bike, 0.84, "BEER BIKE", "ENEMY", ENEMY, 0.0, 0),
    "flyer_seagull": (flyer_seagull, 0.88, "SEAGULL", "FLYER", FLYER, 0.75, 0),
    "boss_tour_guide": (boss_tour_guide, 0.89, "TOUR GUIDE", "BOSS", BOSS, 0.0, 0),
}


# --------------------------------------------------------------------------
# Build / export (same exporter settings as build_models.export_model)
# --------------------------------------------------------------------------

def build_model(name):
    builder, Part.scale = MODELS[name][:2]
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    builder(root)
    return root


def blender_bounds(root):
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ v.co for o in root.children_recursive if o.type == "MESH" for v in o.data.vertices]
    return [min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]


def export_model(name):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    root = build_model(name)
    lo, hi = blender_bounds(root)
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


# --------------------------------------------------------------------------
# Check the exported files against the engine conventions
# --------------------------------------------------------------------------

def read_glb(path):
    with open(path, "rb") as f:
        data = f.read()
    magic, _version, _length = struct.unpack_from("<4sII", data, 0)
    assert magic == b"glTF", path
    size, kind = struct.unpack_from("<I4s", data, 12)
    assert kind == b"JSON", path
    return json.loads(data[20:20 + size])


def glb_stats(path):
    """World bounds (glTF space), triangle count and convention flags of one .glb."""
    doc = read_glb(path)
    lo, hi, tris, clean = [math.inf] * 3, [-math.inf] * 3, 0, True

    def walk(index, offset):
        nonlocal tris, clean
        node = doc["nodes"][index]
        if "rotation" in node or "scale" in node or "matrix" in node:
            clean = False
        offset = [offset[i] + node.get("translation", [0, 0, 0])[i] for i in range(3)]
        if "mesh" in node:
            for prim in doc["meshes"][node["mesh"]]["primitives"]:
                acc = doc["accessors"][prim["attributes"]["POSITION"]]
                for i in range(3):
                    lo[i] = min(lo[i], acc["min"][i] + offset[i])
                    hi[i] = max(hi[i], acc["max"][i] + offset[i])
                tris += doc["accessors"][prim["indices"]]["count"] // 3
        for child in node.get("children", []):
            walk(child, offset)

    roots = doc["scenes"][doc.get("scene", 0)]["nodes"]
    for index in roots:
        walk(index, [0, 0, 0])
    flat = not doc.get("textures") and not doc.get("images") and all(
        "baseColorFactor" in m.get("pbrMetallicRoughness", {}) for m in doc["materials"])
    root_at_origin = all("translation" not in doc["nodes"][i] for i in roots)
    return lo, hi, tris, clean, flat, root_at_origin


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
        blo, bhi = blender_bounds(build_model(name))
        lo, hi, tris, clean, flat, root_at_origin = glb_stats(path)
        # Blender (x, y, z) -> glTF (x, z, -y): Blender's -Y front must come out as glTF +Z
        want_lo, want_hi = (blo[0], blo[2], -bhi[1]), (bhi[0], bhi[2], -blo[1])
        axes = all(abs(lo[i] - want_lo[i]) < 2e-3 and abs(hi[i] - want_hi[i]) < 2e-3 for i in range(3))
        grounded = abs(lo[1]) < 0.03
        good = axes and grounded and clean and flat and root_at_origin and tris <= 3000
        ok = ok and good
        print(f"{name:24s} {tris:5d} tris  height(+Y) {hi[1]:.2f}  width(X) {hi[0] - lo[0]:.2f}  "
              f"z {lo[2]:+.2f}..{hi[2]:+.2f}  minY {lo[1]:+.3f}  axes={'ok' if axes else 'BAD'} "
              f"no-rot/scale={'ok' if clean else 'BAD'} flat-materials={'ok' if flat else 'BAD'} "
              f"{'OK' if good else 'FAIL'}")
    print("check:", "all conventions hold" if ok else "FAILED")
    return ok


# --------------------------------------------------------------------------
# Contact sheet (3x3) and sprites, on render_sheet's camera / light / backdrop rig
# --------------------------------------------------------------------------

SHEET_SIZE, SPRITE_SIZE = (1800, 1200), 256
FRAME_W = 18.6  # sheet width in Blender units
COLUMN_X = (-5.9, 0.0, 5.9)
INK = "#2B3A33"
TITLE_SIZE, NAME_SIZE, ROLE_SIZE = 0.50, 0.32, 0.19


def import_model(name):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(MODEL_DIR, name + ".glb"))
    objs = [o for o in bpy.data.objects if o not in before]
    return next(o for o in objs if o.parent is None), objs


def render(sheet_samples=40, sprite_samples=32, sheet_path=SHEET_PATH, sprite_dir=SPRITE_DIR, sprite_size=SPRITE_SIZE,
           sheet=True, sprites=True):
    start = time.time()
    os.makedirs(os.path.dirname(sheet_path), exist_ok=True)
    os.makedirs(sprite_dir, exist_ok=True)
    scene, cam, ground = rs.setup_scene()
    cam.data.ortho_scale = FRAME_W
    right, away = rs.ground_axes(cam)
    lift = 1 / math.sin(math.radians(rs.ELEVATION))  # ground distance per unit of screen height
    half_w, half_h = FRAME_W / 2, FRAME_W * SHEET_SIZE[1] / SHEET_SIZE[0] / 2

    # measure every silhouette at the origin, then lay rows out top-down in screen space
    items = []
    for name, (_, _, title, role, colour, hover, yaw) in MODELS.items():
        root, objs = import_model(name)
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
    labels = [rs.add_label(cam, "TOURIST SEASON", TITLE_SIZE, INK, away * (half_h - 0.92) * lift, 0.0)]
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
        rs.render(scene, sheet_path, SHEET_SIZE, sheet_samples, transparent=False)

    # sprites: one model at a time, transparent film, no ground or captions
    if sprites:
        for obj in [ground] + labels:
            obj.hide_render = True
        for m in items:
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
    ap.add_argument("names", nargs="*", help="models to build (default: all)")
    ap.add_argument("--samples", type=int, default=40, help="Cycles samples for the sheet")
    ap.add_argument("--sprite-samples", type=int, default=32)
    ap.add_argument("--sheet-only", action="store_true")
    ap.add_argument("--sprites-only", action="store_true")
    ap.add_argument("--preview", metavar="DIR", help="write the sheet and 512px sprites to DIR instead of assets/")
    args = ap.parse_args()
    if args.command in ("all", "build"):
        build(args.names)
    if args.command in ("all", "check"):
        if not check() and args.command == "check":
            sys.exit(1)
    if args.command in ("all", "render"):
        kw = dict(sheet_samples=args.samples, sprite_samples=args.sprite_samples, sheet=not args.sprites_only,
                  sprites=not args.sheet_only)
        if args.preview:
            os.makedirs(args.preview, exist_ok=True)
            kw.update(sheet_path=os.path.join(args.preview, "sheet.png"), sprite_dir=args.preview, sprite_size=512)
        render(**kw)


if __name__ == "__main__":
    main()
