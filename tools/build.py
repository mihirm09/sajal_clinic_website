"""Build the static website into docs/ (the folder GitHub Pages publishes).

    python3 tools/build.py

Standard library only. Reads:
  site.json         all facts (phone, WhatsApp, addresses, registration, ...)
  pages/**/*.html   page bodies, each starting with  <!--meta { JSON } -->
Writes (generated, committed):
  docs/**/index.html, docs/404.html, docs/sitemap.xml, docs/robots.txt,
  docs/site.webmanifest, docs/CNAME (when the domain is known), docs/.nojekyll

DRAFT MODE: while site.json still has [[placeholders]] or 'to_confirm' items, every page gets
<meta name="robots" content="noindex"> and a visible draft banner, so Google never indexes an
unfinished site. The build prints what is still missing.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import html
import json
import re
import sys
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
PAGES = ROOT / "pages"
DOCS = ROOT / "docs"
MANIFEST = DOCS / ".build-manifest"
PH_RE = re.compile(r"\[\[(.+?)\]\]")
META_RE = re.compile(r"\A\s*<!--meta\s*(\{.*?\})\s*-->\s*", re.S)
TOKEN_RE = re.compile(r"\{\{\s*([a-z0-9_]+)\s*\}\}")
PENDING_BASE = "https://domain-pending.invalid"
DAYS = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]
DAY_NAMES = {"Mo": "Mon", "Tu": "Tue", "We": "Wed", "Th": "Thu", "Fr": "Fri", "Sa": "Sat", "Su": "Sun"}
DAY_SCHEMA = {"Mo": "Monday", "Tu": "Tuesday", "We": "Wednesday", "Th": "Thursday",
              "Fr": "Friday", "Sa": "Saturday", "Su": "Sunday"}
# Fonts are self-hosted in docs/assets/fonts (Latin subset, variable weight; SIL Open Font License).
FONT_FILES = ("montserrat-latin.woff2", "cormorant-garamond-latin.woff2")


# ---------------------------------------------------------------- helpers
def is_ph(v) -> bool:
    return isinstance(v, str) and bool(PH_RE.search(v))


def filled(v) -> bool:
    return isinstance(v, str) and v.strip() != "" and not is_ph(v)


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def T(s: str) -> str:
    """Escape text; render [[placeholders]] as highlighted marks."""
    out = esc(s)
    return PH_RE.sub(lambda m: f'<mark class="ph" title="To be filled in">{m.group(1)}</mark>', out)


def digits10(num: str) -> str:
    d = re.sub(r"\D", "", num or "")
    if len(d) == 12 and d.startswith("91"):
        d = d[2:]
    if len(d) == 11 and d.startswith("0"):
        d = d[1:]
    return d if len(d) == 10 else ""


def phone_display(num: str) -> str:
    d = digits10(num)
    return f"+91 {d[:5]} {d[5:]}" if d else num


def fmt_time(t: str) -> str:
    h, m = (int(x) for x in t.split(":"))
    suffix = "am" if h < 12 else "pm"
    h12 = h % 12 or 12
    return f"{h12}:{m:02d} {suffix}" if m else f"{h12} {suffix}"


def fmt_days(days: list) -> str:
    idx = sorted(DAYS.index(d) for d in days)
    runs, start, prev = [], idx[0], idx[0]
    for i in idx[1:] + [None]:
        if i is not None and i == prev + 1:
            prev = i
            continue
        a, b = DAY_NAMES[DAYS[start]], DAY_NAMES[DAYS[prev]]
        runs.append(a if start == prev else (f"{a}, {b}" if prev == start + 1 else f"{a}–{b}"))
        if i is not None:
            start = prev = i
    return ", ".join(runs)


def strip_tags(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s))).strip()


def clean(obj):
    """Drop empty / placeholder values from JSON-LD."""
    if isinstance(obj, dict):
        out = {k: clean(v) for k, v in obj.items()}
        return {k: v for k, v in out.items() if v not in (None, "", [], {})}
    if isinstance(obj, list):
        out = [clean(v) for v in obj]
        return [v for v in out if v not in (None, "", [], {})]
    if isinstance(obj, str) and is_ph(obj):
        return None
    return obj


def find_placeholders(obj, path="") -> list:
    found = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if not k.startswith("_") and k != "to_confirm":
                found += find_placeholders(v, f"{path}.{k}" if path else k)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            found += find_placeholders(v, f"{path}[{i}]")
    elif is_ph(obj):
        found.append((path, obj))
    return found


def file_hash(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:10]


# ---------------------------------------------------------------- icons
ICONS = {
    "whatsapp": '<svg viewBox="0 0 24 24" aria-hidden="true" class="ic"><path fill="currentColor" d="M12.04 2a9.9 9.9 0 0 0-8.5 14.98L2 22l5.17-1.5A9.9 9.9 0 1 0 12.04 2Zm0 18.13a8.2 8.2 0 0 1-4.2-1.15l-.3-.18-3.07.89.9-2.99-.2-.31a8.22 8.22 0 1 1 6.87 3.74Zm4.5-6.15c-.25-.12-1.46-.72-1.69-.8-.23-.08-.39-.12-.55.12-.16.25-.63.8-.78.96-.14.17-.29.19-.53.06a6.7 6.7 0 0 1-3.32-2.9c-.25-.43.25-.4.71-1.33.08-.16.04-.3-.02-.43-.06-.12-.55-1.33-.76-1.82-.2-.48-.4-.41-.55-.42h-.47a.9.9 0 0 0-.65.3 2.74 2.74 0 0 0-.86 2.04 4.76 4.76 0 0 0 1 2.53 10.9 10.9 0 0 0 4.18 3.69c1.55.67 2.16.73 2.94.61.47-.07 1.46-.6 1.66-1.17.2-.58.2-1.07.15-1.17-.07-.11-.23-.17-.47-.29Z"/></svg>',
    "phone": '<svg viewBox="0 0 24 24" aria-hidden="true" class="ic"><path fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M22 16.9v3a2 2 0 0 1-2.2 2 19.8 19.8 0 0 1-8.6-3.1 19.5 19.5 0 0 1-6-6A19.8 19.8 0 0 1 2.1 4.2 2 2 0 0 1 4.1 2h3a2 2 0 0 1 2 1.7c.1.9.4 1.8.7 2.7a2 2 0 0 1-.5 2.1L8 9.8a16 16 0 0 0 6 6l1.3-1.3a2 2 0 0 1 2.1-.4c.9.3 1.8.6 2.7.7a2 2 0 0 1 1.7 2Z"/></svg>',
    "pin": '<svg viewBox="0 0 24 24" aria-hidden="true" class="ic"><path fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M20 10c0 6-8 12-8 12S4 16 4 10a8 8 0 1 1 16 0Z"/><circle cx="12" cy="10" r="3" fill="none" stroke="currentColor" stroke-width="2"/></svg>',
    "alert": '<svg viewBox="0 0 24 24" aria-hidden="true" class="ic"><path d="M10.3 3.9 2.4 17.6A2 2 0 0 0 4.1 20.6h15.8a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0Z" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/><path d="M12 9v4.5M12 17h.01" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"/></svg>',
    "clock": '<svg viewBox="0 0 24 24" aria-hidden="true" class="ic"><circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" stroke-width="2"/><path d="M12 7v5l3 2" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>',
    "star": '<svg viewBox="0 0 24 24" aria-hidden="true" class="ic"><path fill="currentColor" d="m12 2 3.1 6.3 6.9 1-5 4.9 1.2 6.8L12 17.8 5.8 21l1.2-6.8-5-4.9 6.9-1Z"/></svg>',
    "arrow": '<svg viewBox="0 0 24 24" aria-hidden="true" class="ic"><path d="M5 12h14M13 6l6 6-6 6" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    "menu": '<svg viewBox="0 0 24 24" aria-hidden="true" class="ic"><path d="M4 6h16M4 12h16M4 18h16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>',
    "id": '<svg viewBox="0 0 24 24" aria-hidden="true" class="ic"><rect x="3" y="5" width="18" height="14" rx="2" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="9" cy="11" r="2" fill="none" stroke="currentColor" stroke-width="2"/><path d="M14 10h4M14 14h4M6 16c.6-1.2 1.7-2 3-2s2.4.8 3 2" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>',
    "hospital": '<svg viewBox="0 0 24 24" aria-hidden="true" class="ic"><path d="M4 21V5a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v16M2 21h20M12 7v6M9 10h6M10 21v-4h4v4" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    # condition icons (simple line drawings)
    "c-drop": '<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M16 4s-9 10-9 16a9 9 0 0 0 18 0c0-6-9-16-9-16Z" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linejoin="round"/><path d="M12 21a4 4 0 0 0 4 4" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/></svg>',
    "c-thyroid": '<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M15 12c-1-4-4-6-6-5s-3 6-2 11 3 8 6 7 3-6 2-9Zm2 0c1-4 4-6 6-5s3 6 2 11-3 8-6 7-3-6-2-9Z" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linejoin="round"/><path d="M14 17h4" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/></svg>',
    "c-female": '<svg viewBox="0 0 32 32" aria-hidden="true"><circle cx="16" cy="12" r="7" fill="none" stroke="currentColor" stroke-width="2.2"/><path d="M16 19v10M12 25h8" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/></svg>',
    "c-scale": '<svg viewBox="0 0 32 32" aria-hidden="true"><rect x="5" y="5" width="22" height="22" rx="5" fill="none" stroke="currentColor" stroke-width="2.2"/><path d="M10 13a8 8 0 0 1 12 0l-4 3a3 3 0 0 0-4 0Z" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linejoin="round"/></svg>',
    "c-bone": '<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M11 21 21 11m-10 10a3 3 0 1 1-4.2-1.2A3 3 0 1 1 11 21Zm10-10a3 3 0 1 1 4.2 1.2A3 3 0 1 1 21 11Z" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    "c-pituitary": '<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M8 14a8 8 0 0 1 16 0c0 3-2 4-4 5h-8c-2-1-4-2-4-5Z" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linejoin="round"/><path d="M16 19v4" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/><circle cx="16" cy="26" r="2.5" fill="none" stroke="currentColor" stroke-width="2.2"/></svg>',
    "c-growth": '<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M6 27h20M10 27V17M16 27V11M22 27V5" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/></svg>',
    "c-child": '<svg viewBox="0 0 32 32" aria-hidden="true"><circle cx="11" cy="7" r="3.2" fill="none" stroke="currentColor" stroke-width="2.2"/><path d="M5.5 27V17a5.5 5.5 0 0 1 11 0v10" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/><circle cx="23" cy="13.5" r="2.6" fill="none" stroke="currentColor" stroke-width="2.2"/><path d="M19 27v-5.5a4 4 0 0 1 8 0V27" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    "c-gender": '<svg viewBox="0 0 32 32" aria-hidden="true"><circle cx="16" cy="15" r="5.5" fill="none" stroke="currentColor" stroke-width="2.2"/><path d="M16 20.5V29M12.5 25.5h7M20 11l6-6m0 0h-4.5M26 5v4.5M12 11 6 5m0 0h4.5M6 5v4.5M7.8 9.8l2.4-2.4" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    "c-pregnancy": '<svg viewBox="0 0 32 32" aria-hidden="true"><circle cx="14" cy="6" r="3" fill="none" stroke="currentColor" stroke-width="2.2"/><path d="M12 11.5c-2 1.5-2.5 4-2 6.5l1 3.5V29M16 11.5c1 1.5 1.2 3 1.2 4.5 3.8.6 6 3 6 5.8 0 2.5-2.2 4.2-5.2 4.2H16V29" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    "c-menopause": '<svg viewBox="0 0 32 32" aria-hidden="true"><circle cx="16" cy="16" r="5.5" fill="none" stroke="currentColor" stroke-width="2.2"/><path d="M16 4v3.5M16 24.5V28M4 16h3.5M24.5 16H28M7.5 7.5l2.5 2.5M22 22l2.5 2.5M7.5 24.5 10 22M22 10l2.5-2.5" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/></svg>',
    "c-sensor": '<svg viewBox="0 0 32 32" aria-hidden="true"><circle cx="13" cy="18" r="8" fill="none" stroke="currentColor" stroke-width="2.2"/><circle cx="13" cy="18" r="3" fill="none" stroke="currentColor" stroke-width="2.2"/><path d="M21 6.5a6 6 0 0 1 4.5 4.5M21.5 2.5a10 10 0 0 1 8 8" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/></svg>',
    "c-hormones": '<svg viewBox="0 0 32 32" aria-hidden="true"><circle cx="12" cy="18" r="6" fill="none" stroke="currentColor" stroke-width="2.2"/><path d="M16.5 13.5 26 4m0 0h-6m6 0v6" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/><path d="M12 24v5M9.5 27h5" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/></svg>',
}


# ---------------------------------------------------------------- site model
class Site:
    def __init__(self, data: dict):
        self.d = data
        self.placeholders = find_placeholders(data)
        self.to_confirm = [c for c in data.get("to_confirm", []) if c.strip()]
        self.draft = bool(self.placeholders or self.to_confirm)
        self.domain_known = filled(data["base_url"])
        self.base = data["base_url"].rstrip("/") if self.domain_known else PENDING_BASE
        self.today = dt.date.today()
        wa = digits10(data["whatsapp_number"])
        self.wa_href = (f"https://wa.me/91{wa}?text={quote(data['whatsapp_message'])}" if wa else "#whatsapp-number-pending")
        ph = digits10(data["phone"])
        self.tel_href = f"tel:+91{ph}" if ph else "#phone-pending"
        self.phone_disp = phone_display(data["phone"])
        self.pages: list = []

    def abs(self, path: str) -> str:
        return self.base + path

    def g(self, key):
        return self.d.get(key, "")


def load_pages(site: Site) -> list:
    pages = []
    for f in sorted(PAGES.rglob("*.html")):
        if "_partials" in f.parts:
            continue
        raw = f.read_text(encoding="utf-8")
        m = META_RE.match(raw)
        if not m:
            sys.exit(f"ERROR: {f.relative_to(ROOT)} has no <!--meta {{...}} --> header")
        meta = json.loads(m.group(1))
        meta["_body"] = raw[m.end():]
        meta["_src"] = f
        for k in ("path", "title", "description", "h1"):
            if k not in meta:
                sys.exit(f"ERROR: {f.relative_to(ROOT)} meta is missing '{k}'")
        pages.append(meta)
    pages.sort(key=lambda p: (p.get("order", 50), p["path"]))
    return pages


def page_by_path(site: Site, path: str):
    return next((p for p in site.pages if p["path"] == path), None)


def condition_pages(site: Site) -> list:
    """Published condition pages. A page with "hidden": true is built but kept out of tiles, footer and JSON-LD."""
    return [p for p in site.pages if "condition" in p and not p.get("hidden")]


def reviewed_on(site: Site, page: dict) -> str:
    """Per-page "reviewed_on" (may be "") overrides the site-wide content_reviewed_on."""
    return page["reviewed_on"] if "reviewed_on" in page else site.d.get("content_reviewed_on", "")


# ---------------------------------------------------------------- blocks

def hospital_reception(site: "Site") -> str:
    rp = next((l.get("reception_phone", "") for l in site.d["locations"] if l.get("reception_phone")), "")
    return f'<a href="tel:+{re.sub(r"[^0-9]", "", rp)}">{esc(rp)}</a>' if filled(rp) else T("[[HOSPITAL RECEPTION NUMBER]]")

def wa_link(site: Site, page: dict) -> str:
    """wa.me link with a pre-filled message; pages with "wa_topic" get a topic-specific message."""
    wa = digits10(site.d["whatsapp_number"])
    if not wa:
        return "#whatsapp-number-pending"
    msg = site.d["whatsapp_message"]
    if page.get("wa_topic") and site.d.get("whatsapp_message_topic"):
        msg = site.d["whatsapp_message_topic"].replace("{topic}", page["wa_topic"])
    return f"https://wa.me/91{wa}?text={quote(msg)}"


def action_bar(site: Site) -> str:
    """Phone-only bar fixed to the bottom of the screen: Call, WhatsApp, Directions (Pimpri clinic)."""
    pim = site.d["locations"][0]
    return f"""<nav class="action-bar" aria-label="Quick contact">
  <a href="{esc(site.tel_href)}">{ICONS["phone"]}<span>Call</span></a>
  <a class="ab-wa" href="{esc(site.wa_href)}" target="_blank" rel="noopener">{ICONS["whatsapp"]}<span>WhatsApp</span></a>
  <a href="{esc(maps_link(pim))}" target="_blank" rel="noopener">{ICONS["pin"]}<span>Directions</span></a>
</nav>"""


def today_hours(site: Site) -> str:
    """Home hero line filled in by site.js with today's Pimpri timings (calculated in India time on the visitor's device)."""
    pim = site.d["locations"][0]
    hours = [{"days": h["days"], "opens": h["opens"], "closes": h["closes"], "label": h.get("label", "")} for h in pim.get("hours", [])]
    if not hours:
        return ""
    return (f'<p class="today" data-hours="{esc(json.dumps(hours, separators=(",", ":")))}" hidden>'
            f'{ICONS["clock"]}<span></span></p>')


def trust_reviews(site: Site) -> str:
    url = site.d["google_reviews_url"]
    if not filled(url):
        return ""
    return (f'<li>{ICONS["star"]}<span><strong>Google reviews</strong>'
            f'<a href="{esc(url)}" target="_blank" rel="noopener">Read what patients say {ICONS["arrow"]}</a></span></li>')


def btn_whatsapp(site: Site, label="Chat on WhatsApp", extra="") -> str:
    return (f'<a class="btn btn-wa {extra}" href="{esc(site.wa_href)}" target="_blank" rel="noopener">'
            f'{ICONS["whatsapp"]}<span>{esc(label)}</span></a>')


def btn_call(site: Site, label=None, extra="") -> str:
    label = label or f"Call {site.phone_disp}"
    return f'<a class="btn btn-outline {extra}" href="{esc(site.tel_href)}">{ICONS["phone"]}<span>{T(label)}</span></a>'


def cta_buttons(site: Site) -> str:
    return f'<div class="cta-row">{btn_whatsapp(site)}{btn_call(site)}</div>'


def hours_html(loc: dict) -> str:
    rows, seen = "", set()
    for h in loc.get("hours", []):
        seen.update(h["days"])
        times = f'{fmt_time(h["opens"])} – {fmt_time(h["closes"])}'
        label = f'<em>{T(h["label"])}</em>' if h.get("label") else ""
        rows += f'<li><span>{esc(fmt_days(h["days"]))}</span><span>{esc(times)}{label}</span></li>'
    closed = [d for d in DAYS if d not in seen]
    if rows and closed:
        rows += f'<li class="closed"><span>{esc(fmt_days(closed))}</span><span>Closed</span></li>'
    out = f'<ul class="hours">{rows}</ul>' if rows else ""
    if loc.get("hours_note"):
        out += f'<p class="note">{T(loc["hours_note"])}</p>'
    return out


def address_lines(loc: dict) -> str:
    l1 = T(loc["street"])
    l2 = T(f'{loc["locality"]}, {loc["city"]} {loc["postal_code"]}'.strip())
    return f"{l1}<br>{l2}, {T(loc['region'])}"


def maps_link(loc: dict) -> str:
    return loc.get("maps_url") or ("https://www.google.com/maps/search/?api=1&query=" + quote(loc["maps_query"]))


def locations_cards(site: Site) -> str:
    cards = ""
    for loc in site.d["locations"]:
        icon = ICONS["hospital"] if loc["id"] != "pimpri" else ICONS["pin"]
        cards += f"""
<article class="card loc-card">
  <p class="eyebrow">{icon}{T(loc["kind"])}</p>
  <h3>{T(loc["name"])}</h3>
  <p class="addr">{address_lines(loc)}</p>
  {hours_html(loc)}
  <p class="card-links"><a href="{esc(maps_link(loc))}" target="_blank" rel="noopener">Get directions {ICONS["arrow"]}</a></p>
</article>"""
    return f'<div class="grid grid-2">{cards}</div>'


def locations_full(site: Site) -> str:
    out = ""
    for loc in site.d["locations"]:
        phone = loc.get("phone") or site.d["phone"]
        tel = digits10(phone)
        rp = loc.get("reception_phone", "")
        reception = (f'Hospital reception: <a href="tel:+{re.sub(r"[^0-9]", "", rp)}">{esc(rp)}</a>' if filled(rp) else "")
        embed = "https://www.google.com/maps?q=" + quote(loc["maps_query"]) + "&output=embed"
        site_link = (f'<p><a href="{esc(loc["url"])}" target="_blank" rel="noopener">View profile on the hospital website {ICONS["arrow"]}</a></p>'
                     if filled(loc.get("url", "")) else (f'<p class="note">{T(loc["url"])}</p>' if is_ph(loc.get("url", "")) else ""))
        out += f"""
<section class="loc-full" id="{esc(loc["id"])}" aria-labelledby="h-{esc(loc["id"])}">
  <div class="loc-info">
    <p class="eyebrow">{T(loc["kind"])}</p>
    <h2 id="h-{esc(loc["id"])}">{T(loc["name"])}</h2>
    <p class="addr">{ICONS["pin"]}<span>{address_lines(loc)}</span></p>
    <p class="addr">{ICONS["phone"]}<span>{reception or f'<a href="tel:+91{tel}">{esc(phone_display(phone))}</a>'}</span></p>
    <div class="addr">{ICONS["clock"]}<div>{hours_html(loc) or '<p class="note">Please call to confirm timings.</p>'}</div></div>
    {site_link}
    <div class="cta-row">{btn_whatsapp(site, "WhatsApp") if loc.get("show_whatsapp", True) else ""}<a class="btn btn-outline" href="{esc(maps_link(loc))}" target="_blank" rel="noopener">{ICONS["pin"]}<span>Directions</span></a></div>
  </div>
  <div class="map" data-map-src="{esc(embed)}" data-map-title="Map: {esc(loc["name"])}">
    <div class="map-ph">
      <p>{ICONS["pin"]} Map of {T(loc["locality"])}, {T(loc["city"])}</p>
      <button type="button" class="btn btn-outline btn-sm map-load">Show map</button>
      <p class="note">Loads Google Maps.</p>
    </div>
  </div>
</section>"""
    return out


def conditions_grid(site: Site, exclude: str = "", only: list = None) -> str:
    items = ""
    for p in condition_pages(site):
        c = p["condition"]
        slug = p["path"].strip("/").split("/")[-1]
        if p["path"] == exclude or (only is not None and slug not in only):
            continue
        feat = c.get("featured", "")
        cls = "card cond-card featured" if feat else "card cond-card"
        badge = f'<span class="badge">{esc(feat)}</span>' if feat else ""
        items += f"""
<a class="{cls}" href="{esc(p["path"])}">
  <span class="cond-head"><span class="cond-ic">{ICONS.get(c.get("icon", ""), "")}</span>{badge}</span>
  <h3>{esc(c["card_title"])}</h3>
  <p>{esc(c["card_text"])}</p>
  <span class="more">Learn more {ICONS["arrow"]}</span>
</a>"""
    return f'<div class="grid grid-cond">{items}</div>'


def reviews_block(site: Site) -> str:
    url = site.d["google_reviews_url"]
    rating, count = site.d.get("google_rating", ""), site.d.get("google_review_count", "")
    stat = ""
    if filled(rating):
        stat = f'<p class="rating">{ICONS["star"]}<strong>{esc(rating)}</strong><span> / 5'
        stat += f' · {esc(count)} Google reviews' if filled(count) else ""
        stat += "</span></p>"
    href = esc(url) if filled(url) else "#google-reviews-link-pending"
    pending = f'<p class="note">{T(url)}</p>' if is_ph(url) else ""
    return f"""
<div class="reviews">
  {stat}
  <p>Patients have shared their experiences on Google. Read them in their own words on our Google Business Profile.</p>
  <a class="btn btn-primary" href="{href}" target="_blank" rel="noopener">{ICONS["star"]}<span>Read reviews on Google</span></a>
  {pending}
</div>"""


def ul(items: list) -> str:
    return "<ul class=\"ticks\">" + "".join(f"<li>{T(i)}</li>" for i in items) + "</ul>"


def join_and(items: list) -> str:
    """'A', 'A and B', 'A, B and C'."""
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def edu_line(e: dict) -> str:
    """List form: 'MD (Medicine) — KLE's ..., Belagavi, Karnataka — 2016'."""
    deg = f'{e["degree"]} ({e["subject"]})' if e.get("subject") else e["degree"]
    place = ", ".join(x for x in (e["institution"], e.get("city", ""), e.get("state", "")) if x)
    return " — ".join(x for x in (deg, place, str(e.get("year", ""))) if x)


def exp_line(e: dict) -> str:
    """List form: 'Consultant Physician, KLE Hospital, Yellur, Belagavi, Karnataka'."""
    return ", ".join(x for x in (e["role"], e["institution"], e.get("area", ""), e.get("city", ""), e.get("state", "")) if x)


def about_training(site: Site) -> str:
    """About intro sentence(s) built from about.education and about.experience in site.json."""
    a = site.d.get("about", {})
    out = []
    pg = [e for e in a.get("education", []) if isinstance(e, dict) and e.get("subject")]
    if pg:
        def deg(e):
            art = "an" if e["degree"][:1].upper() in "AEFHILMNORSX" else "a"
            return f'{art} {e["degree"]} in {e["subject"]} from {e["institution"]}, {e["city"]}'
        out.append("Training includes " + ", and ".join(deg(e) for e in pg) + ".")
    past = [e for e in a.get("experience", []) if isinstance(e, dict) and not e.get("current")]
    if past:
        groups: dict = {}
        for e in past:  # group by role, keeping first-seen order
            where = e.get("area") if e.get("city") == "Pune" and e.get("area") else e.get("city", "")
            groups.setdefault(e["role"], []).append(f'{e["institution"]}, {where}' if where else e["institution"])
        parts = [f"{role} at {join_and(places)}" for role, places in groups.items()]
        out.append("Earlier roles include " + ", and ".join(parts) + ".")
    teaching = [t for t in a.get("teaching", []) if isinstance(t, dict)]
    if teaching:
        t = teaching[0]
        extra = ", and has published research papers and book chapters" if a.get("publications") else ""
        since = f', since {t["since"]}' if t.get("since") else ""
        verb = "has also been" if t.get("since") else "is also"
        out.append(f'{site.d["doctor_name"]} {verb} {t["role"]} in the Department of {t["department"]} at {t["institution"]}, {t["city"]}{since}{extra}.')
    return T(" ".join(out))


def publications_html(site: Site) -> str:
    """About page list of papers and book chapters from about.publications (newest first)."""
    items = ""
    for pub in sorted(site.d.get("about", {}).get("publications", []), key=lambda x: x.get("year", ""), reverse=True):
        kind = "Book chapter" if pub.get("type") == "chapter" else "Journal article"
        venue = f'<em>{T(pub["venue"])}</em>' + (" (book)" if pub.get("type") == "chapter" else "")
        link = (f' <a href="https://doi.org/{esc(pub["doi"])}" target="_blank" rel="noopener">Read article {ICONS["arrow"]}</a>'
                if pub.get("doi") else "")
        items += (f'<li><span class="pub-kind">{kind} · {esc(pub.get("year", ""))}</span>'
                  f'<span class="pub-title">{T(pub["title"])}</span><span class="pub-venue">{venue}{link}</span></li>')
    return f'<ul class="pubs">{items}</ul>' if items else ""


def registration_line(site: Site, sep: str = ": ") -> str:
    return (f'{T(site.d["registration_council"])}{sep}Reg. No. {T(site.d["registration_number"])}')


def gst_app_privacy(site: Site) -> str:
    if not site.d.get("privacy_include_gst_app"):
        return ""
    src = ROOT / "pages" / "_partials" / "privacy_gst_app.html"
    return src.read_text(encoding="utf-8") if src.exists() else ""


def build_tokens(site: Site, page: dict) -> dict:
    d, a = site.d, site.d.get("about", {})
    return {
        "brand": T(d["brand"]), "brand_short": T(d["brand_short"]), "tagline": T(d["tagline"]),
        "doctor_name": T(d["doctor_name"]), "doctor_title": T(d["doctor_title"]),
        "qualifications": T(d["qualifications"]),
        "registration_number": T(d["registration_number"]), "registration_council": T(d["registration_council"]),
        "registration_line": registration_line(site), "registration_line_br": registration_line(site, "<br>"),
        "phone_display": esc(site.phone_disp), "phone_link": f'<a href="{esc(site.tel_href)}">{esc(site.phone_disp)}</a>', "tel_href": esc(site.tel_href), "wa_href": esc(site.wa_href),
        "experience_years": T(a.get("experience_years", "")), "languages": T(a.get("languages", "")),
        "about_education": ul([edu_line(e) if isinstance(e, dict) else e for e in a.get("education", [])]),
        "about_experience": ul([exp_line(e) if isinstance(e, dict) else e for e in a.get("experience", [])]),
        "about_training": about_training(site),
        "about_teaching": ul([f'{t["role"]}, Department of {t["department"]}, {t["institution"]}, {t["city"]}' + (f' (since {t["since"]})' if t.get("since") else "") if isinstance(t, dict) else t for t in a.get("teaching", [])]), "about_research": ul(a.get("research", [])),
        "about_publications": publications_html(site),
        "about_memberships": ul(a.get("memberships", [])),
        "btn_whatsapp": btn_whatsapp(site), "btn_call": btn_call(site), "cta_buttons": cta_buttons(site),
        "conditions_grid": conditions_grid(site), "locations_cards": locations_cards(site),
        "locations_full": locations_full(site), "reviews_block": reviews_block(site),
        "privacy_gst_app": gst_app_privacy(site),
        "today_hours": today_hours(site), "trust_reviews": trust_reviews(site),
        "hospital_reception": hospital_reception(site),
        "updated_date": site.today.strftime("%d %B %Y").lstrip("0"),
        "year": str(site.today.year),
        **{"icon_" + k.replace("-", "_"): v for k, v in ICONS.items()},
        "email_line": (f'<a href="mailto:{esc(d["email"])}">{esc(d["email"])}</a>' if filled(d.get("email", "")) else "via WhatsApp or phone"),
    }


def render_tokens(text: str, tokens: dict, src: Path) -> str:
    def sub(m):
        k = m.group(1)
        if k not in tokens:
            sys.exit(f"ERROR: unknown token {{{{{k}}}}} in {src.relative_to(ROOT)}")
        return tokens[k]
    return TOKEN_RE.sub(sub, text)


# ---------------------------------------------------------------- structured data
def physician_ld(site: Site) -> dict:
    d = site.d
    pim = d["locations"][0]
    hosp = d["locations"][1] if len(d["locations"]) > 1 else None

    def addr(loc):
        return {"@type": "PostalAddress", "streetAddress": loc["street"], "addressLocality": loc["locality"] + ", " + loc["city"],
                "postalCode": loc["postal_code"], "addressRegion": loc["region"], "addressCountry": "IN"}

    hours = [{"@type": "OpeningHoursSpecification", "dayOfWeek": [DAY_SCHEMA[x] for x in h["days"]],
              "opens": h["opens"], "closes": h["closes"]} for h in pim.get("hours", []) if not h.get("online")]
    tel = digits10(d["phone"])
    return clean({
        "@context": "https://schema.org",
        "@type": "Physician",
        "@id": site.abs("/#physician"),
        "name": d["doctor_name"],
        "alternateName": d["brand"],
        "description": f"{d['doctor_name']}, {d['doctor_title']} in Pune. Diabetes, thyroid, PMOS (PCOS), obesity, bone and hormone disorders in adults, and growth, puberty, diabetes and thyroid care for children and teenagers. Clinic at Pimpri; consultations at Sahyadri Super Speciality Hospital, Deccan Gymkhana.",
        "url": site.abs("/"),
        "image": site.abs("/assets/img/og-image.jpg"),
        "logo": site.abs("/assets/img/icon-512.png"),
        "telephone": f"+91{tel}" if tel else "",
        "medicalSpecialty": "https://schema.org/Endocrine",
        "address": addr(pim),
        "openingHoursSpecification": hours,
        "areaServed": [{"@type": "City", "name": "Pune"}, {"@type": "City", "name": "Pimpri-Chinchwad"}],
        "hospitalAffiliation": ({"@type": "Hospital", "name": hosp["name"], "address": addr(hosp),
                                 "telephone": "+" + re.sub(r"[^0-9]", "", hosp.get("reception_phone", "")) if hosp.get("reception_phone") else ""} if hosp else None),
        "knowsAbout": list(dict.fromkeys(p["condition"]["name"] for p in condition_pages(site))),
        "sameAs": [u for u in [d["google_reviews_url"]] + [l.get("url", "") for l in d["locations"]] + d.get("profiles", []) if filled(u)],
    })


def breadcrumbs(site: Site, page: dict) -> list:
    path = page["path"]
    if path in ("/", "/404.html"):
        return []
    crumbs = [("Home", "/")]
    parts = [p for p in path.strip("/").split("/") if p]
    for i in range(1, len(parts) + 1):
        sub = "/" + "/".join(parts[:i]) + "/"
        pg = page_by_path(site, sub)
        if pg:
            crumbs.append((pg.get("crumb") or pg.get("nav_label") or pg["h1"], sub))
    return crumbs


def page_ld(site: Site, page: dict) -> list:
    out = []
    kind = page.get("schema")
    if kind in ("home", "about", "contact"):
        out.append(physician_ld(site))
    if kind == "home":
        out.append({"@context": "https://schema.org", "@type": "WebSite", "@id": site.abs("/#website"),
                    "name": site.d["brand"], "url": site.abs("/"), "inLanguage": "en-IN",
                    "publisher": {"@id": site.abs("/#physician")}})
    if kind == "resource":
        wp = {"@context": "https://schema.org", "@type": "MedicalWebPage", "name": page["title"], "url": site.abs(page["path"]),
              "description": page["description"], "inLanguage": "en-IN", "audience": "https://schema.org/Patient"}
        if filled(reviewed_on(site, page)):
            wp["lastReviewed"] = reviewed_on(site, page)
            wp["reviewedBy"] = {"@id": site.abs("/#physician")}
        out.append(wp)
    if "condition" in page:
        c = page["condition"]
        wp = {"@context": "https://schema.org", "@type": "MedicalWebPage", "name": page["title"],
              "url": site.abs(page["path"]), "description": page["description"], "inLanguage": "en-IN",
              "audience": "https://schema.org/Patient",
              "about": {"@type": "MedicalCondition", "name": c["name"], "alternateName": c.get("alternate_names", [])},
              "publisher": {"@id": site.abs("/#physician")}}
        if filled(reviewed_on(site, page)):
            wp["lastReviewed"] = reviewed_on(site, page)
            wp["reviewedBy"] = {"@id": site.abs("/#physician")}
        out.append(clean(wp))
    if page.get("faq"):
        out.append({"@context": "https://schema.org", "@type": "FAQPage",
                    "mainEntity": [{"@type": "Question", "name": q,
                                    "acceptedAnswer": {"@type": "Answer", "text": strip_tags(a)}} for q, a in page["faq"]]})
    bc = breadcrumbs(site, page)
    if len(bc) > 1:
        out.append({"@context": "https://schema.org", "@type": "BreadcrumbList",
                    "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": site.abs(u)}
                                        for i, (n, u) in enumerate(bc)]})
    return out


# ---------------------------------------------------------------- layout
NAV = [("Home", "/"), ("About", "/about/"), ("Areas of Care", "/conditions/"), ("Children & Teens", "/paediatric-endocrinology/"),
       ("Patient Resources", "/resources/"), ("Contact", "/contact/")]


def nav_html(site: Site, page: dict) -> str:
    items = ""
    for label, href in NAV:
        target = page_by_path(site, href)
        if target is None or target.get("noindex"):
            continue  # never link the menu to a missing or unpublished page
        cur = page["path"] == href or (href != "/" and page["path"].startswith(href))
        attr = ' aria-current="page"' if cur else ""
        items += f'<li><a href="{href}"{attr}>{label}</a></li>'
    return items


def footer_html(site: Site) -> str:
    d = site.d
    cond_links = "".join(f'<li><a href="{p["path"]}">{esc(p["condition"]["card_title"])}</a></li>' for p in condition_pages(site))
    locs = "".join(f'<li><strong>{T(l["name"])}</strong><br>{address_lines(l)}</li>' for l in d["locations"])
    gst = f'<span>GSTIN {esc(d["gstin"])}</span>' if d.get("show_gstin") else ""
    return f"""
<footer class="site-footer">
  <div class="wrap footer-grid">
    <div>
      <p class="f-brand">{T(d["brand"])}</p>
      <p>{T(d["doctor_name"])}, {T(d["doctor_title"])}<br>{T(d["qualifications"])}</p>
      <p class="reg">{ICONS["id"]}<span>{registration_line(site)}</span></p>
    </div>
    <div>
      <p class="f-h">Areas of care</p>
      <ul class="f-links">{cond_links}</ul>
      {'<p class="f-h f-h2">Patient resources</p><ul class="f-links"><li><a href="/resources/">Health checks &amp; guides</a></li></ul>' if (page_by_path(site, "/resources/") and not page_by_path(site, "/resources/").get("noindex")) else ""}
    </div>
    <div>
      <p class="f-h">Contact</p>
      <ul class="f-links">
        <li><a href="{esc(site.tel_href)}">{ICONS["phone"]} {esc(site.phone_disp)}</a></li>
        <li><a href="{esc(site.wa_href)}" target="_blank" rel="noopener">{ICONS["whatsapp"]} WhatsApp</a></li>
      </ul>
      <ul class="f-locs">{locs}</ul>
    </div>
  </div>
  <div class="wrap f-bottom">
    <p>This website provides general health information and is not a substitute for a consultation. In an emergency, call <a href="tel:112">112</a> or go to the nearest hospital.</p>
    <p class="f-meta"><span>© {site.today.year} {T(d["brand"])}</span>{gst}<a href="/privacy/">Privacy</a><a href="/disclaimer/">Disclaimer</a></p>
  </div>
</footer>"""


def faq_html(page: dict) -> str:
    if not page.get("faq"):
        return ""
    items = "".join(f'<details class="faq"><summary>{esc(q)}</summary><div>{a}</div></details>' for q, a in page["faq"])
    return f'<section class="section faq-sec" aria-labelledby="faq-h"><div class="wrap narrow"><h2 id="faq-h">Frequently asked questions</h2>{items}</div></section>'


def condition_footer(site: Site, page: dict) -> str:
    c = page["condition"]
    reviewed = reviewed_on(site, page)
    rev = (f'Medically reviewed by {T(site.d["doctor_name"])} on {esc(dt.date.fromisoformat(reviewed).strftime("%d %B %Y").lstrip("0"))}.'
           if filled(reviewed) else '<mark class="ph">Medical review by the doctor pending</mark>')
    related = page.get("related", [])
    rel = ""
    if related:
        rel = f'<section class="section tint"><div class="wrap"><h2>Related areas of care</h2>{conditions_grid(site, exclude=page["path"], only=related)}</div></section>'
    res_items = ""
    for slug in page.get("resources", []):
        rp = page_by_path(site, f"/resources/{slug}/")
        if rp and not rp.get("noindex"):
            res_items += f'<li><a href="{rp["path"]}">{esc(rp.get("crumb") or rp["h1"])} {ICONS["arrow"]}</a></li>'
    res_box = (f'<div class="res-box"><h2>Helpful resources</h2><ul class="aside-links">{res_items}</ul></div>' if res_items else "")
    return f"""
<section class="section section-follow">
  <div class="wrap narrow">
    {res_box}
    <div class="cta-box">
      <h2>Questions about {esc(c["short"])}?</h2>
      <p>For the Pimpri clinic, send a WhatsApp message or call <a href="{esc(site.tel_href)}">{esc(site.phone_disp)}</a>.<br>For Sahyadri Hospital, Deccan Gymkhana, please call the hospital reception on {hospital_reception(site)}.<br>Please bring your previous reports and a list of current medicines.</p>
      {cta_buttons(site)}
    </div>
    <p class="note med-note">{rev} This page is general information and not a substitute for individual medical advice.</p>
  </div>
</section>
{faq_html(page)}
{rel}"""


def resource_footer(site: Site, page: dict) -> str:
    """Bottom of a Patient Resources page: contact box and the doctor's review line."""
    reviewed = reviewed_on(site, page)
    rev = (f'Medically reviewed by {T(site.d["doctor_name"])} on {esc(dt.date.fromisoformat(reviewed).strftime("%d %B %Y").lstrip("0"))}.'
           if filled(reviewed) else '<mark class="ph">Medical review by the doctor pending</mark>')
    return f"""
<section class="section section-follow">
  <div class="wrap narrow">
    <div class="cta-box">
      <h2>{esc(page.get("cta_heading", "Questions about your result?"))}</h2>
      <p>For the Pimpri clinic, send a WhatsApp message or call <a href="{esc(site.tel_href)}">{esc(site.phone_disp)}</a>.<br>For Sahyadri Hospital, Deccan Gymkhana, please call the hospital reception on {hospital_reception(site)}.</p>
      {cta_buttons(site)}
    </div>
    <p class="note med-note">{rev} This page is general information and not a substitute for individual medical advice.{" Nothing you enter on this page is stored or sent anywhere." if page.get("script") else ""}</p>
  </div>
</section>
{faq_html(page)}"""


def crumbs_html(site: Site, page: dict) -> str:
    bc = breadcrumbs(site, page)
    if len(bc) < 2:
        return ""
    parts = []
    for i, (n, u) in enumerate(bc):
        parts.append(f'<li><a href="{u}">{esc(n)}</a></li>' if i < len(bc) - 1 else f'<li aria-current="page">{esc(n)}</li>')
    return f'<nav class="crumbs wrap" aria-label="Breadcrumb"><ol>{"".join(parts)}</ol></nav>'


NEWTAB_RE = re.compile(r'(<a\b[^>]*target="_blank"[^>]*>)(.*?)(</a>)', re.S)


def mark_new_tabs(html_text: str) -> str:
    """Tell screen-reader users which links open a new tab (WhatsApp, Maps, Google, hospital site)."""
    def sub(m):
        open_tag, inner, close = m.groups()
        if "aria-label=" in open_tag:
            return re.sub(r'aria-label="([^"]*)"', lambda a: f'aria-label="{a.group(1)} (opens in a new tab)"', open_tag, count=1) + inner + close
        return open_tag + inner + '<span class="sr-only"> (opens in a new tab)</span>' + close
    return NEWTAB_RE.sub(sub, html_text)


def render_page(site: Site, page: dict, css_v: str, js_v: str) -> str:
    d = site.d
    tokens = build_tokens(site, page)
    body = render_tokens(page["_body"], tokens, page["_src"])
    if "condition" in page:
        body += condition_footer(site, page)
    elif page.get("schema") == "resource":
        body += resource_footer(site, page)
    elif page.get("faq"):
        body += faq_html(page)
    canonical = site.abs(page["path"])
    robots = '<meta name="robots" content="noindex, nofollow">' if (site.draft or page.get("noindex")) else ""
    canon = f'<link rel="canonical" href="{esc(canonical)}">' if site.domain_known and page["path"] != "/404.html" else ""
    og_url = f'<meta property="og:url" content="{esc(canonical)}">' if site.domain_known else ""
    ld = "".join(f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False, separators=(",", ":"))}</script>'
                 for x in page_ld(site, page))
    n_missing = len(site.placeholders) + len(site.to_confirm)
    banner = (f'<div class="draft-banner" role="note">Draft preview: {n_missing} item{"s" if n_missing != 1 else ""} still to fill in or confirm. '
              f'Hidden from Google until complete.</div>') if site.draft else ""
    title = page["title"]
    return f"""<!doctype html>
<html lang="en-IN" class="no-js">
<head>
<meta charset="utf-8">
<script>document.documentElement.className="js"</script>
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{esc(title)}</title>
<meta name="description" content="{esc(page["description"])}">
{robots}
{canon}
<meta name="theme-color" content="#7D3082">
<meta name="format-detection" content="telephone=no">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{esc(d["brand"])}">
<meta property="og:locale" content="en_IN">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(page["description"])}">
{og_url}
<meta property="og:image" content="{esc(site.abs("/assets/img/og-image.jpg"))}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/favicon.ico" sizes="48x48">
<link rel="icon" type="image/png" sizes="32x32" href="/assets/img/favicon-32.png">
<link rel="apple-touch-icon" href="/assets/img/apple-touch-icon.png">
<link rel="manifest" href="/site.webmanifest">
{"".join(f'<link rel="preload" href="/assets/fonts/{f}" as="font" type="font/woff2" crossorigin>' + chr(10) for f in FONT_FILES)}<link rel="stylesheet" href="/assets/css/site.css?v={css_v}">
{ld}
</head>
<body class="{esc((page.get("body_class", "") + (" is-condition" if "condition" in page else "")).strip())}">
<a class="skip" href="#main">Skip to content</a>
{banner}
<header class="site-header">
  <div class="wrap header-in">
    <a class="brand" href="/" aria-label="{esc(d["brand"])}: home"><img src="/assets/img/logo-header.webp" width="259" height="56" alt="{esc(d["brand"])}"></a>
    <button class="nav-toggle" type="button" aria-expanded="false" aria-controls="site-nav">{ICONS["menu"]}<span>Menu</span></button>
    <nav id="site-nav" class="site-nav" aria-label="Main">
      <ul>{nav_html(site, page)}</ul>
      {btn_whatsapp(site, "WhatsApp", "btn-sm nav-wa")}
    </nav>
  </div>
</header>
<main id="main">
{crumbs_html(site, page)}
{body}
</main>
{footer_html(site)}
<a class="wa-float" href="{esc(site.wa_href)}" target="_blank" rel="noopener" aria-label="Chat with the clinic on WhatsApp">{ICONS["whatsapp"]}</a>
{action_bar(site)}
<script src="/assets/js/site.js?v={js_v}" defer></script>
{f'<script src="/assets/js/{esc(page["script"])}?v={file_hash(DOCS / "assets/js" / page["script"])}" defer></script>' if page.get("script") else ""}
</body>
</html>
"""


# ---------------------------------------------------------------- output
def out_path(page: dict) -> Path:
    p = page["path"]
    if p.endswith(".html"):
        return DOCS / p.lstrip("/")
    return DOCS / p.strip("/") / "index.html" if p != "/" else DOCS / "index.html"


def write(path: Path, text: str, written: list) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    written.append(path.relative_to(DOCS).as_posix())


def main() -> int:
    data = json.loads((ROOT / "site.json").read_text(encoding="utf-8"))
    site = Site(data)
    site.pages = load_pages(site)
    css_v = file_hash(DOCS / "assets/css/site.css")
    js_v = file_hash(DOCS / "assets/js/site.js")
    written: list = []

    for page in site.pages:
        site.wa_href = wa_link(site, page)  # every WhatsApp link on this page uses its own message
        write(out_path(page), mark_new_tabs(render_page(site, page, css_v, js_v)), written)

    # sitemap + robots
    urls = ""
    for page in site.pages:
        if page["path"].endswith(".html") or page.get("noindex"):
            continue
        lastmod = dt.date.fromtimestamp(max(page["_src"].stat().st_mtime, (ROOT / "site.json").stat().st_mtime)).isoformat()
        urls += f"  <url><loc>{esc(site.abs(page['path']))}</loc><lastmod>{lastmod}</lastmod></url>\n"
    write(DOCS / "sitemap.xml", f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}</urlset>\n', written)
    write(DOCS / "robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {site.abs('/sitemap.xml')}\n", written)
    write(DOCS / "site.webmanifest", json.dumps({
        "name": data["brand"], "short_name": data["brand_short"], "start_url": "/", "display": "browser",
        "background_color": "#ffffff", "theme_color": "#7D3082",
        "icons": [{"src": "/assets/img/icon-192.png", "sizes": "192x192", "type": "image/png"},
                  {"src": "/assets/img/icon-512.png", "sizes": "512x512", "type": "image/png"}]}, indent=2) + "\n", written)
    write(DOCS / ".nojekyll", "", written)
    if site.domain_known:
        host = re.sub(r"^https?://", "", site.base).split("/")[0]
        write(DOCS / "CNAME", host + "\n", written)

    # remove stale generated files from a previous build (only files this script created)
    if MANIFEST.exists():
        for rel in MANIFEST.read_text().split():
            if rel not in written and (DOCS / rel).is_file():
                (DOCS / rel).unlink()
                print(f"removed stale {rel}")
    MANIFEST.write_text("\n".join(sorted(written)) + "\n")

    print(f"Built {len(site.pages)} pages into docs/")
    if site.draft:
        print("\nDRAFT MODE (noindex). Still to fill in, in site.json:")
        for path, v in site.placeholders:
            print(f"  - {path}: {v}")
        for c in site.to_confirm:
            print(f"  - to confirm: {c}")
    else:
        print("READY: no placeholders; pages are indexable.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
