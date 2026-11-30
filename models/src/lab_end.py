"""P.13, Ruth's lab at the end (the owner: "going back to ruths lab we pull out and we see ruths dead body, and symbols and
writing from the pages we generated scratched across all the surfaces of the room and they pulse red glow with the
pulsing beat ping thumping of the stong"; "isnt this room supposed to have red lines from the book writing and occult
imgs and ruth dead and stuff at the end").

The finished lab beauty scene (build_lab.py MODE=room2 BEAUTY=1, lab_beauty.py), rendered through exactly a's camera and
a's lights, with two changes:
  Ruth (ruth_rig.glb) dead on her back on the floor beside the worktable, posed by her rig, sprawled
  every surface of the room gouged with the pages' writing and signs: the Aklo glyphs (cipher_glyphs.webp), Aklo lines,
    the cipher's English (cipher.js, in its Cormorant hand), the tomes' seals and scripts (tome_*.webp), the three-lobed
    eye and the stone's many-faced drawing (and Blake's doodle of it). One tileable scratch atlas, projected in world
    space on every surface (triplanar, two layers at different scales and turns), cut into each material: the wood or
    plaster pale in the groove, rougher, the groove in the normal. Nothing is painted over the render.
And the glow mask: the same camera, black everywhere except the grooves (Ruth, the glass and the box block it), so the
page's red pulse lines up with the paint pixel for pixel.

Run (from observer/):
  python models/src/lab_end.py atlas        -> models/preview/room2/end/scratch_atlas.png (4096, tiles 4 m)
  MODE=room2 BEAUTY=1 blender -b -P models/src/lab_end.py
        [SAMPLES=512 RES=100 GLOWSPP=32]      -> models/preview/room2/end/end_render.png, end_glow.exr/npy, end_camera.json
  python models/src/lab_end.py post         -> models/web/room2/end_paint.webp, end_glow.webp, and the check sheet
"""
import json
import math
import os
import random
import sys
from pathlib import Path

try:
    import bpy                                                           # in Blender: the render
except ImportError:
    bpy = None

HERE = Path(__file__).resolve().parent
MROOT = HERE.parent                                                      # models/
OBS = MROOT.parent                                                       # observer/
END = MROOT / "preview" / "room2" / "end"
END.mkdir(parents=True, exist_ok=True)
ATLAS = END / "scratch_atlas.png"
TILE_M = 6.0                                                             # the atlas spans 6 m of surface
SIZE = 1.5                                                               # every sign half as big again as first drawn (read from 20 m)
ATLAS_PX = 4096


# ====================================================================== the scratch atlas (plain python)
def make_atlas():
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    rng = random.Random(13)
    S = ATLAS_PX
    PXM = S / TILE_M                                                     # px per metre
    canvas = np.zeros((S, S), np.float32)

    def put(patch, x, y):
        """Lay a patch (float 0..1) on the canvas at (x, y), wrapping round so the atlas tiles."""
        h, w = patch.shape
        rows = (np.arange(h) + int(y)) % S
        cols = (np.arange(w) + int(x)) % S
        canvas[np.ix_(rows, cols)] = np.maximum(canvas[np.ix_(rows, cols)], patch)

    def to_patch(im, size_px, rot):
        """A greyscale PIL image (white strokes) scaled to size_px on its long side and turned rot degrees."""
        w, h = im.size
        k = size_px / max(w, h)
        im = im.resize((max(2, int(w * k)), max(2, int(h * k))), Image.LANCZOS)
        im = im.rotate(rot, resample=Image.BICUBIC, expand=True)
        return np.asarray(im).astype(np.float32) / 255

    # ---- ink out of the pages: darker than the local paper
    def ink(path, box, lo=.07, hi=.3):
        im = Image.open(path).convert("L").crop(box)
        a = np.asarray(im).astype(np.float32) / 255
        bg = np.asarray(im.filter(ImageFilter.GaussianBlur(14))).astype(np.float32) / 255
        bg = np.maximum(bg, np.asarray(im.filter(ImageFilter.MaxFilter(9))).astype(np.float32) / 255 * .97)
        m = np.clip((bg - a - lo) / (hi - lo), 0, 1)
        # the paper's own grain out: soften, then keep only what is surely a stroke
        m = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(.9))).astype(np.float32) / 255
        m = np.clip((m - .42) / .3, 0, 1)
        # no crop's edge in the wood: fade the last tenth of each side
        h_, w_ = m.shape
        fy = np.clip(np.minimum(np.arange(h_), h_ - 1 - np.arange(h_)) / (h_ * .1), 0, 1)
        fx = np.clip(np.minimum(np.arange(w_), w_ - 1 - np.arange(w_)) / (w_ * .1), 0, 1)
        m = m * np.minimum(fy[:, None], fx[None, :])
        return Image.fromarray((m * 255).astype(np.uint8))

    W = OBS / "models" / "web" / "churchin"
    goules, unaus = W / "tome_goules.webp", W / "tome_unaussprechlichen.webp"
    seals = [ink(goules, (995, 540, 1365, 905)), ink(unaus, (28, 688, 282, 952)), ink(unaus, (52, 18, 168, 112)),
             ink(goules, (45, 38, 165, 178)), ink(goules, (700, 38, 796, 168)), ink(unaus, (993, 638, 1072, 962)),
             ink(unaus, (1452, 18, 1562, 112)), ink(goules, (1472, 468, 1552, 562))]
    scripts = [ink(goules, (1300, 555, 1565, 965), .1, .3), ink(unaus, (850, 540, 1200, 640), .1, .3),
               ink(unaus, (290, 700, 770, 770), .1, .3), ink(goules, (830, 555, 990, 900), .1, .3)]
    doodle = OBS / "models" / "web" / "study2" / "doodle_stone.png"
    stone_doodle = None
    if doodle.exists():
        dm = Image.open(doodle).convert("RGBA")
        a = np.asarray(dm).astype(np.float32) / 255
        lum = a[..., :3] @ np.array([.3, .59, .11], np.float32)
        m = np.clip((.72 - lum) / .45, 0, 1) * a[..., 3]
        stone_doodle = Image.fromarray((m * 255).astype(np.uint8))
        w_, h_ = stone_doodle.size
        stone_doodle = stone_doodle.crop((int(w_ * .3), int(h_ * .1), int(w_ * .72), int(h_ * .55)))   # the stone itself

    # ---- the 64 Aklo glyphs from the cipher's sprite sheet
    gs = Image.open(W / "cipher_glyphs.webp").split()[3]
    gw = gs.size[0] // 8
    glyphs = [gs.crop((c * gw, r * gw, (c + 1) * gw, (r + 1) * gw)) for r in range(8) for c in range(8)]
    glyphs = [g.crop(g.getbbox()) for g in glyphs if g.getbbox()]

    def thin(im, k=3):
        """Gouged, not inked: the sprite's fat strokes cut down to a groove."""
        return im.filter(ImageFilter.MinFilter(k))

    # ---- the cipher's English, in its hand
    LEFT = ["Of the Shining Trapezohedron", "Who looks long into the stone is shown", "the gulfs beyond the stars, and other worlds;",
            "and in his looking he wakes the Haunter", "of the Dark, the messenger of the stone,", "which comes to him who gazes. It will not",
            "bear the light: a single lamp keeps it off.", "But when the light fails, it comes,", "and what it takes is not returned."]
    RIGHT = ["and of its Coming hither", "It was shaped on dark Yuggoth, before ever", "the Old Ones came to earth, and they bore it",
             "hither. The crinoid things kept it, and the", "serpent-men of Valusia, and they of Lemuria.", "In Egypt Nephren-Ka built it a temple",
             "without windows, and his name was struck", "from every stone. It slept in the ruins", "until it was dug up and came at last",
             "to Providence, to the Starry Wisdom.", "the three-lobed burning eye", "IT COMES WHEN THE LIGHT FAILS", "it sees", "NOT RETURNED"]
    hand = str(OBS / "fonts" / "cormorant-italic-400.woff2")
    scrawl = "C:/Windows/Fonts/Inkfree.ttf"

    def words(text, px, font):
        f = ImageFont.truetype(font, int(px))
        l_, t_, r_, b_ = f.getbbox(text)
        im = Image.new("L", (r_ - l_ + 20, b_ - t_ + 20), 0)
        ImageDraw.Draw(im).text((10 - l_, 10 - t_), text, font=f, fill=255, stroke_width=max(1, int(px / 60)), stroke_fill=255)
        return im

    def aklo_line(n, px):
        """A line of Aklo: n glyphs at px high, a little uneven, as written by a hand in a hurry."""
        im = Image.new("L", (int(n * px * .95) + 40, int(px * 1.6)), 0)
        x = 10
        for _ in range(n):
            g = rng.choice(glyphs)
            k = px * rng.uniform(.8, 1.1) / g.size[1]
            gg = thin(g.resize((max(2, int(g.size[0] * k)), max(2, int(g.size[1] * k))), Image.LANCZOS), 3 if px > 90 else 1)
            gg = gg.rotate(rng.uniform(-8, 8), resample=Image.BICUBIC, expand=True)
            im.paste(255, (int(x), int(px * .25 + rng.uniform(-.08, .08) * px)), gg)
            x += gg.size[0] * rng.uniform(.85, 1.05)
            if x > im.size[0] - px:
                break
        return im

    def eye(px):
        """The three-lobed eye: three lids round one pupil, each with its own iris, the lashes scratched out."""
        n = 1024
        im = Image.new("L", (n, n), 0)
        d = ImageDraw.Draw(im)
        c = n / 2
        lw = 14
        for k in range(3):
            a = math.radians(90 + k * 120)
            ox, oy = c + math.cos(a) * 205, c - math.sin(a) * 205
            # a lid: two arcs, an almond along the lobe's tangent
            t = a + math.pi / 2
            L, Hh = 190, 95
            pts_u, pts_d = [], []
            for i in range(41):
                s = -1 + i / 20
                x = s * L
                y = Hh * (1 - s * s)
                for pts, sg in ((pts_u, 1), (pts_d, -1)):
                    pts.append((ox + x * math.cos(t) - sg * y * math.sin(t), oy - x * math.sin(t) - sg * y * math.cos(t)))
            d.line(pts_u, fill=255, width=lw, joint="curve")
            d.line(pts_d, fill=255, width=lw, joint="curve")
            d.ellipse((ox - 62, oy - 62, ox + 62, oy + 62), outline=255, width=lw)
            d.ellipse((ox - 24, oy - 24, ox + 24, oy + 24), fill=255)
            for i in range(9):                                            # lashes
                s = -.8 + i * .2
                x, y = s * L, Hh * (1 - s * s)
                bx, by = ox + x * math.cos(t) - y * math.sin(t), oy - x * math.sin(t) - y * math.cos(t)
                nx, ny = -math.sin(t) * 1, -math.cos(t) * 1
                d.line((bx, by, bx + nx * 48 + rng.uniform(-10, 10), by + ny * 48), fill=255, width=8)
        d.polygon([(c + math.cos(math.radians(90 + k * 120)) * 60, c - math.sin(math.radians(90 + k * 120)) * 60) for k in range(3)], outline=255, width=lw)
        d.ellipse((c - 470, c - 470, c + 470, c + 470), outline=255, width=10)
        for i in range(24):                                               # the burning: rays out of the ring
            a = i / 24 * 2 * math.pi + rng.uniform(-.05, .05)
            r0, r1 = 480, 480 + rng.uniform(15, 40)
            d.line((c + math.cos(a) * r0, c + math.sin(a) * r0, c + math.cos(a) * r1, c + math.sin(a) * r1), fill=255, width=9)
        return im.resize((px, px), Image.LANCZOS)

    def stone(px):
        """The stone's many-faced drawing: an irregular polyhedron, its visible edges cut, and beams out of it."""
        from scipy.spatial import ConvexHull
        pts = []
        for _ in range(16):
            v = np.array([rng.gauss(0, 1) for _ in range(3)])
            v = v / np.linalg.norm(v) * rng.uniform(.8, 1.0)
            pts.append(v * np.array([1.25, 1.0, .85]))
        pts = np.array(pts)
        th = rng.uniform(0, math.pi)
        R = np.array([[math.cos(th), -math.sin(th), 0], [math.sin(th), math.cos(th), 0], [0, 0, 1]])
        ph = rng.uniform(.3, .9)
        R = np.array([[1, 0, 0], [0, math.cos(ph), -math.sin(ph)], [0, math.sin(ph), math.cos(ph)]]) @ R
        pts = pts @ R.T
        hull = ConvexHull(pts)
        n = 1024
        im = Image.new("L", (n, n), 0)
        d = ImageDraw.Draw(im)
        P = lambda p: (n / 2 + p[0] * 330, n / 2 - p[1] * 330)
        edges = set()
        for simplex, eq in zip(hull.simplices, hull.equations):
            if eq[2] > 0:
                for i in range(3):
                    edges.add(tuple(sorted((simplex[i], simplex[(i + 1) % 3]))))
        # merge coplanar triangles: drop edges shared by two faces whose normals are nearly the same
        face_of = {}
        for fi, simplex in enumerate(hull.simplices):
            for i in range(3):
                face_of.setdefault(tuple(sorted((simplex[i], simplex[(i + 1) % 3]))), []).append(fi)
        for e in list(edges):
            fs = face_of.get(e, [])
            if len(fs) == 2 and np.dot(hull.equations[fs[0]][:3], hull.equations[fs[1]][:3]) > .985:
                edges.discard(e)
        for a, b in edges:
            d.line((*P(pts[a]), *P(pts[b])), fill=255, width=12)
        for i in range(7):
            a = rng.uniform(0, 2 * math.pi)
            r0 = 360
            d.line((n / 2 + math.cos(a) * r0, n / 2 + math.sin(a) * r0, n / 2 + math.cos(a) * 500, n / 2 + math.sin(a) * 500), fill=255, width=8)
        return im.resize((px, px), Image.LANCZOS)

    cm = PXM / 100 * SIZE                                                 # px per cm (times SIZE)
    placed = {"aklo_glyph": 0, "aklo_line": 0, "english": 0, "seal": 0, "script": 0, "eye": 0, "stone": 0}
    rnd = lambda: (rng.uniform(0, S), rng.uniform(0, S))
    # big signs first, then writing over and between them
    for _ in range(5):
        e_ = eye(int(rng.uniform(45, 110) * cm)); put(to_patch(e_, max(e_.size), rng.uniform(-30, 30)), *rnd()); placed["eye"] += 1
    for _ in range(5):
        s_ = stone(int(rng.uniform(35, 80) * cm)); put(to_patch(s_, max(s_.size), rng.uniform(0, 360)), *rnd()); placed["stone"] += 1
    for _ in range(12):
        put(to_patch(rng.choice(seals), rng.uniform(30, 110) * cm, rng.uniform(0, 360)), *rnd()); placed["seal"] += 1
    for _ in range(5):
        put(to_patch(rng.choice(scripts), rng.uniform(110, 180) * cm, rng.uniform(-25, 25)) * rng.uniform(.75, 1), *rnd()); placed["script"] += 1
    for _ in range(26):
        px = rng.uniform(7, 16) * cm
        im = aklo_line(rng.randint(5, 16), px)
        put(to_patch(im, max(im.size), rng.uniform(-22, 22)), *rnd()); placed["aklo_line"] += 1
    for _ in range(18):
        t = rng.choice(LEFT + RIGHT)
        px = rng.uniform(7, 15) * cm
        im = words(t, px, scrawl if rng.random() < .3 else hand)
        put(to_patch(im, max(im.size), rng.uniform(-20, 20)), *rnd()); placed["english"] += 1
    for _ in range(90):
        g = rng.choice(glyphs)
        put(to_patch(thin(g, 5), rng.uniform(12, 45) * cm, rng.uniform(-40, 40)), *rnd()); placed["aklo_glyph"] += 1
    # a gouge, not a pen: the groove's edges a touch soft, its depth broken along its length
    im = Image.fromarray((np.clip(canvas, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2))
    a = np.asarray(im).astype(np.float32) / 255
    nz = np.asarray(Image.effect_noise((S // 8, S // 8), 64).resize((S, S), Image.BICUBIC)).astype(np.float32) / 255
    a = np.clip(a * (.78 + .44 * (nz - .5) + .22), 0, 1)
    Image.fromarray((a * 255).astype(np.uint8)).save(ATLAS)
    print("ATLAS", ATLAS, placed, "coverage>0.3:", round(float((a > .3).mean()), 3))


# ====================================================================== the post (plain python)
def post():
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    sys.path.insert(0, str(HERE))
    raw = END / "end_render.png"
    im = Image.open(raw).convert("RGB")
    # the same grade as every lab beauty state (lab_beauty_post.py): soft bloom from the brightest, the split tone
    src = (HERE / "lab_beauty_post.py").read_text(encoding="utf8")
    g = {"__name__": "lab_end_post", "__file__": str(HERE / "lab_beauty_post.py")}
    exec(compile(src.split("for k in (")[0], "lab_beauty_post.py", "exec"), g)
    paint = g["grade"](im)
    gl = np.load(END / "end_glow.npy")
    gl = np.clip(gl, 0, 1)
    glow = Image.fromarray((gl * 255 + .5).astype(np.uint8))
    out = OBS / "models" / "web" / "room2"
    paint.save(out / "end_paint.webp", quality=80, method=6)
    glow.save(out / "end_glow.webp", quality=80, method=6)
    print("WEBP", (out / "end_paint.webp").stat().st_size, (out / "end_glow.webp").stat().st_size)
    # the check sheet: a_paint | end_paint, then the glow over end_paint, then a 2x crop round Ruth
    a = Image.open(out / "a_paint.webp").convert("RGB")
    e = Image.open(out / "end_paint.webp").convert("RGB")
    gw = Image.open(out / "end_glow.webp").convert("L")
    ga = np.asarray(gw).astype(np.float32)[..., None] / 255
    over = np.asarray(e).astype(np.float32) * (1 - .85 * ga) + np.array([255, 30, 12], np.float32) * .85 * ga
    over = Image.fromarray(np.clip(over, 0, 255).astype(np.uint8))
    cam = json.loads((END / "end_camera.json").read_text())
    rx, ry = cam.get("ruth_px", [1000, 950])
    box = (int(rx - 400), int(ry - 260), int(rx + 400), int(ry + 260))
    crop_e = e.crop(box).resize((1600, 1040), Image.LANCZOS)
    crop_o = over.crop(box).resize((1600, 1040), Image.LANCZOS)
    half = lambda x: x.resize((1280, 720), Image.LANCZOS)
    sheet = Image.new("RGB", (2560 + 30, 720 * 2 + 1040 + 120), (12, 12, 12))
    sheet.paste(half(a), (0, 40)); sheet.paste(half(e), (1310, 40))
    sheet.paste(half(gw.convert("RGB")), (0, 800)); sheet.paste(half(over), (1310, 800))
    sheet.paste(crop_e.resize((1280, 832)), (0, 1560)); sheet.paste(crop_o.resize((1280, 832)), (1310, 1560))
    d = ImageDraw.Draw(sheet)
    try:
        f = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 26)
    except Exception:
        f = None
    for (x, y), t in (((0, 8), "a_paint (live)"), ((1310, 8), "end_paint"), ((0, 768), "end_glow mask"), ((1310, 768), "end_glow over end_paint (red)"),
                      ((0, 1528), "end_paint, 2x round Ruth"), ((1310, 1528), "glow over it, 2x")):
        d.text((x + 6, y), t, fill=(230, 230, 230), font=f)
    sheet = sheet.crop((0, 0, 2590, 1560 + 832 + 10))
    sheet.save(END / "end_check.png")
    print("SHEET", END / "end_check.png")


if bpy is None:
    if __name__ == "__main__":
        {"atlas": make_atlas, "post": post}[sys.argv[1]]()
    raise SystemExit(0)


# ====================================================================== in Blender: the scene, Ruth, the scratches, the renders
os.environ["MODE"] = "room2"
os.environ["BEAUTY"] = "1"
os.environ["KEYS"] = "none"                                              # build_lab builds and lights nothing per state
_bl = HERE / "build_lab.py"
try:
    exec(compile(_bl.read_text(encoding="utf8"), str(_bl), "exec"), globals())
except SystemExit:
    pass
from mathutils import Matrix, Vector                                     # noqa: E402

K = "a"                                                                  # a's camera and a's lights
W_, H_ = 2560, 1440
RES = int(os.environ.get("RES", 100))
info = {}

# ---------------------------------------------------------------------- Ruth, dead on the floor
before_ = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=str(ROOT / "ruth_rig.glb"))           # noqa: F821
ruth = [o for o in bpy.data.objects if o not in before_]
for o in list(ruth):
    if o.type == "MESH" and o.name.lower().startswith("icosphere"):
        bpy.data.objects.remove(o, do_unlink=True)
ruth = [o for o in bpy.data.objects if o not in before_]
arm = [o for o in ruth if o.type == "ARMATURE"][0]
body = [o for o in ruth if o.type == "MESH"]
for o in ruth:
    o["tag"] = "ruth"
if arm.animation_data:
    arm.animation_data.action = None
print("RUTH mats", [m.name for o in body for m in o.data.materials])
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode="POSE")
for pb in arm.pose.bones:
    pb.rotation_mode = "QUATERNION"
    pb.rotation_quaternion = (1, 0, 0, 0)
    pb.location = (0, 0, 0)
bpy.context.view_layer.update()

X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)


def turn(name, axis, deg):
    """Turn a bone about an axis in the armature's rest space (front -Y, up Z, her left +X), round its own head."""
    pb = arm.pose.bones.get(name)
    if pb is None:
        print("NO BONE", name)
        return
    bpy.context.view_layer.update()
    M = pb.matrix.copy()
    h = M.translation.copy()
    pb.matrix = Matrix.Translation(h) @ Matrix.Rotation(math.radians(deg), 4, Vector(axis)) @ Matrix.Translation(-h) @ M
    bpy.context.view_layer.update()


# sprawled on her back where she fell: the right arm flung up past her head, the left out with the elbow bent, the head
# rolled to her left and back, the legs flat and apart, the feet rolled out
POSE = [("DEF-spine.001", Y, 4), ("DEF-spine.002", Y, 5), ("DEF-spine.003", Y, 4),
        ("DEF-spine.004", Z, 22), ("DEF-spine.005", Z, 20), ("DEF-spine.005", X, -14), ("DEF-spine.006", X, -6),
        ("DEF-shoulder.R", Y, 14), ("DEF-upper_arm.R", Y, 100), ("DEF-forearm.R", Y, 28), ("DEF-hand.R", X, -25),
        ("DEF-shoulder.L", Y, -4), ("DEF-upper_arm.L", Y, -22), ("DEF-forearm.L", Y, -75), ("DEF-hand.L", X, -20),
        ("DEF-thigh.L", Y, -9), ("DEF-foot.L", Z, 28),
        ("DEF-thigh.R", Y, 14), ("DEF-shin.R", Y, -10), ("DEF-foot.R", Z, -30)]
for nm, ax, dg in POSE:
    turn(nm, ax, dg)
# the fingers half curled, as a hand lies
for pb in arm.pose.bones:
    if any(t in pb.name for t in ("f_index", "f_middle", "f_ring", "f_pinky")) and pb.name.startswith("DEF-"):
        turn(pb.name, X, 18 if pb.name.endswith(".L") or ".L." in pb.name else 18)
bpy.ops.object.mode_set(mode="OBJECT")

# on her back (rest up Z -> +Y), then her head toward the worktable's south-west corner, square to the camera's view
HEAD_DIR = Vector((.79, -.61, 0)).normalized()
phi = math.atan2(-HEAD_DIR.x, HEAD_DIR.y)
C = Vector((float(os.environ.get("RUTH_X", -1.52)), float(os.environ.get("RUTH_Y", -.92)), 0))   # her middle on the boards
arm.rotation_mode = "XYZ"
arm.matrix_world = Matrix.Translation(C - HEAD_DIR * .85) @ Matrix.Rotation(phi, 4, "Z") @ Matrix.Rotation(math.radians(-90), 4, "X")
bpy.context.view_layer.update()
# down onto the floor: the floor's top under her, and her lowest posed point on it
dg = bpy.context.evaluated_depsgraph_get()
low = min((o.evaluated_get(dg).matrix_world @ v.co).z for o in body for v in o.evaluated_get(dg).to_mesh().vertices)
for o in body:
    o.evaluated_get(dg).to_mesh_clear()
hidden_ = [o for o in body]
for o in hidden_:
    o.hide_set(True)
hit, loc, *_ = sc.ray_cast(dg, C + Vector((0, 0, 2.5)), Vector((0, 0, -1)))   # noqa: F821
for o in hidden_:
    o.hide_set(False)
floor_z = loc.z if hit else 0.0
arm.location.z += floor_z - low + .002
bpy.context.view_layer.update()
info["ruth_floor_z"] = round(floor_z, 4)
info["ruth_lowest_before"] = round(low, 4)
print("RUTH placed", [round(v, 3) for v in arm.location], "floor", round(floor_z, 4))

# ---------------------------------------------------------------------- the scratches, cut into every surface
EXCL_TAGS = {"ruth", "box", "night", "volume", "ext", "floor_out"}
MIN_SIZE = .6                                                            # small things (books, boxes, tools) are left as they were
EXCL_MAT = ("glass", "night", "bulb", "screen", "indicator", "outside", "diffuser", "pass_", "cloth", "rubber", "rug")
atlas_img = bpy.data.images.load(str(ATLAS), check_existing=True)
atlas_img.colorspace_settings.name = "Non-Color"


def scratch_group():
    """World-space triplanar scratch mask: the atlas over 6 m, turned 7 deg off the boards, shifted per plane."""
    ng = bpy.data.node_groups.get("end_scratch")
    if ng:
        return ng
    ng = bpy.data.node_groups.new("end_scratch", "ShaderNodeTree")
    ng.interface.new_socket("Mask", in_out="OUTPUT", socket_type="NodeSocketFloat")
    N = ng.nodes
    L = ng.links
    out = N.new("NodeGroupOutput")
    geo = N.new("ShaderNodeNewGeometry")
    sep_n = N.new("ShaderNodeSeparateXYZ")
    L.new(geo.outputs["Normal"], sep_n.inputs[0])
    sep_p = N.new("ShaderNodeSeparateXYZ")
    L.new(geo.outputs["Position"], sep_p.inputs[0])

    def m_(op, a, b=None):
        n = N.new("ShaderNodeMath")
        n.operation = op
        for i, s in enumerate((a, b)):
            if s is None:
                continue
            if isinstance(s, (int, float)):
                n.inputs[i].default_value = s
            else:
                L.new(s, n.inputs[i])
        return n.outputs[0]

    # weights: |n|^6, normalised
    w = []
    for i in range(3):
        a = m_("ABSOLUTE", sep_n.outputs[i])
        w.append(m_("POWER", a, 6.0))
    tot = m_("ADD", m_("ADD", w[0], w[1]), w[2])
    w = [m_("DIVIDE", wi, tot) for wi in w]
    planes = [(1, 2), (0, 2), (0, 1)]                                     # normal X: (y, z); Y: (x, z); Z: (x, y)

    def layer(scale_m, ang, off):
        res = None
        ca, sa = math.cos(ang), math.sin(ang)
        for i, (u_i, v_i) in enumerate(planes):
            u0, v0 = sep_p.outputs[u_i], sep_p.outputs[v_i]
            # turn and scale in the plane: u = (ca u - sa v) / s + off, v = (sa u + ca v) / s + off
            u = m_("ADD", m_("DIVIDE", m_("SUBTRACT", m_("MULTIPLY", u0, ca), m_("MULTIPLY", v0, sa)), scale_m), off[0] + .31 * i)
            v = m_("ADD", m_("DIVIDE", m_("ADD", m_("MULTIPLY", u0, sa), m_("MULTIPLY", v0, ca)), scale_m), off[1] + .17 * i)
            cmb = N.new("ShaderNodeCombineXYZ")
            L.new(u, cmb.inputs[0])
            L.new(v, cmb.inputs[1])
            t = N.new("ShaderNodeTexImage")
            t.image = atlas_img
            t.interpolation = "Cubic"
            t.extension = "REPEAT"
            L.new(cmb.outputs[0], t.inputs["Vector"])
            c = m_("MULTIPLY", t.outputs["Color"], w[i])
            res = c if res is None else m_("ADD", res, c)
        return res

    l1 = layer(TILE_M, math.radians(7), (.0, .0))
    # nothing past the window wall: what is seen through the panes stays as it was
    inside = m_("LESS_THAN", sep_p.outputs[1], RY + .05)                 # noqa: F821
    L.new(m_("MULTIPLY", m_("MINIMUM", l1, 1.0), inside), out.inputs[0])
    return ng


SG = scratch_group()
done_mats = set()


def cut_into(mat):
    if mat is None or mat.name in done_mats or not mat.use_nodes:
        return
    nt = mat.node_tree
    bs = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bs is None:
        return
    done_mats.add(mat.name)
    g = nt.nodes.new("ShaderNodeGroup")
    g.node_tree = SG
    m = g.outputs[0]
    # base colour: the groove pale, bare wood or plaster under the finish, a little dirt in its floor
    bc = bs.inputs["Base Color"]
    src = bc.links[0].from_socket if bc.links else None
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MIX"
    if src is not None:
        nt.links.new(src, mix.inputs[6])
    else:
        mix.inputs[6].default_value = bc.default_value
    mix.inputs[7].default_value = (.5, .42, .33, 1)
    mf_ = nt.nodes.new("ShaderNodeMath")
    mf_.operation = "MULTIPLY"
    mf_.inputs[1].default_value = float(os.environ.get("PALE", .6))
    nt.links.new(m, mf_.inputs[0])
    nt.links.new(mf_.outputs[0], mix.inputs[0])
    nt.links.new(mix.outputs[2], bc)
    # rougher in the groove, never metal there
    for nm, val in (("Roughness", .85), ("Metallic", 0.0)):
        inp = bs.inputs[nm]
        s = inp.links[0].from_socket if inp.links else None
        mf = nt.nodes.new("ShaderNodeMix")
        mf.data_type = "FLOAT"
        nt.links.new(m, mf.inputs[0])
        if s is not None:
            nt.links.new(s, mf.inputs[2])
        else:
            mf.inputs[2].default_value = inp.default_value
        mf.inputs[3].default_value = val
        nt.links.new(mf.outputs[0], inp)
    # the groove cut in: a bump below the surface, on top of whatever normal the material had
    nin = bs.inputs["Normal"]
    ns = nin.links[0].from_socket if nin.links else None
    bump = nt.nodes.new("ShaderNodeBump")
    bump.invert = True
    bump.inputs["Strength"].default_value = float(os.environ.get("GROOVE", .5))
    bump.inputs["Distance"].default_value = .004
    nt.links.new(m, bump.inputs["Height"])
    if ns is not None:
        nt.links.new(ns, bump.inputs["Normal"])
    nt.links.new(bump.outputs["Normal"], nin)


n_obj = 0
for o in bpy.data.objects:
    if o.type not in ("MESH", "CURVE") or o.get("tag") in EXCL_TAGS or max(o.dimensions) < MIN_SIZE:
        continue
    mats = [s.material for s in o.material_slots if s.material]
    if not mats or any(any(t in mt.name.lower() for t in EXCL_MAT) for mt in mats):
        continue
    o["scratch"] = 1.0
    n_obj += 1
    if os.environ.get("NOSCRATCH") == "1":                               # the calibration render: a's room, untouched
        continue
    for mt in mats:
        cut_into(mt)
if os.environ.get("LIST") == "1":
    for o in bpy.data.objects:
        if o.get("scratch") and max((o.matrix_world @ Vector(c)).y for c in o.bound_box) > RY - .3:   # noqa: F821
            print("NORTH", o.name, o.get("tag"), [s.material.name for s in o.material_slots if s.material], [round(v, 2) for v in o.dimensions])
info["scratched_objects"] = n_obj
info["scratched_materials"] = len(done_mats)
print("SCRATCH", n_obj, "objects", len(done_mats), "materials")

# ---------------------------------------------------------------------- a's light, a's camera (the loop body of build_lab for one state)
beat_light(False, LAMP[K], 1.0)                                          # noqa: F821
beauty_lights(K, False, LAMP[K])                                         # noqa: F821
apply_cut(False)                                                         # noqa: F821
rc = bpy.data.collections.get("moon_receivers") or bpy.data.collections.new("moon_receivers")
for o in list(rc.objects):
    rc.objects.unlink(o)
for o in bpy.data.objects:
    if o.type in ("MESH", "CURVE") and o.get("tag") not in ("ext", "floor_out", "night") and o.name != "floor":
        rc.objects.link(o)
for l_ in LIGHTS:                                                        # noqa: F821
    l_.light_linking.receiver_collection = rc
oc = bpy.data.collections.get("outside_receivers") or bpy.data.collections.new("outside_receivers")
for o in list(oc.objects):
    oc.objects.unlink(o)
for o in bpy.data.objects:
    if o.type in ("MESH", "CURVE") and o.get("tag") in ("ext", "floor_out"):
        oc.objects.link(o)
of = light("outside_fill", "SUN", energy=float(os.environ.get("OUTFILL", .25)), color=(.6, .68, .9), angle=math.radians(30))   # noqa: F821
of.rotation_euler = Vector((-.3, .2, -1)).to_track_quat("-Z", "Y").to_euler()
of.light_linking.receiver_collection = oc
cam, j, fr = beat_camera(K, W_, H_)                                      # noqa: F821
# 1.8, not build_lab's 2.6: the scene as build_lab now lights it renders ~0.7 stop brighter than the a_render.png the page
# shows (a_paint.webp); at 1.8 the untouched room matches a_paint's level (NOSCRATCH=1 OUTNAME=_cal.png to recheck)
sc.view_settings.exposure = float(os.environ.get("EXPOSURE", 1.8))      # noqa: F821
sc.cycles.samples = int(os.environ.get("SAMPLES", 512))                  # noqa: F821
sc.cycles.filter_width = 1.5                                             # noqa: F821
sc.render.resolution_percentage = RES                                    # noqa: F821
sc.render.image_settings.file_format, sc.render.image_settings.color_depth = "PNG", "8"   # noqa: F821

# the camera must be a's, exactly: compare with the page's a_camera.json
cvi = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1)))
mt = cvi @ cam.matrix_world
ref = json.loads((ROOT / "web" / "room2" / "a_camera.json").read_text())   # noqa: F821
mw = [mt[r][c] for c in range(4) for r in range(4)]
Pn = [1 / fr["hx"], 1 / fr["hy"], fr["cx"] / fr["hx"], fr["cy"] / fr["hy"]]
Pr = [ref["projectionMatrix"][i] for i in (0, 5, 8, 9)]
info["cam_matrix_maxdiff"] = max(abs(a - b) for a, b in zip(mw, ref["matrixWorld"]))
info["cam_proj_maxdiff"] = max(abs(a - b) for a, b in zip(Pn, Pr))
print("CAMDIFF", info["cam_matrix_maxdiff"], info["cam_proj_maxdiff"])
from bpy_extras.object_utils import world_to_camera_view as _w2c        # noqa: E402
_r = _w2c(sc, cam, C + Vector((0, 0, .1)))                               # noqa: F821
info["ruth_px"] = [round(_r.x * W_), round((1 - _r.y) * H_)]
_h = _w2c(sc, cam, C + HEAD_DIR * .75)                                   # noqa: F821
info["ruth_head_px"] = [round(_h.x * W_), round((1 - _h.y) * H_)]

if os.environ.get("RENDER", "1") == "1":
    sc.render.filepath = str(END / os.environ.get("OUTNAME", "end_render.png"))   # noqa: F821
    bpy.ops.render.render(write_still=True)

# ---------------------------------------------------------------------- the glow mask: the grooves alone, white on black
import numpy as np                                                       # noqa: E402
mo = bpy.data.materials.new("pass_endglow")
mo.use_nodes = True
nt = mo.node_tree
nt.nodes.clear()
o_ = nt.nodes.new("ShaderNodeOutputMaterial")
em = nt.nodes.new("ShaderNodeEmission")
g_ = nt.nodes.new("ShaderNodeGroup")
g_.node_tree = SG
at = nt.nodes.new("ShaderNodeAttribute")
at.attribute_type = "OBJECT"
at.attribute_name = "scratch"
mul = nt.nodes.new("ShaderNodeMath")
mul.operation = "MULTIPLY"
nt.links.new(g_.outputs[0], mul.inputs[0])
nt.links.new(at.outputs["Fac"], mul.inputs[1])
nt.links.new(mul.outputs[0], em.inputs["Strength"])
em.inputs["Color"].default_value = (1, 1, 1, 1)
nt.links.new(em.outputs[0], o_.inputs[0])
vl = sc.view_layers[0]                                                   # noqa: F821
vl.material_override = mo
hid = [o for o in bpy.data.objects if o.get("tag") in ("night", "volume") and o.visible_camera]
for o in hid:
    o.visible_camera = False
st_ = (sc.cycles.samples, sc.cycles.use_denoising, sc.view_settings.view_transform, sc.view_settings.look,   # noqa: F821
       sc.view_settings.exposure, tuple(bg.inputs["Color"].default_value), sc.cycles.use_adaptive_sampling)  # noqa: F821
sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.use_adaptive_sampling = int(os.environ.get("GLOWSPP", 32)), False, False   # noqa: F821
sc.view_settings.view_transform, sc.view_settings.look, sc.view_settings.exposure = "Standard", "None", 0   # noqa: F821
bg.inputs["Color"].default_value = (0, 0, 0, 1)                          # noqa: F821
_vol = sc.world.node_tree.nodes.get("Volume") if sc.world else None      # noqa: F821
p_ = END / "_glow.exr"
sc.render.image_settings.file_format, sc.render.image_settings.color_depth = "OPEN_EXR", "32"   # noqa: F821
sc.render.filepath = str(p_)                                             # noqa: F821
bpy.ops.render.render(write_still=True)
im = bpy.data.images.load(str(p_))
a = np.array(im.pixels[:], np.float32).reshape(im.size[1], im.size[0], 4)[::-1, :, 0]
bpy.data.images.remove(im)
np.save(END / "end_glow.npy", a)
info["glow_size"] = list(a.shape)
info["glow_cover"] = round(float((a > .3).mean()), 4)
vl.material_override = None
for o in hid:
    o.visible_camera = True
(info.update({"camera": "models/web/room2/a_camera.json", "W": W_, "H": H_, "res": RES}))
(END / "end_camera.json").write_text(json.dumps(info))
print("END", json.dumps(info))
