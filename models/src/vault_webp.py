"""The vault's renders to the page: base/red without the box as webp (2560, q80), the notes spread, the camera json.
Run: python models/src/vault_webp.py"""
import json
import shutil
from pathlib import Path
from PIL import Image

R = Path(__file__).resolve().parents[1]
B, W = R / "preview" / "vault" / "beauty", R / "web" / "vault"
W.mkdir(parents=True, exist_ok=True)
for src, name, q in (("tex_base_nobox.png", "base_nobox.webp", 80), ("tex_red_nobox.png", "red_nobox.webp", 78)):
    im = Image.open(B / src).convert("RGB")
    im.save(W / name, "WEBP", quality=q, method=6)
    print(name, im.size, (W / name).stat().st_size // 1024, "KB")
n = Image.open(R / "preview" / "vault" / "codex" / "notes_open.png").convert("RGB")
n.resize((2048, 1152), Image.LANCZOS).save(W / "notes.webp", "WEBP", quality=80, method=6)
print("notes.webp", (W / "notes.webp").stat().st_size // 1024, "KB")
shutil.copy(B / "vault_camera.json", W / "vault_camera.json")
