#!/usr/bin/env python3
"""Character pack "Tourist Season", batch 2: visitors on wheels and on water.

    python tools/blender/packs/tourist_wheels_water.py                 # build + check + render everything
    python tools/blender/packs/tourist_wheels_water.py build [name..]  # -> assets/models/tourist/<name>.glb
    python tools/blender/packs/tourist_wheels_water.py check           # verify the exported .glb conventions
    python tools/blender/packs/tourist_wheels_water.py render          # -> assets/renders/sheet_tourist_wheels_water.png
                                                                       #    assets/sprites/tourist/<name>.png

Same conventions as packs/tourist.py (whose palette, helpers and .glb checks are reused): Blender +Z up,
models face -Y, origin on the ground under the centre; exported +Y up, facing +Z. Boats put the origin on the
waterline instead, so their hulls reach a little below zero. The splash bus stands on its wheels; sink it by
SPLASH_BUS_DRAFT when it is afloat. The puddles under the boats on the sheet are presentation only.
"""
import argparse
import math
import os
import sys
import time

sys.dont_write_bytecode = True  # this script only ever writes the assets listed above

import bpy  # must come first: it registers bmesh/mathutils
import bmesh
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..")))
sys.path.insert(0, HERE)
import build_models as bm  # noqa: E402
import render_sheet as rs  # noqa: E402
import tourist as tp  # noqa: E402  (registers the Tourist Season palette)

Part = bm.Part
front, circle = tp.front, tp.circle
MODEL_DIR, SPRITE_DIR = tp.MODEL_DIR, tp.SPRITE_DIR
SHEET_PATH = os.path.join(bm.ROOT, "assets", "renders", "sheet_tourist_wheels_water.png")
TRI_BUDGET = 3500
SPLASH_BUS_DRAFT = 0.50

bm.MATERIALS.update({
    "rental_red": ("#EE2B20", 0.45, 0.0, 0.0),
    "hivis": ("#D6F01F", 0.6, 0.0, 0.0),
    "reflective": ("#E4E8EC", 0.35, 0.0, 0.0),
    "moped_aqua": ("#19B9D6", 0.4, 0.0, 0.0),
    "hair_ginger": ("#E8632A", 0.6, 0.0, 0.0),
    "hair_black": ("#2E2824", 0.6, 0.0, 0.0),
    "skin_tan": ("#D9A074", 0.7, 0.0, 0.0),
    "skin_brown": ("#A66E48", 0.7, 0.0, 0.0),
    "cab_yellow": ("#FFC928", 0.5, 0.0, 0.0),
    "horse": ("#B9743E", 0.7, 0.0, 0.0),
    "horse_dark": ("#4A2C1A", 0.7, 0.0, 0.0),
    "livery_green": ("#2F8F5B", 0.65, 0.0, 0.0),
    "glass": ("#A8E0F4", 0.2, 0.0, 0.0),
    "navy": ("#27407A", 0.5, 0.0, 0.0),
    "deck_wood": ("#DDAA6C", 0.7, 0.0, 0.0),
    "disco": ("#E4EBF2", 0.15, 1.0, 0.0),
    "disco_dark": ("#93A6BA", 0.2, 1.0, 0.0),
    "denim": ("#4A6FB5", 0.7, 0.0, 0.0),
    "smoke": ("#EEF1F2", 0.9, 0.0, 0.0),
})

I4 = Matrix.Identity(4)


# --------------------------------------------------------------------------
# Shared bits
# --------------------------------------------------------------------------

def xf(loc=(0, 0, 0), rot=(0, 0, 0), s=1.0):
    return bm._xf(loc, rot, (s, s, s))


def use(p, m=None):
    """Local frame for the next primitives, on top of the part's own base frame (p.base)."""
    base = getattr(p, "base", I4)
    p.frame = base @ m if m is not None else base.copy()
    return p


def side_prism(p, mat, yz, width, x=0.0):
    """Extrude a side profile (points in the YZ plane) along X."""
    p.prism(mat, [(-z, y) for y, z in yz], width, loc=(x, 0, 0), rot=(0, 90, 0))


def cross_prism(p, mat, xz, length, y=0.0):
    """Extrude a cross-section (points in the XZ plane) along Y."""
    p.prism(mat, xz, length, loc=(0, y, 0), rot=(90, 0, 0))


def arc(cy, cz, r, a0, a1, n):
    return [(cy + r * math.cos(math.radians(a0 + (a1 - a0) * k / (n - 1))),
             cz + r * math.sin(math.radians(a0 + (a1 - a0) * k / (n - 1)))) for k in range(n)]


def arc_band(cy, cz, r, a0, a1, n, thick):
    return arc(cy, cz, r, a0, a1, n) + arc(cy, cz, r - thick, a1, a0, n)


def wheel(p, x0, x1, y, z, r, hub="reflective", tyre="black", segs=12, hub_r=0.5):
    """Solid toy wheel on an X axle; the hub pokes out on the x1 side."""
    p.rod(tyre, (x0, y, z), (x1, y, z), r, segs=segs)
    p.rod(hub, (x0, y, z), (x1 + (0.03 if x1 > x0 else -0.03), y, z), r * hub_r, segs=8)


def bike_wheel(p, cy, cz, r, tyre=0.055, guard=None, n=8):
    """Spoked bicycle wheel in the YZ plane, optionally with a mudguard over the top."""
    p.tube("black", [(0, cy + r * math.sin(a), cz - r * math.cos(a)) for a in circle(n)], tyre, segs=6, smooth=2)
    for k in range(3):
        a = math.pi * k / 3 + 0.3
        dy, dz = r * math.cos(a), r * math.sin(a)
        p.rod("sprinkler_grey", (0, cy - dy, cz - dz), (0, cy + dy, cz + dz), 0.014, segs=3)
    p.rod("grey_dark", (-0.06, cy, cz), (0.06, cy, cz), 0.05, segs=6)
    if guard:
        pts = [(0, cy + (r + 0.085) * math.sin(math.radians(d)), cz - (r + 0.085) * math.cos(math.radians(d)))
               for d in (100, 140, 180, 220, 260)]
        p.tube(guard, pts, 0.06, segs=5, smooth=2, flat=0.35)


def loft(p, rings, mats, cap0=None, cap1=None):
    """Skin a stack of rings (equal vertex counts). mats[i] colours the band above ring i."""
    mesh, n, groups = p.bm, len(rings[0]), {}
    vr = [[mesh.verts.new(c) for c in ring] for ring in rings]
    for i in range(len(vr) - 1):
        a, b = vr[i], vr[i + 1]
        groups.setdefault(mats[i], []).extend(
            mesh.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k])) for k in range(n))
    if cap0:
        groups.setdefault(cap0, []).append(mesh.faces.new(vr[0]))
    if cap1:
        groups.setdefault(cap1, []).append(mesh.faces.new(vr[-1]))
    verts = [v for ring in vr for v in ring]
    for mat, faces in groups.items():
        p._done(verts, mat, faces)
        verts = []


def outline(stations, length, beam):
    """Top view of a hull, bow at -Y. stations: (t along the length, fraction of the half beam)."""
    right = [(w * beam / 2, -length / 2 + t * length) for t, w in stations]
    return right + [(-x, y) for x, y in reversed(right) if x > 1e-6]


def ring(out, z, sx=1.0, sy=1.0, sheer=0.0, dy=0.0):
    """One horizontal hull section; sheer lifts it towards the bow."""
    bow = min(y for _, y in out)
    return [(x * sx, y * sy + dy, z + sheer * max(0.0, y / bow) ** 2) for x, y in out]


def life_ring(p, c, r, thick=0.045):
    """Red and white ring lying flat against a side wall (in the YZ plane)."""
    for q in range(4):
        pts = [(c[0], c[1] + r * math.cos(math.radians(90 * q + d)), c[2] + r * math.sin(math.radians(90 * q + d)))
               for d in (0, 45, 90)]
        p.tube(("awning_red", "white")[q % 2], pts, thick, segs=5, smooth=0)


def pennant(p, mat, x, y, z, length=0.26, height=0.18):
    side_prism(p, mat, [(y, z), (y, z - height), (y + length, z - height / 2)], 0.02, x)


def sunhat(p, lod=1, band="awning_red"):
    p.rod("straw", (0, 0, 0), (0, 0, 0.045), 0.60, 0.56, segs=14 if lod else 10)
    p.rod("straw", (0, 0, 0.03), (0, 0, 0.31), 0.34, 0.27, segs=12 if lod else 8)
    p.rod(band, (0, 0, 0.045), (0, 0, 0.13), 0.347, 0.332, segs=12 if lod else 8)


def phone(p, m, mat="phone_pink"):
    use(p, m)
    p.box(mat, (0, 0, 0), (0.25, 0.045, 0.44))
    p.box("water", (0, 0.024, 0), (0.21, 0.01, 0.38))
    p.rod("black", (-0.06, -0.02, 0.13), (-0.06, -0.035, 0.13), 0.045, segs=6)
    use(p)


class Fig:
    """A chibi person in the pack's proportions, in 'seat' coordinates: z = 0 at the hips, shoulders at 0.38,
    head centre at 0.76 (radius 0.36), feet at -0.80. lod 0 is the cheaper crowd version."""

    def __init__(self, p, loc, rot=(0, 0, 0), s=1.0, skin="skin", lod=1):
        self.p, self.M, self.s, self.skin, self.lod = p, xf(loc, rot, s), s, skin, lod

    def on(self, extra=None):
        return use(self.p, self.M if extra is None else self.M @ extra)

    def pt(self, v):
        return self.M @ Vector(v)

    def torso(self, shirt, r0=0.40, r1=0.31, z0=-0.06):
        p, segs = self.on(), 10 if self.lod else 8
        p.rod(shirt, (0, 0, z0), (0, 0, 0.44), r0, r1, segs=segs, flat=0.8)
        p.rod(shirt, (0, 0, 0.44), (0, 0, 0.51), r1, 0.16, segs=segs, flat=0.8)
        return self

    def arm(self, sx, hand, shirt, bend=(0, 0, 0), sleeve=0.45, local=False):
        """Shoulder to a hand position (model space, or figure space with local=True)."""
        a = self.pt((sx * 0.30, 0, 0.38))
        h = self.pt(hand) if local else Vector(hand)
        mid = (a + h) / 2 + Vector(bend) * self.s
        p = use(self.p)
        p.tube(shirt, [a, mid, h], 0.095 * self.s, segs=6, smooth=2, tip=(self.skin, sleeve) if sleeve else None)
        p.ball(self.skin, h, r=0.105 * self.s, sub=2 if self.lod else 1)
        return h

    def legs_stand(self, pants, shoes="white", socks=None, spread=0.17):
        p = self.on()
        for sx in (-1, 1):
            x = sx * spread
            p.ball(shoes, (x, -0.08, -0.735), scale=(0.13, 0.25, 0.065), sub=2 if self.lod else 1)
            if socks:
                p.rod(socks, (x, 0, -0.72), (x, 0, -0.50), 0.105, segs=6)
                p.rod(self.skin, (x, 0, -0.50), (x, 0, -0.24), 0.09, 0.11, segs=6)
            else:
                p.rod(self.skin, (x, 0, -0.72), (x, 0, -0.24), 0.09, 0.115, segs=6)
            p.rod(pants, (x, 0, -0.30), (sx * 0.15, 0, 0.0), 0.15, 0.20, segs=8)
        return self

    def leg(self, sx, foot, pants, knee=(0, 0, 0), shin=None, shoe="white", hip=0.17):
        """Hip to a foot position in model space, with a knee."""
        s, p = self.s, use(self.p)
        a, f = self.pt((sx * hip, 0, 0.03)), Vector(foot)
        k = (a + f) / 2 + Vector(knee) * s
        p.rod(pants, a, k, 0.17 * s, 0.135 * s, segs=6)
        p.ball(pants, k, r=0.135 * s, sub=1)
        p.rod(shin or self.skin, k, f, 0.11 * s, 0.09 * s, segs=6)
        p.ball(shoe, f + Vector((0, -0.07, -0.01)) * s, scale=(0.12 * s, 0.22 * s, 0.085 * s), sub=1)

    def head(self, eyes="dot", mouth="smile", hair=None, style="short", hat=None, hat_mat="guide_red", turn=0, tilt=0,
             nose="sunburn", cheeks=True):
        piv = xf((0, 0, 0.48), (tilt, 0, turn)) @ xf((0, 0, -0.48))
        p, lod = self.on(piv), self.lod
        c, r = (0, -0.02, 0.76), 0.36
        p.ball(self.skin, c, r=r, sub=3 if lod else 2)
        for sx in (-1, 1):
            if eyes == "dot":
                p.ball("black", front(c, r, sx * 0.135, 0.04), r=0.05, sub=1)
            elif eyes == "wide":  # panic
                p.ball("white", front(c, r, sx * 0.145, 0.07, -0.02), r=0.095, sub=2 if lod else 1)
                p.ball("black", front(c, r, sx * 0.15, 0.065, 0.058), r=0.042, sub=1)
            elif eyes == "shut":  # laughing
                x, y, z = front(c, r, sx * 0.135, 0.05)
                p.box("black", (x, y, z), (0.13, 0.04, 0.04), rot=(0, sx * 18, 0))
            if cheeks and lod:
                p.ball("sunburn", front(c, r, sx * 0.24, -0.07, -0.02), scale=(0.07, 0.04, 0.05), sub=1)
            if lod:
                p.ball(self.skin, (sx * 0.36, 0.0, 0.74), r=0.09, sub=1)
            if mouth == "moustache":
                p.ball("white", front(c, r, sx * 0.105, -0.115, 0.03), scale=(0.15, 0.07, 0.07), rot=(0, sx * 20, 0),
                       sub=1)
        if eyes == "shades":
            p.box("black", (0, c[1] - r * 0.90, c[2] + 0.055), (0.55, 0.11, 0.11))
        if nose:
            p.ball(nose, front(c, r, 0, -0.03, 0.01), r=0.06, sub=1)
        if mouth == "smile":
            tp.smile(p, "mouth", c, r, -0.12)
        elif mouth == "grin":
            tp.smile(p, "mouth", c, r, -0.10, w=0.14, teeth=True)
        elif mouth == "o":
            x, y, z = front(c, r, 0, -0.16)
            p.rod("mouth", (x, y + 0.04, z), (x, y - 0.015, z), 0.105, segs=8)
        if hair and style in ("short", "long"):
            p.ball(hair, (0, 0.03, 0.86), scale=(0.385, 0.375, 0.32))
        if hair and style in ("bob", "long"):
            p.ball(hair, (0, 0.08, 0.72), scale=(0.385, 0.35, 0.40), sub=2 if lod else 1)
        if hat == "sunhat":
            self.on(piv @ xf(c, (-13, 0, 0)) @ xf((0, 0, 0.19)))
            sunhat(p, lod)
        elif hat == "cap":
            p.ball(hat_mat, (0, 0, 0.93), scale=(0.378, 0.382, 0.25))
            p.box(hat_mat, (0, -0.44, 0.94), (0.44, 0.32, 0.045), rot=(-6, 0, 0))
        elif hat == "captain":
            p.rod("white", (0, 0, 0.98), (0, 0, 1.16), 0.34, 0.42, segs=10)
            p.box("black", (0, -0.40, 0.99), (0.46, 0.26, 0.045), rot=(-8, 0, 0))
            p.rod("navy", (0, 0, 0.97), (0, 0, 1.03), 0.345, 0.35, segs=10)
        elif hat == "helmet":
            p.tube(hat_mat, [(0, 0.02, 0.89), (0, 0.02, 1.00), (0, 0.02, 1.10), (0, 0.02, 1.17), (0, 0.02, 1.205)],
                   [0.415, 0.40, 0.33, 0.20, 0.04], segs=10, smooth=1)
            p.box(hat_mat, (0, -0.39, 0.90), (0.40, 0.14, 0.05), rot=(-10, 0, 0))
            for x in (-0.14, 0.0, 0.14):
                p.box("grey_dark", (x, -0.02, 1.15 - abs(x) * 0.28), (0.05, 0.34, 0.07))
            for sx in (-1, 1):
                p.rod("black", (sx * 0.36, -0.04, 0.90), (sx * 0.20, -0.27, 0.50), 0.022, segs=4)
        elif hat == "tophat":
            self.on(piv @ xf((0, -0.01, 1.00), (-5, 0, 0)))
            p.rod("black", (0, 0, 0), (0, 0, 0.05), 0.52, 0.52, segs=12)
            p.rod("black", (0, 0, 0.05), (0, 0, 0.56), 0.30, 0.33, segs=10)
            p.rod("awning_red", (0, 0, 0.05), (0, 0, 0.16), 0.315, 0.32, segs=10)
        elif hat == "bucket":
            p.rod(hat_mat, (0, 0, 0.93), (0, 0, 0.98), 0.50, 0.42, segs=10)
            p.rod(hat_mat, (0, 0, 0.95), (0, 0, 1.21), 0.39, 0.29, segs=10)
        elif hat == "party":
            self.on(piv @ xf((0.08, 0, 1.06), (0, 16, 0)))
            p.rod("party_yellow", (0, 0, 0), (0, 0, 0.44), 0.19, 0.0, segs=8)
            p.rod("sash_pink", (0, 0, -0.02), (0, 0, 0.07), 0.20, 0.165, segs=8)
            p.ball("sash_pink", (0, 0, 0.45), r=0.07, sub=1)
        self.on()
        return self


def camera_prop(fig, z=0.31):
    p = fig.on()
    p.box("black", (0.0, -0.33, z), (0.22, 0.11, 0.15))
    p.rod("grey_dark", (0, -0.38, z), (0, -0.46, z), 0.06, segs=8)


# --------------------------------------------------------------------------
# On wheels
# --------------------------------------------------------------------------

def rental_biker(root):
    lean = xf(rot=(0, -6, 0)) @ xf((0, 0, -0.07))  # the whole wobbling thing rolls to its right
    steer = xf((0, -0.38, 0), (0, 0, 17)) @ xf((0, 0.38, 0))  # front wheel and bars yanked sideways
    red, wr, cz = "rental_red", 0.36, 0.485
    bike = Part("bike")
    bike.base = lean
    use(bike)
    bike_wheel(bike, 0.56, cz, wr, guard=red)
    bike.rod(red, (0, 0.10, 0.50), (0, 0.27, 1.12), 0.05, segs=6)  # seat tube
    bike.tube(red, [(0, -0.39, 1.04), (0, -0.20, 0.70), (0, 0.10, 0.50)], 0.055, segs=6, smooth=3)  # step-through
    bike.tube(red, [(0, -0.38, 1.14), (0, -0.14, 0.86), (0, 0.20, 0.84)], 0.04, segs=6, smooth=3)
    for sx in (-1, 1):
        bike.rod(red, (sx * 0.06, 0.10, 0.50), (sx * 0.06, 0.56, 0.485), 0.03, segs=5)
        bike.rod(red, (sx * 0.06, 0.25, 1.02), (sx * 0.06, 0.56, 0.485), 0.028, segs=5)
        bike.rod("steel", (sx * 0.07, 0.82, 0.92), (sx * 0.06, 0.56, 0.485), 0.018, segs=4)
        bike.rod("steel", (0, 0.10, 0.50), (sx * 0.13, 0.10 + sx * 0.10, 0.50 - sx * 0.10), 0.022, segs=4)  # cranks
        bike.box("grey_dark", (sx * 0.17, 0.10 + sx * 0.10, 0.50 - sx * 0.10), (0.12, 0.09, 0.035))
    bike.box("bike_black", (-0.09, 0.33, 0.50), (0.04, 0.58, 0.16))  # chain case
    bike.ball("brown", (0, 0.29, 1.17), scale=(0.14, 0.23, 0.075))  # saddle
    bike.box("grey_dark", (0, 0.66, 0.93), (0.22, 0.46, 0.03))  # rack
    bike.box("white", (0, 0.905, 0.80), (0.20, 0.02, 0.14))  # blank fleet plate
    use(bike, steer)
    bike_wheel(bike, -0.56, cz, wr, guard=red)
    bike.rod(red, (0, -0.40, 0.98), (0, -0.36, 1.24), 0.055, segs=6)  # head tube
    for sx in (-1, 1):
        bike.tube(red, [(sx * 0.06, -0.40, 0.98), (sx * 0.06, -0.47, 0.74), (sx * 0.06, -0.56, 0.485)], 0.03,
                  segs=5, smooth=2)  # fork
        bike.rod("black", (sx * 0.36, -0.07, 1.40), (sx * 0.36, 0.10, 1.39), 0.045, segs=6)  # grips
    bike.rod("steel", (0, -0.36, 1.24), (0, -0.35, 1.42), 0.03, segs=6)
    bike.tube("steel", [(-0.36, -0.06, 1.40), (-0.33, -0.30, 1.43), (0, -0.36, 1.42), (0.33, -0.30, 1.43),
                        (0.36, -0.06, 1.40)], 0.03, segs=5, smooth=3)
    bike.box("straw", (0, -0.68, 1.20), (0.54, 0.36, 0.32))  # the front basket...
    bike.box("wood", (0, -0.68, 1.37), (0.59, 0.41, 0.045))
    bike.box("wood", (0, -0.68, 1.12), (0.56, 0.38, 0.04))
    bike.box("white", (0, -0.865, 1.22), (0.26, 0.02, 0.15))  # ...with a blank rental tag
    use(bike, steer @ xf((0.02, -0.68, 1.37), (14, 8, 0)))  # ...and a souvenir cheese
    tp.cheese_wheel(bike, 0.185, 0.15)
    bike.build(root)

    rider = Part("rider", origin=(0, 0.30, 1.17))
    rider.base = lean
    fig = Fig(rider, (0, 0.31, 1.25), rot=(-9, 0, 0))
    fig.torso("party_yellow")
    camera_prop(fig)
    for sx in (-1, 1):  # feet off the pedals, legs stuck out for balance
        fig.leg(sx, (sx * 0.62, -0.16, 0.72), "shorts_blue", knee=(sx * 0.03, -0.04, 0.10), shoe="white")
    fig.arm(1, steer @ Vector((0.36, -0.04, 1.44)), "party_yellow", bend=(0.10, 0.0, -0.06))
    fig.arm(-1, (-0.44, 0.66, 2.10), "party_yellow", bend=(-0.16, 0.02, -0.04))  # grabbing after the hat
    fig.head(eyes="wide", mouth="o", hair="hair_brown", turn=-22, tilt=-4)
    use(rider, xf((0.10, 0.72, 2.58), (-34, 0, 12)))  # the sunhat has just left
    sunhat(rider)
    use(rider)
    for x, y, z, r in ((-0.50, 0.12, 2.36, 0.07), (-0.60, 0.34, 2.20, 0.055), (0.52, 0.10, 2.30, 0.06)):
        rider.ball("water", (x, y, z), scale=(r, r, r * 1.5), sub=1)  # sweat
    rider.build(root)


def segway_tour(root):
    v = Part("vehicle")
    for sx in (-1, 1):
        wheel(v, sx * 0.42, sx * 0.62, 0, 0.37, 0.37)
        v.box("grey_dark", (sx * 0.52, 0, 0.78), (0.25, 0.48, 0.05))  # mudguard
        v.box("grey_dark", (sx * 0.405, 0, 0.62), (0.03, 0.40, 0.30))
    v.box("grey_dark", (0, 0, 0.39), (0.84, 0.52, 0.17))
    v.box("black", (0, 0, 0.482), (0.70, 0.46, 0.02))
    v.rod("steel", (0, -0.22, 0.46), (0, -0.42, 1.52), 0.05, segs=6)  # leaning post
    v.box("grey_dark", (0, -0.42, 1.54), (0.18, 0.11, 0.11))
    v.rod("black", (-0.34, -0.42, 1.54), (0.34, -0.42, 1.54), 0.042, segs=6)
    v.rod("steel", (0.36, 0.22, 0.46), (0.36, 0.34, 2.20), 0.016, segs=4)  # tour-group pennant
    pennant(v, "dutch_orange", 0.36, 0.34, 2.20, 0.34, 0.22)
    v.build(root)

    rider = Part("rider", origin=(0, 0, 0.49))
    fig = Fig(rider, (0, 0.02, 1.29), rot=(7, 0, 0))
    fig.legs_stand("shorts_khaki", shoes="brown", socks="white")
    fig.torso("hivis")
    p = fig.on()
    p.rod("reflective", (0, 0, 0.07), (0, 0, 0.15), 0.39, 0.375, segs=10, flat=0.8)  # reflective bands
    p.rod("reflective", (0, 0, 0.27), (0, 0, 0.35), 0.354, 0.34, segs=10, flat=0.8)
    for sx in (-1, 1):
        p.box("reflective", (sx * 0.16, -0.262, 0.215), (0.06, 0.03, 0.14), rot=(-8, 0, 0))
        fig.arm(sx, (sx * 0.27, -0.42, 1.57), "hibiscus", bend=(sx * 0.10, 0.02, -0.08), sleeve=0.4)
    fig.head(eyes="dot", mouth="grin", hat="helmet", hat_mat="white", turn=-12)
    rider.build(root)


def scooter(root):
    v, aq = Part("moped"), "moped_aqua"
    for y in (-0.62, 0.58):
        v.rod("black", (-0.09, y, 0.22), (0.09, y, 0.22), 0.22, segs=12)
        v.rod("reflective", (-0.11, y, 0.22), (0.11, y, 0.22), 0.10, segs=8)
    v.ball(aq, (0, -0.62, 0.33), scale=(0.14, 0.31, 0.19))  # front mudguard
    v.rod("grey_dark", (0, -0.60, 0.30), (0, -0.42, 1.00), 0.045, segs=6)
    v.box(aq, (0, -0.40, 0.74), (0.56, 0.08, 0.80), rot=(-14, 0, 0))  # leg shield
    v.box("white", (0, -0.455, 0.70), (0.10, 0.02, 0.56), rot=(-14, 0, 0))
    v.box(aq, (0, -0.06, 0.36), (0.48, 0.70, 0.09))  # footboard
    v.ball(aq, (0, 0.46, 0.54), scale=(0.32, 0.54, 0.31))  # bulbous tail
    v.box(aq, (0, 0.34, 0.66), (0.42, 0.56, 0.26))
    v.ball("brown", (0, 0.36, 0.83), scale=(0.21, 0.42, 0.085))  # saddle
    v.rod("grey_dark", (0, -0.31, 1.08), (0, -0.25, 1.30), 0.05, segs=6)
    v.ball(aq, (0, -0.33, 1.25), scale=(0.18, 0.16, 0.15))  # headlamp
    v.rod("party_yellow", (0, -0.44, 1.25), (0, -0.50, 1.25), 0.11, 0.10, segs=8)
    v.rod("black", (-0.40, -0.22, 1.32), (0.40, -0.22, 1.32), 0.042, segs=6)
    for sx in (-1, 1):
        v.rod("steel", (sx * 0.26, -0.22, 1.32), (sx * 0.44, -0.20, 1.58), 0.018, segs=4)  # mirrors
        v.ball("steel", (sx * 0.45, -0.20, 1.62), scale=(0.09, 0.035, 0.07), sub=1)
    v.ball("awning_red", (0, 0.97, 0.60), r=0.065, sub=1)
    v.rod("steel", (-0.23, 0.38, 0.27), (-0.23, 1.00, 0.31), 0.06, segs=6)  # exhaust
    v.build(root)

    rider = Part("rider", origin=(0, 0.30, 0.86))
    fig = Fig(rider, (0, 0.30, 0.91), rot=(9, 0, 0), s=0.95)
    fig.torso("hibiscus", r0=0.38)
    for sx in (-1, 1):
        fig.leg(sx, (sx * 0.15, -0.20, 0.47), "denim", knee=(sx * 0.06, -0.06, 0.20), shoe="white", hip=0.16)
        fig.arm(sx, (sx * 0.34, -0.22, 1.35), "hibiscus", bend=(sx * 0.06, 0, -0.07), sleeve=0.35)
    fig.head(eyes="shades", mouth="grin", hair="hair_ginger", turn=-10)
    p = fig.on()  # no helmet: hair and scarf stream out behind
    p.tube("hair_ginger", [(0, 0.16, 0.90), (0, 0.52, 1.00), (0, 0.84, 0.90), (0, 1.14, 1.00)], [0.31, 0.25, 0.16, 0.03],
           segs=7, smooth=3, flat=0.62)
    for sx in (-1, 1):
        p.tube("hair_ginger", [(sx * 0.20, 0.14, 0.78), (sx * 0.24, 0.46, 0.80), (sx * 0.20, 0.78, 0.72)],
               [0.20, 0.15, 0.03], segs=6, smooth=3, flat=0.6)
    p.rod("sash_pink", (0, 0, 0.47), (0, 0, 0.56), 0.21, 0.19, segs=8)
    p.tube("sash_pink", [(0.10, 0.12, 0.50), (0.16, 0.46, 0.58), (0.12, 0.74, 0.48), (0.16, 0.98, 0.56)],
           [0.075, 0.075, 0.06, 0.02], segs=5, smooth=3, flat=0.45)
    rider.build(root)


def bike_taxi(root):
    v, yel = Part("trike"), "cab_yellow"
    bike_wheel(v, -1.05, 0.40, 0.34, guard="bike_black")
    for sx in (-1, 1):
        v.rod("bike_black", (sx * 0.06, -1.05, 0.40), (sx * 0.05, -0.93, 1.00), 0.03, segs=5)  # fork
        v.rod("black", (sx * 0.32, -0.60, 1.21), (sx * 0.32, -0.74, 1.22), 0.04, segs=6)  # grips
        v.rod("steel", (0, -0.42, 0.58), (sx * 0.12, -0.42 - sx * 0.08, 0.58 - sx * 0.11), 0.02, segs=4)
        v.box("grey_dark", (sx * 0.16, -0.42 - sx * 0.08, 0.58 - sx * 0.11), (0.11, 0.08, 0.03))  # pedals
    v.rod("bike_black", (0, -0.93, 1.00), (0, -0.84, 1.24), 0.045, segs=6)
    v.tube("steel", [(-0.32, -0.66, 1.21), (-0.29, -0.82, 1.25), (0, -0.85, 1.25), (0.29, -0.82, 1.25),
                     (0.32, -0.66, 1.21)], 0.028, segs=5, smooth=2)
    v.tube("bike_black", [(0, -0.92, 1.03), (0, -0.56, 0.66), (0, -0.05, 0.50)], 0.055, segs=6, smooth=3)
    v.rod("bike_black", (0, -0.42, 0.58), (0, -0.27, 0.96), 0.045, segs=6)  # seat tube
    v.ball("brown", (0, -0.25, 0.99), scale=(0.13, 0.21, 0.07))
    # the passenger tub
    v.box("grey_dark", (0, 0.50, 0.44), (1.12, 1.16, 0.10))
    for sx in (-1, 1):
        side_prism(v, yel, [(-0.08, 0.40), (-0.08, 0.60), (0.26, 0.98), (1.09, 0.98), (1.09, 0.40)], 0.08, sx * 0.56)
        wheel(v, sx * 0.60, sx * 0.78, 0.60, 0.34, 0.34, hub="party_yellow")
        v.rod("steel", (sx * 0.56, -0.03, 0.62), (sx * 0.56, -0.14, 1.50), 0.025, segs=5)  # canopy struts
        v.ball("party_yellow", (sx * 0.56, -0.10, 0.56), r=0.06, sub=1)
    v.box(yel, (0, 1.06, 0.88), (1.20, 0.08, 0.96))
    v.box("awning_red", (0, 0.66, 0.72), (1.04, 0.64, 0.14))  # bench
    v.box("awning_red", (0, 0.98, 1.03), (1.04, 0.10, 0.48))
    for i in range(5):  # striped hood
        side_prism(v, ("umbrella_green", "white")[i % 2], arc_band(0.52, 1.12, 0.78, -10, 152, 7, 0.055), 0.26,
                   -0.52 + 0.26 * i)
    v.box("bag_purple", (0.30, 0.62, 0.95), (0.30, 0.20, 0.32))  # shopping
    v.tube("white", [(0.30, 0.54, 1.10), (0.30, 0.62, 1.22), (0.30, 0.70, 1.10)], 0.02, segs=4, smooth=2)
    v.box("hibiscus", (0.33, 0.40, 0.90), (0.24, 0.16, 0.22))
    v.build(root)

    driver = Part("driver", origin=(0, -0.25, 1.0))
    fig = Fig(driver, (0, -0.24, 1.04), rot=(20, 0, 0), s=0.66)
    fig.torso("dutch_orange", r0=0.37)
    fig.leg(1, (0.16, -0.50, 0.50), "trouser_navy", knee=(0.03, -0.14, 0.10), shin="trouser_navy", shoe="white")
    fig.leg(-1, (-0.16, -0.34, 0.72), "trouser_navy", knee=(-0.03, -0.22, 0.14), shin="trouser_navy", shoe="white")
    for sx in (-1, 1):
        fig.arm(sx, (sx * 0.32, -0.66, 1.25), "dutch_orange", bend=(sx * 0.05, 0, -0.06), sleeve=0.35)
    fig.head(eyes="shut", mouth="o", hair="hair_black", hat="cap", hat_mat="delft_blue", tilt=-16)
    use(driver)
    driver.ball("water", (-0.24, -0.30, 1.86), scale=(0.04, 0.04, 0.06), sub=1)  # hard work
    driver.build(root)

    rider = Part("passenger", origin=(-0.20, 0.62, 0.80))
    fig = Fig(rider, (-0.20, 0.64, 0.83), rot=(-4, 0, 0), s=0.66, lod=0)
    fig.torso("shirt_teal")
    for sx in (-1, 1):
        fig.leg(sx, (-0.20 + sx * 0.11, 0.16, 0.54), "shorts_khaki", knee=(0, -0.06, 0.12), shoe="brown")
    h = fig.arm(-1, (-0.56, 0.30, 1.30), "shirt_teal", bend=(-0.06, 0, -0.08))  # filming everything
    phone(rider, xf(h + Vector((-0.02, -0.03, 0.12)), (0, 0, 20), 0.60))
    fig.arm(1, (0.06, 0.38, 0.98), "shirt_teal", bend=(0.04, 0, -0.04))
    fig.head(eyes="dot", mouth="grin", hat="sunhat", turn=-28)
    rider.build(root)


def horse_carriage(root):
    y0, c = -0.95, "horse"
    h = Part("horse", origin=(0, y0, 0.9))
    h.ball(c, (0, y0, 0.98), scale=(0.33, 0.60, 0.34), sub=3)
    for sx in (-1, 1):
        for dy in (-0.36, 0.36):
            h.rod(c, (sx * 0.19, y0 + dy, 0.86), (sx * 0.19, y0 + dy, 0.12), 0.115, 0.09, segs=6)
            h.rod("horse_dark", (sx * 0.19, y0 + dy, 0.15), (sx * 0.19, y0 + dy, 0.0), 0.10, 0.12, segs=6)
    h.tube(c, [(0, y0 - 0.38, 1.02), (0, y0 - 0.62, 1.40), (0, y0 - 0.70, 1.72)], [0.25, 0.20, 0.17], segs=7, smooth=2)
    h.tube("horse_dark", [(0, y0 - 0.22, 1.26), (0, y0 - 0.42, 1.52), (0, y0 - 0.52, 1.86)], [0.06, 0.10, 0.08],
           segs=5, smooth=2)  # mane
    h.tube("horse_dark", [(0, y0 + 0.54, 1.10), (0, y0 + 0.76, 1.00), (0, y0 + 0.80, 0.48)], [0.07, 0.11, 0.04],
           segs=6, smooth=3)  # tail
    h.rod("awning_red", (0, y0 - 0.37, 1.04), (0, y0 - 0.45, 1.17), 0.285, 0.26, segs=10)  # collar
    h.rod("bike_black", (0, y0 + 0.02, 0.98), (0, y0 + 0.14, 0.98), 0.35, segs=10, flat=1.02)  # girth strap
    use(h, xf((0, y0 - 0.74, 1.78), (30, 0, 0)))  # head, nose down
    h.ball(c, (0, -0.10, 0), scale=(0.19, 0.31, 0.21))
    h.ball("cream", (0, -0.38, -0.02), scale=(0.155, 0.15, 0.15))
    h.ball("horse_dark", (0, 0.02, 0.20), scale=(0.09, 0.14, 0.07), sub=1)  # forelock
    for sx in (-1, 1):
        h.ball("black", (sx * 0.165, -0.14, 0.07), r=0.05, sub=1)
        h.box("bike_black", (sx * 0.205, -0.06, 0.07), (0.03, 0.15, 0.16))  # blinkers
        h.rod(c, (sx * 0.10, 0.10, 0.14), (sx * 0.13, 0.13, 0.36), 0.065, 0.0, segs=5)  # ears
        h.ball("black", (sx * 0.06, -0.51, 0.0), r=0.025, sub=1)
    h.rod("awning_red", (0, 0.04, 0.20), (0, 0.02, 0.50), 0.05, 0.085, segs=6)  # plume
    use(h)
    h.build(root)

    car, blk = Part("carriage"), "bike_black"
    side_prism(car, blk, [(-0.08, 0.64), (-0.08, 0.74), (0.10, 0.74), (0.10, 1.00), (0.50, 1.00), (0.50, 0.74),
                          (1.02, 0.74), (1.02, 0.90), (1.42, 0.90), (1.56, 1.26), (1.52, 0.64)], 0.98)
    car.box("grey_dark", (0, 0.68, 0.54), (0.50, 1.36, 0.12))
    car.box("awning_red", (0, 0.31, 1.02), (0.88, 0.36, 0.07))  # driver's box cushion
    car.box("awning_red", (0, 1.21, 0.92), (0.88, 0.40, 0.07))  # passenger seat
    car.box("awning_red", (0, 1.455, 1.11), (0.88, 0.06, 0.38), rot=(-20, 0, 0))
    car.rod("grey_dark", (-0.52, 1.66, 1.24), (0.52, 1.66, 1.24), 0.15, segs=8)  # folded hood
    for sx in (-1, 1):
        car.box("gold", (sx * 0.493, 0.74, 0.70), (0.012, 1.50, 0.035))  # coach line
        wheel(car, sx * 0.50, sx * 0.63, 1.12, 0.44, 0.44, hub="party_yellow", hub_r=0.72)
        wheel(car, sx * 0.50, sx * 0.63, 0.20, 0.30, 0.30, hub="party_yellow", hub_r=0.70)
        car.rod(blk, (sx * 0.50, 1.12, 0.44), (sx * 0.675, 1.12, 0.44), 0.09, segs=6)
        car.rod(blk, (sx * 0.50, 0.20, 0.30), (sx * 0.675, 0.20, 0.30), 0.07, segs=6)
        car.rod("wood", (sx * 0.40, y0 - 0.34, 0.98), (sx * 0.40, 0.10, 0.80), 0.03, segs=5)  # shafts
        car.rod(blk, (sx * 0.46, 0.06, 1.00), (sx * 0.46, 0.06, 1.16), 0.02, segs=4)  # lamps
        car.ball("party_yellow", (sx * 0.46, 0.06, 1.20), r=0.065, sub=1)
        car.rod("brown", (sx * 0.12, -0.10, 1.37), (sx * 0.10, y0 - 0.58, 1.44), 0.012, segs=3)  # reins
    car.build(root)

    man = Part("coachman", origin=(0, 0.30, 1.05))
    fig = Fig(man, (0, 0.32, 1.09), s=0.68, lod=0)
    fig.torso("livery_green", r0=0.39, r1=0.34)
    p = fig.on()
    for z in (0.10, 0.24, 0.38):
        p.ball("gold", (0, -0.31 + z * 0.14, z), r=0.035, sub=1)
    for sx in (-1, 1):
        fig.leg(sx, (sx * 0.12, -0.03, 0.80), "white", knee=(0, -0.10, 0.12), shin="black", shoe="black")
        fig.arm(sx, (sx * 0.13, -0.10, 1.38), "livery_green", bend=(sx * 0.08, 0, -0.06), sleeve=None)
    fig.head(eyes="dot", mouth="moustache", hat="tophat", nose="skin_shade", cheeks=False)
    use(man)
    man.rod("wood_dark", (-0.15, -0.10, 1.34), (-0.34, -0.52, 2.22), 0.016, segs=4)  # whip
    man.tube("wood_dark", [(-0.34, -0.52, 2.22), (-0.38, -0.78, 2.20), (-0.36, -0.92, 2.02)], 0.01, segs=3, smooth=2)
    man.build(root)

    tourist = Part("passenger", origin=(0.16, 1.2, 0.95))
    fig = Fig(tourist, (0.17, 1.22, 0.98), s=0.62, lod=0)
    fig.torso("shirt_teal")
    for sx in (-1, 1):
        fig.leg(sx, (0.17 + sx * 0.10, 0.82, 0.80), "shorts_khaki", knee=(0, -0.04, 0.10), shoe="brown")
    fig.arm(1, (0.52, 1.10, 1.58), "shirt_teal", bend=(0.08, 0, -0.06))  # royal wave
    fig.arm(-1, (0.02, 0.98, 1.10), "shirt_teal", bend=(-0.03, 0, -0.04))
    fig.head(eyes="dot", mouth="smile", hat="sunhat", turn=-25)
    tourist.build(root)


def tour_bus(root):
    b, red = Part("body"), "guide_red"
    b.box("bike_black", (0, 0, 0.27), (1.22, 2.84, 0.18))
    b.box(red, (0, 0, 0.80), (1.30, 2.90, 0.96))
    b.box("cream", (0, 0, 1.32), (1.34, 2.94, 0.09))
    for sx in (-1, 1):
        b.box(red, (sx * 0.615, 0, 1.53), (0.07, 2.90, 0.33))  # open top deck
        b.box("water", (sx * 0.655, 0.20, 0.96), (0.02, 2.24, 0.36))
        for y in (-0.36, 0.20, 0.76):
            b.box(red, (sx * 0.66, y, 0.96), (0.03, 0.07, 0.36))
        b.box(red, (sx * 0.59, -1.43, 1.88), (0.05, 0.05, 0.40))
        b.ball("party_yellow", (sx * 0.43, -1.46, 0.50), r=0.085, sub=1)
        for y in (-0.92, 0.92):
            wheel(b, sx * 0.48, sx * 0.67, y, 0.27, 0.27, hub="cream")
    b.box(red, (0, -1.415, 1.53), (1.16, 0.07, 0.33))
    b.box(red, (0, 1.415, 1.60), (1.16, 0.07, 0.47))
    b.box("grey_dark", (0, 0, 1.385), (1.18, 2.78, 0.04))
    b.box("glass", (0, -1.43, 1.87), (1.13, 0.03, 0.34))  # top-deck windscreen
    b.box(red, (0, -1.43, 2.06), (1.23, 0.05, 0.05))
    b.box("water", (0, -1.455, 0.94), (1.08, 0.02, 0.46))  # driver's windscreen
    b.box("cream", (0, -1.455, 1.225), (0.72, 0.02, 0.08))  # blank destination board
    b.box("water", (-0.655, -1.16, 0.80), (0.02, 0.30, 0.68))  # door
    b.box("grey_dark", (0, -1.46, 0.50), (0.42, 0.02, 0.12))
    b.box("bike_black", (0, -1.47, 0.34), (1.26, 0.06, 0.12))
    b.box("water", (0, 1.455, 0.98), (0.96, 0.02, 0.34))
    for sx in (-1, 1):
        b.box("awning_red", (sx * 0.50, 1.46, 0.50), (0.12, 0.02, 0.10))
    b.build(root)

    crowd = Part("tourists", origin=(0, 0, 1.40))
    seats = [  # x, y, skin, shirt, hair, style, hat, hat colour, eyes, mouth, turn
        (-0.30, -0.92, "skin", "shirt_teal", None, "short", "sunhat", None, "dot", "grin", -30),
        (0.30, -0.92, "skin_tan", "party_yellow", "hair_black", "short", "cap", "delft_blue", "dot", "o", 10),
        (-0.30, -0.22, "skin", "hibiscus", "hair_blonde", "long", None, None, "shades", "grin", -20),
        (0.30, -0.22, "skin_brown", "white", "hair_black", "short", None, None, "dot", "smile", 25),
        (-0.30, 0.48, "skin_tan", "dutch_orange", "hair_ginger", "short", None, None, "wide", "o", -35),
        (0.30, 0.48, "skin", "bag_purple", None, "short", "bucket", "white", "dot", "smile", 15),
    ]
    figs = []
    for x, y, skin, shirt, hair, style, hat, hat_mat, eyes, mouth, turn in seats:
        use(crowd).box("grey_dark", (x, y + 0.17, 1.56), (0.44, 0.06, 0.30))  # seat back
        fig = Fig(crowd, (x, y, 1.44), s=0.52, skin=skin, lod=0)
        fig.torso(shirt)
        fig.head(eyes, mouth, hair, style, hat, hat_mat, turn=turn)
        figs.append((fig, shirt))
    f, shirt = figs[0]  # selfie from the top deck
    hand = f.arm(-1, (-0.84, -1.10, 2.02), shirt, bend=(-0.06, 0, -0.10))
    phone(crowd, xf(hand + Vector((-0.02, -0.02, 0.09)), (0, 0, 40), 0.50))
    f, shirt = figs[1]
    f.arm(1, (0.62, -1.32, 1.94), shirt, bend=(0.04, 0, 0.04))  # "look, a bridge"
    f, shirt = figs[4]
    f.arm(-1, (-0.74, 0.44, 2.10), shirt, bend=(-0.10, 0, -0.06))
    f.arm(1, (0.02, 0.36, 2.16), shirt, bend=(0.02, 0, -0.06))
    f, shirt = figs[5]
    f.arm(1, (0.76, 0.44, 2.04), shirt, bend=(0.10, 0, -0.06))
    crowd.build(root)


# --------------------------------------------------------------------------
# On water (origin on the waterline)
# --------------------------------------------------------------------------

def pedal_boat(root):
    b, yel = Part("hull"), "cab_yellow"
    out = outline([(0, 0.50), (0.05, 0.78), (0.15, 0.95), (0.35, 1.0), (0.9, 1.0), (1.0, 0.88)], 2.0, 1.45)
    loft(b, [ring(out, -0.12, 0.82, 0.94), ring(out, 0.08), ring(out, 0.22), ring(out, 0.31),
             ring(out, 0.31, 0.86, 0.60, dy=0.25), ring(out, 0.13, 0.86, 0.60, dy=0.25)],
         [yel, yel, "white", yel, yel], cap0=yel, cap1="reflective")
    for sx in (-1, 1):
        b.box("white", (sx * 0.24, -0.66, 0.315), (0.12, 0.50, 0.02))  # go-faster stripes
        b.box("awning_red", (sx * 0.33, 0.30, 0.22), (0.52, 0.46, 0.14))  # bucket seats
        b.box("awning_red", (sx * 0.33, 0.55, 0.50), (0.52, 0.10, 0.52), rot=(-10, 0, 0))
        b.rod(yel, (sx * 0.46, 0.96, 0.24), (sx * 0.46, 1.24, 0.22), 0.045, segs=5)
        b.rod("white", (sx * 0.38, 1.24, 0.22), (sx * 0.42, 1.24, 0.22), 0.31, segs=10)
    for k in range(3):  # paddle wheel
        b.box("awning_red", (0, 1.24, 0.22), (0.76, 0.05, 0.58), rot=(60 * k + 15, 0, 0))
    b.rod("grey_dark", (0, 0.02, 0.13), (0, -0.04, 0.56), 0.03, segs=5)  # tiller
    b.ball("black", (0, -0.04, 0.58), r=0.06, sub=1)
    b.rod("steel", (0, -0.92, 0.31), (0, -0.92, 0.92), 0.018, segs=4)
    pennant(b, "awning_red", 0, -0.92, 0.92, 0.30, 0.20)
    b.build(root)

    crew = Part("tourists", origin=(0, 0.28, 0.30))
    spec = [(-1, "skin", "shirt_teal", None, "sunhat", None, "dot", "grin", -25),
            (1, "skin_tan", "hibiscus", "hair_black", "cap", "delft_blue", "shut", "o", 10)]
    for sx, skin, shirt, hair, hat, hat_mat, eyes, mouth, turn in spec:
        fig = Fig(crew, (sx * 0.33, 0.33, 0.33), rot=(-6, 0, 0), s=0.70, skin=skin)
        fig.torso("dutch_orange", r0=0.42, r1=0.36)  # life vest
        p = fig.on()
        p.box("black", (0, -0.30, 0.20), (0.05, 0.03, 0.40), rot=(-8, 0, 0))
        fig.leg(1, (sx * 0.33 + 0.12, -0.22, 0.44), "shorts_khaki", knee=(0.02, -0.02, 0.26), shoe="brown")
        fig.leg(-1, (sx * 0.33 - 0.12, -0.16, 0.26), "shorts_khaki", knee=(-0.02, -0.04, 0.20), shoe="brown")
        if sx < 0:
            hand = fig.arm(-1, (-0.76, 0.04, 0.94), shirt, bend=(-0.06, 0, -0.08))  # selfie
            phone(crew, xf(hand + Vector((-0.02, -0.03, 0.12)), (0, 0, 30), 0.60))
            fig.arm(1, (-0.12, -0.06, 0.58), shirt, bend=(0.02, 0, -0.05))
        else:
            fig.arm(1, (0.66, -0.06, 0.90), shirt, bend=(0.05, 0, 0.03))  # pointing at a houseboat
            fig.arm(-1, (0.18, -0.08, 0.56), shirt, bend=(-0.02, 0, -0.05))
        fig.head(eyes, mouth, hair, "short", hat, hat_mat, turn=turn)
    crew.build(root)


def canal_cruise(root):
    b = Part("hull")
    out = outline([(0, 0), (0.05, 0.46), (0.14, 0.80), (0.30, 1.0), (0.85, 1.0), (0.95, 0.90), (1.0, 0.72)], 3.0, 1.20)
    loft(b, [ring(out, -0.12, 0.80, 0.95), ring(out, 0.16, sheer=0.05), ring(out, 0.31, sheer=0.07),
             ring(out, 0.31, 0.88, 0.94, sheer=0.07), ring(out, 0.21, 0.88, 0.94)],
         ["white", "delft_blue", "white", "white"], cap0="white", cap1="deck_wood")
    bays = (-0.80, -0.36, 0.08, 0.52, 0.96)
    roof = [(-0.585, 0.80), (-0.43, 1.03), (0.43, 1.03), (0.585, 0.80)]
    cross_prism(b, "glass", roof, 1.80, 0.08)  # the glass roof
    for y in bays:
        cross_prism(b, "white", [(x * 1.03, z + (0.02 if z > 0.9 else -0.01)) for x, z in roof], 0.06, y)
        for sx in (-1, 1):
            b.box("white", (sx * 0.535, y, 0.56), (0.05, 0.06, 0.50))
    b.box("white", (0, 0.08, 1.04), (0.09, 1.80, 0.03))
    for sx in (-1, 1):
        b.box("delft_blue", (sx * 0.59, 0.08, 0.80), (0.04, 1.84, 0.05))
    b.box("white", (0, 0.985, 0.56), (1.06, 0.04, 0.50))  # aft bulkhead
    b.box("delft_blue", (0.16, 1.01, 0.52), (0.28, 0.02, 0.42))
    b.box("delft_blue", (0, -0.78, 0.38), (1.06, 0.04, 0.16))  # dashboard
    b.rod("wood_dark", (0, -0.74, 0.50), (0, -0.70, 0.55), 0.10, segs=8)  # wheel
    b.rod("steel", (0, 1.40, 0.31), (0, 1.40, 0.86), 0.016, segs=4)
    pennant(b, "dutch_orange", 0, 1.40, 0.86, 0.28, 0.18)
    b.box("white", (0, -1.18, 0.34), (0.10, 0.16, 0.06))  # bow cleat
    b.build(root)

    crowd = Part("tourists", origin=(0, 0, 0.30))
    looks = [("skin", "shirt_teal", "hair_brown", "short", None, None), ("skin_tan", "party_yellow", "hair_black", "long", None, None),
             ("skin", "hibiscus", None, "short", "cap", "guide_red"), ("skin_brown", "white", "hair_black", "short", None, None),
             ("skin", "dutch_orange", "hair_blonde", "long", None, None), ("skin_tan", "bag_purple", None, "short", "bucket", "white")]
    k = 0
    for y in (-0.14, 0.30, 0.74):
        for sx in (-1, 1):
            skin, shirt, hair, style, hat, hat_mat = looks[k % len(looks)]
            fig = Fig(crowd, (sx * 0.27, y, 0.27), rot=(0, 0, sx * 62), s=0.44, skin=skin, lod=0)
            fig.torso(shirt)
            fig.head("dot", "smile" if k % 2 else "o", hair, style, hat, hat_mat, nose=None)
            k += 1
    cap = Fig(crowd, (0, -0.52, 0.27 + 0.20), s=0.44, lod=0)  # the skipper, standing at the wheel
    cap.torso("white")
    for sx in (-1, 1):
        cap.arm(sx, (sx * 0.08, -0.70, 0.56), "white", bend=(sx * 0.03, 0, -0.03), sleeve=None)
    cap.head("dot", "smile", "hair_brown", "short", "captain", nose="skin_shade")
    snap = Fig(crowd, (-0.14, 1.20, 0.21 + 0.80 * 0.44), rot=(0, 0, -150), s=0.44, lod=0)  # photographer on the aft deck
    snap.torso("shirt_teal")
    snap.legs_stand("shorts_khaki", shoes="brown", socks="white")
    hand = snap.arm(-1, (-0.38, 1.44, 0.98), "shirt_teal", bend=(0, 0.04, -0.04))
    snap.arm(1, (-0.24, 1.46, 0.96), "shirt_teal", bend=(0, 0.04, -0.04))
    use(crowd)
    crowd.box("black", hand + Vector((0.08, 0.03, 0.02)), (0.13, 0.08, 0.09), rot=(0, 0, 30))
    snap.head("dot", "smile", None, "short", "sunhat")
    crowd.build(root)


def party_boat(root):
    b, hullc = Part("hull"), "bag_purple"
    out = outline([(0, 0), (0.04, 0.38), (0.12, 0.70), (0.25, 0.92), (0.45, 1.0), (0.75, 0.98), (0.92, 0.88), (1.0, 0.74)],
                  2.7, 1.30)
    loft(b, [ring(out, -0.14, 0.78, 0.93), ring(out, 0.22, sheer=0.10), ring(out, 0.34, sheer=0.12),
             ring(out, 0.34, 0.87, 0.93, sheer=0.12), ring(out, 0.12, 0.87, 0.93)],
         [hullc, "party_yellow", "party_yellow", hullc], cap0=hullc, cap1="deck_wood")
    for sx in (-1, 1):  # speaker stacks
        x = sx * 0.25
        b.box("black", (x, 1.00, 0.54), (0.42, 0.34, 0.84))
        b.rod("grey_dark", (x, 0.835, 0.40), (x, 0.815, 0.40), 0.16, segs=10)
        b.rod("reflective", (x, 0.82, 0.40), (x, 0.80, 0.40), 0.07, segs=8)
        b.rod("grey_dark", (x, 0.835, 0.76), (x, 0.815, 0.76), 0.09, segs=8)
        b.rod("reflective", (x, 0.82, 0.76), (x, 0.80, 0.76), 0.035, segs=6)
        b.rod("grey_dark", (x, 1.00, 0.955), (x, 1.00, 0.975), 0.15, segs=10)  # and one pointing at the sky
        b.rod("reflective", (x, 1.00, 0.97), (x, 1.00, 0.99), 0.06, segs=8)
    b.rod("steel", (0, 0.22, 0.12), (0, 0.22, 1.72), 0.032, segs=5)  # disco pole
    top, bow, stern = Vector((0, 0.22, 1.66)), Vector((0, -1.34, 0.50)), Vector((0, 1.02, 0.98))
    flags = ("sash_pink", "party_yellow", "shirt_teal", "dutch_orange", "umbrella_green")
    for end, count in ((bow, 6), (stern, 3)):
        b.rod("rope", top, end, 0.012, segs=3)
        for i in range(count):
            q = top.lerp(end, (i + 0.7) / (count + 0.4))
            side_prism(b, flags[i % len(flags)], [(q.y - 0.075, q.z), (q.y + 0.075, q.z), (q.y, q.z - 0.19)], 0.02, 0)
    for x, y, z, mat in ((-0.34, 0.90, 1.36, "shirt_teal"), (0.30, 1.10, 1.70, "sash_pink")):  # music
        b.ball(mat, (x, y, z), scale=(0.09, 0.09, 0.07), sub=1)
        b.rod(mat, (x + 0.07, y, z), (x + 0.07, y, z + 0.30), 0.02, segs=4)
        b.box(mat, (x + 0.13, y, z + 0.265), (0.14, 0.04, 0.07), rot=(0, 25, 0))
    b.build(root)

    ball = Part("disco_ball", origin=(0, 0.22, 1.94))  # spin this
    res = bmesh.ops.create_icosphere(ball.bm, subdivisions=2, radius=0.26, matrix=Matrix.Translation((0, 0.22, 1.94)))
    tiles = sorted({f for v in res["verts"] for f in v.link_faces}, key=lambda f: tuple(f.calc_center_median()))
    tones = ("disco", "disco_dark", "disco", "sash_pink", "disco", "disco_dark", "disco", "shirt_teal", "disco",
             "disco_dark", "party_yellow")  # mirror tiles catching the party lights
    for i, tone in enumerate(dict.fromkeys(tones)):
        ball._done(res["verts"] if i == 0 else [], tone, [f for k, f in enumerate(tiles) if tones[k * 7 % len(tones)] == tone])
    ball.rod("grey_dark", (0, 0.22, 1.70), (0, 0.22, 1.76), 0.06, segs=6)
    ball.build(root)

    crew = Part("dancers", origin=(0, 0, 0.12))
    hip = 0.12 + 0.80 * 0.62
    a = Fig(crew, (0, -0.74, hip), rot=(0, 8, 12), s=0.62, lod=0)
    a.torso("hibiscus", r0=0.37)
    a.legs_stand("shorts_blue", shoes="white", spread=0.20)
    a.arm(1, (0.60, -0.06, 1.02), "hibiscus", bend=(0.10, 0, -0.04), local=True)
    a.arm(-1, (-0.62, -0.06, 0.98), "hibiscus", bend=(-0.10, 0, -0.04), local=True)
    a.head("shut", "grin", "hair_brown", "short", "party", turn=-20)
    c = Fig(crew, (-0.27, -0.10, hip), rot=(0, -9, -30), s=0.62, skin="skin_tan", lod=0)
    c.torso("party_yellow", r0=0.37)
    c.legs_stand("shorts_khaki", shoes="brown", spread=0.20)
    hand = c.arm(-1, (-0.52, -0.22, 0.96), "party_yellow", bend=(-0.06, 0, -0.08), local=True)  # drink held high
    use(crew)
    crew.rod("beer", hand + Vector((0, 0, -0.04)), hand + Vector((0, 0, 0.20)), 0.06, 0.08, segs=6)
    crew.rod("white", hand + Vector((0, 0, 0.20)), hand + Vector((0, 0, 0.25)), 0.085, 0.07, segs=6)
    c.arm(1, (0.42, -0.10, -0.02), "party_yellow", bend=(0.10, 0, 0.02), local=True)
    c.head("shades", "grin", "hair_blonde", "long")
    d = Fig(crew, (0.28, 0.50, hip), rot=(0, 9, 24), s=0.62, skin="skin_brown", lod=0)
    d.torso("shirt_teal", r0=0.37)
    d.legs_stand("white", shoes="sash_pink", spread=0.20)
    d.arm(1, (0.66, -0.02, 0.86), "shirt_teal", bend=(0.08, 0, -0.08), local=True)
    d.arm(-1, (-0.40, -0.20, 1.04), "shirt_teal", bend=(-0.10, 0, -0.06), local=True)
    p = d.on()
    p.rod("sash_pink", (0, 0, 0.44), (0, 0, 0.52), 0.30, 0.22, segs=8, flat=0.8)  # flower garland
    d.head("dot", "o", "hair_black", "short", turn=-15)
    crew.build(root)


def paddleboarder(root):
    b = Part("board")
    out = outline([(0, 0), (0.05, 0.50), (0.15, 0.85), (0.40, 1.0), (0.70, 0.95), (0.90, 0.70), (1.0, 0.32)], 2.5, 0.78)
    loft(b, [ring(out, -0.05, 0.88, 0.97), ring(out, 0.02, sheer=0.05), ring(out, 0.08, 0.95, 0.985, sheer=0.07)],
         ["dutch_orange", "dutch_orange"], cap0="dutch_orange", cap1="dutch_orange")
    b.box("white", (0, -0.72, 0.105), (0.16, 0.56, 0.02), rot=(-3.5, 0, 0))
    b.box("grey_dark", (0, 0.16, 0.085), (0.56, 0.84, 0.02))  # deck pad
    side_prism(b, "grey_dark", [(0.80, -0.04), (1.06, -0.04), (1.02, -0.16)], 0.03)  # fin
    b.build(root)

    sup = Part("tourist", origin=(0, 0.14, 0.10))
    red = "sunburn"
    fig = Fig(sup, (0.02, 0.16, 0.90), rot=(6, 4, 0), skin=red)
    fig.legs_stand("delft_blue", shoes=red, spread=0.22)
    fig.torso(red, r0=0.41, r1=0.33)  # lobster red: forgot the sun cream
    p = fig.on()
    p.rod("delft_blue", (0, 0, -0.08), (0, 0, 0.06), 0.415, 0.40, segs=10, flat=0.8)
    p.rod("party_yellow", (0, 0, 0.04), (0, 0, 0.09), 0.405, 0.395, segs=10, flat=0.8)
    top, low = Vector((0.26, -0.22, 1.80)), Vector((-0.62, -0.34, 0.38))  # paddle, mid-stroke across the body
    fig.arm(1, top, red, bend=(0.10, 0.02, -0.04), sleeve=None)
    fig.arm(-1, top.lerp(low, 0.62), red, bend=(-0.12, 0.02, -0.02), sleeve=None)
    fig.head(eyes="wide", mouth="o", hat="bucket", hat_mat="white", nose="white", cheeks=False, turn=-18)
    use(sup)
    sup.rod("bike_black", top, low, 0.032, segs=6)
    use(sup, xf(top, (0, 31.8, 0)))
    sup.rod("bike_black", (0, -0.11, 0.03), (0, 0.11, 0.03), 0.04, segs=6)
    use(sup, xf(low, (0, 31.8, 0)) @ xf(rot=(0, 0, -55)))
    sup.prism("party_yellow", [(-0.10, 0.06), (0.10, 0.06), (0.16, -0.20), (0.12, -0.40), (-0.12, -0.40), (-0.16, -0.20)],
              0.04, rot=(90, 0, 0))
    use(sup)
    sup.build(root)


def splash_bus(root):
    b, blue, yel = Part("body"), "delft_blue", "cab_yellow"
    out = outline([(0, 0.0), (0.04, 0.36), (0.11, 0.70), (0.20, 0.91), (0.32, 1.0), (0.96, 1.0), (1.0, 0.92)], 2.9, 1.25)
    loft(b, [ring(out, 0.28, 0.84, 0.95), ring(out, 0.52, sheer=0.05), ring(out, 0.84, sheer=0.10),
             ring(out, 0.97, sheer=0.10), ring(out, 0.97, 0.92, 0.96, sheer=0.10), ring(out, 0.93, 0.92, 0.96)],
         [blue, blue, "white", "white", "white"], cap0=blue, cap1="grey_dark")
    for sx in (-1, 1):
        for y in (-0.80, 0.90):
            wheel(b, sx * 0.50, sx * 0.72, y, 0.30, 0.30, hub="cab_yellow")
        for y in (-0.66, 0.00, 0.66, 1.32):
            b.box(yel, (sx * 0.555, y, 1.36), (0.07, 0.08, 0.62))  # pillars
        b.box(yel, (sx * 0.555, 0.33, 1.06), (0.07, 2.06, 0.22))
        life_ring(b, (sx * 0.635, 0.33, 0.76), 0.17)
        b.ball("party_yellow", (sx * 0.34, -1.02, 1.07), r=0.085, sub=1)  # headlights on the foredeck
        b.rod("grey_dark", (sx * 0.34, -1.02, 0.98), (sx * 0.34, -1.02, 1.04), 0.06, segs=6)
    b.box(yel, (0, 1.34, 1.06), (1.18, 0.07, 0.22))
    b.box(yel, (0, -0.68, 1.06), (1.18, 0.07, 0.22))
    b.box("glass", (0, -0.69, 1.40), (1.06, 0.04, 0.50))  # windscreen
    b.box(yel, (0, 0.33, 1.71), (1.26, 2.16, 0.10))  # roof
    b.box("white", (0, 0.33, 1.77), (0.92, 1.80, 0.025))
    b.box("grey_dark", (0, -1.42, 0.70), (0.08, 0.06, 0.34))  # anchor on the stem
    b.box("grey_dark", (0, -1.44, 0.56), (0.30, 0.06, 0.07))
    b.rod("steel", (0, 1.36, 1.76), (0, 1.36, 2.16), 0.016, segs=4)
    pennant(b, "awning_red", 0, 1.36, 2.16, 0.30, 0.20)
    b.box("grey_dark", (0, 1.49, 0.70), (0.04, 0.16, 0.44))  # rudder
    b.rod("steel", (0, 1.40, 0.44), (0, 1.60, 0.44), 0.035, segs=6)
    b.build(root)

    prop = Part("propeller", origin=(0, 1.60, 0.44))  # spin about its Y axis
    prop.ball("brass", (0, 1.63, 0.44), r=0.08, sub=1)
    for k in range(3):
        a = math.radians(120 * k + 30)
        prop.ball("brass", (0.17 * math.sin(a), 1.63, 0.44 + 0.17 * math.cos(a)), scale=(0.10, 0.04, 0.17),
                  rot=(0, 120 * k + 30, 0), sub=1)
    prop.build(root)

    crowd = Part("tourists", origin=(0, 0.3, 0.95))
    looks = [("skin", "shirt_teal", None, "short", "sunhat", None, "dot", "grin"),
             ("skin_tan", "hibiscus", "hair_black", "long", None, None, "shades", "smile"),
             ("skin_brown", "party_yellow", "hair_black", "short", None, None, "wide", "o"),
             ("skin", "white", "hair_ginger", "short", None, None, "dot", "o"),
             ("skin", "bag_purple", "hair_blonde", "long", None, None, "dot", "smile"),
             ("skin_tan", "dutch_orange", None, "short", "cap", "guide_red", "dot", "grin")]
    k = 0
    for y in (-0.33, 0.33, 0.99):
        for sx in (-1, 1):
            skin, shirt, hair, style, hat, hat_mat, eyes, mouth = looks[k]
            fig = Fig(crowd, (sx * 0.31, y, 1.02), rot=(0, 0, sx * 55), s=0.47, skin=skin, lod=0)
            fig.torso(shirt)
            fig.head(eyes, mouth, hair, style, hat, hat_mat)
            if k == 0:
                fig.arm(-1, (-0.84, y - 0.16, 1.52), shirt, bend=(-0.04, 0, 0.06))  # waving at the locals
            if k == 2:
                fig.arm(-1, (-0.80, y - 0.05, 1.20), shirt, bend=(-0.02, 0, -0.06))
            k += 1
    crowd.build(root)


def cruise_ship(root):
    b = Part("hull")
    out = outline([(0, 0), (0.04, 0.30), (0.10, 0.58), (0.20, 0.85), (0.33, 1.0), (0.90, 1.0), (0.97, 0.90), (1.0, 0.72)],
                  3.5, 1.08)
    loft(b, [ring(out, -0.15, 0.80, 0.95), ring(out, 0.12, 0.95, 0.99), ring(out, 0.19, 0.96, 0.99),
             ring(out, 0.62, sheer=0.16), ring(out, 0.62, 0.93, 0.98, sheer=0.16), ring(out, 0.58, 0.93, 0.98)],
         ["navy", "awning_red", "white", "white", "white"], cap0="navy", cap1="cream")
    tiers = [(-0.80, 1.36, 0.92, 0.58, 0.88), (-0.66, 1.20, 0.84, 0.88, 1.16), (-0.52, 0.96, 0.76, 1.16, 1.42)]
    for y0, y1, w, z0, z1 in tiers:
        b.box("white", (0, (y0 + y1) / 2, (z0 + z1) / 2), (w, y1 - y0, z1 - z0))
        b.box("white", (0, (y0 + y1) / 2 + 0.03, z1 + 0.012), (w + 0.07, y1 - y0 + 0.10, 0.025))  # deck edge
        n = int((y1 - y0 - 0.16) / 0.22)
        for i in range(n):
            y = y0 + 0.16 + (y1 - y0 - 0.32) * i / (n - 1)
            for sx in (-1, 1):
                b.box("navy", (sx * (w / 2 + 0.003), y, (z0 + z1) / 2 + 0.01), (0.012, 0.12, 0.11))
    b.box("navy", (0, -0.523, 1.31), (0.68, 0.012, 0.11))  # bridge windows
    b.box("white", (0, -0.46, 1.30), (0.98, 0.12, 0.16))  # bridge wings
    for sx in (-1, 1):
        for i in range(7):
            b.box("navy", (sx * 0.527, -0.42 + 0.28 * i, 0.42), (0.012, 0.075, 0.075))  # portholes
        for y in (-0.36, 0.06, 0.48, 0.90):
            b.ball("dutch_orange", (sx * 0.50, y, 1.00), scale=(0.06, 0.15, 0.065), sub=1)  # lifeboats
            b.box("white", (sx * 0.50, y, 1.045), (0.085, 0.24, 0.02))
    for y in (0.08, 0.60):  # two funnels, raked
        a, d = Vector((0, y, 1.40)), Vector((0, 0.10, 0.66))
        b.rod("awning_red", a, a + d * 0.60, 0.175, 0.165, segs=10)
        b.rod("white", a + d * 0.60, a + d * 0.74, 0.168, 0.164, segs=10)
        b.rod("black", a + d * 0.74, a + d, 0.166, 0.155, segs=10)
    b.ball("smoke", (0, 0.86, 2.26), r=0.13)
    b.ball("smoke", (0, 1.12, 2.44), r=0.17)
    b.box("water", (0, -0.18, 1.432), (0.40, 0.34, 0.02))  # pool
    for i, mat in enumerate(("dutch_orange", "party_yellow", "sash_pink")):
        b.box(mat, (-0.20 + 0.20 * i, -0.42, 1.44), (0.10, 0.07, 0.03))  # sun loungers
    b.rod("steel", (0, -0.47, 1.42), (0, -0.47, 1.80), 0.02, segs=4)  # mast and radar
    b.ball("white", (0, -0.47, 1.82), r=0.065, sub=1)
    b.box("white", (0, -0.47, 1.62), (0.30, 0.03, 0.03))
    b.rod("steel", (0, 1.66, 0.60), (0, 1.66, 1.02), 0.016, segs=4)
    pennant(b, "dutch_orange", 0, 1.66, 1.02, 0.26, 0.18)
    b.box("cream", (0, -1.30, 0.70), (0.14, 0.20, 0.05))  # foredeck capstan
    b.build(root)


# name: (builder, uniform scale, display name, role, role colour, sheet yaw in degrees, afloat)
ENEMY, BOSS = tp.ENEMY, tp.BOSS
MODELS = {
    "rental_biker": (rental_biker, 0.84, "RENTAL BIKER", "ENEMY", ENEMY, 38, False),
    # the slug names the product; shipped text may not, so the caption stays generic
    "segway_tour": (segway_tour, 0.80, "BALANCE-SCOOTER TOUR", "ENEMY", ENEMY, 24, False),
    "scooter": (scooter, 0.93, "SCOOTER", "ENEMY", ENEMY, 38, False),
    "bike_taxi": (bike_taxi, 0.88, "BIKE TAXI", "ENEMY", ENEMY, 46, False),
    "horse_carriage": (horse_carriage, 0.75, "HORSE CARRIAGE", "ENEMY", ENEMY, 50, False),
    "tour_bus": (tour_bus, 1.03, "TOUR BUS", "BOSS", BOSS, 32, False),
    "pedal_boat": (pedal_boat, 1.08, "PEDAL BOAT", "ENEMY", ENEMY, 36, True),
    "canal_cruise": (canal_cruise, 1.00, "CANAL CRUISE", "ENEMY", ENEMY, 52, True),
    "party_boat": (party_boat, 1.00, "PARTY BOAT", "ENEMY", ENEMY, 48, True),
    "paddleboarder": (paddleboarder, 0.92, "PADDLEBOARDER", "ENEMY", ENEMY, 44, True),
    "splash_bus": (splash_bus, 0.94, "SPLASH BUS", "ENEMY", ENEMY, 60, False),
    "cruise_ship": (cruise_ship, 1.00, "CRUISE SHIP", "BOSS", BOSS, 52, True),
}


# --------------------------------------------------------------------------
# Build / export (same exporter settings as tourist.export_model)
# --------------------------------------------------------------------------

def build_model(name):
    builder, Part.scale = MODELS[name][:2]
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    builder(root)
    lo, hi = tp.blender_bounds(root)  # put the origin under the middle of the model's length
    for child in root.children:
        child.location.y -= (lo[1] + hi[1]) / 2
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
    print(f"{name:16s} {tris:5d} tris  {os.path.getsize(path) / 1024:6.1f} KB  w {hi[0] - lo[0]:.2f}  "
          f"len {hi[1] - lo[1]:.2f}  z {lo[2]:+.2f}..{hi[2]:.2f}  [{parts}]")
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
    for name, spec in MODELS.items():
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
        grounded = -0.20 < lo[1] < -0.03 if spec[6] else abs(lo[1]) < 0.03  # boats: origin on the waterline
        centred = abs(lo[2] + hi[2]) < 0.02 and abs(lo[0] + hi[0]) < 0.45
        good = axes and grounded and centred and clean and flat and root_at_origin and tris <= TRI_BUDGET
        ok = ok and good
        print(f"{name:16s} {tris:5d} tris  height(+Y) {hi[1]:.2f}  width(X) {hi[0] - lo[0]:.2f}  "
              f"length(Z) {hi[2] - lo[2]:.2f}  minY {lo[1]:+.3f}  axes={'ok' if axes else 'BAD'} "
              f"{'waterline' if spec[6] else 'grounded'}={'ok' if grounded else 'BAD'} "
              f"centred={'ok' if centred else 'BAD'} no-rot/scale={'ok' if clean else 'BAD'} "
              f"flat-materials={'ok' if flat else 'BAD'} {'OK' if good else 'FAIL'}")
    print("check:", "all conventions hold" if ok else "FAILED")
    return ok


# --------------------------------------------------------------------------
# Contact sheet (4x3) and sprites, on render_sheet's camera / light / backdrop rig
# --------------------------------------------------------------------------

SHEET_SIZE, SPRITE_SIZE, COLUMNS = (2400, 1600), 256, 4
FRAME_W = 22.4  # sheet width in Blender units
COLUMN_X = (-8.25, -2.75, 2.75, 8.25)
INK = tp.INK
TEXT = (1800 / 18.6) / (SHEET_SIZE[0] / FRAME_W)  # same caption size in pixels as sheet_tourist.png
TITLE_SIZE, NAME_SIZE, ROLE_SIZE = 0.50 * TEXT, 0.32 * TEXT, 0.19 * TEXT
TITLE = "TOURIST SEASON: VISITORS ON WHEELS AND ON WATER"
PUDDLE = "#8FD4F2"


def puddle(root, objs, yaw):
    """A patch of canal for a boat to float in (sheet only): hides the hull below the waterline."""
    pts = [o.matrix_world @ v.co for o in objs if o.type == "MESH" for v in o.data.vertices]
    rx = max(abs(p.x) for p in pts) + 0.42
    ry = max(abs(p.y) for p in pts) + 0.42
    verts, n = [], 28
    for z in (0.002, 0.014):
        for k in range(n):
            a = 2 * math.pi * k / n
            c, s = math.cos(a), math.sin(a)
            verts.append((rx * math.copysign(abs(c) ** 0.8, c), ry * math.copysign(abs(s) ** 0.8, s), z))
    faces = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
    faces += [(k, (k + 1) % n, n + (k + 1) % n, n + k) for k in range(n)]
    mesh = bpy.data.meshes.new("puddle")
    mesh.from_pydata(verts, [], faces)
    mat = bpy.data.materials.get("puddle") or bpy.data.materials.new("puddle")
    bsdf = next(nd for nd in mat.node_tree.nodes if nd.bl_idname == "ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = bm.hex_rgba(PUDDLE)
    bsdf.inputs["Roughness"].default_value = 0.45
    mesh.materials.append(mat)
    obj = bpy.data.objects.new("puddle", mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.rotation_euler = (0, 0, math.radians(yaw))
    return obj


def render(sheet_samples=28, sprite_samples=28, sheet_path=SHEET_PATH, sprite_dir=SPRITE_DIR, sprite_size=SPRITE_SIZE,
           sheet=True, sprites=True, sheet_scale=1.0, names=None):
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
    for name, (_, _, title, role, colour, yaw, afloat) in MODELS.items():
        root, objs = tp.import_model(name)
        bpy.context.view_layer.update()
        water = puddle(root, objs, yaw) if afloat else None
        root.rotation_mode = "XYZ"
        root.rotation_euler = (0, 0, math.radians(yaw))  # presentation only; the .glb itself faces +Z
        x0, x1, y0, y1 = rs.screen_bounds(cam, objs + ([water] if water else []))
        items.append(dict(name=name, title=title, role=role, colour=colour, root=root, objs=objs, water=water,
                          cx=(x0 + x1) / 2, up=y1, down=max(-y0, 0.12)))
    rows = [items[i:i + COLUMNS] for i in range(0, len(items), COLUMNS)]
    title_band, name_gap, role_gap, foot = 1.20 * TEXT + 0.1, 0.24, 0.17, 0.30
    caption = name_gap + NAME_SIZE * 0.72 + role_gap + ROLE_SIZE * 0.72
    used = title_band + foot + sum(max(m["up"] for m in row) + max(m["down"] for m in row) + caption for row in rows)
    spare = (2 * half_h - used) / len(rows)
    print(f"sheet layout: {used:.2f} of {2 * half_h:.2f} units used, {spare:.2f} spare per row")
    if spare < 0.1:
        print("WARNING: sheet rows are cramped; raise FRAME_W")
    labels = [rs.add_label(cam, TITLE, TITLE_SIZE, INK, away * (half_h - 0.92 * TEXT - 0.05) * lift, 0.0)]
    y = half_h - title_band
    for row in rows:
        feet = y - spare * 0.65 - max(m["up"] for m in row)
        name_y = feet - max(m["down"] for m in row) - name_gap - NAME_SIZE * 0.72
        role_y = name_y - role_gap - ROLE_SIZE * 0.72
        y = role_y - spare * 0.35
        for m, col_x in zip(row, COLUMN_X):
            anchor = right * col_x + away * feet * lift
            m["root"].location = anchor - right * m["cx"]
            if m["water"]:
                m["water"].location = m["root"].location
            labels.append(rs.add_label(cam, m["title"], NAME_SIZE, INK, anchor, feet - name_y))
            labels.append(rs.add_label(cam, m["role"], ROLE_SIZE, m["colour"], anchor, feet - role_y))
    x0, x1, y0, y1 = rs.screen_bounds(cam, [o for m in items for o in m["objs"]])
    print(f"sheet bounds x {x0:.2f}..{x1:.2f} (of +-{half_w:.2f}), y {y0:.2f}..{y1:.2f} (of +-{half_h:.2f})")
    if x0 < -half_w or x1 > half_w or y0 < -half_h or y1 > half_h:
        print("WARNING: sheet models overflow the frame")
    if sheet:
        size = (int(SHEET_SIZE[0] * sheet_scale), int(SHEET_SIZE[1] * sheet_scale))
        rs.render(scene, sheet_path, size, sheet_samples, transparent=False)

    # sprites: one model at a time, transparent film, no ground, puddles or captions
    if sprites:
        for obj in [ground] + labels + [m["water"] for m in items if m["water"]]:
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
    ap.add_argument("names", nargs="*", help="models to build, or sprites to render (default: all)")
    ap.add_argument("--samples", type=int, default=28, help="Cycles samples for the sheet")
    ap.add_argument("--sprite-samples", type=int, default=28)
    ap.add_argument("--sheet-only", action="store_true")
    ap.add_argument("--sprites-only", action="store_true")
    ap.add_argument("--sheet-scale", type=float, default=1.0, help="render the sheet smaller (previews)")
    ap.add_argument("--preview", metavar="DIR", help="write the sheet and 512px sprites to DIR instead of assets/")
    args = ap.parse_args()
    if args.command in ("all", "build"):
        build(args.names)
    if args.command in ("all", "check"):
        if not check() and args.command == "check":
            sys.exit(1)
    if args.command in ("all", "render"):
        kw = dict(sheet_samples=args.samples, sprite_samples=args.sprite_samples, sheet=not args.sprites_only,
                  sprites=not args.sheet_only, sheet_scale=args.sheet_scale,
                  names=args.names if args.command == "render" else None)
        if args.preview:
            os.makedirs(args.preview, exist_ok=True)
            kw.update(sheet_path=os.path.join(args.preview, "sheet.png"), sprite_dir=args.preview, sprite_size=512)
        render(**kw)


if __name__ == "__main__":
    main()
