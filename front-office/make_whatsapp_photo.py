"""WhatsApp profile photos: the logo emblem on white, 640 x 640 PNG, with a margin so the round crop never clips anything.

    .venv/bin/python front-office/make_whatsapp_photo.py

Writes two versions: whatsapp-profile-photo.png (emblem only) and whatsapp-profile-photo-name.png
(smaller emblem with "Dr Sajal Kamat" below it, readable when the photo is opened full size).
"""
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
HERE = Path(__file__).parent
SIZE = 640
PLUM = (125, 48, 130)

src = Image.open(ROOT / "source" / "Sajal_Clinic_Logo.jpeg").convert("RGB")
band = src.crop((0, 50, src.width, 710))  # emblem band, as in tools/make_assets.py
box = ImageChops.difference(band, Image.new("RGB", band.size, "white")).convert("L").point(lambda v: 255 if v > 40 else 0).getbbox()
EMBLEM = band.crop(box)


def emblem(width):
    return EMBLEM.resize((width, round(EMBLEM.height * width / EMBLEM.width)), Image.LANCZOS)


def plain():
    e = emblem(round(SIZE * 0.84))  # the circle crop then leaves white all round
    out = Image.new("RGB", (SIZE, SIZE), "white")
    out.paste(e, ((SIZE - e.width) // 2, (SIZE - e.height) // 2))
    return out


def with_name(name="Dr Sajal Kamat"):
    font = ImageFont.truetype(str(ROOT / "docs" / "assets" / "fonts" / "cormorant-garamond-latin.woff2"), 62)
    font.set_variation_by_axes([700])
    e = emblem(390)
    gap = 14
    l, t, r, b = font.getbbox(name)
    total = e.height + gap + (b - t)
    top = (SIZE - total) // 2
    out = Image.new("RGB", (SIZE, SIZE), "white")
    out.paste(e, ((SIZE - e.width) // 2, top))
    ImageDraw.Draw(out).text(((SIZE - (r - l)) // 2 - l, top + e.height + gap - t), name, font=font, fill=PLUM)
    return out


for img, name in ((plain(), "whatsapp-profile-photo.png"), (with_name(), "whatsapp-profile-photo-name.png")):
    img.save(HERE / name, optimize=True)
    print(name, img.size)
