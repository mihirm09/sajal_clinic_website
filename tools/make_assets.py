"""Build the website's image assets from the original logo.

Usage (from the project root):
    .venv/bin/python tools/make_assets.py [path/to/logo.jpeg]

Needs Pillow (dev-only; installed in the git-ignored .venv). The original logo is never modified.
Re-run this whenever the logo file changes (e.g. when a transparent PNG/SVG is supplied).
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parent.parent
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "source" / "Sajal_Clinic_Logo.jpeg"
OUT = ROOT / "docs" / "assets" / "img"
WHITE = (255, 255, 255)


def trim(im: Image.Image, pad: int = 0) -> Image.Image:
    """Crop away the near-white border, leaving `pad` pixels."""
    bg = Image.new("RGB", im.size, WHITE)
    diff = ImageChops.difference(im, bg).convert("L").point(lambda v: 255 if v > 24 else 0)
    box = diff.getbbox()
    if not box:
        return im
    l, t, r, b = box
    return im.crop((max(l - pad, 0), max(t - pad, 0), min(r + pad, im.width), min(b + pad, im.height)))


def band(im: Image.Image, y0: int, y1: int) -> Image.Image:
    return trim(im.crop((0, y0, im.width, y1)))


def fit_height(im: Image.Image, h: int) -> Image.Image:
    return im.resize((round(im.width * h / im.height), h), Image.LANCZOS)


def save_webp(im: Image.Image, name: str) -> None:
    im.save(OUT / name, "WEBP", quality=88, method=6)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    logo = Image.open(SRC).convert("RGB")
    full = trim(logo, pad=8)

    # Vertical bands of the 1254x1254 original (measured): emblem 50-710, wordmark 723-1011.
    # Scale the bands if a different-size file of the same design is supplied.
    s = logo.height / 1254
    emblem = band(logo, int(50 * s), int(710 * s))
    wordmark = band(logo, int(723 * s), int(1011 * s))

    # 1) Full logo for the hero (two sizes for srcset).
    save_webp(fit_height(full, 560), "logo-full-560.webp")
    save_webp(fit_height(full, 1000), "logo-full-1000.webp")

    # 2) Horizontal header logo: emblem + wordmark side by side on white (2x for 56px display height).
    h = 112
    e = fit_height(emblem, h)
    w = fit_height(wordmark, int(h * 0.92))
    gap = 18
    header = Image.new("RGB", (e.width + gap + w.width, h), WHITE)
    header.paste(e, (0, 0))
    header.paste(w, (e.width + gap, (h - w.height) // 2))
    save_webp(header, "logo-header.webp")
    print("logo-header.webp", header.size)

    # 3) Emblem (square, centred) for icons.
    side = max(emblem.size) + 40
    sq = Image.new("RGB", (side, side), WHITE)
    sq.paste(emblem, ((side - emblem.width) // 2, (side - emblem.height) // 2))
    save_webp(sq.resize((400, 400), Image.LANCZOS), "emblem-400.webp")
    for size, name in [(32, "favicon-32.png"), (180, "apple-touch-icon.png"),
                       (192, "icon-192.png"), (512, "icon-512.png")]:
        icon = sq.resize((size, size), Image.LANCZOS)
        if size >= 180:  # 256-colour palette: a quarter of the size, no visible change (checked 2026-12-22)
            icon = icon.quantize(256, method=Image.Quantize.MAXCOVERAGE, dither=Image.Dither.NONE)
        icon.save(OUT / name, optimize=True)
    sq.resize((48, 48), Image.LANCZOS).save(ROOT / "docs" / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])

    # 4) Open Graph share card 1200x630 (shown when the link is shared on WhatsApp etc.).
    og = Image.new("RGB", (1200, 630), WHITE)
    lg = fit_height(full, 580)
    og.paste(lg, ((1200 - lg.width) // 2, 25))
    og.save(OUT / "og-image.jpg", "JPEG", quality=86, optimize=True, progressive=True)

    for p in sorted(OUT.iterdir()):
        print(f"{p.name:28s} {p.stat().st_size/1024:7.1f} KB")


if __name__ == "__main__":
    main()
