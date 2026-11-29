"""The study's finished renders to the page's webps (q82): wide 5120 -> wide_paint_2x + wide_paint (2560), far 5120 ->
far_paint (q70), and the same for the no-cat plates (study_nocat.py), into models/web/study2/.

Run: python models/src/study_webp.py
"""
from pathlib import Path

from PIL import Image

R = Path(__file__).resolve().parents[1]
B, W = R / "preview" / "study2" / "beauty", R / "web" / "study2"
for src, outs in (("wide_render.png", (("wide_paint_2x.webp", 1), ("wide_paint.webp", 2))),
                  ("wide_nocat_render.png", (("wide_nocat_paint_2x.webp", 1),)),
                  ("far_render.png", (("far_paint.webp", 1),)),
                  ("far_nocat_render.png", (("far_nocat_paint.webp", 1),))):
    im = Image.open(B / src).convert("RGB")
    for name, div in outs:
        o = im if div == 1 else im.resize((im.width // div, im.height // div), Image.LANCZOS)
        o.save(W / name, "WEBP", quality=70 if name.startswith("far") else 82, method=6)   # the far plate is all fine detail: q70 holds it at 2/3 the size
        print(name, o.size, (W / name).stat().st_size // 1024, "KB")
