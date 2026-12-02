#!/usr/bin/env python3
"""Shared sets for the chapter films 2, 3 and 4 (docs/story/screenplay.md): three corners of Amsterdam, lit.

    python tools/blender/cutscene/story_sets.py --out <scratch dir>                 # all three stills
    python tools/blender/cutscene/story_sets.py --out <scratch dir> jordaan canal   # just these
    python tools/blender/cutscene/story_sets.py --out <scratch dir> --preview wallen   # scratch only, few samples
    python tools/blender/cutscene/story_sets.py --out <scratch dir> --bench            # time a 24-sample frame

A film script imports this module and calls one of

    set_wallen_night()          De Wallen at 02:40: a narrow canal, wet cobbles, a green door, red curtains
    set_jordaan_morning()       Greet's street: low houses, flower pots, a bench, soft morning sun
    set_canal_ring_overcast()   a grand canal under a grey lid: merchant houses, the white drawbridge, a houseboat

Each builds a fresh scene (centraal_arrival.reset_scene), lights it and returns a dict of anchors: the scene and
camera, camera suggestions ("cams": name -> (position, target, lens)), places to stand, the windows and doors
that can glow, the drawbridge. "grade" is the ffmpeg filter that takes the render to the day's colour.

The pieces are parametric and seeded: canal_house, house_row, quay, canal, humpback_bridge, houseboat,
drawbridge (pose_drawbridge raises it), plus street furniture (street lamps, elms, bikes, bollards, pots).
World: metres, +X east, +Y north, +Z up, at the scale of the film's toys (people 2.2 to 2.6 m tall, so a front
door is 3 m high and a storey about 4 m). A house front is the plane y = 0 of its own frame and faces -y.

Glow: every window pane, fanlight, door, lantern and neon tube takes its light from its object colour:
glow(ob, colour, level) sets it, key_glow(ob, frame, ...) keys it. Level 0 is dark glass or plain paint. The
glow is seen by the camera and in reflections but lights nothing by itself (no noise); the night set adds a
handful of real lamps for the spill. No text, logos or lettering anywhere.

Mesh builder, materials, scene and render helpers come from centraal_arrival.py, the sky, sun and look from
storyboard.py; neither is changed. Cost on 4 CPU cores: a 960x540 frame at 24 samples is about 50 CPU-seconds
in each of the three sets, so 12 to 14 s a frame on an idle machine (`--bench` measures it); textures, the
denoiser and the lamps hardly matter, the houses and the bounces between them do.
"""
import argparse
import math
import os
import random
import sys
import tempfile
import time

sys.dont_write_bytecode = True

import bpy  # must come first: it registers bmesh/mathutils
import bmesh
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import storyboard as sb  # noqa: E402

ca = sb.ca
STORY_DIR = sb.STORY_DIR
SIZE = (960, 540)

BRICKS = ["#B4553D", "#9A4435", "#C8704A", "#7A4A3A", "#D9A074"]   # the toy palette of the city's brick
DOOR_PAINTS = ["ss_door_green", "ss_door_black", "ss_door_red", "ss_door_blue", "ss_door_wood"]
WARM, AMBER, RED, GREEN, LANTERN = (1.0, 0.60, 0.26), (1.0, 0.45, 0.14), (1.0, 0.03, 0.16), (0.08, 1.0, 0.28), \
    (1.0, 0.62, 0.26)
WINDOW_LEVEL, LANTERN_LEVEL, NEON_LEVEL = 1.2, 3.5, 6.0
WATER_Z = -1.6
T = 0.45                      # thickness of a house front
DOOR_W, DOOR_H = 1.52, 3.05
FLOOR_H = (4.4, 4.0, 3.7, 3.3, 3.0)
BIKE = 1.35                   # the film's bike, at toy scale
STATE = {"wet": False}        # set before the first material is made: rain on the paving
_M = {}                       # master meshes of the scene being built


# --------------------------------------------------------------------------
# Materials (added to the film's table; made on first use in each scene)
# --------------------------------------------------------------------------

def _tone(h, k=1.0, toward=None, t=0.0):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) for i in (0, 2, 4)]
    if toward:
        d = toward.lstrip("#")
        c = [a + (int(d[i:i + 2], 16) - a) * t for a, i in zip(c, (0, 2, 4))]
    return "#%02X%02X%02X" % tuple(max(0, min(255, round(v * k))) for v in c)


def _brick_factory(name, colour, rough=0.86):
    def make():
        m, nt, b = ca.base_mat(name, colour, rough)
        ca._set(b.inputs["Base Color"], ca.bricks(nt, ca.world_uv(nt), _tone(colour, 1.05), _tone(colour, 0.88),
                                                  _tone(colour, 1.0, "#C9B79C", 0.6), 0.62, 0.21, 0.02, 0.22, 0.15))
        return m
    return make


def brick_mat(colour):
    """Material name of house brick in this colour (registered on first use)."""
    name = "ss_brick_" + colour.lstrip("#").upper()
    if name not in ca.MATERIALS:
        ca.MATERIALS[name] = _brick_factory(name, colour)
    return name


def _map(nt, value, a, b, c, d):
    return ca.node(nt, "ShaderNodeMapRange", Value=value, From_Min=a, From_Max=b, To_Min=c, To_Max=d).outputs[0]


def _scale(nt, vec, k):
    return ca.node(nt, "ShaderNodeVectorMath", {"operation": "SCALE"}, Vector=vec, Scale=k).outputs[0]


def _paving(name, flat, c1, c2, mortar, width, row):
    def make():
        m, nt, b = ca.base_mat(name, flat, 0.82)
        vec = ca.world_uv(nt, "floor")
        col = ca.bricks(nt, vec, c1, c2, mortar, width, row, 0.03, 0.3, 0.2)
        tex = next(n for n in nt.nodes if n.bl_idname == "ShaderNodeTexBrick")
        stone = sb._math(nt, "SUBTRACT", 1.0, tex.outputs["Fac"])
        strength = 0.35
        if STATE["wet"]:   # dark wet stone, standing water in the hollows
            pud = ca.node(nt, "ShaderNodeTexNoise", Vector=vec, Scale=0.22, Detail=2.0).outputs[0]
            p = ca.node(nt, "ShaderNodeMapRange", {"interpolation_type": "SMOOTHSTEP"}, Value=pud, From_Min=0.44,
                        From_Max=0.60, To_Min=0.0, To_Max=1.0).outputs[0]
            col = _scale(nt, col, _map(nt, p, 0.0, 1.0, 0.8, 0.5))
            ca._set(b.inputs["Roughness"], _map(nt, p, 0.0, 1.0, 0.26, 0.03))
            strength = _map(nt, p, 0.0, 1.0, 0.45, 0.0)
        ca._set(b.inputs["Base Color"], col)
        ca._set(b.inputs["Normal"], ca.node(nt, "ShaderNodeBump", Strength=strength, Height=stone).outputs[0])
        return m
    return make


def _tiles(name, colour):
    def make():
        m, nt, b = ca.base_mat(name, colour, 0.6)
        ca._set(b.inputs["Base Color"], ca.bricks(nt, ca.world_uv(nt), _tone(colour, 1.06), _tone(colour, 0.9),
                                                  _tone(colour, 0.6), 0.42, 0.34, 0.03, 0.25, 0.2))
        return m
    return make


def _glow_nodes(nt):
    """(colour, level seen by the camera and by mirrors, level) of the object that wears the material."""
    info = ca.node(nt, "ShaderNodeObjectInfo")
    not_diffuse = sb._math(nt, "SUBTRACT", 1.0, ca.node(nt, "ShaderNodeLightPath").outputs["Is Diffuse Ray"])
    return info.outputs["Color"], sb._math(nt, "MULTIPLY", info.outputs["Alpha"], not_diffuse), info.outputs["Alpha"]


def _m_pane():
    """A window pane: a dark mirror for the sky; lit, a drawn curtain with a lamp behind it."""
    m, nt, b = ca.base_mat("ss_pane", "#1C2630", 0.07, 0.9)
    col, level, a = _glow_nodes(nt)
    on = sb._math(nt, "MINIMUM", a, 1.0)
    sep = ca.node(nt, "ShaderNodeSeparateXYZ", Vector=ca.node(nt, "ShaderNodeTexCoord").outputs["Object"])
    fold = sb._math(nt, "ADD", sb._math(nt, "MULTIPLY", sb._math(nt, "SINE", sb._math(nt, "MULTIPLY",
                                                                                     sep.outputs["X"], 44.0)), 0.14), 0.86)
    lit = _scale(nt, col, sb._math(nt, "MULTIPLY", fold, _map(nt, sep.outputs["Z"], -0.5, 0.5, 1.0, 0.6)))
    ca._set(b.inputs["Base Color"], ca.mix(nt, on, (0.11, 0.14, 0.18), lit))
    ca._set(b.inputs["Metallic"], _map(nt, on, 0.0, 1.0, 0.9, 0.0))
    ca._set(b.inputs["Roughness"], _map(nt, on, 0.0, 1.0, 0.07, 0.6))
    ca._set(b.inputs["Emission Color"], lit)
    ca._set(b.inputs["Emission Strength"], level)
    m.cycles.emission_sampling = "NONE"
    return m


def _paint_glow(name, flat, rough=0.45, coat=0.0, tint=True):
    """Paint (or wallpaper, or milk glass) that can be lit from inside by the object colour. tint: the lit
    surface also takes the colour (glass, a room); otherwise it stays paint that glows (a door)."""
    def make():
        m, nt, b = ca.base_mat(name, flat, rough)
        col, level, a = _glow_nodes(nt)
        if tint:
            ca._set(b.inputs["Base Color"], ca.mix(nt, sb._math(nt, "MINIMUM", a, 1.0), ca.srgb(flat)[:3], col))
        ca._set(b.inputs["Emission Color"], col)
        ca._set(b.inputs["Emission Strength"], level)
        b.inputs["Coat Weight"].default_value = coat
        m.cycles.emission_sampling = "NONE"
        return m
    return make


def _m_leaf():
    m, nt, b = ca.base_mat("ss_leaf", "#5E8A3C", 0.75)
    n = ca.node(nt, "ShaderNodeTexNoise", Vector=ca.node(nt, "ShaderNodeNewGeometry").outputs["Position"], Scale=0.55,
                Detail=2.0)
    ca._set(b.inputs["Base Color"], ca.mix(nt, _map(nt, n.outputs[0], 0.35, 0.65, 0.0, 1.0), ca.srgb("#55803A")[:3],
                                           ca.srgb("#8DAE52")[:3]))
    return m


ca.MATERIALS.update({
    "ss_cobble": _paving("ss_cobble", "#84746A", "#8E7C70", "#75665D", "#4F4540", 0.38, 0.19),
    "ss_slab": _paving("ss_slab", "#A29C92", "#AAA59B", "#9A948A", "#6E6962", 0.9, 0.45),
    "ss_brick_quay": _brick_factory("ss_brick_quay", "#6B4A3F", 0.8),
    "ss_tile": _tiles("ss_tile", "#A5553A"),
    "ss_tile_dark": _tiles("ss_tile_dark", "#4B4C55"),
    "ss_pane": _m_pane,
    "ss_room": _paint_glow("ss_room", "#6E5A4A", 0.9),
    "ss_lantern": _paint_glow("ss_lantern", "#D9D4C4", 0.3),
    "ss_neon": _paint_glow("ss_neon", "#2A3A30", 0.4),
    "ss_door_green": _paint_glow("ss_door_green", "#24523A", 0.4, 0.3, tint=False),
    "ss_door_black": _paint_glow("ss_door_black", "#1F2325", 0.4, 0.3, tint=False),
    "ss_door_red": _paint_glow("ss_door_red", "#7C2A26", 0.4, 0.3, tint=False),
    "ss_door_blue": _paint_glow("ss_door_blue", "#2B4766", 0.4, 0.3, tint=False),
    "ss_door_wood": _paint_glow("ss_door_wood", "#6A4A30", 0.5, 0.2, tint=False),
    "ss_leaf": _m_leaf,
    "ss_white": ("#EFEADC", 0.55, 0.0, 0.0),        # painted window frames and woodwork
    "ss_sand": ("#D8C9A8", 0.8, 0.0, 0.0),          # sandstone trim
    "ss_stone": ("#73797C", 0.7, 0.0, 0.0),         # bluestone: stoops, kerbs, quay caps
    "ss_plinth": ("#3D4042", 0.7, 0.0, 0.0),        # tarred or painted house plinths
    "ss_dark_glass": ("#14181C", 0.1, 0.8, 0.0),
    "ss_hall": ("#4A3C34", 0.9, 0.0, 0.0),
    "ss_beam": ("#3A2C22", 0.7, 0.0, 0.0),
    "ss_zinc": ("#8E9598", 0.45, 0.6, 0.0),
    "ss_iron": ("#22272A", 0.5, 0.6, 0.0),
    "ss_iron_green": ("#1F3A30", 0.45, 0.4, 0.0),   # the city's street furniture
    "ss_bollard": ("#6B2A22", 0.5, 0.3, 0.0),
    "ss_bark": ("#5B4838", 0.9, 0.0, 0.0),
    "ss_soil": ("#3F342B", 0.95, 0.0, 0.0),
    "ss_terracotta": ("#B5633F", 0.8, 0.0, 0.0),
    "ss_plant": ("#3F7A3A", 0.8, 0.0, 0.0),
    "ss_flower_red": ("#D8362E", 0.6, 0.0, 0.0),
    "ss_flower_pink": ("#E88AA8", 0.6, 0.0, 0.0),
    "ss_flower_yellow": ("#F2C230", 0.6, 0.0, 0.0),
    "ss_flower_white": ("#F4F1E6", 0.6, 0.0, 0.0),
    "ss_wood": ("#8A5A32", 0.6, 0.0, 0.0),
    "ss_wood_white": ("#F1EEE4", 0.5, 0.0, 0.0),    # the drawbridge
    "ss_deck": ("#8F7C66", 0.8, 0.0, 0.0),
    "ss_pile": ("#4A3B2E", 0.9, 0.0, 0.0),
    "ss_boat_hull": ("#1D2226", 0.5, 0.0, 0.0),
    "ss_boat_roof": ("#C9C4B4", 0.7, 0.0, 0.0),
    "ss_boat_teal": ("#3F6E78", 0.6, 0.0, 0.0),
    "ss_boat_red": ("#8E3B32", 0.6, 0.0, 0.0),
    "ss_paint_green": ("#24523A", 0.4, 0.0, 0.0),
    "ss_town": ("#7A5446", 0.9, 0.0, 0.0),
    "ss_town_b": ("#96705A", 0.9, 0.0, 0.0),
    "ss_town_roof": ("#4A4744", 0.8, 0.0, 0.0),
})


# --------------------------------------------------------------------------
# Small tools: frames, instances, glow
# --------------------------------------------------------------------------

def begin(wet=False):
    """A fresh scene with the film's render settings. Returns (scene, camera)."""
    scene, cam = ca.reset_scene()
    _M.clear()
    STATE["wet"] = wet
    return scene, cam


def _col(name="story_set"):
    return bpy.data.collections.get(name) or ca.new_collection(name)


def frame(at=(0.0, 0.0), yaw=0.0, z=0.0):
    """Matrix of a frame at `at`, turned `yaw` degrees about Z."""
    return Matrix.Translation((at[0], at[1], z)) @ Matrix.Rotation(math.radians(yaw), 4, "Z")


def _yaw(M):
    return math.atan2(M[1][0], M[0][0])


def _pt(M, p):
    return tuple(M @ Vector(p))


def _dir(M, d):
    v = (M.to_3x3() @ Vector((d[0], d[1], 0.0)))
    v.z = 0.0
    return tuple(v.normalized().xy)


def _master(key, make, smooth=()):
    """Mesh built once per scene by make() -> MB; instances share it."""
    me = _M.get(key)
    try:
        if me is not None and me.name:
            return me
    except ReferenceError:
        pass
    ob = make().build(bpy.context.scene.collection)
    me = ob.data
    bpy.data.objects.remove(ob)
    if smooth:
        ids = {i for i, m in enumerate(me.materials) if m.name in smooth}
        me.polygons.foreach_set("use_smooth", [p.material_index in ids for p in me.polygons])
    _M[key] = me
    return me


def _put(me, col, loc=(0, 0, 0), rz=0.0, scale=1.0, parent=None, colour=(1.0, 1.0, 1.0, 0.0), name=None, tilt=(0, 0)):
    """An object on a shared mesh. rz and tilt in radians; the object colour starts dark (see glow)."""
    o = bpy.data.objects.new(name or me.name, me)
    o.rotation_mode = "XYZ"
    o.location, o.rotation_euler = loc, (tilt[0], tilt[1], rz)
    o.scale = scale if isinstance(scale, (tuple, list)) else (scale,) * 3
    o.color = colour
    col.objects.link(o)
    if parent is not None:
        o.parent = parent
    return o


def _empty(name, col, parent=None):
    o = bpy.data.objects.new(name, None)
    o.rotation_mode = "XYZ"
    col.objects.link(o)
    if parent is not None:
        o.parent = parent
    return o


def glow(ob, colour=None, level=None):
    """Light a window, fanlight, door, room, lantern or neon tube. level 0 = off; WINDOW_LEVEL is a lit room."""
    c = list(ob.color)
    if colour is not None:
        c[:3] = colour[:3]
    if level is not None:
        c[3] = level
    ob.color = c
    return ob


def key_glow(ob, frame_no, colour=None, level=None, interp="CONSTANT"):
    """glow() with a keyframe on the object colour."""
    glow(ob, colour, level)
    ob.keyframe_insert("color", frame=frame_no)
    ad = ob.animation_data
    if ad and ad.action:
        for layer in ad.action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for fc in bag.fcurves:
                        if fc.data_path == "color":
                            for kp in fc.keyframe_points:
                                if abs(kp.co[0] - frame_no) < 0.5:
                                    kp.interpolation = interp


def lamp_light(col, pos, energy=700.0, colour=LANTERN, radius=0.25, name="lamp_light"):
    """A real point light (a street lamp's spill, the wash of a neon sign)."""
    d = bpy.data.lights.new(name, "POINT")
    d.energy, d.color, d.shadow_soft_size = energy, colour[:3], radius
    ob = bpy.data.objects.new(name, d)
    ob.location = pos
    col.objects.link(ob)
    return ob


_ICO = {}


def _ico(sub):
    if sub not in _ICO:
        b = bmesh.new()
        bmesh.ops.create_icosphere(b, subdivisions=sub, radius=1.0)
        b.verts.index_update()
        _ICO[sub] = ([v.co[:] for v in b.verts], [tuple(v.index for v in f.verts) for f in b.faces])
        b.free()
    return _ICO[sub]


def blob(mb, mat, c, r, squash=(1.0, 1.0, 1.0), sub=2, rnd=None, lump=0.0):
    vs, fs = _ico(sub)
    out = []
    for x, y, z in vs:
        k = r * (1.0 + (rnd.uniform(-lump, lump) if rnd and lump else 0.0))
        out.append((c[0] + x * k * squash[0], c[1] + y * k * squash[1], c[2] + z * k * squash[2]))
    mb.add(mat, out, fs)


def _room(mb, mat, lo, hi):
    """A box without its front (-y) face: a room seen through an opening."""
    (x0, y0, z0), (x1, y1, z1) = lo, hi
    mb.add(mat, [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1),
                 (x0, y1, z1)], [(0, 3, 2, 1), (4, 5, 6, 7), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])


def _offset(pts, d):
    """The polyline moved d to its right-hand side (mitred)."""
    out, n = [], len(pts)
    for i, p in enumerate(pts):
        ns = []
        for u, v in ((pts[i - 1] if i else None, p), (p, pts[i + 1] if i < n - 1 else None)):
            if u is None or v is None:
                continue
            dx, dz = v[0] - u[0], v[1] - u[1]
            ln = math.hypot(dx, dz)
            if ln > 1e-6:
                ns.append((dz / ln, -dx / ln))
        mx, mz = sum(q[0] for q in ns) / len(ns), sum(q[1] for q in ns) / len(ns)
        k = d / max(mx * mx + mz * mz, 0.45)
        out.append((p[0] + mx * k, p[1] + mz * k))
    return out


def _strip(mb, mat, pts, d, y0, y1):
    """A moulding d wide along the right-hand side of a polyline in (x, z), from y0 to y1."""
    q = _offset(pts, d)
    for i in range(len(pts) - 1):
        quad = (pts[i], pts[i + 1], q[i + 1], q[i])
        mb.add(mat, [(x, y0, z) for x, z in quad] + [(x, y1, z) for x, z in quad],
               [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)])


def _slab(mb, mat, a, b, width, thick):
    """A plank from a to b (centres of its ends, on top), `width` across (along the horizontal normal)."""
    a, b = Vector(a), Vector(b)
    side = Vector((0, 0, 1)).cross(b - a).normalized() * (width / 2)
    dn = Vector((0, 0, -thick))
    v = [a - side, a + side, b + side, b - side]
    mb.add(mat, [p[:] for p in v] + [(p + dn)[:] for p in v],
           [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)])


# --------------------------------------------------------------------------
# The canal house
# --------------------------------------------------------------------------

def _wall(mb, mat, x0, x1, za, zb, holes, y0=0.0, y1=T):
    """A wall panel with rectangular openings (x0, x1, z0, z1), built of boxes so the reveals are real."""
    x = x0
    for hx0, hx1, hz0, hz1 in sorted(holes):
        if hx0 > x + 1e-4:
            mb.box(mat, (x, y0, za), (hx0, y1, zb))
        if hz0 > za + 1e-4:
            mb.box(mat, (hx0, y0, za), (hx1, y1, hz0))
        if hz1 < zb - 1e-4:
            mb.box(mat, (hx0, y0, hz1), (hx1, y1, zb))
        x = hx1
    if x < x1 - 1e-4:
        mb.box(mat, (x, y0, za), (x1, y1, zb))


def _window_frame(mb, cx, zs, ww, wh, style, bars=True):
    x0, x1, zt, fr = cx - ww / 2, cx + ww / 2, zs + wh, 0.12
    mb.ring_xz("ss_white", [(x0, zs), (x1, zs), (x1, zt), (x0, zt)],
               [(x0 + fr, zs + fr), (x1 - fr, zs + fr), (x1 - fr, zt - fr), (x0 + fr, zt - fr)], 0.06, 0.32)
    mb.box("ss_sand", (x0 - 0.12, -0.13, zs - 0.15), (x1 + 0.12, 0.1, zs))
    if style == "lintel":
        mb.box("ss_sand", (x0 - 0.1, -0.05, zt), (x1 + 0.1, 0.05, zt + 0.28))
    elif style == "key":
        mb.box("ss_sand", (cx - 0.2, -0.07, zt), (cx + 0.2, 0.05, zt + 0.42))
    if bars:
        zb = zs + wh * 0.6
        mb.box("ss_white", (x0 + fr, 0.1, zb - 0.045), (x1 - fr, 0.27, zb + 0.045))
        if ww > 1.25:
            mb.box("ss_white", (cx - 0.04, 0.12, zs + fr), (cx + 0.04, 0.27, zt - fr))


def _door_mesh(paint):
    def make():
        mb = ca.MB("door")
        mb.box(paint, (0, 0, 0), (DOOR_W, 0.1, DOOR_H))
        for z0, z1 in ((0.3, 1.25), (1.55, 2.75)):
            mb.box(paint, (0.2, -0.035, z0), (DOOR_W - 0.2, 0.0, z1))
        mb.box("gold", (DOOR_W / 2 - 0.2, -0.05, 1.36), (DOOR_W / 2 + 0.2, 0.0, 1.44))     # the letter flap
        mb.cyl("gold", (DOOR_W - 0.2, -0.13, 1.5), (DOOR_W - 0.2, 0.0, 1.5), 0.06, segs=6)  # the knob
        return mb
    return _master(("door", paint), make)


def _pane_mesh():
    def make():
        mb = ca.MB("pane")
        mb.face_xz("ss_pane", [(-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)], 0.0)
        return mb
    return _master("pane", make)


def _leaf_mesh(w, h):
    """One casement of an opening window: origin on the hinge at the foot, the leaf runs to +x."""
    def make():
        mb = ca.MB("casement")
        for x0, x1, z0, z1 in ((0, w, 0, 0.09), (0, w, h - 0.09, h), (0, 0.09, 0, h), (w - 0.09, w, 0, h),
                               (0, w, h * 0.58 - 0.04, h * 0.58 + 0.04)):
            mb.box("ss_white", (x0, -0.04, z0), (x1, 0.04, z1))
        return mb
    return _master(("casement", round(w, 3), round(h, 3)), make)


def _gable(kind, hw, H):
    """Right half of the gable outline in (x, z) from the eaves to the centre line, the z of the hoist beam, and
    the attic window (z0, w, h)."""
    if kind == "step":
        n = 3 if hw < 2.9 else (4 if hw < 3.9 else 5)
        run, rise = hw / (n + 0.45), hw * 1.3 / n
        p, x, z = [(hw, H)], hw, H
        for _ in range(n):
            z += rise
            p.append((x, z))
            x -= run
            p.append((x, z))
        p += [(x, z + rise * 1.15), (0.0, z + rise * 1.15)]
        return p, z + 0.1, (H + 0.75, 1.0, 1.5)
    if kind == "spout":
        tw, s = 0.42, 0.5
        zt = H + s + (hw - tw) * 1.2
        return [(hw, H), (hw, H + s), (tw, zt), (tw, zt + 0.85), (0.0, zt + 0.85)], zt - 0.3, (H + 0.9, 1.0, 1.5)
    if kind == "bell":
        base, bw, hb = H + 0.45, hw * 0.94, hw * 1.25 + 1.6
        shape = [(1.0, 0.0), (0.84, 0.05), (0.70, 0.14), (0.60, 0.27), (0.54, 0.42), (0.50, 0.58), (0.46, 0.70),
                 (0.38, 0.81), (0.27, 0.90), (0.14, 0.96), (0.0, 1.0)]
        return ([(hw, H), (hw, base)] + [(bw * fx, base + hb * fz) for fx, fz in shape], base + hb * 0.74,
                (base + 0.55, 1.05, 1.6))
    if kind == "neck":
        base, nw, sh, nh = H + 0.4, max(1.35, hw * 0.46), 1.9, 2.5
        d = hw * 0.96 - nw
        p = [(hw, H), (hw, base)]
        p += [(nw + d * (1 - math.sin(math.radians(a))), base + sh * (1 - math.cos(math.radians(a))))
              for a in (0, 18, 36, 54, 72, 90)]
        zt = base + sh + nh
        p += [(nw, zt), (nw + 0.22, zt), (nw + 0.22, zt + 0.22), (0.0, zt + 1.15)]
        return p, zt - 0.35, (base + 0.9, 1.05, 1.7)
    raise ValueError(kind)


def canal_house(width=7.0, floors=4, gable="neck", colour=BRICKS[0], col=None, *, seed=0, depth=10.0, stoop=1.3,
                stairs="side", door_bay=None, door_paint=None, open_windows=(), floor_h=None, roof=None,
                name="house"):
    """An Amsterdam canal house: brick front with depth, tall white windows, a stoop and a front door, a gable
    ("step", "neck", "bell", "spout", or "cornice" for a straight cornice with a dormer) and a hoist beam.

    Its frame: x along the front (centre 0), the front is the plane y = 0 and faces -y, z up from the street.
    open_windows: windows that really open, each an index into "windows" or a (floor, bay) pair; they get a
    room behind them and two casements instead of a pane.
    Returns a dict: "root" (the object; everything else is parented to it), "windows" (panes in order: floor by
    floor from the ground, left to right as seen from the street, the attic window last; for an opening window
    the room behind it), "grid" ((floor, bay) of each), "fanlight", "door" (hinged on its left edge; +z turns
    it inwards), "open" {index: {"leaves": [(object, closed rz, open rz)], "panes", "room", "sill", "floor"}},
    and points in the house's frame: "door_frame" (on the brick beside the door, key-box height), "step" (where
    to stand at the door), "hoist" (the hook), "width", "eaves", "top", "depth". glow() lights any of them.
    """
    rnd = random.Random(seed)
    col = col or _col()
    brick = brick_mat(colour)
    hw = width / 2
    nb = max(2, int(round(width / 2.5)))
    pitch = width / nb
    ww = min(1.8, pitch * 0.62)
    xs = [-hw + pitch * (i + 0.5) for i in range(nb)]
    if door_bay is None:
        door_bay = nb // 2 if (nb % 2 and nb >= 5) else rnd.choice((0, nb - 1))
    fh = (list(floor_h or FLOOR_H) + [3.0] * floors)[:floors]
    style = rnd.choice(("plain", "lintel", "lintel", "key"))
    roof = roof or rnd.choice(("ss_tile", "ss_tile", "ss_tile_dark"))
    door_paint = door_paint or rnd.choice(DOOR_PAINTS)
    dx = xs[door_bay]
    fan = max(0.3, min(0.7, fh[0] - DOOR_H - 0.63))
    door_top = stoop + DOOR_H + 0.14 + fan + 0.14

    def index_of(f, b):
        if f == 0:
            return b - (1 if b > door_bay else 0)
        return (nb - 1) + (f - 1) * nb + b

    opens = {w if isinstance(w, int) else index_of(*w) for w in open_windows}
    mb = ca.MB(name)
    side = 1 if dx <= 0 else -1       # the side of the door with the most wall: stairs and key box go there

    # the plinth, with cellar lights under a raised ground floor
    if stoop > 0.6:
        mb.box("ss_plinth", (-hw, 0, 0), (hw, T, stoop))
        mb.box("ss_sand", (-hw, -0.06, stoop - 0.14), (hw, T, stoop))
        for i, cx in enumerate(xs):
            if i != door_bay and stoop > 1.0:
                mb.box("ss_white", (cx - 0.7, -0.02, 0.3), (cx + 0.7, 0.0, stoop - 0.3))
                mb.box("ss_dark_glass", (cx - 0.6, -0.04, 0.38), (cx + 0.6, -0.02, stoop - 0.38))
    else:
        mb.box(brick, (-hw, 0, 0), (hw, T, stoop))
        for x0, x1 in ((-hw, dx - DOOR_W / 2 - 0.14), (dx + DOOR_W / 2 + 0.14, hw)):
            if x1 - x0 > 0.05:
                mb.box("ss_plinth", (x0, -0.04, 0), (x1, 0.0, 0.7))

    # the floors
    specs, grid, z = [], [], stoop
    for f in range(floors):
        h = fh[f]
        sill = 0.95 if f else 0.8
        wh = h - sill - 0.6
        holes = []
        for i, cx in enumerate(xs):
            if f == 0 and i == door_bay:
                holes.append((cx - DOOR_W / 2 - 0.14, cx + DOOR_W / 2 + 0.14, z, door_top))
            else:
                holes.append((cx - ww / 2, cx + ww / 2, z + sill, z + sill + wh))
        _wall(mb, brick, -hw, hw, z, z + h, holes)
        for i, cx in enumerate(xs):
            if f == 0 and i == door_bay:
                continue
            k = len(specs)
            _window_frame(mb, cx, z + sill, ww, wh, style, bars=k not in opens)
            specs.append((cx, z + sill, ww, wh, z))
            grid.append((f, i))
        z += h
    H = z

    # the door: frame, fanlight, threshold, a hall behind it
    x0, x1 = dx - DOOR_W / 2 - 0.14, dx + DOOR_W / 2 + 0.14
    mb.ring_xz("ss_white", [(x0, stoop), (x1, stoop), (x1, door_top), (x0, door_top)],
               [(x0 + 0.14, stoop), (x1 - 0.14, stoop), (x1 - 0.14, door_top - 0.14), (x0 + 0.14, door_top - 0.14)],
               0.04, 0.34, skip_bottom=True)
    mb.box("ss_white", (x0 + 0.14, 0.08, stoop + DOOR_H), (x1 - 0.14, 0.3, stoop + DOOR_H + 0.14))
    mb.box("ss_white", (dx - 0.04, 0.1, stoop + DOOR_H + 0.14), (dx + 0.04, 0.25, door_top - 0.14))
    mb.box("ss_sand", (x0 - 0.1, -0.1, door_top), (x1 + 0.1, 0.05, door_top + 0.24))
    _room(mb, "ss_hall", (max(-hw + 0.22, dx - 1.25), T, stoop), (min(hw - 0.22, dx + 1.25), T + 2.6, door_top))

    # the stoop
    if stoop > 0.6:
        lw, d = 1.25, 1.8
        la, lb = max(-hw, dx - lw), min(hw, dx + lw)
        mb.box("ss_stone", (la, -d, 0), (lb, 0, stoop))
        n = max(2, int(round(stoop / 0.3)))
        rise, run = stoop / n, 0.48
        sides = (-1, 1) if stairs == "both" else (side,)
        yf, zr = -d + 0.1, stoop + 1.2
        rail = lambda a, b: mb.cyl("ss_iron", a, b, 0.04, segs=5)                                  # noqa: E731
        post = lambda x, z: mb.cyl("ss_iron", (x, yf, z), (x, yf, z + 1.2), 0.05, segs=5)          # noqa: E731
        if stairs == "front":
            for k in range(1, n):
                mb.box("ss_stone", (la, -d - k * run, 0), (lb, -d - (k - 1) * run, stoop - k * rise))
            sides = ()
        for s in sides:
            e = lb if s > 0 else la
            for k in range(1, n):
                mb.box("ss_stone", (e + s * (k - 1) * run, -d, 0), (e + s * k * run, 0, stoop - k * rise))
            foot = e + s * (n - 1) * run
            post(foot, 0.0)
            post(e, stoop)
            rail((e, yf, zr), (foot, yf, 1.2))
        if stairs == "front":
            closed = (la, lb)
        else:
            rail((la, yf, zr), (lb, yf, zr))                  # along the front of the landing
            closed = [e for e, s in ((la, -1), (lb, 1)) if s not in sides]
        for e in closed:                                      # an end without steps is railed off, back to the wall
            post(e, stoop)
            rail((e, yf, zr), (e, -0.05, zr))
        step = (dx, -d * 0.55, stoop)
    else:
        mb.box("ss_stone", (dx - 1.1, -0.6, 0), (dx + 1.1, 0, stoop))
        step = (dx, -0.3, stoop)

    # the top: gable or cornice, the roof behind it, the hoist beam
    attic = None
    if gable == "cornice":
        mb.box("ss_white", (-hw - 0.12, -0.42, H - 0.25), (hw + 0.12, T, H + 0.55))
        for k in range(nb + 1):
            bx = -hw + 0.25 + (width - 0.5) * k / nb
            mb.box("ss_white", (bx - 0.14, -0.3, H - 0.85), (bx + 0.14, 0, H - 0.25))
        mb.box(roof, (-0.98, 0.1, H + 0.55), (0.98, 2.6, H + 2.5))
        mb.box("ss_white", (-1.0, -0.02, H + 0.55), (1.0, 0.1, H + 2.55))
        mb.prism_xz("ss_white", [(-1.2, H + 2.55), (1.2, H + 2.55), (0, H + 3.3)], -0.2, 0.1)
        mb.prism_xz(roof, [(-1.12, H + 2.5), (1.12, H + 2.5), (0, H + 3.22)], 0.1, 2.6)
        attic, hoist, top, inset, rise = (0.0, H + 1.0, 1.05, 1.2, -0.03), H + 2.4, H + 3.3, 2.6, hw * 0.8
    else:
        prof, hoist, (az, aw, ah) = _gable(gable, hw, H)
        full = prof + [(-x, zz) for x, zz in reversed(prof[:-1])]
        mb.prism_xz(brick, full, 0.0, T)
        _strip(mb, "ss_sand", full, 0.16, -0.08, T + 0.05)
        top = prof[-1][1]
        if gable in ("neck", "bell"):
            mb.box("ss_white", (-hw - 0.08, -0.14, H), (hw + 0.08, T, H + 0.4))
        if gable == "neck":
            scroll = prof[2:8]
            for sx in (1, -1):
                pts = [(sx * prof[7][0], prof[2][1])] + [(sx * x, zz) for x, zz in scroll]
                mb.prism_xz("ss_sand", pts if sx > 0 else pts[::-1], -0.05, T + 0.03)
            zt = prof[8][1]
            mb.prism_xz("ss_sand", [(-prof[9][0], zt), (prof[9][0], zt), (0, top)], -0.06, T + 0.03)
        mb.ring_xz("ss_white", [(-aw / 2 - 0.12, az - 0.12), (aw / 2 + 0.12, az - 0.12), (aw / 2 + 0.12, az + ah + 0.12),
                                (-aw / 2 - 0.12, az + ah + 0.12)],
                   [(-aw / 2, az), (aw / 2, az), (aw / 2, az + ah), (-aw / 2, az + ah)], -0.04, 0.0)
        mb.box("ss_white", (-aw / 2, -0.03, az + ah * 0.55 - 0.04), (aw / 2, 0.0, az + ah * 0.55 + 0.04))
        attic = (0.0, az, aw, ah, -0.02)
        inset, rise = (0.0, hw * 1.08) if gable in ("step", "spout") else (3.0, hw * 0.95)
    mb.box("ss_beam", (-0.13, -1.45, hoist), (0.13, T, hoist + 0.28))
    mb.cyl("ss_iron", (0, -1.25, hoist), (0, -1.25, hoist - 0.45), 0.035, segs=5)
    mb.box("ss_iron", (-0.1, -1.3, hoist - 0.6), (0.1, -1.2, hoist - 0.45))
    y0 = T - 0.1
    mb.add(roof, [(-hw, y0, H), (hw, y0, H), (hw, depth, H), (-hw, depth, H), (0, y0 + inset, H + rise),
                  (0, depth - 0.05, H + rise)], [(0, 4, 5, 3), (1, 2, 5, 4), (0, 1, 4), (2, 3, 5)])
    cx, cy = rnd.choice((-1, 1)) * hw * 0.55, depth * rnd.uniform(0.45, 0.7)
    cz = H + rise * 0.45 + 1.7
    mb.box(brick, (cx - 0.55, cy - 0.45, H), (cx + 0.55, cy + 0.45, cz))
    mb.box("ss_sand", (cx - 0.65, cy - 0.55, cz), (cx + 0.65, cy + 0.55, cz + 0.2))
    for px in (-0.25, 0.25):
        mb.cyl("ss_terracotta", (cx + px, cy, cz + 0.2), (cx + px, cy, cz + 0.65), 0.14, 0.11, segs=6)

    # the shell: party walls a little proud of the front's width (they close the gaps of a leaning row)
    for s in (-1, 1):
        mb.box(brick, (s * (hw + 0.18), T + 0.05, 0), (s * (hw - 0.2), depth, H))
    mb.box(brick, (-hw, depth - 0.3, 0), (hw, depth, H))
    root = mb.build(col)
    root.rotation_mode = "XYZ"

    # panes, fanlight, door, opening windows
    pane, windows, opening = _pane_mesh(), [], {}
    for k, (cx, zs, w, h, zf) in enumerate(specs):
        if k not in opens:
            windows.append(_put(pane, col, (cx, 0.29, zs + h / 2), scale=(w - 0.22, 1.0, h - 0.22), parent=root,
                                name=f"{name}_w{k}"))
            continue
        rm = ca.MB(f"{name}_room{k}")
        _room(rm, "ss_room", (max(-hw + 0.22, cx - w / 2 - 0.9), T, zf),
              (min(hw - 0.22, cx + w / 2 + 0.9), T + 3.2, zs + h + 0.45))
        room = rm.build(col)
        room.parent, room.color = root, (*WARM, 0.0)
        lw, lh = w / 2 - 0.12, h - 0.24
        leaves, panes = [], []
        for hx, rz0, sgn in ((cx - w / 2 + 0.12, 0.0, -1), (cx + w / 2 - 0.12, math.pi, 1)):
            leaf = _put(_leaf_mesh(lw, lh), col, (hx, 0.2, zs + 0.12), rz=rz0, parent=root, name=f"{name}_leaf{k}")
            panes.append(_put(pane, col, (lw / 2, 0.0, lh / 2), scale=(lw - 0.16, 1.0, lh - 0.16), parent=leaf,
                              name=f"{name}_w{k}"))
            leaves.append((leaf, rz0, rz0 + sgn * math.radians(105)))
        windows.append(room)
        opening[k] = {"leaves": leaves, "panes": panes, "room": room, "sill": (cx, 0.0, zs),
                      "floor": (cx, T + 0.9, zf), "width": w - 0.24, "height": lh}
    if attic:
        ax, az, aw, ah, ay = attic
        windows.append(_put(pane, col, (ax, ay, az + ah / 2), scale=(aw, 1.0, ah), parent=root, name=f"{name}_attic"))
        grid.append((floors, 0))
    fanlight = _put(pane, col, (dx, 0.27, stoop + DOOR_H + 0.14 + fan / 2), scale=(DOOR_W, 1.0, fan), parent=root,
                    name=f"{name}_fanlight")
    door = _put(_door_mesh(door_paint), col, (dx - DOOR_W / 2, 0.2, stoop), parent=root, name=f"{name}_door")
    return {"root": root, "windows": windows, "grid": grid, "fanlight": fanlight, "door": door, "open": opening,
            "door_frame": (dx + side * (DOOR_W / 2 + 0.36), -0.01, stoop + 1.5), "door_centre": (dx, 0.0, stoop),
            "door_top": door_top, "step": step, "hoist": (0.0, -1.25, hoist - 0.6), "width": width, "eaves": H,
            "top": top, "depth": depth, "stoop": stoop, "bays": xs, "gable": gable, "colour": colour}


def house_point(house, p):
    """A point of the house's own frame, in the world."""
    return _pt(house["M"], p)


# --------------------------------------------------------------------------
# A row of houses, leaning on each other
# --------------------------------------------------------------------------

KINDS = {
    "canal": dict(widths=(6.4, 8.4), floors=(3, 4, 4), stoop=(1.0, 1.5), floor_h=FLOOR_H, depth=11.0,
                  gables=("step", "neck", "neck", "bell", "bell", "spout", "cornice")),
    "narrow": dict(widths=(5.0, 6.4), floors=(4, 4, 5), stoop=(0.7, 1.2), floor_h=(4.3, 3.8, 3.5, 3.2, 3.0), depth=10.0,
                   gables=("step", "step", "neck", "neck", "bell", "bell", "spout", "spout")),
    "grand": dict(widths=(9.6, 12.4), floors=(4, 4, 5), stoop=(1.5, 1.9), floor_h=(4.8, 4.4, 4.0, 3.5, 3.2), depth=13.0,
                  gables=("neck", "neck", "bell", "cornice", "cornice", "cornice")),
    "low": dict(widths=(5.4, 7.4), floors=(2, 2, 3), stoop=(0.2, 0.2), floor_h=(4.1, 3.5, 3.2), depth=8.0,
                gables=("spout", "spout", "bell", "step", "cornice", "cornice", "neck")),
}


def house_row(n=None, seed=0, col=None, *, kind="canal", at=(0.0, 0.0), yaw=0.0, length=None, lean=1.0, pipes=False,
              heroes=(), name="row", **over):
    """n houses side by side (or as many as fill `length` metres), each different, leaning a little.

    The row starts at `at` and runs along its own +x; the fronts face its -y; yaw (degrees) turns it: 0 = the
    fronts face south, 180 = they face north (and the row runs west), -90 = they face west, 90 = east.
    kind: "canal", "narrow" (De Wallen), "grand" (merchant houses) or "low" (the Jordaan); any of its settings
    (widths, floors, gables, stoop, floor_h, depth) can be overridden by keyword.
    heroes: [(distance along the row, {canal_house keywords})]: the house nearest that distance gets them.
    Returns {"houses": [canal_house dicts, each with "M" (its world matrix), "x" (centre along the row),
    "normal" (the way it faces), "yaw" (the yaw that turns a toy to face the same way)], "windows" (every
    pane), "doors", "door_frames" and "pipes" ([{"pos", "normal", "yaw", "house"}], in the world),
    "length", "matrix"}.
    """
    rnd = random.Random(seed)
    col = col or _col()
    cfg = dict(KINDS[kind], **over)
    widths = []
    while (n is None or len(widths) < n) and (length is None or sum(widths) < length - 0.5 * cfg["widths"][0]):
        widths.append(rnd.uniform(*cfg["widths"]))
        if n is None and length is None:
            break
    if length is not None:
        k = length / sum(widths)
        widths = [w * k for w in widths]
    R = frame(at, yaw)
    starts = [sum(widths[:i]) for i in range(len(widths))]
    hero = {}
    for dist, kw in heroes:
        free = [i for i in range(len(widths)) if i not in hero]
        hero[min(free, key=lambda i: abs(starts[i] + widths[i] / 2 - dist))] = kw
    houses, last_colour, last_gable = [], None, None
    for i, w in enumerate(widths):
        colour = rnd.choice([c for c in BRICKS if c != last_colour])
        gable = rnd.choice([g for g in cfg["gables"] if g != last_gable] or cfg["gables"])
        kw = dict(width=w, floors=rnd.choice(cfg["floors"]), gable=gable, colour=colour, seed=rnd.randrange(1 << 30),
                  depth=cfg["depth"], stoop=rnd.uniform(*cfg["stoop"]), floor_h=cfg["floor_h"], name=f"{name}_{i}")
        if kind == "grand" and int(round(w / 2.5)) % 2:
            kw["stairs"] = "both"
        fwd, sideways, back = rnd.uniform(0.0, 1.5) * lean, rnd.gauss(0.0, 0.45) * lean, rnd.uniform(-0.12, 0.12)
        kw.update(hero.get(i, {}))
        last_colour, last_gable = kw["colour"], kw["gable"]
        h = canal_house(col=col, **kw)
        M = R @ Matrix.Translation((starts[i] + w / 2, back, 0.0)) @ \
            Matrix.Rotation(math.radians(sideways), 4, "Y") @ Matrix.Rotation(math.radians(fwd), 4, "X")
        h["root"].matrix_world = M
        normal = _dir(R, (0, -1))
        h.update(M=M, x=starts[i] + w / 2, normal=normal, yaw=ca.heading(*normal), index=i)
        houses.append(h)
    out = {"houses": houses, "length": sum(widths), "matrix": R, "normal": _dir(R, (0, -1)),
           "windows": [w for h in houses for w in h["windows"]], "doors": [h["door"] for h in houses],
           "door_frames": [{"pos": house_point(h, h["door_frame"]), "normal": h["normal"], "yaw": h["yaw"], "house": h}
                           for h in houses], "pipes": []}
    if pipes:
        mb = ca.MB(name + "_pipes")
        for a, b in zip(houses, houses[1:]):
            if rnd.random() < 0.7:
                x, zt = a["x"] + a["width"] / 2, min(a["eaves"], b["eaves"]) - 0.1
                mb.cyl("ss_zinc", (x, -0.13, 0.0), (x, -0.13, zt), 0.075, segs=6)
                for z in (1.0, zt * 0.5, zt - 0.6):
                    mb.box("ss_zinc", (x - 0.11, -0.2, z), (x + 0.11, 0.0, z + 0.06))
                out["pipes"].append({"pos": _pt(R, (x, -0.21, 1.5)), "normal": out["normal"],
                                     "yaw": ca.heading(*out["normal"]), "house": a})
        if mb.v:
            mb.build(col).matrix_world = R
    return out


# --------------------------------------------------------------------------
# Street furniture
# --------------------------------------------------------------------------

def _lamp_mesh():
    def make():
        mb = ca.MB("street_lamp")
        mb.cyl("ss_iron_green", (0, 0, 0), (0, 0, 0.9), 0.2, 0.13, segs=8)
        mb.cyl("ss_iron_green", (0, 0, 0.9), (0, 0, 4.5), 0.09, 0.065, segs=8)
        mb.cyl("ss_iron_green", (-0.5, 0, 3.95), (0.5, 0, 3.95), 0.035, segs=5)      # the ladder rest
        mb.cyl("ss_iron_green", (0, 0, 4.5), (0, 0, 4.62), 0.2, 0.24, segs=6)
        mb.cyl("ss_lantern", (0, 0, 4.62), (0, 0, 5.38), 0.22, 0.36, segs=6, caps=False)
        mb.cyl("ss_iron_green", (0, 0, 5.38), (0, 0, 5.7), 0.42, 0.1, segs=6)
        mb.cyl("ss_iron_green", (0, 0, 5.7), (0, 0, 5.95), 0.06, 0.02, segs=5)
        return mb
    return _master("street_lamp", make)


LAMP_HEAD = 5.0     # height of the flame


def street_lamp(col, loc, rz=0.0, lit=False):
    """An iron canal lantern. lit: its glass glows (see lamp_light for light that reaches the street)."""
    return _put(_lamp_mesh(), col, loc, rz, colour=(*LANTERN, LANTERN_LEVEL if lit else 0.0), name="street_lamp")


def _elm_mesh(variant):
    def make():
        rnd = random.Random(100 + variant)
        mb = ca.MB("elm")
        for x0, y0, x1, y1 in ((-1.0, -1.0, 1.0, -0.8), (-1.0, 0.8, 1.0, 1.0), (-1.0, -0.8, -0.8, 0.8),
                               (0.8, -0.8, 1.0, 0.8)):
            mb.box("ss_iron", (x0, y0, 0.0), (x1, y1, 0.04))
        mb.box("ss_soil", (-0.8, -0.8, 0.0), (0.8, 0.8, 0.02))
        bend = (rnd.uniform(-0.25, 0.25), rnd.uniform(-0.25, 0.25))
        fork = (bend[0], bend[1], 6.0)
        mb.cyl("ss_bark", (0, 0, 0), (bend[0] * 0.5, bend[1] * 0.5, 2.8), 0.36, 0.28, segs=7)
        mb.cyl("ss_bark", (bend[0] * 0.5, bend[1] * 0.5, 2.8), fork, 0.28, 0.22, segs=7)
        n = 6
        for k in range(n):
            a = 2 * math.pi * (k + rnd.uniform(-0.25, 0.25)) / n
            rad = rnd.uniform(1.7, 2.5)
            c = (fork[0] + rad * math.cos(a), fork[1] + rad * math.sin(a), rnd.uniform(8.2, 10.2))
            mb.cyl("ss_bark", fork, (c[0] * 0.8, c[1] * 0.8, c[2] - 0.6), 0.17, 0.08, segs=5)
            blob(mb, "ss_leaf", c, rnd.uniform(1.7, 2.3), (1.0, 1.0, 0.78), 2, rnd, 0.08)
        blob(mb, "ss_leaf", (fork[0], fork[1], 11.3), 2.3, (1.0, 1.0, 0.8), 2, rnd, 0.08)
        return mb
    return _master(("elm", variant), make, smooth=("ss_leaf",))


def elm(col, loc, seed=0, scale=1.0):
    """An elm in its tree grate, about 13 m tall at scale 1."""
    rnd = random.Random(seed)
    return _put(_elm_mesh(seed % 3), col, loc, rnd.uniform(0, 6.28), scale * rnd.uniform(0.9, 1.08), name="elm")


def _bollard_mesh():
    def make():
        mb = ca.MB("bollard")
        mb.cyl("ss_bollard", (0, 0, 0), (0, 0, 0.95), 0.15, 0.11, segs=8)
        mb.cyl("ss_bollard", (0, 0, 0.95), (0, 0, 1.06), 0.15, 0.15, segs=8)
        mb.cyl("ss_bollard", (0, 0, 1.06), (0, 0, 1.2), 0.11, 0.05, segs=8)
        return mb
    return _master("bollard", make)


def _rail_mesh(length):
    def make():
        mb = ca.MB("railing")
        n = max(1, int(round(length / 1.6)))
        for k in range(n + 1):
            x = length * k / n
            mb.cyl("ss_iron_green", (x, 0, 0), (x, 0, 1.12), 0.05, segs=6)
            mb.cyl("ss_iron_green", (x, 0, 1.12), (x, 0, 1.2), 0.08, 0.03, segs=6)
        for z in (0.58, 1.05):
            mb.cyl("ss_iron_green", (0, 0, z), (length, 0, z), 0.035, segs=5)
        return mb
    return _master(("railing", round(length, 2)), make)


BIKE_PAINTS = ["bike_black", "bike_black", "bike_black", "bike_red", "bike_green", "bike_cream"]


def _bike_mesh(paint):
    def make():
        mb = ca.MB("bike")
        with mb.at(m=Matrix.Scale(BIKE, 4)):
            ca.build_bike(mb, paint, 0.0)
        return mb
    return _master(("bike", paint), make)


def bike(col, loc, rz=0.0, lean=0.0, rnd=None):
    """One city bike: its length along its own y (front wheel at +y), leaning `lean` radians to its +x side."""
    paint = (rnd or random).choice(BIKE_PAINTS)
    return _put(_bike_mesh(paint), col, loc, rz, tilt=(0.0, lean), name="bike")


def rail_run(col, M, x0, x1, y, rnd, bikes=0.6, inland=1, upright=False):
    """An iron railing from x0 to x1 (frame M) with bikes parked nose-on against its `inland` (+y or -y) side.
    Returns {"rail", "bikes" (in order along the rail), "x0", "x1"}."""
    yaw = _yaw(M)
    rail = _put(_rail_mesh(x1 - x0), col, _pt(M, (x0, y, 0)), yaw, name="railing")
    out, x = [], x0 + 0.5
    while x < x1 - 0.4:
        if rnd.random() < bikes:
            jitter = 0.0 if upright else rnd.uniform(-0.2, 0.2)
            out.append(bike(col, _pt(M, (x, y + inland * (0.82 + (0 if upright else rnd.uniform(0, 0.15))), 0)),
                            yaw + (math.pi if inland > 0 else 0.0) + jitter,
                            0.0 if upright else rnd.uniform(-0.14, 0.14), rnd))
        x += 0.8 if upright else rnd.uniform(0.7, 0.95)
    return {"rail": rail, "bikes": out, "x0": x0, "x1": x1}


def _pot_mesh(variant):
    def make():
        rnd = random.Random(40 + variant)
        mb = ca.MB("pot")
        flower = ["ss_flower_red", "ss_flower_pink", "ss_flower_yellow", "ss_flower_white"][variant % 4]
        if variant % 3 == 0:      # a round pot of geraniums
            mb.cyl("ss_terracotta", (0, 0, 0), (0, 0, 0.5), 0.24, 0.33, segs=8)
            blob(mb, "ss_plant", (0, 0, 0.72), 0.42, (1, 1, 0.75), 1)
            for _ in range(6):
                a = rnd.uniform(0, 6.28)
                blob(mb, flower, (0.3 * math.cos(a), 0.3 * math.sin(a), rnd.uniform(0.75, 1.0)), 0.13, sub=1)
        elif variant % 3 == 1:    # a tall hollyhock in a pot
            mb.cyl("ss_terracotta", (0, 0, 0), (0, 0, 0.42), 0.2, 0.27, segs=8)
            mb.cyl("ss_plant", (0, 0, 0.4), (0.05, 0, 2.2), 0.045, 0.03, segs=5)
            blob(mb, "ss_plant", (0, 0, 0.6), 0.34, (1, 1, 0.7), 1)
            for k in range(6):
                a = k * 2.3
                blob(mb, flower, (0.03 + 0.13 * math.cos(a), 0.13 * math.sin(a), 1.0 + k * 0.22), 0.15 - k * 0.012,
                     sub=1)
        else:                     # a wooden trough
            mb.box("ss_wood", (-0.7, -0.24, 0), (0.7, 0.24, 0.42))
            for k in range(4):
                x = -0.5 + k * 0.33
                blob(mb, "ss_plant", (x, 0, 0.55), 0.26, (1, 0.9, 0.8), 1)
                blob(mb, flower, (x + 0.08, -0.08, 0.74), 0.12, sub=1)
                blob(mb, flower, (x - 0.1, 0.07, 0.7), 0.1, sub=1)
        return mb
    return _master(("pot", variant), make, smooth=("ss_plant", "ss_flower_red", "ss_flower_pink", "ss_flower_yellow",
                                                   "ss_flower_white"))


def flower_pot(col, loc, variant=0, rz=0.0, scale=1.0):
    return _put(_pot_mesh(variant % 12), col, loc, rz, scale, name="pot")


def bench(col, loc, rz=0.0):
    """A wooden street bench for toys: 2.8 m long, seat at 0.62 m; you sit facing its -y."""
    def make():
        mb = ca.MB("bench")
        for x in (-1.15, 1.15):
            mb.box("ss_iron", (x - 0.05, -0.36, 0), (x + 0.05, 0.3, 0.6))
            mb.box("ss_iron", (x - 0.05, 0.22, 0.6), (x + 0.05, 0.32, 1.25))
        for y in (-0.3, -0.1, 0.1):
            mb.box("ss_wood", (-1.4, y - 0.085, 0.6), (1.4, y + 0.085, 0.66))
        for z in (0.86, 1.1):
            mb.box("ss_wood", (-1.4, 0.2, z - 0.09), (1.4, 0.26, z + 0.09))
        return mb
    return _put(_master("bench", make), col, loc, rz, name="bench")


def mooring_post(col, loc, water_z=WATER_Z, top=0.25):
    """A wooden pile in the water with a white head; a heron can stand on it. loc = (x, y); returns
    (object, the top)."""
    def make():
        mb = ca.MB("mooring_post")
        mb.cyl("ss_pile", (0, 0, -4.0), (0, 0, -0.35), 0.24, 0.22, segs=8)
        mb.cyl("ss_wood_white", (0, 0, -0.35), (0, 0, 0.0), 0.22, 0.22, segs=8)
        return mb
    ob = _put(_master("mooring_post", make), col, (loc[0], loc[1], top), name="mooring_post")
    return ob, (loc[0], loc[1], top)


def neon_cup(col, loc, rz=0.0, scale=1.0, colour=GREEN, level=NEON_LEVEL):
    """A neon sign without a word: a cup on a saucer and two curls of steam, on a dark board. Faces -y."""
    def make():
        mb = ca.MB("neon_cup")
        mb.box("ss_iron", (-0.95, 0.02, -0.3), (0.95, 0.1, 1.4))
        lines = [[(-0.46, 0.62), (-0.38, 0.1), (-0.24, 0.0), (0.24, 0.0), (0.38, 0.1), (0.46, 0.62), (-0.46, 0.62)],
                 [(0.44, 0.5), (0.68, 0.48), (0.74, 0.3), (0.62, 0.16), (0.4, 0.14)],
                 [(-0.62, -0.12), (0.62, -0.12)],
                 [(-0.18, 0.76), (-0.06, 0.9), (-0.2, 1.04), (-0.08, 1.2)],
                 [(0.12, 0.76), (0.24, 0.9), (0.1, 1.04), (0.22, 1.2)]]
        for line in lines:
            for a, b in zip(line, line[1:]):
                mb.cyl("ss_neon", (a[0], -0.03, a[1]), (b[0], -0.03, b[1]), 0.035, segs=5)
        return mb
    return _put(_master("neon_cup", make), col, loc, rz, scale, colour=(*colour, level), name="neon_cup")


# --------------------------------------------------------------------------
# Water, quays, bridges, boats
# --------------------------------------------------------------------------

def canal(length, width, col=None, *, at=(0.0, 0.0), yaw=0.0, water_z=WATER_Z, name="canal"):
    """The water of a canal: `length` along the frame's x from 0, `width` across, centred on y = 0."""
    mb = ca.MB(name)
    mb.add("water", [(0, -width / 2, 0), (length, -width / 2, 0), (length, width / 2, 0), (0, width / 2, 0)],
           [(0, 1, 2, 3)])
    ob = mb.build(col or _col())
    ob.matrix_world = frame(at, yaw, water_z)
    return ob


def quay(length, col=None, *, width=10.0, at=(0.0, 0.0), yaw=0.0, seed=0, sidewalk=2.6, tree_step=13.0,
         lamp_step=None, rails=0.6, bikes=0.6, bollard_step=3.2, skip=(), lit=False, tree_scale=1.0, tree_y=1.9,
         lamp_y=1.25, rail_y=0.78, wall=3.4, name="quay"):
    """A canal quay: a brick quay wall with a stone cap, a cobbled road, a paved strip along the houses, and along
    the water elms in tree grates, iron lanterns, railings with parked bikes; bollards along the paving.

    Its frame: x along the water's edge from 0 to length, +y inland to `width`, the water at y < 0, street at
    z = 0. skip: [(x0, x1)] stretches left bare (a bridge lands there). lit: the lanterns glow. tree_step and
    lamp_step (default: the same, so they alternate) space the elms and lanterns; tree_y, lamp_y, rail_y are their
    distances from the water's edge.
    Returns {"ground", "lamps" [(object, where its flame is)], "trees", "rails" [rail_run dicts], "bikes",
    "bollards", "matrix"}; positions in the world.
    """
    rnd = random.Random(seed)
    col = col or _col()
    M = frame(at, yaw)
    mb = ca.MB(name)
    mb.box("ss_cobble", (0, 0.45, -0.5), (length, width - sidewalk, 0.0))
    mb.box("ss_slab", (0, width - sidewalk, -0.5), (length, width, 0.0))
    mb.box("ss_stone", (0, width - sidewalk - 0.14, -0.3), (length, width - sidewalk, 0.012))
    mb.box("ss_stone", (0, -0.08, -0.34), (length, 0.5, 0.04))
    mb.box("ss_brick_quay", (0, 0.0, -wall), (length, 0.45, -0.34))
    ground = mb.build(col)
    ground.matrix_world = M
    clear = lambda x, pad=0.0: all(not (a - pad < x < b + pad) for a, b in skip)   # noqa: E731
    out = {"ground": ground, "lamps": [], "trees": [], "rails": [], "bikes": [], "bollards": [], "matrix": M}
    marks = []
    x = tree_step * 0.5
    while x < length - 1.0:
        if clear(x, 1.5):
            out["trees"].append(elm(col, _pt(M, (x, tree_y, 0)), rnd.randrange(999), tree_scale))
            marks.append((x, "tree"))
        x += tree_step
    x = lamp_step or tree_step
    while x < length - 1.0:
        lx = x + (3.0 if any(abs(x - m[0]) < 2.6 for m in marks) else 0.0)
        if clear(lx, 1.5):
            p = _pt(M, (lx, lamp_y, 0))
            out["lamps"].append((street_lamp(col, p, lit=lit), (p[0], p[1], LAMP_HEAD)))
            marks.append((lx, "lamp"))
        x += lamp_step or tree_step
    marks.sort()
    edges = [0.5] + [m[0] for m in marks] + [length - 0.5]
    kinds = [None] + [m[1] for m in marks] + [None]
    for i, (a, b) in enumerate(zip(edges, edges[1:])):
        a, b = a + (1.5 if kinds[i] == "tree" else 0.7), b - (1.5 if kinds[i + 1] == "tree" else 0.7)
        n = int((b - a) / 1.6)
        if n >= 2 and rnd.random() < rails and clear(a, 0.5) and clear(b, 0.5) and clear((a + b) / 2):
            run = rail_run(col, M, a, a + n * 1.6, rail_y, rnd, bikes)
            out["rails"].append(run)
            out["bikes"] += run["bikes"]
    x = bollard_step * 0.5
    while x < length:
        if clear(x, 0.5):
            out["bollards"].append(_put(_bollard_mesh(), col, _pt(M, (x, width - sidewalk - 0.42, 0)), name="bollard"))
        x += bollard_step
    return out


def humpback_bridge(col=None, *, span=10.0, width=7.0, rise=1.5, ramp=2.0, arches=1, water_z=WATER_Z, seed=0,
                    name="humpback"):
    """A brick humpback bridge with sandstone arch rings and iron railings.

    Its frame: it crosses along x (the middle of the canal at 0, the quay edges at +-span/2, the ramps run
    `ramp` further), `width` across in y, street level z = 0. Returns {"root", "height" (function: the road's z
    at a distance x from the middle), "rise", "half" (where the ramps meet the street), "width"}.
    """
    col = col or _col()
    half, hw, base = span / 2 + ramp, width / 2, water_z - 2.0
    top = lambda x: rise * 0.5 * (1 + math.cos(math.pi * min(1.0, abs(x) / half)))   # noqa: E731
    pier = 1.5
    a = (span - (arches - 1) * pier) / arches
    centres = [-span / 2 + a / 2 + i * (a + pier) for i in range(arches)]
    zs = water_z + 0.1
    mb = ca.MB(name)

    def tops(x0, x1):
        n = max(2, int((x1 - x0) / 0.7))
        return [(x0 + (x1 - x0) * i / n, top(x0 + (x1 - x0) * i / n)) for i in range(n + 1)]

    cuts = [-half] + [c + s * a / 2 for c in centres for s in (-1, 1)] + [half]
    for i in range(0, len(cuts), 2):       # the solid parts: abutments and piers
        t = tops(cuts[i], cuts[i + 1])
        mb.prism_xz("ss_brick_quay", [(cuts[i], base), (cuts[i + 1], base)] + t[::-1], -hw, hw)
    for c in centres:                      # the arches
        crown = min(top(c + d) for d in (-a / 4, 0, a / 4)) - 0.55
        arc = [(c - a / 2 + a * i / 14, zs + (crown - zs) * math.sqrt(max(0.0, 1 - (2 * i / 14 - 1) ** 2)))
               for i in range(15)]
        mb.prism_xz("ss_brick_quay", arc + tops(c - a / 2, c + a / 2)[::-1], -hw, hw)
        for y0, y1 in ((-hw - 0.07, -hw + 0.2), (hw - 0.2, hw + 0.07)):
            _strip(mb, "ss_sand", arc[::-1], 0.34, y0, y1)
    road = tops(-half, half)
    for (x0, z0), (x1, z1) in zip(road, road[1:]):
        mb.add("ss_cobble", [(x0, -hw + 0.4, z0 + 0.02), (x1, -hw + 0.4, z1 + 0.02), (x1, hw - 0.4, z1 + 0.02),
                             (x0, hw - 0.4, z0 + 0.02)], [(0, 1, 2, 3)])
        for s in (-1, 1):
            mb.add("ss_sand", [(x0, s * hw - 0.1 * s, z0), (x1, s * hw - 0.1 * s, z1), (x1, s * (hw - 0.42), z1),
                               (x0, s * (hw - 0.42), z0), (x0, s * hw + 0.1 * s, z0 + 0.2), (x1, s * hw + 0.1 * s, z1 + 0.2),
                               (x1, s * (hw - 0.42), z1 + 0.2), (x0, s * (hw - 0.42), z0 + 0.2)],
                   [(4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (0, 4, 7, 3), (1, 2, 6, 5)])
    n = max(4, int(round(2 * (half - 0.4) / 1.5)))
    posts = [(-half + 0.4 + (2 * half - 0.8) * i / n) for i in range(n + 1)]
    for s in (-1, 1):
        y = s * (hw - 0.16)
        for x in posts:
            mb.cyl("ss_iron_green", (x, y, top(x) + 0.2), (x, y, top(x) + 1.4), 0.055, segs=6)
        for x0, x1 in zip(posts, posts[1:]):
            for z in (0.78, 1.3):
                mb.cyl("ss_iron_green", (x0, y, top(x0) + z), (x1, y, top(x1) + z), 0.04, segs=5)
    root = mb.build(col)
    root.rotation_mode = "XYZ"
    return {"root": root, "height": top, "rise": rise, "half": half, "width": width, "span": span}


def houseboat(col=None, *, length=17.0, beam=4.8, paint="ss_boat_teal", quay_side=1, quay_gap=0.6, quay_h=-WATER_Z,
              seed=0, name="houseboat"):
    """A moored houseboat: a black barge hull, a wooden cabin with a flat roof and roof garden, an open deck at
    the bow that a toy can stand on, a gangplank to the quay.

    Its frame: along x (bow at +x), origin amidships on the waterline. quay_side: +1 if the quay is on its +y
    side. Returns {"root", "deck" (the middle of the open deck, in its frame), "deck_size" (x, y), "door"
    (the cabin door's foot), "plank" (the quay end of the gangplank), "length", "beam"}.
    """
    col = col or _col()
    rnd = random.Random(seed)
    L, b = length, beam
    mb = ca.MB(name)
    mid = [(-b * 0.44, -0.55), (b * 0.44, -0.55), (b / 2, 0.5), (-b / 2, 0.5)]
    bow = [(-b * 0.12, -0.15), (b * 0.12, -0.15), (b * 0.2, 0.66), (-b * 0.2, 0.66)]
    stern = [(-b * 0.38, -0.4), (b * 0.38, -0.4), (b * 0.46, 0.52), (-b * 0.46, 0.52)]
    ca.loft_yz(mb, "ss_boat_hull", stern, -L / 2, mid, -L / 2 + 1.2, True, False)
    ca.loft_yz(mb, "ss_boat_hull", mid, -L / 2 + 1.2, mid, L / 2 - 3.0, False, False)
    ca.loft_yz(mb, "ss_boat_hull", mid, L / 2 - 3.0, bow, L / 2, False, True)
    D = 0.56
    mb.box("ss_deck", (-L / 2 + 0.4, -b / 2 + 0.22, 0.5), (L / 2 - 3.0, b / 2 - 0.22, D))
    for s in (-1, 1):
        mb.box("ss_boat_red", (-L / 2 + 1.2, s * b / 2, 0.3), (L / 2 - 3.0, s * (b / 2 + 0.05), 0.5))
    xa, xb, cw, zr = -L / 2 + 1.0, L / 2 - 7.8, b / 2 - 0.55, 3.2
    mb.box(paint, (xa, -cw, D), (xb, cw, zr))
    mb.box("ss_boat_roof", (xa - 0.25, -cw - 0.25, zr), (xb + 0.6, cw + 0.25, zr + 0.16))
    k, x = 0, xa + 1.3
    while x + 1.5 < xb - 0.4:
        for s in (-1, 1):
            mb.box("ss_white", (x - 0.1, s * cw, 1.45), (x + 1.6, s * (cw + 0.03), 2.65))
            mb.box("ss_dark_glass", (x, s * cw, 1.55), (x + 1.5, s * (cw + 0.05), 2.55))
        x += 2.5
        k += 1
    mb.box("ss_white", (xb, -1.55, D), (xb + 0.03, -0.25, 2.85))                # the cabin door, to the deck
    mb.box("ss_paint_green", (xb, -1.45, D), (xb + 0.05, -0.35, 2.75))
    mb.box("ss_white", (xb, 0.25, 1.45), (xb + 0.03, 1.55, 2.65))
    mb.box("ss_dark_glass", (xb, 0.35, 1.55), (xb + 0.05, 1.45, 2.55))
    for s in (-1, 1):                                                              # corner boards, a stern window
        for x in (xa, xb):
            mb.box("ss_white", (x - 0.04, s * cw - 0.1 * s, D), (x + 0.04, s * (cw + 0.04), zr))
    mb.box("ss_white", (xa - 0.03, -0.95, 1.45), (xa, 0.95, 2.65))
    mb.box("ss_dark_glass", (xa - 0.05, -0.85, 1.55), (xa, 0.85, 2.55))
    mb.box("ss_wood", (xa - 0.4, -0.9, 1.05), (xa, 0.9, 1.4))
    for i in range(4):
        blob(mb, "ss_plant", (xa - 0.2, -0.6 + i * 0.4, 1.5), 0.24, sub=1)
        blob(mb, ("ss_flower_red", "ss_flower_yellow")[i % 2], (xa - 0.28, -0.55 + i * 0.4, 1.68), 0.11, sub=1)
    mb.cyl("ss_iron", (xa + 1.4, 0.7, zr), (xa + 1.4, 0.7, zr + 1.2), 0.11, segs=6)   # stovepipe
    mb.cyl("ss_iron", (xa + 1.4, 0.7, zr + 1.2), (xa + 1.4, 0.7, zr + 1.32), 0.2, 0.2, segs=6)
    for i in range(4):                                                               # the roof garden
        px, py = xa + 3.0 + i * 1.5, rnd.choice((-1, 1)) * rnd.uniform(0.3, cw - 0.5)
        mb.cyl("ss_terracotta", (px, py, zr + 0.16), (px, py, zr + 0.56), 0.2, 0.27, segs=7)
        blob(mb, "ss_plant", (px, py, zr + 0.8), rnd.uniform(0.32, 0.5), (1, 1, 0.8), 1)
    open_a, open_b = xb + 0.6, L / 2 - 3.0
    ws = -quay_side                                                                 # the water side
    for x in (open_a + 0.2, (open_a + open_b) / 2, open_b - 0.1):
        mb.cyl("ss_wood_white", (x, ws * (b / 2 - 0.15), D), (x, ws * (b / 2 - 0.15), D + 1.0), 0.05, segs=5)
    mb.cyl("ss_wood_white", (open_a + 0.2, ws * (b / 2 - 0.15), D + 1.0), (open_b - 0.1, ws * (b / 2 - 0.15), D + 1.0),
           0.04, segs=5)
    mb.cyl("ss_terracotta", (open_b - 0.6, ws * (b / 2 - 0.8), D), (open_b - 0.6, ws * (b / 2 - 0.8), D + 0.5), 0.26,
           0.34, segs=7)
    blob(mb, "ss_plant", (open_b - 0.6, ws * (b / 2 - 0.8), D + 0.85), 0.5, (1, 1, 0.9), 1)
    blob(mb, "ss_flower_red", (open_b - 0.45, ws * (b / 2 - 0.95), D + 1.2), 0.16, sub=1)
    for x in (L / 2 - 1.5, -L / 2 + 0.7):
        mb.cyl("ss_iron", (x, 0, 0.5), (x, 0, 1.0), 0.1, 0.13, segs=6)
    for x in (-L / 4, 0.5, L / 4):
        yq = quay_side * (b / 2 + 0.1)
        mb.cyl("tyre", (x, yq - 0.09, 0.1), (x, yq + 0.09, 0.1), 0.4, segs=10)
    px = (open_a + open_b) / 2 + 0.9
    plank = (px, quay_side * (b / 2 + quay_gap + 0.7), quay_h + 0.03)
    _slab(mb, "ss_wood", (px, quay_side * (b / 2 - 0.5), D + 0.06), plank, 1.1, 0.08)
    root = mb.build(col)
    root.rotation_mode = "XYZ"
    me = root.data
    ids = {i for i, m in enumerate(me.materials) if m.name in ("ss_plant", "ss_flower_red", "ss_flower_yellow")}
    me.polygons.foreach_set("use_smooth", [p.material_index in ids for p in me.polygons])
    return {"root": root, "deck": ((open_a + open_b) / 2, 0.0, D), "deck_size": (open_b - open_a, b - 0.6),
            "door": (xb + 0.3, -0.9, D), "plank": plank, "length": L, "beam": b}


def drawbridge(angle=0.0, col=None, *, span=24.0, width=6.5, leaf=5.6, leaves=2, tower=8.2, back=4.2,
               water_z=WATER_Z, name="drawbridge"):
    """A white wooden Dutch drawbridge: fixed spans on piles, one or two lifting decks, portals with overhead
    balance beams and chains. angle (degrees): 0 = down, about 70 = up.

    Its frame: it crosses along x (the middle of the opening at 0, the banks at +-span/2), `width` across in y,
    the roadway at z = 0. Returns {"root" (place and turn this), "deck" (the first lifting deck object),
    "decks", "beams", "chains", "halves", "angle", "leaf", "edges" (x of the two fixed ends at the opening),
    "width", "tower"}. Raise or lower it with pose_drawbridge(bridge, angle[, frame]).
    """
    col = col or _col()
    root = _empty(name, col)
    hw = width / 2
    yp, yo = hw + 0.32, hw + 0.74          # the line of the portal posts, and of the beams and chains outside them
    gap = (-leaf, leaf) if leaves == 2 else (-leaf / 2, leaf / 2)
    W = "ss_wood_white"

    mb = ca.MB(name + "_fixed")
    for x0, x1 in ((-span / 2 - 1.2, gap[0]), (gap[1], span / 2 + 1.2)):
        mb.box("ss_deck", (x0, -hw, -0.26), (x1, hw, 0.0))
        for s in (-1, 1):
            mb.box(W, (x0, s * hw, -0.5), (x1, s * (hw + 0.2), 0.08))
            n = max(2, int(round((x1 - x0 - 1.0) / 2.1)))
            a, b = (x0 + 0.3, x1 - 0.75) if x1 <= 0 else (x0 + 0.75, x1 - 0.3)
            for k in range(n + 1):
                x = a + (b - a) * k / n
                mb.box(W, (x - 0.09, s * (hw + 0.01), 0.0), (x + 0.09, s * (hw + 0.19), 1.32))
            for z0, z1 in ((1.2, 1.32), (0.6, 0.7)):
                mb.box(W, (a, s * (hw + 0.04), z0), (b, s * (hw + 0.16), z1))
        xs = [x for x in (x0 + 1.4 + 3.3 * k for k in range(12)) if x < x1 - 1.0] + [x1 - 0.35 if x1 <= 0 else x0 + 0.35]
        for x in xs:
            if abs(x) > span / 2 - 0.4:
                continue
            for y in (-hw + 0.35, 0.0, hw - 0.35):
                mb.cyl("ss_pile", (x, y, -0.5), (x, y, water_z - 2.5), 0.2, segs=7)
            mb.box(W, (x - 0.2, -hw - 0.1, -0.62), (x + 0.2, hw + 0.1, -0.26))
            mb.cyl(W, (x, -hw + 0.35, -0.7), (x, hw - 0.35, water_z + 0.25), 0.09, segs=4)
            mb.cyl(W, (x, hw - 0.35, -0.7), (x, -hw + 0.35, water_z + 0.25), 0.09, segs=4)
    fixed = mb.build(col)
    fixed.parent = root

    def portal():
        pm = ca.MB(name + "_portal")
        for s in (-1, 1):
            pm.box(W, (-0.22, s * yp - 0.2, -0.5), (0.22, s * yp + 0.2, tower - 0.1))
            pm.cyl(W, (-0.05, s * yp, 2.9), (-1.9, s * yp, 0.05), 0.14, segs=4)
            pm.cyl(W, (0.0, s * (yp - 0.15), tower - 2.2), (0.0, s * (yp - 1.7), tower - 0.75), 0.13, segs=4)
            pm.box(W, (-0.3, s * yp - 0.28, tower - 0.1), (0.3, s * yp + 0.28, tower + 0.02))
        pm.box(W, (-0.2, -yp - 0.2, tower - 0.95), (0.2, yp + 0.2, tower - 0.55))
        pm.cyl("ss_iron", (0, -yo - 0.22, tower), (0, yo + 0.22, tower), 0.09, segs=6)
        return pm

    def deck():
        dm = ca.MB(name + "_deck")
        dm.box("ss_deck", (0.03, -hw, -0.26), (leaf - 0.03, hw, 0.0))
        for s in (-1, 1):
            dm.box(W, (0.03, s * hw, -0.34), (leaf - 0.03, s * (hw + 0.2), 0.08))
            for x in (0.6, leaf / 2, leaf - 0.5):
                dm.box(W, (x - 0.08, s * (hw + 0.02), 0.0), (x + 0.08, s * (hw + 0.18), 1.2))
            for z0, z1 in ((1.1, 1.2), (0.55, 0.64)):
                dm.box(W, (0.6, s * (hw + 0.05), z0), (leaf - 0.5, s * (hw + 0.15), z1))
            dm.box(W, (leaf - 0.5, s * hw, -0.3), (leaf - 0.1, s * (yo + 0.12), -0.02))
        dm.box(W, (leaf - 0.4, -hw, -0.4), (leaf - 0.05, hw, -0.26))
        return dm

    def balance():
        bm_ = ca.MB(name + "_balance")
        for s in (-1, 1):
            bm_.box(W, (-back, s * yo - 0.15, -0.21), (leaf - 0.05, s * yo + 0.15, 0.21))
        bm_.box(W, (leaf - 0.45, -yo, -0.1), (leaf - 0.2, yo, 0.1))
        bm_.box(W, (-back, -yo + 0.15, -0.6), (-back + 1.5, yo - 0.15, 0.22))        # the counterweight
        bm_.box("ss_iron", (-back - 0.04, -yo + 0.3, -0.5), (-back, yo - 0.3, 0.12))
        return bm_

    def chain():
        cm = ca.MB(name + "_chain")
        cm.cyl("ss_iron", (0, 0, 0), (0, 0, -tower + 0.02), 0.04, segs=5)
        return cm

    halves = []
    for hx, rz in ([(-leaf, 0.0), (leaf, math.pi)] if leaves == 2 else [(-leaf / 2, 0.0)]):
        h = _empty(name + "_half", col, root)
        h.location, h.rotation_euler = (hx, 0, 0), (0, 0, rz)
        _put(_master((name, "portal", tower, width), portal), col, parent=h)
        d = _put(_master((name, "deck", leaf, width), deck), col, parent=h, name=name + "_deck")
        bal = _put(_master((name, "balance", leaf, back, width), balance), col, (0, 0, tower), parent=h,
                   name=name + "_balance")
        chains = [_put(_master((name, "chain", tower), chain), col, (leaf - 0.3, sy * yo, 0.0), parent=bal,
                       name=name + "_chain") for sy in (-1, 1)]       # they hang from the beam ends
        halves.append({"root": h, "deck": d, "balance": bal, "chains": chains})
    out = {"root": root, "halves": halves, "deck": halves[0]["deck"], "decks": [h["deck"] for h in halves],
           "beams": [h["balance"] for h in halves], "chains": [c for h in halves for c in h["chains"]],
           "leaf": leaf, "tower": tower, "width": width, "span": span, "edges": gap, "angle": angle}
    pose_drawbridge(out, angle)
    return out


def pose_drawbridge(bridge, angle, frame_no=None):
    """Raise the decks to `angle` degrees (0 = down, about 70 = up): decks, balance beams and chains move
    together. With frame_no, keyframes are set."""
    a = math.radians(angle)
    for h in bridge["halves"]:
        h["deck"].rotation_euler = h["balance"].rotation_euler = (0.0, -a, 0.0)
        for c in h["chains"]:
            c.rotation_euler = (0.0, a, 0.0)      # they stay plumb under the beam ends
        if frame_no is not None:
            for ob in (h["deck"], h["balance"], *h["chains"]):
                ob.keyframe_insert("rotation_euler", frame=frame_no)
    bridge["angle"] = angle


def backdrop(col, M, x0, x1, y, seed=0, heights=(13.0, 22.0), name="backdrop"):
    """Plain blocks of town beyond the end of a row (frame M: along x from x0 to x1, fronts on the line y, the
    blocks behind it at +y): they close the view, nothing more."""
    rnd = random.Random(seed)
    mb = ca.MB(name)
    x = x0
    while x < x1:
        w, h = rnd.uniform(6.0, 11.0), rnd.uniform(*heights)
        mat = rnd.choice(["ss_town", "ss_town_b", brick_mat(BRICKS[1]), brick_mat(BRICKS[3])])
        mb.box(mat, (x, y, 0), (x + w, y + 11.0, h))
        mb.prism_xz("ss_town_roof", [(x, h), (x + w, h), (x + w / 2, h + w * 0.55)], y, y + 11.0)
        for z in [2.4 + 3.9 * k for k in range(int((h - 3.0) / 3.9))]:
            for k in range(int(w / 2.5)):
                cx = x + w * (k + 0.5) / int(w / 2.5)
                mb.box("ss_white", (cx - 0.85, y - 0.03, z - 0.1), (cx + 0.85, y, z + 2.5))
                mb.box("ss_dark_glass", (cx - 0.7, y - 0.05, z), (cx + 0.7, y - 0.03, z + 2.4))
        x += w
    ob = mb.build(col)
    ob.matrix_world = M
    return ob


# --------------------------------------------------------------------------
# Light
# --------------------------------------------------------------------------

def light_soft_morning(scene, to_sun=(0.814, -0.296, 0.5)):
    """Wednesday: a soft, low morning sun down the street; long soft shadows, a pale sky."""
    sb.sky(scene, zen=(0.15, 0.32, 0.74), hor=(0.56, 0.66, 0.82), strength=0.9, to_sun=to_sun, glow=(1.15, 1.0, 0.86),
           glow_from=0.2, glow_pow=2.5, cloud=(0.95, 0.93, 0.92), cloud_lit=(1.3, 1.22, 1.1), cover=(0.60, 0.86, 0.55),
           seen=0.9, spread=0.6)
    sb.sun(scene, to_sun, (1.0, 0.86, 0.68), 6.0, 6.0)
    sb.set_look(scene, "Medium High Contrast", 0.0)


def light_night(scene):
    """Tuesday, 02:40: a deep blue sky that still shows the gables, a little moon; the lamps do the rest."""
    sb.sky(scene, zen=(0.010, 0.022, 0.085), hor=(0.035, 0.055, 0.15), strength=1.0, seen=1.6, spread=0.6, mottle=0.25)
    sb.sun(scene, (-0.35, 0.40, 0.84), (0.55, 0.68, 1.0), 0.25, 5.0)
    sb.set_look(scene, "Medium High Contrast", 0.8)


# --------------------------------------------------------------------------
# The three sets
# --------------------------------------------------------------------------

def _stand(h, back=0.0):
    """Where a toy stands at a house's door, in the world (back: metres further out from the door)."""
    x, y, z = h["step"]
    return house_point(h, (x, y - back, z))


def set_jordaan_morning(seed=3):
    """Film 3, Wednesday: Greet's street in the Jordaan. No canal: two rows of low houses across a cobbled
    street that runs east-west (x), closed by a cross street at each end. The sun comes down the street from
    the east-south-east; the north row (Greet's) is in the light.

    Keys: scene, cam, col, grade, cams {wide, door, travel_a, travel_b}, door_frames (every door of the two rows:
    {"pos", "normal", "yaw", "house"}), pipes (drainpipes, same shape), greet_house, greet_door (hinged;
    rotation_euler.z = greet_door_open opens it inwards), greet_door_open, greet_step, greet_inside, greet_yaw,
    greet_normal, doors, windows, north, south (the house_row dicts), street {x0, x1, half}, bench, bench_seat,
    tree, bikes, pots.
    """
    scene, cam = begin()
    col = _col()
    rnd = random.Random(seed)
    X0, X1, HALF, ROAD = -38.0, 38.0, 5.6, 3.8
    g = ca.MB("ground")
    g.box("ss_slab", (-140, -140, -0.6), (140, 140, -0.012))
    g.box("ss_cobble", (X0 - 9.4, -ROAD, -0.5), (X1 + 9.4, ROAD, 0.0))
    for x in (X0 - 9.4, X1 + 1.6):
        g.box("ss_cobble", (x, -90, -0.5), (x + 7.8, 90, 0.0))
    for s in (-1, 1):
        g.box("ss_stone", (X0 - 1.6, s * ROAD, -0.3), (X1 + 1.6, s * (ROAD + 0.14), 0.012))
    g.build(col)

    hero = dict(gable="bell", floors=2, colour=BRICKS[0], door_paint="ss_door_green", width=6.6, seed=77)
    north = house_row(seed=seed, col=col, kind="low", at=(X0, HALF), yaw=0.0, length=X1 - X0, pipes=True,
                      heroes=[(34.0, hero)], name="north")
    south = house_row(seed=seed + 1, col=col, kind="low", at=(X1, -HALF), yaw=180.0, length=X1 - X0, pipes=True,
                      name="south")
    east = house_row(seed=seed + 2, col=col, kind="low", at=(X1 + 9.6, 30.0), yaw=-90.0, length=60.0, floors=(3, 3, 2),
                     name="east")
    west = house_row(seed=seed + 3, col=col, kind="low", at=(X0 - 9.6, -30.0), yaw=90.0, length=60.0, floors=(3, 3, 2),
                     name="west")
    greet = next(h for h in north["houses"] if h["gable"] == "bell" and h["colour"] == BRICKS[0] and
                 abs(h["x"] - 34.0) < 8.0)

    # the street's own things: pots at the doors, bikes against the fronts, a tree, a bench
    pots, bikes = [], []
    seat = north["houses"][greet["index"] + 1]          # the bench stands under the neighbour's window
    for row in (north, south):
        for h in row["houses"]:
            dx = h["door_centre"][0]
            for s in (-1, 1):
                if rnd.random() < 0.62:
                    p = house_point(h, (dx + s * (DOOR_W / 2 + rnd.uniform(0.55, 0.8)), -0.42, 0))
                    pots.append(flower_pot(col, p, rnd.randrange(12), rnd.uniform(0, 6.28), rnd.uniform(0.9, 1.25)))
            far = max(h["bays"], key=lambda bx: abs(bx - dx))
            roll = rnd.random()
            if h is seat:
                continue
            if roll < 0.3 and h is not greet:
                p = house_point(h, (far + rnd.uniform(-0.3, 0.3), -0.52, 0))
                turn = rnd.choice((-1, 1))                       # leaning on the wall, nose east or west
                bikes.append(bike(col, p, _yaw(row["matrix"]) + turn * math.pi / 2, turn * math.radians(9), rnd))
            elif roll < 0.7:
                p = house_point(h, (far, -0.45, 0))
                pots.append(flower_pot(col, p, rnd.choice((2, 5, 8, 11, 1, 4)), _yaw(row["matrix"]), rnd.uniform(1.0, 1.3)))
    tree_at = (greet["M"].translation.x + 17.0, HALF - 2.1, 0.0)
    tree = elm(col, tree_at, seed=1, scale=0.72)
    gx = greet["M"].translation.x
    bench_at = house_point(seat, (max(seat["bays"], key=lambda bx: abs(bx - seat["door_centre"][0])), -0.8, 0.0))
    bn = bench(col, bench_at, math.pi)       # against the neighbour's front, facing the street
    M0 = frame((gx - 16.0, -HALF + 1.3), 0.0)
    rack = rail_run(col, M0, 0.0, 3.2, 0.0, rnd, bikes=1.0, inland=1)
    bikes += rack["bikes"]

    light_soft_morning(scene)
    step = _stand(greet)
    n = greet["normal"]
    out = {
        "scene": scene, "cam": cam, "col": col, "grade": "eq=saturation=0.82",
        "cams": {
            "wide": ((X0 + 5.0, -1.2, 5.6), (X1, 1.2, 5.0), 24.0),
            "door": ((step[0] - 3.5, step[1] - 8.2, 2.3), (step[0] + 0.3, step[1] + 0.5, 2.1), 35.0),
            "travel_a": ((gx - 20.0, -1.2, 2.4), (gx - 14.0, HALF, 2.2), 32.0),
            "travel_b": ((gx + 14.0, -1.2, 2.4), (gx + 20.0, HALF, 2.2), 32.0),
        },
        "door_frames": sorted(north["door_frames"] + south["door_frames"], key=lambda d: d["pos"][0]),
        "pipes": sorted(north["pipes"] + south["pipes"], key=lambda d: d["pos"][0]),
        "greet_house": greet, "greet_door": greet["door"], "greet_door_open": math.radians(100),
        "greet_step": step, "greet_inside": house_point(greet, (greet["door_centre"][0], T + 1.0, greet["stoop"])),
        "greet_yaw": greet["yaw"], "greet_normal": n,
        "doors": north["doors"] + south["doors"], "windows": north["windows"] + south["windows"],
        "north": north, "south": south, "east": east, "west": west,
        "street": {"x0": X0, "x1": X1, "half": HALF, "road": ROAD},
        "bench": bn, "bench_seat": (bench_at[0], bench_at[1] - 0.1, 0.62), "tree": tree_at, "bikes": bikes, "pots": pots,
    }
    return out


def set_canal_ring_overcast(seed=5, bridge_angle=0.0):
    """Film 4, Thursday: the canal ring under a flat grey sky. A wide canal runs east-west (x) between elm-lined
    quays and merchant houses; the white drawbridge crosses it at x = 30; Koos's houseboat lies at the near
    (south) quay; a three-arched brick bridge closes the view at each end.

    Keys: scene, cam, col, grade, cams {wide, boat, bridge, heron}, bridge (the drawbridge dict; pose it with
    pose_drawbridge(set["bridge"], angle[, frame])), bridge_deck (the first lifting deck object), bridge_x,
    bridge_ends ((x, y, z) of the south and north landings), bridge_edges (y of the two fixed ends at the
    opening), bridge_width, houseboat (dict), boat_deck (where Koos stands), boat_door, quay_spot (where Greet
    stands on the quay above him), mooring_posts (tops, nearest the boat first), north, south (house rows),
    quay_north, quay_south, windows, doors, water_z, canal {width, quay}.
    """
    scene, cam = begin()
    col = _col()
    W, Q, X0, X1, BX = 24.0, 11.0, -100.0, 100.0, 30.0
    g = ca.MB("ground")
    g.box("ss_slab", (-260, W / 2 + Q - 0.5, -0.6), (260, 200, -0.012))
    g.box("ss_slab", (-260, -200, -0.6), (260, -W / 2 - Q + 0.5, -0.012))
    g.box("ss_brick_quay", (-260, -W / 2 - 1, WATER_Z - 2.6), (260, W / 2 + 1, WATER_Z - 2.5))
    g.build(col)
    canal(520.0, W + 1.0, col, at=(-260.0, 0.0))
    ends = (X0 + 8.0, X1 - 8.0)
    skip_n = [(BX - X0 - 5.5, BX - X0 + 5.5)] + [(e - X0 - 6.5, e - X0 + 6.5) for e in ends]
    skip_s = [(X1 - BX - 5.5, X1 - BX + 5.5)] + [(X1 - e - 6.5, X1 - e + 6.5) for e in ends] + [(X1 - 9.0, X1 + 13.0)]
    qn = quay(X1 - X0, col, width=Q, at=(X0, W / 2), yaw=0.0, seed=seed, skip=skip_n, tree_step=16.0, name="quay_n")
    qs = quay(X1 - X0, col, width=Q, at=(X1, -W / 2), yaw=180.0, seed=seed + 1, skip=skip_s, tree_step=16.0,
              name="quay_s")
    north = house_row(seed=seed, col=col, kind="grand", at=(X0, W / 2 + Q), yaw=0.0, length=X1 - X0, name="north")
    south = house_row(seed=seed + 1, col=col, kind="grand", at=(X1, -W / 2 - Q), yaw=180.0, length=X1 - X0,
                      name="south")
    for s, yaw, at in ((1, 0.0, (-260.0, W / 2)), (-1, 180.0, (260.0, -W / 2))):   # the town beyond the bridges
        M = frame(at, yaw)
        far = ca.MB("far_quay")
        for x0, x1 in ((0.0, 160.0), (360.0, 520.0)):
            far.box("ss_cobble", (x0, 0.45, -0.5), (x1, Q, 0.0))
            far.box("ss_stone", (x0, -0.08, -0.34), (x1, 0.5, 0.04))
            far.box("ss_brick_quay", (x0, 0.0, -3.4), (x1, 0.45, -0.34))
        far.build(col).matrix_world = M
        backdrop(col, M, 60.0, 160.0, Q, seed=seed + 10 + s, name="far_a")
        backdrop(col, M, 360.0, 460.0, Q, seed=seed + 12 + s, name="far_b")
    for i, e in enumerate(ends):
        hb = humpback_bridge(col, span=W, width=8.0, rise=1.7, ramp=3.0, arches=3, name=f"ring_bridge_{i}")
        hb["root"].location, hb["root"].rotation_euler = (e, 0, 0), (0, 0, math.pi / 2)

    db = drawbridge(bridge_angle, col, span=W, width=6.5, leaf=5.6, leaves=2, tower=9.0)
    db["root"].location, db["root"].rotation_euler = (BX, 0.0, 0.0), (0, 0, math.pi / 2)   # its x is the world's y

    boat = houseboat(col, quay_side=-1, seed=seed)
    bx, by = -7.0, -W / 2 + boat["beam"] / 2 + 0.6
    boat["root"].location = (bx, by, WATER_Z)
    Mb = frame((bx, by), 0.0, WATER_Z)
    boat["M"] = Mb
    other = houseboat(col, paint="ss_boat_red", quay_side=-1, seed=seed + 4, name="houseboat_b")
    other["root"].location, other["root"].rotation_euler = (-52.0, W / 2 - other["beam"] / 2 - 0.6, WATER_Z), (0, 0, math.pi)
    posts = [mooring_post(col, p)[1] for p in ((bx + 10.3, -W / 2 + 1.5), (bx - 10.4, -W / 2 + 1.5),
                                               (bx + 13.8, -W / 2 + 1.6), (BX - 6.5, -W / 2 + 2.2),
                                               (-52.0 + 10.5, W / 2 - 1.5), (-52.0 - 10.5, W / 2 - 1.5))]
    deck = _pt(Mb, boat["deck"])

    sb.light_overcast(scene)
    sb.set_look(scene, "None", 0.45)
    return {
        "scene": scene, "cam": cam, "col": col,
        "grade": "eq=saturation=0.6:contrast=0.96,colorbalance=bs=0.03:bm=0.02",
        "cams": {
            "wide": ((-38.0, -5.0, 6.6), (24.0, 4.5, 3.8), 30.0),
            "boat": ((deck[0] + 5.5, -W / 2 + 10.5, 1.6), (deck[0] - 0.6, -W / 2 - 1.0, 0.6), 35.0),
            "bridge": ((BX - 13.0, -W / 2 + 2.0, 3.4), (BX + 1.0, 1.0, 3.2), 30.0),
            "heron": ((bx + 14.5, -W / 2 - 3.0, 1.9), (bx + 10.3, -W / 2 + 1.5, 1.0), 40.0),
        },
        "bridge": db, "bridge_deck": db["deck"], "bridge_x": BX, "bridge_width": db["width"],
        "bridge_ends": ((BX, -W / 2 - 1.2, 0.0), (BX, W / 2 + 1.2, 0.0)), "bridge_edges": db["edges"],
        "houseboat": boat, "boat_deck": deck, "boat_door": _pt(Mb, boat["door"]),
        "quay_spot": (deck[0] + 0.4, -W / 2 - 1.5, 0.0), "mooring_posts": posts,
        "north": north, "south": south, "quay_north": qn, "quay_south": qs,
        "windows": north["windows"] + south["windows"], "doors": north["doors"] + south["doors"],
        "water_z": WATER_Z, "canal": {"width": W, "quay": Q, "x0": X0, "x1": X1},
    }


def set_wallen_night(seed=8):
    """Film 2, Tuesday 02:40: De Wallen. A narrow canal runs east-west (x) between two quays and two rows of tall
    narrow houses; a humpback bridge crosses at x = 34. Wet cobbles, warm lanterns, a few lit windows. The green
    door (a neon cup above it) is in the south row; three or four red-curtained windows glow beside it; Greet's
    window is on the first floor of the north row, straight across the water from the green door.

    Keys: scene, cam, col, grade, cams {wide, window, door}, green_door (the door object), green_fanlight,
    green_house, green_step (where a toy stands outside it), green_normal, green_yaw, neon, green_light,
    red_windows, red_light, lit_windows, dark_windows_north, dark_windows_south (panes still dark, west to
    east: light them with glow(pane, WARM, WINDOW_LEVEL)), window {sill, floor, normal, yaw, leaves [(object,
    closed rz, open rz)], panes, room, light (a point light in the room, energy 0), width, height},
    greet_house, domino_bikes (the row at the railing before the green door, west to east), domino_rail, bikes,
    lamps [(object, flame)], lights, bridge (dict), bridge_x, mooring_posts, north, south, quay_north,
    quay_south, windows, doors, water_z, canal {width, quay}.
    """
    scene, cam = begin(wet=True)
    col = _col()
    rnd = random.Random(seed)
    W, Q, X0, X1, BX, GX = 10.0, 9.0, -44.0, 78.0, 34.0, 6.0
    g = ca.MB("ground")
    g.box("ss_slab", (-200, W / 2 + Q - 0.5, -0.6), (200, 120, -0.012))
    g.box("ss_slab", (-200, -120, -0.6), (200, -W / 2 - Q + 0.5, -0.012))
    g.box("ss_brick_quay", (-200, -W / 2 - 1, WATER_Z - 2.6), (200, W / 2 + 1, WATER_Z - 2.5))
    g.build(col)
    canal(400.0, W + 1.0, col, at=(-200.0, 0.0))
    CAMX = -30.0
    dom = (GX - 4.6, GX + 3.4)                          # the bikes that will fall, before the green door
    skip_n = [(BX - X0 - 5.0, BX - X0 + 5.0), (CAMX - 5.0 - X0, CAMX + 9.0 - X0)]   # and the wide camera's feet
    skip_s = [(X1 - BX - 5.0, X1 - BX + 5.0), (X1 - dom[1] - 1.5, X1 - dom[0] + 1.5)]
    narrow = dict(width=Q, sidewalk=1.9, tree_step=28.0, lamp_step=14.0, lit=True, tree_scale=0.8, rails=0.8,
                  tree_y=1.4, lamp_y=0.95, rail_y=0.6)
    qn = quay(X1 - X0, col, at=(X0, W / 2), yaw=0.0, seed=seed, skip=skip_n, name="quay_n", **narrow)
    qs = quay(X1 - X0, col, at=(X1, -W / 2), yaw=180.0, seed=seed + 1, skip=skip_s, name="quay_s", **narrow)
    hero_n = dict(floors=4, gable="neck", colour=BRICKS[1], width=6.2, open_windows=[(1, 1)], seed=5, door_bay=0)
    hero_s = dict(floors=4, gable="bell", colour=BRICKS[3], width=6.0, door_paint="ss_door_green", seed=11, door_bay=1,
                  stoop=0.75)
    north = house_row(seed=seed, col=col, kind="narrow", at=(X0, W / 2 + Q), yaw=0.0, length=X1 - X0,
                      heroes=[(GX - X0, hero_n)], name="north")
    south = house_row(seed=seed + 1, col=col, kind="narrow", at=(X1, -W / 2 - Q), yaw=180.0, length=X1 - X0,
                      heroes=[(X1 - GX, hero_s)], name="south")
    for s, yaw, at in ((1, 0.0, (-200.0, W / 2)), (-1, 180.0, (200.0, -W / 2))):
        M = frame(at, yaw)
        far = ca.MB("far_quay")
        for x0, x1 in ((0.0, 200.0 + (X0 if s > 0 else -X1)), (200.0 + (X1 if s > 0 else -X0), 400.0)):
            far.box("ss_cobble", (x0, 0.45, -0.5), (x1, Q, 0.0))
            far.box("ss_stone", (x0, -0.08, -0.34), (x1, 0.5, 0.04))
            far.box("ss_brick_quay", (x0, 0.0, -3.4), (x1, 0.45, -0.34))
            backdrop(col, M, x0 if x0 > 0 else x1 - 70.0, x1 if x0 == 0 else x0 + 70.0, Q, seed=seed + int(x0) + s,
                     heights=(15.0, 21.0), name="far")
        far.build(col).matrix_world = M
    hb = humpback_bridge(col, span=W, width=7.0, rise=1.5, ramp=2.0)
    hb["root"].location, hb["root"].rotation_euler = (BX, 0, 0), (0, 0, math.pi / 2)

    # the green door
    gh = min(south["houses"], key=lambda h: abs(h["M"].translation.x - GX))
    glow(gh["door"], GREEN, 0.22)
    glow(gh["fanlight"], GREEN, 1.3)
    gdx = gh["door_centre"][0]
    neon = neon_cup(col, house_point(gh, (gdx, -0.16, gh["door_top"] + 0.75)), _yaw(south["matrix"]), 1.25)
    gstep = _stand(gh, 1.2)
    green_light = lamp_light(col, house_point(gh, (gdx, -2.6, gh["door_top"] + 0.2)), 170.0, GREEN, 0.5, "green_light")
    ground_floor = lambda h: [w for w, (f, _b) in zip(h["windows"], h["grid"]) if f == 0]   # noqa: E731
    for w in ground_floor(gh):
        glow(w, (0.15, 1.0, 0.3), 0.6)

    # red curtains: the ground floors of two houses west of the green door
    i = gh["index"]
    reds = []
    for h in (south["houses"][i + 1], south["houses"][i + 2]):      # the south row runs west
        reds += ground_floor(h)[:2]
    reds = reds[:4]
    for w in reds:
        glow(w, RED, 0.8)
    rx = sum(house_point(h, (0, 0, 0))[0] for h in (south["houses"][i + 1], south["houses"][i + 2])) / 2
    red_light = lamp_light(col, (rx, -W / 2 - Q + 1.6, 2.6), 150.0, (1.0, 0.12, 0.3), 0.6, "red_light")

    # Greet's window, across the water
    wh = min(north["houses"], key=lambda h: abs(h["M"].translation.x - GX))
    k, op = next(iter(wh["open"].items()))
    room_light = lamp_light(col, house_point(wh, (op["floor"][0], T + 1.6, op["floor"][2] + 2.6)), 0.0, WARM, 0.3,
                            "window_light")
    window = {"sill": house_point(wh, op["sill"]), "floor": house_point(wh, op["floor"]), "normal": wh["normal"],
              "yaw": wh["yaw"], "leaves": op["leaves"], "panes": op["panes"], "room": op["room"], "light": room_light,
              "width": op["width"], "height": op["height"], "index": k}

    # a few people are still up
    special = set(reds) | set(ground_floor(gh)) | set(wh["windows"]) | {gh["fanlight"]}
    lit, dark_n, dark_s = [], [], []
    for row, dark in ((north, dark_n), (south, dark_s)):
        for h in sorted(row["houses"], key=lambda q: q["M"].translation.x):
            for w, (f, _b) in zip(h["windows"], h["grid"]):
                if w in special:
                    continue
                if rnd.random() < (0.13 if f else 0.08):
                    glow(w, rnd.choice((WARM, WARM, AMBER, (1.0, 0.78, 0.5))), WINDOW_LEVEL * rnd.uniform(0.6, 1.1))
                    lit.append(w)
                else:
                    dark.append(w)
            if rnd.random() < 0.2 and h is not gh:
                glow(h["fanlight"], WARM, 0.9)

    # the bikes that will fall like dominoes, at the water's edge before the green door
    Ms = frame((X1, -W / 2), 180.0)
    run = rail_run(col, Ms, X1 - dom[1], X1 - dom[0], 0.6, rnd, bikes=1.0, inland=1, upright=True)
    domino = sorted(run["bikes"], key=lambda b: b.location.x)

    # lanterns on the bridge, and the real light: the lanterns nearest the action
    lights = []
    for side, q in enumerate((qn, qs)):                 # every other lantern really lights the street
        near = sorted((p for _o, p in q["lamps"] if X0 + 2 < p[0] < BX + 24), key=lambda p: p[0])
        lights += [lamp_light(col, (p[0], p[1], p[2] - 0.15), 1500.0) for p in near[side::2]]
    lamps = qn["lamps"] + qs["lamps"]
    for s in (-1, 1):
        p = (BX + s * 3.0, s * (W / 2 + 0.6), 0.0)
        lamps.append((street_lamp(col, p, lit=True), (p[0], p[1], LAMP_HEAD)))
        lights.append(lamp_light(col, (p[0], p[1], LAMP_HEAD - 0.15), 1500.0))
    posts = [mooring_post(col, p)[1] for p in ((-22.0, W / 2 - 1.1), (-14.0, W / 2 - 1.2), (GX + 9.0, -W / 2 + 1.1),
                                               (-30.0, -W / 2 + 1.2))]
    light_night(scene)
    return {
        "scene": scene, "cam": cam, "col": col, "grade": "eq=saturation=1.05",
        "cams": {
            "wide": ((CAMX, W / 2 + 5.0, 2.7), (BX, 0.0, 4.6), 24.0),
            "window": ((window["sill"][0] - 6.0, -1.0, 3.2), (window["sill"][0], window["sill"][1], window["sill"][2] + 1.1), 45.0),
            "door": ((GX - 7.0, -W / 2 + 2.0, 2.2), (gstep[0] + 1.0, gstep[1] - 1.5, 3.2), 26.0),
        },
        "green_door": gh["door"], "green_fanlight": gh["fanlight"], "green_house": gh, "green_step": gstep,
        "green_normal": gh["normal"], "green_yaw": gh["yaw"], "neon": neon, "green_light": green_light,
        "red_windows": reds, "red_light": red_light, "lit_windows": lit, "dark_windows_north": dark_n,
        "dark_windows_south": dark_s, "window": window, "greet_house": wh,
        "domino_bikes": domino, "domino_rail": run["rail"], "bikes": qn["bikes"] + qs["bikes"] + domino,
        "lamps": lamps, "lights": lights, "bridge": hb, "bridge_x": BX, "mooring_posts": posts,
        "north": north, "south": south, "quay_north": qn, "quay_south": qs,
        "windows": north["windows"] + south["windows"], "doors": north["doors"] + south["doors"],
        "water_z": WATER_Z, "canal": {"width": W, "quay": Q, "x0": X0, "x1": X1},
    }


# --------------------------------------------------------------------------
# Establishing stills
# --------------------------------------------------------------------------

SETS = {"jordaan": set_jordaan_morning, "canal": set_canal_ring_overcast, "wallen": set_wallen_night}


def use_cam(s, name="wide"):
    pos, target, lens = s["cams"][name]
    s["cam"].data.lens = lens
    ca.aim(s["cam"], pos, target)


def render_still(name, out, samples=64, preview=False, cam="wide", bench_frames=0):
    s = SETS[name]()
    use_cam(s, cam)
    ca.set_quality(s["scene"], samples, SIZE, motion_blur=False)
    tag = f"set_{name}" + ("" if cam == "wide" else f"_{cam}")
    png = os.path.join(out, tag + ".png")
    cpu = time.process_time()
    dt = ca.render_frame(s["scene"], png)
    cpu = time.process_time() - cpu
    jpg = os.path.join(STORY_DIR if cam == "wide" and not preview else out, tag + ".jpg")
    os.makedirs(os.path.dirname(jpg), exist_ok=True)
    ca.ffmpeg("-i", png, "-vf", s["grade"], "-q:v", "3", jpg)
    print(f"{name}/{cam}: {dt:.1f} s ({cpu:.0f} CPU-s) at {samples} samples -> {jpg}", flush=True)
    for k in range(bench_frames):      # later frames of a shot reuse the scene: this is the film's cost per frame
        s["scene"].frame_set(k + 1)
        s["cam"].location.x += 0.05
        cpu = time.process_time()
        dt = ca.render_frame(s["scene"], os.path.join(out, tag + "_bench.png"))
        print(f"{name}: frame {k + 2} of a shot: {dt:.1f} s ({time.process_time() - cpu:.0f} CPU-s) at {samples} "
              f"samples", flush=True)
    return s


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", help="scratch directory for the PNG renders (default: the system temp dir)")
    ap.add_argument("--samples", type=int, help="Cycles samples (default 64; preview and bench 24)")
    ap.add_argument("--preview", action="store_true", help="write the JPGs to --out, not to poc/story")
    ap.add_argument("--bench", action="store_true", help="time two more frames of each set (implies --preview)")
    ap.add_argument("--cam", default="wide", help="which of the set's cameras (default: wide)")
    ap.add_argument("sets", nargs="*", help="jordaan, canal, wallen (default: all three)")
    args = ap.parse_args()
    out = args.out or os.path.join(tempfile.gettempdir(), "story_sets")
    os.makedirs(out, exist_ok=True)
    quick = args.preview or args.bench
    for name in args.sets or list(SETS):
        render_still(name, out, args.samples or (24 if quick else 64), quick, args.cam, 2 if args.bench else 0)


if __name__ == "__main__":
    main()
