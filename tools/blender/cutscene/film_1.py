#!/usr/bin/env python3
"""Film 1b, Monday: "Every morning". Ten seconds that follow the arrival film: we meet Greet.

    python tools/blender/cutscene/film_1.py --out <scratch> animatic        # every shot, half size, 8 samples
    python tools/blender/cutscene/film_1.py --out <scratch> render [--shot N] [--part i/n]
    python tools/blender/cutscene/film_1.py --out <scratch> encode          # -> poc/media/film_1b_monday.mp4 + .jpg
    python tools/blender/cutscene/film_1.py --out <scratch> sheet [frames]  # contact sheet of the film as it stands
    python tools/blender/cutscene/film_1.py --out <scratch> still 60 200    # single frames, quick, scratch only
    python tools/blender/cutscene/film_1.py --out <scratch> status
    python tools/blender/cutscene/film_1.py cues                            # -> tools/audio/cues/film_1b.json

Shots (24 fps, frames 0..239; docs/story/screenplay.md, Film 1b):
    1  0.0- 4.0 s  eye level at Henk's herring cart: Henk waves, Greet stands beside it with her arms folded and a
                   bag of oranges, the visitors pour past on both sides, one stops for a selfie, a wheelie case
                   clips the bag and three oranges roll away; the Preacher on his crate behind them
    2  4.0- 7.0 s  close on Greet: she watches an orange roll off, then turns to us
    3  7.0-10.0 s  the same camera: she points straight at us; the Girl with the red suitcase comes up behind
                   her, a finger raised
One scene for the whole film: the arrival film's square, sun and sky (centraal_arrival.shot3), the cast of
story_cast.py, the visitors of the arrival film. Nothing is keyframed: update(frame) poses every toy, on twos,
and the cameras do not move, so every second frame is rendered and held. No text, logos or symbols anywhere.

Frames go to --out: <out>/animatic/f_0000.png (480x270, 8 samples, every fourth frame held), <out>/final/
f_0000.png (960x540). `encode` takes the final frame where there is one and the animatic frame otherwise, so the
film always plays end to end. Rendering is resumable: frames that exist are skipped.

film_5.py imports the pipeline at the top of this file (Film, the commands, the small animation helpers).
"""
import argparse
import json
import math
import os
import random
import shutil
import subprocess
import sys
import time
from types import SimpleNamespace

sys.dont_write_bytecode = True

import bpy  # must come first: it registers bmesh/mathutils
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import storyboard as sb  # noqa: E402  (brings centraal_arrival, build_models and the packs with it)
import story_cast as sc  # noqa: E402

ca = sb.ca
FPS = 24
SIZE = (960, 540)
ROOT = ca.ROOT
MEDIA_DIR = ca.MEDIA_DIR
CUES_DIR = os.path.join(ROOT, "tools", "audio", "cues")
FAR = -900.0   # where a toy waits when it is not in the picture


# ==========================================================================
# The pipeline (shared with film_5.py)
# ==========================================================================

class Film:
    """name: the media file's base name. shots: {n: (first, last)} frames. build() -> a namespace with scene,
    cams {shot: camera object} and update(frame). step: {shot: 1 or 2} (2: rendered on twos and held).
    samples: {shot: Cycles samples}. grade: an ffmpeg filter for the encode, or None. poster: a frame number.
    cues() -> the dict for the sound cue list, cues_name its file name."""

    def __init__(self, name, shots, build, step, samples, poster, cues, cues_name, grade=None, doc=""):
        self.name, self.shots, self.build, self.step, self.samples = name, shots, build, step, samples
        self.poster, self.cues, self.cues_name, self.grade, self.doc = poster, cues, cues_name, grade, doc
        self.total = max(b for _, b in shots.values())

    def shot_of(self, f):
        return next(n for n, (a, b) in self.shots.items() if a <= f < b)

    def src(self, f, step=None):
        """The frame that is rendered for frame f (itself, or the frame it holds)."""
        n = self.shot_of(f)
        a = self.shots[n][0]
        k = step or self.step[n]
        return a + ((f - a) // k) * k


def smooth(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def ramp(t, t0, t1):
    """0 before t0, 1 after t1, eased in between."""
    return smooth((t - t0) / (t1 - t0)) if t1 > t0 else float(t >= t1)


def lerp(a, b, u):
    return a + (b - a) * u


def track(t, keys):
    """Piecewise eased value: keys = [(time, value), ...] in order; holds before the first and after the last."""
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if t < t1:
            return lerp(v0, v1, smooth((t - t0) / (t1 - t0)))
    return keys[-1][1]


def snap(t, t0, dur=0.25):
    """0 -> 1 from t0, there after about a third of `dur`, one overshoot, settled after `dur`: a toy's quick move."""
    x = (t - t0) / dur
    if x <= 0:
        return 0.0
    return 1.0 - math.exp(-3.5 * x) * math.cos(1.6 * math.pi * x)


def ring(t, t0, freq=2.4, decay=3.0):
    """A damped swing that starts at t0: 1 at the start, then back and forth."""
    x = t - t0
    return math.exp(-decay * x) * math.cos(2 * math.pi * freq * x) if x >= 0 else 0.0


def talking(t, lines):
    """lines: [(start, [syllable lengths...])]: True while a syllable's mouth is open."""
    for start, syl in lines:
        x = t - start
        for ln in syl:
            if 0 <= x < abs(ln) * 0.62 and ln > 0:
                return True
            x -= abs(ln)
    return False


def show(root, at=None, yaw=None, scale=None, z=0.0):
    """Put a figure (its root) in the picture, or with at=None out of it."""
    if at is None:
        root.location = (0.0, 0.0, FAR)
        return
    root.location = (at[0], at[1], z)
    if yaw is not None:
        root.rotation_euler = (0.0, 0.0, yaw)
    if scale is not None:
        root.scale = (scale,) * 3


def deg(*a):
    return tuple(math.radians(x) for x in a) if len(a) > 1 else math.radians(a[0])


def camera(scene, name, pos, target, lens, focus=None, fstop=None):
    cam = bpy.data.objects.new(name, bpy.data.cameras.new(name))
    cam.data.sensor_width = 36.0
    cam.data.clip_start, cam.data.clip_end = 0.1, 2000.0
    cam.rotation_mode = "XYZ"
    cam.data.lens = lens
    scene.collection.objects.link(cam)
    ca.aim(cam, pos, target)
    if fstop:
        cam.data.dof.use_dof = True
        cam.data.dof.focus_distance = (Vector(focus) - Vector(pos)).length
        cam.data.dof.aperture_fstop = fstop
    return cam


def aim_part(part, target, along, amount=1.0):
    """Turn a part (an arm) about its pivot so that its local direction `along` points at the world point
    `target`. Call after the scene has been updated with the part's rotation at zero."""
    part.rotation_euler = (0.0, 0.0, 0.0)
    bpy.context.view_layer.update()
    mw = part.matrix_world
    a = (mw.to_3x3() @ Vector(along)).normalized()
    b = (Vector(target) - mw.translation).normalized()
    qw = a.rotation_difference(b)
    rp = part.parent.matrix_world.to_quaternion()
    q = rp.inverted() @ qw @ rp
    e = q.to_euler("XYZ")
    part.rotation_euler = (e.x * amount, e.y * amount, e.z * amount)
    return e


def frame_file(out, kind, f):
    return os.path.join(out, kind, f"f_{f:04d}.png")


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], check=True)


def render_frames(film, out, frames, kind, samples=None, size=None, step=None, dest=None):
    """Render the given film frames (skipping those on disk). kind: "final", "animatic" or "stills"."""
    todo = [f for f in frames if not os.path.exists(dest(f) if dest else frame_file(out, kind, f))]
    if not todo:
        return
    os.makedirs(os.path.join(out, kind), exist_ok=True)
    t0 = time.time()
    S = film.build()
    print(f"scene built in {time.time() - t0:.0f} s", flush=True)
    scene = S.scene
    for f in todo:
        path = dest(f) if dest else frame_file(out, kind, f)
        if os.path.exists(path):
            continue
        n = film.shot_of(f)
        src = film.src(f, step)
        src_path = path if dest else frame_file(out, kind, src)
        if not os.path.exists(src_path):
            ca.set_quality(scene, samples or film.samples[n], size or SIZE, motion_blur=False)
            scene.camera = S.cams[n]
            scene.frame_set(src)
            S.update(src)
            bpy.context.view_layer.update()
            tmp = src_path[:-4] + f".part{os.getpid()}.png"
            dt = ca.render_frame(scene, tmp)
            os.replace(tmp, src_path)
            print(f"{film.name} {kind} shot {n} frame {src:3d}  {dt:5.1f} s", flush=True)
        if src_path != path:
            shutil.copyfile(src_path, path + ".tmp")
            os.replace(path + ".tmp", path)


def mix(film, out):
    """<out>/mix/f_0000.png for every frame: the final frame, else the animatic one scaled up. Returns counts."""
    d = os.path.join(out, "mix")
    up = os.path.join(out, "animatic_up")
    os.makedirs(d, exist_ok=True)
    os.makedirs(up, exist_ok=True)
    count = {"final": 0, "animatic": 0, "missing": 0}
    last = None
    for f in range(film.total):
        dst = frame_file(out, "mix", f)
        fin, ani = frame_file(out, "final", f), frame_file(out, "animatic", f)
        src = None
        if os.path.exists(fin):
            src, kind = fin, "final"
        elif os.path.exists(ani):
            src, kind = os.path.join(up, os.path.basename(ani)), "animatic"
            if not os.path.exists(src) or os.path.getmtime(src) < os.path.getmtime(ani):
                ffmpeg("-i", ani, "-vf", f"scale={SIZE[0]}:{SIZE[1]}:flags=bicubic", src)
        else:
            src, kind = last, "missing"
        count[kind] += 1
        if os.path.lexists(dst):
            os.remove(dst)
        if src is None:
            raise SystemExit(f"no frame at all for {f}: run `animatic` first")
        os.symlink(src, dst)
        last = src
    return count


def per_shot(film, out):
    rows = []
    for n, (a, b) in film.shots.items():
        fin = sum(os.path.exists(frame_file(out, "final", f)) for f in range(a, b))
        ani = sum(os.path.exists(frame_file(out, "animatic", f)) for f in range(a, b))
        rows.append((n, a / FPS, b / FPS, fin, ani, b - a))
    return rows


def cmd_status(film, out, args=None):
    for n, t0, t1, fin, ani, tot in per_shot(film, out):
        state = "final" if fin == tot else ("animatic" if fin == 0 else "part final")
        print(f"shot {n}  {t0:5.2f}-{t1:5.2f} s  final {fin}/{tot}  animatic {ani}/{tot}  -> {state}")


def cmd_encode(film, out, args=None):
    count = mix(film, out)
    os.makedirs(MEDIA_DIR, exist_ok=True)
    dst = os.path.join(MEDIA_DIR, film.name + ".mp4")
    vf = ["-vf", film.grade] if film.grade else []
    ffmpeg("-framerate", str(FPS), "-i", os.path.join(out, "mix", "f_%04d.png"), *vf, "-an", "-c:v", "libx264",
           "-profile:v", "main", "-pix_fmt", "yuv420p", "-crf", "23", "-preset", "slow", "-r", str(FPS),
           "-frames:v", str(film.total), "-movflags", "+faststart", dst)
    jpg = os.path.join(MEDIA_DIR, film.name + ".jpg")
    ffmpeg("-i", frame_file(out, "mix", film.poster), *vf, "-frames:v", "1", "-q:v", "2", jpg)
    print(f"wrote {dst} ({os.path.getsize(dst) / 1e6:.2f} MB, {film.total / FPS:.1f} s) and {jpg}: {count}", flush=True)
    cmd_status(film, out)


def cmd_sheet(film, out, args):
    mix(film, out)
    frames = args.frames or list(range(0, film.total, max(1, film.total // 24)))
    d = os.path.join(out, "sheet")
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    for i, f in enumerate(frames):
        os.symlink(os.path.realpath(frame_file(out, "mix", f)), os.path.join(d, f"p_{i:03d}.png"))
    cols = args.cols
    rows = (len(frames) + cols - 1) // cols
    vf = (film.grade + "," if film.grade else "") + f"scale={args.width}:-1,tile={cols}x{rows}:padding=4"
    dst = os.path.join(out, args.name)
    ffmpeg("-framerate", "1", "-i", os.path.join(d, "p_%03d.png"), "-vf", vf, "-frames:v", "1", "-q:v", "3", dst)
    print("wrote", dst, "frames", frames)


def cmd_animatic(film, out, args):
    frames = list(range(film.total)) if args.shot is None else list(range(*film.shots[args.shot]))
    render_frames(film, out, frames, "animatic", samples=args.samples, size=(SIZE[0] // 2, SIZE[1] // 2),
                  step=args.step)
    cmd_encode(film, out)


def cmd_render(film, out, args):
    shots = [args.shot] if args.shot else list(film.shots)
    for n in shots:
        frames = list(range(*film.shots[n]))
        if args.part:
            i, k = (int(x) for x in args.part.split("/"))
            frames = [f for f in frames if (film.src(f) // film.step[n]) % k == i]
        t = time.time()
        render_frames(film, out, frames, "final", samples=args.samples)
        print(f"shot {n} done in {(time.time() - t) / 60:.1f} min", flush=True)
        if not args.part:
            cmd_encode(film, out)


def cmd_still(film, out, args):
    d = os.path.join(out, "stills")
    os.makedirs(d, exist_ok=True)
    size = (args.width, args.width * 9 // 16)
    names = {f: os.path.join(d, f"s_{f:04d}.png") for f in args.frames}
    for p in names.values():
        if os.path.exists(p):
            os.remove(p)
    render_frames(film, out, args.frames, "stills", samples=args.samples, size=size, step=1, dest=lambda f: names[f])
    if len(args.frames) > 1:
        tmp = os.path.join(d, "tile")
        shutil.rmtree(tmp, ignore_errors=True)
        os.makedirs(tmp)
        for i, f in enumerate(args.frames):
            os.symlink(names[f], os.path.join(tmp, f"p_{i:03d}.png"))
        cols = min(args.cols, len(args.frames))
        rows = (len(args.frames) + cols - 1) // cols
        vf = (film.grade + "," if film.grade else "") + f"tile={cols}x{rows}:padding=4"
        ffmpeg("-framerate", "1", "-i", os.path.join(tmp, "p_%03d.png"), "-vf", vf, "-frames:v", "1", "-q:v", "3",
               os.path.join(d, "sheet.jpg"))
        print("wrote", os.path.join(d, "sheet.jpg"))


def cmd_cues(film, out=None, args=None):
    os.makedirs(CUES_DIR, exist_ok=True)
    path = os.path.join(CUES_DIR, film.cues_name)
    data = film.cues()
    with open(path, "w") as fh:
        fh.write("{\n")
        for k, v in data.items():
            if k != "cues":
                fh.write(f"  {json.dumps(k)}: {json.dumps(v)},\n")
        fh.write('  "cues": [\n')
        fh.write(",\n".join("    " + json.dumps(c) for c in data["cues"]))
        fh.write("\n  ]\n}\n")
    print("wrote", path, f"({len(data['cues'])} cues)")


def main(film):
    ap = argparse.ArgumentParser(description=film.doc.split("\n")[0])
    ap.add_argument("--out", help="scratch directory for frames (default $FILM_OUT or <tmp>/<film name>)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("animatic")
    p.add_argument("--shot", type=int, choices=sorted(film.shots))
    p.add_argument("--samples", type=int, default=8)
    p.add_argument("--step", type=int, default=4, help="render every Nth frame and hold it")
    p = sub.add_parser("render")
    p.add_argument("--shot", type=int, choices=sorted(film.shots))
    p.add_argument("--samples", type=int)
    p.add_argument("--part", help="i/n: only every nth rendered frame, starting at the ith (for two processes)")
    sub.add_parser("encode")
    sub.add_parser("status")
    sub.add_parser("cues")
    p = sub.add_parser("sheet")
    p.add_argument("frames", nargs="*", type=int)
    p.add_argument("--cols", type=int, default=4)
    p.add_argument("--width", type=int, default=480)
    p.add_argument("--name", default="sheet.jpg")
    p = sub.add_parser("still")
    p.add_argument("frames", nargs="+", type=int)
    p.add_argument("--samples", type=int, default=8)
    p.add_argument("--width", type=int, default=480)
    p.add_argument("--cols", type=int, default=3)
    args = ap.parse_args()
    if args.cmd == "cues":
        return cmd_cues(film)
    import tempfile
    out = args.out or os.environ.get("FILM_OUT") or os.path.join(tempfile.gettempdir(), film.name)
    os.makedirs(out, exist_ok=True)
    {"animatic": cmd_animatic, "render": cmd_render, "encode": cmd_encode, "status": cmd_status, "sheet": cmd_sheet,
     "still": cmd_still}[args.cmd](film, out, args)


# ==========================================================================
# Visitors: the arrival film's toys, walking
# ==========================================================================

POOL = (["swarm_selfie_tourist"] * 6 + ["wheelie_case_dragger"] * 3 + ["tour_group"] * 2 + ["walker_stag_party"] * 2
        + ["backpacker"] * 2 + ["influencer", "map_reader"] + ca.EXTRAS)


class Walker:
    """A cast toy with a pose for every second frame: rows[i] = (x, y, yaw, moving, lean) at frame 2 i."""

    def __init__(self, ob, rnd, bounce=1.0):
        self.ob, self.scale = ob, ob.scale[0]
        f, amp, wad = ca.gait(ob.name.split(".")[0], rnd)
        self.freq, self.amp, self.wad, self.phase = f, amp * bounce, wad * bounce, rnd.random()
        self.pitch = 6.0 * bounce
        self.rows = []

    def pose(self, f):
        i = min(f // 2, len(self.rows) - 1)
        x, y, yaw, moving, lean = self.rows[i]
        loc, rot, sc_ = ca.toy_pose(x, y, yaw, (f // 2) * 2 / FPS, self.scale, self.freq, self.amp, self.phase, moving,
                                    lean, self.wad, self.pitch)
        self.ob.location, self.ob.rotation_euler, self.ob.scale = loc, rot, sc_


# ==========================================================================
# Film 1b
# ==========================================================================

SHOTS = {1: (0, 96), 2: (96, 168), 3: (168, 240)}
TOTAL = 240
STEP = {1: 2, 2: 2, 3: 2}
SAMPLES = {1: 24, 2: 28, 3: 28}
POSTER = 228

# the little island the stream parts around: Henk, his cart, Greet (metres; +x east, +y north)
CART = Vector((4.9, -152.2))
CART_F = Vector((0.88, -0.47)).normalized()     # the way the cart's counter faces
HENK_AT = Vector((2.55, -151.6))
GREET_AT = Vector((9.1, -154.1))
ISLAND_X = 6.4
PREACHER_AT = Vector((8.35, -145.6))
SELFIE_AT = Vector((6.25, -154.3))
ORGAN_AT = Vector((-13.0, -134.0))
CAM1 = ((7.3, -162.4, 1.9), (6.75, -152.0, 2.0), 35.0)
CAM2_DIST, CAM2_H, CAM2_LENS = 3.3, 1.5, 28.0
POINT_ARM = 1.2                                  # her pointing arm, a little larger than life
GREET_YAW1 = math.radians(-14)                   # shot 1: square to the first camera, a little towards the cart
T_HIT = 2.1                                      # the wheelie case clips the bag
T_POINT = 7.0

# her lines (seconds; syllable lengths, negative = a pause)
PREACHER_LINES = [(0.45, [0.22, 0.2, 0.3, 0.26, -0.3, 0.2, 0.16, 0.22, 0.18, 0.26, 0.22, 0.3])]
GREET_LINES = [(5.75, [0.2, 0.26, -0.22, 0.24, 0.3]),                      # "Every. Morning."
               (7.2, [0.3, -0.36, 0.15, 0.15, 0.17, 0.2, 0.18, 0.28, -0.26, 0.24, 0.32])]   # "You. Do not just ..."
GIRL_ASK = 9.15


def monday_square():
    """The arrival film's last picture, without its camera move: station, square, water, trams, noon sun."""
    scene, cam = ca.reset_scene()
    col = ca.new_collection("station")
    ca.build_station(col)
    ca.build_plaza(ca.new_collection("plaza"))
    ca.exterior_light(scene)
    scene.view_settings.exposure = ca.EXT_EXPOSURE
    tram = ca.build_tram(col)
    tram.location = (86.0, ca.TRAM_Y[0], 0.0)      # where the arrival film leaves it
    ca.instance(tram, col, (-88.0, ca.TRAM_Y[1], 0.0), 180.0)
    bpy.data.objects.remove(cam)
    return scene, col, ca.new_collection("cast")


def lane_x(xb, y, wob):
    """Where a visitor who crosses the bridge at x = xb walks when he is at y: down the square, over the bridge,
    then round the cart on the side he came from."""
    side = 1.0 if xb >= ISLAND_X else -1.0
    off = abs(xb - ISLAND_X)
    x_pass = ISLAND_X + side * (5.3 + 0.62 * off)
    if side > 0:
        x_pass = max(x_pass, GREET_AT.x + 2.9)
    g = smooth((-129.0 - y) / 17.0)
    x = xb * (1 - g) + x_pass * g
    x += side * 0.10 * max(0.0, -155.0 - y)                 # they fan out again past the cart
    north = smooth((y + 70.0) / 55.0)                       # on the square they come from the arches
    x = x * (1 - 0.45 * north)
    return x + 0.5 * math.sin(0.13 * y + wob)


def make_stream(people, rnd, n, obstacles, slow, frames):
    walkers, spots = [], []
    tries = 0
    while len(walkers) < n and tries < n * 40:
        tries += 1
        y0 = rnd.uniform(-176.0, 34.0) if rnd.random() < 0.3 else rnd.uniform(-176.0, -84.0)
        xb = rnd.uniform(-19.0, 21.0)
        wob = rnd.uniform(0, 6.28)
        x0 = lane_x(xb, y0, wob)
        if any((x0 - q[0]) ** 2 + (y0 - q[1]) ** 2 < 1.9 ** 2 for q in spots):
            continue
        if any((x0 - ox) ** 2 + (y0 - oy) ** 2 < (r + 0.8) ** 2 for ox, oy, r in obstacles):
            continue
        spots.append((x0, y0))
        ob = ca.cast(rnd.choice(POOL), people, ca.HORDE_SCALE * rnd.uniform(0.96, 1.1))
        w = Walker(ob, rnd)
        v = 3.5 * rnd.uniform(0.88, 1.06)
        y, px = y0, x0
        for _ in frames:
            x = lane_x(xb, y, wob)
            for ox, oy, r in obstacles:        # step round what stands in the way
                k = smooth(1.0 - abs(y - oy) / (r + 3.0))
                need = r * k
                if abs(x - ox) < need:
                    x = ox + (need if x >= ox else -need)
            k = 1.0
            for sx, sy, sr, sk in slow:
                d = math.hypot(x - sx, y - sy)
                k = min(k, sk + (1 - sk) * smooth((d - sr * 0.4) / (sr * 0.6)))
            dx = x - px
            px = x
            yy = min(y, 13.0)
            w.rows.append((x, yy, ca.heading(dx * 2.2, -1.0), (0.35 + 0.65 * k) if y < 13.0 else 0.0, -dx * 0.25))
            y -= v * k * 2 / FPS
        walkers.append(w)
    return walkers


def build():
    scene, col, people = monday_square()
    rnd = random.Random(14)
    S = SimpleNamespace(scene=scene)
    frames2 = list(range(0, TOTAL, 2))

    # ---- the island: cart, Henk, Greet ----
    cart = ca.cast("rapid_herring_cart", people, ca.CART_SCALE)
    cart_yaw = ca.heading(CART_F.x, CART_F.y)
    cart.location, cart.rotation_euler = (CART.x, CART.y, 0.0), (0, 0, cart_yaw)

    cam1 = camera(scene, "cam1", CAM1[0], CAM1[1], CAM1[2], focus=(GREET_AT.x, GREET_AT.y, 1.5), fstop=2.4)
    cam1_pos = Vector(CAM1[0])

    henk = sc.henk(None, "wave")
    henk_yaw = ca.heading(cam1_pos.x - HENK_AT.x - 2.0, cam1_pos.y - HENK_AT.y)
    show(henk.root, HENK_AT, henk_yaw, sb.TOY)

    g_fold = sc.greet(None, "shopping", "arms_folded")
    g_point = sc.greet(None, "shopping", "point")
    yaw1 = ca.heading(cam1_pos.x - GREET_AT.x, cam1_pos.y - GREET_AT.y) + GREET_YAW1
    yaw2 = yaw1 + math.radians(10)                 # shots 2 and 3: she squares up to the second camera
    face2 = Vector((math.sin(yaw2), -math.cos(yaw2)))
    left = Vector((-face2.y, face2.x))           # Greet's left, seen from above
    cam2_pos = Vector((GREET_AT.x + face2.x * CAM2_DIST, GREET_AT.y + face2.y * CAM2_DIST, CAM2_H))
    cam2 = camera(scene, "cam2", cam2_pos, (GREET_AT.x + 0.3, GREET_AT.y, 1.06), CAM2_LENS,
                  focus=(GREET_AT.x, GREET_AT.y - 0.85, 1.4), fstop=1.6)   # between her face and her hand
    S.cams = {1: cam1, 2: cam2, 3: cam2}
    for g in (g_fold, g_point):
        show(g.root, None, yaw1, sb.HERO)

    oranges = []
    for k in range(3):
        o = sc.orange()
        o.scale = (sb.HERO * 1.6,) * 3
        o.location = (0, 0, FAR)
        oranges.append(o)

    # ---- the Preacher, two who listen, the organ, a gull ----
    pr = sc.preacher(None, "preach")
    pr_yaw = ca.heading(-0.12, -1.0)
    show(pr.root, PREACHER_AT, pr_yaw, sb.TOY)
    listeners = []
    for slug, dx, dy in (("tour_group", -3.3, -1.2), ("map_reader", -3.9, 1.7)):
        ob = ca.cast(slug, people, ca.HORDE_SCALE)
        x, y = PREACHER_AT.x + dx, PREACHER_AT.y + dy
        ob.location, ob.rotation_euler = (x, y, 0.0), (0, 0, ca.heading(PREACHER_AT.x - x, PREACHER_AT.y - y))
        listeners.append((ob, rnd.random()))
    organ = ca.cast("street_organ", people, 1.7)
    organ.location, organ.rotation_euler = (ORGAN_AT.x, ORGAN_AT.y, 0.0), (0, 0, ca.heading(0.5, -0.86))
    gull, gparts = ca.cast_parts("flyer_seagull", people)
    gull.rotation_mode = "XYZ"
    gull.scale = (2.2,) * 3
    gbase = {k: gparts[k].rotation_euler.copy() for k in ("wing_l", "wing_r") if k in gparts}

    # ---- the visitors ----
    obstacles = [(ISLAND_X, -153.0, 4.6), (PREACHER_AT.x, PREACHER_AT.y - 1.0, 4.0),
                 (SELFIE_AT.x, SELFIE_AT.y, 1.5), (ORGAN_AT.x, ORGAN_AT.y, 2.6)]
    slow = [(PREACHER_AT.x, PREACHER_AT.y, 9.0, 0.35)]
    walkers = make_stream(people, rnd, 250, obstacles, slow, frames2)

    # the one with the wheelie case who clips her bag: straight down her left side
    drag = Walker(ca.cast("wheelie_case_dragger", people, ca.HORDE_SCALE * 1.08), rnd)
    drag.freq, drag.phase = 3.0, 0.2
    for f in frames2:
        t = f / FPS
        y = GREET_AT.y - 0.9 + 3.7 * (T_HIT - t)
        x = GREET_AT.x + 1.75 + 0.5 * smooth((GREET_AT.y - y) / 8.0)
        drag.rows.append((x, y, ca.heading(0.12, -1.0), 1.0, 0.0))
    walkers.append(drag)
    # nobody else walks through that corridor or through Greet's close shot
    keep = []
    for w in walkers[:-1]:
        bad = False
        for i, (x, y, *_r) in enumerate(w.rows):
            dx, dy = x - drag.rows[i][0], y - drag.rows[i][1]
            if dx * dx + dy * dy < 2.0 ** 2:
                bad = True
            if abs(y - GREET_AT.y) < 9.0 and GREET_AT.x - 1.0 < x < GREET_AT.x + 2.7:
                bad = True
        for i, (x, y, *_r) in enumerate(w.rows):   # ... or behind the Girl when she raises her finger
            if 2 * i / FPS < T_POINT:
                continue
            d = Vector((x - cam2_pos.x, y - cam2_pos.y))
            ang = math.degrees(math.atan2(d.dot(left), d.dot(-face2)))    # to the right of the lens axis
            if d.length < 34.0 and -4.0 < ang < 42.0:
                bad = True
        if bad:
            w.ob.location = (0, 0, FAR)
        else:
            keep.append(w)
    walkers = keep + [drag]

    # the one who stops in front of the cart for a selfie
    selfie = Walker(ca.cast("swarm_selfie_tourist", people, ca.HORDE_SCALE * 1.1), rnd)
    selfie.amp *= 1.2
    p_in = ca.Path([(-6.0, -142.0), (-1.5, -148.5), (1.6, -153.2), (4.3, -155.0), tuple(SELFIE_AT)])
    p_out = ca.Path([tuple(SELFIE_AT), (4.2, -155.4), (0.8, -154.6), (-3.5, -156.0), (-9.0, -161.0)])
    t_in, t_go = 0.8, 2.6
    for f in frames2:
        t = f / FPS
        if t < t_in:
            s = p_in.length - 3.6 * (t_in - t)
            (x, y), d = p_in.at(max(s, 0.0))
            y += min(s, 0.0) * -1.0
            selfie.rows.append((x, y, ca.heading(d.x, d.y), 1.0, 0.0))
        elif t < t_go:
            yaw = ca.heading(cam1_pos.x - SELFIE_AT.x, cam1_pos.y - SELFIE_AT.y)
            selfie.rows.append((SELFIE_AT.x, SELFIE_AT.y, yaw, 0.0, 0.0))
        else:
            (x, y), d = p_out.at(3.6 * (t - t_go))
            selfie.rows.append((x, y, ca.heading(d.x, d.y), 1.0, 0.0))

    # the Girl with the red suitcase: comes up behind Greet in the last shot
    girl_walk = sc.girl(None, "walk")
    girl_ask = sc.girl(None, "ask")
    girl_at = GREET_AT - face2 * 2.0 + left * 1.95
    girl_from = girl_at - face2 * 9.0 + left * 3.2
    girl_scale = sb.TOY * 0.86
    for g in (girl_walk, girl_ask):
        show(g.root, None, 0.0, girl_scale)
    girl_yaw = ca.heading(GREET_AT.x - girl_at.x + face2.x * 2.0, GREET_AT.y - girl_at.y + face2.y * 2.0)

    # a clearer pointing hand for the close shot: a longer finger, the thumb up, the other fingers curled
    sc.Part.scale = sc.PART_SCALE
    sh, hd = Vector((-0.26, 0.0, 1.12)), Vector((-0.307, -0.790, 1.195))      # story_cast: her shoulder and fist
    ph = sc.Part("point_hand", origin=tuple(sh))
    ph.ball("skin", hd, r=0.113, sub=3)                                                  # the fist, rounder
    tip = hd + Vector((-0.012, -0.41, 0.05))
    ph.rod("skin", hd + Vector((-0.012, -0.05, 0.04)), tip, 0.05, 0.04, segs=8)          # the finger
    ph.ball("skin", tip, r=0.04, sub=2)
    ph.box("sunburn", tip + Vector((0, 0.03, 0.036)), (0.046, 0.07, 0.012))               # its nail
    for k in range(3):                                                                   # the others, curled
        ph.ball("skin_shade", hd + Vector((-0.012, -0.092 + 0.012 * k, -0.012 - 0.047 * k)), r=0.043, sub=2)
    ph.rod("skin", hd + Vector((0.085, 0.03, 0.0)), hd + Vector((0.045, -0.105, -0.03)), 0.045, 0.038, segs=8)   # thumb
    ph.build(g_point.arm_r, sh)
    hand_local = tip - sh   # shoulder -> fingertip
    # she points a little below the lens, so that we look down the finger and still see her face
    aim_at = cam2_pos + Vector((left.x, left.y, 0.0)) * -0.05 + Vector((0.0, 0.0, -0.36))

    def update(f):
        n = 1 if f < SHOTS[2][0] else (2 if f < SHOTS[3][0] else 3)
        f2 = (f // 2) * 2
        t = f2 / FPS

        for w in walkers:
            w.pose(f2)
        selfie.pose(f2)
        if t_in <= t < t_go:   # two big hops for the picture, a lean back between them
            x = (t - t_in) / (t_go - t_in)
            hop = abs(math.sin(math.pi * 3.0 * x)) if 0.25 < x < 0.92 else 0.0
            selfie.ob.location.z = 0.55 * hop
            selfie.ob.rotation_euler = (math.radians(-7), math.radians(6 * math.sin(9 * t)), selfie.rows[f2 // 2][2])

        # the cart's fish nods on its spring; Henk waves and bobs
        cart.rotation_euler = (0, math.radians(1.2) * math.sin(t * 5.0), cart_yaw)
        cart.scale = (ca.CART_SCALE, ca.CART_SCALE, ca.CART_SCALE * (1 + 0.012 * math.sin(t * 9.0)))
        b = abs(math.sin(math.pi * 2.2 * t))
        henk.root.location.z = 0.10 * b
        henk.arm_r.rotation_euler = (0.0, math.radians(20 * math.sin(2 * math.pi * 2.2 * t)), 0.0)
        look = track(t, [(0.0, 10), (0.9, 10), (1.2, -24), (3.2, -24), (3.6, 12), (10.0, 12)])
        henk.head.rotation_euler = (math.radians(-4), 0.0, math.radians(look + 5 * math.sin(3.1 * t)))
        henk.body.rotation_euler = (0.0, 0.0, math.radians(0.3 * look))

        # the Preacher
        talk = talking(t, PREACHER_LINES)
        sc.set_mouth(pr, "open" if talk else "smile")
        sway = math.sin(2 * math.pi * 0.9 * t)
        pr.body.rotation_euler = (math.radians(-3 + 2 * abs(sway)), 0.0, math.radians(14 * sway))
        pr.head.rotation_euler = (math.radians(-6 if talk else 0), 0.0, math.radians(6 * sway))
        pr.arm_l.rotation_euler = (math.radians(-10 * max(0.0, math.sin(2 * math.pi * 0.9 * t + 1.0))), 0.0, 0.0)
        pr.arm_r.rotation_euler = (math.radians(-5 if talk else 3), 0.0, 0.0)
        for ob, ph in listeners:
            ob.location.z = 0.05 * abs(math.sin(math.pi * (1.1 * t + ph)))
        organ.scale = (1.7, 1.7, 1.7 * (1 + 0.03 * abs(math.sin(math.pi * 2.0 * t))))

        # the gull crosses the top of the first shot (on ones: it is far off and smooth)
        tg = f / FPS
        u = (tg - 0.3) / 3.4
        p = Vector((46.0, -118.0, 15.0)).lerp(Vector((-28.0, -132.0, 12.0)), u)
        flap = math.sin(2 * math.pi * 3.1 * tg)
        gull.location = (p.x, p.y, p.z + 0.5 * math.sin(2 * math.pi * 0.7 * tg) + 0.12 * flap) if n == 1 else (0, 0, FAR)
        gull.rotation_euler = (math.radians(-6), math.radians(-10), ca.heading(-74.0, -14.0))
        for k, sgn in (("wing_l", 1), ("wing_r", -1)):
            if k in gbase:
                gparts[k].rotation_euler.y = gbase[k].y + sgn * math.radians(34) * flap

        # ---- Greet ----
        hit = t - T_HIT
        pointing = t >= T_POINT
        g, other = (g_point, g_fold) if pointing else (g_fold, g_point)
        show(other.root, None)
        if n == 1:
            yaw = yaw1
            turn = track(t, [(0.0, 0), (0.5, 0), (0.8, -28), (1.7, -28), (2.0, -8), (T_HIT + 0.08, 0), (T_HIT + 0.3, 52),
                             (2.9, 52), (3.3, 30), (4.0, 24)])
            nod = track(t, [(0.0, 0), (T_HIT + 0.3, 2), (2.9, 4), (3.3, 22), (4.0, 22)])
            brow = track(t, [(0.0, -16), (T_HIT, -16), (T_HIT + 0.2, -27), (4.0, -24)])
            mouth = "open" if 0.12 <= hit < 0.6 else "frown"
            lean = 7.0 * ring(t, T_HIT + 0.05, 2.6, 3.5)
            body_turn = 0.0
        else:
            yaw = yaw2
            # the orange rolls off to her left; she follows it, then turns to us
            turn = track(t, [(4.0, 30), (4.9, 46), (5.15, 46), (5.55, 0), (10.0, 0)])
            nod = track(t, [(4.0, 20), (4.9, 13), (5.15, 13), (5.55, 0), (T_POINT, 0), (T_POINT + 0.15, -3), (10.0, -3)])
            brow = track(t, [(4.0, -15), (5.15, -15), (5.6, -25), (T_POINT, -25), (T_POINT + 0.15, -29), (10.0, -29)])
            mouth = "open" if talking(t, GREET_LINES) else ("flat" if t >= 5.5 else "frown")
            body_turn = track(t, [(4.0, 11), (5.15, 11), (5.7, 0), (10.0, 0)])
            lean = track(t, [(4.0, 0), (T_POINT - 0.12, 0), (T_POINT, -4), (T_POINT + 0.16, 7), (T_POINT + 0.5, 5), (10.0, 5)])
            if talking(t, GREET_LINES):
                nod += 2.5
        show(g.root, GREET_AT, yaw + math.radians(body_turn), sb.HERO)
        if n == 1:
            g.root.rotation_euler = (0.0, math.radians(-lean), yaw)
        g.body.rotation_euler = (math.radians(lean if n > 1 else 0.0), 0.0, 0.0)
        g.head.rotation_euler = (math.radians(nod), 0.0, math.radians(turn))
        sc.set_brows(g, brow)
        sc.set_mouth(g, mouth)
        swing = 34.0 * ring(t, T_HIT + 0.04, 2.3, 2.6)
        if g.get("bag"):
            g.bag.rotation_euler = (math.radians(-0.5 * swing), math.radians(swing), 0.0)
        if pointing:
            # the arm comes up from her side and stops on the lens
            g.arm_r.rotation_euler = (0.0, 0.0, 0.0)
            e = aim_part(g.arm_r, aim_at, hand_local)
            up = snap(t, T_POINT, 0.2)
            g.arm_r.rotation_euler = (e.x + math.radians(78) * (1 - up), e.y, e.z * min(up, 1.0))
            g.arm_l.rotation_euler = (0.0, 0.0, 0.0)
            g.arm_r.scale = (POINT_ARM,) * 3
        else:
            g.arm_r.rotation_euler = (0.0, 0.0, 0.0)

        # ---- the oranges ----
        bag_at = Vector((GREET_AT.x, GREET_AT.y, 0.0)) + Vector((math.cos(yaw1) * 0.62 + math.sin(yaw1) * 0.35,
                                                                 math.sin(yaw1) * 0.62 - math.cos(yaw1) * 0.35, 1.25))
        r = 0.075 * sc.PART_SCALE * sb.HERO * 1.6
        runs = [  # direction (x, y), first speed, slowing per second, delay
            (Vector((-0.62, -0.78)), 2.5, 0.60, 0.00),
            (Vector((0.93, -0.36)), 1.7, 0.80, 0.06),
            (Vector((0.80, 0.60)), 2.3, 0.34, 0.10),
        ]
        for k, (o, (d, v0, drag_k, late)) in enumerate(zip(oranges, runs)):
            x = (f / FPS) - (T_HIT + 0.12 + late)        # oranges roll on ones: they are small and smooth
            if x < 0:
                o.location = (0, 0, FAR)
                continue
            d = d.normalized()
            if k == 2 and x > 2.3:   # a passing foot sends the last one on its way
                x2 = x - 2.3
                dist = v0 * (1 - math.exp(-drag_k * 2.3)) / drag_k + 2.4 * (1 - math.exp(-0.5 * x2)) / 0.5
            else:
                dist = v0 * (1 - math.exp(-drag_k * x)) / drag_k
            fall = max(0.0, 1.0 - x / 0.34)
            z = bag_at.z * fall * fall + 0.22 * abs(math.sin(math.pi * x / 0.34)) * math.exp(-3.0 * x) if x < 1.2 else 0.0
            o.location = (bag_at.x + d.x * (0.25 + dist), bag_at.y + d.y * (0.25 + dist), z)
            o.rotation_euler = (dist / r * -d.y * 0.6, dist / r * d.x * 0.6, 0.4 * k)

        # ---- the Girl ----
        if n < 3:
            show(girl_walk.root, None)
            show(girl_ask.root, None)
        else:
            u = ramp(t, T_POINT + 0.3, GIRL_ASK - 0.25)
            at = girl_from.lerp(girl_at, u)
            arrived = t >= GIRL_ASK - 0.25
            asking = t >= GIRL_ASK
            gg, hidden = (girl_ask, girl_walk) if asking else (girl_walk, girl_ask)
            show(hidden.root, None)
            hop = 0.0 if arrived else 0.16 * abs(math.sin(math.pi * 3.0 * t))
            show(gg.root, at, girl_yaw, girl_scale, z=hop)
            if asking:
                x = t - GIRL_ASK
                gg.arm_l.rotation_euler = (math.radians(26 * (1 - snap(t, GIRL_ASK, 0.16))), 0.0, 0.0)
                gg.head.rotation_euler = (math.radians(-10), 0.0, math.radians(-6))
                gg.root.location.z = 0.10 * max(0.0, math.sin(math.pi * x / 0.3)) if x < 0.3 else 0.0
                sc.set_mouth(gg, "open" if x > 0.2 else "smile")
            else:
                gg.root.rotation_euler = (math.radians(4), math.radians(4 * math.sin(math.pi * 3.0 * t)), girl_yaw)

    S.update = update
    return S


def cues():
    c = [
        {"t": 0.0, "cue": "amb_square", "dur": 10.0, "fade_in": 0.05, "gain": 0.9},
        {"t": 0.0, "cue": "crowd", "dur": 10.0, "gain": 1.0, "fade_in": 0.05},
        {"t": 0.0, "cue": "organ", "dur": 10.0, "level": 5, "pan": -0.5, "gain": 0.8},
        {"t": 0.3, "cue": "wheelie_cases", "dur": 3.6, "count": 3},
        {"t": 0.45, "cue": "babble", "who": "preacher", "dur": 2.9, "mood": "shout", "pan": 0.4, "far": 0.3},
        {"t": 1.1, "cue": "gull", "pan": [0.7, -0.5]},
        {"t": round(T_HIT + 0.1, 2), "cue": "oranges_roll", "pan": 0.2},
        {"t": round(T_HIT + 0.15, 2), "cue": "babble", "who": "greet", "dur": 0.45, "mood": "shout", "pan": 0.2},
        {"t": 4.3, "cue": "wheelie_cases", "dur": 2.4, "gain": 0.6},
        {"t": 5.75, "cue": "babble", "who": "greet", "dur": 1.2, "mood": "grumpy"},
        {"t": 7.2, "cue": "babble", "who": "greet", "dur": 2.6, "mood": "grumpy"},
        {"t": 8.2, "cue": "wheelie_cases", "dur": 1.0, "count": 1, "gain": 0.7, "pan": 0.4},
        {"t": round(GIRL_ASK + 0.2, 2), "cue": "babble", "who": "girl", "dur": 0.5, "mood": "cheerful", "pan": 0.35},
    ]
    return {"note": "Film 1b, Monday: Every morning. Shots 0-4 s at the cart, 4-7 s close on Greet, 7-10 s she "
                    "points at the camera. Captions: Preacher 0.45 s, Greet 5.75 s and 7.2 s.",
            "duration": 10.0, "shots": [0.0, 4.0, 7.0], "cues": c}


FILM = Film("film_1b_monday", SHOTS, build, STEP, SAMPLES, POSTER, cues, "film_1b.json", doc=__doc__)

if __name__ == "__main__":
    main(FILM)
