"""Make the Google review QR card for patient files (90 x 55 mm, 300 dpi).

Usage (from the project root):
    .venv/bin/python front-office/make_review_card.py

Writes:
    front-office/review-card.png        one card (for checking, or to send to a printer)
    front-office/review-cards-A4.pdf    10 cards on A4 with light cut lines (print on sticker paper or card)

Needs Pillow and segno (QR codes) in the git-ignored .venv.
"""
from __future__ import annotations

import io
from pathlib import Path

import segno
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
HERE = ROOT / "front-office"
IMG = ROOT / "docs" / "assets" / "img"
FONTS = ROOT / "docs" / "assets" / "fonts"

REVIEW_URL = "https://g.page/r/CV0LTrI7Zqv_EBM/review"
DPI = 300
MM = DPI / 25.4
CW, CH = round(90 * MM), round(55 * MM)  # 1063 x 650 px

WHITE = (255, 255, 255)
SOFT = (251, 242, 247)
PINK = (236, 71, 146)
TEXT_PINK = (184, 35, 106)
PLUM = (125, 48, 130)
CHAR = (39, 39, 39)
GREY = (90, 90, 90)


def font(name, size, weight):
    f = ImageFont.truetype(str(FONTS / name), size)
    try:
        f.set_variation_by_axes([weight])
    except OSError:
        pass
    return f


def sans(size, weight=500):
    return font("montserrat-latin.woff2", size, weight)


def serif(size, weight=700):
    return font("cormorant-garamond-latin.woff2", size, weight)


def wrap(d, text, f, width):
    lines, cur = [], ""
    for word in text.split():
        trial = (cur + " " + word).strip()
        if d.textlength(trial, font=f) <= width:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    return lines + ([cur] if cur else [])


def qr_image(size: int) -> Image.Image:
    buf = io.BytesIO()
    segno.make(REVIEW_URL, error="m").save(buf, kind="png", scale=20, border=2, dark="#272727")
    buf.seek(0)
    return Image.open(buf).convert("RGB").resize((size, size), Image.NEAREST)


def card() -> Image.Image:
    im = Image.new("RGB", (CW, CH), WHITE)
    d = ImageDraw.Draw(im)
    pad = round(5 * MM)
    foot = round(8 * MM)

    # footer band
    d.rectangle([0, CH - foot, CW, CH], fill=PLUM)
    d.text((pad, CH - foot / 2), "drsajalkamat.com", font=sans(34, 700), fill=WHITE, anchor="lm")
    d.text((CW - pad, CH - foot / 2), "Thank you for consulting us", font=sans(26, 500),
           fill=WHITE, anchor="rm")

    # QR on the right, in a soft panel
    q = round(31 * MM)
    qx, qy = CW - pad - q, pad + round(1 * MM)
    d.rounded_rectangle([qx - 14, qy - 14, qx + q + 14, qy + q + 60], radius=18, fill=SOFT)
    im.paste(qr_image(q), (qx, qy))
    d.text((qx + q / 2, qy + q + 24), "Scan to review", font=sans(26, 700), fill=TEXT_PINK, anchor="mm")

    # text on the left
    tw = qx - 14 - pad - round(3 * MM)
    logo = Image.open(IMG / "logo-header.webp").convert("RGB")
    lh = 70
    logo = logo.resize((round(logo.width * lh / logo.height), lh), Image.LANCZOS)
    if logo.width > tw:
        logo = logo.resize((tw, round(logo.height * tw / logo.width)), Image.LANCZOS)
    im.paste(logo, (pad, pad))

    y = pad + logo.height + 26
    hf = serif(58, 700)
    for line in wrap(d, "How was your visit?", hf, tw):
        d.text((pad, y), line, font=hf, fill=PLUM)
        y += 62
    y += 8
    bf = sans(27, 500)
    for line in wrap(d, "Please share your experience on Google. It helps others find the care they need.", bf, tw):
        d.text((pad, y), line, font=bf, fill=CHAR)
        y += 36
    y += 10
    nf = sans(22, 500)
    for line in wrap(d, "Please keep names and health details out of your review.", nf, tw):
        d.text((pad, y), line, font=nf, fill=GREY)
        y += 30
    if y > CH - foot - 8:
        raise SystemExit(f"Card text overflows by {y - (CH - foot - 8)} px")
    return im


def sheet(c: Image.Image) -> Image.Image:
    """10 cards on A4 portrait, with light grey cut lines."""
    W, H = round(210 * MM), round(297 * MM)
    page = Image.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(page)
    cols, rows = 2, 5
    x0 = (W - cols * CW) // 2
    y0 = (H - rows * CH) // 2
    for r in range(rows):
        for col in range(cols):
            page.paste(c, (x0 + col * CW, y0 + r * CH))
    line = (200, 200, 200)
    for col in range(cols + 1):
        x = x0 + col * CW
        d.line([x, 0, x, H], fill=line, width=1)
    for r in range(rows + 1):
        y = y0 + r * CH
        d.line([0, y, W, y], fill=line, width=1)
    return page


if __name__ == "__main__":
    c = card()
    c.save(HERE / "review-card.png", dpi=(DPI, DPI), optimize=True)
    sheet(c).save(HERE / "review-cards-A4.pdf", resolution=DPI)
    print("front-office/review-card.png\nfront-office/review-cards-A4.pdf")
