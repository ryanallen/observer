"""Lay each render's no-cat patch (build_study.py, border render round the cat) into the full render: <k>_nocat_render.png.

Run: python models/src/study_nocat.py   (models/preview/study2/beauty/<k>_render.png + <k>_nocat_patch.png + <k>_nocat_border.json)
The patch's outer 24 px fade into the full render, so only the cat and its shadow change.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image

B = Path(__file__).resolve().parents[1] / "preview" / "study2" / "beauty"
for bj in sorted(B.glob("*_nocat_border.json")):
    k = bj.name.split("_nocat")[0]
    full = np.asarray(Image.open(B / f"{k}_render.png").convert("RGB")).astype(np.float32)
    patch = np.asarray(Image.open(B / f"{k}_nocat_patch.png").convert("RGB")).astype(np.float32)
    H, W = full.shape[:2]
    x0, x1, y0, y1 = json.loads(bj.read_text())
    px, py = round(x0 * W), round((1 - y1) * H)                      # the border's y is from the bottom
    ph, pw = patch.shape[:2]
    ph, pw = min(ph, H - py), min(pw, W - px)
    f = 24
    ax = np.minimum(np.arange(pw), np.arange(pw)[::-1]) / f
    ay = np.minimum(np.arange(ph), np.arange(ph)[::-1]) / f
    m = np.clip(np.minimum(ay[:, None], ax[None, :]), 0, 1)[..., None]
    reg = full[py:py + ph, px:px + pw]
    full[py:py + ph, px:px + pw] = reg * (1 - m) + patch[:ph, :pw] * m
    Image.fromarray(np.clip(full + .5, 0, 255).astype(np.uint8)).save(B / f"{k}_nocat_render.png")
    print(k, "patch", (px, py, pw, ph), "of", (W, H))
