"""Make the 1200 x 630 link-preview cards (WhatsApp, Facebook, LinkedIn, iMessage).

    .venv/bin/python tools/make_share_cards.py      then run tools/build.py and tools/check.py

Writes docs/assets/img/share/*.jpg for every published English page, and tools/share_cards.json
(which heading each card shows, so check.py can spot an out-of-date card). Each title is the page's
own h1, so a card never says anything the page does not. Re-run after adding a page or changing an h1.
A page with "share_card": false keeps the plain logo (gender-affirming care, for privacy).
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
W, H, M, BAR = 1200, 630, 70, 96
WHITE, PINK, TEXT_PINK, PLUM = (255, 255, 255), (236, 71, 146), (184, 35, 106), (125, 48, 130)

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


def font(name: str, size: int, weight: int) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(FONTS / name), size)
    f.set_variation_by_axes([weight])
    return f


def sans(size, weight=600):
    return font("montserrat-latin.woff2", size, weight)


def serif(size, weight=700):
    return font("cormorant-garamond-latin.woff2", size, weight)


def runs(text):
    """Split digits from letters: the serif's old-style digits read badly (HbA1c), so digits use the sans."""
    return re.findall(r"\d+|\D+", text)


def width(d, text, size):
    return sum(d.textlength(t, font=sans(int(size * .88), 500) if t.isdigit() else serif(size)) for t in runs(text))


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
    for size in range(112, 59, -4):
        lines = wrap(d, text, size, limit)
        if len(lines) <= 3 and len(lines) * size <= max_h and all(width(d, l, size) <= limit for l in lines):
            return size, lines
    sys.exit(f"ERROR: title does not fit: {text}")


def round_photo(size):
    s = size * 4  # drawn large, then reduced, for a smooth edge
    out = Image.new("RGB", (s, s), WHITE)
    ImageDraw.Draw(out).ellipse((0, 0, s - 1, s - 1), fill=PINK)
    inner = s - 8 * 4 * 2
    ph = ImageOps.fit(Image.open(IMG / "dr-sajal-kamat-900.webp").convert("RGB"), (inner, inner))
    mask = Image.new("L", (inner, inner), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, inner - 1, inner - 1), fill=255)
    out.paste(ph, (32, 32), mask)
    return out.resize((size, size), Image.LANCZOS)


def make(path, h1, label):
    im = Image.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 15, H), fill=PINK)
    d.rectangle((0, H - BAR, W, H), fill=PLUM)

    if path in PHOTO:
        pic = round_photo(340)
    else:
        pic = Image.open(IMG / "emblem-400.webp").convert("RGBA")
        pic.thumbnail((340, 340), Image.LANCZOS)
    x = W - M - pic.width
    im.paste(pic, (x, (H - BAR - pic.height) // 2), pic if pic.mode == "RGBA" else None)

    limit = x - 40 - M
    size, lines = fit_title(d, h1, limit, 330)
    lab = next(f for f in (sans(n, 700) for n in range(32, 19, -1)) if d.textlength(label, font=f) <= limit - 20)
    lead = int(size * 1.0)
    y = (H - BAR - (60 + lead * len(lines))) // 2
    d.text((M, y), label, font=lab, fill=TEXT_PINK)
    base = y + 60 + int(size * .78)
    for line in lines:
        cx = M
        for t in runs(line):
            f = sans(int(size * .88), 500) if t.isdigit() else serif(size)
            d.text((cx, base), t, font=f, fill=PLUM, anchor="ls")
            cx += d.textlength(t, font=f)
        base += lead

    mid = H - BAR // 2
    d.text((M, mid), "Dr Sajal Kamat", font=sans(34, 700), fill=WHITE, anchor="lm")
    d.text((M + d.textlength("Dr Sajal Kamat", font=sans(34, 700)) + 18, mid), "Consultant Endocrinologist",
           font=sans(27, 500), fill=WHITE, anchor="lm")
    d.text((W - M, mid), "drsajalkamat.com", font=sans(30, 600), fill=WHITE, anchor="rm")
    dest = OUT / card_name(path)
    im.save(dest, quality=88, optimize=True)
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
