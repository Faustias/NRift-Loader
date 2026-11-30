"""Generates icon.ico (16..256) and icon.png from the provided image."""
import os
import sys
from PIL import Image

OUT = os.path.dirname(os.path.abspath(__file__))
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(OUT, "icon.png")

im = Image.open(SRC).convert("RGBA")
bbox = im.getbbox()
if bbox:
    im = im.crop(bbox)
side = int(max(im.size) * 1.06)
sq = Image.new("RGBA", (side, side), (0, 0, 0, 0))
sq.alpha_composite(im, ((side - im.size[0]) // 2, (side - im.size[1]) // 2))
sq = sq.resize((1024, 1024), Image.LANCZOS)
sq.save(os.path.join(OUT, "icon.png"))
sq.save(os.path.join(OUT, "icon.ico"), sizes=[(s, s) for s in (16, 20, 24, 32, 40, 48, 64, 128, 256)])
print("ok", im.size)
