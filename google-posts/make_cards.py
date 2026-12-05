"""Make the 1200 x 900 picture cards for the weekly Google Business Profile posts.

Usage (from the project root):
    .venv/bin/python google-posts/make_cards.py

Writes card.png into each week's folder. Uses the site's own fonts, logo and colours,
so new cards stay consistent: add a new entry to CARDS and re-run.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent.parent
HERE = ROOT / "google-posts"
IMG = ROOT / "docs" / "assets" / "img"
FONTS = ROOT / "docs" / "assets" / "fonts"

W, H = 1200, 900
M = 80  # outer margin; key content stays well inside Google's crop
WHITE = (255, 255, 255)
SOFT = (251, 242, 247)
PINK = (236, 71, 146)
TEXT_PINK = (184, 35, 106)
PLUM = (125, 48, 130)
CHAR = (39, 39, 39)
GREY = (90, 90, 90)


def font(name: str, size: int, weight: int) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(FONTS / name), size)
    try:
        f.set_variation_by_axes([weight])
    except OSError:
        pass
    return f


def sans(size, weight=600):
    return font("montserrat-latin.woff2", size, weight)


def serif(size, weight=700):
    return font("cormorant-garamond-latin.woff2", size, weight)


def wrap(d: ImageDraw.ImageDraw, text: str, f, width: int) -> list[str]:
    lines, cur = [], ""
    for word in text.split():
        trial = (cur + " " + word).strip()
        if d.textlength(trial, font=f) <= width:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


# Each card: folder, eyebrow, title, and either "points" (bullets) or "rows" (value, label).
CARDS = [
    dict(folder="week-01-meet-the-clinic", eyebrow="Endocrinologist in Pune",
         title="Diabetes, thyroid and hormone care",
         points=["Pimpri: Monday to Saturday evenings", "Thursday: online only",
                 "Sahyadri Hospital, Deccan Gymkhana"], photo=True),
    dict(folder="week-02-hba1c-explained", eyebrow="Diabetes · Report guide",
         title="What does your HbA1c number mean?",
         rows=[("Below 5.7%", "Normal range"), ("5.7 to 6.4%", "Prediabetes"),
               ("6.5% or more", "Diabetes range*")],
         note="*A diagnosis is confirmed by a doctor, usually with a repeat test."),
    dict(folder="week-03-vitamin-d", eyebrow="Bones · Report guide",
         title="Vitamin D: more is not always better",
         rows=[("Below 20 ng/mL", "Deficient"), ("20 to 29", "Insufficient"),
               ("30 to 100", "Sufficient"), ("Above 100", "Higher than needed")],
         note="High-dose sachets or injections: follow the course your doctor prescribes."),
    dict(folder="week-04-diabetes-risk-check", eyebrow="New Year health check",
         title="Your diabetes risk in 2 minutes",
         points=["4 questions: age, waist, activity, family history", "Indian Diabetes Risk Score",
                 "Calculated in your browser: nothing is stored"]),
    dict(folder="week-05-thyroid-report", eyebrow="January · Thyroid Awareness Month",
         title="Understanding your thyroid report",
         rows=[("TSH", "Usually the first test"), ("Free T4", "The main thyroid hormone"),
               ("Anti-TPO", "Sign of autoimmune thyroid disease")],
         note="Biotin supplements can give falsely abnormal results."),
    dict(folder="week-06-sankranti-sweets", eyebrow="Makar Sankranti · Diabetes",
         title="Til-gul ghya, god god bola!",
         points=["Jaggery raises sugar like sugar: keep portions small", "Have sweets with a meal",
                 "Take your medicines and insulin as usual", "On insulin? Carry quick glucose"]),
    dict(folder="week-07-childrens-growth", eyebrow="Children & Teens",
         title="Is your child growing well?",
         points=["Shorter than classmates, with the gap widening",
                 "Signs of puberty before 8 (girls) or 9 (boys)",
                 "No signs of puberty by the early teens"]),
    dict(folder="week-08-waist-size", eyebrow="Asian Indian cut-offs",
         title="A normal weight does not always mean a healthy waist",
         rows=[("80 cm", "Waist limit for women"), ("90 cm", "Waist limit for men"),
               ("BMI 23+", "Overweight range")]),
    dict(folder="week-09-pmos-new-name", eyebrow="Women's hormones",
         title="PCOS has a new name: PMOS",
         points=["Polyendocrine Metabolic Ovarian Syndrome",
                 "Same condition: diagnosis and treatment are unchanged",
                 "Linked to hormones and metabolism, not just the ovaries"]),
    dict(folder="week-10-exams-type-1", eyebrow="Type 1 diabetes · Exam-day checklist",
         title="Board exams with type 1 diabetes",
         points=["Never skip insulin", "Check sugar before the exam",
                 "Carry glucose, a snack, water and your meter",
                 "Ask the exam centre in advance"]),
    dict(folder="week-11-cholesterol", eyebrow="Heart health · Report guide",
         title="Cholesterol: your target is personal",
         rows=[("LDL", "The main target of treatment"), ("HDL", "Higher is generally better"),
               ("Triglycerides", "Often high in diabetes")]),
    dict(folder="week-12-first-visit", eyebrow="Before your visit",
         title="Your first visit: what to bring",
         points=["Previous reports and prescriptions", "Current medicines, or the strips",
                 "Home sugar or blood pressure readings", "For children: height and weight records"]),
]


def seg_width(d, text, tf, df):
    """Width of a title that mixes serif letters with sans (lining) digits."""
    return sum(d.textlength(t, font=df if t.isdigit() else tf) for t in split_digits(text))


def split_digits(text):
    out, cur = [], ""
    for ch in text:
        if cur and ch.isdigit() != cur[-1].isdigit():
            out.append(cur)
            cur = ""
        cur += ch
    return out + ([cur] if cur else [])


def wrap_mixed(d, text, tf, df, width):
    lines, cur = [], ""
    for word in text.split():
        trial = (cur + " " + word).strip()
        if seg_width(d, trial, tf, df) <= width:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    return lines + ([cur] if cur else [])


def draw_mixed(d, x, baseline, text, tf, df, fill):
    for t in split_digits(text):
        f = df if t.isdigit() else tf
        d.text((x, baseline), t, font=f, fill=fill, anchor="ls")
        x += d.textlength(t, font=f)


def content(card: dict, text_w: int) -> Image.Image:
    """Eyebrow, title, points or rows and note, drawn on a transparent layer."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    y = 0
    d.text((M, y), card["eyebrow"].upper(), font=sans(26, 700), fill=TEXT_PINK)
    y += 58
    tf, df = serif(84, 700), sans(66, 600)
    for line in wrap_mixed(d, card["title"], tf, df, text_w):
        draw_mixed(d, M, y + 66, line, tf, df, PLUM)
        y += 90
    y += 30

    if "rows" in card:
        rows = card["rows"]
        vf, lf = sans(36, 700), sans(32, 500)
        vw = max(d.textlength(v, font=vf) for v, _ in rows) + 48
        rh = 72 if len(rows) > 3 else 90
        for i, (v, label) in enumerate(rows):
            top = y + i * rh
            mid = top + (rh - 14) / 2
            d.rounded_rectangle([M, top, W - M, top + rh - 14], radius=14, fill=SOFT)
            d.text((M + 28, mid), v, font=vf, fill=TEXT_PINK, anchor="lm")
            d.text((M + 28 + vw, mid), label, font=lf, fill=CHAR, anchor="lm")
        y += len(rows) * rh + 6
    else:
        pf = sans(36, 500)
        for pt in card["points"]:
            d.ellipse([M + 2, y + 16, M + 20, y + 34], fill=PINK)
            for line in wrap(d, pt, pf, text_w - 50):
                d.text((M + 44, y), line, font=pf, fill=CHAR)
                y += 50
            y += 18
        y -= 18

    if card.get("note"):
        y += 14
        nf = sans(26, 500)
        for line in wrap(d, card["note"], nf, W - 2 * M):
            d.text((M, y), line, font=nf, fill=GREY)
            y += 36
    return layer.crop((0, 0, W, y)), y


def make(card: dict) -> Image.Image:
    im = Image.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(im)

    # left accent bar and footer band
    d.rectangle([0, 0, 14, H], fill=PINK)
    foot = 96
    d.rectangle([0, H - foot, W, H], fill=PLUM)
    d.text((M, H - foot / 2), "drsajalkamat.com", font=sans(34, 700), fill=WHITE, anchor="lm")
    d.text((W - M, H - foot / 2), "Pimpri  ·  Deccan Gymkhana  ·  Thursday online",
           font=sans(24, 500), fill=WHITE, anchor="rm")

    # logo
    logo = Image.open(IMG / "logo-header.webp").convert("RGB")
    lh = 78
    logo = logo.resize((round(logo.width * lh / logo.height), lh), Image.LANCZOS)
    im.paste(logo, (M, 52))

    photo = card.get("photo")
    text_w = (W - 2 * M) - (390 if photo else 0)
    layer, h = content(card, text_w)
    top, bottom = 160, H - foot - 30
    if h > bottom - top:
        raise SystemExit(f"{card['folder']}: content overflows by {h - (bottom - top)}px")
    y0 = top + (bottom - top - h) // 2
    im.paste(layer, (0, y0), layer)

    if photo:
        p = Image.open(IMG / "dr-sajal-kamat-600.webp").convert("RGB")
        size = 340
        p = ImageOps.fit(p, (size, size), Image.LANCZOS)
        mask = Image.new("L", (size, size), 0)
        ImageDraw.Draw(mask).ellipse([0, 0, size, size], fill=255)
        px, py = W - M - size, top + (bottom - top - size) // 2
        d.ellipse([px - 10, py - 10, px + size + 10, py + size + 10], fill=SOFT, outline=PINK, width=4)
        im.paste(p, (px, py), mask)
    return im


if __name__ == "__main__":
    for c in CARDS:
        out = HERE / c["folder"] / "card.png"
        make(c).save(out, optimize=True)
        print(out.relative_to(ROOT))
