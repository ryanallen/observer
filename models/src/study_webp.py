"""The study's finished renders to the page's webps: wide 5120 -> wide_paint_2x (q82) + wide_paint (2560), far 5120 ->
far_paint at 3840 q70 (the resting view; at 2560 screens it cannot be told from 5120, at 2/3 the bytes), and the same for
the no-cat plates (study_nocat.py), into models/web/study2/.

Run: python models/src/study_webp.py
"""
from pathlib import Path

from PIL import Image

R = Path(__file__).resolve().parents[1]
B, W = R / "preview" / "study2" / "beauty", R / "web" / "study2"
for src, outs in (("wide_render.png", (("wide_paint_2x.webp", 5120, 82), ("wide_paint.webp", 2560, 82))),
                  ("wide_nocat_render.png", (("wide_nocat_paint_2x.webp", 5120, 82),)),
                  ("far_render.png", (("far_paint.webp", 3840, 70),)),
                  ("far_nocat_render.png", (("far_nocat_paint.webp", 3840, 70),))):
    im = Image.open(B / src).convert("RGB")
    for name, w, q in outs:
        o = im if im.width == w else im.resize((w, w * im.height // im.width), Image.LANCZOS)
        o.save(W / name, "WEBP", quality=q, method=6)
        print(name, o.size, (W / name).stat().st_size // 1024, "KB")
