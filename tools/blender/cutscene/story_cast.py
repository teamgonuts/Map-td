#!/usr/bin/env python3
"""The shared cast of the story films: Greet, Henk, Koos, the Girl, the Preacher and their small props.

    import story_cast as sc
    g = sc.greet(sc.new_root("greet"), outfit="hivis", pose="point")
    sc.place(g.root, x, y, yaw, sc.HERO)
    g.arm_r.rotation_euler.x = ...          # every named part is an object with its origin on its pivot
    sc.set_mood(g, "kind")                  # brows and mouth

    python tools/blender/cutscene/story_cast.py --out <scratch dir>     # the contact sheet, poc/story/cast_sheet.jpg

Every figure function returns a Figure (a dict with attribute access):
    root            the empty that was passed in (or a new one when root is None)
    body            torso; head and arms are its children, so rotating it leans the whole upper body
    legs            Henk, the Girl and the Preacher only (Greet and Koos wear a dress and a gown: body pivots
                    at the ground)
    head            pivot at the neck
    arm_l, arm_r    pivot at the shoulder; the character's left is +X. Whatever a hand holds is a child of that arm
    brows           (brow_l, brow_r), also as fig.brow_l / fig.brow_r; use set_brows(fig, degrees), negative = cross
    mouth, mouths   the visible mouth and all of them by kind ("smile", "flat", "frown", "open"); set_mouth()
    hand_l, hand_r  where the fists are in the built pose (root space, before the root is scaled)
    plus the props of the outfit or pose, by name: bag, thermos, broom, megaphone, hardhat, herring, photo,
    cash_box (child "lid"), key_ring, plunger (child "handle"), case, crate, leaflets.

Figures are built like the packs build them (Blender +Z up, facing -Y, feet on the ground, sb.PART_SCALE) from the
same helpers and numbers as storyboard.truus / henk / girl and tourist_locals_c.houseboat_grump; scale the root
with sb.TOY / sb.HERO for the film set. Props made by the functions at the end are in the same units as the
figures: give them the same scale. No text, logos, lettering or religious symbols anywhere.
"""
import argparse
import math
import os
import sys
import tempfile

sys.dont_write_bytecode = True

import bpy  # must come first: it registers bmesh/mathutils
from mathutils import Euler, Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import storyboard as sb  # noqa: E402  (also puts tools/blender and the packs on the path)
import tourist_locals_c as lc  # noqa: E402  (Koos's face and gown colours)

ca, bm, tp, fa, la = sb.ca, sb.bm, sb.tp, sb.fa, sb.la
Part = bm.Part
new_root, place = sb.new_root, sb.place
TOY, HERO, PART_SCALE = sb.TOY, sb.HERO, sb.PART_SCALE

SEAT = 0.40      # top of the bench seat that sitting figures are built for (model units, like every number here)
CASE_SEAT = 0.55  # top of the Girl's suitcase lying flat
CRATE_H = 0.46   # the Preacher's crate
SHEET_PATH = os.path.join(sb.STORY_DIR, "cast_sheet.jpg")

GREET_OUTFITS = ("apron", "shopping", "night", "broom", "hivis", "hardhat")
GREET_POSES = ("stand", "arms_folded", "point", "offer", "lean_out", "sit", "sweep", "hold_photo")
HENK_POSES = ("stand", "wave", "count", "sit")
KOOS_PROPS = (None, "keys", "plunger")
KOOS_POSES = ("stand", "hold_up", "kneel")
GIRL_POSES = ("walk", "ask", "sit_on_case", "reach", "wave")
PREACHER_POSES = ("preach", "lowered")
# mood: (brow angle, mouth). Negative brows are tilted down towards the nose.
MOODS = {"happy": (4, "smile"), "grumpy": (-20, "frown"), "cross": (-22, "flat"), "neutral": (0, "flat"), "kind": (12, "smile"),
         "cheerful": (14, "smile"), "sad": (20, "flat"), "ask": (12, "open")}

bm.MATERIALS.update({
    "sc_cardigan": ("#4A9C96", 0.8, 0.0, 0.0),
    "sc_nightgown": ("#E6EDF8", 0.75, 0.0, 0.0),
    "sc_brow": ("#8E97A3", 0.6, 0.0, 0.0),
    "sc_hivis": ("#E6F01E", 0.55, 0.0, 0.0),
    "sc_reflect": ("#AEB6BF", 0.3, 0.4, 0.0),
    "sc_hardhat": ("#F8F7F1", 0.35, 0.0, 0.0),
    "sc_bag": ("#E9DDBF", 0.85, 0.0, 0.0),
    "sc_orange": ("#FF8A1F", 0.55, 0.0, 0.0),
    "sc_mega": ("#E3352B", 0.4, 0.0, 0.0),
    "sc_thermos": ("#2F8A5B", 0.35, 0.2, 0.0),
    "sc_cashbox": ("#3C8F74", 0.4, 0.3, 0.0),
    "sc_keybox": ("#8D949C", 0.45, 0.3, 0.0),
    "sc_iron": ("#3B4048", 0.45, 0.7, 0.0),
    "sc_sepia": ("#B89A6E", 0.6, 0.0, 0.0),
    "sc_bench": ("#B07A45", 0.75, 0.0, 0.0),
    "sc_plunger": ("#D8302A", 0.45, 0.0, 0.0),
    "sc_plunger_dark": ("#A31F1F", 0.5, 0.0, 0.0),
    "sc_coat": ("#2F3B52", 0.8, 0.0, 0.0),
    "sc_coat_dark": ("#222B3D", 0.8, 0.0, 0.0),
    "sc_trouser": ("#4A4F5C", 0.8, 0.0, 0.0),
    "sc_shoe": ("#3A2A20", 0.6, 0.0, 0.0),
    "sc_scarf_a": ("#F28C28", 0.8, 0.0, 0.0),
    "sc_scarf_b": ("#F7EBD0", 0.8, 0.0, 0.0),
    "sc_crate": ("#C99C60", 0.8, 0.0, 0.0),
    "sc_crate_b": ("#A97E48", 0.8, 0.0, 0.0),
    "sc_crate_in": ("#5A4025", 0.9, 0.0, 0.0),
    "sc_leaflet": ("#FFE27A", 0.8, 0.0, 0.0),
    "sc_ground": ("#CFCBC2", 0.9, 0.0, 0.0),
})


# --------------------------------------------------------------------------
# The rig: named parts with their origins on their pivots
# --------------------------------------------------------------------------

class Figure(dict):
    """What a figure function returns: fig["head"] or fig.head."""

    def __getattr__(self, key):
        try:
            return self[key]
        except KeyError:
            raise AttributeError(key) from None


class _Rig:
    def __init__(self, root, name, frame=None):
        Part.scale = PART_SCALE
        self.root = root if root is not None else new_root(name)
        self.root.rotation_mode = "XYZ"
        self.fig = Figure(root=self.root, name=name)
        self.frame = frame if frame is not None else Matrix.Identity(4)
        self.pivots = {}

    def part(self, name, pivot=(0, 0, 0), frame=None):
        """A Part whose numbers are in the rig's frame, with its origin on `pivot`."""
        f = self.frame if frame is None else frame
        p = Part(name, origin=tuple(f @ Vector(pivot)))
        p.frame = f.copy()
        return p

    def build(self, p, parent=None):
        ob = p.build(self.fig[parent] if parent else self.root, self.pivots.get(parent, Vector((0, 0, 0))))
        ob.rotation_mode = "XYZ"
        self.fig[p.name], self.pivots[p.name] = ob, p.origin.copy()
        return ob

    def held(self, name, parent, at, rot, draw, frame=None, **kw):
        """A prop as its own object: drawn about its own origin, put at `at` with rotation `rot` (degrees, or an
        Euler), child of the named part (None: the root)."""
        p = Part(name)
        draw(p, **kw)
        ob = p.build(self.fig[parent] if parent else self.root)
        w = (self.frame if frame is None else frame) @ Vector(at)
        ob.location = (w - self.pivots.get(parent, Vector((0, 0, 0)))) * Part.scale
        ob.rotation_mode = "XYZ"
        ob.rotation_euler = rot if isinstance(rot, Euler) else Euler([math.radians(a) for a in rot])
        self.fig[name] = ob
        return ob

    def hand(self, key, h):
        self.fig[key] = (self.frame @ Vector(h)) * Part.scale


def _child(parent, name, draw, at=(0, 0, 0), **kw):
    """A moving piece of a prop (a lid, a handle): `at` is in the prop's own model units."""
    p = Part(name)
    draw(p, **kw)
    ob = p.build(parent)
    ob.location = Vector(at) * Part.scale
    ob.rotation_mode = "XYZ"
    return ob


def _arm(rig, name, mat, pts, finger=None, **kw):
    """fa.arm as a part that pivots at the shoulder; returns where the fist is. finger: a vector to point along."""
    p = rig.part(name, pts[0])
    h = Vector(fa.arm(p, mat, pts, **kw))
    if finger is not None:
        p.rod(kw.get("skin", "skin"), h, h + Vector(finger), 0.042, 0.034, segs=5)
    rig.build(p, "body")
    rig.hand("hand_l" if name == "arm_l" else "hand_r", h)
    return h


def _reach(shoulder, elbow, target):
    """Arm points that put the fist (fa.arm adds 0.05 beyond the last point) on `target`."""
    e, t = Vector(elbow), Vector(target)
    return [tuple(shoulder), tuple(e), tuple(t - (t - e).normalized() * 0.05)]


def _lerp(a, b, t):
    return Vector(a) + (Vector(b) - Vector(a)) * t


def _brows(rig, c, r, mat, angle, dx=0.135, dz=0.16, size=(0.14, 0.04, 0.035), out=0.012):
    obs = []
    for sx, name in ((1, "brow_l"), (-1, "brow_r")):
        at = tp.front(c, r, sx * dx, dz, out)
        p = rig.part(name, at)
        p.box(mat, at, size)
        obs.append(rig.build(p, "head"))
    rig.fig["brows"] = tuple(obs)
    set_brows(rig.fig, angle)


def _mouths(rig, c, r, dz, w, default, teeth=False):
    """All four mouths as parts of the head; only `default` is visible."""
    at = tp.front(c, r, 0, dz)
    rig.fig["mouths"] = {}
    for kind in ("smile", "flat", "frown", "open"):
        p = rig.part("mouth_" + kind, at)
        if kind == "smile":
            tp.smile(p, "mouth", c, r, dz + w * 0.35, w=w, teeth=teeth)
        elif kind == "flat":
            p.box("mouth", at, (w * 1.4, 0.04, 0.035))
        elif kind == "frown":
            for sx in (-1, 1):
                p.box("mouth", tp.front(c, r, sx * w * 0.48, dz - 0.02), (w * 1.05, 0.04, 0.04), rot=(0, sx * 26, 0))
        else:
            p.rod("mouth", (at[0], at[1] + 0.03, at[2] - 0.02), (at[0], at[1] - 0.012, at[2] - 0.02), w * 0.62, segs=8)
        rig.fig["mouths"][kind] = rig.build(p, "head")
    set_mouth(rig.fig, default)


def set_brows(fig, angle):
    """Tilt both brows: negative = down towards the nose (cross), positive = up (kind, worried)."""
    for sx, ob in zip((1, -1), fig.get("brows", ())):
        ob.rotation_euler = (0.0, math.radians(sx * angle), 0.0)


def set_mouth(fig, kind):
    """Show one of the mouths ("smile", "flat", "frown", "open"). To animate, key hide_render on fig.mouths[...]."""
    for k, ob in fig["mouths"].items():
        ob.hide_render = ob.hide_viewport = k != kind
    fig["mouth"] = fig["mouths"][kind]


def set_mood(fig, mood):
    """One of MOODS: happy, grumpy, cross, neutral, kind, cheerful, sad, ask."""
    angle, mouth = MOODS[mood]
    set_brows(fig, angle)
    set_mouth(fig, mouth)


def _check(value, allowed, what):
    if value not in allowed:
        raise ValueError(f"{what} must be one of {allowed}, not {value!r}")


def _finish(rig, tilt=0.0, nod=0.0, turn=0.0):
    rig.fig["body"].rotation_euler = (math.radians(tilt), 0.0, 0.0)
    rig.fig["head"].rotation_euler = (math.radians(nod), 0.0, math.radians(turn))
    return rig.fig


def _legs_sit(p, style, mat, seat, skin="skin", shoe="brown", sock=None, knee_y=-0.42, shoe_size=(0.13, 0.25, 0.06)):
    """Legs of a sitting figure: thighs along the seat, shins straight down in front of it."""
    for sx in (-1, 1):
        hip, knee = (sx * 0.15, 0.02, seat + 0.13), (sx * 0.17, knee_y, seat + 0.13)
        p.rod(mat, hip, knee, 0.17, 0.13, segs=8)
        p.ball(mat, knee, r=0.132, sub=1)
        if style == "shorts":
            p.rod(skin, knee, (sx * 0.17, knee_y - 0.02, 0.30), 0.10, 0.09, segs=6)
            p.rod(sock or skin, (sx * 0.17, knee_y - 0.02, 0.30), (sx * 0.17, knee_y - 0.02, 0.08), 0.105, segs=6)
        else:
            p.rod(mat, knee, (sx * 0.17, knee_y - 0.02, 0.08), 0.125, 0.115, segs=8)
        p.ball(shoe, (sx * 0.17, knee_y - 0.10, shoe_size[2]), scale=shoe_size, sub=2)


# --------------------------------------------------------------------------
# Props, drawn about their own origin (facing -Y like the figures)
# --------------------------------------------------------------------------

def _draw_orange(p):
    """Origin: where it rests on the ground."""
    p.ball("sc_orange", (0, 0, 0.075), r=0.075, sub=2)
    p.ball("leaf_green", (0, 0, 0.148), r=0.02, sub=1)


def _draw_megaphone(p):
    """Origin: the grip. The horn points along -Y."""
    p.rod("grey_dark", (0, 0.02, -0.13), (0, 0, 0.09), 0.042, segs=6)
    p.rod("sc_mega", (0, 0.14, 0.15), (0, -0.10, 0.15), 0.085, segs=10)
    p.rod("grey_dark", (0, 0.21, 0.15), (0, 0.14, 0.15), 0.05, 0.075, segs=8)
    p.rod("white", (0, -0.10, 0.15), (0, -0.50, 0.15), 0.085, 0.25, segs=12)
    p.rod("sc_mega", (0, -0.50, 0.15), (0, -0.55, 0.15), 0.255, 0.268, segs=12)
    for k, (mat, rad) in enumerate((("sprinkler_grey", 0.222), ("grey_dark", 0.15), ("black", 0.075))):
        p.rod(mat, (0, -0.54, 0.15), (0, -0.553 - 0.003 * k, 0.15), rad, segs=12)   # looking into the horn


def _draw_thermos(p):
    """Origin: the middle of the flask, where the hand closes on it."""
    p.rod("sc_thermos", (0, 0, -0.17), (0, 0, 0.12), 0.078, segs=10)
    p.rod("steel", (0, 0, -0.195), (0, 0, -0.17), 0.07, 0.078, segs=10)
    p.rod("steel", (0, 0, 0.12), (0, 0, 0.16), 0.078, 0.06, segs=10)
    p.rod("cream", (0, 0, 0.16), (0, 0, 0.29), 0.07, 0.062, segs=10)
    p.tube("black", [(0.07, 0, 0.08), (0.135, 0, 0.04), (0.135, 0, -0.06), (0.07, 0, -0.10)], 0.018, segs=4, smooth=2)


def _draw_broom(p, grip=0.0, length=1.5):
    """Origin: `grip` above the tips of the bristles, on the handle. The handle runs up +Z."""
    b = -grip
    p.rod("wood", (0, 0, b + 0.20), (0, 0, b + length), 0.03, segs=6)
    p.box("awning_red", (0, 0, b + 0.20), (0.42, 0.10, 0.07))
    la.front_prism(p, "broom_straw", [(-0.20, b + 0.17), (0.20, b + 0.17), (0.25, b), (-0.25, b)], 0.11)


def _draw_bag(p):
    """Origin: the arm the bag hangs from. The handles loop over it; a few oranges show at the top."""
    for d in (-0.055, 0.055):
        p.tube("awning_red", [(-0.11, d, -0.20), (-0.08, d, 0.02), (0, d, 0.115), (0.08, d, 0.02), (0.11, d, -0.20)],
               0.018, segs=4, smooth=2)
    p.box("sc_bag", (0, 0, -0.34), (0.36, 0.19, 0.28))
    p.box("awning_red", (0, 0, -0.36), (0.365, 0.195, 0.06))
    for x, y, z in ((-0.095, 0.0, -0.185), (0.09, 0.02, -0.175), (0.0, -0.03, -0.12)):
        p.ball("sc_orange", (x, y, z), r=0.088, sub=2)


CASH = (0.36, 0.24, 0.12)   # the cash box: width, depth, height


def _draw_cash_box(p, coins=1):
    """Origin: the middle of the bottom. Open tray; the lid is a part of its own."""
    w, d, h = CASH
    p.box("sc_cashbox", (0, 0, 0.01), (w, d, 0.02))
    for s in (-1, 1):
        p.box("sc_cashbox", (0, s * (d / 2 - 0.01), h / 2), (w, 0.02, h))
        p.box("sc_cashbox", (s * (w / 2 - 0.01), 0, h / 2), (0.02, d, h))
    p.box("black", (0, 0, 0.028), (w - 0.04, d - 0.04, 0.02))
    p.box("gold", (0, -d / 2 - 0.008, h * 0.62), (0.05, 0.016, 0.04))
    for k in range(coins):
        a, rad = 2.4 * k, 0.0 if k == 0 else min(0.03 + 0.012 * k, 0.11)
        x, y = 0.04 + rad * math.cos(a), -0.02 + 0.6 * rad * math.sin(a)
        p.rod("gold", (x, y, 0.038 + 0.004 * (k % 3)), (x, y, 0.052 + 0.004 * (k % 3)), 0.042, segs=10)


def _draw_cash_lid(p):
    """Origin: the hinge along the back of the box. Shut, it lies towards -Y; open is rotation_euler.x < 0."""
    w, d, _ = CASH
    p.box("sc_cashbox", (0, -d / 2, 0.012), (w + 0.012, d + 0.012, 0.024))
    p.tube("steel", [(-0.06, -d / 2, 0.024), (-0.06, -d / 2, 0.055), (0.06, -d / 2, 0.055), (0.06, -d / 2, 0.024)],
           0.011, segs=4, smooth=0)


def _draw_key_box(p):
    """Origin: the middle of the back, flat against the door frame. Dial and latch face -Y."""
    p.box("sc_keybox", (0, -0.04, 0), (0.17, 0.08, 0.24))
    p.box("grey_dark", (0, -0.084, -0.015), (0.13, 0.012, 0.17))
    p.rod("black", (0, -0.088, 0.02), (0, -0.116, 0.02), 0.046, segs=10)
    p.rod("steel", (0, -0.116, 0.02), (0, -0.126, 0.02), 0.018, segs=6)
    p.box("steel", (0, -0.094, -0.075), (0.075, 0.012, 0.022))
    p.tube("steel", [(-0.05, -0.04, 0.11), (-0.05, -0.04, 0.19), (0.05, -0.04, 0.19), (0.05, -0.04, 0.11)], 0.015,
           segs=5, smooth=2)


PHOTO = (0.30, 0.22)


def _draw_photo(p):
    """Origin: the middle of the card. The picture faces -Y."""
    w, h = PHOTO
    p.box("white", (0, 0, 0), (w, 0.012, h))
    p.box("sc_sepia", (0, -0.008, 0), (w - 0.05, 0.006, h - 0.05))


def _photo_face(ob, image=None):
    """Give the card's face its own material (an image file, or a sepia placeholder) and UVs across the face."""
    me = ob.data
    slot = next(i for i, m in enumerate(me.materials) if m.name.split(".")[0] == "sc_sepia")
    xs = [me.vertices[v].co for f in me.polygons if f.material_index == slot for v in f.vertices]
    x0, x1 = min(v.x for v in xs), max(v.x for v in xs)
    z0, z1 = min(v.z for v in xs), max(v.z for v in xs)
    uv = me.uv_layers.new(name="UVMap")
    for loop in me.loops:
        co = me.vertices[loop.vertex_index].co
        uv.data[loop.index].uv = ((co.x - x0) / (x1 - x0), (co.z - z0) / (z1 - z0))
    mat = bpy.data.materials.new("sc_photo")
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.55
    if image:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(os.path.abspath(image), check_existing=True)
        tex.extension = "EXTEND"
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    else:   # sepia: a pale sky over a darker square
        coord = nt.nodes.new("ShaderNodeTexCoord")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        nt.links.new(coord.outputs["UV"], sep.inputs[0])
        nt.links.new(sep.outputs["Y"], ramp.inputs[0])
        el = ramp.color_ramp.elements
        el[0].position, el[0].color = 0.30, bm.hex_rgba("#8A6A42")
        el[1].position, el[1].color = 0.48, bm.hex_rgba("#D9C29A")
        nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    me.materials[slot] = mat
    return mat


def set_photo_image(ob, image):
    """Put an image file on a photo that was made with the placeholder."""
    me = ob.data
    slot = next(i for i, m in enumerate(me.materials) if m.name.split(".")[0] == "sc_photo")
    nt = me.materials[slot].node_tree
    bsdf = next(n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(os.path.abspath(image), check_existing=True)
    tex.extension = "EXTEND"
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])


def _draw_bench(p, width=2.4):
    """Origin: the ground under the middle of the seat. Sitters face -Y; the seat top is at SEAT."""
    for y in (-0.20, 0.0, 0.20):
        p.box("sc_bench", (0, y, SEAT - 0.025), (width, 0.17, 0.05))
    for z in (SEAT + 0.28, SEAT + 0.50):
        p.box("sc_bench", (0, 0.36 + 0.14 * (z - SEAT), z), (width, 0.05, 0.16), rot=(8, 0, 0))
    for sx in (-1, 1):
        x = sx * (width / 2 - 0.20)
        p.box("sc_iron", (x, -0.22, (SEAT - 0.05) / 2), (0.07, 0.07, SEAT - 0.05))
        p.box("sc_iron", (x, 0.03, SEAT - 0.075), (0.07, 0.62, 0.05))
        p.rod("sc_iron", (x, 0.30, 0), (x, 0.445, SEAT + 0.60), 0.04, segs=5)
        p.box("sc_iron", (x, 0.02, SEAT + 0.24), (0.07, 0.60, 0.045))
        p.box("sc_iron", (x, -0.25, SEAT + 0.11), (0.06, 0.06, 0.25))


def _draw_key_ring(p, keys=4):
    """Origin: the top of the ring, where a hand holds it. The keys hang fanned out below."""
    R = 0.20
    p.tube("sc_iron", [(R * math.cos(a), 0, -R + R * math.sin(a)) for a in tp.circle(12)], 0.024, segs=5, smooth=1)
    for k in range(keys):
        d = (k - (keys - 1) / 2) * 26
        a = math.radians(d - 90)
        mat = ("sc_iron", "brass_dark")[k % 2]
        with fa.local(p, (R * math.cos(a), 0.03 * (k % 2) - 0.015, -R + R * math.sin(a)), rot=(0, -d, 0)):
            p.tube(mat, [(0.065 * math.cos(t), 0, -0.05 + 0.065 * math.sin(t)) for t in tp.circle(8)], 0.02, segs=4,
                   smooth=0)
            p.rod(mat, (0, 0, -0.11), (0, 0, -0.42), 0.02, segs=5)
            p.box(mat, (0.05, 0, -0.385), (0.08, 0.022, 0.07))
            p.box(mat, (0.04, 0, -0.30), (0.06, 0.022, 0.035))


PLUNGER_TOP = 0.325   # where the handle's shaft leaves the box


def _draw_plunger(p):
    """Origin: the ground under the box. A red toy detonator; the T-handle is a part of its own."""
    p.box("sc_plunger", (0, 0, 0.15), (0.44, 0.32, 0.30))
    p.box("sc_plunger_dark", (0, 0, 0.31), (0.47, 0.35, 0.03))
    p.box("sc_plunger_dark", (0, 0, 0.02), (0.47, 0.35, 0.04))
    p.rod("grey_dark", (0, 0, PLUNGER_TOP), (0, 0, PLUNGER_TOP + 0.05), 0.055, segs=8)
    for sx in (-1, 1):
        p.rod("brass", (sx * 0.15, 0.08, PLUNGER_TOP), (sx * 0.15, 0.08, PLUNGER_TOP + 0.055), 0.03, segs=6)
        p.box("sc_plunger_dark", (sx * 0.225, 0, 0.17), (0.02, 0.10, 0.03))


def _draw_plunger_handle(p):
    """Origin: the foot of the shaft. Up is the armed position; push it down by lowering location.z."""
    p.rod("steel", (0, 0, -0.24), (0, 0, 0.30), 0.024, segs=6)
    p.rod("black", (-0.21, 0, 0.30), (0.21, 0, 0.30), 0.042, segs=8)
    for sx in (-1, 1):
        p.ball("black", (sx * 0.21, 0, 0.30), r=0.05, sub=1)


def _draw_leaflets(p):
    """Origin: under the middle of the stack. Blank sheets, a few fanned out on top."""
    p.box("paper", (0, 0, 0.022), (0.24, 0.32, 0.044))
    p.box("sc_leaflet", (0.012, -0.01, 0.048), (0.24, 0.32, 0.007), rot=(0, 0, 9))
    p.box("paper", (-0.01, -0.012, 0.056), (0.24, 0.32, 0.007), rot=(0, 0, -7))
    p.box("sc_leaflet", (0.0, -0.02, 0.064), (0.24, 0.32, 0.007), rot=(0, 0, 3))


def _draw_crate(p, h=CRATE_H):
    """Origin: the ground under the middle. An upturned wooden crate: planks on top, slats round the sides."""
    p.box("sc_crate_in", (0, 0, (h - 0.05) / 2), (0.84, 0.64, h - 0.05))
    for k in range(4):
        p.box(("sc_crate", "sc_crate_b")[k % 2], (0, -0.27 + 0.18 * k, h - 0.02), (0.94, 0.175, 0.04))
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.box("sc_crate_b", (sx * 0.43, sy * 0.33, (h - 0.04) / 2), (0.07, 0.07, h - 0.04))
        for z in (0.10, 0.29):
            p.box("sc_crate", (0, sx * 0.345, z), (0.90, 0.03, 0.13))
            p.box("sc_crate", (sx * 0.445, 0, z), (0.03, 0.66, 0.13))


def _draw_case(p, dz=0.0):
    """The Girl's red wheelie suitcase (storyboard.girl). Origin: between the wheels (dz=-0.68: its middle)."""
    red, dark = "sb_case_red", "sb_case_red_dark"
    with fa.local(p, (0, 0, dz)):
        p.box(red, (0, 0, 0.68), (0.96, 0.52, 1.20))
        p.box(dark, (0, 0, 0.68), (0.975, 0.06, 1.215))
        for x in (-0.32, -0.16, 0.0, 0.16, 0.32):
            for sy in (-1, 1):
                p.box(dark, (x, sy * 0.262, 0.68), (0.055, 0.02, 0.98))
        for sx in (-1, 1):
            for sy in (-1, 1):
                p.rod("black", (sx * 0.30, sy * 0.19, 0.03), (sx * 0.42, sy * 0.19, 0.03), 0.09, segs=8)
            p.rod("steel", (sx * 0.19, 0.16, 1.26), (sx * 0.19, 0.16, 1.44), 0.028, segs=5)
        p.rod("black", (-0.25, 0.16, 1.44), (0.25, 0.16, 1.44), 0.045, segs=6)
        p.box("black", (0, -0.02, 1.30), (0.30, 0.07, 0.05))
        p.box("white", (0.33, 0.17, 1.33), (0.11, 0.02, 0.20), rot=(0, 18, 0))   # luggage tag, blank


def _draw_herring(p):
    sb.herring(p, Matrix.Identity(4))


def _draw_hardhat(p):
    """Origin: the centre of Greet's head. A white builder's helmet, tipped back a little so her brows show."""
    with fa.local(p, (0, 0, 0.05), rot=(-12, 0, 0)):
        p.ball("sc_hardhat", (0, 0, 0.215), scale=(0.385, 0.405, 0.275), sub=3)
        p.rod("sc_hardhat", (0, 0, 0.195), (0, 0, 0.225), 0.43, 0.41, segs=14)
        p.box("sc_hardhat", (0, -0.43, 0.205), (0.46, 0.20, 0.03))
        p.box("sc_hardhat", (0, 0, 0.46), (0.09, 0.50, 0.07))


# --------------------------------------------------------------------------
# Greet
# --------------------------------------------------------------------------

def _greet_body(p, outfit, sit, g):
    """Dress, apron, cardigan (storyboard.truus without the sash), in a frame where the ground is at z = g."""
    night, vest = outfit == "night", outfit in ("hivis", "hardhat")
    dress = "sc_nightgown" if night else "oma_dress"

    def rd(z):   # the dress's radius
        return 0.44 - 0.14 * (z - 0.42) / 0.72

    def rc(z):   # the cardigan's
        return rd(z) + 0.02

    if sit:
        for sx in (-1, 1):
            p.ball("sash_pink", (sx * 0.15, -0.62, g + 0.07), scale=(0.11, 0.20, 0.07), sub=1)
        p.rod(dress, (0, 0, 0.84), (0, 0, 1.14), rd(0.84), 0.30, segs=10, flat=0.8)
        p.rod(dress, (0, 0.06, 0.95), (0, -0.47, 0.95), 0.37, 0.35, segs=10, flat=0.30)        # lap
        p.rod(dress, (0, -0.47, 0.97), (0, -0.49, g + 0.05), 0.35, 0.37, segs=10, flat=0.32)   # skirt over the knees
        if not night:
            p.box("white", (0, -0.25, 1.068), (0.38, 0.46, 0.03))
            p.box("white", (0, -0.618, 0.83), (0.38, 0.03, 0.50))
    else:
        for sx in (-1, 1):
            p.ball("sash_pink", (sx * 0.15, -0.14, 0.45), scale=(0.11, 0.20, 0.07), sub=1)   # slippers
        p.rod(dress, (0, 0, 0.42), (0, 0, 1.14), 0.44, 0.30, segs=10, flat=0.8)
        if night:
            p.rod("oma_dress", (0, 0, 0.42), (0, 0, 0.475), 0.447, 0.437, segs=10, flat=0.8)
        else:
            p.box("white", (0, -0.327, 0.72), (0.38, 0.03, 0.52), rot=(-9, 0, 0))   # apron
    p.rod(dress, (0, 0, 1.14), (0, 0, 1.21), 0.30, 0.16, segs=10, flat=0.8)
    if night:   # a lilac bow at the collar
        for sx in (-1, 1):
            p.ball("oma_dress", (sx * 0.055, -0.205, 1.17), scale=(0.065, 0.03, 0.04), sub=1)
    else:
        z0 = 0.86 if sit else 0.80
        p.rod("sc_cardigan", (0, 0, z0), (0, 0, 1.145), rc(z0), 0.32, segs=10, flat=0.8)
        p.rod("sc_cardigan", (0, 0, 1.145), (0, 0, 1.215), 0.32, 0.17, segs=10, flat=0.8)
        p.box(dress, (0, -0.8 * rc(1.08) - 0.004, 1.08), (0.11, 0.03, 0.15), rot=(-9, 0, 0))   # worn open
        for z in (1.04, 1.11):
            p.ball("white", (0.085, -0.8 * rc(z) - 0.004, z), r=0.022, sub=1)
        p.rod("white", (0, 0, 0.97), (0, 0, 1.03), rc(0.97) + 0.012, rc(1.03) + 0.012, segs=10, flat=0.8)
        for sx in (-1, 1):   # the apron's bow, at the back
            p.ball("white", (sx * 0.10, 0.297, 1.0), scale=(0.11, 0.05, 0.075), sub=1)
            p.rod("white", (sx * 0.03, 0.305, 0.98), (sx * 0.09, 0.33, 0.88) if sit else (sx * 0.11, 0.345, 0.72), 0.045,
                  0.03, segs=5)
    if vest:
        r0 = rc(0.88) + 0.035

        def rv(z):
            return r0 + (0.345 - r0) * (z - 0.88) / 0.27

        p.rod("sc_hivis", (0, 0, 0.88), (0, 0, 1.15), r0, 0.345, segs=12, flat=0.8)
        p.rod("sc_hivis", (0, 0, 1.15), (0, 0, 1.222), 0.345, 0.19, segs=12, flat=0.8)
        for za, zb in ((0.91, 0.965), (1.035, 1.09)):
            p.rod("sc_reflect", (0, 0, za), (0, 0, zb), rv(za) + 0.007, rv(zb) + 0.007, segs=12, flat=0.8)
        for sx in (-1, 1):
            y = -0.8 * math.sqrt(rv(1.125) ** 2 - 0.15 ** 2)
            p.box("sc_reflect", (sx * 0.15, y - 0.004, 1.125), (0.055, 0.03, 0.09), rot=(-9, 0, 0))
            p.box("sc_reflect", (sx * 0.15, -y + 0.004, 1.125), (0.055, 0.03, 0.09), rot=(9, 0, 0))
        p.box("grey_dark", (0, -0.8 * rv(1.0) - 0.002, 1.0), (0.022, 0.02, 0.26), rot=(-9, 0, 0))
    p.rod("white", (0, 0, 1.17), (0, 0, 1.24), 0.21, 0.16, segs=8, flat=0.85)   # collar
    p.rod("skin", (0, 0, 1.20), (0, 0, 1.30), 0.11, segs=6)


def _greet_head(rig, outfit):
    c, r = (0, -0.02, 1.50), 0.34
    p = rig.part("head", (0, 0, 1.25))
    p.ball("skin", c, r=r, sub=3)
    p.ball("oma_hair", (0, 0.04, 1.58), scale=(0.365, 0.355, 0.30))
    if outfit == "night":   # curlers instead of the bun
        H, rad = Vector((0, 0.04, 1.58)), Vector((0.365, 0.355, 0.30))
        for d in ((0, -0.55, 0.84), (0.55, -0.35, 0.76), (-0.55, -0.35, 0.76), (0.80, 0.08, 0.60), (-0.80, 0.08, 0.60),
                  (0, 0.10, 1.0), (0.45, 0.50, 0.74), (-0.45, 0.50, 0.74)):
            n = Vector(d).normalized()
            x, y, z = H + Vector((n.x * rad.x, n.y * rad.y, n.z * rad.z)) * 1.07
            p.rod("sash_pink", (x - 0.085, y, z), (x + 0.085, y, z), 0.058, segs=6)
            p.rod("oma_hair", (x - 0.10, y, z), (x + 0.10, y, z), 0.036, segs=5)
    elif outfit == "hardhat":   # the bun, pushed down behind the helmet
        p.ball("oma_hair", (0, 0.38, 1.50), r=0.15, sub=1)
    else:
        p.ball("oma_hair", (0, 0.07, 1.90), r=0.15, sub=1)   # bun
    for sx in (-1, 1):
        ex, ey, ez = tp.front(c, r, sx * 0.13, 0.04)
        p.ball("black", (ex, ey, ez), r=0.045, sub=1)
        ring = [(ex + 0.09 * math.cos(a), ey - 0.02, ez + 0.09 * math.sin(a)) for a in tp.circle(8)]
        p.tube("gold", ring, 0.014, segs=4, smooth=1)   # spectacles
        p.ball("sunburn", tp.front(c, r, sx * 0.24, -0.08, -0.02), scale=(0.07, 0.04, 0.05), sub=1)
    p.box("gold", (0, c[1] - 0.335, 1.55), (0.09, 0.02, 0.02))
    p.ball("skin_shade", tp.front(c, r, 0, -0.03, 0.01), r=0.055, sub=1)
    rig.build(p, "body")
    _brows(rig, c, r, "sc_brow", -20, size=(0.15, 0.045, 0.04))
    _mouths(rig, c, r, -0.15, 0.10, "frown")
    if outfit == "hardhat":
        rig.held("hardhat", "head", c, (0, 0, 0), _draw_hardhat)


def greet(root=None, outfit="apron", pose="stand", mood="grumpy", photo_image=None):
    """Greet: the grandmother of storyboard.truus (white bun, round glasses, purple dress, white apron) in a
    cardigan. Never a hat, sash or pike; the only headgear is Friday's builder's helmet.

    outfit: "apron", "shopping" (a bag of oranges on her left arm), "night" (pale nightgown, curlers, thermos),
            "broom", "hivis" (yellow vest with grey bands, megaphone), "hardhat" (the vest and a white helmet).
    pose:   "stand", "arms_folded", "point" (right arm straight at the viewer), "offer" (a herring held out),
            "lean_out" (forward on a windowsill; fig.sill is the height her forearms rest at, above her feet),
            "sit" (on a seat SEAT high), "sweep", "hold_photo" (photo_image: a picture file for the card).
    mood:   one of MOODS; grumpy unless told otherwise.
    The outfit's own prop (thermos, broom, megaphone) is in her right hand, or the left when the right is busy;
    it is left out when both hands are (sweep, hold_photo)."""
    _check(outfit, GREET_OUTFITS, "outfit")
    _check(pose, GREET_POSES, "pose")
    sit = pose == "sit"
    g = 0.44 if sit else 0.38   # truus's numbers stand on oma's balcony slab
    rig = _Rig(root, "greet", Matrix.Translation((0, 0, -g)))
    fig = rig.fig
    fig.update(outfit=outfit, pose=pose)
    body = rig.part("body", (0, 0, g))
    _greet_body(body, outfit, sit, g)
    rig.build(body)
    _greet_head(rig, outfit)

    def S(sx):
        return (sx * 0.26, 0, 1.12)

    def down(sx):
        return [S(sx), (sx * 0.49, -0.02, 0.97), (sx * 0.48, -0.08, 0.80)]

    def carry(sx):   # forearm up, a fist to hold something in (truus's pike arm)
        return [S(sx), (sx * 0.50, -0.10, 1.00), (sx * 0.56, -0.28, 1.16)]

    def hip(sx):
        return [S(sx), (sx * 0.60, 0.08, 1.00), (sx * 0.42, -0.04, 0.86)]

    prop = {"night": "thermos", "broom": "broom", "hivis": "megaphone"}.get(outfit)
    side, tilt, nod, finger, bag_t = -1, 0.0, 0.0, None, 0.2
    if pose == "stand":
        R, L = (carry(-1) if prop else down(-1)), down(1)
    elif pose == "arms_folded":
        L = [S(1), (0.50, -0.18, 0.98), (0.10, -0.40, 1.03)]
        R = carry(-1) if prop else [S(-1), (-0.50, -0.20, 0.95), (-0.12, -0.42, 0.92)]
    elif pose == "point":
        R, finger = [S(-1), (-0.33, -0.36, 1.15), (-0.31, -0.74, 1.19)], (0, -0.14, 0.01)
        L, side = (carry(1) if prop else hip(1)), 1
    elif pose == "offer":
        R = [S(-1), (-0.47, -0.30, 1.13), (-0.43, -0.64, 1.25)]
        L, side = (carry(1) if prop else hip(1)), 1
    elif pose == "lean_out":
        tilt = 16.0
        L = [S(1), (0.50, -0.24, 0.98), (0.16, -0.50, 0.96)]
        R = [S(-1), (-0.52, -0.22, 1.00), (-0.42, -0.50, 1.06)] if prop else [S(-1), (-0.50, -0.26, 0.97),
                                                                               (-0.20, -0.54, 0.99)]
    elif pose == "sit":
        L = [S(1), (0.47, -0.20, 1.02), (0.17, -0.40, 1.14)]
        R = [S(-1), (-0.50, -0.16, 1.02), (-0.40, -0.42, 1.17)] if prop else [S(-1), (-0.47, -0.20, 1.02),
                                                                               (-0.17, -0.40, 1.14)]
    elif pose == "sweep":
        prop, nod = "sweep", 10.0
        top, tips = Vector((-0.46, -0.26, 1.34)), Vector((0.40, -0.82, g + 0.005))
        u = (tips - top).normalized()
        R = _reach(S(-1), (-0.52, -0.12, 0.98), top + u * 0.22)
        L = _reach(S(1), (0.44, -0.30, 0.90), top + u * 0.62)
    else:   # hold_photo
        prop, nod = "photo", 14.0
        R = _reach(S(-1), (-0.48, -0.20, 0.94), (-0.16, -0.50, 1.02))
        L = _reach(S(1), (0.48, -0.20, 0.94), (0.16, -0.50, 1.02))
    if outfit == "shopping" and pose in ("stand", "point", "offer"):
        L, bag_t = [S(1), (0.50, -0.08, 0.96), (0.45, -0.36, 1.02)], 0.55   # the bag in the crook of her arm

    sleeve = "sc_nightgown" if outfit == "night" else "sc_cardigan"
    kw = dict(r=0.09, hand=0.10)
    hl = _arm(rig, "arm_l", sleeve, L, **kw)
    hr = _arm(rig, "arm_r", sleeve, R, finger=finger, **kw)
    h, arm = (hl, "arm_l") if side > 0 else (hr, "arm_r")

    if outfit == "shopping":
        at = _lerp(L[1], L[2], bag_t) + Vector((0.04 if bag_t < 0.5 else 0.0, 0, 0))
        rig.held("bag", "arm_l", at, (0, 0, 0), _draw_bag)
    if prop == "thermos":
        rig.held("thermos", arm, h + Vector((0, 0, 0.02)), (-tilt, 0, 0), _draw_thermos)
    elif prop == "megaphone":
        rig.held("megaphone", arm, h, (-tilt, 0, side * 32), _draw_megaphone)
    elif prop == "broom":   # upright, bristles on the ground
        lean = (3 - tilt, side * 6, 0)
        grip = (h.z - g) / (math.cos(math.radians(lean[0])) * math.cos(math.radians(6))) - 0.005
        rig.held("broom", arm, h, lean, _draw_broom, grip=grip)
    elif prop == "sweep":
        z = (hr - tips).normalized()
        x = Vector((0, 0, 1)).cross(z).normalized()
        rot = Matrix((x, z.cross(x), z)).transposed().to_euler("XYZ")
        rig.held("broom", "arm_r", hr, rot, _draw_broom, grip=(hr - tips).length)
    elif prop == "photo":
        ob = rig.held("photo", "arm_r", (0, -0.52, 1.05), (-35, 0, 180), _draw_photo)
        _photo_face(ob, photo_image)
    if pose == "offer":
        rig.held("herring", "arm_r", hr + Vector((0, -0.01, 0.02)), (0, 0, 0), _draw_herring)
    fig["sill"] = (0.93 - g) * Part.scale   # lean_out: the height her forearms rest at, above her feet
    set_mood(fig, mood)
    return _finish(rig, tilt, nod)


# --------------------------------------------------------------------------
# Henk
# --------------------------------------------------------------------------

def henk(root=None, pose="stand", mood="cheerful", coins=1):
    """Henk, the herring seller (storyboard.henk): flat cap, white moustache, blue-striped apron.
    pose: "stand", "wave" (right arm up), "count" (looking down into the open cash box he holds; `coins` in it),
    "sit" (on a seat SEAT high, hands on his knees)."""
    _check(pose, HENK_POSES, "pose")
    sit = pose == "sit"
    rig = _Rig(root, "henk", Matrix.Translation((0, 0, SEAT + 0.04 - 0.74 if sit else 0.0)))
    fig = rig.fig
    fig["pose"] = pose
    legs = rig.part("legs", frame=Matrix.Identity(4))
    if sit:
        _legs_sit(legs, "long", "trouser_navy", SEAT, shoe="brown")
    else:
        fa.legs(legs, "long", "trouser_navy", shoe="brown")
    rig.build(legs)

    body = rig.part("body", (0, 0, 0.78))
    fa.torso(body, "white")
    for k in range(5):   # the apron: bib and skirt, in the cart's blue and white
        mat, x = ("delft_blue", "white")[k % 2], -0.20 + 0.10 * k
        body.box(mat, (x, -0.305, 1.00), (0.10, 0.03, 0.50), rot=(-9, 0, 0))
        if sit:   # the skirt lies over his knees
            body.box(mat, (x * 1.3, -0.27, 1.0), (0.13, 0.54, 0.03), rot=(5, 0, 0))
            body.box(mat, (x * 1.3, -0.572, 0.83), (0.13, 0.03, 0.32))
        else:
            body.box(mat, (x * 1.3, -0.365, 0.58), (0.13, 0.03, 0.46), rot=(-3, 0, 0))
    body.rod("delft_blue", (0, 0, 0.77), (0, 0, 0.84), 0.425, 0.41, segs=10, flat=0.8)
    for sx in (-1, 1):
        body.tube("delft_blue", [(sx * 0.19, -0.265, 1.22), (sx * 0.17, -0.12, 1.33), (sx * 0.13, 0.10, 1.31)], 0.035,
                  segs=5, smooth=2)
    rig.build(body)

    hd = rig.part("head", (0, 0, 1.28))
    c, r = (0, -0.02, 1.60), 0.36
    fa.head(hd, c, r, "light")
    for sx in (-1, 1):
        x, y, z = tp.front(c, r, sx * 0.105, -0.10, 0.02)
        hd.ball("white", (x, y, z), scale=(0.135, 0.06, 0.065), rot=(0, sx * 16, 0), sub=2)   # moustache
        hd.ball("oma_hair", (sx * 0.30, 0.10, 1.53), scale=(0.11, 0.20, 0.17), sub=1)
    hd.ball("oma_hair", (0, 0.25, 1.50), scale=(0.27, 0.14, 0.17), sub=1)
    fa.cap(hd, c, "sb_tweed", r)
    rig.build(hd, "body")
    _brows(rig, c, r, "white", 14, dx=0.14, dz=0.15, size=(0.15, 0.045, 0.04))
    _mouths(rig, c, r, -0.235, 0.13, "smile")

    S = fa.POSES["down"][0]
    nod = 0.0
    L, R = fa.POSES["down"], fa.side(-1, fa.POSES["down"])
    if pose == "wave":
        R = fa.side(-1, fa.POSES["high"])
    elif pose == "count":
        nod = 18.0
        L = _reach(S, (0.52, -0.20, 0.96), (0.20, -0.56, 0.88))
        R = _reach((-S[0], 0, S[2]), (-0.52, -0.22, 1.00), (-0.20, -0.60, 1.03))
    elif pose == "sit":
        L = [S, (0.50, -0.16, 1.02), (0.21, -0.36, 1.04)]
        R = fa.side(-1, L)
    _arm(rig, "arm_l", "white", L, bare=0.55)
    _arm(rig, "arm_r", "white", R, bare=0.55)
    if pose == "count":
        box = rig.held("cash_box", "arm_l", (0.03, -0.60, 0.92), (0, 0, 0), _draw_cash_box, coins=coins)
        lid = _child(box, "lid", _draw_cash_lid, (0, CASH[1] / 2, CASH[2]))
        lid.rotation_euler.x = math.radians(-105)
        fig["lid"] = lid
    set_mood(fig, mood)
    return _finish(rig, 0.0, nod)


# --------------------------------------------------------------------------
# Koos
# --------------------------------------------------------------------------

def koos(root=None, prop=None, pose="stand", mood="grumpy"):
    """Koos: the man of tourist_locals_c.houseboat_grump, standing free. Bald, white hair over the ears, bushy
    brows, red dressing gown with a cream cord, fluffy slippers.
    prop: None, "keys" (a big iron ring of large keys), "plunger" (a red toy detonator box with a T-handle).
    pose: "stand", "hold_up" (the prop held high; without one, a finger raised), "kneel" (with the plunger: the
    box on the ground in front of him, both hands on the handle)."""
    _check(prop, KOOS_PROPS, "prop")
    _check(pose, KOOS_POSES, "pose")
    kneel = pose == "kneel"
    drop = 0.40 if kneel else 0.0
    rig = _Rig(root, "koos", Matrix.Translation((0, 0, -drop)))
    fig = rig.fig
    fig.update(prop=prop, pose=pose)
    body = rig.part("body", (0, 0, drop))
    if kneel:   # sitting back on his heels, the gown pooled round him
        body.rod("robe_red", (0, 0, drop + 0.01), (0, 0, 1.24), 0.50, 0.31, segs=10, flat=0.8)
        for sx in (-1, 1):
            body.ball("robe_red", (sx * 0.17, -0.27, drop + 0.17), scale=(0.19, 0.30, 0.17), sub=2)
            body.ball("hibiscus", (sx * 0.17, 0.42, drop + 0.08), scale=(0.15, 0.24, 0.09))
    else:
        for sx in (-1, 1):
            body.ball("hibiscus", (sx * 0.17, -0.08, 0.07), scale=(0.15, 0.26, 0.09))   # fluffy slippers
            body.rod("skin", (sx * 0.16, 0, 0.08), (sx * 0.16, 0, 0.42), 0.085, segs=6)
        body.rod("robe_red", (0, 0, 0.34), (0, 0, 1.24), 0.45, 0.31, segs=10, flat=0.8)   # dressing gown
    body.rod("robe_red", (0, 0, 1.24), (0, 0, 1.31), 0.31, 0.16, segs=10, flat=0.8)
    body.rod("cream", (0, 0, 0.78), (0, 0, 0.87), 0.392, 0.378, segs=10, flat=0.8)   # cord
    body.tube("cream", [(0.10, -0.31, 0.83), (0.14, -0.35, 0.70), (0.11, -0.36, 0.56)], [0.035, 0.03, 0.045], segs=5,
              smooth=2)
    body.prism("cream", [(-0.15, 0), (0.15, 0), (0, -0.36)], 0.05, loc=(0, -0.252, 1.27), rot=(90, 0, 0))
    rig.build(body)

    hd = rig.part("head", (0, 0, 1.26))
    c, r = (0, -0.02, 1.56), 0.36
    lc.face(hd, c, r)
    for sx in (-1, 1):   # bald on top, tufts over the ears
        hd.ball("hair_grey", (sx * 0.31, 0.10, 1.60), scale=(0.13, 0.24, 0.17))
    hd.ball("hair_grey", (0, 0.27, 1.56), scale=(0.28, 0.14, 0.17))
    rig.build(hd, "body")
    _brows(rig, c, r, "grey_dark", -26, dz=0.15, size=(0.19, 0.06, 0.065), out=0.02)
    _mouths(rig, c, r, -0.15, 0.11, "frown")

    S = (0.30, 0, 1.18)
    Sr = (-0.30, 0, 1.18)
    L, R, finger, nod = fa.POSES["down"], fa.side(-1, fa.POSES["down"]), None, 0.0
    box_at = None
    if prop == "keys":
        L = fa.POSES["hip"]
        if pose == "hold_up":
            R = [Sr, (-0.62, -0.10, 1.34), (-0.74, -0.24, 1.72)]
        elif kneel:
            R = [Sr, (-0.54, -0.20, 1.10), (-0.50, -0.46, 1.36)]
            L = [S, (0.50, -0.20, 0.96), (0.22, -0.36, 0.84)]
        else:
            R = [Sr, (-0.54, -0.16, 1.04), (-0.52, -0.40, 1.30)]
    elif prop == "plunger":
        if kneel:   # the box on the ground, his hands on the T
            box_at, nod = Vector((0, -0.80, drop)), 12.0
            top = box_at + Vector((0, 0, PLUNGER_TOP + 0.30))
            L = _reach(S, (0.48, -0.36, 1.02), top + Vector((0.16, 0.02, 0.03)))
            R = _reach(Sr, (-0.48, -0.36, 1.02), top + Vector((-0.16, 0.02, 0.03)))
        elif pose == "hold_up":   # on his right palm, the left hand steadying it
            R = [Sr, (-0.62, -0.16, 1.00), (-0.70, -0.40, 1.08)]
            box_at = Vector((-0.72, -0.47, 1.21))
            L = _reach(S, (0.40, -0.40, 0.98), box_at + Vector((0.26, -0.04, 0.05)))
        else:   # carried in front of him in both hands
            box_at = Vector((0, -0.62, 0.62))
            L = _reach(S, (0.54, -0.20, 0.98), box_at + Vector((0.27, 0.03, 0.17)))
            R = _reach(Sr, (-0.54, -0.20, 0.98), box_at + Vector((-0.27, 0.03, 0.17)))
    elif pose == "hold_up":   # an idea
        R, finger, L = fa.side(-1, fa.POSES["high"]), (0, -0.01, 0.15), fa.POSES["hip"]
    elif kneel:
        L = [S, (0.50, -0.20, 0.96), (0.22, -0.36, 0.84)]
        R = fa.side(-1, L)
    kw = dict(r=0.10, bare=0)
    _arm(rig, "arm_l", "robe_red", L, **kw)
    hr = _arm(rig, "arm_r", "robe_red", R, finger=finger, **kw)
    if prop == "keys":
        rig.held("key_ring", "arm_r", hr + Vector((0, -0.02, -0.06)), (0, 0, 0), _draw_key_ring)
    elif prop == "plunger":
        box = rig.held("plunger", None if kneel else "arm_r", box_at, (0, 0, 0), _draw_plunger)
        fig["handle"] = _child(box, "handle", _draw_plunger_handle, (0, 0, PLUNGER_TOP))
    set_mood(fig, mood)
    return _finish(rig, 0.0, nod)


# --------------------------------------------------------------------------
# The Girl
# --------------------------------------------------------------------------

def girl(root=None, pose="walk", mood="happy"):
    """The Girl with the red suitcase (storyboard.girl): yellow raincoat, red boots, pigtails.
    pose: "walk" (mid-stride, hauling the case), "ask" (one finger raised, looking up), "sit_on_case" (the case
    flat on the ground under her), "reach" (her left hand out, as in the herring picture), "wave"."""
    _check(pose, GIRL_POSES, "pose")
    sit = pose == "sit_on_case"
    tone = "light"
    skin = fa.TONES[tone][0]
    coat, red = "sb_raincoat", "sb_case_red"
    rig = _Rig(root, "girl", Matrix.Translation((0, 0, CASE_SEAT + 0.04 - 0.74 if sit else 0.0)))
    fig = rig.fig
    fig["pose"] = pose
    legs = rig.part("legs", frame=Matrix.Identity(4))
    if sit:
        _legs_sit(legs, "shorts", coat, CASE_SEAT, skin=skin, shoe=red, sock=red, knee_y=-0.44)
    elif pose == "walk":
        fa.leg(legs, (0.17, -0.20), (0.15, 0), "shorts", coat, skin=skin, shoe=red, sock=red)
        fa.leg(legs, (-0.17, 0.20), (-0.15, 0), "shorts", coat, skin=skin, shoe=red, sock=red)
    else:
        fa.legs(legs, "shorts", coat, skin=skin, shoe=red, sock=red)
    rig.build(legs)

    body = rig.part("body", (0, 0, 0.74))
    z0 = 0.74 if sit else 0.60
    body.rod(coat, (0, 0, z0), (0, 0, 1.24), 0.47 - 0.16 * (z0 - 0.60) / 0.64, 0.31, segs=10, flat=0.8)   # raincoat
    body.rod(coat, (0, 0, 1.24), (0, 0, 1.31), 0.31, 0.16, segs=10, flat=0.8)
    body.ball(coat, (0, 0.21, 1.30), scale=(0.28, 0.17, 0.21), sub=2)   # hood, down her back
    for z in (0.80, 0.98, 1.16):
        body.ball("white", (0, -0.8 * (0.47 - 0.16 * (z - 0.60) / 0.64) - 0.012, z), r=0.035, sub=1)
    rig.build(body)

    hd = rig.part("head", (0, 0, 1.28))
    c, r = (0, -0.02, 1.61), 0.36
    fa.head(hd, c, r, tone)
    fa.hair_cap(hd, c, "hair_brown", 0.35)
    for sx in (-1, 1):   # pigtails, red ribbons
        hd.ball("hair_brown", (sx * 0.41, 0.08, 1.50), scale=(0.12, 0.12, 0.18), sub=1)
        hd.ball(red, (sx * 0.36, 0.07, 1.64), r=0.06, sub=1)
    rig.build(hd, "body")
    _brows(rig, c, r, "hair_brown", 8, dz=0.125, size=(0.10, 0.035, 0.028), out=0.008)
    _mouths(rig, c, r, -0.175, 0.12, "smile")

    S = (0.30, 0, 1.18)
    haul = [(-0.30, 0, 1.18), (-0.56, 0.14, 1.14), (-0.66, 0.33, 1.26)]
    L, R, finger, nod = [S, (0.50, -0.14, 1.00), (0.44, -0.30, 0.90)], haul, None, 0.0
    if pose == "ask":
        L, finger, nod, mood = [S, (0.56, -0.16, 1.18), (0.50, -0.30, 1.50)], (0, -0.01, 0.15), -10.0, "ask"
    elif pose == "reach":
        L = [S, (0.50, -0.28, 1.14), (0.45, -0.60, 1.22)]
    elif pose == "wave":
        L = fa.POSES["high"]
    elif sit:
        L = [S, (0.50, -0.16, 1.02), (0.21, -0.38, 1.04)]
        R = fa.side(-1, L)
    _arm(rig, "arm_l", coat, L, finger=finger, skin=skin)
    _arm(rig, "arm_r", coat, R, skin=skin)
    I = Matrix.Identity(4)
    if sit:
        rig.held("case", None, (0, 0.14, 0.28), (-90, 0, 90), _draw_case, frame=I, dz=-0.68)
    else:   # tipped onto its wheels, the grip in her hauling hand
        rig.held("case", None, (-0.66, 1.33, 0.211), (48, 0, 0), _draw_case, frame=I)
    set_mood(fig, mood)
    return _finish(rig, 0.0, nod)


# --------------------------------------------------------------------------
# The Preacher
# --------------------------------------------------------------------------

def preacher(root=None, pose="preach", mood=None, crate=True):
    """The Preacher: a kind, round, cheerful man on an upturned wooden crate. Long dark coat, striped scarf, flat
    shoes, a megaphone in his right hand, a stack of blank leaflets in his left. No symbols, no lettering.
    pose: "preach" (megaphone raised, leaflets held out) or "lowered" (megaphone down, shoulders dropped).
    crate=False leaves the crate out and stands him on the ground."""
    _check(pose, PREACHER_POSES, "pose")
    low = pose == "lowered"
    tone = "brown"
    skin = fa.TONES[tone][0]
    rig = _Rig(root, "preacher", Matrix.Translation((0, 0, CRATE_H if crate else 0.0)))
    fig = rig.fig
    fig["pose"] = pose
    if crate:
        rig.held("crate", None, (0, 0, 0), (0, 0, 0), _draw_crate, frame=Matrix.Identity(4))
    legs = rig.part("legs")
    fa.legs(legs, "long", "sc_trouser", shoe="sc_shoe", shoe_size=(0.14, 0.27, 0.05))
    rig.build(legs)

    def front(z):   # how far forward the coat reaches at height z: the cone, or his belly
        cone = 0.88 * (0.54 - 0.18 * (z - 0.36) / 0.88)
        t = (z - 0.84) / 0.42
        return max(cone, 0.06 + 0.53 * math.sqrt(max(1 - t * t, 0.0)))

    body = rig.part("body", (0, 0, 0.74))
    body.rod("sc_coat", (0, 0, 0.36), (0, 0, 1.24), 0.54, 0.36, segs=12, flat=0.88)
    body.rod("sc_coat", (0, 0, 1.24), (0, 0, 1.31), 0.36, 0.18, segs=12, flat=0.88)
    body.ball("sc_coat", (0, -0.06, 0.84), scale=(0.57, 0.53, 0.42), sub=2)   # round
    body.rod("sc_coat_dark", (0, 0, 0.36), (0, 0, 0.41), 0.545, 0.535, segs=12, flat=0.88)
    for z in (0.66, 0.84, 1.02):
        body.ball("brass", (-0.07, -front(z) - 0.008, z), r=0.036, sub=1)
    body.rod("sc_scarf_a", (0, 0, 1.19), (0, 0, 1.265), 0.275, 0.265, segs=10, flat=0.9)   # scarf: twice round
    body.rod("sc_scarf_b", (0, 0, 1.255), (0, 0, 1.33), 0.25, 0.225, segs=10, flat=0.9)
    for k in range(6):   # and one end down his front
        z = 1.16 - 0.095 * k
        body.box(("sc_scarf_b", "sc_scarf_a")[k % 2], (0.15, -front(z) - 0.01, z), (0.16, 0.035, 0.10),
                 rot=(-9 if z > 0.9 else 9, 0, 0))
    for x in (0.09, 0.15, 0.21):
        body.box("sc_scarf_a", (x, -front(0.63) - 0.01, 0.615), (0.03, 0.03, 0.07))
    rig.build(body)

    hd = rig.part("head", (0, 0, 1.28))
    c, r = (0, -0.02, 1.61), 0.37
    fa.head(hd, c, r, tone)
    fa.hair_cap(hd, c, "hair_black", 0.36)
    for sx in (-1, 1):   # a round head of curls
        for y, z, s in ((0.02, 1.86, 0.15), (0.20, 1.76, 0.15), (-0.12, 1.90, 0.12)):
            hd.ball("hair_black", (sx * 0.20, y, z), r=s, sub=1)
    hd.ball("hair_black", (0, 0.06, 1.95), r=0.15, sub=1)
    rig.build(hd, "body")
    _brows(rig, c, r, "hair_black", 14, dz=0.135, size=(0.14, 0.04, 0.035), out=0.01)
    _mouths(rig, c, r, -0.19, 0.15, "smile", teeth=True)

    sz = 1.13 if low else 1.18
    kw = dict(skin=skin, r=0.105, bare=0.22)
    if low:
        L = [(0.34, 0, sz), (0.60, -0.04, 0.94), (0.60, -0.12, 0.76)]
        R = fa.side(-1, L)
    else:
        L = [(0.34, 0, sz), (0.66, -0.16, 1.06), (0.74, -0.42, 1.14)]
        R = _reach((-0.34, 0, sz), (-0.68, -0.20, 1.08), (-0.40, -0.54, 1.30))
    hl = _arm(rig, "arm_l", "sc_coat", L, **kw)
    hr = _arm(rig, "arm_r", "sc_coat", R, **kw)
    if low:
        rig.held("megaphone", "arm_r", hr, (62, 0, -6), _draw_megaphone)
        rig.held("leaflets", "arm_l", hl + Vector((0.035, -0.02, -0.15)), (0, 78, 0), _draw_leaflets)
    else:
        rig.held("megaphone", "arm_r", hr, (-10, 0, -34), _draw_megaphone)
        rig.held("leaflets", "arm_l", hl + Vector((0.0, -0.05, 0.085)), (18, 0, -12), _draw_leaflets)
    set_mood(fig, mood or ("sad" if low else "cheerful"))
    return _finish(rig, 4.0 if low else 0.0, 16.0 if low else 0.0)


# --------------------------------------------------------------------------
# Props on their own (same units as the figures; `parent` is optional)
# --------------------------------------------------------------------------

def _solo(name, draw, parent=None, **kw):
    Part.scale = PART_SCALE
    p = Part(name)
    draw(p, **kw)
    ob = p.build(parent)
    ob.rotation_mode = "XYZ"
    return ob


def orange(parent=None):
    """An orange. Origin where it rests on the ground."""
    return _solo("orange", _draw_orange, parent)


def cash_box(open=True, coins=1, parent=None):
    """Henk's cash box. Origin under the middle. Its child "lid" hinges at the back: lid.rotation_euler.x = 0 is
    shut, about -1.8 (radians) is open."""
    box = _solo("cash_box", _draw_cash_box, parent, coins=coins)
    lid = _child(box, "lid", _draw_cash_lid, (0, CASH[1] / 2, CASH[2]))
    lid.rotation_euler.x = math.radians(-105) if open else 0.0
    return box


def key_box(parent=None):
    """A small grey lock box with a dial and a shackle. Origin: the middle of its back, to go flat on a door frame;
    it faces -Y."""
    return _solo("key_box", _draw_key_box, parent)


def photo(image=None, parent=None):
    """A small white-bordered card, upright, its picture facing -Y. image: a picture file for the face (UVs cover
    the face once); None gives a sepia placeholder (set_photo_image() swaps a picture in later)."""
    ob = _solo("photo", _draw_photo, parent)
    _photo_face(ob, image)
    return ob


def bench(width=2.4, parent=None):
    """A park bench for two: wooden slats, iron ends. Origin on the ground under the seat; sitters face -Y and
    their roots go on the same spot line (y = 0), about 0.5 * width apart."""
    return _solo("bench", _draw_bench, parent, width=width)


def megaphone(parent=None):
    """A megaphone. Origin at the grip, the horn along -Y."""
    return _solo("megaphone", _draw_megaphone, parent)


def thermos(parent=None):
    """A thermos flask, upright. Origin at its middle (it stands 0.195 * PART_SCALE below that)."""
    return _solo("thermos", _draw_thermos, parent)


def broom(parent=None):
    """A broom standing on its bristles. Origin at their tips, the handle up +Z."""
    return _solo("broom", _draw_broom, parent)


def key_ring(keys=4, parent=None):
    """Koos's iron ring of big keys, hanging. Origin at the top of the ring."""
    return _solo("key_ring", _draw_key_ring, parent, keys=keys)


def plunger(parent=None):
    """Koos's red plunger box. Origin on the ground; its child "handle" goes down 0.22 * PART_SCALE when pushed."""
    box = _solo("plunger", _draw_plunger, parent)
    _child(box, "handle", _draw_plunger_handle, (0, 0, PLUNGER_TOP))
    return box


def crate(parent=None):
    """The Preacher's upturned crate, CRATE_H high."""
    return _solo("crate", _draw_crate, parent)


def leaflets(parent=None):
    """A stack of blank leaflets."""
    return _solo("leaflets", _draw_leaflets, parent)


def suitcase(parent=None):
    """The Girl's red wheelie case, upright on its wheels."""
    return _solo("case", _draw_case, parent)


# --------------------------------------------------------------------------
# Contact sheet
# --------------------------------------------------------------------------

def _put(ob, x, y=0.0, z=0.0, yaw=0.0, scale=1.0):
    ob.location, ob.rotation_euler, ob.scale = (x, y, z * scale), (0, 0, math.radians(yaw)), (scale,) * 3
    return ob


def _bench_pair(x):
    _put(bench(), x)
    place(greet(None, "apron", "sit").root, x - 0.50, 0, 0, 1.0)
    place(henk(None, "sit").root, x + 0.52, 0, 0, 1.0)


def _props_row(x):
    """Every small prop on its own, left to right, at 1.6 times the figures' scale so they can be read."""
    k, x = 1.6, x - 4.9
    for i in range(3):
        _put(orange(), x - 0.2 + 0.25 * i, -0.15 * (i % 2), scale=k)
    _put(cash_box(open=True, coins=3), x + 1.0, yaw=20, scale=k)
    _put(cash_box(open=False), x + 1.9, yaw=-20, scale=k)
    _put(key_box(), x + 2.6, z=0.5, scale=k)
    _put(photo(), x + 3.3, z=0.45, scale=k)
    _put(megaphone(), x + 4.3, z=0.14, yaw=35, scale=k)
    _put(thermos(), x + 5.1, z=0.195 * PART_SCALE, scale=k)
    _put(broom(), x + 5.8, scale=k)
    _put(key_ring(), x + 6.7, z=0.62, scale=k)
    _put(plunger(), x + 7.7, yaw=20, scale=k)
    _put(leaflets(), x + 8.6, yaw=20, scale=k)
    _put(crate(), x + 9.8, yaw=20, scale=k)


def _stand(fn, *args, **kw):
    return lambda x: place(fn(None, *args, **kw).root, x, 0, 0, 1.0)


# (what to build at x, how wide a slot it takes)
SHEET_ROWS = [
    [(_stand(greet, o, "stand"), 1.75) for o in GREET_OUTFITS],
    [(_stand(greet, "apron", "arms_folded"), 1.75), (_stand(greet, "hivis", "point"), 1.75),
     (_stand(greet, "apron", "offer", mood="kind"), 1.75), (_stand(greet, "night", "lean_out"), 1.75),
     (_stand(greet, "broom", "sweep"), 1.75), (_stand(greet, "apron", "hold_photo"), 1.75)],
    [(_stand(greet, "shopping", "arms_folded"), 1.7), (_bench_pair, 2.7), (_stand(henk, "stand"), 1.8),
     (_stand(henk, "wave"), 2.0), (_stand(henk, "count"), 1.8)],
    [(_stand(koos, None, "stand"), 1.7), (_stand(koos, "keys", "stand"), 1.8), (_stand(koos, "keys", "hold_up"), 1.9),
     (_stand(koos, "plunger", "kneel"), 1.8), (_stand(koos, "plunger", "hold_up"), 1.9),
     (_stand(koos, None, "hold_up"), 1.7)],
    [(_stand(girl, "walk"), 1.9), (_stand(girl, "ask"), 1.9), (_stand(girl, "sit_on_case"), 1.9),
     (_stand(girl, "reach"), 1.9), (_stand(girl, "wave"), 1.9), (_stand(preacher, "preach"), 1.9),
     (_stand(preacher, "lowered"), 1.7)],
    [(_props_row, 11.2)],
]


def _sheet_scene(row, span):
    scene, cam = ca.reset_scene()
    Part.scale = PART_SCALE
    floor = Part("floor")
    floor.box("sc_ground", (0, 0, -0.05), (120, 60, 0.1))
    floor.box("sc_ground", (0, 9, 10), (120, 0.2, 20))
    floor.build(None)
    x = -sum(w for _, w in row) / 2
    for build, w in row:
        build(x + w / 2)
        x += w
    sb.sky(scene, zen=(0.36, 0.50, 0.82), hor=(0.86, 0.88, 0.92), strength=1.0)
    sb.sun(scene, (-0.45, -0.75, 0.85), (1.0, 0.96, 0.90), 3.2, 12.0)
    sb.set_look(scene, "Medium High Contrast", 0.45)
    az, el = math.radians(-16), math.radians(10)
    d = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
    cam.data.type, cam.data.ortho_scale = "ORTHO", span
    target = Vector((0, 0, 0.95))
    ca.aim(cam, target + d * 40, target)
    return scene


def render_sheet(out, samples=24, path=SHEET_PATH, rows=None):
    """Render the cast, row by row, and stack the rows into one JPG."""
    os.makedirs(out, exist_ok=True)
    pngs = []
    for k, row in enumerate(SHEET_ROWS):
        if rows and k not in rows:
            continue
        span = sum(w for _, w in row) + 0.5
        scene = _sheet_scene(row, span)
        for ob in scene.objects:
            if ob.parent is None and ob.type == "EMPTY":
                print(f"  {ob.name}: {bm.triangle_count(ob)} triangles", flush=True)
        ca.set_quality(scene, samples, (1600, 440), motion_blur=False)
        png = os.path.join(out, f"cast_row_{k}.png")
        dt = ca.render_frame(scene, png)
        print(f"row {k}: {dt:.0f} s", flush=True)
        pngs.append(png)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    args = []
    for png in pngs:
        args += ["-i", png]
    if len(pngs) > 1:
        args += ["-filter_complex", f"vstack=inputs={len(pngs)}"]
    ca.ffmpeg(*args, "-q:v", "3", path)
    print(f"cast sheet -> {path}", flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", help="scratch directory for the row renders (default: the system temp dir)")
    ap.add_argument("--samples", type=int, default=24, help="Cycles samples per row")
    ap.add_argument("--sheet", default=SHEET_PATH, help="where the JPG goes (default: poc/story/cast_sheet.jpg)")
    ap.add_argument("--rows", type=int, nargs="*", help="only these rows (0 to %d), for a quick look" % (len(SHEET_ROWS) - 1))
    args = ap.parse_args()
    render_sheet(args.out or os.path.join(tempfile.gettempdir(), "story_cast"), args.samples, args.sheet, args.rows)


if __name__ == "__main__":
    main()
