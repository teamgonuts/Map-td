#!/usr/bin/env python3
"""Character pack "Tourist Season", heroes: named one-off locals. So far: the Captain of the Day Watch.

    python tools/blender/packs/tourist_heroes.py                 # build + check + render everything
    python tools/blender/packs/tourist_heroes.py build [name..]  # -> assets/models/tourist/<name>.glb
    python tools/blender/packs/tourist_heroes.py check           # verify the exported .glb conventions
    python tools/blender/packs/tourist_heroes.py render          # -> assets/sprites/tourist/<name>.png (256 px)
                                                                 #    poc/cast/<name>.png (120 px thumbnail)
                                                                 #    poc/cast/<name>_big.png (480 px tall portrait)

Same conventions and render rig as packs/tourist.py (Blender +Z up, models face -Y, origin on the
ground under the centre; exported +Y up, facing +Z). Helpers are imported from tourist.py,
tourist_locals_c.py, build_models.py and render_sheet.py; nothing in those files is changed.
Unlike the other packs this one renders no contact sheet: a hero gets a large portrait instead.
"""
import argparse
import math
import os
import subprocess
import sys
import time

import bpy  # must come first: it registers bmesh/mathutils
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..")))
import build_models as bm  # noqa: E402
import render_sheet as rs  # noqa: E402
import tourist as tp  # noqa: E402  (also registers the pack's shared colours)
import tourist_locals_c as lc  # noqa: E402  (the pack's face and frame helpers)

Part = bm.Part
front, circle, cobble_base, face = tp.front, tp.circle, tp.cobble_base, lc.face
MODEL_DIR, SPRITE_DIR = tp.MODEL_DIR, tp.SPRITE_DIR
CAST_DIR = os.path.join(bm.ROOT, "poc", "cast")
TRI_BUDGET = 3500
SPRITE_SIZE, THUMB_SIZE, PORTRAIT_HEIGHT = 256, 120, 480

# Extra flat colours for this batch (same tuple layout as build_models.MATERIALS).
bm.MATERIALS.update({
    "watch_black": ("#2A2D35", 0.6, 0.0, 0.0),
    "watch_sash": ("#D9272E", 0.55, 0.0, 0.0),
    "watch_buff": ("#DDA95C", 0.7, 0.0, 0.0),
    "watch_buff_shade": ("#B98643", 0.7, 0.0, 0.0),
    "watch_hair": ("#96502A", 0.6, 0.0, 0.0),
    "bell_brass": ("#E6B62E", 0.22, 0.85, 0.0),
    "bell_brass_dark": ("#A77A1C", 0.3, 0.85, 0.0),
})


# --------------------------------------------------------------------------
# Captain of the Day Watch: the civic-guard captain, on the day shift
# --------------------------------------------------------------------------

def hero_day_watch(root):
    base = Part("base")
    cobble_base(base, 0.76)
    base.build(root)
    up = 0.08
    G = bm._xf((0, 0, up))
    hip = 0.78
    LEAN = G @ bm._xf((0, 0, hip), rot=(6, 0, 0)) @ bm._xf((0, 0, -hip))  # everything above the hips leans in

    def world(p):
        return tuple(LEAN @ Vector(p))

    black, buff, sash, hair = "watch_black", "watch_buff", "watch_sash", "watch_hair"

    body = Part("body")
    body.frame = G
    for sx, fy in ((1, -0.11), (-1, 0.07)):  # left foot forward
        body.ball(buff, (sx * 0.18, fy - 0.09, 0.07), scale=(0.13, 0.25, 0.08), sub=1)
        body.rod(buff, (sx * 0.18, fy, 0.08), (sx * 0.175, fy * 0.8, 0.34), 0.12, 0.13, segs=8)
        body.rod(buff, (sx * 0.175, fy * 0.8, 0.27), (sx * 0.175, fy * 0.75, 0.40), 0.145, 0.225, segs=8)  # bucket top
        body.rod("watch_buff_shade", (sx * 0.175, fy * 0.75, 0.40), (sx * 0.175, fy * 0.75, 0.415), 0.225, 0.17,
                 segs=8)
        body.tube(black, [(sx * 0.175, fy * 0.75, 0.36), (sx * 0.18, fy * 0.5, 0.56), (sx * 0.15, 0, 0.82)],
                  [0.15, 0.215, 0.19], segs=8, smooth=1)  # breeches
    body.frame = LEAN
    body.rod(black, (0, 0, 0.68), (0, 0, 0.82), 0.45, 0.42, segs=10, flat=0.8)  # doublet skirt
    body.rod(black, (0, 0, 0.80), (0, 0, 1.24), 0.425, 0.325, segs=10, flat=0.8)
    body.rod(black, (0, 0, 1.24), (0, 0, 1.31), 0.325, 0.17, segs=10, flat=0.8)
    for z, y in ((0.73, -0.36), (0.84, -0.342)):
        body.ball("gold", (0, y, z), r=0.036, sub=1)
    # the sash: a slanted slice just proud of the doublet, right shoulder down to the left hip
    tilt = math.radians(28)
    n, c = Vector((math.sin(tilt), 0, math.cos(tilt))), Vector((0.045, 0, 1.02))
    body.rod(sash, c - n * 0.09, c + n * 0.09, 0.338, 0.304, segs=14, flat=1.39)
    knot = (0.30, -0.255, 0.885)
    body.ball(sash, knot, scale=(0.10, 0.08, 0.09), sub=1)
    for dx, dy, dz, r in ((0.09, -0.07, 0.50, 0.095), (-0.07, -0.09, 0.56, 0.085)):
        body.tube(sash, [knot, (knot[0] + dx * 0.7, knot[1] + dy * 0.8, (knot[2] + dz) / 2 + 0.04),
                         (knot[0] + dx, knot[1] + dy, dz)], [0.06, r * 0.85, r], segs=6, smooth=2, flat=0.4,
                  tip=("gold", 0.8))
    # ruff: two offset rings of chunky pleats
    for z, thick, r_out, r_in, turn, mat in ((1.275, 0.085, 0.47, 0.37, 0.0, "white"),
                                             (1.215, 0.06, 0.45, 0.36, 0.5, "goose_shade")):
        pleats = 12
        pts = [((r_out if k % 2 else r_in) * math.sin(math.pi * (k + turn * 2) / pleats),
                (r_out if k % 2 else r_in) * 0.86 * math.cos(math.pi * (k + turn * 2) / pleats) - 0.02)
               for k in range(2 * pleats)]
        body.prism(mat, pts, thick, loc=(0, 0, z))
    body.build(root)

    # head: upright (chin up) on the leaning body
    hc = world((0, -0.02, 1.60))
    head = Part("head", origin=world((0, 0, 1.30)))
    head.frame = bm._xf(hc)
    c, r = (0, 0, 0), 0.36
    face(head, c, r, brow=-13, brow_mat=hair, ears=False)
    head.ball(hair, (0, 0.09, 0.0), scale=(0.37, 0.33, 0.36))  # long hair to the collar
    head.ball(hair, (0, 0.21, -0.20), scale=(0.31, 0.17, 0.20), sub=1)
    for sx in (-1, 1):
        head.ball(hair, (sx * 0.30, 0.07, -0.13), scale=(0.12, 0.19, 0.25), sub=1)
        x, y, z = front(c, r, sx * 0.03, -0.105, 0.01)  # moustache, ends curled up
        head.tube(hair, [(x, y, z), (sx * 0.115, y + 0.012, z - 0.012), (sx * 0.20, y + 0.07, z + 0.05)],
                  [0.032, 0.03, 0.012], segs=5, smooth=2)
    x, y, z = front(c, r, 0, -0.175)
    head.box("mouth", (x, y, z), (0.09, 0.04, 0.03))
    head.rod(hair, (0, -0.265, -0.245), (0, -0.39, -0.37), 0.075, 0.012, segs=6)  # pointed beard
    head.ball(hair, (0, -0.265, -0.245), r=0.075, sub=1)
    head.frame = HAT = bm._xf(hc) @ bm._xf((0, 0, 0), rot=(-13, 7, 0))  # wide hat, tipped back and cocked
    head.rod("black", (0, 0, 0.185), (0, 0, 0.215), 0.60, 0.61, segs=14)
    head.rod("black", (0, 0, 0.215), (0, 0, 0.235), 0.61, 0.57, segs=14)
    head.rod("black", (0, 0, 0.225), (0, 0, 0.50), 0.335, 0.275, segs=12)
    head.rod("black", (0, 0, 0.50), (0, 0, 0.555), 0.275, 0.19, segs=12)
    head.rod(buff, (0, 0, 0.23), (0, 0, 0.295), 0.35, 0.335, segs=12)  # hat band
    head.ball("gold", (-0.20, -0.275, 0.265), r=0.055, sub=1)  # the clasp the plume grows from
    # ostrich plume: a fat, fluffy curl from the clasp, over the crown, drooping off the far side
    path = [(-0.22, -0.28, 0.30), (-0.14, -0.26, 0.60), (0.12, -0.14, 0.80), (0.42, 0.02, 0.76), (0.64, 0.14, 0.56),
            (0.70, 0.18, 0.36)]
    size = [0.085, 0.15, 0.18, 0.17, 0.14, 0.10]
    pts, rad = bm._spline(path, size, 2)
    head.tube("goose_shade", path, [0.03, 0.035, 0.035, 0.03, 0.025, 0.02], segs=4, smooth=2)  # quill
    for k, (p, q) in enumerate(zip(pts, rad)):
        head.ball("white", p, scale=(q, q * 0.82, q), rot=(0, 0, 40 * k), sub=1)
    head.build(root)

    # left arm: points down the street
    arm_l = Part("arm_point", origin=world((0.30, 0, 1.18)))
    arm_l.frame = LEAN
    arm_l.tube(black, [(0.30, 0, 1.18), (0.50, -0.24, 1.25), (0.62, -0.56, 1.36)], 0.10, segs=6, smooth=2)
    arm_l.rod(buff, (0.635, -0.60, 1.375), (0.575, -0.43, 1.315), 0.105, 0.17, segs=8)  # gauntlet cuff
    arm_l.ball(buff, (0.66, -0.67, 1.40), r=0.12)
    arm_l.rod(buff, (0.67, -0.72, 1.42), (0.74, -1.02, 1.50), 0.055, 0.048, segs=6)
    arm_l.build(root)

    # right arm: the partisan, planted on the cobbles
    hand = (-0.63, -0.33, 1.17)
    arm_r = Part("arm_pole", origin=world((-0.30, 0, 1.18)))
    arm_r.frame = LEAN
    arm_r.tube(black, [(-0.30, 0, 1.18), (-0.54, -0.10, 1.02), (-0.62, -0.30, 1.14)], 0.10, segs=6, smooth=2)
    arm_r.rod(buff, (-0.62, -0.30, 1.14), (-0.565, -0.165, 1.06), 0.105, 0.17, segs=8)
    arm_r.ball(buff, hand, r=0.12)
    POLE = bm._xf(world(hand), rot=(5, -8, 0))
    foot = -(world(hand)[2] - up) / (math.cos(math.radians(5)) * math.cos(math.radians(8))) + 0.01
    arm_r.frame = POLE
    arm_r.rod("wood_dark", (0, 0, foot), (0, 0, 1.10), 0.036, segs=6)
    arm_r.rod("bell_brass_dark", (0, 0, foot), (0, 0, foot + 0.10), 0.045, 0.05, segs=6)  # ferrule
    arm_r.rod("bell_brass_dark", (0, 0, 0.98), (0, 0, 1.14), 0.05, 0.065, segs=8)  # socket
    arm_r.rod("gold", (0, 0, 0.95), (0, 0, 0.99), 0.07, segs=8)
    arm_r.rod(sash, (0, 0, 0.96), (0, 0, 0.78), 0.055, 0.115, segs=8)  # tassel
    arm_r.build(root)

    # the blade is a bike bell: dome, centre screw, thumb lever
    top = tuple(POLE @ Vector((0, 0, 1.13)))
    bell = Part("bell", origin=top)  # ring it: scale / shake
    bell.frame = bm._xf(top, rot=(14, -8, 0))
    bell.rod("steel", (0, 0, -0.03), (0, 0, 0.09), 0.045, segs=6)
    bell.rod("bell_brass_dark", (0, 0, 0.05), (0, 0, 0.115), 0.25, 0.30, segs=14)
    bell.tube("bell_brass", [(0, 0, 0.115), (0, 0, 0.22), (0, 0, 0.315), (0, 0, 0.385), (0, 0, 0.425), (0, 0, 0.44)],
              [0.315, 0.305, 0.265, 0.195, 0.105, 0.02], segs=14, smooth=1)
    bell.ball("bell_brass_dark", (0, 0, 0.455), r=0.05, sub=1)
    bell.rod("steel", (-0.20, -0.14, 0.085), (-0.37, -0.28, 0.10), 0.034, segs=5)
    bell.ball("black", (-0.39, -0.295, 0.10), r=0.07, sub=1)
    bell.build(root)


# name: (builder, uniform scale, display name, role, role colour, pose: hover height and yaw in degrees)
MODELS = {
    "hero_day_watch": (hero_day_watch, 0.94, "CAPTAIN OF THE DAY WATCH", "HERO", tp.TOWER, 0.0, 0),
}


# --------------------------------------------------------------------------
# Build / export / check (same exporter settings and checks as packs/tourist.py)
# --------------------------------------------------------------------------

def build_model(name):
    builder, Part.scale = MODELS[name][:2]
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    builder(root)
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
    for name in MODELS:
        path = os.path.join(MODEL_DIR, name + ".glb")
        if not os.path.exists(path):
            print(f"{name:22s} MISSING")
            ok = False
            continue
        bpy.ops.wm.read_factory_settings(use_empty=True)
        blo, bhi = tp.blender_bounds(build_model(name))
        lo, hi, tris, clean, flat, root_at_origin = tp.glb_stats(path)
        # Blender (x, y, z) -> glTF (x, z, -y): Blender's -Y front must come out as glTF +Z
        want_lo, want_hi = (blo[0], blo[2], -bhi[1]), (bhi[0], bhi[2], -blo[1])
        axes = all(abs(lo[i] - want_lo[i]) < 2e-3 and abs(hi[i] - want_hi[i]) < 2e-3 for i in range(3))
        grounded = abs(lo[1]) < 0.03
        centred = abs(lo[0] + hi[0]) < 0.5 and abs(lo[2] + hi[2]) < 0.9
        good = axes and grounded and centred and clean and flat and root_at_origin and tris <= TRI_BUDGET
        ok = ok and good
        print(f"{name:22s} {tris:5d} tris  height(+Y) {hi[1]:.2f}  width(X) {hi[0] - lo[0]:.2f}  "
              f"z {lo[2]:+.2f}..{hi[2]:+.2f}  minY {lo[1]:+.3f}  axes={'ok' if axes else 'BAD'} "
              f"no-rot/scale={'ok' if clean else 'BAD'} flat-materials={'ok' if flat else 'BAD'} "
              f"{'OK' if good else 'FAIL'}")
    print("check:", "all conventions hold" if ok else "FAILED")
    return ok


# --------------------------------------------------------------------------
# Sprite, review-page thumbnail and portrait, on render_sheet's rig
# --------------------------------------------------------------------------

THUMB_CODE = ("import sys; from PIL import Image; "
              "Image.open(sys.argv[1]).convert('RGBA').resize((int(sys.argv[3]),) * 2, Image.LANCZOS)"
              ".save(sys.argv[2], optimize=True)")


def thumbnail(src, dst, size=THUMB_SIZE):
    """The review page's small face, made exactly as faces() in tools/roster-tourist-season.py makes it."""
    try:
        from PIL import Image
        Image.open(src).convert("RGBA").resize((size, size), Image.LANCZOS).save(dst, optimize=True)
    except ImportError:  # the bpy venv has no Pillow: borrow the system Python, as the roster tool does
        try:
            subprocess.run(["python3", "-c", THUMB_CODE, src, dst, str(size)], check=True)
        except (OSError, subprocess.CalledProcessError):
            print(f"Pillow not installed: {os.path.relpath(dst, bm.ROOT)} not refreshed")
            return
    print("wrote", os.path.relpath(dst, bm.ROOT))


def frame_tall(cam, objs, height, margin=1.05):
    """Fit objs into a frame `height` pixels tall and only as wide as the silhouette needs. Returns the pixel size."""
    x0, x1, y0, y1 = rs.screen_bounds(cam, objs)
    rot = cam.rotation_euler.to_matrix()
    cam.location += rot @ Vector(((x0 + x1) / 2, (y0 + y1) / 2, 0))
    width = min(height, 2 * math.ceil(height * (x1 - x0) / (y1 - y0) / 2))
    cam.data.ortho_scale = (y1 - y0) * margin  # the frame is never wider than tall, so this is its height
    return width, height


def render(sprite_samples=28, portrait_samples=96, sprite_dir=SPRITE_DIR, cast_dir=CAST_DIR, only=None):
    start = time.time()
    os.makedirs(sprite_dir, exist_ok=True)
    os.makedirs(cast_dir, exist_ok=True)
    scene, cam, ground = rs.setup_scene()
    ground.hide_render = True  # transparent film, no ground or captions
    for name, (_, _, _, _, _, hover, yaw) in MODELS.items():
        if only and name not in only:
            continue
        root, objs = tp.import_model(name)
        root.location = (0, 0, hover)
        root.rotation_mode = "XYZ"
        root.rotation_euler = (0, 0, math.radians(yaw))  # presentation only; the .glb itself faces +Z
        sprite = os.path.join(sprite_dir, name + ".png")
        rs.frame(cam, objs, margin=1.08)
        rs.render(scene, sprite, (SPRITE_SIZE, SPRITE_SIZE), sprite_samples, transparent=True)
        thumb = name + ("_thumb.png" if os.path.samefile(cast_dir, sprite_dir) else ".png")  # --preview: one folder
        thumbnail(sprite, os.path.join(cast_dir, thumb))
        size = frame_tall(cam, objs, PORTRAIT_HEIGHT)
        rs.render(scene, os.path.join(cast_dir, name + "_big.png"), size, portrait_samples, transparent=True)
        for o in objs:
            o.hide_render = True
    print(f"render total {time.time() - start:.1f}s")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("command", nargs="?", default="all", choices=["all", "build", "check", "render"])
    ap.add_argument("names", nargs="*", help="models to build / render (default: all)")
    ap.add_argument("--sprite-samples", type=int, default=28)
    ap.add_argument("--portrait-samples", type=int, default=96)
    ap.add_argument("--preview", metavar="DIR", help="write the sprite, thumbnail and portrait to DIR instead")
    args = ap.parse_args()
    if args.command in ("all", "build"):
        build(args.names)
    if args.command in ("all", "check"):
        if not check() and args.command == "check":
            sys.exit(1)
    if args.command in ("all", "render"):
        kw = dict(sprite_samples=args.sprite_samples, portrait_samples=args.portrait_samples,
                  only=args.names if args.command == "render" else None)
        if args.preview:
            os.makedirs(args.preview, exist_ok=True)
            kw.update(sprite_dir=args.preview, cast_dir=args.preview)
        render(**kw)


if __name__ == "__main__":
    main()
