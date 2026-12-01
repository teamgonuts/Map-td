#!/usr/bin/env python3
"""Storyboard stills for the story pitch: three frames that answer the Level 1 film's last picture.

    python tools/blender/cutscene/storyboard.py --out <scratch dir> all        # bridge, quiet and herring
    python tools/blender/cutscene/storyboard.py --out <scratch dir> quiet      # just one
    python tools/blender/cutscene/storyboard.py --out <scratch dir> --preview bridge   # small, quick, scratch only

    bridge   "The last bridge": the poster's camera at dusk. The causeway to the station is cut, the crowd is
             stranded on the far side, Truus stands on the near side with her back to us.
    quiet    "100% peace and quiet": the poster's camera under a flat grey sky. Nobody. A barrier at the gap,
             abandoned scaffolding on the station, the herring cart shut, one heron on the quay.
    herring  "The first herring": a medium shot at the cart on a gold morning. Truus hands the Girl with the red
             suitcase a herring, Henk smiles behind the cart, a plank footbridge crosses the gap.

The set (station, square, water, trams), the cast loader and the render settings are imported from
centraal_arrival.py; nothing there is changed. New here: the gap in the causeway, the barrier, the scaffolding,
the footbridge, the shut cart, the three lights, and three characters built with the packs' own helpers
(Truus from balcony_oma and the Day Watch captain's hat, sash and bell pike; Henk; the Girl from
wheelie_case_dragger). No text, logos or lettering anywhere.
Renders go to --out as PNG, the graded 1280x720 JPGs to poc/story/. Cycles on CPU, about a minute a frame.
"""
import argparse
import math
import os
import random
import sys
import tempfile

sys.dont_write_bytecode = True

import bpy  # must come first: it registers bmesh/mathutils
import bmesh
from mathutils import Euler, Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..")))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "packs")))
import centraal_arrival as ca  # noqa: E402
import build_models as bm  # noqa: E402
import tourist as tp  # noqa: E402
import tourist_foot_a as fa  # noqa: E402
import tourist_locals_a as la  # noqa: E402,F401  (registers oma's colours)
import tourist_heroes as th  # noqa: E402,F401  (registers the Day Watch colours)

Part = bm.Part
STORY_DIR = os.path.join(ca.ROOT, "poc", "story")
SIZE = (1280, 720)
POSTER_CAM = ((0.0, -166.117, 8.039), (0.0, 0.0, -10.9))  # centraal_arrival.cam3 at the poster frame (338)
GAP = (-120.0, -95.0)       # the cut in the causeway, south and north edge (y): 25 m of open water
TOY, HERO = 1.45, 1.6       # scene scale of the tourists and of Truus (the film's horde is 1.3)
PART_SCALE = 0.86           # the packs' model scale for people

ca.MATERIALS.update({
    "sb_rubble": ("#6B665F", 0.95, 0.0, 0.0),
    "sb_plank": ("#C99C60", 0.8, 0.0, 0.0),
    "sb_plank_b": ("#A97E48", 0.8, 0.0, 0.0),
    "sb_scaf": ("#8D949A", 0.45, 0.7, 0.0),
    "sb_tarp": ("#C5CCBF", 0.85, 0.0, 0.0),
    "sb_red": ("#D8302A", 0.5, 0.0, 0.0),
    "sb_white": ("#F2F1EA", 0.5, 0.0, 0.0),
    "sb_lamp": ("#FFD9A0", 0.5, 0.0, 12.0),
})
bm.MATERIALS.update({
    "sb_raincoat": ("#FFD21F", 0.35, 0.0, 0.0),
    "sb_case_red": ("#E3262B", 0.35, 0.0, 0.0),
    "sb_case_red_dark": ("#B5161E", 0.4, 0.0, 0.0),
    "sb_tweed": ("#7D6A58", 0.8, 0.0, 0.0),
})


# --------------------------------------------------------------------------
# The set: the film's square, with the causeway cut
# --------------------------------------------------------------------------

def cut_gap(ground):
    """Remove the causeway (deck, kerbs, rails, piers) between the two GAP lines; the water stays."""
    me = ground.data
    b = bmesh.new()
    b.from_mesh(me)
    for y in GAP:
        bmesh.ops.bisect_plane(b, geom=b.verts[:] + b.edges[:] + b.faces[:], plane_co=(0, y, 0), plane_no=(0, 1, 0))
    water = {i for i, m in enumerate(me.materials) if m.name == "water"}
    doomed = []
    for f in b.faces:
        c = f.calc_center_median()
        if f.material_index not in water and abs(c.x) < ca.BRIDGE_HW + 0.6 and GAP[0] < c.y < GAP[1]:
            doomed.append(f)
    bmesh.ops.delete(b, geom=doomed, context="FACES")
    b.to_mesh(me)
    b.free()
    me.update()


def build_gap_edges(col, seed=5):
    """Ragged broken ends for the two stumps of the causeway, slabs hanging off them, rubble in the water."""
    rnd = random.Random(seed)
    mb = ca.MB("gap_edges")
    hw = ca.BRIDGE_HW + 0.25
    for y_edge, s in ((GAP[0], 1), (GAP[1], -1)):   # s: the way into the gap
        x = -hw
        while x < hw - 0.01:
            w = min(rnd.uniform(1.0, 3.4), hw - x)
            d = rnd.choice([0.25, 0.5, 0.9, 1.5, 2.1, 3.0]) * rnd.uniform(0.7, 1.2)
            mb.box("paving", (x, y_edge, -0.16), (x + w, y_edge + s * d, 0.0))
            mb.box("sb_rubble", (x, y_edge - s * 0.3, -0.95), (x + w, y_edge + s * d * rnd.uniform(0.3, 0.8), -0.16))
            if rnd.random() < 0.22:   # a slab still hanging by its reinforcement
                ang, ln = math.radians(rnd.uniform(35, 75)), rnd.uniform(1.6, 3.2)
                with mb.at(m=Matrix.Translation((x + w / 2, y_edge + s * d, -0.03)) @ Matrix.Rotation(-s * ang, 4, "X")):
                    mb.box("paving", (-w / 2 + 0.1, 0, -0.16), (w / 2 - 0.1, s * ln, 0.0))
                    mb.box("sb_rubble", (-w / 2 + 0.1, 0, -0.4), (w / 2 - 0.1, s * ln, -0.16))
            x += w
    for y in (-112.0, -100.0):   # what is left of the piers that carried the deck
        x = -hw + 1.2
        while x < hw - 1.5:
            w = rnd.uniform(1.2, 3.0)
            if rnd.random() < 0.5:
                mb.box("sb_rubble", (x, y - 0.6, -3.0), (x + w, y + 0.6, rnd.uniform(-1.3, -0.75)))
            x += w + rnd.uniform(0.0, 0.8)
    for k in range(11):   # a few blocks in the water under the two edges; the middle is open water
        y_edge, s = ((GAP[0], 1), (GAP[1], -1))[k % 2]
        y = y_edge + s * rnd.uniform(1.0, 5.5)
        size = Vector((rnd.uniform(1.4, 3.6), rnd.uniform(1.2, 3.0), rnd.uniform(0.6, 1.1)))
        rot = Euler((math.radians(rnd.uniform(-28, 28)), math.radians(rnd.uniform(-28, 28)), rnd.uniform(0, 3.1)))
        m = Matrix.Translation((rnd.uniform(-hw + 2.5, hw - 2.5), y, ca.WATER_Z + rnd.uniform(-0.2, 0.4))) \
            @ rot.to_matrix().to_4x4()
        with mb.at(m=m):
            mb.box("sb_rubble", -size / 2, size / 2)
            if rnd.random() < 0.6:
                mb.box("paving", (-size.x / 2, -size.y / 2, size.z / 2), (size.x / 2, size.y / 2, size.z / 2 + 0.14))
    return mb.build(col)


def build_barrier(col, y=GAP[0] - 2.4, seed=4):
    """A plain red-and-white roadworks fence across the causeway, on the near side of the gap."""
    rnd = random.Random(seed)
    mb = ca.MB("barrier")
    ln, n = 3.4, 8
    x = -23.2
    while x + ln < 23.5:
        with mb.at((x + ln / 2, y + rnd.uniform(-0.35, 0.35), 0), rnd.uniform(-6, 6)):
            for k in range(n):
                mb.box("sb_red" if k % 2 == 0 else "sb_white", (-ln / 2 + k * ln / n, -0.07, 0.95),
                       (-ln / 2 + (k + 1) * ln / n, 0.07, 1.6))
            mb.box("sb_white", (-ln / 2, -0.05, 0.4), (ln / 2, 0.05, 0.58))
            for s in (-1, 1):
                px = s * (ln / 2 - 0.3)
                mb.box("sb_white", (px - 0.08, -0.08, 0), (px + 0.08, 0.08, 1.6))
                mb.box("sb_red", (px - 0.14, -0.55, 0), (px + 0.14, 0.55, 0.12))
        x += ln + 0.45
    return mb.build(col)


def build_scaffold(col, seed=9):
    """Tube-and-plank scaffolding on the east tower and the wing beside it: begun, never finished."""
    rnd = random.Random(seed)
    mb = ca.MB("scaffold")
    lift = 2.6

    def run(xs, y_in, y_out, lifts, tarps=()):
        n = len(xs) - 1
        for i, x in enumerate(xs):
            h = max(lifts[max(i - 1, 0)], lifts[min(i, n - 1)]) * lift + 1.3 + rnd.uniform(0, 1.3)
            for y in (y_in, y_out):
                mb.cyl("sb_scaf", (x, y, 0), (x, y, h), 0.18, segs=5)
                mb.box("sb_plank_b", (x - 0.3, y - 0.3, 0), (x + 0.3, y + 0.3, 0.08))
        for i in range(n):
            x0, x1 = xs[i], xs[i + 1]
            for k in range(1, lifts[i] + 1):
                z = k * lift
                for y in (y_in, y_out):
                    mb.cyl("sb_scaf", (x0, y, z), (x1, y, z), 0.13, segs=4)
                mb.cyl("sb_scaf", (x0, y_out, z), (x0, y_in, z), 0.09, segs=4)
                mb.cyl("sb_scaf", (x1, y_out, z), (x1, y_in, z), 0.09, segs=4)
                if rnd.random() < (0.5 if k == lifts[i] else 0.9):   # the top lift was never fully boarded
                    mb.box("sb_plank", (x0 + 0.05, y_out + 0.08, z), (x1 - 0.05, y_in - 0.08, z + 0.16))
                    mb.box("sb_plank_b", (x0, y_out - 0.08, z + 0.16), (x1, y_out, z + 0.55))
                    mb.cyl("sb_scaf", (x0, y_out, z + 1.25), (x1, y_out, z + 1.25), 0.08, segs=4)
            if i % 2 == 0:
                for k in range(lifts[i]):
                    a, bx = (x0, x1) if k % 2 == 0 else (x1, x0)
                    mb.cyl("sb_scaf", (a, y_out - 0.14, k * lift), (bx, y_out - 0.14, (k + 1) * lift), 0.08, segs=4)
        for i0, i1, k0, k1, loose in tarps:   # sheeting; one corner has come away
            x0, x1, z0, z1 = xs[i0], xs[i1], k0 * lift + 0.3, k1 * lift
            if loose:
                with mb.at(m=Matrix.Translation((x0, y_out - 0.3, z1)) @ Matrix.Rotation(math.radians(loose), 4, "Y")):
                    mb.box("sb_tarp", (0, -0.03, z0 - z1), (x1 - x0, 0.03, 0))
            else:
                mb.box("sb_tarp", (x0, y_out - 0.26, z0), (x1, y_out - 0.2, z1))

    tower = [15.4 + 3.4 * k for k in range(4)]
    run(tower, -1.1, -2.7, [11, 10, 7], tarps=[(0, 2, 3, 6, 0), (1, 3, 1, 2, 0)])
    wing = [25.6 + 3.4 * k for k in range(12)]
    run(wing, 2.9, 1.3, [5, 5, 5, 5, 4, 5, 4, 4, 3, 2, 1], tarps=[(1, 3, 2, 4, 0), (5, 7, 1, 3, -16)])
    for k in range(5):   # planks left on the ground
        with mb.at((40.0 + 0.3 * k, -4.5, 0.16 * k), 8 * k - 12):
            mb.box("sb_plank", (-2.4, -0.45, 0), (2.4, 0.45, 0.16))
    return mb.build(col)


def build_footbridge(col, a=(22.0, GAP[0] - 1.0), b=(4.0, GAP[1] + 1.0), seed=6):
    """A wooden footbridge laid across the gap: planks on trestles, a low hump, handrails."""
    rnd = random.Random(seed)
    mb = ca.MB("footbridge")
    A, B = Vector(a), Vector(b)
    ln = (B - A).length
    hw, rise = 1.8, 1.4

    def top(x):
        return 0.08 + rise * math.sin(math.pi * x / ln)

    with mb.at((A.x, A.y, 0), math.degrees(math.atan2(B.y - A.y, B.x - A.x))):   # x runs along the bridge
        n = int(ln / 0.6)
        for i in range(n):
            x0, x1 = i * ln / n, (i + 1) * ln / n
            z = top((x0 + x1) / 2)
            mb.box("sb_plank_b" if rnd.random() < 0.35 else "sb_plank", (x0 + 0.02, -hw - rnd.uniform(0, 0.18), z - 0.12),
                   (x1 - 0.02, hw + rnd.uniform(0, 0.18), z + 0.03))
        posts = int(ln / 2.6)
        for i in range(posts + 1):
            x0, x1 = i * ln / posts, (i + 1) * ln / posts
            for s in (-1, 1):
                mb.box("sb_plank_b", (x0 - 0.1, s * hw - 0.1, top(x0) - 0.3), (x0 + 0.1, s * hw + 0.1, top(x0) + 1.35))
                if i < posts:
                    for h, r in ((1.3, 0.09), (0.7, 0.06)):
                        mb.cyl("sb_plank", (x0, s * hw, top(x0) + h), (x1, s * hw, top(x1) + h), r, segs=5)
                    mb.cyl("sb_plank_b", (x0, s * (hw - 0.4), top(x0) - 0.3), (x1, s * (hw - 0.4), top(x1) - 0.3), 0.16,
                           segs=4)
        x = 3.0
        while x < ln - 2.5:   # trestles standing in the water
            for s in (-1, 1):
                mb.cyl("sb_plank_b", (x, s * (hw - 0.3), top(x) - 0.3), (x, s * (hw + 0.5), -3.0), 0.13, segs=5)
            mb.cyl("sb_plank_b", (x, -hw, top(x) - 0.6), (x, hw + 0.3, -1.2), 0.08, segs=4)
            x += 4.6
    return mb.build(col)


def build_lamp_glow(col):
    """The square's lamps, lit (the lamp standards themselves are part of the film's plaza)."""
    spots = [(x, y) for x in (-140, -110, -80, -50, -20, 20, 50, 80, 110, 140) for y in (-24, -47)]
    spots += [(x, -69.0) for x in (-140, -105, -70, -35, 35, 70, 105, 140)]
    spots += [(x, -131.0) for x in (-95, -62, -30, 30, 62, 95)]
    mb = ca.MB("lamp_glow")
    for x, y in spots:
        for s in (-1, 1):
            mb.box("sb_lamp", (x + s * 0.62 - 0.22, y - 0.16, 8.86), (x + s * 0.62 + 0.22, y + 0.16, 8.99))
    return mb.build(col)


def volume_material(name, color, density, blob=False, noise_scale=1.6):
    """Scattering volume: even haze, or (blob) a soft puff that fades out towards the surface of a unit sphere."""
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    nt.nodes.clear()
    vol = ca.node(nt, "ShaderNodeVolumeScatter", Color=color, Density=density, Anisotropy=0.35)
    if blob:
        pos = ca.node(nt, "ShaderNodeTexCoord").outputs["Object"]
        dist = ca.node(nt, "ShaderNodeVectorMath", {"operation": "LENGTH"}, Vector=pos).outputs["Value"]
        fall = ca.node(nt, "ShaderNodeMapRange", {"interpolation_type": "SMOOTHSTEP"}, Value=dist, From_Min=0.2,
                       From_Max=1.0, To_Min=1.0, To_Max=0.0).outputs[0]
        puff = ca.node(nt, "ShaderNodeTexNoise", Vector=pos, Scale=noise_scale, Detail=4.0, Roughness=0.6).outputs[0]
        lump = ca.node(nt, "ShaderNodeMapRange", Value=puff, From_Min=0.32, From_Max=0.72, To_Min=0.1,
                       To_Max=1.0).outputs[0]
        d = _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", fall, lump), density)
        ca._set(vol.inputs["Density"], d)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(vol.outputs[0], out.inputs["Volume"])
    return m


def build_dust(col):
    """The plume over the fresh break: a few soft puffs, rising and leaning east on the evening wind."""
    puffs = [((9, -107, 2.5), (16, 11, 5.5), 0.26), ((12, -106, 9), (10, 8, 9), 0.22),
             ((17, -105, 20), (9, 7, 11), 0.15), ((24, -104, 33), (11, 8, 11), 0.08)]
    for k, (loc, scale, density) in enumerate(puffs):
        me = bpy.data.meshes.new("dust")
        b = bmesh.new()
        bmesh.ops.create_icosphere(b, subdivisions=2, radius=1.0)
        b.to_mesh(me)
        b.free()
        me.materials.append(volume_material(f"sb_dust_{k}", (0.80, 0.74, 0.66, 1.0), density, blob=True))
        ob = bpy.data.objects.new("dust", me)
        ob.location, ob.scale, ob.rotation_euler = loc, scale, (0, 0, 0.7 * k)
        col.objects.link(ob)


def build_haze(col, density, color=(1.0, 0.95, 0.88, 1.0), top=90.0):
    mb = ca.MB("haze")
    mb.box("concrete", (-580, -440, -1.0), (580, 190, top))
    ob = mb.build(col)
    ob.data.materials[0] = volume_material("sb_haze", color, density)
    return ob


# --------------------------------------------------------------------------
# Light: three skies
# --------------------------------------------------------------------------

def _math(nt, op, a, b=None):
    n = ca.node(nt, "ShaderNodeMath", {"operation": op})
    ca._set(n.inputs[0], a)
    if b is not None:
        ca._set(n.inputs[1], b)
    return n.outputs[0]


def sky(scene, zen, hor, strength=1.0, to_sun=None, glow=None, glow_from=-0.3, glow_pow=2.0, cloud=None,
        cloud_lit=None, cover=(0.55, 0.78, 0.85), mottle=0.0, seen=1.0, spread=0.55):
    """World: horizon-to-zenith gradient, a glow towards the sun, clouds on the dome (as the film's sky).
    seen: how much brighter the sky looks to the camera than it lights the scene. spread: the higher, the
    further up the horizon colour reaches."""
    nt = ca.world_nodes(scene)
    d = ca.node(nt, "ShaderNodeTexCoord").outputs["Generated"]   # the view direction
    sep = ca.node(nt, "ShaderNodeSeparateXYZ", Vector=d)
    up = _math(nt, "ABSOLUTE", sep.outputs["Z"])
    height = _math(nt, "POWER", up, spread)
    col = ca.mix(nt, height, hor, zen)
    g = None
    if to_sun is not None and glow is not None:
        dot = ca.node(nt, "ShaderNodeVectorMath", {"operation": "DOT_PRODUCT"})
        ca._set(dot.inputs[0], d)
        dot.inputs[1].default_value = tuple(Vector(to_sun).normalized())
        g = ca.node(nt, "ShaderNodeMapRange", Value=dot.outputs["Value"], From_Min=glow_from, From_Max=1.0, To_Min=0.0,
                    To_Max=1.0).outputs[0]
        g = _math(nt, "POWER", g, glow_pow)
        low = _math(nt, "SUBTRACT", 1.0, _math(nt, "MULTIPLY", height, 0.75))
        col = ca.mix(nt, _math(nt, "MULTIPLY", g, low), col, glow)
    if cloud is not None:
        den = _math(nt, "ADD", up, 0.12)
        proj = ca.node(nt, "ShaderNodeVectorMath", {"operation": "DIVIDE"})
        ca._set(proj.inputs[0], d)
        ca._set(proj.inputs[1], ca.node(nt, "ShaderNodeCombineXYZ", X=den, Y=den, Z=1.0).outputs[0])
        puff = ca.node(nt, "ShaderNodeTexNoise", Vector=proj.outputs[0], Scale=1.15, Detail=5.0, Roughness=0.55)
        cv = ca.node(nt, "ShaderNodeMapRange", {"interpolation_type": "SMOOTHSTEP"}, Value=puff.outputs[0],
                     From_Min=cover[0], From_Max=cover[1], To_Min=0.0, To_Max=cover[2]).outputs[0]
        ccol = cloud if g is None or cloud_lit is None else ca.mix(nt, g, cloud, cloud_lit)
        col = ca.mix(nt, cv, col, ccol)
    if mottle:
        lump = ca.node(nt, "ShaderNodeTexNoise", Vector=d, Scale=2.2, Detail=4.0, Roughness=0.6)
        k = ca.node(nt, "ShaderNodeMapRange", Value=lump.outputs[0], From_Min=0.3, From_Max=0.7, To_Min=1.0 - mottle,
                    To_Max=1.0 + mottle).outputs[0]
        col = ca.node(nt, "ShaderNodeVectorMath", {"operation": "SCALE"}, Vector=col, Scale=k).outputs[0]
    cam_ray = ca.node(nt, "ShaderNodeLightPath").outputs["Is Camera Ray"]
    power = _math(nt, "MULTIPLY", strength, _math(nt, "ADD", 1.0, _math(nt, "MULTIPLY", cam_ray, seen - 1.0)))
    bg = ca.node(nt, "ShaderNodeBackground", Color=col, Strength=power)
    nt.links.new(bg.outputs[0], nt.nodes.new("ShaderNodeOutputWorld").inputs[0])


def sun(scene, to_sun, color, energy, angle):
    ob = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    ob.data.energy, ob.data.color, ob.data.angle = energy, color, math.radians(angle)
    ob.rotation_euler = (-Vector(to_sun).normalized()).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(ob)
    return ob


def lights_out(*names):
    """Switch off emissive set materials (the lit entrance hall, tram headlights)."""
    for name in names:
        bsdf = next(n for n in ca.MAT(name).node_tree.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")
        bsdf.inputs["Emission Strength"].default_value = 0.0
        bsdf.inputs["Base Color"].default_value = (0.02, 0.02, 0.022, 1.0)


def set_look(scene, look, exposure):
    for name in (look, "AgX - " + look):
        try:
            scene.view_settings.look = name
            break
        except TypeError:
            pass
    scene.view_settings.exposure = exposure


def light_dusk(scene):
    """Sun almost down in the west (left of frame): orange where it still reaches, violet everywhere else."""
    to_sun = (-0.92, -0.34, 0.20)
    sky(scene, zen=(0.030, 0.05, 0.27), hor=(0.34, 0.22, 0.50), strength=0.7, to_sun=to_sun,
        glow=(2.6, 0.85, 0.20), glow_from=-0.45, glow_pow=1.6, cloud=(0.16, 0.12, 0.27), cloud_lit=(2.4, 0.8, 0.45),
        cover=(0.50, 0.74, 0.92))
    sun(scene, to_sun, (1.0, 0.42, 0.15), 10.0, 1.5)
    set_look(scene, "Medium High Contrast", -0.4)


def light_overcast(scene):
    """A lid of cloud: light from everywhere, no sun, no shadows to speak of."""
    sky(scene, zen=(0.50, 0.53, 0.58), hor=(0.64, 0.66, 0.70), strength=1.25, mottle=0.3, seen=1.9)
    set_look(scene, "None", -0.1)


def light_morning(scene):
    """Early sun from the east (right of frame), low and gold, the air still hazy."""
    to_sun = (0.90, -0.34, 0.25)
    sky(scene, zen=(0.14, 0.32, 0.80), hor=(1.35, 0.74, 0.34), strength=0.5, to_sun=to_sun, glow=(2.8, 1.6, 0.7),
        glow_from=-0.5, glow_pow=1.8, cloud=(1.3, 0.95, 0.75), cloud_lit=(2.4, 1.6, 0.95), cover=(0.60, 0.82, 0.7),
        seen=1.5, spread=1.1)
    sun(scene, to_sun, (1.0, 0.64, 0.33), 12.0, 2.5)
    set_look(scene, "Medium High Contrast", -0.2)


# --------------------------------------------------------------------------
# Characters, built with the packs' helpers (Blender +Z up, facing -Y, feet on the ground)
# --------------------------------------------------------------------------

def new_root(name):
    root = bpy.data.objects.new(name, None)
    root.rotation_mode = "XYZ"
    bpy.context.scene.collection.objects.link(root)
    Part.scale = PART_SCALE
    return root


def place(root, x, y, yaw, scale):
    root.location, root.rotation_euler, root.scale = (x, y, 0.0), (0.0, 0.0, yaw), (scale,) * 3
    return root


def watch_hat(p, M):
    """The Day Watch captain's hat (tourist_heroes.hero_day_watch), in frame M = the centre of the head."""
    saved, p.frame = p.frame, M
    p.rod("black", (0, 0, 0.185), (0, 0, 0.215), 0.60, 0.61, segs=14)
    p.rod("black", (0, 0, 0.215), (0, 0, 0.235), 0.61, 0.57, segs=14)
    p.rod("black", (0, 0, 0.225), (0, 0, 0.50), 0.335, 0.275, segs=12)
    p.rod("black", (0, 0, 0.50), (0, 0, 0.555), 0.275, 0.19, segs=12)
    p.rod("watch_buff", (0, 0, 0.23), (0, 0, 0.295), 0.35, 0.335, segs=12)
    p.ball("gold", (-0.20, -0.275, 0.265), r=0.055, sub=1)
    path = [(-0.22, -0.28, 0.30), (-0.14, -0.26, 0.60), (0.12, -0.14, 0.80), (0.42, 0.02, 0.76), (0.64, 0.14, 0.56),
            (0.70, 0.18, 0.36)]
    size = [0.085, 0.15, 0.18, 0.17, 0.14, 0.10]
    pts, rad = bm._spline(path, size, 2)
    p.tube("goose_shade", path, [0.03, 0.035, 0.035, 0.03, 0.025, 0.02], segs=4, smooth=2)
    for k, (q, r) in enumerate(zip(pts, rad)):
        p.ball("white", q, scale=(r, r * 0.82, r), rot=(0, 0, 40 * k), sub=1)
    p.frame = saved


def herring(p, M):
    """A herring held by the tail, hanging from the origin of frame M."""
    saved, p.frame = p.frame, M
    p.ball("herring_blue", (0, 0.015, -0.34), scale=(0.075, 0.09, 0.26), sub=2)
    p.ball("herring_silver", (0, -0.02, -0.35), scale=(0.065, 0.08, 0.235), sub=2)
    for sx in (-1, 1):
        p.ball("herring_blue", (sx * 0.055, 0, 0.10), scale=(0.055, 0.022, 0.10), rot=(0, sx * 28, 0), sub=1)
        p.ball("white", (sx * 0.058, -0.03, -0.50), r=0.032, sub=1)
        p.ball("black", (sx * 0.078, -0.04, -0.50), r=0.017, sub=1)
    p.frame = saved


def truus(root, watch=True, offer=False):
    """Truus: balcony_oma (tourist_locals_a) off her balcony. watch: the captain's hat, sash and bell pike.
    offer: no hat, her right hand holds out a herring."""
    G = bm._xf((0, 0, -0.38))   # oma's own numbers stand on her balcony slab
    p = Part("truus")
    p.frame = G
    for sx in (-1, 1):
        p.ball("sash_pink", (sx * 0.15, -0.14, 0.45), scale=(0.11, 0.20, 0.07), sub=1)   # slippers
    p.rod("oma_dress", (0, 0, 0.42), (0, 0, 1.14), 0.44, 0.30, segs=10, flat=0.8)
    p.rod("oma_dress", (0, 0, 1.14), (0, 0, 1.21), 0.30, 0.16, segs=10, flat=0.8)
    p.box("white", (0, -0.312, 0.72), (0.38, 0.03, 0.52), rot=(-9, 0, 0))   # apron
    p.rod("white", (0, 0, 0.97), (0, 0, 1.03), 0.342, 0.330, segs=10, flat=0.8)
    for sx in (-1, 1):   # the apron's bow, at the back
        p.ball("white", (sx * 0.10, 0.275, 1.0), scale=(0.11, 0.05, 0.075), sub=1)
        p.rod("white", (sx * 0.03, 0.285, 0.98), (sx * 0.11, 0.335, 0.72), 0.045, 0.03, segs=5)
    p.rod("white", (0, 0, 1.17), (0, 0, 1.24), 0.21, 0.16, segs=8, flat=0.85)   # collar
    p.rod("skin", (0, 0, 1.20), (0, 0, 1.30), 0.11, segs=6)
    if watch:   # the sash: right shoulder down to the left hip, knotted there
        tilt = math.radians(28)
        n, c = Vector((math.sin(tilt), 0, math.cos(tilt))), Vector((0.03, 0, 0.90))
        p.rod("watch_sash", c - n * 0.085, c + n * 0.085, 0.335, 0.30, segs=14, flat=1.39)
        knot = (0.37, 0.05, 0.74)
        p.ball("watch_sash", knot, scale=(0.10, 0.10, 0.09), sub=1)
        for dy, dz in ((-0.07, 0.40), (0.10, 0.46)):
            p.tube("watch_sash", [knot, (knot[0] + 0.05, knot[1] + dy * 0.6, (knot[2] + dz) / 2 + 0.03),
                                  (knot[0] + 0.08, knot[1] + dy, dz)], [0.06, 0.075, 0.085], segs=6, smooth=2, flat=0.4,
                   tip=("gold", 0.8))
    c, r = (0, -0.02, 1.50), 0.34
    p.ball("skin", c, r=r, sub=3)
    p.ball("oma_hair", (0, 0.04, 1.58), scale=(0.365, 0.355, 0.30))
    p.ball("oma_hair", (0, 0.07, 1.90), r=0.15, sub=1)   # bun
    for sx in (-1, 1):
        ex, ey, ez = tp.front(c, r, sx * 0.13, 0.04)
        p.ball("black", (ex, ey, ez), r=0.045, sub=1)
        ring = [(ex + 0.09 * math.cos(a), ey - 0.02, ez + 0.09 * math.sin(a)) for a in tp.circle(8)]
        p.tube("gold", ring, 0.014, segs=4, smooth=1)   # spectacles
        x, y, z = tp.front(c, r, sx * 0.135, 0.16, 0.012)
        p.box("oma_hair", (x, y, z), (0.14, 0.04, 0.035), rot=(0, sx * (12 if offer else -20), 0))
        p.ball("sunburn", tp.front(c, r, sx * 0.24, -0.08, -0.02), scale=(0.07, 0.04, 0.05), sub=1)
    p.box("gold", (0, c[1] - 0.335, 1.55), (0.09, 0.02, 0.02))
    p.ball("skin_shade", tp.front(c, r, 0, -0.03, 0.01), r=0.055, sub=1)
    tp.smile(p, "mouth", c, r, -0.13, w=0.13 if offer else 0.10)
    if watch:
        watch_hat(p, G @ bm._xf(c) @ bm._xf((0, 0, 0), rot=(-9, 5, 0)))
        # right arm: the pike with the brass bike bell, planted on the stones
        p.tube("oma_dress", [(-0.26, 0, 1.12), (-0.50, -0.10, 1.00), (-0.56, -0.28, 1.16)], 0.09, segs=6, smooth=2,
               tip=("skin", 0.45))
        hand = (-0.57, -0.30, 1.21)
        p.ball("skin", hand, r=0.10, sub=1)
        POLE = G @ bm._xf(hand, rot=(3, -6, 0))
        foot = -(hand[2] - 0.38) / (math.cos(math.radians(3)) * math.cos(math.radians(6))) + 0.01
        p.frame = POLE
        p.rod("wood_dark", (0, 0, foot), (0, 0, 1.30), 0.036, segs=6)
        p.rod("bell_brass_dark", (0, 0, foot), (0, 0, foot + 0.10), 0.045, 0.05, segs=6)
        p.rod("bell_brass_dark", (0, 0, 1.18), (0, 0, 1.34), 0.05, 0.065, segs=8)
        p.rod("gold", (0, 0, 1.15), (0, 0, 1.19), 0.07, segs=8)
        p.rod("watch_sash", (0, 0, 1.16), (0, 0, 0.98), 0.055, 0.115, segs=8)   # tassel
        p.frame = bm._xf(tuple(POLE @ Vector((0, 0, 1.33))), rot=(14, -8, 0))   # the bell
        p.rod("steel", (0, 0, -0.03), (0, 0, 0.09), 0.045, segs=6)
        p.rod("bell_brass_dark", (0, 0, 0.05), (0, 0, 0.115), 0.25, 0.30, segs=14)
        p.tube("bell_brass", [(0, 0, 0.115), (0, 0, 0.22), (0, 0, 0.315), (0, 0, 0.385), (0, 0, 0.425), (0, 0, 0.44)],
               [0.315, 0.305, 0.265, 0.195, 0.105, 0.02], segs=14, smooth=1)
        p.ball("bell_brass_dark", (0, 0, 0.455), r=0.05, sub=1)
        p.rod("steel", (-0.20, -0.14, 0.085), (-0.37, -0.28, 0.10), 0.034, segs=5)
        p.ball("black", (-0.39, -0.295, 0.10), r=0.07, sub=1)
        p.frame = G
        p.tube("oma_dress", [(0.26, 0, 1.12), (0.49, -0.02, 0.97), (0.48, -0.08, 0.80)], 0.09, segs=6, smooth=2,
               tip=("skin", 0.45))
        p.ball("skin", (0.48, -0.10, 0.75), r=0.10, sub=1)
    if offer:
        p.tube("oma_dress", [(-0.26, 0, 1.12), (-0.47, -0.30, 1.13), (-0.43, -0.64, 1.25)], 0.09, segs=6, smooth=2,
               tip=("skin", 0.45))
        hand = (-0.43, -0.70, 1.27)
        p.ball("skin", hand, r=0.10, sub=1)
        herring(p, G @ bm._xf(hand, rot=(0, 0, 0)))
        p.tube("oma_dress", [(0.26, 0, 1.12), (0.58, 0.08, 1.00), (0.42, -0.04, 0.86)], 0.09, segs=6, smooth=2,
               tip=("skin", 0.45))
        p.ball("skin", (0.40, -0.06, 0.84), r=0.10, sub=1)
    p.build(root)


def loose_hat(root):
    """Truus's hat on its own, origin where the head's centre would be."""
    p = Part("hat")
    watch_hat(p, Matrix.Identity(4))
    p.build(root)


def henk(root):
    """Henk, the herring seller: flat cap, white moustache, blue-striped apron, one hand up in greeting."""
    body = Part("body")
    fa.legs(body, "long", "trouser_navy", shoe="brown")
    fa.torso(body, "white")
    for k in range(5):   # the apron: bib and skirt, in the cart's blue and white
        mat, x = ("delft_blue", "white")[k % 2], -0.20 + 0.10 * k
        body.box(mat, (x, -0.305, 1.00), (0.10, 0.03, 0.50), rot=(-9, 0, 0))
        body.box(mat, (x * 1.3, -0.365, 0.58), (0.13, 0.03, 0.46), rot=(-3, 0, 0))
    body.rod("delft_blue", (0, 0, 0.77), (0, 0, 0.84), 0.425, 0.41, segs=10, flat=0.8)
    for sx in (-1, 1):
        body.tube("delft_blue", [(sx * 0.19, -0.265, 1.22), (sx * 0.17, -0.12, 1.33), (sx * 0.13, 0.10, 1.31)], 0.035,
                  segs=5, smooth=2)
    fa.arm(body, "white", fa.side(-1, fa.POSES["up"]), bare=0.55)
    fa.arm(body, "white", fa.side(1, fa.POSES["fore"]), bare=0.55)
    body.build(root)

    hd = Part("head", origin=(0, 0, 1.28))
    c, r = (0, -0.02, 1.60), 0.36
    fa.head(hd, c, r, "light")
    tp.smile(hd, "mouth", c, r, -0.19, w=0.13)
    for sx in (-1, 1):
        x, y, z = tp.front(c, r, sx * 0.105, -0.10, 0.02)
        hd.ball("white", (x, y, z), scale=(0.135, 0.06, 0.065), rot=(0, sx * 16, 0), sub=2)   # moustache
        x, y, z = tp.front(c, r, sx * 0.14, 0.15, 0.012)
        hd.box("white", (x, y, z), (0.15, 0.045, 0.04), rot=(0, sx * 14, 0))   # kind brows
        hd.ball("oma_hair", (sx * 0.30, 0.10, 1.53), scale=(0.11, 0.20, 0.17), sub=1)
    hd.ball("oma_hair", (0, 0.25, 1.50), scale=(0.27, 0.14, 0.17), sub=1)
    fa.cap(hd, c, "sb_tweed", r)
    return hd.build(root)


def girl(root, turn=0.0):
    """The Girl with the red suitcase: wheelie_case_dragger (tourist_foot_a) in a yellow raincoat and red boots,
    her left hand reaching out, the right hauling a bright red case."""
    tone = "light"
    skin = fa.TONES[tone][0]
    coat, red = "sb_raincoat", "sb_case_red"
    body = Part("body")
    fa.legs(body, "shorts", coat, skin=skin, shoe=red, sock=red)
    body.rod(coat, (0, 0, 0.60), (0, 0, 1.24), 0.47, 0.31, segs=10, flat=0.8)   # A-line raincoat
    body.rod(coat, (0, 0, 1.24), (0, 0, 1.31), 0.31, 0.16, segs=10, flat=0.8)
    body.ball(coat, (0, 0.21, 1.30), scale=(0.28, 0.17, 0.21), sub=2)   # hood, down her back
    for z in (0.80, 0.98, 1.16):
        body.ball("white", (0, -0.8 * (0.47 - 0.16 * (z - 0.60) / 0.64) - 0.012, z), r=0.035, sub=1)
    fa.arm(body, coat, [(0.30, 0, 1.18), (0.50, -0.28, 1.14), (0.45, -0.60, 1.22)], skin=skin)   # reaching
    fa.arm(body, coat, [(-0.30, 0, 1.18), (-0.56, 0.14, 1.14), (-0.66, 0.33, 1.26)], skin=skin)  # hauling
    body.build(root)

    hd = Part("head", origin=(0, 0, 1.28))
    c, r = (0, -0.02, 1.61), 0.36
    fa.head(hd, c, r, tone)
    fa.hair_cap(hd, c, "hair_brown", 0.35)
    for sx in (-1, 1):   # pigtails, red ribbons
        hd.ball("hair_brown", (sx * 0.41, 0.08, 1.50), scale=(0.12, 0.12, 0.18), sub=1)
        hd.ball(red, (sx * 0.36, 0.07, 1.64), r=0.06, sub=1)
    tp.smile(hd, "mouth", c, r, -0.13, w=0.12)
    head = hd.build(root)
    head.rotation_mode = "XYZ"
    head.rotation_euler = (0, 0, turn)

    o, tilt = (-0.66, 1.33, 0.211), 48   # the suitcase, tipped onto its wheels, grip in the hauling hand
    case = Part("case", origin=o)
    with fa.local(case, o, rot=(tilt, 0, 0)):
        case.box(red, (0, 0, 0.68), (0.96, 0.52, 1.20))
        case.box("sb_case_red_dark", (0, 0, 0.68), (0.975, 0.06, 1.215))
        for x in (-0.32, -0.16, 0.0, 0.16, 0.32):
            for sy in (-1, 1):
                case.box("sb_case_red_dark", (x, sy * 0.262, 0.68), (0.055, 0.02, 0.98))
        for sx in (-1, 1):
            for sy in (-1, 1):
                case.rod("black", (sx * 0.30, sy * 0.19, 0.03), (sx * 0.42, sy * 0.19, 0.03), 0.09, segs=8)
            case.rod("steel", (sx * 0.19, 0.16, 1.26), (sx * 0.19, 0.16, 1.44), 0.028, segs=5)
        case.rod("black", (-0.25, 0.16, 1.44), (0.25, 0.16, 1.44), 0.045, segs=6)
        case.box("black", (0, -0.02, 1.30), (0.30, 0.07, 0.05))
        case.box("white", (0.33, 0.17, 1.33), (0.11, 0.02, 0.20), rot=(0, 18, 0))   # luggage tag
    case.build(root)


def cart_shut(root):
    """The herring cart (tourist.rapid_herring_cart), closed: awning down flat on the counter and strapped,
    posts folded, tray gone, the fish on its spring hanging limp over the handles."""
    base = Part("base")
    tp.cobble_base(base, 0.95)
    base.box("delft_blue", (0, 0.05, 0.63), (1.30, 0.70, 0.50))
    base.box("white", (0, 0.05, 0.91), (1.42, 0.82, 0.06))
    fish = [(-0.34, 0), (-0.20, 0.10), (0.04, 0.11), (0.20, 0.03), (0.34, 0.13), (0.34, -0.13), (0.20, -0.03),
            (0.04, -0.11), (-0.20, -0.10)]
    base.prism("white", fish, 0.03, loc=(0.16, -0.305, 0.50), rot=(90, 52, 0))   # the sign, hanging by one screw
    for sx in (-1, 1):
        tp.cart_wheel(base, sx * 0.66, sx * 0.78, 0.12, 0.38, 0.30)
        base.rod("wood", (sx * 0.50, -0.24, 0.40), (sx * 0.50, -0.24, 0.08), 0.045, segs=6)
        base.rod("wood", (sx * 0.42, 0.36, 0.78), (sx * 0.42, 0.88, 0.90), 0.04, segs=6)
    base.at((0, 0.03, 0.975), rot=(-3, 0, 5))   # the awning, let down
    for i in range(6):
        mat, x = ("awning_red", "white")[i % 2], -0.75 + 0.30 * i
        base.box(mat, (x, 0, 0), (0.30, 1.06, 0.06))
        base.box(mat, (x, -0.53, -0.09), (0.30, 0.05, 0.16))
    for y in (-0.22, 0.26):   # the posts, laid on top, and two straps
        base.rod("white", (-0.62, y, 0.06), (0.62, y, 0.06), 0.03, segs=5)
    for x in (-0.42, 0.42):
        base.box("rope", (x, 0, 0.035), (0.07, 1.10, 0.02))
        base.box("rope", (x, -0.555, -0.12), (0.07, 0.02, 0.32))
    base.at()
    base.rod("grey_dark", (0, 0.05, 1.00), (0, 0.05, 1.10), 0.16, 0.13, segs=8)
    base.build(root)

    arm = Part("arm", origin=(0, 0.05, 1.05))
    axis, _ = bm._spline([(0, 0.05, 1.06), (0, 0.16, 1.34), (0, 0.46, 1.47), (0, 0.76, 1.36), (0, 0.84, 1.14)],
                         [1.0] * 5, 9)
    coil = []
    for k, q in enumerate(axis):   # the spring, gone slack over the back of the cart
        t = (axis[min(k + 1, len(axis) - 1)] - axis[max(k - 1, 0)]).normalized()
        a = k / (len(axis) - 1) * 2 * math.pi * 6
        coil.append(q + 0.085 * (math.cos(a) * Vector((1, 0, 0)) + math.sin(a) * t.cross(Vector((1, 0, 0)))))
    arm.tube("steel", coil, 0.027, segs=5, smooth=1)
    arm.at((0, 0.85, 0.60), rot=(90, 0, 0))   # the herring, nose down, belly out
    arm.rod("grey_dark", (0, 0.50, 0), (0, 0.56, 0), 0.15, 0.17, segs=8)
    arm.ball("herring_blue", (0, -0.02, 0.02), scale=(0.13, 0.48, 0.155), sub=2)
    arm.ball("herring_silver", (0, -0.04, -0.03), scale=(0.12, 0.44, 0.13), sub=2)
    arm.prism("herring_blue", [(-0.02, 0.38), (0.20, 0.68), (0.0, 0.58), (-0.20, 0.68)], 0.045, rot=(0, 90, 0))
    for sx in (-1, 1):
        arm.ball("white", (sx * 0.095, -0.33, 0.03), r=0.055, sub=1)
        arm.ball("black", (sx * 0.128, -0.347, 0.03), r=0.03, sub=1)
    arm.build(root)


# --------------------------------------------------------------------------
# The three frames
# --------------------------------------------------------------------------

def base_scene(trams=("west", "east")):
    """Station, square and water as in the film's last shot, the causeway cut, the poster's camera."""
    scene, cam = ca.reset_scene()
    col = ca.new_collection("station")
    ca.build_station(col)
    plaza = ca.new_collection("plaza")
    cut_gap(ca.build_plaza(plaza))
    build_gap_edges(plaza)
    tram = ca.build_tram(col)
    tram.location, tram.rotation_euler = (-88.0, ca.TRAM_Y[1], 0.0), (0, 0, math.pi)
    if "east" in trams:
        ca.instance(tram, col, (86.0, ca.TRAM_Y[0], 0.0))
    cam.data.lens = ca.CAM3_LENS
    ca.aim(cam, *POSTER_CAM)
    return scene, cam, col, plaza, ca.new_collection("cast")


def poster_cart(people):
    cart = ca.cast("rapid_herring_cart", people, ca.CART_SCALE)
    cart.location, cart.rotation_euler = (*ca.CART_AT, 0.0), (0, 0, math.pi + math.radians(4))
    return cart


def frame_bridge():
    scene, cam, col, plaza, people = base_scene()
    build_dust(plaza)
    build_lamp_glow(plaza)
    build_haze(plaza, 0.0004, (0.9, 0.85, 1.0, 1.0))
    poster_cart(people)
    # the crowd, stranded on the station side, pressed up to the broken edge and looking across
    rnd = random.Random(11)
    pool = (["swarm_selfie_tourist"] * 6 + ["wheelie_case_dragger"] * 3 + ["tour_group"] * 2 + ["walker_stag_party"] * 2
            + ["backpacker"] * 2 + ["influencer", "map_reader"] + ca.EXTRAS)
    spots = [(-1.5, GAP[1] + 1.6, "boss_tour_guide")]
    while len(spots) < 40:
        x, y = rnd.gauss(-4.0, 9.5), GAP[1] + 1.4 + abs(rnd.gauss(0, 4.2))
        if abs(x) < 21.5 and all((x - q[0]) ** 2 + (y - q[1]) ** 2 > 2.1 ** 2 for q in spots):
            spots.append((x, y, rnd.choice(pool)))
    for x, y, slug in spots:
        ob = ca.cast(slug, people, TOY * rnd.uniform(0.94, 1.06))
        ob.location = (x, y, 0.35 * TOY if rnd.random() < 0.12 else 0.0)   # a few hop to see over the rest
        ob.rotation_euler = (math.radians(rnd.uniform(0, 9)), math.radians(rnd.uniform(-4, 4)),
                             ca.heading(-3.0 - x, -136.0 - y) + math.radians(rnd.uniform(-14, 14)))
    root = new_root("truus")
    truus(root, watch=True)
    place(root, -3.0, -136.6, math.pi, HERO * 1.15)   # at the kerb of the road, her back to us
    light_dusk(scene)
    return scene, "eq=saturation=1.06"


def frame_quiet():
    scene, cam, col, plaza, people = base_scene(trams=("west",))
    build_barrier(plaza)
    build_scaffold(col)
    lights_out("hall_glow", "lamp_white")
    heron = ca.cast("heron", people, 1.6)
    heron.location, heron.rotation_euler = (-28.0, ca.Y_QUAY_S - 0.8, 0.0), (0, 0, ca.heading(1.0, 0.25))
    root = new_root("cart_shut")
    cart_shut(root)
    root.location, root.rotation_euler = (*ca.CART_AT, 0.0), (0, 0, math.pi + math.radians(4))
    root.scale = (ca.CART_SCALE,) * 3
    light_overcast(scene)
    return scene, "eq=saturation=0.45:contrast=0.97,colorbalance=bs=0.06:bm=0.05:bh=0.04"


def frame_herring():
    scene, cam, col, plaza, people = base_scene()
    build_scaffold(col)
    build_footbridge(plaza)
    build_haze(plaza, 0.0012, (1.0, 0.93, 0.82, 1.0), top=60.0)
    C = Vector((4.0, -152.0))
    F = Vector((0.93, -0.37)).normalized()   # the cart now faces east, a little towards us
    cart = ca.cast("rapid_herring_cart", people, ca.CART_SCALE)
    cart.location, cart.rotation_euler = (C.x, C.y, 0.0), (0, 0, ca.heading(F.x, F.y))
    cam_pos = Vector((4.7, -165.2, 3.0))

    hk = new_root("henk")
    henk(hk)
    H = C - F * 2.05 + Vector((0.0, 0.1))
    place(hk, H.x, H.y, ca.heading(0.72, -0.69), TOY)

    T = C + F * 2.1 + Vector((0.0, -0.9))
    Gp = T + Vector((2.05, -0.75))
    tr = new_root("truus")
    truus(tr, watch=False, offer=True)
    place(tr, T.x, T.y, ca.heading(Gp.x - T.x, Gp.y - T.y) - math.radians(16), HERO)

    gr = new_root("girl")
    girl(gr, turn=math.radians(28))
    place(gr, Gp.x, Gp.y, ca.heading(T.x - Gp.x, T.y - Gp.y) + math.radians(12), TOY * 0.86)

    heron = ca.cast("heron", people, 1.5)
    heron.location, heron.rotation_euler = (-0.4, -150.3, 0.0), (0, 0, ca.heading(1.0, -0.3))

    # her hat, hung on the corner of the awning nearest to us
    M = Matrix.Translation((C.x, C.y, 0)) @ Matrix.Rotation(ca.heading(F.x, F.y), 4, "Z") @ Matrix.Scale(ca.CART_SCALE, 4)
    corners = [M @ (Vector((sx * 0.80, -0.47, 1.30)) * PART_SCALE) for sx in (-1, 1)]
    corner = min(corners, key=lambda q: (q.xy - cam_pos.xy).length)
    hat = new_root("hat")
    loose_hat(hat)
    hat.scale = (HERO * 0.85,) * 3
    out = (corner.xy - C).normalized()
    axis = Vector((out.x * 0.35, out.y * 0.35 - 0.2, 0.85)).normalized()   # perched on the corner, tipped outwards
    hat.rotation_mode = "QUATERNION"
    hat.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(axis) @ Quaternion((0, 0, 1), math.radians(150))
    hat.location = corner + Vector((out.x * 0.1, out.y * 0.1, 0.12)) - axis * (0.30 * PART_SCALE * HERO * 0.85)

    cam.data.lens = 36.0
    ca.aim(cam, cam_pos, (5.3, -100.0, 1.7))
    focus = (Vector((T.x, T.y, 1.5)) - cam_pos).length
    cam.data.dof.use_dof, cam.data.dof.focus_distance, cam.data.dof.aperture_fstop = True, focus, 0.6
    light_morning(scene)
    return scene, "eq=saturation=1.05"


FRAMES = {"quiet": frame_quiet, "bridge": frame_bridge, "herring": frame_herring}   # in the order they are made


def render(name, out, samples, preview=False):
    scene, grade = FRAMES[name]()
    size = (SIZE[0] // 2, SIZE[1] // 2) if preview else SIZE
    ca.set_quality(scene, samples, size, motion_blur=False)
    png = os.path.join(out, f"sb_{name}{'_preview' if preview else ''}.png")
    if os.path.exists(png):
        os.remove(png)
    dt = ca.render_frame(scene, png)
    if preview:
        jpg = png[:-4] + ".jpg"
    else:
        os.makedirs(STORY_DIR, exist_ok=True)
        jpg = os.path.join(STORY_DIR, f"sb_{name}.jpg")
    ca.ffmpeg("-i", png, "-vf", grade, "-q:v", "3", jpg)
    print(f"{name}: {dt:.0f} s, {samples} samples -> {jpg}", flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", help="scratch directory for the PNG renders (default: the system temp dir)")
    ap.add_argument("--samples", type=int, help="Cycles samples (default 80, preview 20)")
    ap.add_argument("--preview", action="store_true", help="half size, few samples, written to --out only")
    ap.add_argument("frame", choices=[*FRAMES, "all"])
    args = ap.parse_args()
    out = args.out or os.path.join(tempfile.gettempdir(), "storyboard")
    os.makedirs(out, exist_ok=True)
    for name in (list(FRAMES) if args.frame == "all" else [args.frame]):
        render(name, out, args.samples or (20 if args.preview else 80), args.preview)


if __name__ == "__main__":
    main()
