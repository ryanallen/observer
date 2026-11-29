"""The churchyard's one fence in the wide image (the owner: "the fence in the churce is ai slop pretty bad look how
shitty fix this", "its like 2 fences next to each other on the right").

The painting keeps its grass, wall, steps and streets. Only the fences change:
1. the painted fences are taken out: the ones on the wall top (east and north sides, where the painting doubled the
   north fence) by cloning the painted churchyard grass from just inside them, the ones along the curb (north, south,
   west) by inpainting from round them; their bands are the fence's own place projected from the wide camera
   (build_church_clay.py's PLAT and FENCE), widened for the painting's drift;
2. the real railings are laid in: church_parts' railings on their coping, all round on the curb line, the gate between
   its piers on the east, the bent-bar gap on the north, rendered in the wide camera from the finished Blender scene
   with their shadows caught on the ground (build_church_cellar.py ONLY=wide -> beauty/wide_fence_render.png).
Writes models/web/church2/wide_paint_2x.webp and wide_paint.webp (the paintings as they were are kept in
models/preview/church2/_before_fence/), the whole frame before/after and 1:1 crops.

Run:  python models/src/church_wide_fence.py
"""
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

R = Path(__file__).resolve().parents[1]
WEB = R / "web" / "church2"
PRE = R / "preview" / "church2"
BEFORE = PRE / "_before_fence"
paint = Image.open(BEFORE / "wide_paint_2x.webp").convert("RGB")
W2, H2 = paint.size
j = json.loads((WEB / "wide_camera.json").read_text())
MW = np.array(j["matrixWorld"]).reshape(4, 4).T
PM = np.array(j["projectionMatrix"]).reshape(4, 4).T
VM = np.linalg.inv(MW)


def pr(x, y, z):
    c = PM @ VM @ np.array([x, z, -y, 1.0])
    n = c[:3] / c[3]
    return ((n[0] * .5 + .5) * W2, (1 - (n[1] * .5 + .5)) * H2)


PZ = 3.0
FENCE = (-46.0, 15.5, -22.5, 22.5)
PLAT = (-42.0, 12.0, -19.0, 19.0)


def side(r, nm):
    X0, X1, Y0, Y1 = r
    return {"E": ((X1, Y0), (X1, Y1), (-1, 0)), "N": ((X1, Y1), (X0, Y1), (0, -1)), "W": ((X0, Y1), (X0, Y0), (1, 0)),
            "S": ((X0, Y0), (X1, Y0), (0, 1))}[nm]


def band(r, nm, z0, z1, grow=0.0):
    a, b, _ = side(r, nm)
    d = np.array(b) - np.array(a)
    d = d / np.linalg.norm(d)
    a = np.array(a) - d * grow
    b = np.array(b) + d * grow
    return [pr(*a, z0), pr(*b, z0), pr(*b, z1), pr(*a, z1)]


def poly_mask(polys, dil=0, blur=0):
    m = Image.new("L", (W2, H2), 0)
    dr = ImageDraw.Draw(m)
    for q in polys:
        dr.polygon(q, fill=255)
    if dil:
        m = m.filter(ImageFilter.MaxFilter(dil * 2 + 1))
    if blur:
        m = m.filter(ImageFilter.GaussianBlur(blur))
    return np.asarray(m).astype(np.float32) / 255


P = np.asarray(paint).astype(np.float32) / 255
# 1a. the painted fences on the wall top (east, north): cloned over with the painted grass 3 m further in
out = P.copy()
for nm in ("E", "N"):
    q = band(PLAT, nm, PZ - .3, PZ + 2.4, .6)
    m = poly_mask([q], dil=8, blur=5)
    _, _, inn = side(PLAT, nm)
    a = side(PLAT, nm)[0]
    p0, p1 = np.array(pr(a[0], a[1], PZ)), np.array(pr(a[0] + inn[0] * 3.2, a[1] + inn[1] * 3.2, PZ))
    off = p1 - p0
    src = np.roll(np.roll(P, int(round(-off[1])), 0), int(round(-off[0])), 1)      # src(x) = P(x + off)
    out = out * (1 - m[..., None]) + src * m[..., None]
# 1b. the painted fences on the curb line (north, south, west; the east has none): cloned over with the painted bank
# 2 m further in (already cleared of the wall-top fences), only where the new railings will stand in front of them
fr = np.asarray(Image.open(PRE / "beauty" / "wide_fence_render.png").convert("RGBA")).astype(np.float32) / 255
# the painting's own church roof stands where the scene's doesn't at the west end: no railings drawn over it
roof = poly_mask([[(2430, 940), (2620, 940), (2620, 1090), (2430, 1090)]], blur=4)
fr[..., 3] *= 1 - roof
seen = np.asarray(Image.fromarray(((fr[..., 3] > .05) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(11))).astype(np.float32) / 255
seen = np.asarray(Image.fromarray((seen * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(4))).astype(np.float32) / 255
base = out.copy()
for nm in ("N", "S", "W"):
    m = poly_mask([band(FENCE, nm, -.15, 2.95, .6)], dil=6, blur=4) * seen
    _, _, inn = side(FENCE, nm)
    a_ = side(FENCE, nm)[0]
    p0, p1 = np.array(pr(a_[0], a_[1], .5)), np.array(pr(a_[0] + inn[0] * 2.0, a_[1] + inn[1] * 2.0, .5))
    off = p1 - p0
    src = np.roll(np.roll(base, int(round(-off[1])), 0), int(round(-off[0])), 1)
    out = out * (1 - m[..., None]) + src * m[..., None]
# 2. the real railings, on their coping, with their shadows
rgb, a = fr[..., :3], fr[..., 3]
lum = rgb.mean(-1, keepdims=True)
rgb = np.clip(rgb * np.array([1.06, .98, .9]) * .8, 0, 1)            # into the painting's warm dusk, the iron dark
# the railing's line given a touch more weight, so at the diorama's scale it reads as a fence, not a haze: the alpha
# spread by a pixel (the colour spread with it) and firmed up
A8 = Image.fromarray((a * 255).astype(np.uint8))
a2 = np.asarray(A8.filter(ImageFilter.MaxFilter(3))).astype(np.float32) / 255
rgb2 = np.stack([np.asarray(Image.fromarray((rgb[..., c] * a * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3))).astype(np.float32) / 255
                 for c in range(3)], -1)
rgb = np.where(a[..., None] > .5, rgb, np.clip(rgb2 / np.maximum(a2[..., None], 1e-3), 0, 1) * .85)
a = np.clip(np.maximum(a, a2 * .8) * 1.15, 0, 1)
comp = out * (1 - a[..., None]) + rgb * a[..., None]
img2 = Image.fromarray((np.clip(comp, 0, 1) * 255).astype(np.uint8))
img2.save(WEB / "wide_paint_2x.webp", quality=80, method=6)
img2.resize((2560, 1440), Image.LANCZOS).save(WEB / "wide_paint.webp", quality=80, method=6)
img2.save(PRE / "wide_fence_after_2x.png")
pair = Image.new("RGB", (2560 * 2 + 20, 1440), (0, 0, 0))
pair.paste(paint.resize((2560, 1440), Image.LANCZOS), (0, 0))
pair.paste(img2.resize((2560, 1440), Image.LANCZOS), (2580, 0))
pair.save(PRE / "wide_fence_pair.png")
for nm, box in {"east": (1700, 1700, 2900, 2150), "north": (2650, 1050, 3550, 2050), "south": (1450, 1050, 2350, 1750),
                "west": (2400, 900, 3500, 1300)}.items():
    b, c = paint.crop(box), img2.crop(box)
    p2 = Image.new("RGB", (b.width * 2 + 10, b.height), (0, 0, 0))
    p2.paste(b, (0, 0))
    p2.paste(c, (b.width + 10, 0))
    p2.save(PRE / f"wide_fence_crop_{nm}.png")
print("written", (WEB / "wide_paint_2x.webp").stat().st_size, (WEB / "wide_paint.webp").stat().st_size)
