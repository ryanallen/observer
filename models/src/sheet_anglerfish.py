"""The anglerfish sheet: clay measured (mm lines from the model's own numbers, a 135 mm pen), textured, in the dark by
its own lure, the jaw open, the swim cycle from above, a weight map per bone, the proof lines.

Run after build_anglerfish.py: python models/src/sheet_anglerfish.py
Writes models/preview/anglerfish_sheet.png
"""
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "preview" / "anglerfish"
OUT = ROOT / "preview" / "anglerfish_sheet.png"
st = json.loads((DIR / "stats.json").read_text())
clay = json.loads((DIR / "clay_stats.json").read_text())
D = st["dims"]
BG, INK, DIM = (14, 14, 15), (236, 228, 210), (255, 196, 90)
F = lambda s: ImageFont.truetype("C:/Windows/Fonts/consola.ttf", s)


def label(d, xy, text, size=20, box=True, fill=INK):
    if box:
        l, t, r, b = d.textbbox(xy, text, font=F(size))
        d.rectangle((l - 6, t - 4, r + 6, b + 4), fill=(0, 0, 0, 190))
    d.text(xy, text, font=F(size), fill=fill)


def dimline(d, a, b, text, off=(0, 0)):
    (x0, y0), (x1, y1) = a, b
    d.line((x0, y0, x1, y1), fill=DIM, width=2)
    if abs(x1 - x0) > abs(y1 - y0):
        for x in (x0, x1):
            d.line((x, y0 - 10, x, y0 + 10), fill=DIM, width=2)
    else:
        for y in (y0, y1):
            d.line((x0 - 10, y, x0 + 10, y), fill=DIM, width=2)
    label(d, ((x0 + x1) / 2 - 50 + off[0], (y0 + y1) / 2 - 12 + off[1]), text, 18, True, DIM)


W, H = 900, 600                       # cells (renders are 1200x800)
COLS = 3
rows = [
    [("clay_dim_side.png", "CLAY, side (ortho), 135 mm pen below"), ("clay_quarter.png", "CLAY, three-quarter"),
     ("clay_front.png", "CLAY, front")],
    [("clay_dim_top.png", "CLAY, top (ortho)"), ("clay_mouth.png", "CLAY, the gape and teeth"),
     ("clay_under.png", "CLAY, from below")],
    [("tex_quarter.png", "TEXTURED, three-quarter"), ("tex_side.png", "TEXTURED, side"), ("tex_back.png", "TEXTURED, behind")],
    [("dark_quarter.png", "IN THE DARK: lit by its own lure"), ("jaw_open_quarter.png", "action jaw: open 38 deg (frame 70)"),
     ("jaw_open_side.png", "jaw open, side")],
]
swim = [f"swim_high_{f:02d}.png" for f in (0, 12, 24, 36, 48)]
SW_W, SW_H = 540, 360
cells = st["cells"]
CW, CH = 450, 300
pad = 70
nl = len(st["lines"])
SHW = COLS * W
SHH = pad + len(rows) * H + 60 + SW_H + 60 + 2 * CH + 40 + 28 * nl + 40
sheet = Image.new("RGB", (SHW, SHH), BG)
d = ImageDraw.Draw(sheet, "RGBA")
label(d, (24, 20), "ANGLERFISH (Melanocetus) / CLAY, TEXTURE, RIG, ACTIONS (Blender renders, Standard view)", 30, False)
for r, row in enumerate(rows):
    for c, (fn, lab) in enumerate(row):
        x, y = c * W, pad + r * H
        sheet.paste(Image.open(DIR / fn).convert("RGB").resize((W, H)), (x, y))
        label(d, (x + 12, y + 10), lab)
# mm lines on the ortho side (0.5 m across 1200 px, centred at x 0, z 0.03), in cell pixels
s = W / 0.5
px = lambda X, Z: (W / 2 + X * s, pad + H / 2 - (Z - 0.03) * s)
x0, x1, z0, z1 = D["min"][0], D["max"][0], D["min"][2], D["max"][2]
dimline(d, (px(x0, z1)[0], px(x0, z1)[1] - 20), (px(x1, z1)[0], px(x1, z1)[1] - 20), f"{(x1 - x0) * 1000:.0f} mm long", (0, -16))
dimline(d, (px(x1, 0)[0] + 18, px(x1, z1)[1]), (px(x1, 0)[0] + 18, px(x1, z0)[1]), f"{(z1 - z0) * 1000:.0f} mm", (-110, 0))
hx, hz = D["hinge"][0], D["hinge"][2]
d.ellipse((px(hx, hz)[0] - 6, px(hx, hz)[1] - 6, px(hx, hz)[0] + 6, px(hx, hz)[1] + 6), outline=DIM, width=2)
label(d, (px(hx, hz)[0] + 10, px(hx, hz)[1] + 6), "jaw hinge", 16, True, DIM)
ex, ez = D["esca"][0], D["esca"][2]
label(d, (px(ex, ez)[0] + 18, px(ex, ez)[1] - 8), "lure (esca) 17 mm", 16, True, DIM)
# the top view: width
s2 = W / 0.5
py = lambda X, Y: (W / 2 + X * s2, pad + H + H / 2 - Y * s2)
y0, y1 = D["min"][1], D["max"][1]
dimline(d, (py(0.12, y0)[0], py(0.12, y0)[1]), (py(0.12, y1)[0], py(0.12, y1)[1]), f"{(y1 - y0) * 1000:.0f} mm across the pectorals", (40, 0))
ys = pad + len(rows) * H + 50
label(d, (24, ys - 34), "ACTION swim (2 s loop, every 12 frames): the wave travels head to tail, the pectorals scull, the lure bobs", 22, False)
for i, fn in enumerate(swim):
    sheet.paste(Image.open(DIR / fn).convert("RGB").resize((SW_W, SW_H)), (i * SW_W, ys))
    label(d, (i * SW_W + 10, ys + 8), f"frame {i * 12}", 16)
yw = ys + SW_H + 50
label(d, (24, yw - 34), "WEIGHTS PER BONE (blue 0 .. red 1), by part; 2 influences at most", 22, False)
for i, cl in enumerate(cells):
    x, y = (i % 6) * CW, yw + (i // 6) * CH
    sheet.paste(Image.open(DIR / cl["file"]).convert("RGB").resize((CW, CH)), (x, y))
    label(d, (x + 8, y + 8), cl["label"], 16)
    label(d, (x + 8, y + CH - 30), f"{cl['n50']} verts > 0.5, peak {cl['peak']:.2f}", 14)
yl = yw + 2 * CH + 30
for i, line in enumerate(st["lines"]):
    label(d, (24, yl + i * 28), line[:240], 15, False)
sheet.save(OUT, optimize=True)
print(OUT, sheet.size)
