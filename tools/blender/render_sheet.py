#!/usr/bin/env python3
"""Render the character contact sheet and the per-model UI sprites.

    python tools/blender/render_sheet.py

Reads assets/models/*.glb (building them first if missing) and writes
assets/renders/character_sheet.png (1800x1200) and assets/sprites/<name>.png
(256x256, transparent). Cycles on CPU, low samples + OpenImageDenoise.
"""
import math
import os
import sys
import time

import bpy  # must come first: it registers mathutils
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_models  # noqa: E402

ROOT = build_models.ROOT
SHEET_PATH = os.path.join(ROOT, "assets", "renders", "character_sheet.png")
SPRITE_DIR = os.path.join(ROOT, "assets", "sprites")

BACKDROP = "#EAF3EC"
SHEET_SIZE, SPRITE_SIZE = (1800, 1200), 256
SHEET_SAMPLES, SPRITE_SAMPLES = 64, 64
AZIMUTH, ELEVATION = 30.0, 22.0  # camera: degrees off the model's front / above the horizon
FRAME_W = 12.0  # sheet width in Blender units (height follows the 3:2 aspect)
COLUMN_X, ROW_FEET_Y = (-3.9, 0.0, 3.9), (1.0, -2.8)  # screen-space grid, relative to frame centre

# sheet order, row by row: (model, label, role, role colour)
SHEET = [
    ("flamingo_sentry", "FLAMINGO SENTRY", "TOWER", "#2F9E55"),
    ("gnome_sniper", "GNOME SNIPER", "TOWER", "#2F9E55"),
    ("sprinkler", "SPRINKLER", "TOWER", "#2F9E55"),
    ("goose", "GOOSE", "ENEMY", "#E2622B"),
    ("rogue_roomba", "ROGUE ROOMBA", "ENEMY", "#E2622B"),
    ("hoa_inspector", "HOA INSPECTOR", "BOSS", "#C62F4A"),
]


def setup_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.max_bounces = 4
    scene.cycles.use_denoising = True
    try:
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
    except TypeError:  # build without OIDN: fall back to raw samples
        scene.cycles.use_denoising = False
    scene.view_settings.view_transform = "Standard"  # keep the flat palette true to its hex values
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.compression = 80
    scene.render.resolution_percentage = 100

    # World: the camera sees the mint backdrop, everything else gets soft white fill light.
    world = bpy.data.worlds.new("backdrop")
    scene.world = world
    nt = world.node_tree
    nt.nodes.clear()
    path, out = nt.nodes.new("ShaderNodeLightPath"), nt.nodes.new("ShaderNodeOutputWorld")
    fill, seen, mix = (nt.nodes.new(t) for t in ("ShaderNodeBackground", "ShaderNodeBackground", "ShaderNodeMixShader"))
    fill.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    fill.inputs["Strength"].default_value = 0.62
    seen.inputs["Color"].default_value = build_models.hex_rgba(BACKDROP)
    nt.links.new(path.outputs["Is Camera Ray"], mix.inputs[0])
    nt.links.new(fill.outputs[0], mix.inputs[1])
    nt.links.new(seen.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])

    cam = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    cam.data.type = "ORTHO"
    cam.data.clip_end = 500
    scene.collection.objects.link(cam)
    scene.camera = cam
    az, el = math.radians(AZIMUTH), math.radians(ELEVATION)
    to_cam = Vector((-math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
    cam.rotation_euler = (-to_cam).to_track_quat("-Z", "Y").to_euler()
    cam.location = to_cam * 60

    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 0.62
    sun.data.angle = math.radians(14)  # wide disc = soft shadow edge
    scene.collection.objects.link(sun)
    right, away = ground_axes(cam)
    to_sun = (-0.75 * right - 0.55 * away + Vector((0, 0, 1.25))).normalized()
    sun.rotation_euler = (-to_sun).to_track_quat("-Z", "Y").to_euler()

    bpy.ops.mesh.primitive_plane_add(size=400)
    ground = bpy.context.object
    ground.name = "ground"
    ground.is_shadow_catcher = True  # shows the backdrop colour, darkened by shadows
    return scene, cam, ground


def ground_axes(cam):
    """Screen-right and screen-up directions, flattened onto the ground plane."""
    rot = cam.rotation_euler.to_matrix()
    right = (rot @ Vector((1, 0, 0))).normalized()
    away = rot @ Vector((0, 0, -1))
    away.z = 0
    return right, away.normalized()


def import_model(name):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(build_models.OUT_DIR, name + ".glb"))
    objs = [o for o in bpy.data.objects if o not in before]
    return next(o for o in objs if o.parent is None), objs


def screen_bounds(cam, objs):
    """Bounding box of mesh vertices in the camera's (right, up) plane."""
    bpy.context.view_layer.update()
    inv = cam.matrix_world.inverted()
    pts = [inv @ (o.matrix_world @ v.co) for o in objs if o.type == "MESH" for v in o.data.vertices]
    xs, ys = [p.x for p in pts], [p.y for p in pts]
    return min(xs), max(xs), min(ys), max(ys)


def frame(cam, objs, margin=1.1):
    """Centre the ortho camera on objs and fit them into a square frame."""
    x0, x1, y0, y1 = screen_bounds(cam, objs)
    rot = cam.rotation_euler.to_matrix()
    cam.location += rot @ Vector(((x0 + x1) / 2, (y0 + y1) / 2, 0))
    cam.data.ortho_scale = max(x1 - x0, y1 - y0) * margin


def flat_material(name, hexcol):
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    nt.nodes.clear()
    emit, out = nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeOutputMaterial")
    emit.inputs["Color"].default_value = build_models.hex_rgba(hexcol)
    nt.links.new(emit.outputs[0], out.inputs["Surface"])
    return mat


def add_label(cam, text, size, hexcol, anchor, drop):
    """Camera-facing caption `drop` units below a ground anchor (screen space)."""
    curve = bpy.data.curves.new("label", "FONT")
    curve.body, curve.size, curve.align_x, curve.space_character = text, size, "CENTER", 1.12
    obj = bpy.data.objects.new("label", curve)
    bpy.context.scene.collection.objects.link(obj)
    rot = cam.rotation_euler.to_matrix()
    obj.rotation_euler = cam.rotation_euler
    # ortho camera: sliding along the view axis keeps the screen position but lifts it clear of the ground
    obj.location = anchor - (rot @ Vector((0, 1, 0))) * drop - (rot @ Vector((0, 0, -1))) * 12
    obj.visible_shadow = obj.visible_diffuse = obj.visible_glossy = False
    curve.materials.append(flat_material("label_" + hexcol, hexcol))
    return obj


def render(scene, path, size, samples, transparent):
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.cycles.samples = samples
    scene.render.film_transparent = transparent
    scene.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
    scene.render.filepath = path
    t = time.time()
    bpy.ops.render.render(write_still=True)
    print(f"rendered {os.path.relpath(path, ROOT)} in {time.time() - t:.1f}s")


def main():
    start = time.time()
    if not all(os.path.exists(os.path.join(build_models.OUT_DIR, n + ".glb")) for n, *_ in SHEET):
        build_models.main()
    os.makedirs(os.path.dirname(SHEET_PATH), exist_ok=True)
    os.makedirs(SPRITE_DIR, exist_ok=True)
    scene, cam, ground = setup_scene()
    right, away = ground_axes(cam)
    lift = 1 / math.sin(math.radians(ELEVATION))  # ground distance per unit of screen height

    # --- contact sheet: 3x2 grid laid out in screen space, feet on a shared line per row
    models, labels = {}, []
    for i, (name, title, role, colour) in enumerate(SHEET):
        root, objs = import_model(name)
        anchor = right * COLUMN_X[i % 3] + away * ROW_FEET_Y[i // 3] * lift
        root.location = anchor
        x0, x1, _, _ = screen_bounds(cam, objs)
        root.location += right * (COLUMN_X[i % 3] - (x0 + x1) / 2)  # centre the silhouette over its caption
        models[name] = objs
        labels.append(add_label(cam, title, 0.25, "#2B3A33", anchor, 0.64))
        labels.append(add_label(cam, role, 0.15, colour, anchor, 0.90))
    cam.data.ortho_scale = FRAME_W
    x0, x1, y0, y1 = screen_bounds(cam, [o for objs in models.values() for o in objs])
    half_w, half_h = FRAME_W / 2, FRAME_W * SHEET_SIZE[1] / SHEET_SIZE[0] / 2
    print(f"sheet bounds x {x0:.2f}..{x1:.2f} (of +-{half_w:.2f}), y {y0:.2f}..{y1:.2f} (of +-{half_h:.2f})")
    if x0 < -half_w or x1 > half_w or y0 < -half_h or y1 > half_h:
        print("WARNING: sheet models overflow the frame")
    render(scene, SHEET_PATH, SHEET_SIZE, SHEET_SAMPLES, transparent=False)

    # --- sprites: one model at a time, transparent film, no ground or captions
    for obj in [ground] + labels:
        obj.hide_render = True
    for name, objs in models.items():
        for other in models.values():
            for o in other:
                o.hide_render = other is not objs or o.name.startswith("spray")  # icons skip the water FX
        frame(cam, [o for o in objs if not o.hide_render])
        render(scene, os.path.join(SPRITE_DIR, name + ".png"), (SPRITE_SIZE, SPRITE_SIZE), SPRITE_SAMPLES,
               transparent=True)
    print(f"total {time.time() - start:.1f}s")


if __name__ == "__main__":
    main()
