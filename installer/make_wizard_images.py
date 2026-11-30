"""Generates installer wizard graphics in Rift Loader style (navy sidebar, N logo, SNT)."""
import os
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ICON = os.path.join(HERE, "..", "icon.png")
F_BLACK = r"C:\Windows\Fonts\seguibl.ttf"
F_GOTHIC = r"C:\Windows\Fonts\GOTHIC.TTF"
SIDEBAR = (20, 42, 92)
SIDEBAR_DARK = (12, 26, 60)
ACTIVE = (36, 65, 138)

logo = Image.open(ICON).convert("RGBA")
logo = logo.crop(logo.getbbox())


def centered(d, y, text, font, fill=(255, 255, 255)):
    w = d.textlength(text, font=font)
    d.text(((d.im.size[0] - w) / 2, y), text, font=font, fill=fill)


def big_image(w, h):
    k = w / 164
    im = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(im)
    for y in range(h):  # subtle vertical gradient
        t = y / h
        d.line([(0, y), (w, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(SIDEBAR, SIDEBAR_DARK)))
    lh = int(120 * k)
    lg = logo.resize((int(logo.size[0] * lh / logo.size[1]), lh), Image.LANCZOS)
    im.paste(lg, ((w - lg.size[0]) // 2, int(34 * k)), lg)
    d = ImageDraw.Draw(im)
    centered(d, int(168 * k), "RIFT", ImageFont.truetype(F_BLACK, int(26 * k)))
    centered(d, int(200 * k), "LOADER", ImageFont.truetype(F_GOTHIC, int(17 * k)))
    # accent bar matching active sidebar item
    d.rectangle((0, int(236 * k), w, int(240 * k)), fill=ACTIVE)
    centered(d, int(272 * k), "•  SNT  •", ImageFont.truetype(F_BLACK, int(17 * k)))
    return im


def small_image(s):
    im = Image.new("RGB", (s, s), SIDEBAR)
    lh = int(s * 0.82)
    lg = logo.resize((int(logo.size[0] * lh / logo.size[1]), lh), Image.LANCZOS)
    im.paste(lg, ((s - lg.size[0]) // 2, (s - lh) // 2), lg)
    return im


for pct, (w, h) in {100: (164, 314), 125: (205, 392), 150: (246, 471), 200: (328, 628), 250: (410, 785)}.items():
    big_image(w, h).save(os.path.join(HERE, f"wizard_{pct}.bmp"))
for pct, s in {100: 55, 125: 69, 150: 83, 200: 110, 250: 138}.items():
    small_image(s).save(os.path.join(HERE, f"small_{pct}.bmp"))
big_image(410, 785).save(os.path.join(HERE, "wizard_preview.png"))
print("ok")
