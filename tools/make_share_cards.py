"""Make the 1200 x 630 link-preview cards (WhatsApp, Facebook, LinkedIn, iMessage).

    .venv/bin/python tools/make_share_cards.py      then run tools/build.py and tools/check.py

Writes docs/assets/img/share/*.jpg for every published English page, and tools/share_cards.json
(which heading each card shows, so check.py can spot an out-of-date card). Each title is the page's
own h1, so a card never says anything the page does not. Re-run after adding a page or changing an h1.
A page with "share_card": false keeps the plain logo (gender-affirming care, for privacy).
Design (December 2026): the website's own look. Title on blush at the left; at the right the doctor's photo, or the
emblem on white, edge to edge; the gold and pink border strip above an aubergine bar.
Needs Pillow (dev-only, in the git-ignored .venv).
"""
from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent.parent
IMG = ROOT / "docs" / "assets" / "img"
FONTS = ROOT / "docs" / "assets" / "fonts"
W, H, M, BAR, STRIP, PANEL = 1200, 630, 60, 84, 16, 440  # PANEL: width of the picture at the right
WHITE, BLUSH, PINK, GOLD = (255, 255, 255), (253, 230, 238), (185, 28, 98), (255, 194, 71)
PLUM, AUBERGINE = (91, 31, 102), (61, 17, 69)  # same values as docs/assets/css/v2.css
TOP = H - BAR - STRIP  # height of the area above the strip

OUT = IMG / "share"
INDEX = ROOT / "tools" / "share_cards.json"

# Small label above the title. Pages not listed: "Area of care" for areas of care, and the page's own
# kind ("Report guide", "Health check", ...) for patient resources.
LABELS = {
    "/": "Adults, children & teenagers",
    "/about/": "MBBS, MD (Medicine), DM (Endocrinology)",
    "/conditions/": "Endocrinology & diabetes care",
    "/conditions/pcos/": "Area of care · PCOS / PCOD",
    "/contact/": "Appointments by phone or WhatsApp",
    "/disclaimer/": "Website information",
    "/for-doctors/": "Referrals",
    "/online-consultation/": "Thursdays · WhatsApp video",
    "/privacy/": "Website information",
    "/resources/": "Health checks & guides",
}
PHOTO = {"/", "/about/", "/online-consultation/", "/for-doctors/"}  # doctor's photo; the rest show the emblem


def label_for(path, text):
    if path in LABELS:
        return LABELS[path]
    if path.startswith("/conditions/") or path == "/paediatric-endocrinology/":
        return "Area of care"
    m = re.search(r'class="eyebrow">Patient resources · ([^<]+)<', text)
    if not m:
        sys.exit(f"ERROR: no label for {path}: add it to LABELS")
    return html.unescape(m.group(1))


def card_name(path):
    """Same rule as share_image() in build.py."""
    return (path.strip("/").replace("/", "-") or "home") + ".jpg"


def sans(size, weight=600):
    return ImageFont.truetype(str(FONTS / f"mukta-latin-{weight}.woff2"), size)


def serif(size):
    return ImageFont.truetype(str(FONTS / "tiro-devanagari-marathi-latin.woff2"), size)


def width(d, text, size):
    return d.textlength(text, font=serif(size))


def keep_together(text):
    """Names and terms that must not split across two lines."""
    for t in ("Dr Sajal Kamat", "Vitamin D", "Type 1"):
        text = text.replace(t, t.replace(" ", "\u00a0"))
    return text


def wrap(d, text, size, limit):
    lines, cur = [], ""
    for word in keep_together(text).split(" "):
        trial = (cur + " " + word).strip()
        if cur and width(d, trial, size) > limit:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    return lines + [cur]


def fit_title(d, text, limit, max_h):
    for size in range(104, 55, -4):
        lines = wrap(d, text, size, limit)
        if len(lines) <= 3 and len(lines) * size <= max_h and all(width(d, l, size) <= limit for l in lines):
            return size, lines
    sys.exit(f"ERROR: title does not fit: {text}")


def strip(d, y):
    """Gold and pink triangles, 24 px wide, as on the homepage."""
    d.rectangle((0, y, W, y + STRIP - 1), fill=PINK)
    for x in range(0, W, 24):
        d.polygon([(x, y + STRIP - 1), (x + 12, y), (x + 24, y + STRIP - 1)], fill=GOLD)


def make(path, h1, label):
    im = Image.new("RGB", (W, H), BLUSH)
    d = ImageDraw.Draw(im)
    x = W - PANEL
    if path in PHOTO:
        im.paste(ImageOps.fit(Image.open(IMG / "dr-sajal-kamat-900.webp").convert("RGB"), (PANEL, TOP),
                              Image.LANCZOS, centering=(.5, .2)), (x, 0))
    else:
        d.rectangle((x, 0, W, TOP), fill=WHITE)
        pic = Image.open(IMG / "emblem-400.webp").convert("RGBA")
        pic.thumbnail((360, 360), Image.LANCZOS)
        im.paste(pic, (x + (PANEL - pic.width) // 2, (TOP - pic.height) // 2), pic)

    limit = x - 36 - M
    size, lines = fit_title(d, h1, limit, 330)
    lab = next(f for f in (sans(n) for n in range(34, 21, -1)) if d.textlength(label, font=f) <= limit)
    lead = int(size * 1.06)
    y = (TOP - (64 + lead * len(lines))) // 2
    d.text((M, y + 30), label, font=lab, fill=PINK, anchor="ls")
    base = y + 64 + int(size * .76)
    for line in lines:
        d.text((M, base), line, font=serif(size), fill=PLUM, anchor="ls")
        base += lead

    strip(d, TOP)
    d.rectangle((0, H - BAR, W, H), fill=AUBERGINE)
    mid = H - BAR // 2 + 11  # baseline, so the three sizes of text sit on one line
    d.text((M, mid), "Dr Sajal Kamat", font=sans(36), fill=WHITE, anchor="ls")
    d.text((M + d.textlength("Dr Sajal Kamat", font=sans(36)) + 18, mid), "Consultant Endocrinologist",
           font=sans(29, 400), fill=WHITE, anchor="ls")
    d.text((W - M, mid), "drsajalkamat.com", font=sans(32), fill=GOLD, anchor="rs")
    dest = OUT / card_name(path)
    im.save(dest, quality=90, optimize=True)
    print(f"{dest.name}: {size}px, {len(lines)} line(s), {dest.stat().st_size // 1024} KB")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    index = {}
    for src in sorted((ROOT / "pages").rglob("*.html")):
        text = src.read_text("utf-8")
        m = re.match(r"\s*<!--meta\s*(\{.*?\})\s*-->", text, re.S)
        if not m:
            continue
        meta = json.loads(m.group(1))
        path = meta["path"]
        if (path.startswith("/mr/") or path == "/404.html" or meta.get("noindex") or meta.get("hidden")
                or meta.get("share_card") is False):
            continue
        make(path, meta["h1"], label_for(path, text))
        index[path] = meta["h1"]
    for old in OUT.glob("*.jpg"):
        if old.name not in {card_name(p) for p in index}:
            old.unlink()
    INDEX.write_text(json.dumps(index, ensure_ascii=False, indent=2, sort_keys=True) + "\n", "utf-8")
    print(f"{len(index)} cards")


if __name__ == "__main__":
    main()
