#!/usr/bin/env python3
"""What films 6 ("Quiet") and 7 ("The first herring") share. Not run on its own: see film_6.py and film_7.py.

Three things live here:

  the set      the station square of centraal_arrival.py with the causeway cut (storyboard.py), plus what the
               two films add: a flagpole with a loose rope, a bench, the clock at 09:14, a bike lane, a herring
               cart whose awning can go up, water that moves.
  the toys     Greet, Henk, the Girl and the heron built from the packs' own helpers, but in parts (body, head,
               arms) so that they can be posed frame by frame like stop-motion puppets. Arms are replacement
               parts: one small mesh per pose, rebuilt when the pose changes.
  the pipeline a film is a list of PLATES (a scene, rendered at chosen frames) and a timeline that says, for each
               of its frames, which plate frames to lay over each other and how to grade them. Locked-off shots
               render on twos or are held; nothing is rendered twice. One PNG per plate frame, in the scratch
               directory; frames that exist are skipped, so every command can be stopped and started again.

    <out>/animatic/<plate>/f_0000.png   half size, 8 samples, every fourth frame
    <out>/final/<plate>/f_0000.png      full size
    <out>/frames/f_0000.png             the graded film frames (final where there is one, else animatic)

The render commands need Blender as a module (bpy 5.3); `comp`, `sheet` and the photograph's sepia pass need
numpy and Pillow and no bpy. A command started under the one Python hands the other half to the other
(`python3`, or $FILM_BPY for the bpy one) by itself.
"""
import argparse
import json
import math
import os
import random
import subprocess
import sys
import time
from types import SimpleNamespace

sys.dont_write_bytecode = True

try:
    import bpy  # must come first: it registers bmesh/mathutils
    import bmesh
    from mathutils import Matrix, Vector
except ImportError:   # plain Python: only the 2D half of the pipeline works
    bpy = None

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
MEDIA_DIR = os.path.join(ROOT, "poc", "media")
STORY_DIR = os.path.join(ROOT, "poc", "story")
FPS = 24
SIZE = (960, 540)

if bpy is not None:
    sys.path.insert(0, HERE)
    import storyboard as sb  # noqa: E402  (brings centraal_arrival, build_models and the packs with it)
    ca, bm, tp, fa = sb.ca, sb.bm, sb.tp, sb.fa
    Part = bm.Part
    TOY, HERO, PART_SCALE = sb.TOY, sb.HERO, sb.PART_SCALE
    GAP = sb.GAP
    import story_cast as sc  # noqa: E402  (Greet, Henk, the Girl, the Preacher, the bench)
    import tourist_foot_b  # noqa: E402,F401  (registers the heron's colours)

    ca.MATERIALS.update({
        "fs_pole": ("#E4E2DA", 0.4, 0.0, 0.0),
        "fs_rope": ("#F3EBD2", 0.8, 0.0, 0.0),
        "fs_bench_wood": ("#9A734C", 0.7, 0.0, 0.0),
        "fs_bench_iron": ("#34383C", 0.5, 0.5, 0.0),
        "fs_coin": ("#E8B93A", 0.25, 1.0, 0.0),
        "fs_lane": ("#B4553F", 0.9, 0.0, 0.0),
        "fs_lane_line": ("#EEE9DC", 0.7, 0.0, 0.0),
        "fs_paper": ("#F2EEE2", 0.8, 0.0, 0.0),
        "fs_hand_dial": ("#F1D27A", 0.35, 0.8, 0.0),
    })
    bm.MATERIALS.update({
        "fs_hair_dark": ("#3A2A22", 0.5, 0.0, 0.0),
        "fs_case_brown": ("#8A5A32", 0.5, 0.0, 0.0),
        "fs_case_dark": ("#5E3B1E", 0.5, 0.0, 0.0),
        "fs_coat_60s": ("#D8C9A8", 0.7, 0.0, 0.0),
        "fs_card": ("#F4F0E6", 0.7, 0.0, 0.0),
    })


# --------------------------------------------------------------------------
# Small maths
# --------------------------------------------------------------------------

def smooth(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def ramp(t, t0, t1):
    """0 before t0, 1 after t1, eased in between."""
    return smooth((t - t0) / (t1 - t0)) if t1 > t0 else float(t >= t1)


def lerp(a, b, u):
    return a + (b - a) * u


def lerp_pts(a, b, u):
    return [tuple(lerp(p, q, u) for p, q in zip(pa, pb)) for pa, pb in zip(a, b)]


# --------------------------------------------------------------------------
# The set
# --------------------------------------------------------------------------

DUSK_SKY = dict(zen=(0.030, 0.05, 0.27), hor=(0.34, 0.22, 0.50), strength=0.7, to_sun=(-0.92, -0.34, 0.20),
                glow=(2.6, 0.85, 0.20), glow_from=-0.45, glow_pow=1.6, cloud=(0.16, 0.12, 0.27),
                cloud_lit=(2.4, 0.8, 0.45), cover=(0.50, 0.74, 0.92))   # storyboard.light_dusk


def station_set(trams=("west",), barrier=True, scaffold=True, footbridge=False, clock=14):
    """The square after the blast. Returns a namespace: scene, cam, col (station), plaza, people, and
    minute (the clock's minute hand, an object that turns about Y)."""
    scene, cam, col, plaza, people = sb.base_scene(trams)
    if barrier:
        sb.build_barrier(plaza)
    if scaffold:
        trim_scaffold(sb.build_scaffold(col))
    if footbridge:
        sb.build_footbridge(plaza)
    S = SimpleNamespace(scene=scene, cam=cam, col=col, plaza=plaza, people=people)
    S.minute = build_clock_0914(col, clock)
    noise = next(n for n in ca.MAT("water").node_tree.nodes if n.bl_idname == "ShaderNodeTexNoise")
    noise.noise_dimensions = "4D"
    S.water = noise.inputs["W"]
    return S


def trim_scaffold(ob, top=20.9, x0=14.0, x1=27.0):
    """The storyboard's scaffolding stands in front of the tower clock. These films need to read the time:
    take the tower's scaffolding down to just under the dial."""
    me = ob.data
    b = bmesh.new()
    b.from_mesh(me)
    bmesh.ops.bisect_plane(b, geom=b.verts[:] + b.edges[:] + b.faces[:], plane_co=(0, 0, top), plane_no=(0, 0, 1))
    doomed = [f for f in b.faces if f.calc_center_median().z > top and x0 < f.calc_center_median().x < x1
              and f.calc_center_median().y < 0.0]
    bmesh.ops.delete(b, geom=doomed, context="FACES")
    b.to_mesh(me)
    b.free()
    me.update()
    return ob


def water_time(S, t, rate=0.22):
    """The ripples drift: the fourth dimension of the water's noise is time."""
    S.water.default_value = t * rate


CLOCK_AT, CLOCK_R = (20.5, 0.0, 25.2), 2.7   # the dial on the front of the east tower (centraal_arrival.build_tower)


def build_clock_0914(col, minute=14, hour=9):
    """A fresh face over the tower clock (which is modelled at ten to five), showing 09:14, the train that
    floods the square. Returns the minute hand; minute_angle(m) gives its rotation."""
    cx, _, cz = CLOCK_AT
    R = CLOCK_R
    mb = ca.MB("clock_0914")
    mb.face_xz("dial", ca.circle_pts(cx, cz, R - 0.14, 28), -0.30)
    for k in range(12):
        with mb.at(m=Matrix.Translation((cx, 0, cz)) @ Matrix.Rotation(math.radians(k * 30), 4, "Y")):
            w = R * (0.13 if k % 3 == 0 else 0.08)
            mb.box("gold", (-w / 2, -0.36, R * 0.66), (w / 2, -0.31, R * 0.9))
    with mb.at(m=Matrix.Translation((cx, 0, cz)) @ Matrix.Rotation(math.radians(hour * 30 + minute * 0.5), 4, "Y")):
        mb.box("fs_hand_dial", (-R * 0.05, -0.42, -R * 0.12), (R * 0.05, -0.37, R * 0.5))
    mb.face_xz("gold", ca.circle_pts(cx, cz, R * 0.09, 10), -0.50)
    mb.build(col)
    hand = ca.MB("clock_minute")
    hand.box("fs_hand_dial", (-R * 0.035, -0.47, -R * 0.15), (R * 0.035, -0.43, R * 0.8))
    ob = hand.build(col, loc=(cx, 0, cz))
    ob.rotation_mode = "XYZ"
    ob.rotation_euler = (0, minute_angle(minute), 0)
    return ob


def minute_angle(m):
    return math.radians(m * 6.0)


def build_flagpole(col, at=(-4.6, -157.0), h=10.4):
    """A flagpole on the near bank with no flag on it. Returns a function rope(d) that hangs the loose
    halyard d metres clear of the pole at its middle (0 = it touches: the tick)."""
    x, y = at
    mb = ca.MB("flagpole")
    mb.cyl("fs_pole", (x, y, 0), (x, y, h), 0.10, 0.065, segs=10)
    mb.cyl("fs_bench_iron", (x, y, 0), (x, y, 0.5), 0.17, 0.15, segs=10)
    mb.cyl("gold", (x, y, h), (x, y, h + 0.12), 0.11, 0.11, segs=8)
    mb.cyl("gold", (x, y, h + 0.12), (x, y, h + 0.36), 0.16, 0.02, segs=8)
    mb.box("fs_bench_iron", (x + 0.05, y - 0.03, h - 0.42), (x + 0.24, y + 0.03, h - 0.36))    # the truck
    mb.box("fs_bench_iron", (x + 0.06, y - 0.03, 1.25), (x + 0.20, y + 0.03, 1.31))            # the cleat
    mb.build(col)
    top, bottom = Vector((x + 0.20, y, h - 0.42)), Vector((x + 0.16, y, 1.30))
    rope_ob = bpy.data.objects.new("rope", bpy.data.meshes.new("rope"))
    col.objects.link(rope_ob)

    def rope(d, sway=0.0):
        m = ca.MB("rope")
        n = 14
        pts = []
        for i in range(n + 1):
            s = i / n
            bow = math.sin(math.pi * s) ** 0.8
            p = top.lerp(bottom, s) + Vector((0.03 + d * bow, -sway * bow, 0))
            pts.append(p)
        for a, b in zip(pts, pts[1:]):
            m.cyl("fs_rope", a, b, 0.028, segs=5, caps=False)
        for s in (0.34, 0.52):   # the two clips that would hold a flag
            i = int(s * n)
            m.cyl("fs_bench_iron", pts[i] + Vector((0, 0, 0.09)), pts[i] - Vector((0, 0, 0.09)), 0.05, segs=5)
        old = rope_ob.data
        tmp = bpy.data.collections.new("tmp")
        new = m.build(tmp)
        rope_ob.data = new.data
        bpy.data.objects.remove(new)
        bpy.data.collections.remove(tmp)
        bpy.data.meshes.remove(old)

    rope(0.0)
    return rope


def rope_swing(t, ticks, reach=0.34):
    """How far the rope hangs off the pole at time t: it swings out and falls back against the pole at
    every time in `ticks` (a sorted list), a little further on a long swing than on a short one."""
    prev = max((k for k in ticks if k <= t), default=None)
    nxt = min((k for k in ticks if k > t), default=None)
    if prev is None or nxt is None:
        return 0.02
    u = (t - prev) / (nxt - prev)
    return reach * min(1.0, (nxt - prev) / 1.3) * math.sin(math.pi * u) ** 0.9


def build_bench(col, at, yaw=0.0, length=4.2, seat=0.55):
    """A plain slab bench without a back: three wooden beams on two iron feet."""
    mb = ca.MB("bench")
    with mb.at((at[0], at[1], 0), math.degrees(yaw)):
        for k in range(3):
            y = -0.3 + 0.3 * k
            mb.box("fs_bench_wood", (-length / 2, y - 0.135, seat - 0.12), (length / 2, y + 0.135, seat))
        for s in (-1, 1):
            mb.box("fs_bench_iron", (s * (length / 2 - 0.5) - 0.07, -0.42, 0), (s * (length / 2 - 0.5) + 0.07, 0.42, seat - 0.12))
            mb.box("fs_bench_iron", (s * (length / 2 - 0.5) - 0.2, -0.46, 0), (s * (length / 2 - 0.5) + 0.2, 0.46, 0.06))
    return mb.build(col)


def build_coin(col, at, r=0.17, tilt=0.0, name="coin"):
    mb = ca.MB(name)
    mb.cyl("fs_coin", (0, 0, 0), (0, 0, 0.035), r, segs=16)
    mb.cyl("fs_coin", (0, 0, 0.035), (0, 0, 0.045), r * 0.78, segs=16)
    ob = mb.build(col, loc=(at[0], at[1], 0.002))
    ob.rotation_euler = (tilt, 0, 0.6)
    return ob


def build_bike_lane(col, y0=-136.6, y1=-133.6, gap=None):
    """A red bike lane along the near quay, a broken white line down its middle. No signs or symbols."""
    mb = ca.MB("bike_lane")
    mb.box("fs_lane", (-300, y0, 0.0), (300, y1, 0.012))
    for yy in (y0, y1):
        mb.box("fs_lane_line", (-300, yy - 0.07, 0.0), (300, yy + 0.07, 0.016))
    x = -120.0
    while x < 120:
        mb.box("fs_lane_line", (x, (y0 + y1) / 2 - 0.06, 0.0), (x + 1.6, (y0 + y1) / 2 + 0.06, 0.016))
        x += 3.6
    return mb.build(col)


def build_gap_scaffold(col, seed=3):
    """Builders' scaffolding on the two broken ends of the causeway: the rebuilding has begun."""
    rnd = random.Random(seed)
    mb = ca.MB("gap_scaffold")
    lift = 2.2
    for y_in, y_out, xs, lifts in ((GAP[0] - 3.4, GAP[0] - 1.6, [-21.0, -17.8, -14.6, -11.4], [2, 3, 2]),
                                   (GAP[1] + 1.6, GAP[1] + 3.4, [9.6, 12.8, 16.0, 19.2, 22.4], [2, 3, 3, 1])):
        for i, x in enumerate(xs):
            top = max(lifts[max(i - 1, 0)], lifts[min(i, len(lifts) - 1)]) * lift + 1.1 + rnd.uniform(0, 0.8)
            for y in (y_in, y_out):
                mb.cyl("sb_scaf", (x, y, 0), (x, y, top), 0.11, segs=5)
                mb.box("sb_plank_b", (x - 0.25, y - 0.25, 0), (x + 0.25, y + 0.25, 0.07))
        for i in range(len(xs) - 1):
            x0, x1 = xs[i], xs[i + 1]
            for k in range(1, lifts[i] + 1):
                z = k * lift
                for y in (y_in, y_out):
                    mb.cyl("sb_scaf", (x0, y, z), (x1, y, z), 0.08, segs=4)
                for x in (x0, x1):
                    mb.cyl("sb_scaf", (x, y_in, z), (x, y_out, z), 0.07, segs=4)
                if k < lifts[i] or rnd.random() < 0.6:
                    mb.box("sb_plank", (x0 + 0.05, y_in + 0.1, z), (x1 - 0.05, y_out - 0.1, z + 0.14))
            if i % 2 == 0:
                mb.cyl("sb_scaf", (x0, y_in - 0.1, 0), (x1, y_in - 0.1, lift), 0.06, segs=4)
    for k in range(4):   # a stack of new planks waiting
        with mb.at((-8.0 + 0.2 * k, GAP[0] - 3.0, 0.15 * k), 6 * k - 8):
            mb.box("sb_plank", (-2.2, -0.4, 0), (2.2, 0.4, 0.15))
    return mb.build(col)


def photo_card(col, image_path, w=0.62, h=0.465, border=0.035, sat=1.0, name="photo"):
    """A photographic print: a white card with the picture on its face (the +Z side; its top is +Y)."""
    me = bpy.data.meshes.new(name)
    b = bmesh.new()
    uv = b.loops.layers.uv.new("uv")

    def quad(x0, y0, x1, y1, z, mat, uvs=None):
        vs = [b.verts.new(p) for p in ((x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z))]
        f = b.faces.new(vs)
        f.material_index = mat
        for loop, st in zip(f.loops, uvs or ((0, 0), (1, 0), (1, 1), (0, 1))):
            loop[uv].uv = st
        return f

    quad(-w / 2, -h / 2, w / 2, h / 2, 0.004, 0)
    W, H = w / 2 + border, h / 2 + border
    quad(-W, -H, W, H, 0.0, 1)
    quad(W, -H, -W, H, -0.006, 1)
    b.to_mesh(me)
    b.free()
    mat = bpy.data.materials.new(name + "_picture")
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(image_path)
    hsv = ca.node(nt, "ShaderNodeHueSaturation", Saturation=sat, Value=1.0, Color=tex.outputs["Color"])
    nt.links.new(hsv.outputs[0], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.55
    me.materials.append(mat)
    me.materials.append(bm.material("fs_card"))
    ob = bpy.data.objects.new(name, me)
    ob.rotation_mode = "XYZ"
    col.objects.link(ob)
    return ob


# --------------------------------------------------------------------------
# Toys. The cast is story_cast.py's (Greet, Henk, the Girl, the Preacher: the same figures as in the other
# films); here are the pieces that make them move: arms that can take any pose, whole-figure swaps.
# --------------------------------------------------------------------------

def new_root(name, x=0.0, y=0.0, yaw=0.0, scale=1.0):
    root = sb.new_root(name)
    root.location, root.rotation_euler, root.scale = (x, y, 0.0), (0.0, 0.0, yaw), (scale,) * 3
    return root


class Limb:
    """A replacement part, as stop-motion puppets have them: pose(key, build) shows the mesh for `key`,
    building it with build(part) the first time. `origin` is the pivot, in the numbers build() draws with."""

    def __init__(self, parent, name, origin=(0, 0, 0), location=None):
        self.parent, self.name, self.origin, self.meshes = parent, name, origin, {}
        self.ob = bpy.data.objects.new(name, bpy.data.meshes.new(name + "_empty"))
        self.ob.rotation_mode = "XYZ"
        bpy.context.scene.collection.objects.link(self.ob)
        self.ob.parent = parent
        self.ob.location = Vector(origin) * PART_SCALE if location is None else location

    def pose(self, key, build):
        if key not in self.meshes:
            Part.scale = PART_SCALE
            p = Part(self.name, origin=self.origin)
            build(p)
            tmp = p.build(self.parent)
            self.meshes[key] = tmp.data
            tmp.data.use_fake_user = True
            bpy.data.objects.remove(tmp)
        if self.ob.data is not self.meshes[key]:
            self.ob.data = self.meshes[key]


def _hide(ob, hidden):
    ob.hide_render = ob.hide_viewport = hidden


class Arms:
    """Gives a story_cast figure two arms that can take any pose (its own are rigid, one pose a figure).
    The figure's arms and whatever they hold are hidden; set(which, pts) draws the sleeve, forearm and fist
    exactly as story_cast does, through three points (shoulder, elbow, wrist) in the figure's own numbers,
    given for the LEFT arm (+X) and mirrored for 'r'. held(part, fist, direction) adds what the hand holds."""

    def __init__(self, fig, mat, skin="skin", r=0.095, hand=0.105, bare=0.45, parent=None, shoulder=None):
        self.fig, self.mat, self.skin, self.r, self.hand, self.bare = fig, mat, skin, r, hand, bare
        self.limbs, self.gone = {}, []
        if fig is None:   # a figure of our own (1962): `parent` is its root, `shoulder` its left shoulder
            for which, sx in (("l", 1), ("r", -1)):
                self.limbs[which] = Limb(parent, "puppet_arm_" + which, (sx * shoulder[0], shoulder[1], shoulder[2]))
            return
        for which, ob in (("l", fig.arm_l), ("r", fig.arm_r)):
            for o in (ob, *ob.children_recursive):
                _hide(o, True)
                self.gone.append(o)
            self.limbs[which] = Limb(fig.body, "puppet_arm_" + which, location=tuple(ob.location))

    def set(self, which, pts, held=None, key=""):
        sx = 1 if which == "l" else -1
        pts = [(sx * x, y, z) for x, y, z in pts]
        limb = self.limbs[which]
        limb.origin = pts[0]

        def build(p):
            p.tube(self.mat, pts, self.r, segs=6, smooth=2, tip=(self.skin, self.bare) if self.bare else None)
            a, b = Vector(pts[-2]), Vector(pts[-1])
            d = (b - a).normalized()
            h = b + d * 0.05
            p.ball(self.skin, h, r=self.hand, sub=2)
            if held:
                held(p, h, d)
        limb.pose(tuple(round(c, 3) for q in pts for c in q) + (key,), build)


def reach(shoulder, elbow, target):
    """Three arm points that put the fist on `target` (as story_cast._reach)."""
    e, t = Vector(elbow), Vector(target)
    return [tuple(shoulder), tuple(e), tuple(t - (t - e).normalized() * 0.05)]


def figure_visible(fig, on, arms=None):
    """Show or hide a whole story_cast figure (to swap one pose of a puppet for another), keeping hidden
    what must stay hidden: the mouths it is not wearing, the arms that an Arms replaced."""
    keep = set(arms.gone) if arms else set()
    keep |= {m for m in fig.get("mouths", {}).values() if m is not fig.get("mouth")}
    for o in fig.root.children_recursive:
        _hide(o, (not on) or o in keep)


def held_herring(p, hand, d):
    """A herring by the tail, hanging from the fist (storyboard.herring)."""
    sb.herring(p, bm._xf(tuple(hand + Vector((0, -0.01, 0.02)))))


# the numbers story_cast draws its figures' arms with
GREET_S, HENK_S, GIRL_S = (0.26, 0, 1.12), (0.30, 0, 1.18), (0.30, 0, 1.18)


def greet_arms(fig):
    return Arms(fig, "sc_cardigan", r=0.09, hand=0.10)


def henk_arms(fig):
    return Arms(fig, "white", bare=0.55)


def girl_arms(fig):
    return Arms(fig, "sb_raincoat", skin=fa.TONES["light"][0])


# ---- 1962: the two of them when they were young (only the photograph needs these) ----

def greet_1962(root):
    """Greet's figure (storyboard.truus) at twenty: dark hair put up, no glasses, no apron, smiling.
    Returns (head object, left arm Limb, right arm Limb); arm numbers are truus's lowered by 0.38."""
    Part.scale = PART_SCALE
    dress, hair = "fs_coat_60s", "fs_hair_dark"
    p = Part("greet_body")
    for sx in (-1, 1):
        p.ball("fs_hair_dark", (sx * 0.15, -0.14, 0.07), scale=(0.11, 0.20, 0.07), sub=1)   # shoes
    p.rod(dress, (0, 0, 0.04), (0, 0, 0.76), 0.44, 0.30, segs=10, flat=0.8)
    p.rod(dress, (0, 0, 0.76), (0, 0, 0.83), 0.30, 0.16, segs=10, flat=0.8)
    p.rod("fs_hair_dark", (0, 0, 0.57), (0, 0, 0.63), 0.342, 0.330, segs=10, flat=0.8)       # a belt
    for z in (0.40, 0.52, 0.70):
        p.ball("fs_hair_dark", (0, -0.8 * (0.44 - 0.14 * (z - 0.04) / 0.72) - 0.01, z), r=0.03, sub=1)
    p.rod("white", (0, 0, 0.79), (0, 0, 0.86), 0.22, 0.16, segs=8, flat=0.85)   # collar
    p.rod("skin", (0, 0, 0.82), (0, 0, 0.92), 0.11, segs=6)
    p.build(root)
    c, r = (0, -0.02, 1.12), 0.34
    h = Part("greet_head", origin=(0, 0, 0.87))
    h.ball("skin", c, r=r, sub=3)
    h.ball(hair, (0, 0.04, 1.20), scale=(0.375, 0.365, 0.31))
    h.ball(hair, (0, 0.10, 1.50), scale=(0.24, 0.24, 0.20), sub=2)   # a beehive
    for sx in (-1, 1):
        h.ball(hair, (sx * 0.30, 0.02, 1.02), scale=(0.10, 0.16, 0.20), sub=1)
        h.ball("black", tp.front(c, r, sx * 0.13, 0.04), r=0.045, sub=1)
        x, y, z = tp.front(c, r, sx * 0.135, 0.16, 0.012)
        h.box(hair, (x, y, z), (0.14, 0.04, 0.035), rot=(0, sx * 12, 0))
        h.ball("sunburn", tp.front(c, r, sx * 0.24, -0.08, -0.02), scale=(0.07, 0.04, 0.05), sub=1)
    h.ball("skin_shade", tp.front(c, r, 0, -0.03, 0.01), r=0.055, sub=1)
    tp.smile(h, "mouth", c, r, -0.13, w=0.13)
    head = h.build(root)
    head.rotation_mode = "XYZ"
    return head, Arms(None, dress, r=0.09, hand=0.10, parent=root, shoulder=(0.26, 0, 0.74))


def henk_1962(root):
    """Henk (storyboard.henk) at twenty-five: the same cap and apron, a dark moustache."""
    Part.scale = PART_SCALE
    tash = "fs_hair_dark"
    body = Part("henk_body")
    fa.legs(body, "long", "trouser_navy", shoe="brown")
    fa.torso(body, "white")
    for k in range(5):
        mat, x = ("delft_blue", "white")[k % 2], -0.20 + 0.10 * k
        body.box(mat, (x, -0.305, 1.00), (0.10, 0.03, 0.50), rot=(-9, 0, 0))
        body.box(mat, (x * 1.3, -0.365, 0.58), (0.13, 0.03, 0.46), rot=(-3, 0, 0))
    body.rod("delft_blue", (0, 0, 0.77), (0, 0, 0.84), 0.425, 0.41, segs=10, flat=0.8)
    for sx in (-1, 1):
        body.tube("delft_blue", [(sx * 0.19, -0.265, 1.22), (sx * 0.17, -0.12, 1.33), (sx * 0.13, 0.10, 1.31)],
                  0.035, segs=5, smooth=2)
    body.build(root)
    hd = Part("henk_head", origin=(0, 0, 1.28))
    c, r = (0, -0.02, 1.60), 0.36
    fa.head(hd, c, r, "light")
    tp.smile(hd, "mouth", c, r, -0.19, w=0.13)
    for sx in (-1, 1):
        x, y, z = tp.front(c, r, sx * 0.105, -0.10, 0.02)
        hd.ball(tash, (x, y, z), scale=(0.135, 0.06, 0.065), rot=(0, sx * 16, 0), sub=2)
        x, y, z = tp.front(c, r, sx * 0.14, 0.15, 0.012)
        hd.box(tash, (x, y, z), (0.15, 0.045, 0.04), rot=(0, sx * 14, 0))
        hd.ball(tash, (sx * 0.30, 0.10, 1.53), scale=(0.11, 0.20, 0.17), sub=1)
    hd.ball(tash, (0, 0.25, 1.50), scale=(0.27, 0.14, 0.17), sub=1)
    fa.cap(hd, c, "sb_tweed", r)
    head = hd.build(root)
    head.rotation_mode = "XYZ"
    return head, Arms(None, "white", bare=0.55, parent=root, shoulder=(0.30, 0, 1.18))


# ---- The heron, walking ----------------------------------------------------

HERON_HIP, HERON_KNEE0, HERON_FOOT0 = (0.10, 1.06), (0.18, 0.56), (0.12, 0.03)   # (y, z) of the pack's standing leg


def heron(root, lunch=False):
    """The cast heron (tourist_foot_b.heron) with two working legs and no herring in its beak unless `lunch`.
    Returns a namespace; heron_pose() walks it."""
    Part.scale = 0.80
    leg = "heron_leg"
    body = Part("heron_body")
    body.ball("heron_grey", (0, 0.14, 1.24), scale=(0.29, 0.50, 0.30), rot=(-28, 0, 0), sub=3)
    body.ball("white", (0, -0.17, 1.31), scale=(0.21, 0.25, 0.26), rot=(-28, 0, 0))
    body.rod("heron_dark", (0, 0.46, 1.04), (0, 0.80, 0.80), 0.15, 0.04, segs=6, flat=0.5)   # tail
    for dx in (-0.09, 0, 0.09):
        body.rod("white", (dx, -0.34, 1.32), (dx * 1.4, -0.40, 1.02), 0.055, 0.01, segs=4)
    for sx in (1, -1):
        body.ball("heron_dark", (sx * 0.27, 0.18, 1.22), scale=(0.075, 0.48, 0.23), rot=(-28, 0, sx * -6))
        body.ball("black", (sx * 0.275, 0.50, 1.05), scale=(0.06, 0.21, 0.12), rot=(-28, 0, sx * -6), sub=1)
        body.ball("black", (sx * 0.26, -0.17, 1.42), scale=(0.065, 0.11, 0.10), sub=1)
    b = body.build(root)
    b.rotation_mode = "XYZ"

    nh = Part("heron_neck", origin=(0, -0.26, 1.42))
    nh.tube("white", [(0, -0.22, 1.40), (0, -0.60, 1.60), (0, -0.56, 1.90), (0, -0.22, 2.00), (0, -0.14, 2.20),
                      (0, -0.32, 2.34)], [0.12, 0.095, 0.08, 0.075, 0.075, 0.085], segs=8, smooth=4)
    nh.ball("white", (0, -0.38, 2.36), r=0.18, scale=(1, 1.2, 0.95), sub=3)
    for sx in (-1, 1):
        nh.tube("black", [(sx * 0.115, -0.51, 2.445), (sx * 0.14, -0.30, 2.475), (sx * 0.08, -0.10, 2.45),
                          (sx * 0.03, 0.20, 2.28)], [0.035, 0.05, 0.04, 0.008], segs=5, smooth=2)
        nh.ball("party_yellow", (sx * 0.155, -0.46, 2.385), r=0.06, sub=1)
        nh.ball("black", (sx * 0.19, -0.49, 2.385), r=0.032, sub=1)
    nh.rod("beak_yellow", (0, -0.54, 2.37), (0, -1.22, 2.32), 0.09, 0.012, segs=6, flat=0.7)
    nh.rod("beak_yellow", (0, -0.54, 2.32), (0, -1.12, 2.21), 0.07, 0.012, segs=6, flat=0.6)
    if lunch:
        nh.at((0.03, -0.90, 2.28), rot=(0, 16, -30))
        nh.ball("herring_blue", (0, 0, 0.015), scale=(0.42, 0.10, 0.14))
        nh.ball("herring_silver", (0, 0, -0.04), scale=(0.40, 0.094, 0.115))
        nh.prism("herring_blue", [(0.36, 0), (0.64, 0.20), (0.54, 0), (0.64, -0.20)], 0.05, rot=(90, 0, 0))
        nh.ball("white", (-0.27, -0.075, 0.04), r=0.052, sub=1)
        nh.ball("black", (-0.285, -0.112, 0.04), r=0.028, sub=1)
    neck = nh.build(root)
    neck.rotation_mode = "XYZ"

    legs = []
    for sx in (1, -1):
        x = sx * 0.08
        up = Part("heron_thigh", origin=(x, *HERON_HIP))
        up.rod(leg, (x, *HERON_HIP), (x, *HERON_KNEE0), 0.036, segs=5)
        up.ball(leg, (x, *HERON_KNEE0), r=0.06, sub=1)
        lo = Part("heron_shin", origin=(x, *HERON_KNEE0))
        lo.rod(leg, (x, *HERON_KNEE0), (x, *HERON_FOOT0), 0.036, 0.032, segs=5)
        ft = Part("heron_foot", origin=(x, *HERON_FOOT0))
        fy, fz = HERON_FOOT0
        for ang in (-32, 0, 32):
            a = math.radians(ang)
            ft.rod(leg, (x, fy, fz), (x + 0.32 * math.sin(a), fy - 0.32 * math.cos(a), 0.02), 0.032, 0.016, segs=4)
        ft.rod(leg, (x, fy, fz), (x, fy + 0.16, 0.02), 0.032, 0.016, segs=4)
        obs = [q.build(root) for q in (up, lo, ft)]
        for o in obs:
            o.rotation_mode = "XYZ"
        legs.append(obs)
    return SimpleNamespace(root=root, body=b, neck=neck, legs=legs, body_at=tuple(b.location), neck_at=tuple(neck.location))


def _ang(a, b):
    """Angle of the (y, z) vector a->b for a rotation about +X (0 = straight down)."""
    return math.atan2(b[0] - a[0], -(b[1] - a[1]))


def heron_pose(Hn, s, step=0.50, lift=0.30, head=0.16, swing=0.62, crouch=0.07):
    """Stalk: the heron has walked s (in units of its own, unscaled model) along its -Y. The root must be
    moved by the caller; this plants the feet, folds the legs and holds the head back, then darts it forward.
    Returns the phase 0..1 within the current step and which foot is in the air (0, 1 or None)."""
    sc = 0.80
    Hy, Hz = HERON_HIP[0], HERON_HIP[1] - crouch   # it stalks on bent legs, so that both feet reach the ground
    L1 = math.dist(HERON_HIP, HERON_KNEE0)
    L2 = math.dist(HERON_KNEE0, HERON_FOOT0)
    air = None
    for i, (up, lo, ft) in enumerate(Hn.legs):
        # foot i is planted at (2j + i) * step; it swings while the body passes over the other foot
        k = (s / step - i - 1) / 2.0           # swing j is centred on the body being at (2j + i + 1) * step
        j = math.floor(k + 0.5)
        u = (k - j) * 2.0 / swing              # -1..1 inside the swing window
        if abs(u) < 1.0:
            w = smooth((u + 1) / 2)
            pos = ((2 * j + i) + 2 * w) * step
            z = lift * math.sin(math.pi * (u + 1) / 2) ** 1.2
            droop = math.radians(38) * math.sin(math.pi * (u + 1) / 2)
            air = i
        else:
            pos = (2 * (j + (1 if u >= 1.0 else 0)) + i) * step
            z, droop = 0.0, 0.0
        fy = Hy + 0.02 - (pos - s)                   # in the body's frame: ahead is -y
        fz = HERON_FOOT0[1] + z
        dy, dzz = fy - Hy, fz - Hz
        reach = math.hypot(dy, dzz)
        d = min(reach, (L1 + L2) * 0.999)
        a = (L1 * L1 - L2 * L2 + d * d) / (2 * d)
        h = math.sqrt(max(L1 * L1 - a * a, 0.0))
        ux, uz = dy / reach, dzz / reach
        ky, kz = Hy + a * ux - h * uz, Hz + a * uz + h * ux       # the joint bends backwards (+y)
        x = up.location.x
        up.location = (x, Hy * sc, Hz * sc)
        up.rotation_euler = (_ang((Hy, Hz), (ky, kz)) - _ang(HERON_HIP, HERON_KNEE0), 0, 0)
        lo.location = (x, ky * sc, kz * sc)
        lo.rotation_euler = (_ang((ky, kz), (fy, fz)) - _ang(HERON_KNEE0, HERON_FOOT0), 0, 0)
        ft.location = (x, fy * sc, fz * sc)
        ft.rotation_euler = (-droop, 0, 0)
    ph = (s / step) % 1.0
    hold = head * (0.5 - ph / 0.72) * 2 if ph < 0.72 else head * (-1 + 2 * smooth((ph - 0.72) / 0.28))
    Hn.body.location = (Hn.body_at[0], Hn.body_at[1], Hn.body_at[2] - crouch * sc)
    Hn.neck.location = (Hn.neck_at[0], Hn.neck_at[1] - hold * sc, Hn.neck_at[2] - crouch * sc)
    Hn.neck.rotation_euler = (math.radians(4) * math.sin(2 * math.pi * ph), 0, 0)
    Hn.body.rotation_euler = (math.radians(1.5) * math.sin(2 * math.pi * ph), 0, math.radians(2.0) * math.sin(math.pi * s / step))
    return ph, air


# ---- The herring cart, with an awning that goes up -------------------------

def cart(root):
    """Henk's cart (tourist.rapid_herring_cart) in parts. cart_open(C, u): u = 0 shut and strapped as in
    storyboard.cart_shut, u = 1 open for business."""
    Part.scale = PART_SCALE
    base = Part("cart_base")
    tp.cobble_base(base, 0.95)
    base.box("delft_blue", (0, 0.05, 0.63), (1.30, 0.70, 0.50))
    base.box("white", (0, 0.05, 0.91), (1.42, 0.82, 0.06))
    for sx in (-1, 1):
        tp.cart_wheel(base, sx * 0.66, sx * 0.78, 0.12, 0.38, 0.30)
        base.rod("wood", (sx * 0.50, -0.24, 0.40), (sx * 0.50, -0.24, 0.08), 0.045, segs=6)
        base.rod("wood", (sx * 0.42, 0.36, 0.78), (sx * 0.42, 0.88, 0.90), 0.04, segs=6)
    base.build(root)
    fish = [(-0.34, 0), (-0.20, 0.10), (0.04, 0.11), (0.20, 0.03), (0.34, 0.13), (0.34, -0.13), (0.20, -0.03),
            (0.04, -0.11), (-0.20, -0.10)]
    sign = Part("cart_sign", origin=(-0.19, -0.325, 0.655))   # hangs by the one screw that is left
    sign.prism("white", fish, 0.03, loc=(0, -0.305, 0.63), rot=(90, 0, 0))
    sign.ball("delft_blue", (-0.19, -0.325, 0.655), r=0.03, sub=1)
    sign_ob = sign.build(root)
    sign_ob.rotation_mode = "XYZ"

    aw = Part("cart_awning", origin=(0, 0.05, 1.45))
    for i in range(6):
        mat, x = ("awning_red", "white")[i % 2], -0.75 + 0.30 * i
        aw.box(mat, (x, 0.05, 1.45), (0.30, 1.06, 0.06))
        aw.box(mat, (x, 0.05 - 0.53, 1.45 - 0.09), (0.30, 0.05, 0.16))
    awning = aw.build(root)
    awning.rotation_mode = "XYZ"

    posts = []
    for sx in (-1, 1):
        for y, top in ((-0.30, 1.36), (0.40, 1.50)):
            q = Part("cart_post", origin=(sx * 0.64, y, 0.94))
            q.rod("white", (sx * 0.64, y, 0.94), (sx * 0.64, y, top), 0.03, segs=5)
            ob = q.build(root)
            ob.rotation_mode = "XYZ"
            posts.append((ob, sx, y))
    strap = Part("cart_straps")
    for x in (-0.42, 0.42):
        strap.box("rope", (x, 0.03, 1.012), (0.07, 1.10, 0.02))
        strap.box("rope", (x, 0.03 - 0.555, 0.86), (0.07, 0.02, 0.32))
    straps = strap.build(root)

    tray = Part("cart_tray")
    tray.box("steel", (-0.30, -0.04, 0.955), (0.56, 0.40, 0.04))
    for k in range(3):
        tray.ball("herring_blue", (-0.48 + 0.18 * k, -0.04, 0.99), scale=(0.055, 0.17, 0.04), sub=1)
    tray.rod("hose_green", (0.36, -0.02, 0.94), (0.36, -0.02, 1.14), 0.10, segs=8)
    tray.rod("white", (0.36, -0.02, 1.14), (0.36, -0.02, 1.18), 0.105, segs=8)
    tray_ob = tray.build(root)

    # the fish on its spring: sprung (open) and slack over the handles (shut), as two parts to swap
    up = Part("cart_fish_up", origin=(0, 0.05, 1.50))
    up.rod("grey_dark", (0, 0.05, 1.46), (0, 0.05, 1.56), 0.16, 0.13, segs=8)
    coil = []
    for k in range(31):
        t, a = k / 30, k / 30 * 2 * math.pi * 5
        axis = Vector((0, 0.05 + 0.18 * t * t, 1.52 + 0.40 * t))
        nrm = Vector((0, 0.40, -0.36 * t)).normalized()
        coil.append(axis + 0.10 * (math.cos(a) * Vector((1, 0, 0)) + math.sin(a) * nrm))
    up.tube("steel", coil, 0.028, segs=5, smooth=1)
    up.at((0, 0.23, 1.92), rot=(-40, 0, 0))
    up.rod("grey_dark", (0, 0, -0.02), (0, 0, 0.03), 0.15, 0.17, segs=8)
    up.ball("herring_blue", (0, -0.02, 0.17), scale=(0.13, 0.48, 0.155), sub=2)
    up.ball("herring_silver", (0, -0.04, 0.12), scale=(0.12, 0.44, 0.13), sub=2)
    up.prism("herring_blue", [(-0.02, 0.38), (0.20, 0.68), (0.0, 0.58), (-0.20, 0.68)], 0.045, loc=(0, 0, 0.15),
             rot=(0, 90, 0))
    for sx in (-1, 1):
        up.ball("white", (sx * 0.095, -0.33, 0.18), r=0.055, sub=1)
        up.ball("black", (sx * 0.128, -0.347, 0.18), r=0.03, sub=1)
    fish_up = up.build(root)
    fish_up.rotation_mode = "XYZ"

    dn = Part("cart_fish_down", origin=(0, 0.05, 1.05))
    dn.rod("grey_dark", (0, 0.05, 1.00), (0, 0.05, 1.10), 0.16, 0.13, segs=8)
    axis, _ = bm._spline([(0, 0.05, 1.06), (0, 0.16, 1.34), (0, 0.46, 1.47), (0, 0.76, 1.36), (0, 0.84, 1.14)],
                         [1.0] * 5, 9)
    coil = []
    for k, q in enumerate(axis):
        t = (axis[min(k + 1, len(axis) - 1)] - axis[max(k - 1, 0)]).normalized()
        a = k / (len(axis) - 1) * 2 * math.pi * 6
        coil.append(q + 0.085 * (math.cos(a) * Vector((1, 0, 0)) + math.sin(a) * t.cross(Vector((1, 0, 0)))))
    dn.tube("steel", coil, 0.027, segs=5, smooth=1)
    dn.at((0, 0.85, 0.60), rot=(90, 0, 0))
    dn.rod("grey_dark", (0, 0.50, 0), (0, 0.56, 0), 0.15, 0.17, segs=8)
    dn.ball("herring_blue", (0, -0.02, 0.02), scale=(0.13, 0.48, 0.155), sub=2)
    dn.ball("herring_silver", (0, -0.04, -0.03), scale=(0.12, 0.44, 0.13), sub=2)
    dn.prism("herring_blue", [(-0.02, 0.38), (0.20, 0.68), (0.0, 0.58), (-0.20, 0.68)], 0.045, rot=(0, 90, 0))
    for sx in (-1, 1):
        dn.ball("white", (sx * 0.095, -0.33, 0.03), r=0.055, sub=1)
        dn.ball("black", (sx * 0.128, -0.347, 0.03), r=0.03, sub=1)
    fish_dn = dn.build(root)
    fish_dn.rotation_mode = "XYZ"
    C = SimpleNamespace(root=root, sign=sign_ob, awning=awning, posts=posts, straps=straps, tray=tray_ob,
                        fish_up=fish_up, fish_dn=fish_dn, awning_at=tuple(awning.location),
                        fish_up_at=tuple(fish_up.location), fish_dn_at=tuple(fish_dn.location))
    cart_open(C, 0.0)
    return C


def cart_open(C, u, boing=0.0):
    """u = 0: awning flat on the counter under its straps, posts folded, the sign by one screw, the fish
    slack. u = 1: open. boing: a wobble (radians) of the sprung fish."""
    u = min(1.0, max(0.0, u))
    s = PART_SCALE
    x0, y0, z0 = C.awning_at
    C.awning.location = (x0, y0 - 0.02 * s * (1 - u), z0 - (1.45 - 0.975) * s * (1 - u))
    C.awning.rotation_euler = (math.radians(lerp(-3, 11, u)), 0, math.radians(5) * (1 - u))
    for ob, sx, y in C.posts:   # lying across the awning, then standing
        ob.rotation_euler = (0, sx * math.radians(90) * (1 - u), 0)
        ob.location = (lerp(-sx * 0.22, sx * 0.64, u) * s, lerp(-0.22 if y < 0 else 0.26, y, u) * s,
                       lerp(1.07, 0.94, u) * s)
    _hide(C.straps, u > 0.03)
    _hide(C.tray, u < 0.45)
    _hide(C.fish_dn, u >= 0.8)
    _hide(C.fish_up, u < 0.8)
    C.sign.rotation_euler = (0, math.radians(52) * (1 - smooth(u * 1.4)), 0)
    C.fish_up.rotation_euler = (boing, 0, 0)


# --------------------------------------------------------------------------
# Films as plates and a timeline
# --------------------------------------------------------------------------

class Film:
    """slug: 'film_6'; day: 'saturday'; seconds; shots: {n: (first, last)} in film frames; plates: {name:
    dict(build=fn -> (scene, update(frame)), samples=n, blur=False)}; layers(f) -> [(plate, plate frame,
    weight, grade)] for film frame f, where grade is a dict (see grade()); poster: the film frame of the
    poster. Plate frames are film frames: update(frame) is called with the frame it should show."""

    def __init__(self, slug, day, seconds, shots, plates, layers, poster, doc=""):
        self.slug, self.day, self.total = slug, day, int(round(seconds * FPS))
        self.shots, self.plates, self.layers, self.poster, self.doc = shots, plates, layers, poster, doc

    def default_out(self):
        return os.environ.get("FILM_OUT") or os.path.join(os.environ.get("TMPDIR", "/tmp"), self.slug)

    def frames_of(self, shot=None):
        a, b = self.shots[shot] if shot else (0, self.total)
        return range(a, b)

    def needs(self, frames, kind):
        """{plate: sorted plate frames} that the film frames need. The animatic renders every fourth."""
        need = {}
        for f in frames:
            for plate, src, _w, _g in self.layers(f):
                need.setdefault(plate, set()).add(animatic_frame(src) if kind == "animatic" else src)
        return {k: sorted(v) for k, v in need.items()}


def animatic_frame(src):
    return (src // 4) * 4


def raw_path(out, kind, plate, src):
    return os.path.join(out, kind, plate, f"f_{src:04d}.png")


def frame_path(out, f):
    return os.path.join(out, "frames", f"f_{f:04d}.png")


def render_plates(film, out, frames, kind, samples=None, only=None, size=None):
    """Render what the film frames need and is not on disk yet."""
    for plate, srcs in film.needs(frames, kind).items():
        if only and plate not in only:
            continue
        todo = [s for s in srcs if not os.path.exists(raw_path(out, kind, plate, s))]
        if not todo:
            continue
        spec = film.plates[plate]
        os.makedirs(os.path.join(out, kind, plate), exist_ok=True)
        t0 = time.time()
        scene, update = spec["build"]()
        size = size or (SIZE if kind == "final" else (SIZE[0] // 2, SIZE[1] // 2))
        ca.set_quality(scene, samples or (spec.get("samples", 24) if kind == "final" else 8), size,
                       spec.get("blur", False))
        print(f"{film.slug} plate {plate}: {len(todo)} frames to render ({kind}), built in {time.time() - t0:.0f} s",
              flush=True)
        for s in todo:
            scene.frame_set(s)
            update(s)
            tmp = raw_path(out, kind, plate, s)[:-4] + ".part.png"
            dt = ca.render_frame(scene, tmp)
            os.replace(tmp, raw_path(out, kind, plate, s))   # never leave half a frame behind
            print(f"{film.slug} {plate} frame {s:4d}  {dt:5.1f} s", flush=True)


def other_python(film_script, argv):
    """Run the same script with the other interpreter (bpy <-> Pillow)."""
    exe = os.environ.get("FILM_BPY", sys.executable) if bpy is None else "python3"
    subprocess.run([exe, film_script, *argv], check=True)


# ---- the 2D half: numpy + Pillow --------------------------------------------

def grade(img, g):
    """img: float32 HxWx3 in display values. g: dict(sat=1, contrast=1, gain=(1,1,1), lift=(0,0,0),
    bright=1): saturation about luma, contrast about mid grey, per-channel gain and lift."""
    import numpy as np
    if not g:
        return img
    sat = g.get("sat", 1.0)
    if sat != 1.0:
        luma = img @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
        img = luma[..., None] + (img - luma[..., None]) * sat
    c = g.get("contrast", 1.0)
    if c != 1.0:
        img = (img - 0.5) * c + 0.5
    img = img * np.array(g.get("gain", (1, 1, 1)), dtype=np.float32) * g.get("bright", 1.0) \
        + np.array(g.get("lift", (0, 0, 0)), dtype=np.float32)
    return img


def mix_grade(a, b, u):
    """Blend two grade dicts."""
    out = {}
    for k, d in (("sat", 1.0), ("contrast", 1.0), ("bright", 1.0)):
        out[k] = lerp(a.get(k, d), b.get(k, d), u)
    for k, d in (("gain", (1, 1, 1)), ("lift", (0, 0, 0))):
        out[k] = tuple(lerp(p, q, u) for p, q in zip(a.get(k, d), b.get(k, d)))
    for k in ("zoom", "centre"):
        if k in a or k in b:
            out[k] = a.get(k, b.get(k))
    return out


_RAW = {}


def load_raw(out, plate, src):
    """Final frame if it is there, else the animatic's (scaled up). Returns (float image, is_final)."""
    import numpy as np
    from PIL import Image
    final = raw_path(out, "final", plate, src)
    path, is_final = (final, True) if os.path.exists(final) else (raw_path(out, "animatic", plate, animatic_frame(src)), False)
    if not os.path.exists(path):
        return None, False
    key = (path, os.path.getmtime(path))
    if key not in _RAW:
        if len(_RAW) > 6:
            _RAW.pop(next(iter(_RAW)))
        im = Image.open(path).convert("RGB")
        if im.size != SIZE:
            im = im.resize(SIZE, Image.LANCZOS)
        _RAW[key] = np.asarray(im, dtype=np.float32) / 255.0
    return _RAW[key], is_final


def zoomed(arr, zoom, centre):
    """Digital push-in: scale by `zoom` about `centre` (fractions of the frame), bicubic, sub-pixel."""
    import numpy as np
    from PIL import Image
    if abs(zoom - 1.0) < 1e-5:
        return arr
    h, w = arr.shape[:2]
    cx, cy = centre[0] * w, centre[1] * h
    im = Image.fromarray((np.clip(arr, 0, 1) * 255 + 0.5).astype(np.uint8))
    im = im.transform((w, h), Image.AFFINE, (1 / zoom, 0, cx - cx / zoom, 0, 1 / zoom, cy - cy / zoom), Image.BICUBIC)
    return np.asarray(im, dtype=np.float32) / 255.0


def comp(film, out, frames):
    """Lay the plates over each other, grade, and write the film frames. Returns how many frames are final."""
    import numpy as np
    from PIL import Image
    os.makedirs(os.path.join(out, "frames"), exist_ok=True)
    finals, missing = 0, 0
    for f in frames:
        acc, wsum, all_final = None, 0.0, True
        for plate, src, w, g in film.layers(f):
            if w <= 0:
                continue
            img, is_final = load_raw(out, plate, src)
            if img is None:
                all_final = False
                continue
            all_final &= is_final
            img = grade(img, g)
            if g and g.get("zoom"):
                img = zoomed(img, g["zoom"], g.get("centre", (0.5, 0.5)))
            acc = img * w if acc is None else acc + img * w
            wsum += w
        if acc is None:
            missing += 1
            acc, wsum = np.zeros((SIZE[1], SIZE[0], 3), np.float32), 1.0
        finals += bool(all_final and acc is not None)
        arr = (np.clip(acc / wsum, 0, 1) * 255 + 0.5).astype(np.uint8)
        Image.fromarray(arr).save(frame_path(out, f), compress_level=3)
    print(f"{film.slug}: composed {len(frames)} frames, {finals} of them final quality, {missing} with no picture yet")
    return finals


def final_report(film, out):
    """Which shots are entirely final quality."""
    rows = []
    for n, (a, b) in film.shots.items():
        need = film.needs(range(a, b), "final")
        total = sum(len(v) for v in need.values())
        have = sum(os.path.exists(raw_path(out, "final", p, s)) for p, v in need.items() for s in v)
        rows.append((n, a / FPS, b / FPS, have, total))
        print(f"shot {n}: {a / FPS:5.2f}-{b / FPS:5.2f} s  final frames {have}/{total}")
    return rows


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], check=True)


def encode(film, out):
    os.makedirs(MEDIA_DIR, exist_ok=True)
    stem = os.path.join(MEDIA_DIR, f"{film.slug}_{film.day}")
    tmp = os.path.join(out, "encode.mp4")
    ffmpeg("-framerate", str(FPS), "-i", os.path.join(out, "frames", "f_%04d.png"), "-frames:v", str(film.total),
           "-c:v", "libx264", "-profile:v", "main", "-pix_fmt", "yuv420p", "-crf", "23", "-preset", "slow", "-r", str(FPS),
           "-an", "-movflags", "+faststart", tmp)
    os.replace(tmp, stem + ".mp4")
    ffmpeg("-i", frame_path(out, film.poster), "-q:v", "2", stem + ".jpg")
    print("wrote", stem + ".mp4", f"{os.path.getsize(stem + '.mp4') / 1e6:.2f} MB, and", stem + ".jpg")


def sheet(film, out, frames, cols=4, name="sheet.jpg", width=480):
    """Contact sheet of film frames, for looking at the staging."""
    from PIL import Image
    ims = [Image.open(frame_path(out, f)).convert("RGB") for f in frames if os.path.exists(frame_path(out, f))]
    if not ims:
        return
    h = width * SIZE[1] // SIZE[0]
    rows = (len(ims) + cols - 1) // cols
    canvas = Image.new("RGB", (cols * width, rows * h), (20, 20, 20))
    for k, im in enumerate(ims):
        canvas.paste(im.resize((width, h), Image.LANCZOS), ((k % cols) * width, (k // cols) * h))
    path = os.path.join(out, name)
    canvas.save(path, quality=88)
    print("wrote", path)


# ---- commands ---------------------------------------------------------------

def main(film, script, extra=None):
    """The command line the two films share. extra: {name: (add_arguments(parser), run(args, out))}."""
    ap = argparse.ArgumentParser(description=film.doc.strip().split("\n")[0], epilog=film.doc,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", help="scratch directory for frames (default $FILM_OUT or <tmp>/" + film.slug + ")")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, text in (("preview", "the animatic: every shot at half size, 8 samples, every fourth frame; "
                                   "then comp and encode"),
                       ("render", "final frames (resumable); then comp and encode")):
        p = sub.add_parser(name, help=text)
        p.add_argument("--shot", type=int, choices=sorted(film.shots))
        p.add_argument("--samples", type=int)
        p.add_argument("--plate", action="append", help="only this plate (may be repeated)")
        p.add_argument("--no-encode", action="store_true")
    p = sub.add_parser("still", help="single film frames, composed, to <out>/stills (always re-rendered)")
    p.add_argument("frames", nargs="+", type=int)
    p.add_argument("--samples", type=int, default=8)
    p.add_argument("--full", action="store_true", help="full size instead of half")
    p = sub.add_parser("comp", help="compose and grade the film frames from what has been rendered")
    p.add_argument("--shot", type=int, choices=sorted(film.shots))
    p = sub.add_parser("encode", help="comp, then frames -> poc/media/*.mp4 and the poster")
    p.add_argument("--no-comp", action="store_true")
    p = sub.add_parser("sheet", help="contact sheet of the composed frames")
    p.add_argument("--every", type=int, default=24)
    p.add_argument("--shot", type=int, choices=sorted(film.shots))
    p.add_argument("--cols", type=int, default=4)
    p = sub.add_parser("status", help="which shots are final quality")
    p = sub.add_parser("comp-frames")   # the 2D half of `still`
    p.add_argument("frames", nargs="+", type=int)
    for name, (add, _run) in (extra or {}).items():
        add(sub.add_parser(name))
    args = ap.parse_args()
    out = args.out or film.default_out()
    os.makedirs(out, exist_ok=True)
    pre = ["--out", out]
    two_d = args.cmd in ("comp", "encode", "sheet", "status", "comp-frames")

    def have_pil():
        try:
            import PIL  # noqa: F401
            import numpy  # noqa: F401
            return True
        except ImportError:
            return False

    if extra and args.cmd in extra:
        return extra[args.cmd][1](args, out)
    if two_d and not have_pil():
        return other_python(script, sys.argv[1:])
    if args.cmd in ("preview", "render"):
        if bpy is None:
            return other_python(script, sys.argv[1:])
        kind = "animatic" if args.cmd == "preview" else "final"
        render_plates(film, out, film.frames_of(args.shot), kind, args.samples, args.plate)
        if not args.no_encode:
            other_python(script, [*pre, "encode"]) if not have_pil() else (comp(film, out, range(film.total)),
                                                                           encode(film, out))
    elif args.cmd == "still":
        if bpy is None:
            return other_python(script, sys.argv[1:])
        sdir = os.path.join(out, "stills")
        for f in args.frames:
            for plate, src, _w, _g in film.layers(f):
                if os.path.exists(raw_path(sdir, "final", plate, src)):
                    os.remove(raw_path(sdir, "final", plate, src))
        render_plates(film, sdir, args.frames, "final", args.samples,
                      size=SIZE if args.full else (SIZE[0] // 2, SIZE[1] // 2))
        other_python(script, ["--out", sdir, "comp-frames", *map(str, args.frames)])
    elif args.cmd == "comp-frames":
        comp(film, out, args.frames)
        sheet(film, out, args.frames, cols=min(3, len(args.frames)), name="stills.jpg", width=640)
    elif args.cmd == "comp":
        comp(film, out, film.frames_of(args.shot))
    elif args.cmd == "encode":
        if not args.no_comp:
            comp(film, out, range(film.total))
        encode(film, out)
        final_report(film, out)
    elif args.cmd == "sheet":
        fr = [f for f in film.frames_of(args.shot) if f % args.every == 0]
        sheet(film, out, fr, cols=args.cols, name=f"sheet{'_%d' % args.shot if args.shot else ''}.jpg")
    elif args.cmd == "status":
        final_report(film, out)


def write_cues(path, duration, cues, **top):
    """The sound cue list (docs/story/screenplay.md, 'Sound cue list format')."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    rows = ",\n".join("    " + json.dumps(c) for c in sorted(cues, key=lambda c: c["t"]))
    head = "".join(f'  "{k}": {json.dumps(v)},\n' for k, v in top.items())
    with open(path, "w") as fh:
        fh.write(f'{{\n  "duration": {duration:.1f},\n{head}  "cues": [\n{rows}\n  ]\n}}\n')
    print("wrote", path)
