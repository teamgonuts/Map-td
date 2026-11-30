#!/usr/bin/env python3
"""Level 1 cutscene "Arrival at Centraal": a 15 s film, rendered headless with Cycles on the CPU.

    python tools/blender/cutscene/centraal_arrival.py preview            # contact sheet of 8 frames, half size
    python tools/blender/cutscene/centraal_arrival.py render [--shot N]  # frames -> <out>/frames/f_0000.png ...
    python tools/blender/cutscene/centraal_arrival.py still 250 [...]    # single frames (global frame numbers)
    python tools/blender/cutscene/centraal_arrival.py encode --audio a.wav   # frames + sound -> poc/media/*.mp4
    python tools/blender/cutscene/centraal_arrival.py stills             # poster + slideshow stills -> poc/media
    python tools/blender/cutscene/centraal_arrival.py assets             # station .glb + sprite for the game

Everything is built by this file: the station front as it stands today (procedural brick, stone, slate), the
train shed, a platform set, a double-deck intercity, the square with its tram stop, bikes and water. The cast is
the game's own models (assets/models/tourist/*.glb), unrigged and moved like stop-motion toys: on twos, hopping.

Shots (24 fps, frames 0..359):   1  0.0- 4.5 s  the train glides into the shed
                                 2  4.5- 8.5 s  the doors open, the cast pours out
                                 3  8.5-15.0 s  the station front, the horde, the herring cart
World: metres, +X east, +Y north, +Z up. The station front faces south (-Y); its frontmost face (the towers) is
the plane y = 0, which is also the origin of the exported model. No titles, logos or operator names are baked in.
Frames go to --out (default: $CUTSCENE_OUT or <tmp>/centraal_cutscene); rendering is resumable.
"""
import argparse
import math
import os
import random
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager

sys.dont_write_bytecode = True

import bpy  # must come first: it registers bmesh/mathutils
import bmesh
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
CAST_DIR = os.path.join(ROOT, "assets", "models", "tourist")
MEDIA_DIR = os.path.join(ROOT, "poc", "media")
GLB_PATH = os.path.join(ROOT, "assets", "models", "places", "centraal_station.glb")
SPRITE_PATH = os.path.join(ROOT, "assets", "sprites", "places", "centraal_station.png")

FPS = 24
SIZE = (960, 540)
SHOTS = {1: (0, 108), 2: (108, 204), 3: (204, 360)}  # [first, last) global frames
TOTAL = 360
SAMPLES = {1: 20, 2: 20, 3: 16}
ARC = 10  # segments in a round arch

# Sprite contract (see `assets`): orthographic, square on, 35 degrees above the horizon, 340 m wide.
SPRITE_SIZE, SPRITE_WIDTH_M, SPRITE_ELEV, SPRITE_GROUND_PX = (1536, 768), 340.0, 35.0, 8


def srgb(h):
    h = h.lstrip("#")
    return tuple((lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)(int(h[i:i + 2], 16) / 255)
                 for i in (0, 2, 4)) + (1.0,)


# --------------------------------------------------------------------------
# Mesh builder: plain lists, one object per builder, faces grouped by material
# --------------------------------------------------------------------------

class MB:
    def __init__(self, name):
        self.name, self.v, self.f, self.mi, self.mats = name, [], [], [], []
        self.stack = [Matrix.Identity(4)]

    @contextmanager
    def at(self, loc=(0, 0, 0), rz=0.0, m=None):
        """Child frame: translate, then turn about Z (degrees); or any matrix."""
        self.stack.append(self.stack[-1] @ (m if m is not None else
                                            Matrix.Translation(loc) @ Matrix.Rotation(math.radians(rz), 4, "Z")))
        try:
            yield self
        finally:
            self.stack.pop()

    def add(self, mat, verts, faces):
        base, M = len(self.v), self.stack[-1]
        self.v.extend((M @ Vector(p))[:] for p in verts)
        if mat not in self.mats:
            self.mats.append(mat)
        k = self.mats.index(mat)
        for f in faces:
            self.f.append(tuple(base + i for i in f))
            self.mi.append(k)

    def box(self, mat, lo, hi):
        (x0, y0, z0), (x1, y1, z1) = lo, hi
        x0, x1, y0, y1, z0, z1 = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1), min(z0, z1), max(z0, z1)
        self.add(mat, [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
                       (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)],
                 [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])

    def cyl(self, mat, a, b, r, r2=None, segs=8, caps=True):
        a, b = Vector(a), Vector(b)
        r2 = r if r2 is None else r2
        ax = (b - a).normalized()
        u = ax.orthogonal().normalized()
        w = ax.cross(u)
        ring = [(math.cos(2 * math.pi * i / segs), math.sin(2 * math.pi * i / segs)) for i in range(segs)]
        verts = [(a + (u * c + w * s) * r)[:] for c, s in ring] + [(b + (u * c + w * s) * r2)[:] for c, s in ring]
        faces = [(i, (i + 1) % segs, segs + (i + 1) % segs, segs + i) for i in range(segs)]
        if caps:
            faces += [tuple(reversed(range(segs))), tuple(range(segs, 2 * segs))]
        self.add(mat, verts, faces)

    def poly(self, mat, pts):
        self.add(mat, pts, [tuple(range(len(pts)))])

    def face_xz(self, mat, pts, y):
        """Polygon given in (x, z), on the plane y; counter-clockwise seen from the front (-Y)."""
        self.add(mat, [(x, y, z) for x, z in pts], [tuple(range(len(pts)))])

    def prism_xz(self, mat, pts, y0, y1, caps=(True, True)):
        n = len(pts)
        verts = [(x, y0, z) for x, z in pts] + [(x, y1, z) for x, z in pts]
        faces = [(i, n + i, n + (i + 1) % n, (i + 1) % n) for i in range(n)]
        if caps[0]:
            faces.append(tuple(range(n)))
        if caps[1]:
            faces.append(tuple(reversed(range(n, 2 * n))))
        self.add(mat, verts, faces)

    def ring_xz(self, mat, outer, inner, yf, yb, skip_bottom=False):
        """Frame between two outlines with the same point count: front face at yf, both sides back to yb."""
        n = len(outer)
        for i in range(n):
            if skip_bottom and i == 0:
                continue
            j = (i + 1) % n
            (ox0, oz0), (ox1, oz1), (ix0, iz0), (ix1, iz1) = outer[i], outer[j], inner[i], inner[j]
            self.add(mat, [(ox0, yf, oz0), (ox1, yf, oz1), (ix1, yf, iz1), (ix0, yf, iz0),
                           (ox0, yb, oz0), (ox1, yb, oz1), (ix1, yb, iz1), (ix0, yb, iz0)],
                     [(0, 1, 2, 3), (0, 4, 5, 1), (3, 2, 6, 7)])

    def hip_roof(self, mat, x0, x1, y0, y1, z0, z1, inset=0.0):
        """Ridge along X at mid depth, pulled in by `inset` at both ends (0 = gable roof, open ends closed)."""
        ym = (y0 + y1) / 2
        self.add(mat, [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0 + inset, ym, z1), (x1 - inset, ym, z1)],
                 [(0, 1, 5, 4), (2, 3, 4, 5), (1, 2, 5), (3, 0, 4)])

    def frustum(self, mat, cx, cy, z0, z1, h0, h1):
        self.add(mat, [(cx - h0, cy - h0, z0), (cx + h0, cy - h0, z0), (cx + h0, cy + h0, z0), (cx - h0, cy + h0, z0),
                       (cx - h1, cy - h1, z1), (cx + h1, cy - h1, z1), (cx + h1, cy + h1, z1), (cx - h1, cy + h1, z1)],
                 [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)])

    def tris(self):
        return sum(len(f) - 2 for f in self.f)

    def build(self, col, loc=(0, 0, 0), smooth=False):
        me = bpy.data.meshes.new(self.name)
        me.from_pydata(self.v, [], self.f)
        for m in self.mats:
            me.materials.append(MAT(m))
        me.polygons.foreach_set("material_index", self.mi)
        if smooth:
            me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        me.update()
        ob = bpy.data.objects.new(self.name, me)
        ob.location = loc
        col.objects.link(ob)
        return ob


def instance(ob, col, loc, rz=0.0, scale=1.0, name=None):
    """Linked duplicate: shares the mesh, so Cycles instances it."""
    o = bpy.data.objects.new(name or ob.name, ob.data)
    o.location, o.rotation_euler, o.scale = loc, (0, 0, math.radians(rz)), (scale,) * 3
    col.objects.link(o)
    return o


def new_collection(name):
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    return col


# --------------------------------------------------------------------------
# Materials: real surfaces for the set. Each keeps a flat colour for the game model.
# --------------------------------------------------------------------------

def _set(sock, v):
    if isinstance(v, bpy.types.NodeSocket):
        sock.id_data.links.new(v, sock)
    elif isinstance(v, (tuple, list)) and len(v) == 3 and len(sock.default_value) == 4:
        sock.default_value = (*v, 1.0)
    else:
        sock.default_value = v


def node(nt, kind, _props=None, **inputs):
    n = nt.nodes.new(kind)
    for k, v in (_props or {}).items():
        setattr(n, k, v)
    for k, v in inputs.items():
        _set(n.inputs[k.replace("_", " ")], v)
    return n


def mix(nt, fac, a, b, blend="MIX"):
    n = nt.nodes.new("ShaderNodeMix")
    n.data_type, n.blend_type = "RGBA", blend
    _set(n.inputs[0], fac)
    _set(n.inputs[6], a)
    _set(n.inputs[7], b)
    return n.outputs[2]


def world_uv(nt, mode="wall", scale=1.0):
    """Texture vector from world position: 'wall' = (x + y, z) for axis-aligned walls, 'floor' = (x, y)."""
    pos = node(nt, "ShaderNodeNewGeometry").outputs["Position"]
    if mode == "floor":
        return node(nt, "ShaderNodeVectorMath", {"operation": "SCALE"}, Vector=pos, Scale=scale).outputs[0]
    sep = node(nt, "ShaderNodeSeparateXYZ", Vector=pos)
    s = node(nt, "ShaderNodeMath", {"operation": "ADD"})
    _set(s.inputs[0], sep.outputs["X"])
    _set(s.inputs[1], sep.outputs["Y"])
    comb = node(nt, "ShaderNodeCombineXYZ", X=s.outputs[0], Y=sep.outputs["Z"])
    return node(nt, "ShaderNodeVectorMath", {"operation": "SCALE"}, Vector=comb.outputs[0], Scale=scale).outputs[0]


def base_mat(name, flat, rough=0.6, metal=0.0, emit=0.0):
    m = bpy.data.materials.new(name)
    m["flat"] = flat
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = srgb(flat)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if emit:
        bsdf.inputs["Emission Color"].default_value = srgb(flat)
        bsdf.inputs["Emission Strength"].default_value = emit
    m.diffuse_color = srgb(flat)
    return m, nt, bsdf


def bricks(nt, vec, c1, c2, mortar, width, row, gap, vary=0.35, vary_scale=0.12):
    tex = node(nt, "ShaderNodeTexBrick", Vector=vec, Color1=srgb(c1), Color2=srgb(c2), Mortar=srgb(mortar), Scale=1.0)
    tex.inputs["Mortar Size"].default_value = gap
    tex.inputs["Brick Width"].default_value = width
    tex.inputs["Row Height"].default_value = row
    blotch = node(nt, "ShaderNodeTexNoise", Vector=vec, Scale=vary_scale, Detail=3.0)
    return _darken(nt, tex.outputs["Color"], blotch.outputs[0], vary)


def _darken(nt, col, noise, amount):
    ramp = node(nt, "ShaderNodeMapRange", Value=noise)
    ramp.inputs["From Min"].default_value, ramp.inputs["From Max"].default_value = 0.3, 0.7
    ramp.inputs["To Min"].default_value, ramp.inputs["To Max"].default_value = 1.0 - amount, 1.0
    n = nt.nodes.new("ShaderNodeMix")
    n.data_type, n.blend_type = "RGBA", "MULTIPLY"
    n.inputs[0].default_value = 1.0
    _set(n.inputs[6], col)
    _set(n.inputs[7], ramp.outputs[0])
    return n.outputs[2]


def _m_brick():
    m, nt, b = base_mat("brick", "#8C4632", 0.85)
    _set(b.inputs["Base Color"], bricks(nt, world_uv(nt), "#964B34", "#7C3A2A", "#B4A088", 0.62, 0.21, 0.022))
    return m


def _m_stone():
    m, nt, b = base_mat("stone", "#D8C8A4", 0.8)
    _set(b.inputs["Base Color"], bricks(nt, world_uv(nt), "#DCCDAA", "#D2C19C", "#B9A684", 1.6, 0.55, 0.012, 0.22, 0.3))
    return m


def _m_slate():
    m, nt, b = base_mat("slate", "#3F4957", 0.42)
    _set(b.inputs["Base Color"], bricks(nt, world_uv(nt), "#434E5D", "#39424F", "#252B34", 0.5, 0.32, 0.03, 0.3, 0.2))
    return m


def _m_paving():
    m, nt, b = base_mat("paving", "#B9B6AE", 0.75)
    _set(b.inputs["Base Color"], bricks(nt, world_uv(nt, "floor"), "#C2BFB7", "#B3B0A8", "#8F8C85", 1.3, 0.65, 0.012,
                                        0.2, 0.06))
    return m


def _m_platform():
    m, nt, b = base_mat("platform", "#9D9C97", 0.7)
    _set(b.inputs["Base Color"], bricks(nt, world_uv(nt, "floor"), "#A6A5A0", "#96958F", "#6F6E69", 0.6, 0.3, 0.02,
                                        0.3, 0.25))
    return m


def _m_water():
    m, nt, b = base_mat("water", "#28474A", 0.05)
    b.inputs["Base Color"].default_value = (0.012, 0.035, 0.04, 1)
    vec = world_uv(nt, "floor")
    ripple = node(nt, "ShaderNodeTexNoise", Vector=vec, Scale=0.55, Detail=2.0)
    bump = node(nt, "ShaderNodeBump", Strength=0.18, Height=ripple.outputs[0])
    _set(b.inputs["Normal"], bump.outputs[0])
    return m


def _m_ballast():
    m, nt, b = base_mat("ballast", "#5B544C", 0.95)
    grit = node(nt, "ShaderNodeTexNoise", Vector=world_uv(nt, "floor"), Scale=9.0, Detail=2.0)
    _set(b.inputs["Base Color"], mix(nt, grit.outputs[0], srgb("#3E3933")[:3], srgb("#7C736A")[:3]))
    return m


def _obj_angle(nt, per_turn):
    """(x along the hall, distance around the barrel) from object coordinates; the barrel axis is local X."""
    co = node(nt, "ShaderNodeTexCoord").outputs["Object"]
    sep = node(nt, "ShaderNodeSeparateXYZ", Vector=co)
    ang = node(nt, "ShaderNodeMath", {"operation": "ARCTAN2"})
    _set(ang.inputs[0], sep.outputs["Z"])
    _set(ang.inputs[1], sep.outputs["Y"])
    v = node(nt, "ShaderNodeMath", {"operation": "MULTIPLY"})
    _set(v.inputs[0], ang.outputs[0])
    v.inputs[1].default_value = per_turn / math.pi
    return sep.outputs["X"], v.outputs[0], ang.outputs[0]


def _grid(nt, u, v, du, dv, wu, wv):
    """1 on the glazing bars of a du x dv grid, 0 on the panes."""
    def bar(val, step, width):
        f = node(nt, "ShaderNodeMath", {"operation": "FRACT"})
        d = node(nt, "ShaderNodeMath", {"operation": "DIVIDE"})
        _set(d.inputs[0], val)
        d.inputs[1].default_value = step
        _set(f.inputs[0], d.outputs[0])
        lt = node(nt, "ShaderNodeMath", {"operation": "LESS_THAN"})
        _set(lt.inputs[0], f.outputs[0])
        lt.inputs[1].default_value = width / step
        return lt.outputs[0]
    mx = node(nt, "ShaderNodeMath", {"operation": "MAXIMUM"})
    _set(mx.inputs[0], bar(u, du, wu))
    _set(mx.inputs[1], bar(v, dv, wv))
    return mx.outputs[0]


def _m_shed_skin():
    """Outside of the shed roof: glass in a pale grey-green iron lattice."""
    m, nt, b = base_mat("shed_skin", "#9DB5AE", 0.2, 0.6)
    u, v, _ = _obj_angle(nt, 34.0)
    bars = _grid(nt, u, v, 2.0, 1.7, 0.22, 0.2)
    _set(b.inputs["Base Color"], mix(nt, bars, srgb("#8FA9AB")[:3], srgb("#A7BBAD")[:3]))
    _set(b.inputs["Metallic"], mix(nt, bars, (0.75,) * 3, (0.1,) * 3))
    _set(b.inputs["Roughness"], mix(nt, bars, (0.16,) * 3, (0.6,) * 3))
    return m


def _m_hall_skin():
    """Inside of the shed roof: boarded, with glazed strips along the crown and both flanks that let the sun in."""
    m, nt, b = base_mat("hall_skin", "#B9B5A6", 0.8)
    u, v, ang = _obj_angle(nt, 34.0)
    deg = node(nt, "ShaderNodeMath", {"operation": "MULTIPLY"})
    _set(deg.inputs[0], ang)
    deg.inputs[1].default_value = 180 / math.pi

    def band(lo, hi):
        a = node(nt, "ShaderNodeMath", {"operation": "GREATER_THAN"})
        _set(a.inputs[0], deg.outputs[0])
        a.inputs[1].default_value = lo
        c = node(nt, "ShaderNodeMath", {"operation": "LESS_THAN"})
        _set(c.inputs[0], deg.outputs[0])
        c.inputs[1].default_value = hi
        mul = node(nt, "ShaderNodeMath", {"operation": "MULTIPLY"})
        _set(mul.inputs[0], a.outputs[0])
        _set(mul.inputs[1], c.outputs[0])
        return mul.outputs[0]

    glazed = None
    for lo, hi in HALL_GLASS:
        g = band(lo, hi)
        if glazed is None:
            glazed = g
        else:
            add = node(nt, "ShaderNodeMath", {"operation": "MAXIMUM"})
            _set(add.inputs[0], glazed)
            _set(add.inputs[1], g)
            glazed = add.outputs[0]
    bars = _grid(nt, u, v, 2.0, 1.1, 0.12, 0.09)
    planks = _grid(nt, u, v, 400.0, 0.45, 0.0, 0.03)
    _set(b.inputs["Base Color"], mix(nt, planks, srgb("#B4AF9F")[:3], srgb("#8A8678")[:3]))
    clear = node(nt, "ShaderNodeBsdfTransparent", Color=(0.86, 0.93, 0.92, 1))
    milky = node(nt, "ShaderNodeEmission", Color=(0.8, 0.9, 0.95, 1), Strength=1.2)
    pane = nt.nodes.new("ShaderNodeMixShader")
    pane.inputs[0].default_value = 0.12
    nt.links.new(clear.outputs[0], pane.inputs[1])
    nt.links.new(milky.outputs[0], pane.inputs[2])
    iron = node(nt, "ShaderNodeBsdfDiffuse", Color=srgb("#8FA596"))
    glass = nt.nodes.new("ShaderNodeMixShader")
    _set(glass.inputs[0], bars)
    nt.links.new(pane.outputs[0], glass.inputs[1])
    nt.links.new(iron.outputs[0], glass.inputs[2])
    out = nt.nodes.new("ShaderNodeMixShader")
    _set(out.inputs[0], glazed)
    nt.links.new(b.outputs[0], out.inputs[1])
    nt.links.new(glass.outputs[0], out.inputs[2])
    nt.links.new(out.outputs[0], next(n for n in nt.nodes if n.bl_idname == "ShaderNodeOutputMaterial").inputs[0])
    return m


def _m_glass():
    """Window pane: a dark mirror for the sky."""
    m, nt, b = base_mat("glass", "#1C2630", 0.07, 0.9)
    b.inputs["Base Color"].default_value = (0.11, 0.14, 0.18, 1)
    return m


def _m_clear_glass():
    m, nt, b = base_mat("clear_glass", "#BFD6DA", 0.05)
    clear = node(nt, "ShaderNodeBsdfTransparent", Color=(0.9, 0.96, 0.96, 1))
    gloss = node(nt, "ShaderNodeBsdfGlossy", Color=(1, 1, 1, 1), Roughness=0.03)
    fres = node(nt, "ShaderNodeFresnel", IOR=1.5)
    ms = nt.nodes.new("ShaderNodeMixShader")
    _set(ms.inputs[0], fres.outputs[0])
    nt.links.new(clear.outputs[0], ms.inputs[1])
    nt.links.new(gloss.outputs[0], ms.inputs[2])
    nt.links.new(ms.outputs[0], next(n for n in nt.nodes if n.bl_idname == "ShaderNodeOutputMaterial").inputs[0])
    return m


def _m_train_shell(name, flat, rough=0.28):
    """Car body: paint outside, a dark lining on the inside of the same shell."""
    def make():
        m, nt, b = base_mat(name, flat, rough)
        back = node(nt, "ShaderNodeNewGeometry").outputs["Backfacing"]
        _set(b.inputs["Base Color"], mix(nt, back, srgb(flat)[:3], srgb("#3A3D42")[:3]))
        b.inputs["Coat Weight"].default_value = 0.3
        return m
    return make


def _m_shaft():
    """Additive veil of sunlit haze; only the camera sees it."""
    m = bpy.data.materials.new("shaft")
    m["flat"] = "#FFFFFF"
    nt = m.node_tree
    nt.nodes.clear()
    uv = node(nt, "ShaderNodeTexCoord").outputs["UV"]
    sep = node(nt, "ShaderNodeSeparateXYZ", Vector=uv)
    # u: across the strip (soft edges), v: 1 at the glass, 0 at the floor
    edge = node(nt, "ShaderNodeMath", {"operation": "PINGPONG"})
    _set(edge.inputs[0], sep.outputs["X"])
    edge.inputs[1].default_value = 0.25
    soft = node(nt, "ShaderNodeMapRange", {"interpolation_type": "SMOOTHSTEP"}, Value=edge.outputs[0])
    soft.inputs["From Min"].default_value, soft.inputs["From Max"].default_value = 0.03, 0.2
    fade = node(nt, "ShaderNodeMapRange", Value=sep.outputs["Y"])
    fade.inputs["From Min"].default_value, fade.inputs["From Max"].default_value = 0.0, 1.0
    fade.inputs["To Min"].default_value, fade.inputs["To Max"].default_value = 0.35, 1.0
    dust = node(nt, "ShaderNodeTexNoise", Vector=node(nt, "ShaderNodeNewGeometry").outputs["Position"], Scale=0.35,
                Detail=2.0)
    k = node(nt, "ShaderNodeMath", {"operation": "MULTIPLY"})
    _set(k.inputs[0], soft.outputs[0])
    _set(k.inputs[1], fade.outputs[0])
    k2 = node(nt, "ShaderNodeMath", {"operation": "MULTIPLY"})
    _set(k2.inputs[0], k.outputs[0])
    _set(k2.inputs[1], dust.outputs[0])
    near = node(nt, "ShaderNodeMapRange", {"interpolation_type": "SMOOTHSTEP"},
                Value=node(nt, "ShaderNodeCameraData").outputs["View Distance"])
    near.inputs["From Min"].default_value, near.inputs["From Max"].default_value = 5.0, 18.0
    near.inputs["To Min"].default_value, near.inputs["To Max"].default_value = 0.0, SHAFT_STRENGTH
    k3 = node(nt, "ShaderNodeMath", {"operation": "MULTIPLY"})
    _set(k3.inputs[0], k2.outputs[0])
    _set(k3.inputs[1], near.outputs[0])
    emit = node(nt, "ShaderNodeEmission", Color=(1.0, 0.86, 0.62, 1), Strength=k3.outputs[0])
    clear = node(nt, "ShaderNodeBsdfTransparent")
    add = nt.nodes.new("ShaderNodeAddShader")
    nt.links.new(emit.outputs[0], add.inputs[0])
    nt.links.new(clear.outputs[0], add.inputs[1])
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(add.outputs[0], out.inputs[0])
    return m


HALL_GLASS = [(40.0, 66.0), (82.0, 98.0), (114.0, 140.0)]  # glazed strips of the hall roof, degrees around the arch
SHAFT_STRENGTH = 0.5

# name -> (flat colour, roughness, metallic, emission) or a factory
MATERIALS = {
    "brick": _m_brick, "stone": _m_stone, "slate": _m_slate, "paving": _m_paving, "platform": _m_platform,
    "water": _m_water, "ballast": _m_ballast, "shed_skin": _m_shed_skin, "hall_skin": _m_hall_skin,
    "glass": _m_glass, "clear_glass": _m_clear_glass, "shaft": _m_shaft,
    "train_yellow": _m_train_shell("train_yellow", "#F6CC14"),
    "frame": ("#E9E2D0", 0.6, 0.0, 0.0),          # painted window bars
    "gold": ("#E2AE3C", 0.3, 1.0, 0.0),
    "dial": ("#1B2A4A", 0.4, 0.0, 0.0),
    "arms_red": ("#9C2424", 0.5, 0.0, 0.0),
    "iron": ("#A9BDAF", 0.55, 0.2, 0.0),          # pale grey-green ironwork
    "iron_dark": ("#3C4347", 0.5, 0.6, 0.0),      # tie rods, rails
    "hall_dark": ("#2B2622", 0.9, 0.0, 0.0),
    "hall_glow": ("#FFC98A", 0.9, 0.0, 1.4),
    "asphalt": ("#55575A", 0.9, 0.0, 0.0),
    "concrete": ("#8E8C86", 0.85, 0.0, 0.0),
    "quay": ("#8A8378", 0.85, 0.0, 0.0),
    "steel": ("#B9BEC2", 0.35, 0.9, 0.0),
    "rail": ("#6E6A66", 0.3, 0.9, 0.0),
    "sleeper": ("#4A433C", 0.9, 0.0, 0.0),
    "white_line": ("#ECEBE4", 0.6, 0.0, 0.0),
    "tactile": ("#C9C7BE", 0.8, 0.0, 0.0),
    "train_blue": ("#1D3F8C", 0.3, 0.0, 0.0),
    "train_paint": ("#F6CC14", 0.3, 0.0, 0.0),
    "train_grey": ("#8D9296", 0.5, 0.0, 0.0),
    "train_dark": ("#26282C", 0.6, 0.0, 0.0),
    "train_floor": ("#4A4D52", 0.7, 0.0, 0.0),
    "lamp_warm": ("#FFE2B0", 0.5, 0.0, 9.0),
    "lamp_white": ("#FFFFFF", 0.5, 0.0, 14.0),
    "amber": ("#FF9A1F", 0.5, 0.0, 3.0),
    "sign_blue": ("#1F4FA8", 0.45, 0.0, 0.15),
    "sign_white": ("#F4F4F0", 0.5, 0.0, 0.5),
    "clock_face": ("#F6F5EE", 0.5, 0.0, 0.35),
    "clock_black": ("#16181A", 0.5, 0.0, 0.0),
    "clock_red": ("#D92B20", 0.5, 0.0, 0.0),
    "bench_wood": ("#8A5A32", 0.6, 0.0, 0.0),
    "tram_white": ("#F2F3F1", 0.3, 0.0, 0.0),
    "tram_blue": ("#1E55B3", 0.35, 0.0, 0.0),
    "bike_black": ("#1D1E20", 0.45, 0.3, 0.0),
    "bike_red": ("#B3352B", 0.45, 0.2, 0.0),
    "bike_green": ("#3D7F6A", 0.45, 0.2, 0.0),
    "bike_cream": ("#D9D2BC", 0.45, 0.2, 0.0),
    "tyre": ("#141414", 0.8, 0.0, 0.0),
    "town_a": ("#9A6F56", 0.9, 0.0, 0.0),
    "town_b": ("#B59B7C", 0.9, 0.0, 0.0),
    "town_c": ("#6F5A50", 0.9, 0.0, 0.0),
    "town_roof": ("#4A4744", 0.8, 0.0, 0.0),
    "boat_white": ("#EEF0EE", 0.35, 0.0, 0.0),
    "boat_blue": ("#22508F", 0.4, 0.0, 0.0),
}


def MAT(name):
    m = bpy.data.materials.get(name)
    if m:
        return m
    spec = MATERIALS[name]
    if callable(spec):
        m = spec()
        m.name = name
        return m
    return base_mat(name, *spec)[0]


# --------------------------------------------------------------------------
# Facade vocabulary. Local frame of a wall: x along it, z up, the wall is the plane y = 0, outside is -y.
# --------------------------------------------------------------------------

def arch_pts(x0, x1, z0, zs, n=ARC):
    """Round-arched outline in (x, z): bottom left, bottom right, then over the arc from right to left."""
    r, cx = (x1 - x0) / 2, (x0 + x1) / 2
    return [(x0, z0), (x1, z0)] + [(cx + r * math.cos(math.pi * i / n), zs + r * math.sin(math.pi * i / n))
                                   for i in range(n + 1)]


def circle_pts(cx, cz, r, n=20):
    return [(cx + r * math.cos(2 * math.pi * i / n), cz + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def arch_window(mb, cx, z0, w, h, f=0.3, proud=0.15, bars=1, sill=True, n=ARC):
    r = w / 2
    zs = z0 + h - r
    inner, outer = arch_pts(cx - r, cx + r, z0, zs, n), arch_pts(cx - r - f, cx + r + f, z0, zs, n)
    mb.face_xz("glass", inner, -0.03)
    mb.ring_xz("stone", outer, inner, -proud, 0.0, skip_bottom=True)
    if sill:
        mb.box("stone", (cx - r - f - 0.12, -proud - 0.1, z0 - 0.32), (cx + r + f + 0.12, 0, z0))
    mb.box("stone", (cx - 0.24, -proud - 0.07, zs + r - 0.05), (cx + 0.24, 0, zs + r + f + 0.28))
    if bars:
        mb.box("frame", (cx - r, -0.08, zs - 0.06), (cx + r, -0.03, zs + 0.06))
        for k in range(bars):
            x = cx - r + w * (k + 1) / (bars + 1)
            mb.box("frame", (x - 0.05, -0.08, z0), (x + 0.05, -0.03, zs + (r if bars == 1 else 0)))


def rect_window(mb, cx, z0, w, h, f=0.26, proud=0.15, hood=True):
    inner = [(cx - w / 2, z0), (cx + w / 2, z0), (cx + w / 2, z0 + h), (cx - w / 2, z0 + h)]
    outer = [(cx - w / 2 - f, z0), (cx + w / 2 + f, z0), (cx + w / 2 + f, z0 + h + f), (cx - w / 2 - f, z0 + h + f)]
    mb.face_xz("glass", inner, -0.03)
    mb.ring_xz("stone", outer, inner, -proud, 0.0, skip_bottom=True)
    mb.box("stone", (cx - w / 2 - f - 0.12, -proud - 0.1, z0 - 0.3), (cx + w / 2 + f + 0.12, 0, z0))
    if hood:
        mb.box("stone", (cx - w / 2 - f - 0.2, -proud - 0.18, z0 + h + f), (cx + w / 2 + f + 0.2, 0, z0 + h + f + 0.3))
    mb.box("frame", (cx - 0.05, -0.08, z0), (cx + 0.05, -0.03, z0 + h))
    mb.box("frame", (cx - w / 2, -0.08, z0 + h * 0.62 - 0.05), (cx + w / 2, -0.03, z0 + h * 0.62 + 0.05))


def band(mb, x0, x1, z0, z1, out=0.15, mat="stone"):
    mb.box(mat, (x0, -out, z0), (x1, 0.05, z1))


def pilaster(mb, x, z0, z1, w=0.7, out=0.22):
    mb.box("brick", (x - w / 2, -out, z0), (x + w / 2, 0.05, z1))
    mb.box("stone", (x - w / 2 - 0.1, -out - 0.08, z0), (x + w / 2 + 0.1, 0.05, z0 + 0.5))
    mb.box("stone", (x - w / 2 - 0.1, -out - 0.1, z1 - 0.45), (x + w / 2 + 0.1, 0.05, z1))


def arcade_bay(mb, mat, xa, xb, xo0, xo1, z0, zs, zt, depth, n=ARC, lining=None):
    """One bay of wall (xa..xb, z0..zt) pierced by a round-arched opening xo0..xo1 springing at zs."""
    r, cx = (xo1 - xo0) / 2, (xo0 + xo1) / 2
    arc = [(cx + r * math.cos(math.pi * i / n), zs + r * math.sin(math.pi * i / n)) for i in range(n + 1)]
    top = [(xb - (xb - xa) * i / n, zt) for i in range(n + 1)]
    P = lambda p: (p[0], 0.0, p[1])  # noqa: E731
    mb.add(mat, [P((xo1, z0)), P((xb, z0)), P((xb, zs)), P((xo1, zs))], [(0, 1, 2, 3)])
    mb.add(mat, [P((xa, z0)), P((xo0, z0)), P((xo0, zs)), P((xa, zs))], [(0, 1, 2, 3)])
    mb.add(mat, [P((xo1, zs)), P((xb, zs)), P((xb, zt))], [(0, 1, 2)])
    mb.add(mat, [P((xa, zs)), P((xo0, zs)), P((xa, zt))], [(0, 1, 2)])
    for i in range(n):
        mb.add(mat, [P(arc[i]), P(top[i]), P(top[i + 1]), P(arc[i + 1])], [(0, 1, 2, 3)])
    loop = [(xo1, z0)] + arc + [(xo0, z0)]
    for a, b in zip(loop, loop[1:]):
        mb.add(lining or mat, [(a[0], 0, a[1]), (b[0], 0, b[1]), (b[0], depth, b[1]), (a[0], depth, a[1])],
               [(0, 1, 2, 3)])
    mb.ring_xz("stone", arch_pts(xo0 - 0.4, xo1 + 0.4, z0, zs, n), arch_pts(xo0, xo1, z0, zs, n), -0.14, 0.0,
               skip_bottom=True)
    mb.box("stone", (cx - 0.3, -0.24, zs + r - 0.05), (cx + 0.3, 0, zs + r + 0.75))


def stepped_gable(mb, cx, z0, steps, y0, y1, coping=0.28, pinnacles=True):
    """Brick stepped gable. steps = [(half width, top z), ...] from the outside in; stone copings on every step."""
    right = []
    z = z0
    for hw, zt in steps:
        right += [(cx + hw, z), (cx + hw, zt)]
        z = zt
    left = [(2 * cx - x, zz) for x, zz in reversed(right)]
    mb.prism_xz("brick", right + left, y0, y1)
    for i, (hw, zt) in enumerate(steps):
        nxt = steps[i + 1][0] if i + 1 < len(steps) else 0.0
        for sx in (-1, 1):
            mb.box("stone", (cx + sx * (hw + 0.12), y0 - 0.12, zt), (cx + sx * (nxt - 0.05), y1 + 0.12, zt + coping))
            if pinnacles and i + 1 < len(steps):
                mb.frustum("stone", cx + sx * (hw - 0.35), (y0 + y1) / 2, zt + coping, zt + coping + 1.5, 0.3, 0.04)


def dormer(mb, cx, y, z, w=1.5, h=1.9, depth=3.2):
    """Small gabled dormer; its stone front stands at local y."""
    mb.box("stone", (cx - w / 2, y, z), (cx + w / 2, y + depth, z + h))
    mb.face_xz("glass", [(cx - w / 2 + 0.25, z + 0.3), (cx + w / 2 - 0.25, z + 0.3), (cx + w / 2 - 0.25, z + h - 0.2),
                         (cx - w / 2 + 0.25, z + h - 0.2)], y - 0.02)
    e = 0.22
    mb.prism_xz("slate", [(cx - w / 2 - e, z + h), (cx + w / 2 + e, z + h), (cx, z + h + w * 0.62)], y - e, y + depth)
    mb.face_xz("stone", [(cx - w / 2, z + h), (cx + w / 2, z + h), (cx, z + h + w * 0.5)], y - 0.03)


def chimney(mb, cx, cy, z0, z1, w=1.3, d=0.95):
    mb.box("brick", (cx - w / 2, cy - d / 2, z0), (cx + w / 2, cy + d / 2, z1))
    mb.box("stone", (cx - w / 2 - 0.12, cy - d / 2 - 0.12, z1), (cx + w / 2 + 0.12, cy + d / 2 + 0.12, z1 + 0.3))
    mb.box("brick", (cx - w / 2 + 0.2, cy - d / 2 + 0.2, z1 + 0.3), (cx + w / 2 - 0.2, cy + d / 2 - 0.2, z1 + 0.8))


def quoins(mb, x, sx, z0, z1, step=1.2):
    """Stone blocks up a corner at local x; sx = which way the wall runs from the corner."""
    k, z = 0, z0
    while z + step * 0.75 <= z1 + 1e-6:
        ln = 1.15 if k % 2 == 0 else 0.65
        mb.box("stone", (x - sx * 0.09, -0.09, z), (x + sx * ln, 0.05, z + step * 0.75))
        k += 1
        z += step * 0.75


def dial(mb, cx, cz, R, kind):
    """Tower dial: 'clock' (two hands, twelve marks) or 'wind' (one arrow, sixteen points)."""
    n = 28
    mb.ring_xz("stone", circle_pts(cx, cz, R + 0.5, n), circle_pts(cx, cz, R, n), -0.3, 0.0)
    mb.ring_xz("gold", circle_pts(cx, cz, R, n), circle_pts(cx, cz, R - 0.14, n), -0.2, -0.1)
    mb.face_xz("dial", circle_pts(cx, cz, R, n), -0.1)

    def spoke(angle, r0, r1, w, y=-0.16, mat="gold"):
        with mb.at(m=Matrix.Translation((cx, 0, cz)) @ Matrix.Rotation(math.radians(angle), 4, "Y")):
            mb.box(mat, (-w / 2, y, r0), (w / 2, y + 0.05, r1))

    if kind == "clock":
        for k in range(12):
            spoke(k * 30, R * 0.66, R * 0.9, R * (0.13 if k % 3 == 0 else 0.08))
        spoke(145, -R * 0.12, R * 0.5, R * 0.1, -0.22)   # ten to five
        spoke(300, -R * 0.15, R * 0.8, R * 0.07, -0.25)
    else:
        for k in range(16):
            spoke(k * 22.5, R * (0.62 if k % 4 == 0 else 0.76), R * 0.9, R * (0.12 if k % 4 == 0 else 0.06))
        spoke(250, -R * 0.45, R * 0.72, R * 0.08, -0.22)  # wind from the west-south-west
        with mb.at(m=Matrix.Translation((cx, 0, cz)) @ Matrix.Rotation(math.radians(250), 4, "Y")):
            mb.prism_xz("gold", [(-R * 0.14, R * 0.56), (R * 0.14, R * 0.56), (0, R * 0.84)], -0.27, -0.22)
    mb.face_xz("gold", circle_pts(cx, cz, R * 0.09, 10), -0.28)


# --------------------------------------------------------------------------
# The station front (P.J.H. Cuypers, 1889), as it stands today
# --------------------------------------------------------------------------

Y_TOWER, Y_CENTRE, Y_WING, Y_PAV, Y_BACK = 0.0, 1.5, 4.0, 1.5, 21.0
X_CENTRE, X_TOWER, X_WING, X_END = 16.0, 25.0, 118.0, 152.0
ARCADE = [-11.2, -5.6, 0.0, 5.6, 11.2]  # centres of the five entrance arches
SHED_X, SHED_SPAN, SHED_SPRING, SHED_RISE = 100.0, 45.0, 6.0, 22.0


def wing_bay(mb, cx, floors=2):
    arch_window(mb, cx, 1.75, 2.5, 4.8)
    rect_window(mb, cx, 8.7, 2.1, 3.6)
    if floors == 3:
        for dx in (-0.78, 0.78):
            arch_window(mb, cx + dx, 13.75, 1.15, 2.6, f=0.2, bars=0)


def build_centre(mb):
    with mb.at((0, Y_CENTRE, 0)):
        # ground floor: the entrance arcade, a lit hall behind it
        for cx in ARCADE:
            arcade_bay(mb, "brick", cx - 2.8, cx + 2.8, cx - 1.95, cx + 1.95, 0.0, 4.5, 8.0, 1.1, lining="stone")
        for sx in (-1, 1):
            mb.box("brick", (sx * 14.0, 0, 0), (sx * X_CENTRE, 1.1, 8.0))
            mb.box("stone", (sx * 14.0, -0.15, 0), (sx * X_CENTRE, 0.05, 1.2))
        for cx in [a + 2.8 for a in ARCADE[:-1]] + [-14.0, 14.0]:
            mb.box("stone", (cx - 0.55, -0.3, 0), (cx + 0.55, 0.05, 1.2))
            mb.box("stone", (cx - 0.45, -0.22, 4.2), (cx + 0.45, 0.05, 4.7))
            mb.face_xz("stone", circle_pts(cx, 6.6, 0.55, 12), -0.06)
        mb.box("hall_dark", (-X_CENTRE, 1.1, 0.0), (X_CENTRE, 12.0, 0.03))
        mb.box("hall_dark", (-X_CENTRE, 12.0, 0.0), (X_CENTRE, Y_BACK - Y_CENTRE, 8.0))
        mb.box("hall_glow", (-13.0, 11.9, 0.4), (13.0, 12.0, 5.2))
        # upper storey
        mb.box("brick", (-X_CENTRE, 0, 8.0), (X_CENTRE, Y_BACK - Y_CENTRE, 20.2))
        band(mb, -X_CENTRE - 0.2, X_CENTRE + 0.2, 8.0, 8.65, 0.32)
        for cx in (-7.6, 0.0, 7.6):
            arch_window(mb, cx, 9.7, 5.0, 8.9, f=0.45, proud=0.22, bars=2)
            mb.box("frame", (cx - 2.5, -0.08, 12.6), (cx + 2.5, -0.03, 12.74))
            mb.ring_xz("frame", circle_pts(cx, 16.5, 1.25, 16), circle_pts(cx, 16.5, 1.1, 16), -0.09, -0.03)
        for x in (-11.4, -3.8, 3.8, 11.4):
            mb.box("stone", (x - 0.55, -0.36, 8.65), (x + 0.55, 0.05, 19.2))
            mb.box("stone", (x - 0.7, -0.46, 18.5), (x + 0.7, 0.05, 19.2))
        for sx in (-1, 1):
            rect_window(mb, sx * 13.8, 10.2, 1.5, 3.0)
            mb.box("stone", (sx * 13.8 - 1.0, -0.14, 14.6), (sx * 13.8 + 1.0, 0.05, 17.2))
            mb.box("brick", (sx * 13.8 - 0.7, -0.17, 14.9), (sx * 13.8 + 0.7, 0.05, 16.9))
        band(mb, -X_CENTRE, X_CENTRE, 19.2, 19.65, 0.2)
        band(mb, -X_CENTRE - 0.3, X_CENTRE + 0.3, 19.65, 20.2, 0.6)
        # the shaped gable with the arms
        stepped_gable(mb, 0.0, 20.2, [(11.5, 22.8), (8.6, 25.4), (5.6, 28.0), (2.6, 30.2)], 0.0, 0.9)
        for sx in (-1, 1):
            mb.box("stone", (sx * 11.5, -0.1, 20.2), (sx * X_CENTRE, 0.5, 21.3))
            mb.frustum("stone", sx * 15.2, 0.2, 21.3, 23.4, 0.4, 0.05)
            mb.box("stone", (sx * 6.9 - 1.25, -0.16, 21.0), (sx * 6.9 + 1.25, 0.05, 24.4))   # relief panels
            mb.box("brick", (sx * 6.9 - 0.9, -0.2, 21.35), (sx * 6.9 + 0.9, 0.05, 24.05))
            mb.box("gold", (sx * 6.9 - 0.3, -0.26, 22.0), (sx * 6.9 + 0.3, 0.05, 23.4))
            mb.box("gold", (sx * 3.05 - 0.22, -0.4, 22.1), (sx * 3.05 + 0.22, 0.05, 25.3))    # supporters
        mb.box("stone", (-2.7, -0.28, 21.2), (2.7, 0.05, 27.2))
        shield = [(-1.5, 25.6), (-1.5, 23.4), (0.0, 21.8), (1.5, 23.4), (1.5, 25.6)]
        mb.prism_xz("gold", [(x * 1.14, 23.9 + (z - 23.9) * 1.1) for x, z in shield], -0.4, 0.0)
        mb.prism_xz("arms_red", shield, -0.48, 0.0)
        mb.box("clock_black", (-0.28, -0.52, 22.2), (0.28, 0.0, 25.4))
        mb.box("gold", (-1.2, -0.5, 25.9), (1.2, 0.0, 26.4))
        for x in (-1.0, -0.5, 0.0, 0.5, 1.0):
            mb.frustum("gold", x, -0.25, 26.4, 26.95 + 0.25 * (x == 0), 0.16, 0.05)
        mb.ring_xz("stone", circle_pts(0, 28.7, 1.0, 16), circle_pts(0, 28.7, 0.65, 16), -0.2, 0.0)
        mb.face_xz("glass", circle_pts(0, 28.7, 0.65, 16), -0.03)
        mb.prism_xz("stone", [(-3.1, 30.48), (3.1, 30.48), (0.0, 32.1)], -0.2, 1.1)
        mb.cyl("gold", (0, 0.45, 32.0), (0, 0.45, 33.6), 0.1, 0.03, segs=6)
        mb.cyl("gold", (0, 0.45, 32.9), (0, 0.45, 33.1), 0.3, 0.3, segs=8)
        # the roof behind it
        mb.hip_roof("slate", -X_CENTRE + 0.3, X_CENTRE - 0.3, 0.9, Y_BACK - Y_CENTRE, 20.2, 30.4, 9.5)
        for sx in (-1, 1):
            dormer(mb, sx * 13.6, 2.4, 21.6)
            chimney(mb, sx * 8.5, 12.5, 27.0, 33.0)
            mb.cyl("gold", (sx * 6.2, 9.7, 30.4), (sx * 6.2, 9.7, 32.2), 0.09, 0.02, segs=6)
    # the link behind the towers
    for sx in (-1, 1):
        mb.box("brick", (sx * X_CENTRE, 9.0, 0), (sx * X_TOWER, Y_BACK, 20.2))


def build_tower(mb, sx, kind):
    cx, h = sx * (X_CENTRE + X_TOWER) / 2, (X_TOWER - X_CENTRE) / 2
    cy = Y_TOWER + h
    mb.box("brick", (cx - h, Y_TOWER, 0), (cx + h, Y_TOWER + 2 * h, 30.0))
    for z0, z1, out in ((0, 1.2, 0.15), (8.0, 8.65, 0.2), (14.2, 14.75, 0.15), (19.65, 20.2, 0.25),
                        (21.4, 21.8, 0.12), (28.6, 29.1, 0.15), (29.5, 30.4, 0.55)):
        mb.box("stone", (cx - h - out, Y_TOWER - out, z0), (cx + h + out, Y_TOWER + 2 * h + out, z1))
    faces = [((cx, Y_TOWER, 0), 0.0), ((cx + sx * h, cy, 0), 90.0 * sx)]  # front, outer side
    for loc, rz in faces:
        with mb.at(loc, rz):
            arch_window(mb, 0, 1.75, 2.6, 5.2, bars=1)
            rect_window(mb, 0, 9.7, 2.2, 3.4)
            for dx in (-1.05, 1.05):
                arch_window(mb, dx, 15.5, 1.4, 3.6, f=0.22, bars=0)
            dial(mb, 0, 25.2, 2.7, kind)
            for s in (-1, 1):
                quoins(mb, s * h, -s, 1.2, 28.6)
    # corner turrets, balustrade, the steep slate cap
    for ax in (-1, 1):
        for ay in (-1, 1):
            p = (cx + ax * (h - 0.35), cy + ay * (h - 0.35))
            mb.cyl("stone", (*p, 28.6), (*p, 32.9), 0.85, segs=8)
            mb.cyl("stone", (*p, 32.9), (*p, 33.2), 1.0, segs=8)
            mb.cyl("slate", (*p, 33.2), (*p, 35.9), 0.95, 0.03, segs=8)
            mb.cyl("gold", (*p, 35.8), (*p, 36.6), 0.07, 0.02, segs=5)
    for a, b in (((cx - h, cy - h), (cx + h, cy - h + 0.25)), ((cx - h, cy + h - 0.25), (cx + h, cy + h)),
                 ((cx - h, cy - h), (cx - h + 0.25, cy + h)), ((cx + h - 0.25, cy - h), (cx + h, cy + h))):
        mb.box("stone", (*a, 30.4), (*b, 31.3))
    mb.frustum("slate", cx, cy, 30.4, 40.2, h - 0.5, 0.85)
    for rz in (0, 90, 180, 270):
        with mb.at((cx, cy, 0), rz):
            dormer(mb, 0, -(h - 1.55), 31.2, w=1.3, h=1.5, depth=1.6)
    mb.box("stone", (cx - 0.95, cy - 0.95, 40.2), (cx + 0.95, cy + 0.95, 40.6))
    mb.frustum("slate", cx, cy, 40.6, 42.6, 0.8, 0.06)
    mb.cyl("gold", (cx, cy, 42.4), (cx, cy, 45.0), 0.1, 0.02, segs=6)
    mb.cyl("gold", (cx, cy, 43.2), (cx, cy, 43.7), 0.32, 0.32, segs=8)


def build_wing(mb, sx):
    n, bw = 20, (X_WING - X_TOWER) / 20
    X = lambda x: sx * x  # noqa: E731
    lo, hi = sorted((X(X_TOWER), X(X_WING)))
    mb.box("brick", (lo, Y_WING, 0), (hi, Y_BACK - 1.0, 14.6))
    ris = (9, 12)  # the gabled centrepiece of the wing takes bays 9..11
    with mb.at((0, Y_WING, 0)):
        band(mb, lo, hi, 0, 1.15)
        band(mb, lo, hi, 7.1, 7.5)
        band(mb, lo, hi, 13.5, 14.1, 0.1)
        band(mb, lo, hi, 14.1, 14.65, 0.5)
        for k in range(n):
            if not ris[0] <= k < ris[1]:
                wing_bay(mb, X(X_TOWER + (k + 0.5) * bw))
        for k in range(n + 1):
            if not ris[0] < k < ris[1]:
                pilaster(mb, X(X_TOWER + k * bw), 1.15, 13.5)
        mb.hip_roof("slate", lo, hi, -0.5, Y_BACK - Y_WING - 0.5, 14.6, 22.4)
        for k in range(n):
            if k % 2 == 1 and not ris[0] - 1 <= k < ris[1] + 1:
                dormer(mb, X(X_TOWER + (k + 0.5) * bw), 1.0, 16.0)
        for k in (2, 6, 14, 18):
            chimney(mb, X(X_TOWER + k * bw), (Y_BACK - Y_WING - 1.0) / 2, 21.4, 25.4)
    # the centrepiece: three bays brought forward under a stepped gable
    c, hw = X(X_TOWER + (ris[0] + ris[1]) / 2 * bw), (ris[1] - ris[0]) * bw / 2
    with mb.at((c, Y_WING - 1.0, 0)):
        mb.box("brick", (-hw, 0, 0), (hw, 1.2, 14.6))
        band(mb, -hw, hw, 0, 1.15)
        band(mb, -hw, hw, 7.1, 7.5)
        band(mb, -hw - 0.2, hw + 0.2, 14.1, 14.65, 0.5)
        for dx in (-bw, 0, bw):
            wing_bay(mb, dx)
        for dx in (-hw, -bw / 2, bw / 2, hw):
            pilaster(mb, dx - 0.35 * (dx == hw) + 0.35 * (dx == -hw), 1.15, 14.1)
        stepped_gable(mb, 0.0, 14.65, [(hw, 16.6), (hw - 2.3, 18.7), (hw - 4.6, 20.8)], 0.0, 0.8)
        mb.ring_xz("stone", circle_pts(0, 17.3, 1.0, 14), circle_pts(0, 17.3, 0.7, 14), -0.18, 0.0)
        mb.face_xz("glass", circle_pts(0, 17.3, 0.7, 14), -0.03)
        mb.prism_xz("slate", [(-hw + 0.2, 14.65), (hw - 0.2, 14.65), (0, 21.0)], 0.8, 9.0, caps=(False, False))


def build_pavilion(mb, sx):
    X = lambda x: sx * x  # noqa: E731
    lo, hi = sorted((X(X_WING), X(X_END)))
    top = 17.7
    mb.box("brick", (lo, Y_PAV, 0), (hi, Y_BACK, top))
    bw, n = 4.6, 7
    c = X((X_WING + X_END) / 2)
    with mb.at((0, Y_PAV, 0)):
        band(mb, lo, hi, 0, 1.15)
        band(mb, lo, hi, 7.1, 7.5)
        band(mb, lo, hi, 12.75, 13.1)
        band(mb, lo, hi, 16.6, 17.15, 0.12)
        band(mb, lo - 0.3, hi + 0.3, 17.15, top, 0.55)
        for k in range(n):
            if abs(k - 3) > 1:
                wing_bay(mb, c + (k - 3) * bw, 3)
        for k in (-3.5, -2.5, 2.5, 3.5):
            pilaster(mb, c + k * bw + (0.4 if k < -3 else -0.4 if k > 3 else 0), 1.15, 16.6)
        quoins(mb, lo, 1, 1.15, 16.6)
        quoins(mb, hi, -1, 1.15, 16.6)
        mb.hip_roof("slate", lo - 0.4, hi + 0.4, -0.4, Y_BACK - Y_PAV + 0.4, top, 27.4, 11.5)
        for k in (-2.6, 2.6):
            dormer(mb, c + k * bw, 1.6, 19.4, w=1.7, h=2.1)
        for s in (-1, 1):
            chimney(mb, c + s * 7.5, (Y_BACK - Y_PAV) / 2, 26.0, 30.6)
            mb.cyl("gold", (c + s * 5.6, (Y_BACK - Y_PAV) / 2, 27.3), (c + s * 5.6, (Y_BACK - Y_PAV) / 2, 29.3), 0.09,
                   0.02, segs=6)
    hw = 1.5 * bw
    with mb.at((c, Y_PAV - 0.7, 0)):  # centrepiece
        mb.box("brick", (-hw, 0, 0), (hw, 0.9, top))
        band(mb, -hw, hw, 0, 1.15)
        band(mb, -hw, hw, 7.1, 7.5)
        band(mb, -hw, hw, 12.75, 13.1)
        band(mb, -hw - 0.2, hw + 0.2, 17.15, top, 0.55)
        for dx in (-bw, 0, bw):
            wing_bay(mb, dx, 3)
        for dx in (-hw + 0.35, -bw / 2, bw / 2, hw - 0.35):
            pilaster(mb, dx, 1.15, 17.15)
        stepped_gable(mb, 0.0, top, [(hw, 19.8), (hw - 2.2, 22.0), (hw - 4.4, 24.2)], 0.0, 0.8)
        mb.ring_xz("stone", circle_pts(0, 20.6, 1.1, 14), circle_pts(0, 20.6, 0.75, 14), -0.18, 0.0)
        mb.face_xz("glass", circle_pts(0, 20.6, 0.75, 14), -0.03)
        mb.prism_xz("slate", [(-hw + 0.2, top), (hw - 0.2, top), (0, 24.4)], 0.8, 9.5, caps=(False, False))
    # the end wall
    with mb.at((X(X_END), (Y_PAV + Y_BACK) / 2, 0), 90.0 * sx):
        d = (Y_BACK - Y_PAV) / 2
        band(mb, -d, d, 0, 1.15)
        band(mb, -d, d, 7.1, 7.5)
        band(mb, -d, d, 12.75, 13.1)
        band(mb, -d - 0.3, d + 0.3, 17.15, top, 0.55)
        for k in (-1.5, -0.5, 0.5, 1.5):
            wing_bay(mb, k * 4.4, 3)
        dormer(mb, 0, 1.6, 19.4, w=1.7, h=2.1)


def shed_profile(n=24, grow=0.0):
    """Half-ellipse of the barrel roof in (y, z) around its own origin (the spring line)."""
    return [((SHED_SPAN / 2 + grow) * math.cos(math.pi * i / n), (SHED_RISE + grow) * math.sin(math.pi * i / n))
            for i in range(n + 1)]


def build_shed_barrel(col, name="shed"):
    """One barrel span, origin on its axis at spring height. The second span is a linked duplicate."""
    mb = MB(name)
    prof, L = shed_profile(), SHED_X
    for (y0, z0), (y1, z1) in zip(prof, prof[1:]):
        mb.add("shed_skin", [(-L, y0, z0), (L, y0, z0), (L, y1, z1), (-L, y1, z1)], [(0, 1, 2, 3)])
    outer = shed_profile(grow=0.35)
    for k in range(-12, 13):  # iron ribs
        x = k * (2 * L / 24)
        for (y0, z0), (y1, z1) in zip(outer, outer[1:]):
            mb.add("iron", [(x - 0.3, y0, z0), (x + 0.3, y0, z0), (x + 0.3, y1, z1), (x - 0.3, y1, z1)], [(0, 1, 2, 3)])
    mb.box("iron", (-L, -1.6, SHED_RISE - 0.1), (L, 1.6, SHED_RISE + 1.0))  # ridge ventilator
    for s in (-1, 1):
        mb.box("iron", (-L, s * SHED_SPAN / 2 - 0.4, -SHED_SPRING), (L, s * SHED_SPAN / 2 + 0.4, 0.3))  # side walls
        end = [(y, z) for y, z in prof]
        mb.add("shed_skin", [(s * L, y, z) for y, z in end], [tuple(range(len(end)))])  # glazed end screen
        mb.box("shed_skin", (s * L - 0.05, -SHED_SPAN / 2, -SHED_SPRING), (s * L + 0.05, SHED_SPAN / 2, 0))
        for (y0, z0), (y1, z1) in zip(outer, outer[1:]):
            mb.add("iron", [(s * L - 0.5, y0, z0), (s * L + 0.5, y0, z0), (s * L + 0.5, y1, z1), (s * L - 0.5, y1, z1)],
                   [(0, 1, 2, 3)])
        for j in range(-4, 5):
            yy = j * SHED_SPAN / 10
            zz = SHED_RISE * math.sqrt(max(0.0, 1 - (yy / (SHED_SPAN / 2)) ** 2))
            mb.box("iron", (s * L - 0.12, yy - 0.15, -SHED_SPRING), (s * L + 0.12, yy + 0.15, zz))
    return mb.build(col, (0, Y_BACK + SHED_SPAN / 2, SHED_SPRING))


def build_station(col):
    """The whole exterior. Returns its objects (walls in one mesh, the two shed spans as instances)."""
    mb = MB("centraal_front")
    build_centre(mb)
    build_tower(mb, 1, "clock")   # east, on the right seen from the city: the clock
    build_tower(mb, -1, "wind")   # west: the wind dial
    for sx in (-1, 1):
        build_wing(mb, sx)
        build_pavilion(mb, sx)
    front = mb.build(col)
    shed = build_shed_barrel(col)
    shed2 = instance(shed, col, (0, Y_BACK + SHED_SPAN * 1.5, SHED_SPRING), name="shed_north")
    return [front, shed, shed2]


# --------------------------------------------------------------------------
# Stationsplein today: pale stone square, tram stop, bikes, the Open Havenfront and its bridges
# --------------------------------------------------------------------------

Y_QUAY_N, Y_QUAY_S, BRIDGE_HW, WATER_Z = -75.0, -125.0, 24.0, -1.4
TRAM_Y = (-58.6, -62.0)
SUN_DIR = Vector((-0.62, -0.70, 0.36)).normalized()  # towards the sun: low in the south-west


def loft_yz(mb, mat, a, xa, b, xb, cap_a=False, cap_b=False):
    """Skin between two outlines given in (y, z) at xa and xb (same point count)."""
    n = len(a)
    verts = [(xa, y, z) for y, z in a] + [(xb, y, z) for y, z in b]
    faces = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    if cap_a:
        faces.append(tuple(reversed(range(n))))
    if cap_b:
        faces.append(tuple(range(n, 2 * n)))
    mb.add(mat, verts, faces)


def build_bike(mb, frame_mat, lean=0.0):
    """One city bike in the builder's current frame: length along y, wheels on z = 0."""
    with mb.at(m=Matrix.Rotation(math.radians(lean), 4, "Y")):
        R, F, B, S, H = (0, -0.55, 0.34), (0, 0.55, 0.34), (0, -0.08, 0.3), (0, -0.25, 0.88), (0, 0.36, 0.95)
        for c in (R, F):
            pts = [(0, c[1] + 0.34 * math.cos(2 * math.pi * i / 10), c[2] + 0.34 * math.sin(2 * math.pi * i / 10))
                   for i in range(10)]
            for i in range(10):
                mb.cyl("tyre", pts[i], pts[(i + 1) % 10], 0.025, segs=4, caps=False)
        for a, b in ((B, S), (S, H), (B, H), (S, R), (B, R), (H, F), (H, (0, 0.34, 1.08))):
            mb.cyl(frame_mat, a, b, 0.022, segs=4, caps=False)
        mb.cyl(frame_mat, (-0.27, 0.3, 1.08), (0.27, 0.3, 1.08), 0.018, segs=4, caps=False)
        mb.box("tyre", (-0.08, -0.4, 0.88), (0.08, -0.14, 0.95))
        mb.box(frame_mat, (-0.07, -0.85, 0.7), (0.07, -0.45, 0.72))


def build_bike_rack(col, seed, n=12):
    rnd = random.Random(seed)
    mb = MB("bike_rack")
    mb.box("steel", (-0.2, -0.03, 0.72), (n * 0.5, 0.03, 0.78))
    for k in (0, n // 2, n):
        mb.box("steel", (k * 0.5 - 0.23, -0.03, 0), (k * 0.5 - 0.17, 0.03, 0.75))
    for k in range(n):
        if rnd.random() < 0.08:
            continue
        mat = rnd.choice(["bike_black"] * 5 + ["bike_red", "bike_green", "bike_cream"])
        side = 1 if k % 2 == 0 else -1
        with mb.at((k * 0.5 + rnd.uniform(-0.05, 0.05), side * 0.75, 0), 180.0 if side > 0 else 0.0):
            build_bike(mb, mat, rnd.uniform(-9, 9))
    return mb.build(col)


def build_lamp(col):
    mb = MB("lamp")
    mb.cyl("iron_dark", (0, 0, 0), (0, 0, 9.0), 0.11, 0.07, segs=8)
    mb.box("iron_dark", (-0.75, -0.14, 9.0), (0.75, 0.14, 9.12))
    return mb.build(col)


TRAM_PROFILE = [(-1.2, 0.3), (1.2, 0.3), (1.2, 2.7), (1.0, 3.2), (-1.0, 3.2), (-1.2, 2.7)]


def build_tram(col, name="tram"):
    """Low-floor articulated tram, white with a blue band. Along X, nose at +X, origin under the middle."""
    mb = MB(name)
    lens, gap = [7.0, 4.6, 7.0, 4.6, 7.0], 0.35
    x = -(sum(lens) + gap * 4) / 2
    x_start = x
    for i, ln in enumerate(lens):
        loft_yz(mb, "tram_white", TRAM_PROFILE, x, TRAM_PROFILE, x + ln, True, True)
        for s in (-1, 1):
            mb.box("tram_blue", (x, s * 1.2, 0.3), (x + ln, s * 1.215, 0.95))
            mb.box("glass", (x + 0.25, s * 1.2, 1.25), (x + ln - 0.25, s * 1.22, 2.5))
            mb.box("tram_blue", (x, s * 1.2, 2.62), (x + ln, s * 1.215, 2.74))
            for d in ((1.6,) if ln < 5 else (1.4, ln - 2.6)):
                mb.box("tram_white", (x + d, s * 1.2, 0.95), (x + d + 0.08, s * 1.228, 2.5))
                mb.box("tram_white", (x + d + 1.2, s * 1.2, 0.95), (x + d + 1.28, s * 1.228, 2.5))
        mb.box("train_dark", (x + 0.5, -1.05, 0.05), (x + ln - 0.5, 1.05, 0.3))
        mb.box("train_grey", (x + 0.8, -0.7, 3.2), (x + ln - 0.8, 0.7, 3.42))
        if i < len(lens) - 1:
            small = [(y * 0.9, 0.35 + (z - 0.3) * 0.93) for y, z in TRAM_PROFILE]
            loft_yz(mb, "train_dark", small, x + ln, small, x + ln + gap)
        x += ln + gap
    for s, xe in ((1, -x_start), (-1, x_start)):  # cabs
        nose = [(y * 0.72, 0.3 + (z - 0.3) * 0.62) for y, z in TRAM_PROFILE]
        loft_yz(mb, "tram_white", TRAM_PROFILE, xe, nose, xe + s * 1.5, False, True)
        mb.poly("glass", [(xe + s * 0.25, -1.02, 2.95), (xe + s * 0.25, 1.02, 2.95), (xe + s * 1.47, 0.78, 1.45),
                          (xe + s * 1.47, -0.78, 1.45)])
        mb.box("tram_blue", (xe + s * 1.2, -0.95, 0.3), (xe + s * 1.56, 0.95, 0.9))
        for yy in (-0.6, 0.6):
            mb.box("lamp_white" if s > 0 else "clock_red", (xe + s * 1.5, yy - 0.12, 1.0), (xe + s * 1.58, yy + 0.12, 1.14))
    mb.cyl("iron_dark", (2.0, 0, 3.42), (0.6, 0, 5.3), 0.04, segs=4)
    mb.cyl("iron_dark", (0.6, -0.7, 5.3), (0.6, 0.7, 5.3), 0.04, segs=4)
    return mb.build(col)


def build_boat(col):
    """Glass-topped canal cruise boat, along X, origin on the waterline."""
    mb = MB("cruise_boat")
    mid = [(-2.0, -0.3), (2.0, -0.3), (2.1, 0.75), (-2.1, 0.75)]
    tip = [(-0.3, 0.1), (0.3, 0.1), (0.4, 0.85), (-0.4, 0.85)]
    loft_yz(mb, "boat_white", mid, -7.0, mid, 6.0, True, False)
    loft_yz(mb, "boat_white", mid, 6.0, tip, 10.0, False, True)
    for s in (-1, 1):
        mb.box("boat_blue", (-7.0, s * 2.1, 0.3), (6.0, s * 2.13, 0.6))
    roof = [(-1.9, 0.75), (1.9, 0.75), (1.7, 1.75), (0.9, 2.05), (-0.9, 2.05), (-1.7, 1.75)]
    loft_yz(mb, "glass", roof, -6.0, roof, 5.0, True, True)
    for k in range(-6, 6):
        mb.box("boat_white", (k + 0.0, -1.93, 0.75), (k + 0.08, 1.93, 2.08))
    mb.box("boat_white", (5.0, -1.2, 0.75), (7.2, 1.2, 1.5))
    return mb.build(col)


def build_shelter(col):
    mb = MB("tram_shelter")
    mb.box("iron_dark", (-3.0, -0.9, 2.55), (3.0, 0.9, 2.65))
    for x in (-2.9, 2.9):
        mb.box("iron_dark", (x - 0.05, 0.75, 0), (x + 0.05, 0.85, 2.55))
    mb.box("clear_glass", (-2.9, 0.78, 0.25), (2.9, 0.82, 2.4))
    mb.box("clear_glass", (-2.92, -0.3, 0.25), (-2.88, 0.8, 2.4))
    mb.box("bench_wood", (-1.6, 0.3, 0.42), (1.6, 0.7, 0.48))
    return mb.build(col)


def build_plaza(col):
    mb = MB("plaza")
    # ground: the square, the two banks, the water between them
    mb.box("paving", (-600, Y_QUAY_N, -0.5), (600, 160, 0.0))
    mb.box("paving", (-600, -420, -0.5), (600, Y_QUAY_S, 0.0))
    mb.box("quay", (-600, Y_QUAY_N - 0.35, -3.0), (600, Y_QUAY_N + 0.02, 0.06))
    mb.box("quay", (-600, Y_QUAY_S - 0.02, -3.0), (600, Y_QUAY_S + 0.35, 0.06))
    mb.add("water", [(-600, Y_QUAY_S, WATER_Z), (600, Y_QUAY_S, WATER_Z), (600, Y_QUAY_N, WATER_Z),
                     (-600, Y_QUAY_N, WATER_Z)], [(0, 1, 2, 3)])
    for cx, hw in ((0.0, BRIDGE_HW), (-112.0, 9.0), (112.0, 9.0)):  # flat bridges
        mb.box("paving", (cx - hw, Y_QUAY_S, -0.7), (cx + hw, Y_QUAY_N, 0.0))
        for s in (-1, 1):
            mb.box("quay", (cx + s * hw - 0.25, Y_QUAY_S, -0.9), (cx + s * hw + 0.25, Y_QUAY_N, 0.25))
            mb.box("steel", (cx + s * hw - 0.04, Y_QUAY_S, 1.02), (cx + s * hw + 0.04, Y_QUAY_N, 1.08))
            for k in range(26):
                yy = Y_QUAY_S + (k + 0.5) * (Y_QUAY_N - Y_QUAY_S) / 26
                mb.box("steel", (cx + s * hw - 0.03, yy - 0.03, 0.25), (cx + s * hw + 0.03, yy + 0.03, 1.05))
        for yy in (-112.0, -100.0, -88.0):
            mb.box("quay", (cx - hw + 1, yy - 0.6, -3.0), (cx + hw - 1, yy + 0.6, -0.7))
    # tram tracks along the south side of the square, a stop either side of the middle
    for ty in TRAM_Y:
        mb.box("concrete", (-600, ty - 1.25, 0.0), (600, ty + 1.25, 0.012))
        for s in (-1, 1):
            mb.box("rail", (-600, ty + s * 0.72 - 0.04, 0.0), (600, ty + s * 0.72 + 0.04, 0.02))
        mb.cyl("iron_dark", (-600, ty, 5.7), (600, ty, 5.7), 0.02, segs=4, caps=False)
    for x in range(-280, 281, 35):
        if abs(x) < 20:
            continue
        mb.cyl("iron_dark", (x, TRAM_Y[1] - 2.6, 0), (x, TRAM_Y[1] - 2.6, 7.6), 0.12, 0.08, segs=6)
        mb.cyl("iron_dark", (x, TRAM_Y[1] - 2.6, 6.4), (x, TRAM_Y[0] + 0.5, 6.4), 0.04, segs=4)
    for s in (-1, 1):
        lo, hi = sorted((s * 52.0, s * 108.0))
        mb.box("concrete", (lo, TRAM_Y[0] + 1.3, 0.0), (hi, TRAM_Y[0] + 4.4, 0.28))
        mb.box("white_line", (lo, TRAM_Y[0] + 1.3, 0.28), (hi, TRAM_Y[0] + 1.55, 0.285))
    # background city to either side so the horizon is not bare
    rnd = random.Random(7)
    for s in (-1, 1):
        x = 172.0
        while x < 420:
            w, h, d = rnd.uniform(14, 30), rnd.uniform(13, 26), rnd.uniform(14, 22)
            y0 = rnd.uniform(-8, 26)
            lo, hi = sorted((s * x, s * (x + w)))
            mb.box(rnd.choice(["town_a", "town_b", "town_c"]), (lo, y0, 0), (hi, y0 + d, h))
            mb.box("town_roof", (lo - 0.3, y0 - 0.3, h), (hi + 0.3, y0 + d + 0.3, h + 0.6))
            for z in [3.5 + 3.3 * k for k in range(int((h - 4) / 3.3))]:
                mb.box("glass", (lo + 1, y0 - 0.05, z), (hi - 1, y0, z + 1.7))
            x += w + rnd.uniform(0.5, 6)
    ground = mb.build(col)
    # instanced furniture
    lamp = build_lamp(col)
    lamp.location = (-20, -24, 0)
    spots = [(x, y) for x in (-140, -110, -80, -50, 20, 50, 80, 110, 140) for y in (-24, -47)]
    spots += [(x, -69.0) for x in (-140, -105, -70, -35, 35, 70, 105, 140)]
    spots += [(x, -131.0) for x in (-95, -62, -30, 30, 62, 95)]
    for p in spots[1:] + [(-20, -47)]:
        instance(lamp, col, (p[0], p[1], 0))
    racks = [build_bike_rack(col, 11), build_bike_rack(col, 12), build_bike_rack(col, 13)]
    for r in racks:
        r.location = (0, 300, -50)  # masters parked out of sight
    k = 0
    for s in (-1, 1):
        for y in (-9.5, -13.5, -17.5):
            x = 30.0
            while x < 112:
                instance(racks[k % 3], col, (s * x - (6.0 if s < 0 else 0.0), y, 0))
                k += 1
                x += 6.4
        for x in (30.0, 36.4, 42.8, 49.2, 55.6):
            instance(racks[k % 3], col, (s * x - (6.0 if s < 0 else 0.0), -71.5, 0))
            instance(racks[(k + 1) % 3], col, (s * x - (6.0 if s < 0 else 0.0), Y_QUAY_S - 3.2, 0))
            k += 1
    shelter = build_shelter(col)
    shelter.location = (62, TRAM_Y[0] + 3.4, 0.28)
    for x in (78, 94, -62, -78, -94):
        instance(shelter, col, (x, TRAM_Y[0] + 3.4, 0.28))
    boat = build_boat(col)
    boat.location = (-66, Y_QUAY_N - 3.2, WATER_Z + 0.25)
    instance(boat, col, (64, Y_QUAY_N - 3.2, WATER_Z + 0.25), 180)
    instance(boat, col, (-58, Y_QUAY_S + 3.2, WATER_Z + 0.25), 180)
    instance(boat, col, (88, Y_QUAY_S + 3.2, WATER_Z + 0.25))
    return ground


# --------------------------------------------------------------------------
# Scene, light, render
# --------------------------------------------------------------------------

def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    r, c = scene.render, scene.cycles
    r.engine = "CYCLES"
    c.device = "CPU"
    c.use_adaptive_sampling = False
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces = 4, 2, 3, 2
    c.transparent_max_bounces = 8
    c.caustics_reflective = c.caustics_refractive = False
    c.sample_clamp_indirect = 3.0
    c.sample_clamp_direct = 0.0
    c.use_denoising = True
    try:
        c.denoiser = "OPENIMAGEDENOISE"
        c.denoising_input_passes = "RGB_ALBEDO_NORMAL"
        c.denoising_prefilter = "FAST"
    except TypeError:  # build without OIDN: more samples instead
        c.use_denoising = False
    r.use_persistent_data = True
    r.use_simplify = False
    r.threads_mode = "AUTO"
    r.fps = FPS
    r.resolution_percentage = 100
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"
    r.image_settings.compression = 15
    scene.frame_start, scene.frame_end = 0, TOTAL - 1
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "Medium High Contrast"
    except TypeError:
        pass
    cam = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    cam.data.sensor_width = 36.0
    cam.data.clip_start, cam.data.clip_end = 0.1, 2000.0
    cam.rotation_mode = "XYZ"
    scene.collection.objects.link(cam)
    scene.camera = cam
    return scene, cam


def set_quality(scene, samples, size=SIZE, motion_blur=True):
    scene.cycles.samples = samples
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.use_motion_blur = motion_blur
    scene.render.motion_blur_shutter = 0.4
    scene.render.motion_blur_position = "START"  # stepped (on twos) poses never smear across a step


def world_nodes(scene):
    w = bpy.data.worlds.new("world")
    scene.world = w
    if w.node_tree is None:
        w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    return nt


def exterior_light(scene, sky_strength=1.0, sun_energy=5.0):
    """Warm late-afternoon sun from the south-west, a clear sky with a few soft clouds."""
    nt = world_nodes(scene)
    view = node(nt, "ShaderNodeNewGeometry").outputs["Incoming"]
    sep = node(nt, "ShaderNodeSeparateXYZ", Vector=view)
    up = node(nt, "ShaderNodeMath", {"operation": "ABSOLUTE"})
    _set(up.inputs[0], sep.outputs["Z"])
    height = node(nt, "ShaderNodeMath", {"operation": "POWER"})
    _set(height.inputs[0], up.outputs[0])
    height.inputs[1].default_value = 0.55
    sky = mix(nt, height.outputs[0], (1.05, 0.86, 0.66), (0.20, 0.40, 0.82))
    # clouds: noise on the dome, flattened towards the horizon
    den = node(nt, "ShaderNodeMath", {"operation": "ADD"})
    _set(den.inputs[0], up.outputs[0])
    den.inputs[1].default_value = 0.12
    proj = node(nt, "ShaderNodeVectorMath", {"operation": "DIVIDE"})
    _set(proj.inputs[0], view)
    _set(proj.inputs[1], node(nt, "ShaderNodeCombineXYZ", X=den.outputs[0], Y=den.outputs[0], Z=1.0).outputs[0])
    puff = node(nt, "ShaderNodeTexNoise", Vector=proj.outputs[0], Scale=1.15, Detail=5.0, Roughness=0.55)
    cover = node(nt, "ShaderNodeMapRange", {"interpolation_type": "SMOOTHSTEP"}, Value=puff.outputs[0])
    cover.inputs["From Min"].default_value, cover.inputs["From Max"].default_value = 0.55, 0.78
    cover.inputs["To Min"].default_value, cover.inputs["To Max"].default_value = 0.0, 0.85
    col = mix(nt, cover.outputs[0], sky, (1.5, 1.22, 1.0))
    bg = node(nt, "ShaderNodeBackground", Color=col, Strength=sky_strength)
    nt.links.new(bg.outputs[0], nt.nodes.new("ShaderNodeOutputWorld").inputs[0])
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy, sun.data.color, sun.data.angle = sun_energy, (1.0, 0.78, 0.55), math.radians(1.2)
    sun.rotation_euler = (-SUN_DIR).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(sun)
    return sun


def aim(cam, pos, target, roll=0.0):
    d = Vector(target) - Vector(pos)
    cam.location = pos
    e = d.to_track_quat("-Z", "Y").to_euler("XYZ")
    cam.rotation_euler = (e.x, e.y + roll, e.z)


def render_frame(scene, path):
    scene.render.filepath = path
    t = time.time()
    bpy.ops.render.render(write_still=True)
    return time.time() - t


def out_dir(args):
    d = args.out or os.environ.get("CUTSCENE_OUT") or os.path.join(tempfile.gettempdir(), "centraal_cutscene")
    os.makedirs(os.path.join(d, "frames"), exist_ok=True)
    return d


# --------------------------------------------------------------------------
# The platform set: one span of the shed from inside, and the intercity
# --------------------------------------------------------------------------

HALL_HALF, HALL_RISE, HALL_X0, HALL_X1, RIB_STEP = 22.5, 23.5, -72.0, 152.0, 8.0
TRACK_Y, TRACK2_Y, RAIL_Z = 6.25, -8.3, -0.9
PLAT_A = (-6.0, 4.6)     # the island platform the camera stands on
TIE_Z = 9.5
RAY = Vector((-0.25, 0.62, -1.0)).normalized()  # the way the sun travels inside the hall
CAR_LEN, CAR_GAP = 26.4, 0.7
TRAIN_STOP_X = -8.0      # where the nose comes to rest
DOORS = [5.6, 20.8]      # door centres along a car, from its front end
DOOR_W, DOOR_H = 1.9, 2.32
BODY = [(-1.48, -0.55), (1.48, -0.55), (1.48, 0.0), (1.48, 2.32), (1.48, 3.05), (1.25, 3.55), (0.6, 3.78),
        (-0.6, 3.78), (-1.25, 3.55), (-1.48, 3.05), (-1.48, 2.32), (-1.48, 0.0)]
DOOR_FACE = 10           # the edge of BODY that is the doorway on the platform (-y) side


def hall_pt(deg, grow=0.0):
    a = math.radians(deg)
    return ((HALL_HALF + grow) * math.cos(a), (HALL_RISE + grow) * math.sin(a))


def build_hall_rib(col):
    """One lattice arch with its tie rod, hangers and the catenary droppers; instanced down the hall."""
    mb = MB("hall_rib")
    n = 36
    inner = [hall_pt(180 * i / n) for i in range(n + 1)]
    outer = [hall_pt(180 * i / n, 1.3) for i in range(n + 1)]
    P = lambda p: (0.0, p[0], p[1])  # noqa: E731
    for i in range(n):
        mb.cyl("iron", P(inner[i]), P(inner[i + 1]), 0.13, segs=4, caps=False)
        mb.cyl("iron", P(outer[i]), P(outer[i + 1]), 0.13, segs=4, caps=False)
        mb.cyl("iron", P(inner[i]), P(outer[i]), 0.06, segs=4, caps=False)
        mb.cyl("iron", P(outer[i]), P(inner[i + 1]), 0.06, segs=4, caps=False)
    yt = HALL_HALF * math.sqrt(1 - (TIE_Z / HALL_RISE) ** 2)
    mb.cyl("iron_dark", (0, -yt, TIE_Z), (0, yt, TIE_Z), 0.05, segs=5, caps=False)
    for y in (-13.0, -4.5, 4.5, 13.0):
        mb.cyl("iron_dark", (0, y, TIE_Z), (0, y, HALL_RISE * math.sqrt(1 - (y / HALL_HALF) ** 2)), 0.035, segs=4,
               caps=False)
    for ty in (TRACK_Y, TRACK2_Y):
        mb.cyl("iron_dark", (0, ty, TIE_Z), (0, ty, 5.0), 0.04, segs=4, caps=False)
        mb.cyl("iron_dark", (0, ty - 0.6, 5.0), (0, ty + 0.6, 5.0), 0.035, segs=4, caps=False)
    for s in (-1, 1):  # cast shoe at the springing
        mb.box("iron", (-0.3, s * HALL_HALF - 0.35, 0), (0.3, s * (HALL_HALF + 1.3) + 0.35, 0.9))
    return mb.build(col)


def build_clock(col):
    """Double-sided hanging station clock, faces along X. Returns (body, second hand)."""
    mb = MB("clock")
    mb.cyl("clock_black", (-0.14, 0, 0), (0.14, 0, 0), 0.5, segs=24)
    mb.cyl("iron_dark", (0, 0, 0.5), (0, 0, TIE_Z - 4.3), 0.035, segs=5, caps=False)
    for s in (-1, 1):
        with mb.at(m=Matrix.Rotation(math.radians(90 * s), 4, "Z")):  # local wall frame faces -/+X
            mb.face_xz("clock_face", circle_pts(0, 0, 0.45, 24), -0.145)
            for k in range(12):
                with mb.at(m=Matrix.Rotation(math.radians(k * 30), 4, "Y")):
                    mb.box("clock_black", (-0.022, -0.15, 0.33), (0.022, -0.146, 0.43))
            for ang, ln, w in ((155 * s, 0.25, 0.035), (-62 * s, 0.38, 0.026)):  # about 17:10
                with mb.at(m=Matrix.Rotation(math.radians(ang), 4, "Y")):
                    mb.box("clock_black", (-w, -0.156, -0.06), (w, -0.15, ln))
    body = mb.build(col)
    mh = MB("clock_second")
    for s in (-1, 1):
        mh.box("clock_red", (s * 0.158, -0.012, -0.1), (s * 0.164, 0.012, 0.36))
        mh.cyl("clock_red", (s * 0.158, 0, 0.33), (s * 0.166, 0, 0.33), 0.045, segs=10)
    hand = mh.build(col)
    hand.parent = body
    return body, hand


def text_mesh(col, body, size, mat, name="text"):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body, cu.size, cu.align_x, cu.align_y, cu.extrude = body, size, "CENTER", "CENTER", 0.004
    cu.materials.append(MAT(mat))
    ob = bpy.data.objects.new(name, cu)
    col.objects.link(ob)
    return ob


def build_platform_sign(col, numeral):
    """Blue hanging platform sign with a white numeral, readable from both ends of the platform."""
    mb = MB("platform_sign")
    mb.box("sign_blue", (-0.07, -0.62, -0.42), (0.07, 0.62, 0.42))
    for y in (-0.45, 0.45):
        mb.cyl("iron_dark", (0, y, 0.42), (0, y, TIE_Z - 3.5), 0.02, segs=4, caps=False)
    sign = mb.build(col)
    for s in (-1, 1):
        t = text_mesh(col, numeral, 0.7, "sign_white", "numeral")
        t.parent = sign
        t.location = (s * 0.075, 0, 0)
        t.rotation_euler = (math.radians(90), 0, math.radians(90 * s))
    return sign


def build_bench(col):
    mb = MB("bench")
    for x in (-0.9, 0.9):
        mb.box("iron_dark", (x - 0.04, -0.25, 0), (x + 0.04, 0.25, 0.44))
        mb.box("iron_dark", (x - 0.04, 0.2, 0.44), (x + 0.04, 0.26, 0.9))
    for y in (-0.2, -0.04, 0.12):
        mb.box("bench_wood", (-1.1, y - 0.07, 0.44), (1.1, y + 0.07, 0.48))
    for z in (0.6, 0.78):
        mb.box("bench_wood", (-1.1, 0.26, z - 0.07), (1.1, 0.3, z + 0.07))
    return mb.build(col)


def build_hall(col):
    mb = MB("hall")
    x0, x1 = HALL_X0, HALL_X1
    # platforms, tracks
    for ya, yb in ((-HALL_HALF - 2, TRACK2_Y - 1.7), (PLAT_A[0], PLAT_A[1]), (TRACK_Y + 1.7, HALL_HALF + 2)):
        mb.box("platform", (x0 - 60, ya, RAIL_Z - 0.4), (x1 + 120, yb, 0.0))
        for edge, s in ((ya, 1), (yb, -1)):
            if abs(edge) > HALL_HALF:
                continue
            mb.box("concrete", (x0 - 60, edge, -0.25), (x1 + 120, edge + s * 0.32, 0.004))
            mb.box("white_line", (x0 - 60, edge + s * 0.45, 0), (x1 + 120, edge + s * 0.57, 0.006))
            mb.box("tactile", (x0 - 60, edge + s * 0.8, 0), (x1 + 120, edge + s * 1.2, 0.012))
    for ty in (TRACK_Y, TRACK2_Y):
        mb.box("ballast", (x0 - 60, ty - 1.7, RAIL_Z - 0.6), (x1 + 120, ty + 1.7, RAIL_Z - 0.17))
        for s in (-1, 1):
            mb.box("rail", (x0 - 60, ty + s * 0.7175 - 0.035, RAIL_Z - 0.17), (x1 + 120, ty + s * 0.7175 + 0.035, RAIL_Z))
        k = x0 - 20
        while k < x1 + 20:
            mb.box("sleeper", (k, ty - 1.3, RAIL_Z - 0.2), (k + 0.26, ty + 1.3, RAIL_Z - 0.12))
            k += 0.62
        mb.cyl("iron_dark", (x0, ty, 4.72), (x1 + 100, ty, 4.72), 0.012, segs=4, caps=False)
        mb.cyl("iron_dark", (x0, ty, 5.0), (x1 + 100, ty, 5.0), 0.01, segs=4, caps=False)
    # brick side walls with tall arched windows, between the springings
    for s, rz in ((-1, 180.0), (1, 0.0)):
        mb.box("brick", (x0, s * (HALL_HALF + 0.2), 0), (x1, s * (HALL_HALF + 1.2), 11.0))
        with mb.at((0, s * (HALL_HALF + 0.2), 0), rz):
            band(mb, -x1 if s < 0 else x0, -x0 if s < 0 else x1, 0, 1.0)
            band(mb, -x1 if s < 0 else x0, -x0 if s < 0 else x1, 9.2, 9.7)
            k = x0 + RIB_STEP / 2
            while k < x1:
                arch_window(mb, -k if s < 0 else k, 1.6, 3.2, 6.6, bars=2)
                k += RIB_STEP
    # purlins and the far end screen
    for i in range(1, 12):
        y, z = hall_pt(15 * i, 1.3)
        mb.cyl("iron", (x0, y, z), (x1, y, z), 0.09, segs=4, caps=False)
    for j in range(-9, 10):
        y = j * 2.3
        zt = (HALL_RISE + 0.8) * math.sqrt(max(0.0, 1 - (y / (HALL_HALF + 0.8)) ** 2))
        mb.box("iron", (x1 - 0.08, y - 0.08, 7.0), (x1 + 0.08, y + 0.08, zt))
    for z in (7.0, 10.5, 14.0, 17.5, 21.0):
        yy = (HALL_HALF + 0.8) * math.sqrt(max(0.0, 1 - (z / (HALL_RISE + 0.8)) ** 2))
        mb.box("iron", (x1 - 0.1, -yy, z - 0.12), (x1 + 0.1, yy, z + 0.12))
    for xe in (x1, x0):  # closing arch at both ends
        for i in range(36):
            (ya, za), (yb, zb) = hall_pt(5 * i, 0.6), hall_pt(5 * (i + 1), 0.6)
            mb.cyl("iron", (xe, ya, za), (xe, yb, zb), 0.3, segs=4, caps=False)
    mb.box("hall_dark", (x0 - 0.5, -HALL_HALF - 2, 0), (x0, HALL_HALF + 2, HALL_RISE + 2))
    hall = mb.build(col)
    # the roof skin, its origin on the arch axis so the shader can tell crown from flank
    sk = MB("hall_skin")
    n = 60
    for i in range(n):
        (ya, za), (yb, zb) = hall_pt(180 * i / n, 1.42), hall_pt(180 * (i + 1) / n, 1.42)
        sk.add("hall_skin", [(x0, ya, za), (x1, ya, za), (x1, yb, zb), (x0, yb, zb)], [(0, 1, 2, 3)])
    sk.build(col)
    rib = build_hall_rib(col)
    rib.location = (x0, 0, 0)
    k = x0 + RIB_STEP
    while k <= x1 + 0.01:
        instance(rib, col, (k, 0, 0))
        k += RIB_STEP
    # furniture
    clock, second = build_clock(col)
    clock.location = (15.5, -0.6, 4.3)
    sign = build_platform_sign(col, "5")
    sign.location = (15.5, 1.3, 3.5 + 0.42)
    sign2 = build_platform_sign(col, "4")
    sign2.location = (15.5, -2.5, 3.5 + 0.42)
    bench = build_bench(col)
    bench.location = (11.0, -1.0, 0)
    for x, y, rz in ((35.0, -1.0, 0), (59.0, -1.0, 180), (83.0, -1.0, 0), (20.0, 12.0, 0), (52.0, 12.0, 0),
                     (8.0, -15.0, 180), (40.0, -15.0, 180), (72.0, -15.0, 180), (-9.0, -1.0, 0)):
        instance(bench, col, (x, y, 0), rz)
    lm = MB("hall_lamp")
    lm.cyl("iron_dark", (0, 0, 0), (0, 0, TIE_Z - 6.2), 0.02, segs=4, caps=False)
    lm.cyl("iron_dark", (0, 0, 0), (0, 0, 0.25), 0.42, 0.12, segs=10)
    lm.cyl("lamp_warm", (0, 0, -0.03), (0, 0, 0.0), 0.3, segs=10)
    lamp = lm.build(col)
    lamp.location = (-0.5, -0.7, 6.2)
    for x in range(-16, 150, 16):
        for y in (-0.7, 14.5, -16.0):
            instance(lamp, col, (x + 7.5, y, 6.2))
    return hall, second


def build_shafts(col):
    """Sunlit haze under the glazed strips: veils of additive light along the sun's path, one stack per bay."""
    verts, faces, uvs = [], [], []
    per_bay = 1
    k = HALL_X0
    while k < HALL_X1 - 1:
        for lo, hi in HALL_GLASS[1:]:
            (ya, za), (yb, zb) = hall_pt(lo, 1.3), hall_pt(hi, 1.3)
            for j in range(per_bay):
                x = k + 0.9 + (RIB_STEP - 1.8) * (j + 0.5) / per_bay
                top = [Vector((x, ya, za)), Vector((x, yb, zb))]
                bot = [p + RAY * (p.z / -RAY.z) for p in top]
                base = len(verts)
                verts += [bot[0][:], bot[1][:], top[1][:], top[0][:]]
                faces.append((base, base + 1, base + 2, base + 3))
                uvs += [(0, 0), (1, 0), (1, 1), (0, 1)]
        k += RIB_STEP
    me = bpy.data.meshes.new("shafts")
    me.from_pydata(verts, [], faces)
    layer = me.uv_layers.new(name="UVMap")
    layer.data.foreach_set("uv", [c for uv in uvs for c in uv])
    me.materials.append(MAT("shaft"))
    ob = bpy.data.objects.new("shafts", me)
    col.objects.link(ob)
    ob.visible_diffuse = ob.visible_glossy = ob.visible_shadow = ob.visible_transmission = False
    return ob


def hull(mb, mat, a, xa, b, xb, skip=()):
    n = len(a)
    for i in range(n):
        if i in skip:
            continue
        j = (i + 1) % n
        mb.add(mat, [(xa, *a[i]), (xa, *a[j]), (xb, *b[j]), (xb, *b[i])], [(0, 1, 2, 3)])


def build_car(col, cab):
    """Double-deck intercity car: yellow, blue window bands, doorways on the platform (-y) side.
    Local x runs from the front end (0) to the rear; y is across, 0 on the track centre; z = 0 at platform height."""
    mb = MB("car_cab" if cab else "car")
    x_body = 0.0
    if cab:
        x_body = 2.1
        nose = [(y * 0.86, min(z, 1.45)) for y, z in BODY]
        hull(mb, "train_yellow", nose, 0.0, BODY, x_body)
        mb.poly("train_paint", [(0.0, -1.27, -0.55), (0.0, -1.27, 1.45), (0.0, 1.27, 1.45), (0.0, 1.27, -0.55)])
        for i in (5, 6, 7):  # the raked windscreen
            q = []
            for j, t in ((i, 0.1), (i + 1, 0.1), (i + 1, 0.66), (i, 0.66)):
                (ny, nz), (by, bz) = nose[j], BODY[j]
                q.append((x_body * t - 0.035, ny + (by - ny) * t, nz + (bz - nz) * t + 0.03))
            mb.poly("glass", q)
        mb.box("train_blue", (-0.03, -1.2, 0.55), (0.0, 1.2, 1.05))
        for y in (-0.85, 0.85):
            mb.box("lamp_white", (-0.05, y - 0.16, 0.12), (0.0, y + 0.16, 0.32))
        mb.box("lamp_white", (x_body * 0.78 - 0.06, -0.14, 3.02), (x_body * 0.78 + 0.02, 0.14, 3.16))
        mb.box("amber", (x_body * 0.72 - 0.05, -0.55, 2.86), (x_body * 0.72 + 0.03, 0.55, 2.98))
        mb.box("train_dark", (-0.35, -0.2, -0.45), (0.3, 0.2, -0.15))
    cuts = [x_body]
    for d in DOORS:
        cuts += [d - DOOR_W / 2, d + DOOR_W / 2]
    cuts.append(CAR_LEN)
    for i in range(len(cuts) - 1):
        hull(mb, "train_yellow", BODY, cuts[i], BODY, cuts[i + 1], skip=(DOOR_FACE,) if i % 2 == 1 else ())
    mb.add("train_dark", [(CAR_LEN, y, z) for y, z in BODY], [tuple(range(len(BODY)))])
    if not cab:
        mb.add("train_dark", [(0.0, y, z) for y, z in BODY], [tuple(range(len(BODY)))])
    spans = [(cuts[0] + 0.5, cuts[1] - 0.35), (cuts[2] + 0.35, cuts[3] - 0.35), (cuts[4] + 0.35, cuts[5] - 0.5)]
    for s in (-1, 1):
        y = s * 1.48
        for xa, xb in spans:
            for z0, z1, w0, w1 in ((0.28, 1.17, 0.42, 1.03), (2.14, 3.02, 2.26, 2.9)):
                mb.box("train_blue", (xa, y, z0), (xb, y + s * 0.012, z1))
                n = max(1, int((xb - xa - 0.3) / 1.85))
                step = (xb - xa - 0.3) / n
                for k in range(n):
                    mb.box("glass", (xa + 0.3 + k * step, y, w0), (xa + k * step + step, y + s * 0.025, w1))
        for d in DOORS:
            if s > 0:  # the far side keeps its doors shut
                mb.box("train_dark", (d - DOOR_W / 2, y, 0.02), (d + DOOR_W / 2, y + 0.015, DOOR_H))
                mb.box("train_paint", (d - DOOR_W / 2 + 0.04, y, 0.06), (d + DOOR_W / 2 - 0.04, y + 0.03, DOOR_H - 0.04))
            else:      # door frame and the push button
                mb.box("train_dark", (d - DOOR_W / 2 - 0.07, y - 0.02, 0.0), (d - DOOR_W / 2, y + 0.3, DOOR_H + 0.07))
                mb.box("train_dark", (d + DOOR_W / 2, y - 0.02, 0.0), (d + DOOR_W / 2 + 0.07, y + 0.3, DOOR_H + 0.07))
                mb.box("train_dark", (d - DOOR_W / 2, y - 0.02, DOOR_H), (d + DOOR_W / 2, y + 0.3, DOOR_H + 0.07))
                mb.box("white_line", (d - DOOR_W / 2, y - 0.03, -0.06), (d + DOOR_W / 2, y + 0.25, 0.0))
    for d in DOORS:  # vestibules: a lit ceiling, the far wall
        mb.box("lamp_warm", (d - 0.75, -0.9, DOOR_H + 0.3), (d + 0.75, 0.9, DOOR_H + 0.34))
        mb.box("train_grey", (d - 1.6, 1.38, 0.0), (d + 1.6, 1.44, DOOR_H + 0.3))
    mb.box("train_floor", (x_body + 0.1, -1.44, -0.06), (CAR_LEN - 0.05, 1.44, 0.0))
    mb.box("train_grey", (x_body + 1.0, -0.75, 3.74), (CAR_LEN - 0.6, 0.75, 3.86))
    for xa in (6.0, 15.0):
        mb.box("train_grey", (xa, -0.9, 3.8), (xa + 3.2, 0.9, 4.0))
    mb.box("train_dark", (x_body, -1.3, -0.78), (CAR_LEN, 1.3, -0.55))
    for xb in (3.6, CAR_LEN - 3.6):  # bogies
        mb.box("train_dark", (xb - 1.9, -1.2, -0.82), (xb + 1.9, 1.2, -0.3))
        for dx in (-1.25, 1.25):
            for s in (-1, 1):
                mb.cyl("rail", (xb + dx, s * 0.62, RAIL_Z + 0.46), (xb + dx, s * 0.78, RAIL_Z + 0.46), 0.46, segs=14)
    if cab:  # pantograph
        mb.cyl("iron_dark", (9.0, 0, 3.86), (10.6, 0, 4.62), 0.04, segs=4, caps=False)
        mb.cyl("iron_dark", (10.6, -0.8, 4.66), (10.6, 0.8, 4.66), 0.04, segs=4, caps=False)
    return mb.build(col)


def build_door_leaf(col):
    mb = MB("door_leaf")
    w = DOOR_W / 2
    mb.box("train_paint", (-w / 2, -0.03, 0.02), (w / 2, 0.03, DOOR_H))
    mb.box("glass", (-w / 2 + 0.14, -0.04, 1.0), (w / 2 - 0.14, 0.04, DOOR_H - 0.3))
    mb.box("train_dark", (-w / 2, -0.035, 0.02), (-w / 2 + 0.03, 0.035, DOOR_H))
    mb.box("train_dark", (w / 2 - 0.03, -0.035, 0.02), (w / 2, 0.035, DOOR_H))
    return mb.build(col)


def build_train(col, cars=4):
    """Returns (root empty at the nose on the track centre, [(door leaf, its closed x, the way it slides)])."""
    root = bpy.data.objects.new("train", None)
    col.objects.link(root)
    masters = {}
    for key, make in (("car_cab", lambda: build_car(col, True)), ("car", lambda: build_car(col, False)),
                      ("door_leaf", lambda: build_door_leaf(col))):
        masters[key] = bpy.data.objects.get(key) or make()
        masters[key].hide_render = True  # only the linked duplicates are seen
    leaves = []
    for i in range(cars):
        x0 = i * (CAR_LEN + CAR_GAP)
        instance(masters["car_cab" if i == 0 else "car"], col, (x0, 0, 0), name="train_car").parent = root
        for d in DOORS:
            for s in (-1, 1):
                leaf = instance(masters["door_leaf"], col, (x0 + d + s * DOOR_W / 4, -1.5, 0), name="leaf")
                leaf.parent = root
                leaves.append((leaf, x0 + d + s * DOOR_W / 4, s))
    return root, leaves


def interior_light(scene):
    """Sun through the glazed strips, soft daylight from above, bright sky beyond the open end."""
    nt = world_nodes(scene)
    bg = node(nt, "ShaderNodeBackground", Color=(0.78, 0.88, 1.0, 1), Strength=2.4)
    nt.links.new(bg.outputs[0], nt.nodes.new("ShaderNodeOutputWorld").inputs[0])
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy, sun.data.color, sun.data.angle = 9.0, (1.0, 0.84, 0.62), math.radians(1.5)
    sun.rotation_euler = RAY.to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(sun)
    fill = bpy.data.objects.new("fill", bpy.data.lights.new("fill", "AREA"))
    fill.data.shape, fill.data.size, fill.data.size_y = "RECTANGLE", HALL_X1 - HALL_X0, 34.0
    fill.data.energy, fill.data.color = 16000.0, (0.86, 0.93, 1.0)
    fill.location = ((HALL_X0 + HALL_X1) / 2, 0, 19.0)
    fill.visible_camera = False
    scene.collection.objects.link(fill)
    return sun
