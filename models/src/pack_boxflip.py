"""Pack 12's box flipbook frames (models/preview/room2/beauty/boxflip/{moon,red}_00..23.png) into two 6x4 atlases for
the page: models/web/room2/boxflip_{moon,red}.webp (frame f at column f%6, row f//6 from the top)."""
from pathlib import Path
from PIL import Image
R = Path(__file__).resolve().parents[1]
for k in ("moon", "red"):
    fr = [Image.open(R / "preview" / "room2" / "beauty" / "boxflip" / f"{k}_{i:02d}.png").convert("RGB") for i in range(24)]
    w, h = fr[0].size
    at = Image.new("RGB", (w * 6, h * 4))
    for i, im in enumerate(fr):
        at.paste(im, ((i % 6) * w, (i // 6) * h))
    at.save(R / "web" / "room2" / f"boxflip_{k}.webp", quality=80, method=6)   # shown at about a quarter of its size: q80 is the same on screen and 370 KB lighter
    print(k, at.size)
