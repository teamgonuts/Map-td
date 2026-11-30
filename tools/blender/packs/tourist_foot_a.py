#!/usr/bin/env python3
"""Character pack "Tourist Season", batch "visitors on foot (1)": ten more kinds of tourist.

    python tools/blender/packs/tourist_foot_a.py                 # build + check + render everything
    python tools/blender/packs/tourist_foot_a.py build [name..]  # -> assets/models/tourist/<name>.glb
    python tools/blender/packs/tourist_foot_a.py check           # verify the exported .glb conventions
    python tools/blender/packs/tourist_foot_a.py render          # -> assets/renders/sheet_tourist_foot_a.png
                                                                 #    assets/sprites/tourist/<name>.png

Same conventions, primitives, palette and render rig as packs/tourist.py (Blender +Z up, models
face -Y, origin on the ground under the centre; exported +Y up, facing +Z). This file only adds
models; it imports the helpers of tourist.py, build_models.py and render_sheet.py unchanged.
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
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..")))
sys.path.insert(0, HERE)
import build_models as bm  # noqa: E402
import render_sheet as rs  # noqa: E402
import tourist as tp  # noqa: E402  (also registers the pack's shared colours)

Part = bm.Part
front, circle, smile, cheese_wheel = tp.front, tp.circle, tp.smile, tp.cheese_wheel
MODEL_DIR, SPRITE_DIR = tp.MODEL_DIR, tp.SPRITE_DIR
SHEET_PATH = os.path.join(bm.ROOT, "assets", "renders", "sheet_tourist_foot_a.png")

bm.MATERIALS.update({
    "case_yellow": ("#FFD21F", 0.35, 0.0, 0.0),
    "case_shade": ("#E3A70A", 0.4, 0.0, 0.0),
    "paper": ("#F8F0D8", 0.8, 0.0, 0.0),
    "map_green": ("#9BD67F", 0.8, 0.0, 0.0),
    "hivis": ("#D6F21A", 0.6, 0.0, 0.0),
    "cone_orange": ("#FF6A13", 0.5, 0.0, 0.0),
    "choc": ("#7A4526", 0.7, 0.0, 0.0),
    "shades": ("#15171A", 0.15, 0.0, 0.0),
    "ring_glow": ("#FFF7DC", 0.4, 0.0, 1.0),
    "pack_green": ("#35A56B", 0.65, 0.0, 0.0),
    "pack_dark": ("#1F7A52", 0.65, 0.0, 0.0),
    "hair_black": ("#2B2622", 0.5, 0.0, 0.0),
    "hair_red": ("#D2622A", 0.55, 0.0, 0.0),
    "hair_grey": ("#C9CDD2", 0.6, 0.0, 0.0),
    "skin_tan": ("#D9A07A", 0.7, 0.0, 0.0),
    "skin_tan_shade": ("#C4835C", 0.7, 0.0, 0.0),
    "blush_tan": ("#E48468", 0.7, 0.0, 0.0),
    "skin_brown": ("#9C6A48", 0.7, 0.0, 0.0),
    "skin_brown_shade": ("#835437", 0.7, 0.0, 0.0),
    "blush_brown": ("#BC6348", 0.7, 0.0, 0.0),
})

# skin, blush, nose
TONES = {
    "light": ("skin", "sunburn", "sunburn"),
    "tan": ("skin_tan", "blush_tan", "skin_tan_shade"),
    "brown": ("skin_brown", "blush_brown", "skin_brown_shade"),
}

# Arm poses for the character's left (+X) arm; side(-1, ...) mirrors them.
POSES = {
    "down": [(0.30, 0, 1.18), (0.50, -0.02, 1.00), (0.48, -0.10, 0.84)],
    "up": [(0.30, 0, 1.18), (0.58, -0.04, 1.12), (0.66, -0.14, 1.40)],
    "high": [(0.30, 0, 1.18), (0.58, 0.0, 1.34), (0.64, -0.05, 1.72)],
    "fore": [(0.30, 0, 1.18), (0.48, -0.20, 1.04), (0.26, -0.40, 1.14)],
    "point": [(0.30, 0, 1.18), (0.56, -0.22, 1.22), (0.74, -0.46, 1.34)],
    "hip": [(0.30, 0, 1.18), (0.66, 0.08, 1.04), (0.44, -0.02, 0.86)],
    "out": [(0.30, 0, 1.18), (0.62, -0.02, 1.24), (0.92, -0.06, 1.14)],
}


# --------------------------------------------------------------------------
# Shared bits: frames and the stock toy person (same proportions as tourist.py)
# --------------------------------------------------------------------------

def about(pivot, rot):
    """Matrix that rotates about a point."""
    return bm._xf(pivot, rot) @ Matrix.Translation(-Vector(pivot))


class local:
    """with local(part, loc, rot, scale) / local(part, m=matrix): add primitives in a child frame."""

    def __init__(self, p, loc=(0, 0, 0), rot=(0, 0, 0), scale=1.0, m=None):
        self.p, self.m = p, m if m is not None else bm._xf(loc, rot, (scale,) * 3)

    def __enter__(self):
        self.saved = self.p.frame.copy()
        self.p.frame = self.p.frame @ self.m
        return self.p

    def __exit__(self, *exc):
        self.p.frame = self.saved


def side(sx, pts):
    return [(sx * x, y, z) for x, y, z in pts]


def leg(p, foot, hip, style, mat, skin="skin", shoe="brown", sock=None, top=0.80, shoe_size=(0.13, 0.25, 0.06),
        sub=2):
    """One leg from a foot (x, y) on the ground up to a hip (x, y) at height `top`."""

    def at(z):
        t = (z - 0.08) / (top - 0.08)
        return (foot[0] + (hip[0] - foot[0]) * t, foot[1] + (hip[1] - foot[1]) * t, z)

    p.ball(shoe, (foot[0], foot[1] - 0.08, shoe_size[2]), scale=shoe_size, sub=sub)
    if style == "shorts":
        if sock:
            p.rod(sock, at(0.08), at(0.30), 0.105, segs=6)
        p.rod(skin, at(0.30 if sock else 0.08), at(0.56), 0.09, 0.11, segs=6)
        p.rod(mat, at(0.50), at(top), 0.15, 0.20, segs=8)
    else:
        p.rod(mat, at(0.08), at(top + 0.06), 0.115, 0.17, segs=8)


def legs(p, style, mat, **kw):
    for sx in (-1, 1):
        leg(p, (sx * 0.17, 0), (sx * 0.15, 0), style, mat, **kw)


def torso(p, mat, z0=0.74, z1=1.24, r0=0.41, r1=0.31, flat=0.8):
    p.rod(mat, (0, 0, z0), (0, 0, z1), r0, r1, segs=10, flat=flat)
    p.rod(mat, (0, 0, z1), (0, 0, z1 + 0.07), r1, 0.16, segs=10, flat=flat)


def arm(p, mat, pts, skin="skin", r=0.095, bare=0.45, hand=0.105, sub=2):
    """Sleeve + forearm + fist; returns the hand position."""
    p.tube(mat, pts, r, segs=6, smooth=2, tip=(skin, bare) if bare else None)
    a, b = Vector(pts[-2]), Vector(pts[-1])
    h = b + (b - a).normalized() * 0.05
    p.ball(skin, h, r=hand, sub=sub)
    return h


def head(p, c, r=0.36, tone="light", eyes="dot", blush=True, nose=True, ears=True, sub=3, eye_dz=0.04, eye_dx=0.135):
    skin, blush_mat, nose_mat = TONES[tone]
    p.ball(skin, c, r=r, sub=sub)
    for sx in (-1, 1):
        x, y, z = front(c, r, sx * eye_dx, eye_dz)
        if eyes == "dot":
            p.ball("black", (x, y, z), r=0.048, sub=1)
        elif eyes == "shut":  # squeezed shut, laughing
            p.box("black", (x, y, z + 0.01), (0.13, 0.04, 0.04), rot=(0, sx * 18, 0))
        elif eyes == "half":  # heavy lids
            p.ball("white", (x, y + 0.02, z), r=0.085, sub=1)
            p.ball("black", (x, y - 0.045, z - 0.03), r=0.04, sub=1)
            p.box(nose_mat, (x, y - 0.02, z + 0.05), (0.21, 0.13, 0.085), rot=(0, sx * 9, 0))
        elif eyes == "googly":  # looking two ways at once
            p.ball("white", (x, y + 0.02, z), r=0.095, sub=1)
            p.ball("black", (x + (0.035 if sx < 0 else -0.01), y - 0.06, z + (0.03 if sx < 0 else -0.035)), r=0.042,
                   sub=1)
        if blush:
            p.ball(blush_mat, front(c, r, sx * 0.24, -0.07, -0.02), scale=(0.07, 0.04, 0.05), sub=1)
        if ears:
            p.ball(skin, (c[0] + sx * r, c[1] + 0.02, c[2] - 0.02), r=0.09, sub=1)
    if nose:
        p.ball(nose_mat, front(c, r, 0, -0.03, 0.01), r=0.06, sub=1)


def hair_cap(p, c, mat, r=0.36):
    p.ball(mat, (c[0], c[1] + 0.05, c[2] + 0.10 * r / 0.34), scale=(r + 0.02, r + 0.01, r * 0.88))


def sunhat(p, c, band="awning_red", tilt=-13):
    with local(p, c, rot=(tilt, 0, 0)):
        p.rod("straw", (0, 0, 0.19), (0, 0, 0.235), 0.60, 0.56, segs=12)
        p.rod("straw", (0, 0, 0.22), (0, 0, 0.50), 0.34, 0.27, segs=10)
        p.rod(band, (0, 0, 0.235), (0, 0, 0.32), 0.347, 0.332, segs=10)


def cap(p, c, mat, r=0.36, button=None):
    k = r / 0.34
    p.ball(mat, (c[0], c[1] + 0.02, c[2] + 0.17 * k), scale=(0.355 * k, 0.36 * k, 0.24 * k))
    p.box(mat, (c[0], c[1] - 0.40 * k, c[2] + 0.18 * k), (0.44 * k, 0.32 * k, 0.045), rot=(-6, 0, 0))
    if button:
        p.ball(button, (c[0], c[1] + 0.02, c[2] + 0.41 * k), r=0.05 * k, sub=1)


def bucket_hat(p, c, mat, band=None, tilt=-8):
    with local(p, c, rot=(tilt, 0, 0)):
        p.rod(mat, (0, 0, 0.08), (0, 0, 0.22), 0.58, 0.37, segs=12)
        p.rod(mat, (0, 0, 0.20), (0, 0, 0.45), 0.37, 0.30, segs=10)
        if band:
            p.rod(band, (0, 0, 0.22), (0, 0, 0.29), 0.375, 0.36, segs=10)


def mini(p, shirt, bottoms, tone="light", style="shorts", shoe="brown", sock=None, hair="hair_brown", hat=None,
         hat_mat="awning_red", head_r=0.36, arms=("down", "down"), sleeve=None, nose=False, mouth_w=0.11):
    """A whole person in the part's current frame, for the group models (20-triangle fists and shoes).
    arms = (right, left): a pose name, a list of points, or None. Returns (head centre, hands)."""
    skin = TONES[tone][0]
    legs(p, style, bottoms, skin=skin, shoe=shoe, sock=sock, sub=1)
    torso(p, shirt)
    hands = []
    for sx, pose in zip((-1, 1), arms):
        if pose:
            pts = side(sx, POSES[pose]) if isinstance(pose, str) else pose
            hands.append(arm(p, sleeve or shirt, pts, skin=skin, sub=1))
        else:
            hands.append(None)
    c = (0, -0.02, 1.20 + head_r)
    head(p, c, head_r, tone, nose=nose, eye_dx=0.135 * head_r / 0.36)
    smile(p, "mouth", c, head_r, -0.13 * head_r / 0.36, w=mouth_w)
    if hat == "sunhat":
        sunhat(p, c, band=hat_mat)
    elif hat == "cap":
        cap(p, c, hat_mat, head_r)
    elif hat == "bucket":
        bucket_hat(p, c, hat_mat)
    elif hair:
        hair_cap(p, c, hair, head_r)
    return c, hands


def star_pts(r_out, r_in):
    return [((r_out if k % 2 == 0 else r_in) * math.sin(math.pi * k / 5), (r_out if k % 2 == 0 else r_in)
             * math.cos(math.pi * k / 5)) for k in range(10)]


# --------------------------------------------------------------------------
# The visitors
# --------------------------------------------------------------------------

def wheelie_case_dragger(root):
    tone = "tan"
    skin = TONES[tone][0]
    body = Part("body")
    legs(body, "long", "trouser_navy", shoe="white")
    torso(body, "awning_red")
    arm(body, "awning_red", side(1, POSES["down"]), skin=skin)
    arm(body, "awning_red", [(-0.30, 0, 1.18), (-0.56, 0.14, 1.14), (-0.66, 0.33, 1.26)], skin=skin)  # hauling
    # neck pillow: a fat U, open at the front
    pts = [(0.35 * math.sin(math.radians(a)), 0.01 - 0.35 * math.cos(math.radians(a)), 1.31) for a in range(38, 323, 40)]
    body.tube("lanyard_blue", pts, [0.105] + [0.145] * (len(pts) - 2) + [0.105], segs=8, smooth=2)
    body.build(root)

    hd = Part("head", origin=(0, 0, 1.28))
    c, r = (0, -0.02, 1.61), 0.36
    head(hd, c, r, tone)
    hair_cap(hd, c, "hair_black", 0.35)
    for sx in (-1, 1):  # worried brows
        x, y, z = front(c, r, sx * 0.135, 0.15, 0.01)
        hd.box("hair_black", (x, y, z), (0.14, 0.04, 0.035), rot=(0, sx * -16, 0))
    x, y, z = front(c, r, 0, -0.15)
    hd.rod("mouth", (x, y + 0.03, z), (x, y - 0.012, z), 0.06, segs=8)  # puffing
    hd.ball("water", (0.30, -0.26, 1.80), scale=(0.045, 0.045, 0.07), sub=1)  # sweat
    hd.build(root)

    # the suitcase: tipped 48 degrees onto its wheels, grip in the hauling hand
    o, tilt = (-0.66, 1.33, 0.211), 48
    case = Part("case", origin=o)
    with local(case, o, rot=(tilt, 0, 0)):
        case.box("case_yellow", (0, 0, 0.68), (0.96, 0.52, 1.20))
        case.box("case_shade", (0, 0, 0.68), (0.975, 0.06, 1.215))  # zip seam
        for x in (-0.32, -0.16, 0.0, 0.16, 0.32):  # hard-shell ribs
            for sy in (-1, 1):
                case.box("case_shade", (x, sy * 0.262, 0.68), (0.055, 0.02, 0.98))
        for sx in (-1, 1):
            for sy in (-1, 1):
                case.rod("black", (sx * 0.30, sy * 0.19, 0.03), (sx * 0.42, sy * 0.19, 0.03), 0.09, segs=8)
            case.rod("steel", (sx * 0.19, 0.16, 1.26), (sx * 0.19, 0.16, 1.44), 0.028, segs=5)
        case.rod("black", (-0.25, 0.16, 1.44), (0.25, 0.16, 1.44), 0.045, segs=6)  # grip
        case.box("black", (0, -0.02, 1.30), (0.30, 0.07, 0.05))  # carry handle
        case.box("sash_pink", (0.33, 0.17, 1.33), (0.11, 0.02, 0.20), rot=(0, 18, 0))  # luggage tag
        for y, z, mat, rad in ((-0.08, 0.92, "shirt_teal", 0.10), (0.10, 0.62, "sash_pink", 0.085),
                               (-0.10, 0.36, "white", 0.075)):  # round stickers (no logos)
            case.rod(mat, (-0.48, y, z), (-0.495, y, z), rad, segs=8)
    case.build(root)


def map_reader(root):
    body = Part("body")
    legs(body, "shorts", "shorts_blue", shoe="white", sock="white")
    torso(body, "party_yellow")
    for sx in (-1, 1):  # both arms out to the edges of the map
        arm(body, "party_yellow", [(sx * 0.30, 0, 1.18), (sx * 0.56, -0.20, 1.14), (sx * 0.76, -0.40, 1.36)])
    body.box("bag_purple", (0, 0.36, 1.02), (0.50, 0.24, 0.52))  # day pack
    body.box("party_yellow", (0, 0.49, 0.96), (0.30, 0.04, 0.22))
    body.build(root)

    hd = Part("head", origin=(0, 0, 1.28))
    c, r = (0, -0.02, 1.56), 0.36
    head(hd, c, r, "light")
    smile(hd, "mouth", c, r, -0.12)
    bucket_hat(hd, c, "umbrella_green", band="white")
    hd.build(root)

    # the map: four accordion panels, canal rings, parks and one enormous pin
    mp = Part("map", origin=(0, -0.55, 1.50))
    z0, z1, amp, half, n = 0.98, 2.00, 0.055, 0.84, 4
    wpan = 2 * half / n
    ang = math.degrees(math.atan2(2 * amp, wpan))

    def surf(x):
        k = min(int((x + half) / wpan), n - 1)
        t = (x + half) / wpan - k
        y = -0.55 + amp * (1 - 2 * t if k % 2 == 0 else 2 * t - 1)
        return y, (-ang if k % 2 == 0 else ang)

    for k in range(n):
        xm = -half + wpan * (k + 0.5)
        y, a = surf(xm)
        mp.box("paper", (xm, y, (z0 + z1) / 2), (math.hypot(wpan, 2 * amp) + 0.01, 0.03, z1 - z0), rot=(0, 0, a))

    def mark(mat, x, z, size, spin=0.0):
        y, a = surf(x)
        with local(mp, (x, y, z), rot=(0, 0, a)):
            mp.box(mat, (0, -0.02, 0), (size[0], 0.02, size[1]), rot=(0, spin, 0))

    for rad in (0.24, 0.42, 0.60):  # the canal belt
        steps = 5 if rad < 0.3 else 7
        for k in range(steps):
            a0, a1 = math.pi * k / steps, math.pi * (k + 1) / steps
            xa, za, xb, zb = rad * math.cos(a0), rad * math.sin(a0), rad * math.cos(a1), rad * math.sin(a1)
            mark("water", (xa + xb) / 2 + 0.04, 1.10 + (za + zb) / 2, (math.hypot(xb - xa, zb - za) + 0.03, 0.06),
                 spin=-math.degrees(math.atan2(zb - za, xb - xa)))
    mark("water", 0.04, 1.07, (1.50, 0.07))  # the river
    for x, z, w, h in ((-0.62, 1.84, 0.26, 0.20), (0.64, 1.86, 0.24, 0.18), (-0.70, 1.28, 0.16, 0.22)):
        mark("map_green", x, z, (w, h))
    for x, z, w, h, s in ((0.30, 1.86, 0.40, 0.035, 25), (-0.22, 1.88, 0.36, 0.035, -20), (0.70, 1.50, 0.26, 0.035, 60)):
        mark("dutch_orange", x, z, (w, h), spin=s)
    px, pz = 0.06, 1.52  # YOU ARE HERE
    py = surf(px)[0]
    mp.rod("awning_red", (px, py - 0.02, pz), (px, py - 0.20, pz + 0.26), 0.02, 0.10, segs=8)
    mp.ball("awning_red", (px, py - 0.22, pz + 0.29), r=0.15)
    mp.ball("white", (px, py - 0.34, pz + 0.32), r=0.055, sub=1)
    mp.build(root)


def tour_group(root):
    cast = [  # name, (x, y), yaw, size, kwargs
        ("tourist_a", (-0.47, -0.36), 8, 0.63, dict(shirt="shirt_teal", bottoms="shorts_khaki", tone="light",
                                                     sock="white", hat="sunhat", arms=("fore", "fore"))),
        ("tourist_b", (0.47, -0.30), -10, 0.60, dict(shirt="hibiscus", bottoms="shorts_blue", tone="brown",
                                                      shoe="white", hat="cap", hat_mat="bag_purple",
                                                      arms=("point", "down"))),
        ("tourist_c", (-0.52, 0.42), 14, 0.66, dict(shirt="party_yellow", bottoms="trouser_navy", tone="tan",
                                                     style="long", hair="hair_grey", arms=("down", "up"))),
        ("tourist_d", (0.44, 0.46), -6, 0.64, dict(shirt="bag_purple", bottoms="shorts_khaki", tone="light",
                                                    shoe="white", hat="bucket", hat_mat="dutch_orange",
                                                    arms=("down", "high"))),
    ]
    for name, (x, y), yaw, s, kw in cast:
        p = Part(name, origin=(x, y, 0))
        with local(p, (x, y, 0), rot=(0, 0, yaw), scale=s):
            c, hands = mini(p, **kw)
            if name == "tourist_a":  # camera, held up in both hands
                p.box("black", (0, -0.46, 1.20), (0.34, 0.14, 0.22))
                p.rod("grey_dark", (0, -0.52, 1.20), (0, -0.64, 1.20), 0.085, segs=8)
                p.box("awning_red", (0.10, -0.46, 1.33), (0.08, 0.08, 0.05))
            if name == "tourist_b":
                p.ball("bag_purple", (0.02, -0.34, 0.80), scale=(0.25, 0.14, 0.15))  # bum bag
            if name == "tourist_c":
                p.box("lanyard_blue", (0, 0.36, 1.02), (0.48, 0.22, 0.50))  # backpack
            if name == "tourist_d":  # the one with the flag
                hx, hy = hands[1].x, hands[1].y
                p.rod("wood", (hx, hy, 1.58), (hx, hy, 3.30), 0.035, segs=5)
                p.prism("awning_red", [(0.02, 0), (0.80, -0.26), (0.02, -0.52)], 0.04, loc=(hx, hy, 3.26),
                        rot=(90, 0, 0))
                p.ball("gold", (hx, hy, 3.33), r=0.065, sub=1)
        p.build(root)


def hen_party(root):
    tone = "light"
    skin = TONES[tone][0]
    body = Part("body")
    for sx in (-1, 1):
        body.ball("sash_pink", (sx * 0.16, -0.08, 0.07), scale=(0.11, 0.23, 0.07))
        body.rod(skin, (sx * 0.16, 0, 0.08), (sx * 0.14, 0, 0.62), 0.085, 0.12, segs=6)
    body.rod("bag_purple", (0, 0, 0.50), (0, 0, 0.94), 0.52, 0.30, segs=10, flat=0.85)  # party dress
    body.rod("bag_purple", (0, 0, 0.92), (0, 0, 1.27), 0.30, 0.31, segs=10, flat=0.75)
    body.rod(skin, (0, 0, 1.27), (0, 0, 1.34), 0.31, 0.16, segs=10, flat=0.75)
    body.rod(skin, (0, 0, 1.32), (0, 0, 1.44), 0.11, segs=8)
    body.tube("sash_pink", [(-0.27, -0.17, 1.33), (-0.10, -0.275, 1.21), (0.10, -0.285, 1.07), (0.29, -0.20, 0.93)],
              0.075, segs=6, smooth=2)  # the sash
    body.tube("sash_pink", [(-0.27, 0.15, 1.33), (0.0, 0.265, 1.13), (0.29, 0.18, 0.93)], 0.07, segs=6, smooth=2)
    body.ball("sash_pink", (0.33, -0.12, 0.90), r=0.12)  # rosette
    body.ball("gold", (0.36, -0.20, 0.90), r=0.055, sub=1)
    arm(body, skin, side(1, POSES["high"]), skin=skin, bare=None)  # WOOO
    body.build(root)

    hd = Part("head", origin=(0, 0, 1.40))
    c, r = (0, -0.02, 1.68), 0.34
    head(hd, c, r, tone, eyes="shut")
    smile(hd, "mouth", c, r, -0.10, w=0.14, teeth=True)
    hd.ball("hair_blonde", (0, 0.06, 1.76), scale=(0.365, 0.34, 0.31))
    hd.tube("hair_blonde", [(0, 0.20, 1.72), (0, 0.33, 1.42), (0, 0.30, 1.12)], [0.27, 0.25, 0.15], segs=7, smooth=2,
            flat=0.6)
    hd.rod("white", (0, 0.20, 2.02), (0, 0.56, 1.34), 0.07, 0.34, segs=7, flat=0.3)  # veil
    band = [(0.28 * math.sin(math.radians(a)), -0.02 - 0.28 * math.cos(math.radians(a)), 1.92 - abs(a) * 0.0012)
            for a in (-64, -32, 0, 32, 64)]
    hd.tube("gold", band, 0.042, segs=5, smooth=2)  # tiara
    for (x, y, z), h in zip(band, (0.14, 0.23, 0.34, 0.23, 0.14)):
        hd.rod("gold", (x, y, z), (x * 1.05, y - 0.01, z + h), 0.07, 0.0, segs=5)
    hd.ball("sash_pink", (0, -0.345, 1.99), r=0.065, sub=1)
    hd.build(root)

    cannon = Part("arm_cannon", origin=(-0.30, 0, 1.18))
    arm(cannon, skin, [(-0.30, 0, 1.18), (-0.64, -0.08, 1.14), (-0.84, -0.22, 1.34)], skin=skin, bare=None)
    a, d = Vector((-0.80, -0.22, 1.18)), Vector((-0.48, -0.22, 0.86)).normalized()
    b = a + d * 0.92

    def rad(t):
        return 0.125 + 0.055 * t

    cannon.rod("sash_pink", a - d * 0.07, a, 0.10, rad(0), segs=10)
    cannon.rod("party_yellow", a, b, rad(0), rad(1), segs=10)
    for t0 in (0.18, 0.52):
        cannon.rod("sash_pink", a + d * 0.92 * t0, a + d * 0.92 * (t0 + 0.16), rad(t0) + 0.007, rad(t0 + 0.16) + 0.007,
                   segs=10)
    cannon.rod("white", b - d * 0.02, b + d * 0.06, 0.195, 0.205, segs=10)
    cannon.rod("grey_dark", b + d * 0.05, b + d * 0.065, 0.16, segs=10)
    cannon.build(root)

    conf = Part("confetti", origin=tuple(b))  # the burst: hide it, or scale it up from the muzzle
    u = d.cross(Vector((0, 0, 1))).normalized()
    v = d.cross(u)
    rng = random.Random(11)
    colours = ["sash_pink", "party_yellow", "shirt_teal", "lanyard_blue", "awning_red", "umbrella_green", "white"]
    for k in range(30):
        t = 0.14 + 0.92 * (k + rng.random()) / 30
        ang, spread = rng.uniform(0, 2 * math.pi), (0.10 + 0.52 * t) * math.sqrt(rng.uniform(0.05, 1.0))
        pos = b + d * t * 1.02 + (u * math.cos(ang) + v * math.sin(ang)) * spread
        conf.box(colours[k % len(colours)], pos, (0.13, 0.085, 0.022),
                 rot=(rng.uniform(0, 360), rng.uniform(0, 360), rng.uniform(0, 360)))
    for k, mat in enumerate(("sash_pink", "shirt_teal", "party_yellow")):  # streamers
        ang = 0.6 + 2.1 * k
        w = (u * math.cos(ang) + v * math.sin(ang))
        x = d.cross(w)
        pts = [b + d * (0.08 + 0.115 * i) + w * (0.05 + 0.075 * i)
               + (w * math.cos(i * 1.7) + x * math.sin(i * 1.7)) * (0.05 + 0.012 * i) for i in range(9)]
        conf.tube(mat, pts, 0.03, segs=4, smooth=2)
    conf.build(root)


def pub_crawler(root):
    tone = "light"
    skin = TONES[tone][0]
    lean = about((0.05, 0, 0.78), (0, 15, 0))  # the whole top half tips to his left
    body = Part("body")
    leg(body, (-0.16, 0.0), (-0.10, 0), "shorts", "shorts_khaki", skin=skin, shoe="white")
    leg(body, (0.50, -0.06), (0.21, 0), "shorts", "shorts_khaki", skin=skin, shoe="white")  # catching himself
    with local(body, m=lean):
        torso(body, "umbrella_green")
        body.rod("white", (0, 0, 1.25), (0, 0, 1.33), 0.25, 0.17, segs=10, flat=0.8)  # collar
        for z in (0.88, 1.02):
            body.rod("white", (0, 0, z), (0, 0, z + 0.06), 0.415 - (z - 0.74) * 0.2 + 0.004,
                     0.415 - (z + 0.06 - 0.74) * 0.2 + 0.004, segs=10, flat=0.8)  # hooped shirt
        arm(body, "umbrella_green", side(1, POSES["out"]), skin=skin)  # balance
    body.build(root)

    c, r = (0, -0.02, 1.58), 0.35
    hd = Part("head", origin=tuple(lean @ Vector((0, 0, 1.28))))
    with local(hd, m=lean @ about((0, 0, 1.28), (0, 7, 0))):
        head(hd, c, r, tone, eyes="googly", eye_dz=0.05)
        hd.ball("sunburn", front(c, r, 0, -0.03, 0.02), r=0.075, sub=1)
        smile(hd, "mouth", c, r, -0.11, w=0.15)
        hd.ball("tongue", front(c, r, 0.03, -0.20, 0.0), scale=(0.07, 0.035, 0.06), sub=1)
        hd.ball("hair_blonde", (0, 0.05, 1.66), scale=(0.365, 0.35, 0.30))
        with local(hd, (0.01, 0.0, 1.85), rot=(-5, 7, 0)):  # traffic cone, worn with pride
            hd.box("cone_orange", (0, 0, 0.03), (0.72, 0.72, 0.065))
            hd.rod("cone_orange", (0, 0, 0.06), (0, 0, 1.00), 0.28, 0.055, segs=10)
            for z_a, z_b in ((0.34, 0.54), (0.66, 0.78)):
                hd.rod("white", (0, 0, z_a), (0, 0, z_b), 0.28 - (z_a - 0.06) * 0.2394 + 0.006,
                       0.28 - (z_b - 0.06) * 0.2394 + 0.006, segs=10)
    hd.build(root)

    pint = Part("arm_pint", origin=tuple(lean @ Vector((-0.30, 0, 1.18))))
    with local(pint, m=lean):
        arm(pint, "umbrella_green", [(-0.30, 0, 1.18), (-0.62, -0.10, 1.26), (-0.72, -0.30, 1.54)], skin=skin)
        with local(pint, (-0.76, -0.40, 1.50), rot=(0, -44, 0)):  # most of it is leaving the glass
            pint.rod("beer", (0, 0, 0), (0, 0, 0.44), 0.115, 0.16, segs=8)
            pint.rod("white", (0, 0, 0.44), (0, 0, 0.51), 0.17, 0.15, segs=8)
            pint.tube("beer", [(-0.06, 0, 0.47), (-0.24, 0, 0.66), (-0.48, 0, 0.60), (-0.62, 0, 0.36)],
                      [0.085, 0.07, 0.055, 0.03], segs=6, smooth=2)
            pint.ball("white", (-0.10, 0, 0.55), scale=(0.11, 0.10, 0.07), sub=1)
            pint.ball("beer", (-0.70, 0.0, 0.20), r=0.055, sub=1)
            pint.ball("beer", (-0.60, -0.05, 0.02), r=0.04, sub=1)
            pint.ball("white", (-0.42, 0.03, 0.74), r=0.05, sub=1)
    pint.build(root)


def space_cake_wanderer(root):
    tone = "brown"
    skin = TONES[tone][0]
    lean = about((0, 0, 0.78), (-8, 0, 0))  # laid back, literally
    body = Part("body")
    for sx in (-1, 1):
        body.ball("dutch_orange", (sx * 0.19, -0.10, 0.06), scale=(0.14, 0.26, 0.06))  # slides
        body.rod("white", (sx * 0.19, -0.02, 0.07), (sx * 0.19, -0.02, 0.16), 0.11, segs=6)
        body.rod("shorts_khaki", (sx * 0.19, -0.02, 0.12), (sx * 0.16, 0, 0.86), 0.15, 0.20, segs=8)  # baggy
    with local(body, m=lean):
        torso(body, "bag_purple", r0=0.43, r1=0.33)
        body.ball("bag_purple", (0, 0.24, 1.30), scale=(0.31, 0.20, 0.17))  # hood
        for sx in (-1, 1):
            body.rod("white", (sx * 0.08, -0.285, 1.26), (sx * 0.09, -0.31, 1.02), 0.02, segs=4)  # drawstrings
        body.box("phone_pink", (0, -0.335, 0.92), (0.44, 0.03, 0.20))  # pocket
        arm(body, "bag_purple", side(1, [(0.30, 0, 1.18), (0.52, 0.0, 1.00), (0.52, -0.06, 0.80)]), skin=skin, bare=0.6)
    body.build(root)

    c, r = (0, -0.02, 1.58), 0.36
    hd = Part("head", origin=tuple(lean @ Vector((0, 0, 1.28))))
    tilt = lean @ about((0, 0, 1.28), (0, -7, 0))
    with local(hd, m=tilt):
        head(hd, c, r, tone, eyes="half", eye_dz=0.03, eye_dx=0.15)
        smile(hd, "mouth", c, r, -0.10, w=0.18, teeth=True)
        with local(hd, c, rot=(-14, 0, 0)):  # beanie
            hd.ball("umbrella_green", (0, 0.02, 0.13), scale=(0.385, 0.385, 0.34))
            hd.rod("party_yellow", (0, 0.02, 0.13), (0, 0.02, 0.26), 0.395, 0.38, segs=12)
            hd.ball("umbrella_green", (0, 0.20, 0.42), scale=(0.23, 0.25, 0.19))
            hd.ball("white", (0, 0.36, 0.52), r=0.10)
    hd.build(root)

    cake = Part("arm_cake", origin=tuple(lean @ Vector((-0.30, 0, 1.18))))
    with local(cake, m=lean):
        arm(cake, "bag_purple", [(-0.30, 0, 1.18), (-0.60, -0.10, 0.98), (-0.76, -0.30, 0.88)], skin=skin, bare=0.6)
    px, py, pz = -0.84, -0.50, 0.99
    cake.rod("white", (px, py, pz - 0.04), (px, py, pz), 0.22, 0.38, segs=12)  # plate
    wedge = [(0, -0.33), (0.25, 0.24), (0.12, 0.30), (-0.12, 0.30), (-0.25, 0.24)]
    z = pz
    for mat, h, grow in (("choc", 0.14, 0), ("cream", 0.05, 0.012), ("choc", 0.14, 0), ("umbrella_green", 0.055, 0.012)):
        pts = [(x * (1 + grow / 0.3), y * (1 + grow / 0.3)) for x, y in wedge]
        cake.prism(mat, pts, h, loc=(px + 0.02, py + 0.02, z + h / 2), rot=(0, 0, -32))
        z += h
    cake.rod("wood", (px + 0.05, py + 0.10, z), (px + 0.05, py + 0.10, z + 0.20), 0.014, segs=4)  # cake topper:
    cake.ball("lanyard_blue", (px + 0.05, py + 0.10, z + 0.25), r=0.095)  # one small planet
    with local(cake, (px + 0.05, py + 0.10, z + 0.25), rot=(24, 20, 0)):
        cake.rod("party_yellow", (0, 0, -0.01), (0, 0, 0.01), 0.17, segs=10)
    cake.build(root)

    hc = tilt @ Vector(c)
    stars = Part("stars", origin=tuple(hc))  # orbiting the head; spin about Z
    for dx, dy, dz, size, yaw in ((-0.66, 0.05, 0.50, 0.16, -22), (0.50, -0.52, 0.56, 0.12, -40), (0.74, -0.16, 0.10, 0.14, -30)):
        stars.prism("party_yellow", star_pts(size, size * 0.46), 0.05, loc=(hc.x + dx, hc.y + dy, hc.z + dz),
                    rot=(78, 0, yaw))
    stars.build(root)


def influencer(root):
    tone = "tan"
    skin = TONES[tone][0]
    body = Part("body")
    leg(body, (-0.17, 0.05), (-0.13, 0), "long", "hibiscus", shoe="white", shoe_size=(0.14, 0.25, 0.09))
    leg(body, (0.26, -0.20), (0.17, 0), "long", "hibiscus", shoe="white", shoe_size=(0.14, 0.25, 0.09))  # toe out
    pop = about((0, 0, 0.80), (0, -6, 0))
    with local(body, m=pop):
        body.rod("hibiscus", (0, 0, 0.74), (0, 0, 0.92), 0.40, 0.36, segs=10, flat=0.8)  # high waist
        body.rod(skin, (0, 0, 0.92), (0, 0, 1.02), 0.34, 0.33, segs=10, flat=0.8)
        body.rod("white", (0, 0, 1.00), (0, 0, 1.25), 0.36, 0.32, segs=10, flat=0.8)  # crop top
        body.rod("white", (0, 0, 1.25), (0, 0, 1.32), 0.32, 0.16, segs=10, flat=0.8)
        arm(body, "white", side(1, POSES["hip"]), skin=skin, bare=0.3)  # hand on hip
        body.ball("party_yellow", (0.50, 0.10, 0.84), scale=(0.10, 0.17, 0.15))  # tiny handbag
    body.build(root)

    c, r = (0, -0.02, 1.57), 0.35
    hd = Part("head", origin=tuple(pop @ Vector((0, 0, 1.28))))
    with local(hd, m=pop @ about((0, 0, 1.28), (0, 12, 0))):
        head(hd, c, r, tone, eyes=None, blush=False, nose=False)
        hd.ball("hair_black", (0, 0.06, 1.66), scale=(0.375, 0.35, 0.31))
        hd.ball("hair_black", (0, 0.10, 2.04), r=0.17)  # top knot
        hd.rod("phone_pink", (0, 0.09, 1.90), (0, 0.10, 1.95), 0.11, segs=6)
        hd.tube("hair_black", [(0, 0.22, 1.70), (0, 0.34, 1.40), (0, 0.30, 1.05)], [0.26, 0.24, 0.13], segs=7, smooth=2,
                flat=0.6)
        fy = front(c, r, 0, 0.05)[1]
        for sx in (-1, 1):  # sunglasses the size of saucers
            hd.rod("shades", (sx * 0.175, fy + 0.03, 1.63), (sx * 0.185, fy - 0.035, 1.63), 0.175, segs=8)
            hd.rod("gold", (sx * 0.175, fy + 0.035, 1.63), (sx * 0.178, fy + 0.005, 1.63), 0.20, segs=8)
            hd.box("white", (sx * 0.185 - 0.05, fy - 0.04, 1.69), (0.07, 0.012, 0.035), rot=(0, 30, 0))  # glint
            hd.rod("gold", (sx * 0.33, fy + 0.02, 1.64), (sx * 0.36, 0.0, 1.62), 0.02, segs=4)
        hd.box("gold", (0, fy + 0.0, 1.66), (0.10, 0.03, 0.035))
        x, y, z = front(c, r, 0, -0.16)
        hd.ball("lipstick", (x, y + 0.01, z), scale=(0.075, 0.05, 0.05), sub=1)  # the pout
    hd.build(root)

    ph = Part("arm_phone", origin=tuple(pop @ Vector((-0.30, 0, 1.18))))
    with local(ph, m=pop):
        h = arm(ph, "white", [(-0.30, 0, 1.18), (-0.66, -0.14, 1.32), (-0.84, -0.36, 1.68)], skin=skin, bare=0.3)
        with local(ph, (h.x, h.y - 0.04, h.z + 0.26), rot=(24, 0, 12)):
            ph.box("phone_pink", (0, 0, 0), (0.30, 0.05, 0.52))
            ph.box("water", (0, 0.028, 0), (0.25, 0.01, 0.45))
            ph.rod("black", (-0.07, -0.02, 0.16), (-0.07, -0.04, 0.16), 0.05, segs=6)
            ph.rod("black", (0.05, -0.02, 0.16), (0.05, -0.04, 0.16), 0.05, segs=6)
    ph.build(root)

    lx, ly = 1.12, -0.12
    light = Part("ring_light", origin=(lx, ly, 0))
    with local(light, (lx, ly, 0), rot=(0, 0, -28)):  # turned a little toward its subject
        for k in range(3):
            a = math.radians(90 + 120 * k)
            light.rod("black", (0, 0, 0.70), (0.42 * math.cos(a), 0.42 * math.sin(a), 0.02), 0.03, segs=5)
        light.rod("black", (0, 0, 0.62), (0, 0, 1.46), 0.035, segs=6)
        light.rod("grey_dark", (0, 0, 0.62), (0, 0, 0.76), 0.06, segs=6)
        cz, rr = 1.96, 0.48
        light.tube("ring_glow", [(rr * math.sin(a), 0, cz - rr * math.cos(a)) for a in circle(12)], 0.085, segs=6,
                   smooth=1)
        light.tube("black", [(rr * math.sin(a), 0.05, cz - rr * math.cos(a)) for a in circle(12)], 0.075, segs=5,
                   smooth=1)
        light.box("black", (0, 0.02, 1.80), (0.20, 0.05, 0.34))  # spare phone in the middle
        light.box("water", (0, -0.008, 1.80), (0.16, 0.01, 0.28))
        light.rod("black", (0, 0.03, 1.46), (0, 0.03, 1.66), 0.03, segs=5)
    light.build(root)


def cheese_sampler(root):
    tone = "light"
    skin = TONES[tone][0]
    body = Part("body")
    legs(body, "shorts", "shorts_blue", skin=skin, shoe="brown", sock="white")
    torso(body, "white")
    for z in (0.80, 0.94, 1.08):  # striped shirt
        body.rod("awning_red", (0, 0, z), (0, 0, z + 0.07), 0.41 - (z - 0.74) * 0.2 + 0.005,
                 0.41 - (z + 0.07 - 0.74) * 0.2 + 0.005, segs=10, flat=0.8)
    for sx in (-1, 1):  # both arms under the stack
        arm(body, "white", [(sx * 0.30, 0, 1.18), (sx * 0.56, -0.16, 0.90), (sx * 0.46, -0.48, 0.68)], skin=skin)
    body.build(root)

    hd = Part("head", origin=(0, 0, 1.28))
    c, r = (0, -0.02, 1.60), 0.36
    head(hd, c, r, tone, eyes="shut", blush=False, eye_dz=0.08)
    for sx in (-1, 1):  # cheeks like a hamster
        hd.ball(skin, front(c, r, sx * 0.23, -0.11, -0.02), r=0.215)
        hd.ball("sunburn", front(c, r, sx * 0.31, -0.09, 0.155), scale=(0.085, 0.045, 0.07), sub=1)
    for k, a in enumerate(range(-60, 61, 30)):  # ginger curls
        hd.ball("hair_red", (0.30 * math.sin(math.radians(a)), 0.02, 1.60 + 0.31 * math.cos(math.radians(a))),
                r=0.15 + 0.02 * (k % 2))
    hd.ball("hair_red", (0, 0.20, 1.72), scale=(0.33, 0.24, 0.26))
    x, y, z = front(c, r, 0, -0.14)
    hd.ball("mouth", (x, y - 0.035, z), scale=(0.05, 0.03, 0.035), sub=1)
    hd.rod("wood", (x + 0.02, y - 0.03, z), (x + 0.22, y - 0.26, z + 0.10), 0.014, segs=4)  # cocktail stick
    hd.box("cheese", (x + 0.24, y - 0.28, z + 0.11), (0.11, 0.11, 0.11), rot=(20, 10, 30))
    hd.build(root)

    stack = Part("cheese", origin=(0, -0.66, 0.70))  # wobble it
    z = 0.70
    for k, (dx, dy, rad, h, yaw) in enumerate(((0.0, -0.68, 0.47, 0.20, 0), (0.05, -0.66, 0.42, 0.19, 25),
                                               (-0.04, -0.69, 0.36, 0.18, 50))):
        with local(stack, (dx, dy, z), rot=(0, 0, yaw)):
            if k == 1:  # a young one, no wax
                stack.tube("cheese", [(0, 0, 0), (0, 0, h * 0.28), (0, 0, h * 0.72), (0, 0, h)],
                           [rad * 0.90, rad, rad, rad * 0.90], segs=12, smooth=1)
                stack.rod("chip", (0, 0, h), (0, 0, h + 0.015), rad * 0.84, rad * 0.82, segs=12)
            else:
                cheese_wheel(stack, rad, h)
        z += h + 0.015
    for dx, dy, lean_x in ((-0.20, -0.84, -14), (0.20, -0.72, 12)):  # free samples
        with local(stack, (dx, dy, z), rot=(0, lean_x, 0)):
            stack.box("cheese", (0, 0, 0.055), (0.12, 0.12, 0.11))
            stack.rod("wood", (0, 0, 0.05), (0, 0, 0.30), 0.014, segs=4)
            stack.prism("awning_red" if dx < 0 else "delft_blue", [(0, 0), (0.16, -0.05), (0, -0.10)], 0.012,
                        loc=(0, 0, 0.30), rot=(90, 0, 0))
    stack.build(root)


def backpacker(root):
    tone = "tan"
    skin = TONES[tone][0]
    lean = about((0, 0, 0.80), (11, 0, 0))  # bent forward under the load
    body = Part("body")
    for sx in (-1, 1):
        x = sx * 0.19
        body.ball("brown", (x, -0.12, 0.12), scale=(0.17, 0.31, 0.12))  # big boots
        body.box("black", (x, -0.12, 0.03), (0.30, 0.56, 0.06))
        body.rod("brown", (x, 0, 0.10), (x, 0, 0.36), 0.15, 0.14, segs=8)
        body.rod("awning_red", (x, 0, 0.34), (x, 0, 0.43), 0.135, segs=6)  # thick socks
        body.rod(skin, (x, 0, 0.42), (x * 0.95, 0, 0.58), 0.10, 0.115, segs=6)
        body.rod("shorts_khaki", (x * 0.95, 0, 0.52), (sx * 0.16, 0, 0.82), 0.155, 0.20, segs=8)
    with local(body, m=lean):
        torso(body, "shirt_teal")
        for sx in (-1, 1):
            body.tube("party_yellow", [(sx * 0.20, 0.10, 1.34), (sx * 0.21, -0.20, 1.29), (sx * 0.25, -0.33, 0.86)],
                      0.05, segs=5, smooth=2)  # shoulder straps
            arm(body, "shirt_teal", [(sx * 0.30, 0, 1.18), (sx * 0.54, -0.16, 0.98), (sx * 0.31, -0.36, 1.08)],
                skin=skin)  # thumbs under the straps
        body.box("party_yellow", (0, -0.30, 1.14), (0.44, 0.05, 0.07))  # chest strap
        body.rod("pack_dark", (0, 0, 0.76), (0, 0, 0.87), 0.435, 0.415, segs=10, flat=0.8)  # hip belt
        body.box("grey_dark", (0, -0.345, 0.815), (0.12, 0.03, 0.10))
    body.build(root)

    c, r = (0, -0.02, 1.57), 0.35
    hd = Part("head", origin=tuple(lean @ Vector((0, 0, 1.28))))
    with local(hd, m=lean @ about((0, 0, 1.28), (-14, 0, 0))):  # chin up, eyes on the horizon
        head(hd, c, r, tone)
        hair_cap(hd, c, "hair_brown", 0.34)
        hd.rod("awning_red", (0, 0.02, 1.70), (0, 0.02, 1.79), 0.365, 0.35, segs=12)  # bandana
        for sx in (-1, 1):
            x, y, z = front(c, r, sx * 0.135, 0.14, 0.01)
            hd.box("hair_brown", (x, y, z), (0.14, 0.04, 0.035), rot=(0, sx * -15, 0))
        x, y, z = front(c, r, 0, -0.15)
        hd.rod("mouth", (x, y + 0.03, z), (x, y - 0.012, z), 0.055, segs=8)
        hd.ball("water", (-0.34, -0.24, 1.84), scale=(0.045, 0.045, 0.07), sub=1)
        hd.ball("water", (0.36, -0.20, 1.74), scale=(0.04, 0.04, 0.06), sub=1)
    hd.build(root)

    pack = Part("pack", origin=tuple(lean @ Vector((0, 0.30, 0.90))))  # sways as he walks
    with local(pack, m=about((0, 0, 0.80), (6, 0, 0))):
        py = 0.70
        pack.tube("pack_green", [(0, py, 0.46), (0, py, 0.66), (0, py, 1.10), (0, py, 2.20), (0, py, 2.62), (0, py, 2.80)],
                  [0.40, 0.56, 0.60, 0.60, 0.52, 0.34], segs=10, smooth=2, flat=0.72)
        for z_a in (1.52, 2.26):  # compression straps
            pack.rod("party_yellow", (0, py, z_a), (0, py, z_a + 0.07), 0.612, segs=10, flat=0.72)
        pack.box("pack_dark", (0, py + 0.44, 1.02), (0.70, 0.20, 0.62))  # back pocket
        pack.box("party_yellow", (0, py + 0.55, 1.22), (0.70, 0.03, 0.05))
        pack.box("pack_dark", (0, py + 0.43, 1.92), (0.56, 0.14, 0.40))
        for sx in (-1, 1):
            pack.ball("pack_dark", (sx * 0.60, py, 0.86), scale=(0.17, 0.24, 0.30))  # side pockets
        pack.rod("water", (-0.66, py, 0.90), (-0.68, py, 1.40), 0.105, segs=8)  # bottle
        pack.rod("white", (-0.68, py, 1.40), (-0.685, py, 1.50), 0.07, segs=8)
        pack.rod("steel", (0.63, py - 0.02, 1.36), (0.71, py - 0.02, 1.36), 0.25, segs=10)  # frying pan
        pack.rod("black", (0.67, py - 0.02, 1.58), (0.67, py - 0.02, 2.02), 0.035, segs=5)
        # rolled sleeping mat, strapped on top
        pack.rod("lanyard_blue", (-0.74, py, 3.04), (0.74, py, 3.04), 0.27, segs=10)
        for sx in (-1, 1):
            pack.rod("delft_blue", (sx * 0.74, py, 3.04), (sx * 0.76, py, 3.04), 0.20, segs=10)
            pack.rod("white", (sx * 0.755, py, 3.04), (sx * 0.775, py, 3.04), 0.10, segs=8)
            pack.rod("black", (sx * 0.34, py, 3.04), (sx * 0.42, py, 3.04), 0.282, segs=10)
        for k, sx in enumerate((-1, 1)):  # souvenir clogs dangling off the back
            pack.rod("rope", (sx * 0.12, py + 0.42, 2.12), (sx * 0.16, py + 0.56, 1.70), 0.016, segs=4)
            with local(pack, (sx * 0.17, py + 0.60, 1.56), rot=(70, 0, sx * 12)):
                pack.ball("cheese", (0, 0, 0), scale=(0.10, 0.22, 0.09))
                pack.ball("cheese", (0, -0.20, 0.04), r=0.06, sub=1)
                pack.ball("wood_dark", (0, 0.10, 0.06), scale=(0.06, 0.09, 0.04), sub=1)
    pack.build(root)


def school_trip(root):
    ty = -1.08
    kids_y = (-0.26, 0.42, 1.10)
    ks = 0.55
    rope_x = -0.50 * ks

    teacher = Part("teacher", origin=(0, ty, 0))
    with local(teacher, (0, ty, 0), scale=0.98):
        c, hands = mini(teacher, "hivis", "trouser_navy", tone="brown", style="long", shoe="black", hair=None,
                        arms=("down", "high"), sleeve="delft_blue", nose=True, mouth_w=0.12)
        for z in (0.86, 1.06):  # reflective bands
            teacher.rod("herring_silver", (0, 0, z), (0, 0, z + 0.07), 0.41 - (z - 0.74) * 0.2 + 0.006,
                        0.41 - (z + 0.07 - 0.74) * 0.2 + 0.006, segs=10, flat=0.8)
        teacher.box("delft_blue", (0, -0.26, 1.24), (0.16, 0.05, 0.12))  # shirt showing at the collar
        teacher.ball("hair_black", (0, 0.05, 1.66), scale=(0.38, 0.37, 0.32))
        teacher.ball("hair_black", (0, 0.30, 1.86), r=0.16)  # bun
        teacher.rod("awning_red", (0.10, -0.33, 1.06), (0.10, -0.39, 1.06), 0.05, segs=6)  # whistle
        th = hands[0]
    teacher.build(root)
    hand_t = Vector((th.x * 0.98, ty + th.y * 0.98, th.z * 0.98))

    looks = [("kid_a", "shirt_teal", "shorts_blue", "light", ("down", "high"), "bag_purple", 6),
             ("kid_b", "hibiscus", "shorts_khaki", "tan", ("down", "down"), "lanyard_blue", -8),
             ("kid_c", "party_yellow", "shorts_blue", "light", ("down", "point"), "umbrella_green", 22)]
    grips = []
    for (name, shirt, shorts, tone, arms, bag, yaw), ky in zip(looks, kids_y):
        kid = Part(name, origin=(0, ky, 0))
        grip = [(-0.30, 0, 1.18), (-0.50, -0.03, 1.02), (-0.50, -0.08, 0.86)]
        with local(kid, (0, ky, 0), scale=ks):
            with local(kid, rot=(0, 0, 0)):
                c, hands = mini(kid, shirt, shorts, tone=tone, shoe="white", hat="cap", hat_mat="awning_red",
                                head_r=0.44, arms=(grip, arms[1]), mouth_w=0.13)
            kid.box(bag, (0, 0.36, 1.00), (0.50, 0.24, 0.50))  # little backpacks
            if name == "kid_c":  # the straggler has spotted something far more interesting
                kid.ball("hibiscus", (0.84, -0.56, 1.52), r=0.13)  # ice cream
                kid.rod("waffle", (0.80, -0.52, 1.42), (0.78, -0.50, 1.20), 0.10, 0.02, segs=6)
        grips.append(Vector((hands[0].x * ks, ky + hands[0].y * ks, hands[0].z * ks)))
        kid.build(root)

    rope = Part("rope", origin=tuple(hand_t))
    pts = [hand_t + Vector((0, -0.10, 0.03)), hand_t]
    prev = hand_t
    for g in grips:
        mid = (prev + g) / 2
        pts += [Vector((mid.x, mid.y, min(prev.z, g.z) - 0.07)), g]
        prev = g
    end = prev + Vector((0.02, 0.42, -0.26))
    pts += [end]
    rope.tube("rope", pts, 0.042, segs=5, smooth=2)
    rope.ball("rope", end, r=0.075, sub=1)  # knot
    rope.ball("rope", pts[0], r=0.06, sub=1)
    rope.build(root)


# name: (builder, uniform scale, display name, triangle budget, centre the footprint on the origin,
#        yaw in degrees on the sheet and sprite: presentation only, the .glb itself faces +Z)
MODELS = {
    "wheelie_case_dragger": (wheelie_case_dragger, 0.86, "WHEELIE CASE DRAGGER", 3000, True, 0),
    "map_reader": (map_reader, 0.86, "MAP READER", 3000, False, 0),
    "tour_group": (tour_group, 1.08, "TOUR GROUP", 4500, True, 0),
    "hen_party": (hen_party, 0.84, "HEN PARTY", 3000, False, 0),
    "pub_crawler": (pub_crawler, 0.86, "PUB CRAWLER", 3000, False, 0),
    "space_cake_wanderer": (space_cake_wanderer, 0.86, "SPACE CAKE WANDERER", 3000, False, 0),
    "influencer": (influencer, 0.86, "INFLUENCER", 3000, True, 0),
    "cheese_sampler": (cheese_sampler, 0.86, "CHEESE SAMPLER", 3000, False, 0),
    "backpacker": (backpacker, 0.80, "BACKPACKER", 3000, True, 0),
    "school_trip": (school_trip, 0.90, "SCHOOL TRIP", 4500, True, 24),
}
ROLE, ROLE_COLOUR = "ENEMY", tp.ENEMY


# --------------------------------------------------------------------------
# Build / export (same exporter settings as tourist.export_model)
# --------------------------------------------------------------------------

def build_model(name):
    builder, Part.scale, _title, _budget, centre, _yaw = MODELS[name]
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    builder(root)
    if centre:  # groups and models with a big trailing prop: put the footprint's middle on the origin
        lo, hi = tp.blender_bounds(root)
        shift = Vector((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, 0))
        for obj in root.children:
            obj.location = obj.location + shift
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
    if tris > MODELS[name][3]:
        print(f"  WARNING: {name} is over its {MODELS[name][3]} triangle budget")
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
    for name, (_, _, _, budget, centre, _) in MODELS.items():
        path = os.path.join(MODEL_DIR, name + ".glb")
        if not os.path.exists(path):
            print(f"{name:22s} MISSING")
            ok = False
            continue
        bpy.ops.wm.read_factory_settings(use_empty=True)
        root = build_model(name)
        blo, bhi = tp.blender_bounds(root)
        lo, hi, tris, clean, flat, root_at_origin = tp.glb_stats(path)
        # Blender (x, y, z) -> glTF (x, z, -y): Blender's -Y front must come out as glTF +Z
        want_lo, want_hi = (blo[0], blo[2], -bhi[1]), (bhi[0], bhi[2], -blo[1])
        axes = all(abs(lo[i] - want_lo[i]) < 2e-3 and abs(hi[i] - want_hi[i]) < 2e-3 for i in range(3))
        grounded = abs(lo[1]) < 0.03
        off = max(abs(lo[0] + hi[0]) / 2, abs(lo[2] + hi[2]) / 2)  # footprint centre to origin
        if centre:
            centred = off < 0.01
        else:  # a single figure stands on the origin (like the selfie tourist); a held prop may reach out one side
            body = [o.matrix_world @ v.co for o in root.children if o.name == "body" for v in o.data.vertices]
            off = min(off, max(abs(min(q[i] for q in body) + max(q[i] for q in body)) / 2 for i in (0, 1)))
            centred = off < 0.25
        good = axes and grounded and clean and flat and root_at_origin and centred and tris <= budget
        ok = ok and good
        print(f"{name:22s} {tris:5d}/{budget} tris  height(+Y) {hi[1]:.2f}  width(X) {hi[0] - lo[0]:.2f}  "
              f"z {lo[2]:+.2f}..{hi[2]:+.2f}  minY {lo[1]:+.3f}  centre-off {off:.2f}  axes={'ok' if axes else 'BAD'} "
              f"no-rot/scale={'ok' if clean else 'BAD'} flat-materials={'ok' if flat else 'BAD'} "
              f"{'OK' if good else 'FAIL'}")
    print("check:", "all conventions hold" if ok else "FAILED")
    return ok


# --------------------------------------------------------------------------
# Contact sheet (4 columns x 3 rows) and sprites, on render_sheet's camera / light / backdrop rig.
# Same pixels per unit and caption sizes as sheet_tourist.png, on a 2400x1600 sheet.
# --------------------------------------------------------------------------

SHEET_SIZE, SPRITE_SIZE = (2400, 1600), 256
FRAME_W = tp.FRAME_W * SHEET_SIZE[0] / tp.SHEET_SIZE[0]  # 24.8 units
COLUMNS = 4
COLUMN_W = FRAME_W / COLUMNS
SHEET_TITLE = "TOURIST SEASON: VISITORS ON FOOT (1)"
INK, TITLE_SIZE, NAME_SIZE, ROLE_SIZE = tp.INK, tp.TITLE_SIZE, tp.NAME_SIZE, tp.ROLE_SIZE


def import_model(name):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(MODEL_DIR, name + ".glb"))
    objs = [o for o in bpy.data.objects if o not in before]
    return next(o for o in objs if o.parent is None), objs


def render(sheet_samples=28, sprite_samples=28, sheet_path=SHEET_PATH, sprite_dir=SPRITE_DIR, sprite_size=SPRITE_SIZE,
           sheet=True, sprites=True, sheet_scale=1.0, names=None):
    start = time.time()
    os.makedirs(os.path.dirname(sheet_path), exist_ok=True)
    os.makedirs(sprite_dir, exist_ok=True)
    scene, cam, ground = rs.setup_scene()
    scene.render.threads_mode = "FIXED"
    scene.render.threads = max(1, min(4, os.cpu_count() or 4))
    cam.data.ortho_scale = FRAME_W
    right, away = rs.ground_axes(cam)
    lift = 1 / math.sin(math.radians(rs.ELEVATION))  # ground distance per unit of screen height
    half_w, half_h = FRAME_W / 2, FRAME_W * SHEET_SIZE[1] / SHEET_SIZE[0] / 2

    # measure every silhouette at the origin, then lay rows out top-down in screen space
    items = []
    for name, (_, _, title, _, _, yaw) in MODELS.items():
        root, objs = import_model(name)
        root.rotation_mode = "XYZ"
        root.rotation_euler = (0, 0, math.radians(yaw))
        x0, x1, y0, y1 = rs.screen_bounds(cam, objs)
        items.append(dict(name=name, title=title, root=root, objs=objs, cx=(x0 + x1) / 2, up=y1, down=max(-y0, 0.12)))
    rows = [items[i:i + COLUMNS] for i in range(0, len(items), COLUMNS)]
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
        for k, m in enumerate(row):  # a short last row is centred
            col_x = (k - (len(row) - 1) / 2) * COLUMN_W
            anchor = right * col_x + away * feet * lift
            m["root"].location = anchor - right * m["cx"]
            labels.append(rs.add_label(cam, m["title"], NAME_SIZE, INK, anchor, feet - name_y))
            labels.append(rs.add_label(cam, ROLE, ROLE_SIZE, ROLE_COLOUR, anchor, feet - role_y))
    x0, x1, y0, y1 = rs.screen_bounds(cam, [o for m in items for o in m["objs"]])
    print(f"sheet bounds x {x0:.2f}..{x1:.2f} (of +-{half_w:.2f}), y {y0:.2f}..{y1:.2f} (of +-{half_h:.2f})")
    if x0 < -half_w or x1 > half_w or y0 < -half_h or y1 > half_h:
        print("WARNING: sheet models overflow the frame")
    if sheet:
        size = (int(SHEET_SIZE[0] * sheet_scale), int(SHEET_SIZE[1] * sheet_scale))
        rs.render(scene, sheet_path, size, sheet_samples, transparent=False)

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
    ap.add_argument("--preview", metavar="DIR", help="write a half-size sheet and the sprites to DIR instead of assets/")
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
            kw.update(sheet_path=os.path.join(args.preview, "sheet.png"), sprite_dir=args.preview, sheet_scale=0.5,
                      sprite_size=512)
        render(**kw)


if __name__ == "__main__":
    main()
