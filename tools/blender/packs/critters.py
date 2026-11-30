#!/usr/bin/env python3
"""Character pack "Critter Uprising": the neighbourhood animals want your bins.

    python tools/blender/packs/critters.py                 # build + verify + render everything
    python tools/blender/packs/critters.py build [name..]  # only (re)export .glb files
    python tools/blender/packs/critters.py verify          # re-read the .glb files and check conventions
    python tools/blender/packs/critters.py render [--draft]

Writes assets/models/critters/<name>.glb, assets/sprites/critters/<name>.png
(256x256, transparent) and assets/renders/sheet_critters.png (1800x1200).

Same conventions as build_models.py (whose helpers this reuses): authored
with +Z up and the front facing -Y, exported as glTF binary with +Y up, so
models face +Z in three.js. Origin on the ground under the centre. Each model
is a root empty with a few named child meshes whose origins sit on their
pivot (translation only: no rotation or scale is left on any node).
"""
import json
import math
import os
import struct
import sys
import time

import bpy  # must come first: it registers bmesh/mathutils
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import build_models as bm  # noqa: E402
import render_sheet as rs  # noqa: E402

Part = bm.Part
ROOT = bm.ROOT
OUT_DIR = os.path.join(ROOT, "assets", "models", "critters")
SPRITE_DIR = os.path.join(ROOT, "assets", "sprites", "critters")
SHEET_PATH = os.path.join(ROOT, "assets", "renders", "sheet_critters.png")

# name: (hex, roughness, metallic, emission strength); added to the shared house palette
PACK_MATERIALS = {
    "straw": ("#EBC65A", 0.8, 0.0, 0.0),
    "burlap": ("#DDBB8A", 0.85, 0.0, 0.0),
    "plaid_red": ("#D8392B", 0.7, 0.0, 0.0),
    "plaid_dark": ("#8C1D22", 0.7, 0.0, 0.0),
    "plaid_line": ("#F6D24A", 0.7, 0.0, 0.0),
    "denim": ("#3F6FB5", 0.7, 0.0, 0.0),
    "rubber": ("#3A2A2A", 0.6, 0.0, 0.0),
    "pool_blue": ("#2F86E0", 0.45, 0.0, 0.0),
    "pool_coral": ("#F2584E", 0.45, 0.0, 0.0),
    "water_light": ("#D3F3FF", 0.2, 0.0, 0.0),
    "duck_yellow": ("#FFD23F", 0.4, 0.0, 0.0),
    "leaf_orange": ("#E8862A", 0.7, 0.0, 0.0),
    "star_yellow": ("#FFD23F", 0.5, 0.0, 1.2),
    "cat_fur": ("#3B3547", 0.7, 0.0, 0.0),
    "cat_eye": ("#C6FF4A", 0.3, 0.0, 5.0),
    "pink": ("#F29BB0", 0.6, 0.0, 0.0),
    "fence_wood": ("#DBA968", 0.75, 0.0, 0.0),
    "fence_wood_dark": ("#BD8749", 0.75, 0.0, 0.0),
    "squirrel": ("#D0692B", 0.7, 0.0, 0.0),
    "squirrel_tail": ("#B4521F", 0.7, 0.0, 0.0),
    "squirrel_cream": ("#F6DDB5", 0.7, 0.0, 0.0),
    "acorn": ("#CF9C47", 0.5, 0.0, 0.0),
    "acorn_cap": ("#7A4B26", 0.7, 0.0, 0.0),
    "raccoon_grey": ("#8D939C", 0.7, 0.0, 0.0),
    "raccoon_light": ("#CDD1D6", 0.7, 0.0, 0.0),
    "raccoon_dark": ("#34373E", 0.7, 0.0, 0.0),
    "bin_metal": ("#B4BCC5", 0.35, 0.6, 0.0),
    "bin_dark": ("#7F8892", 0.4, 0.6, 0.0),
    "tortoise_skin": ("#A9C45E", 0.7, 0.0, 0.0),
    "shell": ("#4F8A3C", 0.6, 0.0, 0.0),
    "shell_light": ("#84B64C", 0.6, 0.0, 0.0),
    "shell_rim": ("#3B6C30", 0.6, 0.0, 0.0),
    "plastron": ("#E3D38A", 0.7, 0.0, 0.0),
    "cone_orange": ("#FF6A1A", 0.5, 0.0, 0.0),
    "pigeon_grey": ("#A6B4CB", 0.7, 0.0, 0.0),
    "pigeon_head": ("#6F7F9E", 0.7, 0.0, 0.0),
    "pigeon_dark": ("#566078", 0.7, 0.0, 0.0),
    "pigeon_green": ("#3FA98A", 0.5, 0.0, 0.0),
    "pigeon_purple": ("#9A6CC4", 0.5, 0.0, 0.0),
    "pigeon_pink": ("#E8707A", 0.6, 0.0, 0.0),
    "goggle_glass": ("#C4EDFB", 0.15, 0.0, 0.0),
    "bear": ("#8A5730", 0.75, 0.0, 0.0),
    "bear_dark": ("#6A4122", 0.75, 0.0, 0.0),
    "bear_muzzle": ("#E2BE90", 0.7, 0.0, 0.0),
}
bm.MATERIALS.update(PACK_MATERIALS)


# --------------------------------------------------------------------------
# Small shape helpers on top of build_models.Part
# --------------------------------------------------------------------------

def front_y(c, radii, x, z):
    """y of the front (-Y) surface of an ellipsoid (centre c) at world x, z."""
    k = 1 - ((x - c[0]) / radii[0]) ** 2 - ((z - c[2]) / radii[2]) ** 2
    return c[1] - radii[1] * math.sqrt(max(k, 0.0))


def grass_base(p, r=0.5, h=0.12, tufts=5, flat=1.0, seed=0.4):
    p.rod("lawn_green", (0, 0, 0), (0, 0, h), r, r * 0.88, segs=14, flat=flat)
    for a in range(tufts):
        ang = a * 2 * math.pi / tufts + seed
        x, y = 0.66 * r * math.cos(ang), 0.66 * r * flat * math.sin(ang)
        p.rod("lawn_green", (x, y, h - 0.02), (x * 1.12, y * 1.12, h + 0.17), 0.06, 0.01, segs=4)


def ring(p, mat, R, z, r, n=16, segs=6):
    """Torus lying flat at height z."""
    p.tube(mat, [(R * math.cos(2 * math.pi * k / n), R * math.sin(2 * math.pi * k / n), z) for k in range(n + 1)],
           r, segs=segs, smooth=0)


def striped(p, mats, pts, radii, bands, segs=8, smooth=4):
    """Tube cut along its length into `bands` chunks of alternating material."""
    path, rad = bm._spline(pts, radii, smooth)
    n = len(path) - 1
    per = max(1, round(n / bands))
    for b, i in enumerate(range(0, n, per)):
        j = min(i + per, n)
        p.tube(mats[b % len(mats)], path[i:j + 1], rad[i:j + 1], segs=segs, smooth=0)


def star(p, mat, loc, R, rin, rot, thick=0.05, points=5):
    pts = []
    for i in range(points * 2):
        a = math.pi / 2 + i * math.pi / points
        rr = R if i % 2 == 0 else rin
        pts.append((rr * math.cos(a), rr * math.sin(a)))
    p.prism(mat, pts, thick, loc=loc, rot=rot)


def bin_lid(p, r=0.5):
    """Dustbin lid authored lying flat at the local origin, handle up (+Z)."""
    p.rod("bin_metal", (0, 0, 0), (0, 0, 0.06), r, r, segs=14)
    p.rod("bin_dark", (0, 0, 0.06), (0, 0, 0.085), r * 0.93, r * 0.88, segs=14)
    p.rod("bin_metal", (0, 0, 0.085), (0, 0, 0.20), r * 0.88, r * 0.40, segs=14)
    for sx in (-1, 1):
        p.box("bin_dark", (sx * 0.22 * r, 0, 0.24), (0.045, 0.06, 0.12))
    p.box("bin_dark", (0, 0, 0.30), (0.54 * r, 0.06, 0.045))


# --------------------------------------------------------------------------
# Defenders
# --------------------------------------------------------------------------

def rapid_scarecrow(root):
    base = Part("base")
    grass_base(base, 0.52, 0.12, 6)
    base.rod("wood", (0, 0, 0.10), (0, 0, 1.02), 0.055, segs=6)
    base.build(root)

    body = Part("body", origin=(0, 0, 1.0))  # yaw this to aim
    for sx in (-1, 1):  # dangling denim legs with straw cuffs
        body.rod("denim", (sx * 0.17, 0, 1.02), (sx * 0.22, -0.03, 0.46), 0.14, 0.12, segs=6)
        for k in (-1, 0, 1):
            body.rod("straw", (sx * 0.22 + k * 0.06, -0.03, 0.50), (sx * 0.23 + k * 0.11, -0.05, 0.28), 0.05, 0.0, segs=4)
    body.box("plaid_red", (0, 0, 1.32), (0.74, 0.44, 0.70))  # boxy plaid shirt
    for z in (1.12, 1.42):
        body.box("plaid_dark", (0, 0, z), (0.755, 0.455, 0.09))
    for x in (-0.21, 0.21):
        body.box("plaid_dark", (x, 0, 1.32), (0.09, 0.455, 0.705))
    for z in (1.27, 1.57):
        body.box("plaid_line", (0, 0, z), (0.765, 0.465, 0.025))
    body.box("plaid_line", (0, 0, 1.32), (0.025, 0.465, 0.71))
    body.box("denim", (0.02, -0.235, 1.07), (0.15, 0.02, 0.15), rot=(0, 12, 0))  # patch
    for k in range(7):  # straw poking out of the hem and the collar
        x = -0.30 + k * 0.10
        body.rod("straw", (x, -0.17, 0.99), (x * 1.15, -0.23, 0.80), 0.05, 0.0, segs=4)
    for k in range(7):
        a = k * 2 * math.pi / 7 + 0.3
        body.rod("straw", (0.13 * math.cos(a), 0.12 * math.sin(a), 1.67),
                 (0.36 * math.cos(a), 0.32 * math.sin(a), 1.74), 0.06, 0.0, segs=4)
    body.rod("wood", (-0.98, 0, 1.55), (1.02, 0, 1.55), 0.045, segs=6)  # crossbar
    # left arm rests on the crossbar, straw hand drooping
    striped(body, ["plaid_red", "plaid_dark"], [(0.36, 0, 1.56), (0.66, 0, 1.56), (0.90, 0, 1.52)],
            [0.125, 0.12, 0.115], 5, segs=6, smooth=3)
    for k in range(5):
        a = (k - 2) * 0.5
        body.rod("straw", (0.88, 0, 1.52), (1.14, -0.10 * math.sin(a * 2), 1.48 + 0.16 * math.sin(a)), 0.055, 0.0, segs=4)
    # right arm brandishes the slingshot
    striped(body, ["plaid_red", "plaid_dark"], [(-0.36, 0, 1.56), (-0.66, -0.06, 1.62), (-0.90, -0.16, 1.76)],
            [0.125, 0.12, 0.115], 5, segs=6, smooth=3)
    body.ball("straw", (-0.95, -0.20, 1.80), r=0.125)
    body.build(root)

    sling = Part("slingshot", origin=(-0.95, -0.20, 1.80))
    sling.rod("brown", (-0.95, -0.22, 1.62), (-0.95, -0.22, 2.00), 0.055, segs=6)
    tips = [(-1.23, -0.22, 2.40), (-0.67, -0.22, 2.40)]
    for tip in tips:
        sling.rod("brown", (-0.95, -0.22, 1.98), tip, 0.06, 0.05, segs=6)
        sling.ball("brown", tip, r=0.065, sub=1)
    sling.tube("lipstick", [tips[0], (-1.10, -0.16, 2.14), (-0.95, -0.14, 2.04), (-0.80, -0.16, 2.14), tips[1]],
               0.032, segs=4, smooth=3)
    sling.box("rubber", (-0.95, -0.14, 2.04), (0.14, 0.04, 0.08))  # pouch
    sling.ball("sprinkler_grey", (-0.95, -0.17, 2.07), r=0.06, sub=1)  # pebble
    sling.build(root)

    head = Part("head", origin=(0, 0, 1.66))
    c, r = (0, 0, 1.98), 0.35
    head.ball("burlap", c, r=r, sub=3)
    for sx, er in ((-1, 0.058), (1, 0.078)):  # mismatched button eyes
        y = front_y(c, (r, r, r), sx * 0.135, 2.04)
        head.rod("black", (sx * 0.135, y + 0.02, 2.04), (sx * 0.14, y - 0.025, 2.04), er, segs=8)
    head.rod("beak_orange", (0, -0.33, 1.95), (0, -0.62, 1.93), 0.072, 0.0, segs=6)  # carrot nose
    for k in range(-2, 3):  # stitched smile
        x, z = k * 0.068, 1.815 + 0.015 * k * k
        head.box("black", (x, front_y(c, (r, r, r), x, z) - 0.005, z), (0.046, 0.03, 0.028), rot=(0, -k * 13, 0))
    for sx in (-1, 1):  # straw hair under the hat
        for k in range(3):
            head.rod("straw", (sx * 0.28, -0.08 + k * 0.10, 2.16), (sx * 0.51, -0.14 + k * 0.14, 1.97 + 0.03 * k),
                     0.06, 0.0, segs=4)
    head.at((0, 0.01, 2.20), rot=(-7, 0, 6))  # straw hat, tipped back
    head.rod("straw", (0, 0, 0), (0, 0, 0.045), 0.58, 0.56, segs=12)
    head.rod("straw", (0, 0, 0.045), (0, 0, 0.38), 0.32, 0.23, segs=10)
    head.rod("plaid_red", (0, 0, 0.045), (0, 0, 0.125), 0.333, 0.314, segs=10)
    head.at()
    head.build(root)


def slow_kiddie_pool(root):
    base = Part("base")
    grass_base(base, 1.14, 0.06, 0)
    base.rod("pool_blue", (0, 0, 0.06), (0, 0, 0.10), 0.92, 0.92, segs=16)
    for z, mat in ((0.195, "pool_blue"), (0.435, "white"), (0.675, "pool_coral")):
        ring(base, mat, 0.92, z, 0.135)
    base.rod("water", (0, 0, 0.10), (0, 0, 0.57), 0.86, 0.86, segs=16)
    for x, y, w, a in ((0.40, -0.42, 0.20, 20), (0.46, 0.24, 0.16, -30), (-0.42, 0.34, 0.18, 60), (-0.05, 0.55, 0.14, 0)):
        base.ball("water_light", (x, y, 0.572), scale=(w, 0.045, 0.012), rot=(0, 0, a), sub=1)  # ripples
    base.build(root)

    duck = Part("duck", origin=(-0.24, -0.20, 0.57)).at((-0.24, -0.20, 0.55), rot=(0, 0, -28))  # bobs and spins
    duck.ball("duck_yellow", (0, 0.04, 0.13), scale=(0.25, 0.31, 0.19))
    duck.rod("duck_yellow", (0, 0.26, 0.20), (0, 0.44, 0.36), 0.11, 0.0, segs=6, flat=0.7)  # tail
    for sx in (-1, 1):
        duck.ball("duck_yellow", (sx * 0.23, 0.06, 0.17), scale=(0.06, 0.18, 0.10), sub=1)
        duck.ball("black", (sx * 0.105, front_y((0, -0.16, 0.42), (0.18, 0.18, 0.18), sx * 0.105, 0.47), 0.47), r=0.036, sub=1)
    duck.ball("duck_yellow", (0, -0.16, 0.42), r=0.18)
    duck.rod("beak_orange", (0, -0.30, 0.40), (0, -0.47, 0.385), 0.09, 0.055, segs=6, flat=0.45)
    duck.at()
    duck.build(root)

    hose = Part("hose", origin=(0.30, 0.92, 0.80))
    hose.tube("hose_green", [(0.86, 1.36, 0.085), (0.62, 1.16, 0.085), (0.42, 1.02, 0.32), (0.31, 0.92, 0.86),
                             (0.22, 0.70, 1.27), (0.12, 0.38, 1.40)], 0.078, segs=6, smooth=3)
    hose.rod("brass", (0.13, 0.41, 1.40), (0.06, 0.14, 1.385), 0.105, 0.075, segs=6)
    hose.rod("brass_dark", (0.06, 0.14, 1.385), (0.045, 0.07, 1.38), 0.08, 0.05, segs=6)
    hose_obj = hose.build(root)

    spray = Part("spray", origin=(0.30, 0.92, 0.80))  # optional water FX, child of hose
    tip = Vector((0.045, 0.06, 1.375))
    for k in range(1, 7):
        spray.ball("water", tip + Vector((-0.03 * k, -0.22 * k, 0.09 * k - 0.035 * k * k)), r=0.115 - 0.009 * k, sub=1)
    spray.build(hose_obj, parent_origin=hose.origin)


def knockback_rake_trap(root):
    base = Part("base")
    grass_base(base, 0.86, 0.10, 7)
    for x, y, a, mat in ((0.46, 0.34, 40, "leaf_orange"), (-0.50, 0.10, -20, "plaid_line"), (0.30, -0.30, 100, "leaf_orange")):
        base.prism(mat, [(0, 0.13), (0.075, 0), (0, -0.13), (-0.075, 0)], 0.02, loc=(x, y, 0.112), rot=(0, 0, a))
    base.build(root)

    pivot, tilt = (0, -0.52, 0.14), 46
    rake = Part("rake", origin=pivot).at(pivot, rot=(tilt, 0, 0))  # rotate about local X to spring it
    rake.rod("wood", (0, 0.02, 0), (0, 1.80, 0), 0.065, segs=6)
    rake.rod("brown", (0, 1.72, 0), (0, 1.82, 0), 0.074, segs=6)
    rake.box("gnome_red", (0, 0, 0), (1.08, 0.11, 0.10))
    for sx in (-1, 1):
        rake.rod("gnome_red", (0, 0.34, 0), (sx * 0.38, 0.02, 0), 0.032, segs=4)
    for k in range(8):
        x = -0.455 + k * 0.13
        rake.rod("steel", (x, 0, 0.02), (x, -0.08, 0.37), 0.042, 0.015, segs=4)
    rake.at()
    rake.build(root)

    c, s = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
    tip = Vector((0, pivot[1] + 1.80 * c, pivot[2] + 1.80 * s))
    fx = Part("star", origin=tuple(tip))  # optional impact FX
    star(fx, "star_yellow", tip + Vector((0, -0.07, 0.10)), 0.31, 0.135, (90, 0, -20), thick=0.05)
    star(fx, "white", tip + Vector((-0.40, -0.02, 0.22)), 0.11, 0.045, (90, 0, -20), thick=0.03, points=4)
    star(fx, "white", tip + Vector((0.36, -0.02, -0.04)), 0.09, 0.038, (90, 0, -20), thick=0.03, points=4)
    for rho, a0, a1 in ((1.62, 14, 36), (1.25, 10, 34)):  # whoosh arcs under the handle
        arc = [(0, pivot[1] + rho * math.cos(math.radians(a)), pivot[2] + rho * math.sin(math.radians(a)))
               for a in (a0, (a0 + a1) / 2, a1)]
        fx.tube("white", arc, [0.008, 0.026, 0.008], segs=4, smooth=3)
    fx.build(root)


def sniper_fence_cat(root):
    base = Part("base")
    base.rod("lawn_green", (0, 0, 0), (0, 0, 0.10), 0.98, 0.90, segs=14, flat=0.5)
    for x, y in ((-0.5, -0.26), (0.1, -0.33), (0.62, -0.2), (-0.2, 0.3), (0.45, 0.28)):
        base.rod("lawn_green", (x, y, 0.08), (x * 1.08, y * 1.15, 0.27), 0.06, 0.01, segs=4)
    for sx in (-1, 1):  # posts
        base.box("fence_wood_dark", (sx * 0.76, 0, 0.67), (0.18, 0.18, 1.22))
        base.box("fence_wood", (sx * 0.76, 0, 1.31), (0.24, 0.24, 0.06))
    for k in range(4):  # planks
        base.box("fence_wood" if k % 2 == 0 else "fence_wood_dark", (-0.45 + 0.30 * k, 0, 0.58), (0.285, 0.07, 0.98))
    base.box("fence_wood_dark", (0, 0, 1.105), (1.36, 0.30, 0.07))  # top rail the cat sits on
    base.build(root)

    body = Part("body", origin=(0, 0, 1.14))
    body.ball("cat_fur", (0, 0.03, 1.47), scale=(0.28, 0.28, 0.36), sub=3)
    body.ball("white", (0, -0.15, 1.52), scale=(0.15, 0.12, 0.20))  # bib
    for sx in (-1, 1):
        body.ball("cat_fur", (sx * 0.22, 0.05, 1.28), scale=(0.14, 0.22, 0.15))
        body.rod("cat_fur", (sx * 0.095, -0.17, 1.52), (sx * 0.095, -0.17, 1.18), 0.072, 0.066, segs=6)
        body.ball("white", (sx * 0.095, -0.19, 1.17), scale=(0.078, 0.10, 0.048))  # socks
    body.tube("cat_fur", [(0.06, 0.24, 1.25), (0.42, 0.24, 1.22), (0.70, 0.14, 1.36), (0.84, 0.04, 1.62),
                          (0.76, 0.0, 1.88), (0.60, 0.0, 1.84), (0.61, 0.0, 1.68)],
              [0.08, 0.08, 0.078, 0.074, 0.07, 0.064, 0.054], segs=6, smooth=3, tip=("white", 0.72))
    body.build(root)

    head = Part("head", origin=(0, -0.04, 1.72))  # yaw this to aim
    c, rad = (0, -0.06, 1.93), (0.31, 0.26, 0.25)
    head.ball("cat_fur", c, scale=rad, sub=3)
    for sx in (-1, 1):
        ear = [(-0.11, 0), (0.11, 0), (sx * 0.05, 0.27)]
        head.prism("cat_fur", ear, 0.08, loc=(sx * 0.185, -0.04, 2.09), rot=(90, 0, 0))
        head.prism("pink", [(x * 0.55, y * 0.55 + 0.03) for x, y in ear], 0.02, loc=(sx * 0.185, -0.085, 2.09), rot=(90, 0, 0))
        ex, ez = sx * 0.13, 1.955
        ey = front_y(c, rad, ex, ez)
        head.ball("cat_eye", (ex, ey + 0.005, ez), scale=(0.09, 0.035, 0.065))  # the glow
        head.box("black", (ex, ey - 0.028, ez - 0.008), (0.024, 0.02, 0.085))
        head.box("cat_fur", (ex, ey - 0.012, ez + 0.052), (0.22, 0.07, 0.055), rot=(0, sx * 9, 0))  # smug half-lid
        head.ball("white", (sx * 0.058, -0.305, 1.845), scale=(0.078, 0.06, 0.06))  # muzzle
        for dz in (0.045, -0.035):
            head.rod("white", (sx * 0.11, -0.33, 1.85), (sx * 0.38, -0.30, 1.85 + dz), 0.011, segs=3)  # whiskers
    head.ball("pink", (0, -0.355, 1.885), r=0.032, sub=1)
    head.build(root)


# --------------------------------------------------------------------------
# Nuisances
# --------------------------------------------------------------------------

def swarm_squirrel(root):
    body = Part("body")
    for sx in (-1, 1):
        body.ball("squirrel_tail", (sx * 0.23, -0.22, 0.07), scale=(0.13, 0.25, 0.07))
    body.ball("squirrel", (0, 0.04, 0.50), scale=(0.38, 0.38, 0.48), sub=3)
    body.ball("squirrel_cream", (0, -0.12, 0.48), scale=(0.28, 0.29, 0.38))
    for sx in (-1, 1):  # arms hug the acorn
        body.tube("squirrel", [(sx * 0.29, -0.06, 0.80), (sx * 0.33, -0.30, 0.72), (sx * 0.16, -0.46, 0.72)], 0.08,
                  segs=6, smooth=2)
        body.ball("squirrel_tail", (sx * 0.15, -0.50, 0.72), r=0.085, sub=1)
    body.at((0, -0.47, 0.64), rot=(-8, 0, 10))  # the acorn
    body.ball("acorn", (0, 0, 0), scale=(0.17, 0.17, 0.21))
    body.ball("acorn_cap", (0, 0, 0.115), scale=(0.195, 0.195, 0.115))
    body.rod("acorn_cap", (0, 0, 0.21), (0.02, 0, 0.30), 0.035, 0.03, segs=5)
    body.at()
    body.build(root)

    head = Part("head", origin=(0, -0.02, 0.92))
    c, rad = (0, -0.08, 1.10), (0.335, 0.31, 0.29)
    head.ball("squirrel", c, scale=rad, sub=3)
    for sx in (-1, 1):
        head.ball("squirrel_cream", (sx * 0.17, -0.27, 1.01), r=0.145)  # cheeks stuffed with loot
        ex, ez = sx * 0.16, 1.185
        ey = front_y(c, rad, ex, ez)
        head.ball("black", (ex, ey + 0.012, ez), r=0.062, sub=1)
        head.ball("white", (ex - 0.022, ey - 0.04, ez + 0.022), r=0.022, sub=1)
        head.ball("squirrel", (sx * 0.21, -0.02, 1.40), scale=(0.085, 0.05, 0.14), rot=(0, sx * 14, 0))
        head.rod("squirrel_tail", (sx * 0.225, -0.02, 1.50), (sx * 0.26, -0.02, 1.62), 0.035, 0.0, segs=4)
    head.ball("brown", (0, -0.395, 1.085), r=0.048, sub=1)
    head.box("white", (0, -0.385, 0.955), (0.09, 0.03, 0.085))  # buck teeth
    head.build(root)

    tail = Part("tail", origin=(0, 0.34, 0.24))  # the enormous tail
    tail.tube("squirrel_tail", [(0, 0.34, 0.22), (0, 0.80, 0.45), (0, 0.96, 1.00), (0, 0.74, 1.46), (0, 0.44, 1.60),
                                (0, 0.27, 1.44)], [0.12, 0.25, 0.34, 0.32, 0.24, 0.11], segs=8, smooth=3,
              tip=("squirrel_cream", 0.82))
    tail.build(root)


def walker_raccoon(root):
    body = Part("body")
    for sx in (-1, 1):
        body.rod("raccoon_dark", (sx * 0.19, 0, 0.46), (sx * 0.20, 0, 0.08), 0.15, 0.12, segs=6)
        body.ball("raccoon_dark", (sx * 0.21, -0.10, 0.07), scale=(0.14, 0.25, 0.07))
    body.ball("raccoon_grey", (0, 0, 0.92), scale=(0.44, 0.38, 0.56), sub=3)
    body.ball("raccoon_light", (0, -0.13, 0.88), scale=(0.31, 0.28, 0.42))
    body.build(root)

    tail = Part("tail", origin=(0, 0.30, 0.50))
    striped(tail, ["raccoon_grey", "raccoon_dark"], [(0, 0.30, 0.50), (-0.12, 0.72, 0.42), (-0.36, 1.00, 0.70),
                                                    (-0.44, 1.00, 1.14)], [0.11, 0.19, 0.19, 0.07], 7, segs=8, smooth=4)
    tail.build(root)

    head = Part("head", origin=(0, 0, 1.42))
    c, rad = (0, -0.04, 1.72), (0.46, 0.36, 0.34)
    head.ball("raccoon_grey", c, scale=rad, sub=3)
    for sx in (-1, 1):
        head.rod("raccoon_light", (sx * 0.36, -0.05, 1.66), (sx * 0.64, -0.02, 1.55), 0.14, 0.0, segs=5)  # cheek ruff
        mx, mz = sx * 0.19, 1.76
        my = front_y(c, rad, mx, mz)
        head.ball("raccoon_dark", (mx, my + 0.02, mz), scale=(0.19, 0.06, 0.105), rot=(0, sx * 16, 0))  # bandit mask
        head.ball("white", (sx * 0.17, my - 0.022, mz + 0.005), r=0.052, sub=1)
        head.ball("black", (sx * 0.165, my - 0.062, mz + 0.005), r=0.028, sub=1)
        bx, bz = sx * 0.20, 1.895
        head.ball("white", (bx, front_y(c, rad, bx, bz) + 0.015, bz), scale=(0.16, 0.05, 0.045), rot=(0, sx * 16, 0))
        head.ball("raccoon_grey", (sx * 0.31, -0.02, 2.02), scale=(0.125, 0.06, 0.135))
        head.ball("raccoon_dark", (sx * 0.31, -0.065, 2.02), scale=(0.07, 0.03, 0.08), sub=1)
    head.ball("white", (0, -0.36, 1.63), scale=(0.175, 0.15, 0.115))
    head.ball("black", (0, -0.50, 1.665), r=0.058, sub=1)
    head.build(root)

    arm_l = Part("arm_shield", origin=(0.40, 0, 1.30))
    arm_l.tube("raccoon_grey", [(0.40, 0, 1.30), (0.66, -0.20, 1.14), (0.56, -0.44, 1.10)], 0.105, segs=6, smooth=2)
    arm_l.ball("raccoon_dark", (0.54, -0.47, 1.10), r=0.11, sub=1)
    arm_l.at((0.54, -0.53, 1.08), rot=(98, 0, -8))  # dustbin lid as a shield, handle outwards
    bin_lid(arm_l, 0.52)
    arm_l.at()
    arm_l.build(root)

    arm_r = Part("arm_fork", origin=(-0.40, 0, 1.30))
    arm_r.tube("raccoon_grey", [(-0.40, 0, 1.30), (-0.66, -0.12, 1.26), (-0.76, -0.26, 1.50)], 0.105, segs=6, smooth=2)
    arm_r.ball("raccoon_dark", (-0.77, -0.28, 1.54), r=0.11, sub=1)
    arm_r.at((-0.77, -0.30, 1.54), rot=(0, -12, 0))  # a stolen fork
    arm_r.rod("steel", (0, 0, -0.30), (0, 0, 0.46), 0.036, segs=6)
    arm_r.box("steel", (0, 0, 0.47), (0.24, 0.045, 0.07))
    for k in (-1, 0, 1):
        arm_r.rod("steel", (k * 0.095, 0, 0.48), (k * 0.095, 0, 0.74), 0.03, 0.012, segs=4)
    arm_r.at()
    arm_r.build(root)


def tank_cone_tortoise(root):
    cy = 0.20  # shell centre; the head sticks out in front
    body = Part("body")
    for sx in (-1, 1):
        for y0, y1 in ((cy - 0.62, cy - 0.72), (cy + 0.64, cy + 0.72)):
            body.rod("tortoise_skin", (sx * 0.62, y0, 0.44), (sx * 0.71, y1, 0.07), 0.20, 0.235, segs=8)
            for k in (-1, 0, 1):
                body.ball("cream", (sx * 0.71 + k * 0.12, y1 - 0.215, 0.055), r=0.055, sub=1)
    body.ball("plastron", (0, cy, 0.46), scale=(0.80, 0.96, 0.24))
    body.ball("shell_rim", (0, cy, 0.57), scale=(0.95, 1.11, 0.15))
    c, rad = Vector((0, cy, 0.62)), Vector((0.86, 1.02, 0.56))
    body.ball("shell", tuple(c), scale=tuple(rad), sub=3)
    for k in range(6):  # raised scutes
        a, e = k * math.pi / 3, math.radians(33)
        d = Vector((math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)))
        body.ball("shell_light", tuple(c + Vector((rad.x * d.x, rad.y * d.y, rad.z * d.z)) * 0.72), r=0.33)
    body.rod("tortoise_skin", (0, cy + 0.98, 0.42), (0, cy + 1.24, 0.30), 0.10, 0.0, segs=6)  # tail
    body.build(root)

    head = Part("head", origin=(0, cy - 0.85, 0.52))
    head.tube("tortoise_skin", [(0, cy - 0.80, 0.52), (0, cy - 1.20, 0.70), (0, cy - 1.42, 0.97)], [0.21, 0.17, 0.17],
              segs=8, smooth=3)
    hc, hr = (0, cy - 1.50, 1.05), (0.28, 0.33, 0.255)
    head.ball("tortoise_skin", hc, scale=hr, sub=3)
    for sx in (-1, 1):
        ex, ez = sx * 0.165, 1.13
        ey = front_y(hc, hr, ex, ez)
        head.ball("white", (ex, ey + 0.035, ez), r=0.09)
        head.ball("black", (ex + sx * 0.012, ey - 0.035, ez - 0.012), r=0.045, sub=1)
        head.box("tortoise_skin", (ex, ey + 0.01, ez + 0.075), (0.22, 0.16, 0.07), rot=(0, sx * -10, 0))  # determined lids
    mz = 0.975
    head.box("black", (0, front_y(hc, hr, 0, mz) + 0.005, mz), (0.26, 0.04, 0.026))  # mouth
    head.build(root)

    cone = Part("cone", origin=(0, cy, 1.14)).at((0, cy, 1.125), rot=(6, -7, 0))  # wobbles
    cone.box("cone_orange", (0, 0, 0.03), (0.68, 0.68, 0.06))
    cone.rod("cone_orange", (0, 0, 0.06), (0, 0, 0.40), 0.26, 0.19, segs=10)
    cone.rod("white", (0, 0, 0.40), (0, 0, 0.64), 0.19, 0.14, segs=10)
    cone.rod("cone_orange", (0, 0, 0.64), (0, 0, 0.94), 0.14, 0.075, segs=10)
    cone.at()
    cone.build(root)


def flyer_pigeon(root):
    body = Part("body")
    body.ball("pigeon_grey", (0, 0.06, 0.54), scale=(0.46, 0.56, 0.44), sub=3)
    body.ball("pigeon_purple", (0, -0.27, 0.62), scale=(0.31, 0.28, 0.24))
    body.ball("pigeon_green", (0, -0.22, 0.84), scale=(0.28, 0.25, 0.17))
    body.prism("pigeon_dark", [(-0.20, 0), (0.20, 0), (0.34, 0.52), (0.17, 0.47), (0, 0.56), (-0.17, 0.47), (-0.34, 0.52)],
               0.06, loc=(0, 0.50, 0.54), rot=(12, 0, 0))  # tail fan
    for sx in (-1, 1):  # tucked feet
        body.rod("pigeon_pink", (sx * 0.15, -0.04, 0.17), (sx * 0.15, -0.17, 0.035), 0.04, segs=5)
        for k in (-1, 0, 1):
            body.rod("pigeon_pink", (sx * 0.15, -0.17, 0.035), (sx * 0.15 + k * 0.08, -0.31, 0.03), 0.028, 0.02, segs=4)
    body.build(root)

    head = Part("head", origin=(0, -0.26, 0.88))
    c, r = (0, -0.30, 1.04), 0.27
    head.ball("pigeon_head", c, r=r, sub=3)
    head.rod("beak_orange", (0, -0.53, 0.99), (0, -0.77, 0.94), 0.078, 0.025, segs=6, flat=0.7)
    head.ball("white", (0, -0.565, 1.045), scale=(0.07, 0.06, 0.042), sub=1)  # cere
    head.rod("brown", (0, -0.30, 1.065), (0, -0.30, 1.14), 0.282, 0.27, segs=12)  # goggle strap
    for sx in (-1, 1):  # tiny aviator goggles
        gx, gz = sx * 0.125, 1.10
        gy = front_y(c, (r, r, r), gx, gz)
        head.rod("brass", (gx, gy + 0.05, gz), (gx + sx * 0.012, gy - 0.055, gz), 0.118, segs=8)
        head.rod("goggle_glass", (gx + sx * 0.012, gy - 0.055, gz), (gx + sx * 0.013, gy - 0.068, gz), 0.092, 0.086, segs=8)
        head.ball("black", (gx + sx * 0.02, gy - 0.07, gz), r=0.04, sub=1)
    head.box("brass", (0, front_y(c, (r, r, r), 0, 1.10) - 0.02, 1.10), (0.06, 0.04, 0.045))
    head.build(root)

    for sx, name in ((1, "wing_l"), (-1, "wing_r")):  # spread wide; flap about the root
        wing = Part(name, origin=(sx * 0.36, 0, 0.70)).at((sx * 0.36, 0, 0.70), rot=(16, -sx * 10, 0))
        inner = [(0, -0.26), (0.50, -0.36), (0.63, -0.31), (0.63, 0.22), (0.48, 0.35), (0.31, 0.28), (0.16, 0.39), (0, 0.27)]
        outer = [(0.58, -0.33), (0.86, -0.30), (1.06, -0.12), (1.03, 0.10), (0.91, 0.06), (0.85, 0.25), (0.73, 0.19),
                 (0.65, 0.33), (0.58, 0.24)]
        wing.prism("pigeon_grey", [(sx * x, y) for x, y in inner], 0.075)
        wing.prism("pigeon_dark", [(sx * x, y) for x, y in outer], 0.06)
        for x, ln in ((0.24, 0.52), (0.43, 0.50)):  # the two wing bars
            wing.box("pigeon_dark", (sx * x, 0.05, 0.04), (0.075, ln, 0.02))
        wing.at()
        wing.build(root)


def boss_bin_bear(root):
    body = Part("body")
    for sx in (-1, 1):
        body.rod("bear", (sx * 0.30, 0, 0.82), (sx * 0.32, 0, 0.10), 0.28, 0.25, segs=8)
        body.ball("bear_dark", (sx * 0.33, -0.14, 0.11), scale=(0.27, 0.40, 0.11))
        for k in (-1, 0, 1):
            body.ball("cream", (sx * 0.33 + k * 0.13, -0.50, 0.075), r=0.05, sub=1)
    body.ball("bear", (0, 0, 1.80), scale=(0.64, 0.54, 0.62), sub=3)
    body.build(root)

    can = Part("bin")  # the dustbin worn like a barrel
    can.rod("bin_metal", (0, 0, 0.62), (0, 0, 1.84), 0.70, 0.80, segs=16)
    can.rod("bin_dark", (0, 0, 0.60), (0, 0, 0.69), 0.735, 0.74, segs=16)
    can.rod("bin_dark", (0, 0, 1.20), (0, 0, 1.27), 0.775, 0.78, segs=16)
    can.rod("bin_dark", (0, 0, 1.79), (0, 0, 1.88), 0.83, 0.835, segs=16)
    for k in range(12):  # corrugation
        a = (k + 0.5) * math.pi / 6
        can.rod("bin_dark", (0.706 * math.cos(a), 0.706 * math.sin(a), 0.69), (0.796 * math.cos(a), 0.796 * math.sin(a), 1.79),
                0.032, segs=4)
    for sx in (-1, 1):
        can.tube("bin_dark", [(sx * 0.76, -0.15, 1.50), (sx * 0.92, -0.08, 1.50), (sx * 0.92, 0.08, 1.50), (sx * 0.76, 0.15, 1.50)],
                 0.032, segs=4, smooth=0)
    can.build(root)

    for sx, name in ((1, "arm_l"), (-1, "arm_r")):  # RAWR
        arm = Part(name, origin=(sx * 0.50, 0, 2.08))
        arm.tube("bear", [(sx * 0.48, 0, 2.08), (sx * 0.98, -0.06, 2.22), (sx * 1.14, -0.22, 2.60)], [0.24, 0.205, 0.195],
                 segs=8, smooth=3)
        arm.ball("bear", (sx * 1.16, -0.25, 2.72), r=0.235)
        arm.ball("bear_muzzle", (sx * 1.16, -0.44, 2.71), scale=(0.125, 0.05, 0.125), sub=1)
        for k in (-1, 0, 1):
            arm.rod("cream", (sx * 1.16 + k * 0.12, -0.31, 2.90), (sx * 1.16 + k * 0.15, -0.38, 3.04), 0.05, 0.0, segs=4)
        arm.build(root)

    head = Part("head", origin=(0, 0, 2.30))
    c, rad = (0, -0.05, 2.56), (0.54, 0.47, 0.44)
    head.ball("bear", c, scale=rad, sub=3)
    for sx in (-1, 1):
        head.ball("bear", (sx * 0.50, 0, 2.76), r=0.16)
        head.ball("bear_muzzle", (sx * 0.50, -0.11, 2.76), r=0.09, sub=1)
        ex, ez = sx * 0.20, 2.66
        ey = front_y(c, rad, ex, ez)
        head.ball("black", (ex, ey + 0.012, ez), r=0.062, sub=1)
        head.ball("white", (ex - 0.022, ey - 0.04, ez + 0.022), r=0.022, sub=1)
        head.box("bear_dark", (ex, ey - 0.02, ez + 0.125), (0.21, 0.07, 0.058), rot=(0, sx * -20, 0))  # grumpy brow
        head.box("white", (sx * 0.055, -0.615, 2.405), (0.04, 0.03, 0.06))  # little fangs
    head.ball("bear_muzzle", (0, -0.42, 2.46), scale=(0.25, 0.22, 0.19))
    head.ball("black", (0, -0.62, 2.525), scale=(0.10, 0.07, 0.07), sub=1)
    head.ball("tongue", (0, -0.575, 2.385), scale=(0.095, 0.06, 0.06), sub=1)
    head.at((0, -0.02, 2.95), rot=(-8, 7, 0))  # the lid, worn as a hat
    bin_lid(head, 0.56)
    head.at()
    head.build(root)


# name: (builder, target height in Blender units after uniform scaling)
MODELS = {
    "rapid_scarecrow": (rapid_scarecrow, 2.0),
    "slow_kiddie_pool": (slow_kiddie_pool, 1.3),
    "knockback_rake_trap": (knockback_rake_trap, 1.5),
    "sniper_fence_cat": (sniper_fence_cat, 2.0),
    "swarm_squirrel": (swarm_squirrel, 1.4),
    "walker_raccoon": (walker_raccoon, 2.0),
    "tank_cone_tortoise": (tank_cone_tortoise, 1.9),
    "flyer_pigeon": (flyer_pigeon, 1.03),
    "boss_bin_bear": (boss_bin_bear, 2.8),
}

# sheet order, row by row: (model, label, role, role colour)
SHEET = [
    ("rapid_scarecrow", "SCARECROW", "TOWER", "#2F9E55"),
    ("slow_kiddie_pool", "KIDDIE POOL", "TOWER", "#2F9E55"),
    ("knockback_rake_trap", "RAKE TRAP", "TOWER", "#2F9E55"),
    ("sniper_fence_cat", "FENCE CAT", "TOWER", "#2F9E55"),
    ("swarm_squirrel", "SQUIRREL", "ENEMY", "#E2622B"),
    ("walker_raccoon", "RACCOON", "ENEMY", "#E2622B"),
    ("tank_cone_tortoise", "CONE TORTOISE", "ENEMY", "#E2622B"),
    ("flyer_pigeon", "AVIATOR PIGEON", "FLYER", "#2E86D6"),
    ("boss_bin_bear", "BIN BEAR", "BOSS", "#C62F4A"),
]
# a material that only appears on the model's front, used by verify()
FRONT_MARK = {
    "rapid_scarecrow": "beak_orange", "slow_kiddie_pool": "beak_orange", "knockback_rake_trap": "steel",
    "sniper_fence_cat": "cat_eye", "swarm_squirrel": "acorn", "walker_raccoon": "black",
    "tank_cone_tortoise": "black", "flyer_pigeon": "beak_orange", "boss_bin_bear": "black",
}

SHEET_SIZE, SPRITE_SIZE = (1800, 1200), 256
SHEET_SAMPLES, SPRITE_SAMPLES = 40, 32
FRAME_W = 16.2  # sheet width in Blender units (height follows the 3:2 aspect)
COLUMN_X = (-4.7, 0.0, 4.7)  # screen-space cell centres
ROW_BASE_Y = (2.43, -0.64, -4.42)  # screen y of each row's lowest model pixel
ROW_TOP_Y = (4.55, 1.50, -1.55)  # models should stay below this
TITLE_Y, NAME_DROP, ROLE_DROP = 4.83, 0.44, 0.68
FLY_LIFT = 1.15  # flyers hover this high on the sheet (the .glb itself sits on the ground)


# --------------------------------------------------------------------------
# Build + export
# --------------------------------------------------------------------------

def _build(name, scale):
    Part.scale = scale
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    MODELS[name][0](root)
    bpy.context.view_layer.update()
    return root


def _bounds(root):
    pts = [o.matrix_world @ v.co for o in root.children_recursive if o.type == "MESH" for v in o.data.vertices]
    return [(min(p[i] for p in pts), max(p[i] for p in pts)) for i in range(3)]


def export_model(name):
    target = MODELS[name][1]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    top = _bounds(_build(name, 1.0))[2][1]  # authored unscaled: measure, then rebuild at the target height
    bpy.ops.wm.read_factory_settings(use_empty=True)
    root = _build(name, target / top)
    tris = bm.triangle_count(root)
    (x0, x1), (y0, y1), (z0, z1) = _bounds(root)
    path = os.path.join(OUT_DIR, name + ".glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_yup=True, export_apply=True,
                              export_animations=False, export_cameras=False, export_lights=False,
                              export_extras=False)
    parts = ", ".join(o.name for o in root.children_recursive)
    print(f"{name:20s} {tris:5d} tris  {os.path.getsize(path) / 1024:6.1f} KB  scale {target / top:.3f}  "
          f"x {x0:+.2f}..{x1:+.2f}  y {y0:+.2f}..{y1:+.2f}  z {z0:+.2f}..{z1:+.2f}  [{parts}]")
    if tris > 3000:
        print(f"  WARNING: {name} is over the 3k triangle budget")
    return tris


def build(names=None):
    os.makedirs(OUT_DIR, exist_ok=True)
    for name in names or MODELS:
        if name not in MODELS:
            sys.exit(f"unknown model '{name}'; choose from: {', '.join(MODELS)}")
        export_model(name)
    print("wrote", OUT_DIR)


# --------------------------------------------------------------------------
# Verify the exported files (plain glTF parsing, no Blender involved)
# --------------------------------------------------------------------------

def read_glb(path):
    with open(path, "rb") as f:
        data = f.read()
    magic, _version, _length = struct.unpack_from("<4sII", data, 0)
    assert magic == b"glTF", path
    off, gltf, binary = 12, None, b""
    while off < len(data):
        n, kind = struct.unpack_from("<I4s", data, off)
        chunk = data[off + 8:off + 8 + n]
        if kind == b"JSON":
            gltf = json.loads(chunk)
        elif kind == b"BIN\0":
            binary = chunk
        off += 8 + n
    return gltf, binary


def verify(names=None):
    """Check each .glb: +Y up, feet at y=0, centred, front towards +Z, flat materials, no node rotation/scale."""
    ok_all = True
    for name in names or MODELS:
        gltf, binary = read_glb(os.path.join(OUT_DIR, name + ".glb"))
        problems, tris = [], 0
        lo, hi = [1e9] * 3, [-1e9] * 3
        mark_z, mark_n = 0.0, 0
        for m in gltf.get("materials", []):
            if any(k.endswith("Texture") for k in list(m) + list(m.get("pbrMetallicRoughness", {}))):
                problems.append(f"material {m['name']} has a texture")
        if gltf.get("images") or gltf.get("textures"):
            problems.append("has textures")

        def walk(idx, offset):
            nonlocal tris, mark_z, mark_n
            node = gltf["nodes"][idx]
            if any(k in node for k in ("rotation", "scale", "matrix")):
                problems.append(f"node {node.get('name')} has rotation/scale")
            t = node.get("translation", [0, 0, 0])
            offset = [offset[i] + t[i] for i in range(3)]
            if "mesh" in node:
                for prim in gltf["meshes"][node["mesh"]]["primitives"]:
                    acc = gltf["accessors"][prim["attributes"]["POSITION"]]
                    view = gltf["bufferViews"][acc["bufferView"]]
                    start = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
                    stride = view.get("byteStride", 12)
                    mat = gltf["materials"][prim["material"]]["name"]
                    for k in range(acc["count"]):
                        p = struct.unpack_from("<3f", binary, start + k * stride)
                        for i in range(3):
                            lo[i], hi[i] = min(lo[i], p[i] + offset[i]), max(hi[i], p[i] + offset[i])
                        if mat == FRONT_MARK[name]:
                            mark_z, mark_n = mark_z + p[2] + offset[2], mark_n + 1
                    tris += gltf["accessors"][prim["indices"]]["count"] // 3
            for child in node.get("children", []):
                walk(child, offset)

        for idx in gltf["scenes"][gltf.get("scene", 0)]["nodes"]:
            walk(idx, [0, 0, 0])
        front = mark_z / max(mark_n, 1)
        height, target = hi[1], MODELS[name][1]
        if abs(lo[1]) > 0.02:
            problems.append(f"lowest point at y={lo[1]:.3f}, not on the ground")
        if abs(height - target) > 0.03:
            problems.append(f"height {height:.2f} != {target}")
        if not mark_n or front <= 0.05:
            problems.append(f"front marker '{FRONT_MARK[name]}' at z={front:.2f} ({mark_n} verts), not towards +Z")
        if abs(lo[0] + hi[0]) / 2 > 0.25 or abs(lo[2] + hi[2]) / 2 > 0.25:
            problems.append("bounding box centre is more than 0.25 off the origin")
        if tris > 3000:
            problems.append("over 3k triangles")
        ok_all &= not problems
        print(f"{name:20s} {tris:5d} tris  height(+Y) {height:.2f}  floor {lo[1]:+.3f}  width(X) {hi[0] - lo[0]:.2f}  "
              f"depth(Z) {lo[2]:+.2f}..{hi[2]:+.2f}  front marker z {front:+.2f}  "
              + ("OK" if not problems else "FAIL: " + "; ".join(problems)))
    return ok_all


# --------------------------------------------------------------------------
# Contact sheet + sprites
# --------------------------------------------------------------------------

def render_all(draft=False, sprites=True):
    start = time.time()
    bm.OUT_DIR = OUT_DIR  # render_sheet.import_model reads the models from here
    os.makedirs(os.path.dirname(SHEET_PATH), exist_ok=True)
    os.makedirs(SPRITE_DIR, exist_ok=True)
    scene, cam, ground = rs.setup_scene()
    if draft:
        scene.render.resolution_percentage = 50
    rot = cam.rotation_euler.to_matrix()
    right, away = rs.ground_axes(cam)
    sin_el, cos_el = math.sin(math.radians(rs.ELEVATION)), math.cos(math.radians(rs.ELEVATION))
    cam.data.ortho_scale = FRAME_W
    half_w, half_h = FRAME_W / 2, FRAME_W * SHEET_SIZE[1] / SHEET_SIZE[0] / 2

    def label(text, size, colour, sx, sy, spacing=1.12):
        """Camera-facing caption whose baseline centre sits at screen position (sx, sy)."""
        obj = rs.add_label(cam, text, size, colour, Vector((0, 0, 0)), 0.0)
        obj.data.space_character = spacing
        p = rot @ Vector((sx, sy, 0.0))
        # ortho camera: sliding along the view axis keeps the screen position; lift it clear of the ground
        obj.location = p + (rot @ Vector((0, 0, 1))) * ((5.0 - p.z) / sin_el)
        return obj

    models, labels = {}, [label("CRITTER UPRISING", 0.44, "#2B3A33", 0.0, TITLE_Y, spacing=1.3)]
    for i, (name, title, role, colour) in enumerate(SHEET):
        col, row = i % 3, i // 3
        root, objs = rs.import_model(name)
        x0, x1, y0, y1 = rs.screen_bounds(cam, objs)
        # centre the silhouette over its caption and stand its lowest pixel on the row line
        root.location += right * (COLUMN_X[col] - (x0 + x1) / 2) + away * ((ROW_BASE_Y[row] - y0) / sin_el)
        if role == "FLYER":
            root.location.z += FLY_LIFT
        x0, x1, y0, y1 = rs.screen_bounds(cam, objs)
        fits = y1 <= ROW_TOP_Y[row] and abs(x0 - COLUMN_X[col]) < half_w / 3 and abs(x1 - COLUMN_X[col]) < half_w / 3
        print(f"  {name:20s} screen x {x0:+.2f}..{x1:+.2f}  y {y0:+.2f}..{y1:+.2f}  " + ("ok" if fits else "OVERFLOWS ITS CELL"))
        models[name] = objs
        labels.append(label(title, 0.33, "#2B3A33", COLUMN_X[col], ROW_BASE_Y[row] - NAME_DROP))
        labels.append(label(role, 0.20, colour, COLUMN_X[col], ROW_BASE_Y[row] - ROLE_DROP))
    print(f"frame is +-{half_w:.2f} x +-{half_h:.2f}")
    rs.render(scene, SHEET_PATH, SHEET_SIZE, 12 if draft else SHEET_SAMPLES, transparent=False)

    if sprites:  # one model at a time, transparent film, no ground or captions
        scene.render.resolution_percentage = 100
        for obj in [ground] + labels:
            obj.hide_render = True
        for name, objs in models.items():
            for other in models.values():
                for o in other:
                    o.hide_render = other is not objs or o.name.startswith("spray")  # icons skip the water FX
            rs.frame(cam, [o for o in objs if not o.hide_render])
            rs.render(scene, os.path.join(SPRITE_DIR, name + ".png"), (SPRITE_SIZE, SPRITE_SIZE),
                      8 if draft else SPRITE_SAMPLES, transparent=True)
    print(f"render total {time.time() - start:.1f}s")


def main(argv):
    cmd = argv[0] if argv else "all"
    args = [a for a in argv[1:] if not a.startswith("--")]
    draft = "--draft" in argv
    if cmd in ("all", "build"):
        build(args or None)
    if cmd in ("all", "build", "verify"):
        if not verify(args or None):
            sys.exit("verification failed")
    if cmd in ("all", "render"):
        render_all(draft=draft, sprites="--no-sprites" not in argv)
    if cmd not in ("all", "build", "verify", "render"):
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
