"""Make the 1200 x 630 link-preview cards (WhatsApp, Facebook, LinkedIn, iMessage).

    .venv/bin/python tools/make_share_cards.py      then run tools/build.py and tools/check.py

Writes docs/assets/img/share/*.jpg for every published English and Marathi page, and tools/share_cards.json
(which heading each card shows, so check.py can spot an out-of-date card). Each title is the page's
own h1, so a card never says anything the page does not. Re-run after adding a page or changing an h1.
A page with "share_card": false keeps the plain logo (gender-affirming care, for privacy).
Design (December 2026): the website's own look. Title on blush at the left; at the right the doctor's photo, or the
emblem on white, edge to edge; the gold and pink border strip above an aubergine bar.
Marathi cards (mr*.jpg) are laid out by headless Chrome, because Pillow here cannot join Devanagari letters.
Needs Pillow (dev-only, in the git-ignored .venv) and Chrome.
"""
from __future__ import annotations

import base64
import html
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

from test_tools import find_chrome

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


def label_mr(path, text):
    """The page's own line above its heading; for areas of care and resources, the part after the dot."""
    if path in ("/mr/privacy/", "/mr/disclaimer/"):
        return "वेबसाइटविषयी माहिती"
    if path == "/mr/":
        return "प्रौढ, मुले व किशोरवयीन"
    if path == "/mr/about/":
        return LABELS["/about/"]
    if path == "/mr/online-consultation/":  # its own line holds the hours, filled in by the build
        return "गुरुवार · WhatsApp व्हिडिओ कॉल"
    if path.startswith("/mr/conditions/") and path != "/mr/conditions/" or path == "/mr/paediatric-endocrinology/":
        return "उपचार क्षेत्र"
    m = re.search(r'class="eyebrow">([^<{]+)<', text)
    if not m:
        sys.exit(f"ERROR: no label for {path}: add it to label_mr")
    return html.unescape(m.group(1)).replace("रुग्णांसाठी माहिती · ", "")


def make_mr(cards):
    """Marathi cards, same layout as make(). Ten to a page, one screenshot per page, then cut up."""
    b64 = lambda p: base64.b64encode(p.read_bytes()).decode()
    face = lambda fam, w, f: (f"@font-face{{font-family:{fam};font-weight:{w};"
                              f"src:url(data:font/woff2;base64,{b64(FONTS / f)})}}")
    rgb = lambda c: "rgb(%d,%d,%d)" % c
    facts = json.loads((ROOT / "i18n" / "mr.json").read_text("utf-8"))["facts"]
    name, role = facts["doctor_name"], facts["doctor_title"].split(" (")[0]
    css = "".join([
        face("SansL", 400, "mukta-latin-400.woff2"), face("SansL", 600, "mukta-latin-600.woff2"),
        face("SansD", 400, "mukta-devanagari-400.woff2"), face("SansD", 600, "mukta-devanagari-600.woff2"),
        face("SerifL", 400, "tiro-devanagari-marathi-latin.woff2"), face("SerifD", 400, "tiro-devanagari-marathi.woff2"),
        f"*{{margin:0;box-sizing:border-box}}body{{width:{W}px}}"
        f".c{{position:relative;width:{W}px;height:{H}px;overflow:hidden;background:{rgb(BLUSH)};font:600 34px/1.3 SansL,SansD}}"
        f".t{{position:absolute;left:{M}px;top:0;width:{W - PANEL - 36 - M}px;height:{TOP}px;display:flex;flex-direction:column;justify-content:center}}"
        f".l{{color:{rgb(PINK)};margin-bottom:14px;white-space:nowrap;align-self:flex-start}}"
        f"h1{{font:400 104px/1.24 SerifL,SerifD;color:{rgb(PLUM)};text-wrap:balance}}h1 span{{white-space:nowrap}}"
        f".p{{position:absolute;right:0;top:0;width:{PANEL}px;height:{TOP}px;background:#fff;display:grid;place-items:center}}"
        f".p .d{{width:100%;height:100%;object-fit:cover;object-position:50% 20%}}.p .e{{width:360px}}"
        f".b{{position:absolute;left:0;right:0;bottom:0;height:{BAR}px;padding:0 {M}px;background:{rgb(AUBERGINE)};color:#fff;"
        f"display:flex;align-items:center;gap:18px;font-size:36px}}.b i{{font:400 29px SansL,SansD}}"
        f".b u{{margin-left:auto;font-size:32px;text-decoration:none;color:{rgb(GOLD)}}}"])
    pics = {k: f"data:image/webp;base64,{b64(IMG / f)}" for k, f in
            (("d", "dr-sajal-kamat-900.webp"), ("e", "emblem-400.webp"))}
    # Largest title that takes at most three lines, does not spill sideways, and leaves room for the label.
    fit = ("document.fonts.ready.then(()=>{document.querySelectorAll('.c').forEach(c=>{const h=c.querySelector('h1'),l=c.querySelector('.l'),"
           "t=c.querySelector('.t');let s=104;for(;s>40;s-=2){h.style.fontSize=s+'px';"
           f"if(h.scrollWidth<=t.clientWidth&&h.offsetHeight<=s*1.24*3+4&&h.offsetHeight+l.offsetHeight<={TOP - 90})break}}"
           "for(let n=34;l.offsetWidth>t.clientWidth&&n>21;n--)l.style.fontSize=n+'px'})})")
    keep = lambda t: re.sub(r"(व्हिटॅमिन D|टाइप 1|PMOS साठी|\([^)]*\))", r"<span>\1</span>", html.escape(t))
    with tempfile.TemporaryDirectory() as tmp:
        for i in range(0, len(cards), 10):
            part = cards[i:i + 10]
            body = "".join(
                f'<div class="c"><div class="t"><p class="l">{html.escape(label)}</p><h1>{keep(h1)}</h1></div>'
                f'<div class="p"><img class="{k}" src="{pics[k]}"></div>'
                f'<div class="b">{name}<i>{role}</i><u>drsajalkamat.com</u></div></div>'
                for path, h1, label in part for k in ["d" if path[3:] in PHOTO else "e"])
            page, shot = Path(tmp) / "cards.html", Path(tmp) / "cards.png"
            page.write_text(f"<!doctype html><html lang=mr><meta charset=utf-8><style>{css}</style>{body}<script>{fit}</script>", "utf-8")
            shot.unlink(missing_ok=True)
            subprocess.run([find_chrome(), "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1",
                            f"--user-data-dir={tmp}/profile", "--virtual-time-budget=5000", f"--window-size={W},{H * len(part)}",
                            f"--screenshot={shot}", page.as_uri()], check=True, capture_output=True, timeout=60)
            im = Image.open(shot).convert("RGB")
            if im.size != (W, H * len(part)):
                sys.exit(f"ERROR: Chrome made a {im.size} picture")
            for n, (path, _, _) in enumerate(part):
                card = im.crop((0, H * n, W, H * (n + 1)))
                strip(ImageDraw.Draw(card), TOP)
                dest = OUT / card_name(path)
                card.save(dest, quality=90, optimize=True)
                print(f"{dest.name}: {dest.stat().st_size // 1024} KB")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    index, marathi = {}, []
    for src in sorted((ROOT / "pages").rglob("*.html")):
        text = src.read_text("utf-8")
        m = re.match(r"\s*<!--meta\s*(\{.*?\})\s*-->", text, re.S)
        if not m:
            continue
        meta = json.loads(m.group(1))
        path = meta["path"]
        if (path == "/404.html" or meta.get("noindex") or meta.get("hidden")
                or meta.get("share_card") is False):
            continue
        if path.startswith("/mr/"):
            marathi.append((path, meta["h1"], label_mr(path, text)))
        else:
            make(path, meta["h1"], label_for(path, text))
        index[path] = meta["h1"]
    make_mr(marathi)
    for old in OUT.glob("*.jpg"):
        if old.name not in {card_name(p) for p in index}:
            old.unlink()
    INDEX.write_text(json.dumps(index, ensure_ascii=False, indent=2, sort_keys=True) + "\n", "utf-8")
    print(f"{len(index)} cards")


if __name__ == "__main__":
    main()
