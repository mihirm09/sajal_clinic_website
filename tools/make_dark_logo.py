"""Make the dark-background logo files from the original logo (shown when a device is in dark mode).

    .venv/bin/python tools/make_dark_logo.py

Needs Pillow and numpy (dev-only, in the git-ignored .venv). The original logo is never modified.
1. Cut-out: each pixel's opacity is worked out against the white paper, so edges stay smooth and no
   white halo is left. Nothing is redrawn: every shape comes from the original file.
2. Recolour: logo pink stays pink; plum and charcoal, which vanish on a dark page, become light
   orchid and soft white.
Writes logo-full-dark-560/1000.webp and logo-header-dark.webp, the same sizes as the light files.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "source" / "Sajal_Clinic_Logo.jpeg"
OUT = ROOT / "docs" / "assets" / "img"

PLUM, PINK = np.array([125, 48, 130.]), np.array([236, 71, 146.])
ORCHID, PINK_D, SOFT = np.array([214, 160, 222.]), np.array([246, 98, 164.]), np.array([237, 230, 239.])

# Pale details drawn inside a shape stay solid instead of turning see-through (pixel positions in the original):
WHITE = [[(432, 251), (471, 251), (471, 295), (432, 295)],                  # sugar cube in the drop
         [(469, 243), (474, 243), (483, 264), (479, 268)]]                  # shine on the drop
DISCS = [(819.5, 231.8, 10), (758.8, 268.7, 9.5), (805.1, 278.8, 14), (847.9, 287, 9.5), (819.5, 327.5, 10)]  # molecule


def cut_out(rgb):
    """Return (colour, opacity): undo the mix of ink and white paper at every edge."""
    dist = 255 - rgb.min(axis=2)                    # 0 = paper
    best, colour = dist.copy(), rgb.copy()          # strongest ink within 3 px = the true ink colour
    for dy in range(-3, 4):
        for dx in range(-3, 4):
            if dx * dx + dy * dy > 10:
                continue
            d = np.roll(dist, (dy, dx), (0, 1))
            m = d > best
            best = np.where(m, d, best)
            colour[m] = np.roll(rgb, (dy, dx), (0, 1))[m]
    # Real ink is at least 150 away from white; the floor keeps paper texture and JPEG specks out.
    alpha = np.clip((dist / np.maximum(best, 150) - .12) / .80, 0, 1)
    solid = alpha > .97
    colour[solid] = rgb[solid]
    return colour, alpha


def recolour(c):
    sat = c.max(axis=2) - c.min(axis=2)
    axis = PINK - PLUM
    t = np.clip(((c - PLUM) @ axis) / (axis @ axis), 0, 1)[..., None]
    out = ORCHID * (1 - t) + PINK_D * t
    light = np.clip((c.min(axis=2) - 110) / 90, 0, 1)[..., None]          # pale pink details keep their own colour
    out = out * (1 - light) + c * light
    grey = np.clip((60 - sat) / 25, 0, 1)[..., None] * (c.max(axis=2) < 150)[..., None]
    return out * (1 - grey) + SOFT * grey


def trim(im, pad=0):
    box = im.getchannel("A").point(lambda v: 255 if v > 24 else 0).getbbox()
    l, t, r, b = box
    return im.crop((max(l - pad, 0), max(t - pad, 0), min(r + pad, im.width), min(b + pad, im.height)))


def resize(im, size):
    """Resize with colour weighted by opacity, so edges do not pick up dark or light fringes."""
    return im.convert("RGBa").resize(size, Image.LANCZOS).convert("RGBA")


def save(im, name):
    # Snap nearly clear and nearly solid pixels: the soft cut-out leaves JPEG speckle in the transparency, which
    # doubled the file size. The change is invisible on the dark page (checked 2026-12-22).
    a = np.asarray(im.getchannel("A")).copy()
    a[a < 16], a[a > 240] = 0, 255
    im.putalpha(Image.fromarray(a))
    im.save(OUT / name, "WEBP", quality=88, alpha_quality=100, method=6)
    print(f"{name}: {im.size}, {(OUT / name).stat().st_size // 1024} KB")


def main():
    rgb = np.asarray(Image.open(SRC).convert("RGB")).astype(float)
    colour, alpha = cut_out(rgb)
    colour = recolour(colour)
    keep = Image.new("L", (rgb.shape[1], rgb.shape[0]), 0)
    draw = ImageDraw.Draw(keep)
    for shape in WHITE:
        draw.polygon(shape, fill=255)
    for x, y, rad in DISCS:
        draw.ellipse((x - rad, y - rad, x + rad, y + rad), fill=255)
    keep = np.asarray(keep) > 0
    pale = np.clip((rgb.min(axis=2) - 90) / 100, 0, 1)[..., None]
    inner = recolour(rgb) * (1 - pale) + rgb * pale
    colour[keep], alpha[keep] = inner[keep], 1
    logo = Image.fromarray(np.dstack([colour, alpha * 255]).round().clip(0, 255).astype("uint8"))

    for name in ("logo-full-560.webp", "logo-full-1000.webp"):
        size = Image.open(OUT / name).size
        save(resize(trim(logo, 8), size), name.replace("full-", "full-dark-"))

    # Header: emblem and wordmark side by side, laid out as in make_assets.py
    emblem, word = trim(logo.crop((0, 50, 1254, 710))), trim(logo.crop((0, 723, 1254, 1011)))
    size = Image.open(OUT / "logo-header.webp").size
    h = size[1]
    e = resize(emblem, (round(emblem.width * h / emblem.height), h))
    wh = int(h * .92)
    w = resize(word, (round(word.width * wh / word.height), wh))
    head = Image.new("RGBA", size, (0, 0, 0, 0))
    head.paste(e, (0, 0))
    head.paste(w, (size[0] - w.width, (h - wh) // 2))
    save(head, "logo-header-dark.webp")


if __name__ == "__main__":
    main()
