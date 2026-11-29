"""The church in the stone (the owner: the church from the end, with the stone's red at its edges and light bleeding
through, as the old picture in the stone had): church2's wide painting, darkened and reddened toward its edges, the old
in-stone picture's red sky and facets (top half, mirrored to the bottom so no houses ghost in) screened over the edges,
and warm light leaks. Writes models/web/church_in_stone2.webp."""
from pathlib import Path
from PIL import Image, ImageOps
import numpy as np
R = Path(__file__).resolve().parents[1] / "web"
c = Image.open(R / "church2" / "wide_paint.webp").convert("RGB"); W, H = c.size
o = Image.open(R / "church_in_stone_wide.webp").convert("RGB")
top = o.crop((0, 0, o.width, int(o.height * .55))).resize((W, H // 2))
edge = Image.new("RGB", (W, H)); edge.paste(top, (0, 0)); edge.paste(ImageOps.flip(ImageOps.mirror(top)), (0, H // 2))
yy, xx = np.mgrid[0:H, 0:W]; dx = (xx - W / 2) / (W / 2); dy = (yy - H / 2) / (H / 2)
m = np.clip((np.sqrt(dx ** 2 + dy ** 2 * 1.15) - .55) / .55, 0, 1) ** 1.3
C = np.asarray(c).astype(float) / 255; O = np.asarray(edge).astype(float) / 255
body = C * (1 - m[..., None] * .75) + C * np.array([.55, .06, .03]) * 1.6 * m[..., None] * .75
scr = 1 - (1 - body) * (1 - O * m[..., None])
leak = np.zeros_like(C)
for lx, ly, rad, col in [(.08, .15, .35, (1, .25, .08)), (.95, .2, .3, (1, .35, .1)), (.9, .92, .32, (.9, .15, .05)), (.05, .85, .28, (1, .2, .06)), (.5, -.05, .3, (1, .3, .1))]:
    d = np.sqrt(((xx / W - lx) * W / H) ** 2 + (yy / H - ly) ** 2); leak += np.array(col) * np.exp(-(d / rad) ** 2)[..., None] * .45
out = 1 - (1 - scr) * (1 - leak)
Image.fromarray((np.clip(out, 0, 1) * 255).astype("uint8")).save(R / "church_in_stone2.webp", quality=80, method=6)
