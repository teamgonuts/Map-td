#!/usr/bin/env python3
"""Procedurally build the Map-td toy-diorama models and export one .glb each.

    python tools/blender/build_models.py            # all models
    python tools/blender/build_models.py goose      # just some

Conventions: Blender +Z up, characters face -Y, origin at the feet, ~2 units
tall. Export is glTF binary with +Y up (so models face +Z in three.js).
Every model is a root empty (named after the model) with a few named child
meshes ("body", "head", "arm", ...) whose origins sit on their pivot.
"""
import math
import os
import sys

import bpy  # must come first: it registers bmesh/mathutils
import bmesh
from mathutils import Euler, Matrix, Vector

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
OUT_DIR = os.path.join(ROOT, "assets", "models")

# name: (hex, roughness, metallic, emission strength)
MATERIALS = {
    "flamingo_pink": ("#F2558A", 0.55, 0.0, 0.0),
    "flamingo_shade": ("#D93B74", 0.55, 0.0, 0.0),
    "lawn_green": ("#5DBB63", 0.8, 0.0, 0.0),
    "gnome_red": ("#D8392B", 0.6, 0.0, 0.0),
    "gnome_blue": ("#3B6FD4", 0.6, 0.0, 0.0),
    "goose_white": ("#F6F4EC", 0.7, 0.0, 0.0),
    "goose_shade": ("#DEDBCF", 0.7, 0.0, 0.0),
    "beak_orange": ("#F29A2E", 0.5, 0.0, 0.0),
    "roomba_charcoal": ("#2E3238", 0.4, 0.0, 0.0),
    "roomba_top": ("#474D57", 0.35, 0.0, 0.0),
    "blazer_salmon": ("#F08A7A", 0.7, 0.0, 0.0),
    "hair_blonde": ("#F2D16B", 0.5, 0.0, 0.0),
    "skin": ("#F0C2A2", 0.7, 0.0, 0.0),
    "skin_shade": ("#E09E80", 0.7, 0.0, 0.0),
    "white": ("#FBFAF5", 0.6, 0.0, 0.0),
    "cream": ("#F7E4D2", 0.6, 0.0, 0.0),
    "black": ("#1E2024", 0.5, 0.0, 0.0),
    "brown": ("#6B4226", 0.7, 0.0, 0.0),
    "wood": ("#A26A3A", 0.7, 0.0, 0.0),
    "gold": ("#F2C230", 0.35, 0.6, 0.0),
    "brass": ("#D2A62C", 0.35, 0.7, 0.0),
    "brass_dark": ("#8F6B1C", 0.4, 0.7, 0.0),
    "sprinkler_grey": ("#8D949C", 0.5, 0.0, 0.0),
    "grey_dark": ("#5E656E", 0.5, 0.0, 0.0),
    "hose_green": ("#2F8F4E", 0.6, 0.0, 0.0),
    "water": ("#7FD6F7", 0.2, 0.0, 0.0),
    "steel": ("#D9DEE4", 0.25, 0.8, 0.0),
    "tape": ("#E6D29A", 0.8, 0.0, 0.0),
    "led_red": ("#FF2B2B", 0.3, 0.0, 4.0),
    "lipstick": ("#C22F3A", 0.5, 0.0, 0.0),
    "tongue": ("#E8607A", 0.6, 0.0, 0.0),
    "ink": ("#4A4F57", 0.8, 0.0, 0.0),
}


def _srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_rgba(h):
    h = h.lstrip("#")
    return tuple(_srgb_to_linear(int(h[i:i + 2], 16) / 255.0) for i in (0, 2, 4)) + (1.0,)


def material(name):
    """Flat-colour Principled material, created once per .blend session."""
    mat = bpy.data.materials.get(name)
    if mat:
        return mat
    hexcol, rough, metal, emit = MATERIALS[name]
    mat = bpy.data.materials.new(name)
    bsdf = next(n for n in mat.node_tree.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")
    rgba = hex_rgba(hexcol)
    bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if emit:
        bsdf.inputs["Emission Color"].default_value = rgba
        bsdf.inputs["Emission Strength"].default_value = emit
    mat.diffuse_color = rgba
    return mat


def _xf(loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
    return Matrix.LocRotScale(Vector(loc), Euler([math.radians(a) for a in rot]), Vector(scale))


def _spline(pts, radii, n):
    """Catmull-Rom resample of a polyline (and its per-point radii)."""
    P = [Vector(p) for p in pts]
    if n <= 1 or len(P) < 3:
        return P, list(radii)
    ext = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]
    out, rad = [], []
    for i in range(len(P) - 1):
        p0, p1, p2, p3 = ext[i:i + 4]
        for s in range(n):
            t = s / n
            out.append(0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3))
            rad.append(radii[i] * (1 - t) + radii[i + 1] * t)
    out.append(P[-1])
    rad.append(radii[-1])
    return out, rad


class Part:
    """One named mesh object, assembled from flat-shaded primitives."""

    scale = 1.0  # uniform model scale, set per model by build_model()

    def __init__(self, name, origin=(0, 0, 0)):
        self.name, self.origin = name, Vector(origin)
        self.bm, self.mats, self.frame = bmesh.new(), [], Matrix.Identity(4)

    def at(self, loc=(0, 0, 0), rot=(0, 0, 0)):
        """Local frame for the primitives added after this call."""
        self.frame = _xf(loc, rot)
        return self

    def _done(self, verts, mat, faces=None):
        if mat not in self.mats:
            self.mats.append(mat)
        idx = self.mats.index(mat)
        for f in faces if faces is not None else {f for v in verts for f in v.link_faces}:
            f.material_index = idx
        bmesh.ops.transform(self.bm, matrix=self.frame, verts=verts)

    def ball(self, mat, loc, r=1.0, scale=(1, 1, 1), rot=(0, 0, 0), sub=2):
        m = _xf(loc, rot, Vector(scale) * r)
        self._done(bmesh.ops.create_icosphere(self.bm, subdivisions=sub, radius=1.0, matrix=m)["verts"], mat)

    def box(self, mat, loc, size, rot=(0, 0, 0)):
        self._done(bmesh.ops.create_cube(self.bm, size=1.0, matrix=_xf(loc, rot, size))["verts"], mat)

    def tube(self, mat, pts, r, segs=8, smooth=4, flat=1.0, tip=None):
        """Sweep a ring along a path. r: float or per-point list. flat squashes
        the ring vertically. tip=(material, start_fraction) recolours the end."""
        radii = [r] * len(pts) if isinstance(r, (int, float)) else list(r)
        path, radii = _spline(pts, radii, smooth)
        rings, side = [], None
        for i, p in enumerate(path):
            t = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
            if side is None:
                side = t.cross(Vector((0, 0, 1)))
                side = side.normalized() if side.length > 1e-4 else Vector((1, 0, 0))
            else:  # parallel transport keeps the ring from twisting
                side = (prev_t.rotation_difference(t) @ side).normalized()
            prev_t, up = t, t.cross(side)
            rad = max(radii[i], 0.004)
            rings.append([self.bm.verts.new(p + rad * (math.cos(a) * side + math.sin(a) * up * flat))
                          for a in (2 * math.pi * k / segs for k in range(segs))])
        body, end = [], []
        split = int(round(tip[1] * (len(rings) - 1))) if tip else len(rings)
        for i in range(len(rings) - 1):
            a, b = rings[i], rings[i + 1]
            quads = [self.bm.faces.new((a[k], a[(k + 1) % segs], b[(k + 1) % segs], b[k])) for k in range(segs)]
            (end if i >= split else body).extend(quads)
        body.append(self.bm.faces.new(rings[0]))
        (end if tip else body).append(self.bm.faces.new(rings[-1]))
        verts = [v for ring in rings for v in ring]
        if tip:
            self._done([], tip[0], end)
        self._done(verts, mat, body)

    def rod(self, mat, a, b, r1, r2=None, segs=8, flat=1.0):
        """Cylinder / cone between two points."""
        self.tube(mat, [a, b], [r1, r1 if r2 is None else r2], segs=segs, smooth=0, flat=flat)

    def prism(self, mat, pts, thick, loc=(0, 0, 0), rot=(0, 0, 0)):
        """Extrude a 2D outline (local XY) by `thick` along local Z."""
        m = _xf(loc, rot)
        lo = [self.bm.verts.new(m @ Vector((x, y, -thick / 2))) for x, y in pts]
        hi = [self.bm.verts.new(m @ Vector((x, y, thick / 2))) for x, y in pts]
        n = len(pts)
        self.bm.faces.new(lo)
        self.bm.faces.new(hi)
        for k in range(n):
            self.bm.faces.new((lo[k], lo[(k + 1) % n], hi[(k + 1) % n], hi[k]))
        self._done(lo + hi, mat)

    def build(self, parent, parent_origin=(0, 0, 0)):
        s = Part.scale
        bmesh.ops.translate(self.bm, verts=self.bm.verts, vec=-self.origin)
        bmesh.ops.scale(self.bm, verts=self.bm.verts, vec=(s, s, s))
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        mesh = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(mesh)
        self.bm.free()
        for name in self.mats:
            mesh.materials.append(material(name))
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.parent = parent
        obj.location = (self.origin - Vector(parent_origin)) * s
        return obj


# --------------------------------------------------------------------------
# Models (authored unscaled; see MODELS for the final uniform scale)
# --------------------------------------------------------------------------

def flamingo_sentry(root):
    base = Part("base")
    base.rod("lawn_green", (0, 0, 0), (0, 0, 0.14), 0.50, 0.42, segs=12)
    for a in range(5):  # grass tufts
        x, y = 0.30 * math.cos(a * 1.9 + 0.4), 0.30 * math.sin(a * 1.9 + 0.4)
        base.rod("lawn_green", (x, y, 0.12), (x * 1.15, y * 1.15, 0.30), 0.06, 0.01, segs=4)
    base.rod("flamingo_shade", (0, 0, 0.14), (0, 0.04, 1.04), 0.045, 0.04, segs=6)
    base.build(root)

    body = Part("body", origin=(0, 0.04, 1.0))  # yaw this to aim
    body.ball("flamingo_pink", (0, 0.08, 1.30), scale=(0.42, 0.62, 0.40), sub=3)
    body.rod("flamingo_pink", (0, 0.48, 1.36), (0, 0.98, 1.64), 0.24, 0.03, segs=6, flat=0.6)
    for sx in (-1, 1):
        body.ball("flamingo_shade", (sx * 0.37, 0.16, 1.34), scale=(0.11, 0.44, 0.25), rot=(14, 0, sx * -8))
    body.tube("flamingo_pink", [(0, -0.36, 1.40), (0, -0.90, 1.66), (0, -0.78, 2.04),
                                (0, -0.26, 2.20), (0, -0.16, 2.46), (0, -0.42, 2.63)],
              [0.125, 0.10, 0.09, 0.085, 0.085, 0.09], segs=8, smooth=4)
    body.ball("flamingo_pink", (0, -0.46, 2.64), r=0.215, scale=(1, 1.1, 1), sub=3)
    body.tube("cream", [(0, -0.60, 2.63), (0, -0.90, 2.56), (0, -1.02, 2.28)], [0.115, 0.10, 0.03],
              segs=6, smooth=3, tip=("black", 0.5))
    for sx in (-1, 1):
        body.ball("white", (sx * 0.165, -0.56, 2.71), r=0.07, sub=1)
        body.ball("black", (sx * 0.205, -0.60, 2.715), r=0.04, sub=1)
    body.build(root)


def gnome_sniper(root):
    body = Part("body")
    for sx in (-1, 1):
        body.ball("brown", (sx * 0.18, -0.12, 0.09), scale=(0.16, 0.26, 0.10))
    body.rod("gnome_blue", (0, 0, 0.08), (0, 0, 0.94), 0.46, 0.32, segs=10)
    body.rod("black", (0, 0, 0.40), (0, 0, 0.52), 0.425, 0.405, segs=10)
    body.box("gold", (0, -0.41, 0.46), (0.16, 0.05, 0.14))
    # right arm grips the rifle, left arm hangs in a fist
    body.tube("gnome_blue", [(-0.31, 0, 0.84), (-0.56, 0.04, 0.72), (-0.56, -0.14, 0.74)], 0.10, segs=6, smooth=2)
    body.ball("skin", (-0.56, -0.18, 0.74), r=0.11)
    body.tube("gnome_blue", [(0.31, 0, 0.84), (0.50, -0.02, 0.66), (0.48, -0.10, 0.50)], 0.10, segs=6, smooth=2)
    body.ball("skin", (0.48, -0.12, 0.46), r=0.11)
    body.build(root)

    head = Part("head", origin=(0, 0, 0.94))
    head.ball("skin", (0, 0, 1.20), r=0.38, sub=3)
    for sx in (-1, 1):
        head.ball("skin", (sx * 0.38, 0.02, 1.18), r=0.10, sub=1)
        head.ball("white", (sx * 0.13, -0.41, 1.08), scale=(0.17, 0.09, 0.09), rot=(0, sx * 18, 0))  # moustache
        head.box("white", (sx * 0.15, -0.34, 1.37), (0.18, 0.06, 0.06), rot=(0, sx * 16, 0))  # eyebrow
    head.ball("skin_shade", (0, -0.39, 1.16), r=0.12)
    head.ball("black", (0.15, -0.335, 1.27), r=0.05, sub=1)
    head.box("black", (-0.15, -0.345, 1.27), (0.13, 0.03, 0.03), rot=(0, -10, 0))  # aiming squint
    head.rod("white", (0, -0.22, 1.12), (0, -0.34, 0.36), 0.42, 0.04, segs=8, flat=0.55)  # beard
    head.rod("gnome_red", (0, 0.02, 1.40), (0, 0.26, 2.46), 0.43, 0.0, segs=10)  # hat
    head.build(root)

    rifle = Part("rifle", origin=(-0.56, -0.16, 0.76))
    rifle.at((-0.56, -0.16, 0.76), rot=(-14, 0, 0))
    rifle.box("wood", (0, 0.32, -0.04), (0.08, 0.38, 0.16))
    rifle.box("black", (0, -0.04, 0.01), (0.08, 0.42, 0.11))
    rifle.rod("grey_dark", (0, -0.22, 0.02), (0, -1.36, 0.02), 0.038, segs=6)
    rifle.rod("black", (0, -1.28, 0.02), (0, -1.44, 0.02), 0.055, segs=6)
    rifle.rod("black", (0, 0.16, 0.125), (0, -0.30, 0.125), 0.05, segs=6)  # scope
    rifle.rod("water", (0, -0.30, 0.125), (0, -0.31, 0.125), 0.04, segs=6)
    rifle.build(root)


def sprinkler(root):
    base = Part("base")
    base.rod("sprinkler_grey", (0, 0, 0), (0, 0, 0.10), 0.62, 0.56, segs=14)
    base.rod("sprinkler_grey", (0, 0, 0.10), (0, 0, 0.22), 0.40, 0.30, segs=12)
    base.rod("grey_dark", (0, 0, 0.22), (0, 0, 0.84), 0.15, 0.11, segs=10)
    base.rod("sprinkler_grey", (0, 0, 0.80), (0, 0, 0.90), 0.17, 0.17, segs=10)
    base.tube("hose_green", [(0.28, 0.16, 0.13), (0.72, 0.34, 0.075), (1.02, 0.62, 0.075), (1.04, 1.02, 0.075)],
              0.075, segs=6, smooth=3)
    base.rod("brass", (0.26, 0.15, 0.135), (0.42, 0.215, 0.115), 0.10, segs=6)
    base.build(root)

    arm = Part("arm", origin=(0, 0, 0.90))  # spin around its local up axis
    arm.rod("brass", (0, 0, 0.90), (0, 0, 1.08), 0.13, 0.11, segs=8)
    arm.ball("brass", (0, 0, 1.08), r=0.11, sub=1)
    arm.rod("brass", (-0.86, 0, 0.99), (0.86, 0, 0.99), 0.055, segs=6)
    spray = Part("spray", origin=(0, 0, 0.90))  # optional droplets, child of arm
    for sx in (-1, 1):
        tip = Vector((sx * 0.86, sx * -0.26, 1.15))
        arm.rod("brass", (sx * 0.86, sx * 0.05, 0.98), tip, 0.085, 0.055, segs=6)
        arm.rod("brass_dark", tip, tip + Vector((0, sx * -0.07, 0.04)), 0.065, 0.035, segs=6)
        for k in range(1, 5):
            t = k * 0.13
            p = tip + Vector((sx * 0.05 * k, sx * -1.15 * t, 0.62 * t - 0.95 * t * t))
            spray.ball("water", p, r=0.075 - 0.009 * k, sub=1)
    arm_obj = arm.build(root)
    spray.build(arm_obj, parent_origin=arm.origin)


def goose(root):
    body = Part("body")
    body.ball("goose_white", (0, 0.14, 0.80), scale=(0.52, 0.74, 0.48), sub=3)
    body.ball("goose_white", (0, -0.30, 0.88), scale=(0.34, 0.32, 0.34))
    body.rod("goose_white", (0, 0.64, 0.94), (0, 1.06, 1.26), 0.27, 0.03, segs=6, flat=0.6)
    for sx in (-1, 1):
        body.rod("beak_orange", (sx * 0.21, 0.10, 0.44), (sx * 0.21, 0.06, 0.04), 0.05, segs=6)
        body.rod("beak_orange", (sx * 0.21, 0.14, 0.04), (sx * 0.26, -0.34, 0.04), 0.06, 0.19, segs=5, flat=0.2)
    body.build(root)

    for sx, name in ((1, "wing_l"), (-1, "wing_r")):  # flared, ready to flap
        wing = Part(name, origin=(sx * 0.46, -0.16, 0.98))
        wing.ball("goose_shade", (sx * 0.53, 0.16, 0.90), scale=(0.09, 0.48, 0.25), rot=(10, 0, sx * -11))
        wing.build(root)

    head = Part("neck_head", origin=(0, -0.40, 1.00))
    head.tube("goose_white", [(0, -0.36, 1.00), (0, -0.66, 1.42), (0, -0.60, 1.84), (0, -0.72, 2.14)],
              [0.17, 0.125, 0.11, 0.12], segs=8, smooth=4)
    head.ball("goose_white", (0, -0.78, 2.20), r=0.215, scale=(1, 1.15, 0.95), sub=3)
    head.rod("beak_orange", (0, -0.92, 2.215), (0, -1.32, 2.26), 0.125, 0.04, segs=6, flat=0.5)  # HONK
    head.rod("beak_orange", (0, -0.92, 2.15), (0, -1.22, 2.03), 0.105, 0.035, segs=6, flat=0.4)
    head.ball("tongue", (0, -1.04, 2.145), scale=(0.05, 0.11, 0.03), rot=(14, 0, 0), sub=1)
    for sx in (-1, 1):
        head.ball("black", (sx * 0.155, -0.915, 2.27), r=0.05, sub=1)
        head.box("black", (sx * 0.14, -0.945, 2.355), (0.18, 0.055, 0.05), rot=(0, sx * -28, 0))  # angry brow
    head.build(root)


def rogue_roomba(root):
    body = Part("body")
    body.rod("roomba_charcoal", (0, 0, 0.05), (0, 0, 0.25), 0.80, 0.80, segs=20)
    body.rod("roomba_charcoal", (0, 0, 0.25), (0, 0, 0.30), 0.80, 0.72, segs=20)
    body.rod("roomba_top", (0, 0, 0.30), (0, 0, 0.315), 0.62, 0.60, segs=20)
    body.rod("steel", (0.36, 0.30, 0.315), (0.36, 0.30, 0.34), 0.11, 0.10, segs=10)  # CLEAN button
    body.rod("lawn_green", (0.36, 0.30, 0.34), (0.36, 0.30, 0.35), 0.06, 0.05, segs=8)
    for sx in (-1, 1):
        body.rod("black", (sx * 0.42, 0, 0.09), (sx * 0.56, 0, 0.09), 0.09, segs=8)
    body.build(root)

    eye = Part("eye", origin=(0, -0.80, 0.17))
    eye.ball("black", (0, -0.775, 0.17), scale=(0.24, 0.06, 0.10))
    eye.ball("led_red", (0, -0.80, 0.17), scale=(0.15, 0.06, 0.07))
    eye.build(root)

    knife = Part("knife", origin=(0, 0.30, 0.315)).at((0.03, 0.16, 0.315), rot=(0, 0, 4))
    knife.prism("steel", [(-0.22, 0), (-0.22, -0.62), (-0.14, -1.02), (0.05, -1.36), (0.09, -0.98), (0.09, 0)],
                0.03, loc=(0, 0, 0.015))
    knife.box("wood", (-0.03, 0.27, 0.035), (0.14, 0.54, 0.07))
    for y in (0.12, 0.42):
        knife.rod("steel", (-0.03, y, 0.07), (-0.03, y, 0.076), 0.03, segs=6)
    strip = [(-0.40, 0), (-0.13, 0.075), (0.13, 0.075), (0.40, 0), (0.40, 0.02), (0.13, 0.095), (-0.13, 0.095), (-0.40, 0.02)]
    knife.prism("tape", strip, 0.17, loc=(-0.03, 0.27, 0), rot=(90, 0, 10))  # the strip of tape
    knife.prism("tape", [(x * 1.05, z * 0.45) for x, z in strip], 0.13, loc=(-0.07, -0.16, 0), rot=(90, 0, -9))
    knife.build(root)


def hoa_inspector(root):
    body = Part("body")
    for sx in (-1, 1):
        body.ball("black", (sx * 0.18, -0.09, 0.07), scale=(0.12, 0.23, 0.08))
        body.rod("white", (sx * 0.18, 0, 0.08), (sx * 0.17, 0, 1.00), 0.12, 0.16, segs=8)
        body.ball("blazer_salmon", (sx * 0.44, 0, 1.66), scale=(0.17, 0.21, 0.13))  # shoulder pad
    body.rod("blazer_salmon", (0, 0, 0.84), (0, 0, 0.96), 0.46, 0.41, segs=10, flat=0.68)
    body.rod("blazer_salmon", (0, 0, 0.96), (0, 0, 1.72), 0.41, 0.48, segs=10, flat=0.68)
    body.prism("white", [(-0.15, 0), (0.15, 0), (0, -0.38)], 0.06, loc=(0, -0.305, 1.71), rot=(90, 0, 0))
    for z in (1.20, 1.04):
        body.ball("gold", (0, -0.295 + (1.2 - z) * 0.03, z), r=0.04, sub=1)
    body.ball("gold", (0.22, -0.30, 1.50), r=0.05, sub=1)  # HOA pin
    body.rod("skin", (0, 0, 1.70), (0, 0, 1.88), 0.11, segs=8)
    body.build(root)

    head = Part("head", origin=(0, 0, 1.80))
    head.ball("skin", (0, -0.02, 2.12), r=0.36, sub=3)
    head.ball("hair_blonde", (0, 0.14, 2.26), scale=(0.52, 0.45, 0.45), sub=3)  # the bob
    for sx in (-1, 1):
        head.ball("hair_blonde", (sx * 0.37, -0.07, 2.02), scale=(0.18, 0.35, 0.37), rot=(0, 0, sx * 6))
        head.ball("black", (sx * 0.13, -0.355, 2.14), r=0.042, sub=1)
        head.box("brown", (sx * 0.135, -0.35, 2.225), (0.15, 0.04, 0.04), rot=(0, sx * -22, 0))  # glare
    head.ball("hair_blonde", (0.05, -0.25, 2.39), scale=(0.37, 0.17, 0.15), rot=(0, 14, 0))  # swoop fringe
    head.ball("skin_shade", (0, -0.385, 2.06), r=0.05, sub=1)
    head.box("lipstick", (0, -0.35, 1.955), (0.13, 0.04, 0.04))
    head.build(root)

    arm_l = Part("arm_l", origin=(0.48, 0, 1.62))  # hand on hip
    arm_l.tube("blazer_salmon", [(0.48, 0, 1.62), (0.84, 0.10, 1.30), (0.46, -0.10, 1.06)], 0.105, segs=6, smooth=2)
    arm_l.ball("skin", (0.43, -0.14, 1.04), r=0.11)
    arm_l.build(root)

    arm_r = Part("arm_r", origin=(-0.48, 0, 1.62))  # brandishing the citation
    arm_r.tube("blazer_salmon", [(-0.48, 0, 1.62), (-0.66, -0.20, 1.30), (-0.56, -0.54, 1.38)], 0.105, segs=6, smooth=2)
    arm_r.ball("skin", (-0.55, -0.58, 1.39), r=0.11)
    arm_obj = arm_r.build(root)

    clip = Part("clipboard", origin=(-0.55, -0.58, 1.39)).at((-0.58, -0.68, 1.56), rot=(-10, 0, -14))
    clip.box("wood", (0, 0, 0), (0.42, 0.035, 0.56))
    clip.box("white", (0, -0.022, -0.02), (0.35, 0.02, 0.45))
    clip.box("steel", (0, -0.03, 0.245), (0.17, 0.045, 0.07))
    for k in range(4):
        clip.box("ink", (-0.02 if k % 2 else 0, -0.034, 0.13 - 0.075 * k), (0.22 if k % 2 else 0.26, 0.01, 0.028))
    clip.box("lipstick", (0.06, -0.034, -0.18), (0.15, 0.012, 0.07), rot=(0, 14, 0))  # VIOLATION stamp
    clip.build(arm_obj, parent_origin=arm_r.origin)


# name: (builder, uniform scale)
MODELS = {
    "flamingo_sentry": (flamingo_sentry, 0.85),
    "gnome_sniper": (gnome_sniper, 0.85),
    "sprinkler": (sprinkler, 1.25),
    "goose": (goose, 0.90),
    "rogue_roomba": (rogue_roomba, 1.15),
    "hoa_inspector": (hoa_inspector, 1.00),
}


def build_model(name):
    """Build one model into the current scene; returns its root empty."""
    builder, Part.scale = MODELS[name]
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    builder(root)
    return root


def triangle_count(root):
    total = 0
    for obj in root.children_recursive:
        if obj.type == "MESH":
            obj.data.calc_loop_triangles()
            total += len(obj.data.loop_triangles)
    return total


def export_model(name):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    root = build_model(name)
    bpy.context.view_layer.update()
    tris = triangle_count(root)
    top = max((o.matrix_world @ Vector(c)).z for o in root.children_recursive if o.type == "MESH" for c in o.bound_box)
    path = os.path.join(OUT_DIR, name + ".glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_yup=True, export_apply=True,
                              export_animations=False, export_cameras=False, export_lights=False,
                              export_extras=False)
    parts = ", ".join(o.name for o in root.children_recursive)
    print(f"{name:16s} {tris:5d} tris  {os.path.getsize(path) / 1024:6.1f} KB  height {top:.2f}  [{parts}]")
    return tris


def main(names=None):
    os.makedirs(OUT_DIR, exist_ok=True)
    for name in names or MODELS:
        if name not in MODELS:
            sys.exit(f"unknown model '{name}'; choose from: {', '.join(MODELS)}")
        tris = export_model(name)
        if tris > 3000:
            print(f"  WARNING: {name} is over the 3k triangle budget")
    print("wrote", OUT_DIR)


if __name__ == "__main__":
    main(sys.argv[1:])
