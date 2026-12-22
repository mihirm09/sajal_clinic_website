#!/usr/bin/env python3
"""Doctor's photo for the website, from the master copy source/Sajal_Photo.jpeg (1200 x 1200, chosen 2026-12-22).

Writes docs/assets/img/dr-sajal-kamat-600.webp and -900.webp (About, Home hero, link-preview cards, JSON-LD) from
a slightly closer crop, and dr-sajal-kamat-160.webp (the small round photo on phones) from a head-and-shoulders
crop, so the face stays recognisable at 64 px. Run with the project's .venv (Pillow):

    .venv/bin/python tools/make_photo.py

Then run tools/make_share_cards.py (the cards with the photo) and tools/build.py.
"""
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "source" / "Sajal_Photo.jpeg"
OUT = ROOT / "docs" / "assets" / "img"
LARGE = (120, 30, 1080, 990)   # face a little larger than the original framing; blazer and top still show
SMALL = (295, 90, 895, 690)    # head and shoulders for the 64 px phone photo


def main():
    im = Image.open(SRC).convert("RGB")
    for box, sizes in ((LARGE, (600, 900)), (SMALL, (160,))):
        crop = im.crop(box)
        for size in sizes:
            out = OUT / f"dr-sajal-kamat-{size}.webp"
            crop.resize((size, size), Image.LANCZOS).save(out, "WEBP", quality=84, method=6)
            print(f"{out.name}: {out.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
