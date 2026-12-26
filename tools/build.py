"""Build the static website into docs/ (the folder GitHub Pages publishes).

    python3 tools/build.py

Standard library only. Reads:
  site.json         all facts (phone, WhatsApp, addresses, registration, ...)
  pages/**/*.html   page bodies, each starting with  <!--meta { JSON } -->
  i18n/mr.json      Marathi interface text and translated facts (pages/mr/** is the Marathi site at /mr/)
Writes (generated, committed):
  docs/**/index.html, docs/404.html, docs/sitemap.xml, docs/robots.txt,
  docs/site.webmanifest, docs/CNAME (when the domain is known), docs/.nojekyll

DRAFT MODE: while site.json still has [[placeholders]] or 'to_confirm' items, every page gets
<meta name="robots" content="noindex"> and a visible draft banner, so Google never indexes an
unfinished site. The build prints what is still missing.
"""
from __future__ import annotations

import base64
import datetime as dt
import hashlib
import html
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
PAGES = ROOT / "pages"
# BUILD_OUT lets a preview build write somewhere other than docs/ (never point it at docs/ with PREVIEW_MR set).
DOCS = Path(os.environ["BUILD_OUT"]).resolve() if os.environ.get("BUILD_OUT") else ROOT / "docs"
# PREVIEW_MR=1 shows the English <-> Marathi switch even for draft pages. Only allowed outside docs/.
PREVIEW_MR = os.environ.get("PREVIEW_MR") == "1"
if PREVIEW_MR and DOCS == ROOT / "docs":
    sys.exit("PREVIEW_MR=1 needs BUILD_OUT set to a folder outside docs/ (preview builds must never be published).")
MANIFEST = DOCS / ".build-manifest"
# Sitemap dates: for each published page, a fingerprint of its main content and the date it last changed.
# Committed, so every build (here or on GitHub) gives the same dates; a date moves only when the content does.
LASTMOD = ROOT / "tools" / "lastmod.json"
PH_RE = re.compile(r"\[\[(.+?)\]\]")
META_RE = re.compile(r"\A\s*<!--meta\s*(\{.*?\})\s*-->\s*", re.S)
TOKEN_RE = re.compile(r"\{\{\s*([a-z0-9_]+)\s*\}\}")
PENDING_BASE = "https://domain-pending.invalid"
DAYS = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]
DAY_NAMES = {"Mo": "Mon", "Tu": "Tue", "We": "Wed", "Th": "Thu", "Fr": "Fri", "Sa": "Sat", "Su": "Sun"}
DAY_SCHEMA = {"Mo": "Monday", "Tu": "Tuesday", "We": "Wednesday", "Th": "Thursday",
              "Fr": "Friday", "Sa": "Saturday", "Su": "Sunday"}
# Fonts are self-hosted in docs/assets/fonts (Latin subset, variable weight; SIL Open Font License).
# Preloaded fonts and extra stylesheets by language: the 2026 design (v2.css), plus the Devanagari fonts and Marathi sizes.
FONT_FILES = {"en": ("mukta-latin-400.woff2", "mukta-latin-600.woff2", "tiro-devanagari-marathi-latin.woff2"),
              "mr": ("mukta-devanagari-400.woff2", "tiro-devanagari-marathi.woff2", "mukta-latin-400.woff2")}
EXTRA_CSS = {"en": ["v2.css"], "mr": ["v2.css", "mr.css"]}

# ---------------------------------------------------------------- languages
# English pages live at /, Marathi pages at /mr/ (source: pages/mr/). Every generated piece of text comes from
# UI_EN or i18n/mr.json "ui"; translated facts (doctor title, locations, About lists...) from i18n/mr.json "facts".
LANGS = {"en": {"prefix": "", "html": "en-IN", "og": "en_IN"},
         "mr": {"prefix": "/mr", "html": "mr-IN", "og": "mr_IN"}}
DAY_NAMES_MR = {"Mo": "सोमवार", "Tu": "मंगळवार", "We": "बुधवार", "Th": "गुरुवार", "Fr": "शुक्रवार", "Sa": "शनिवार", "Su": "रविवार"}
MONTHS_MR = ["जानेवारी", "फेब्रुवारी", "मार्च", "एप्रिल", "मे", "जून", "जुलै", "ऑगस्ट", "सप्टेंबर", "ऑक्टोबर", "नोव्हेंबर", "डिसेंबर"]
UI_EN = {
    "appointment": "Appointment", "send_whatsapp": "Send on WhatsApp", "call_hospital": "Call the hospital",
    "ask_message": "Hello Dr Sajal, I would like an appointment at the Pimpri clinic. Please let me know the available times.",
    "visit_times": "Clinic days, times and directions", "visit_video": "Video consultation on {day}s", "visit_first": "Prepare for your first visit",
    "gland_map_alt": "Front view of the body showing where the hormone glands sit",
    "skip": "Skip to content", "menu": "Menu", "close": "Close", "nav_aria": "Main", "home_aria": "home",
    "wa_float_aria": "Chat with the clinic on WhatsApp", "quick_contact": "Quick contact",
    "call": "Call", "whatsapp": "WhatsApp", "directions": "Directions", "chat_on_whatsapp": "Chat on WhatsApp",
    "call_phone": "Call {phone}", "google_reviews": "Google reviews", "read_patients_say": "Read what patients say",
    "closed": "Closed", "hospital_reception": "Hospital reception:",
    "view_hospital_profile": "View profile on the hospital website", "call_confirm": "Please call to confirm timings.",
    "map_title": "Map: {name}", "map_of": "Map of {place}", "show_map": "Show map", "loads_maps": "Loads Google Maps.",
    "learn_more": "Learn more", "pub_chapter": "Book chapter", "pub_journal": "Journal article", "pub_book": " (book)",
    "read_article": "Read article", "reg_no": "Reg. No.", "email_fallback": "via WhatsApp or phone",
    "nav_home": "Home", "nav_about": "About", "nav_areas": "Areas of Care", "nav_children": "Children & Teens",
    "nav_resources": "Patient Resources", "nav_online": "Online Consultation", "nav_contact": "Contact", "crumb_home": "Home", "crumb_aria": "Breadcrumb",
    "f_about": "About Dr Sajal Kamat", "f_online": "Online consultation", "f_areas": "Areas of care", "f_resources": "Patient resources", "f_res_link": "Health checks &amp; guides",
    "f_contact": "Contact",
    "f_disclaimer": 'This website provides general health information and is not a substitute for a consultation. In an emergency, call <a href="tel:112">112</a> or go to the nearest hospital.',
    "privacy": "Privacy", "disclaimer": "Disclaimer", "faq": "Frequently asked questions",
    "related": "Related areas of care", "helpful_resources": "Helpful resources", "questions_about": "Questions about {topic}?",
    "contact_para": "For the Pimpri clinic, send a WhatsApp message or call {phone}.<br>For Sahyadri Hospital, Deccan Gymkhana, please call the hospital reception on {reception}.",
    "bring_reports": "<br>Please bring your previous reports and a list of current medicines.",
    "reviewed_by": "Medically reviewed by {doctor} on {date}.", "review_pending": "Medical review by the doctor pending",
    "general_info": "This page is general information and not a substitute for individual medical advice.",
    "nothing_stored": " Nothing you enter on this page is stored or sent anywhere.",
    "cta_result": "Questions about your result?", "new_tab": " (opens in a new tab)",
    "switch_label": "मराठी", "switch_aria": "हे पान मराठीत वाचा (Read this page in Marathi)",
}


def page_lang(page: dict) -> str:
    return "mr" if page["path"].startswith("/mr/") else "en"


def counterpart(path: str) -> str:
    """The same page in the other language: /x/ <-> /mr/x/."""
    return path[3:] if path.startswith("/mr/") else "/mr" + path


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


def share_image(page: dict) -> str:
    """Link-preview picture: the page's own card (tools/make_share_cards.py), otherwise the logo."""
    name = (page["path"].strip("/").replace("/", "-") or "home") + ".jpg"
    card = DOCS / "assets/img/share" / name
    if page.get("share_card") is False or page.get("noindex") or not card.exists():
        return "/assets/img/og-image.jpg"
    return f"/assets/img/share/{name}?v={file_hash(card)}"  # new picture = new address, so apps fetch it again


# ---------------------------------------------------------------- icons
ICONS = {
    "whatsapp": '<svg viewBox="0 0 24 24" aria-hidden="true" class="ic"><path fill="currentColor" d="M12.04 2a9.9 9.9 0 0 0-8.5 14.98L2 22l5.17-1.5A9.9 9.9 0 1 0 12.04 2Zm0 18.13a8.2 8.2 0 0 1-4.2-1.15l-.3-.18-3.07.89.9-2.99-.2-.31a8.22 8.22 0 1 1 6.87 3.74Zm4.5-6.15c-.25-.12-1.46-.72-1.69-.8-.23-.08-.39-.12-.55.12-.16.25-.63.8-.78.96-.14.17-.29.19-.53.06a6.7 6.7 0 0 1-3.32-2.9c-.25-.43.25-.4.71-1.33.08-.16.04-.3-.02-.43-.06-.12-.55-1.33-.76-1.82-.2-.48-.4-.41-.55-.42h-.47a.9.9 0 0 0-.65.3 2.74 2.74 0 0 0-.86 2.04 4.76 4.76 0 0 0 1 2.53 10.9 10.9 0 0 0 4.18 3.69c1.55.67 2.16.73 2.94.61.47-.07 1.46-.6 1.66-1.17.2-.58.2-1.07.15-1.17-.07-.11-.23-.17-.47-.29Z"/></svg>',
    "phone": '<svg viewBox="0 0 24 24" aria-hidden="true" class="ic"><path fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M22 16.9v3a2 2 0 0 1-2.2 2 19.8 19.8 0 0 1-8.6-3.1 19.5 19.5 0 0 1-6-6A19.8 19.8 0 0 1 2.1 4.2 2 2 0 0 1 4.1 2h3a2 2 0 0 1 2 1.7c.1.9.4 1.8.7 2.7a2 2 0 0 1-.5 2.1L8 9.8a16 16 0 0 0 6 6l1.3-1.3a2 2 0 0 1 2.1-.4c.9.3 1.8.6 2.7.7a2 2 0 0 1 1.7 2Z"/></svg>',
    "pin": '<svg viewBox="0 0 24 24" aria-hidden="true" class="ic"><path fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M20 10c0 6-8 12-8 12S4 16 4 10a8 8 0 1 1 16 0Z"/><circle cx="12" cy="10" r="3" fill="none" stroke="currentColor" stroke-width="2"/></svg>',
    "alert": '<svg viewBox="0 0 24 24" aria-hidden="true" class="ic"><path d="M10.3 3.9 2.4 17.6A2 2 0 0 0 4.1 20.6h15.8a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0Z" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/><path d="M12 9v4.5M12 17h.01" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"/></svg>',
    "video": '<svg viewBox="0 0 24 24" aria-hidden="true" class="ic"><rect x="2" y="6" width="14" height="12" rx="2" fill="none" stroke="currentColor" stroke-width="2"/><path d="m16 10 6-3.5v11L16 14" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/></svg>',
    "clock": '<svg viewBox="0 0 24 24" aria-hidden="true" class="ic"><circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" stroke-width="2"/><path d="M12 7v5l3 2" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>',
    "star": '<svg viewBox="0 0 24 24" aria-hidden="true" class="ic"><path fill="currentColor" d="m12 2 3.1 6.3 6.9 1-5 4.9 1.2 6.8L12 17.8 5.8 21l1.2-6.8-5-4.9 6.9-1Z"/></svg>',
    "arrow": '<svg viewBox="0 0 24 24" aria-hidden="true" class="ic"><path d="M5 12h14M13 6l6 6-6 6" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    "close": '<svg viewBox="0 0 24 24" aria-hidden="true" class="ic ic-close"><path d="M6 6l12 12M18 6 6 18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>',
    "menu": '<svg viewBox="0 0 24 24" aria-hidden="true" class="ic"><path d="M4 6h16M4 12h16M4 18h16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>',
    "id": '<svg viewBox="0 0 24 24" aria-hidden="true" class="ic"><rect x="3" y="5" width="18" height="14" rx="2" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="9" cy="11" r="2" fill="none" stroke="currentColor" stroke-width="2"/><path d="M14 10h4M14 14h4M6 16c.6-1.2 1.7-2 3-2s2.4.8 3 2" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>',
    "hospital": '<svg viewBox="0 0 24 24" aria-hidden="true" class="ic"><path d="M4 21V5a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v16M2 21h20M12 7v6M9 10h6M10 21v-4h4v4" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    # condition icons (simple line drawings)
    "c-drop": '<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M16 4s-9 10-9 16a9 9 0 0 0 18 0c0-6-9-16-9-16Z" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linejoin="round"/><path d="M12 21a4 4 0 0 0 4 4" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/></svg>',
    "c-thyroid": '<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M15 12c-1-4-4-6-6-5s-3 6-2 11 3 8 6 7 3-6 2-9Zm2 0c1-4 4-6 6-5s3 6 2 11-3 8-6 7-3-6-2-9Z" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linejoin="round"/><path d="M14 17h4" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/></svg>',
    "c-female": '<svg viewBox="0 0 32 32" aria-hidden="true"><circle cx="16" cy="12" r="7" fill="none" stroke="currentColor" stroke-width="2.2"/><path d="M16 19v10M12 25h8" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/></svg>',
    "c-plate": '<svg viewBox="0 0 32 32" aria-hidden="true"><circle cx="16" cy="16" r="11" fill="none" stroke="currentColor" stroke-width="2.2"/><path d="M16 5v22M16 16h11" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/></svg>',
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
        self.lang = "en"  # set per page while rendering
        mr = ROOT / "i18n" / "mr.json"
        self.mr = json.loads(mr.read_text(encoding="utf-8")) if mr.exists() else {"ui": {}, "facts": {}}

    def abs(self, path: str) -> str:
        return self.base + path

    def g(self, key):
        return self.d.get(key, "")

    def t(self, key: str, **kw) -> str:
        """Interface text in the current page's language (raw: callers escape where needed)."""
        if self.lang == "en":
            s = UI_EN[key]
        else:
            s = self.mr["ui"].get(key)
            if s is None:
                sys.exit(f"ERROR: i18n/mr.json ui is missing '{key}'")
        return s.format(**kw) if kw else s

    def f(self, key: str):
        """A site fact, translated for Marathi pages when i18n/mr.json has it."""
        if self.lang == "mr" and key in self.mr["facts"]:
            return self.mr["facts"][key]
        return self.d.get(key, "")

    def about(self, key: str):
        if self.lang == "mr" and key in self.mr["facts"].get("about", {}):
            return self.mr["facts"]["about"][key]
        return self.d.get("about", {}).get(key, "")

    def loc(self, loc: dict, key: str):
        if self.lang == "mr":
            tr = self.mr["facts"].get("locations", {}).get(loc["id"], {})
            if key in tr:
                return tr[key]
        return loc.get(key, "")

    def link(self, path: str) -> str:
        """An internal link in the current language."""
        return LANGS[self.lang]["prefix"] + path

    def date(self, iso: str) -> str:
        d = dt.date.fromisoformat(iso)
        if self.lang == "mr":
            return f"{d.day} {MONTHS_MR[d.month - 1]} {d.year}"
        return d.strftime("%d %B %Y").lstrip("0")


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


def condition_pages(site: Site, lang: str = None) -> list:
    """Published condition pages in one language (default: the page being rendered).
    A page with "hidden": true is built but kept out of tiles, footer and JSON-LD."""
    lang = lang or site.lang
    return [p for p in site.pages if "condition" in p and not p.get("hidden") and page_lang(p) == lang]


def linkable(site: Site, target, page: dict) -> bool:
    """Never link a published page to a missing or unpublished (noindex) page. Unpublished pages may link to each other."""
    return target is not None and (not target.get("noindex") or bool(page.get("noindex")))


def reviewed_on(site: Site, page: dict) -> str:
    """Per-page "reviewed_on" (may be "") overrides the site-wide content_reviewed_on."""
    return page["reviewed_on"] if "reviewed_on" in page else site.d.get("content_reviewed_on", "")


# ---------------------------------------------------------------- blocks

def reception_phone(site: "Site") -> str:
    return next((l.get("reception_phone", "") for l in site.d["locations"] if l.get("reception_phone")), "")


def hospital_tel(site: "Site") -> str:
    return "tel:+" + re.sub(r"[^0-9]", "", reception_phone(site))


def hospital_reception(site: "Site") -> str:
    rp = reception_phone(site)
    return f'<a href="{hospital_tel(site)}">{esc(rp)}</a>' if filled(rp) else T("[[HOSPITAL RECEPTION NUMBER]]")


def ask_href(site: "Site") -> str:
    """The homepage message builder's link before any choice is made: the same words as its preview ("ask_message")."""
    return f'https://wa.me/91{digits10(site.d["whatsapp_number"])}?text={quote(site.t("ask_message"))}'


def wa_link(site: Site, page: dict) -> str:
    """wa.me link with a pre-filled message; pages with "wa_topic" get a topic-specific message, "wa_message" replaces it entirely."""
    wa = digits10(site.d["whatsapp_number"])
    if not wa:
        return "#whatsapp-number-pending"
    msg = site.f("whatsapp_message")
    if page.get("wa_message"):  # a page's own full message, when "consultation for {topic}" would read badly
        msg = page["wa_message"]
    elif page.get("wa_topic") and site.f("whatsapp_message_topic"):
        msg = site.f("whatsapp_message_topic").replace("{topic}", page["wa_topic"])
    return f"https://wa.me/91{wa}?text={quote(msg)}"


def action_bar(site: Site, page: dict) -> str:
    """Phone-only bar fixed to the bottom of the screen: Call, WhatsApp, Directions (Pimpri clinic).
    A page with "action_bar": "#id" gets Call and Appointment instead, the second going to that section. While that
    section is on screen, home.js swaps Appointment for one of the hidden links: send the message, or call the hospital."""
    if page.get("action_bar"):
        return f"""<nav class="action-bar action-bar-2" aria-label="{esc(site.t("quick_contact"))}">
  <a href="{esc(site.tel_href)}">{ICONS["phone"]}<span>{esc(site.t("call"))}</span></a>
  <a class="ab-book" href="{esc(page["action_bar"])}">{ICONS["whatsapp"]}<span>{esc(site.t("appointment"))}</span></a>
  <a class="ab-book" id="bar-send" href="{esc(ask_href(site))}" target="_blank" rel="noopener" hidden>{ICONS["whatsapp"]}<span>{esc(site.t("send_whatsapp"))}</span></a>
  <a class="ab-book" id="bar-hospital" href="{esc(hospital_tel(site))}" hidden>{ICONS["phone"]}<span>{esc(site.t("call_hospital"))}</span></a>
</nav>"""
    pim = site.d["locations"][0]
    return f"""<nav class="action-bar" aria-label="{esc(site.t("quick_contact"))}">
  <a href="{esc(site.tel_href)}">{ICONS["phone"]}<span>{esc(site.t("call"))}</span></a>
  <a class="ab-wa" href="{esc(site.wa_href)}" target="_blank" rel="noopener">{ICONS["whatsapp"]}<span>{esc(site.t("whatsapp"))}</span></a>
  <a href="{esc(maps_link(pim))}" target="_blank" rel="noopener">{ICONS["pin"]}<span>{esc(site.t("directions"))}</span></a>
</nav>"""


def short_range(opens: str, closes: str) -> str:
    """'5:30 to 7 pm', or '11 am to 1 pm' when the range crosses noon."""
    a, b = fmt_time(opens), fmt_time(closes)
    return f"{a[:-3] if a[-2:] == b[-2:] else a} to {b}"


def online_slot(site: Site) -> dict:
    """The video consultation entry of the clinic hours in site.json."""
    slot = next((h for h in site.d["locations"][0].get("hours", []) if h.get("online")), None)
    if slot is None:
        sys.exit('ERROR: site.json has no clinic hours marked "online": true; the Online Consultation page and the care pages show them')
    return slot


def online_hours(site: Site) -> str:
    h = online_slot(site)
    return time_range(site, h["opens"], h["closes"]) if site.lang == "mr" else short_range(h["opens"], h["closes"])


def visit_links(site: Site) -> str:
    """Care pages, end of the contact box: when and where to come, the video day, and what to bring."""
    day = online_slot(site)["days"][0]
    links = [("/contact/", site.t("visit_times")),
             ("/online-consultation/", site.t("visit_video", day=(DAY_NAMES_MR if site.lang == "mr" else DAY_SCHEMA)[day])),
             ("/resources/first-visit/", site.t("visit_first"))]
    return '<ul class="cta-links">' + "".join(f'<li><a href="{site.link(u)}">{esc(t)}</a></li>' for u, t in links) + "</ul>"


def home_week(site: Site) -> str:
    """Homepages: the Pimpri week as bars, from site.json. home.js marks today and fills the hours panel on the
    portrait from the same data (data-hours: one entry per weekday, Sunday first, times in minutes)."""
    def mins(t):
        h, m = (int(x) for x in t.split(":"))
        return h * 60 + m
    by_day = {d: h for h in site.d["locations"][0].get("hours", []) for d in h["days"]}
    if not by_day:
        return ""
    start = min(mins(h["opens"]) for h in by_day.values()) // 60 * 60
    span = max(mins(h["closes"]) for h in by_day.values()) + 30 - start
    data, rows = [], ""
    for day in ["Su"] + DAYS[:6]:
        h = by_day.get(day)
        data.append({"opens": mins(h["opens"]), "closes": mins(h["closes"]), "online": bool(h.get("online")),
                     "text": time_range(site, h["opens"], h["closes"]) if site.lang == "mr" else short_range(h["opens"], h["closes"]),
                     "until": day_time(h["closes"]) if site.lang == "mr" else fmt_time(h["closes"])} if h else None)
    for i, day in enumerate(DAYS):
        h = data[(i + 1) % 7]
        # SVG attributes, not style="": the Content-Security-Policy blocks inline styles.
        bar = (f'<rect class="{"is-online" if h["online"] else "is-clinic"}" x="{(h["opens"] - start) / span * 100:.2f}" y="0" '
               f'width="{(h["closes"] - h["opens"]) / span * 100:.2f}" height="10"/>') if h else ""
        only = hours_label(site, by_day[day]) if site.lang == "mr" and h else "online appointments only"
        online = f'<span class="sr-only"> ({esc(only)})</span>' if h and h["online"] else ""
        name = DAY_NAMES_MR[day] if site.lang == "mr" else DAY_NAMES[day]
        rows += (f'<li data-day="{(i + 1) % 7}"><span>{name}</span>'
                 f'<svg viewBox="0 0 100 10" preserveAspectRatio="none" aria-hidden="true">{bar}</svg>'
                 f'<span>{esc(h["text"]) if h else esc(site.t("closed"))}{online}</span></li>')
    return f'<ul class="hx-week" id="week" data-hours="{esc(json.dumps(data, separators=(",", ":")))}">{rows}</ul>'


def home_training(site: Site) -> str:
    """Homepages: training and teaching as a dated list, from about.education and about.teaching."""
    a, rows = site.d.get("about", {}), []
    if site.lang == "mr":  # i18n/mr.json holds whole lines: "degree — place — year" and "role, department, place (2024 पासून)"
        for e in site.about("education"):
            deg, where, year = e.split(" — ")
            rows.append((year, deg, where))
        for t in site.about("teaching"):
            role, dept, where = t.split(", ", 2)
            rows.append((re.search(r"\d{4}", where).group(0), f"{role}, {dept}", re.sub(r" \((.*)\)$", r", \1", where)))
        a = {}
    for e in a.get("education", []):
        deg = f'{e["degree"]} ({e["subject"]})' if e.get("subject") else e["degree"]
        rows.append((e.get("year", ""), deg, f'{e["institution"]}, {e["city"]}'))
    for t in a.get("teaching", []):
        since = f', since {t["since"]}' if t.get("since") else ""
        rows.append((t.get("since", ""), f'{t["role"]}, {t["department"]}', f'{t["institution"]}, {t["city"]}{since}'))
    return '<ul class="hx-path">' + "".join(
        f"<li><span>{T(y)}</span><span><b>{T(r)}</b><br>{T(w)}</span></li>" for y, r, w in rows) + "</ul>"


def trust_reviews(site: Site) -> str:
    url = site.d["google_reviews_url"]
    if not filled(url):
        return ""
    return (f'<li>{ICONS["star"]}<span><strong>{esc(site.t("google_reviews"))}</strong>'
            f'<a href="{esc(url)}" target="_blank" rel="noopener">{esc(site.t("read_patients_say"))} {ICONS["arrow"]}</a></span></li>')


def btn_whatsapp(site: Site, label=None, extra="") -> str:
    label = label or site.t("chat_on_whatsapp")
    return (f'<a class="btn btn-wa {extra}" href="{esc(site.wa_href)}" target="_blank" rel="noopener">'
            f'{ICONS["whatsapp"]}<span>{esc(label)}</span></a>')


def btn_call(site: Site, label=None, extra="") -> str:
    label = label or site.t("call_phone", phone=site.phone_disp)
    return f'<a class="btn btn-outline {extra}" href="{esc(site.tel_href)}">{ICONS["phone"]}<span>{T(label)}</span></a>'


def cta_buttons(site: Site) -> str:
    return f'<div class="cta-row">{btn_whatsapp(site)}{btn_call(site)}</div>'


def hours_label(site: Site, h: dict) -> str:
    lab = h.get("label", "")
    if lab and site.lang == "mr":
        lab = site.mr["facts"].get("hours_labels", {}).get(lab, lab)
    return lab


def day_time(t: str) -> str:
    """Marathi clock time: 'संध्याकाळी 7:00'."""
    h, m = (int(x) for x in t.split(":"))
    period = "सकाळी" if h < 12 else "दुपारी" if h < 16 else "संध्याकाळी" if h < 20 else "रात्री"
    return f"{period} {h % 12 or 12}:{m:02d}"


def time_range(site: Site, opens: str, closes: str) -> str:
    if site.lang != "mr":
        return f"{fmt_time(opens)} – {fmt_time(closes)}"
    (p1, t1), (p2, t2) = day_time(opens).split(" "), day_time(closes).split(" ")
    return f"{p1} {t1} – {t2}" if p1 == p2 else f"{p1} {t1} – {p2} {t2}"


def days_text(site: Site, days: list) -> str:
    out = fmt_days(days)
    if site.lang == "mr":
        for k, v in DAY_NAMES.items():
            out = out.replace(v, DAY_NAMES_MR[k])
    return out


def hours_html(site: Site, loc: dict) -> str:
    rows, seen = "", set()
    for h in loc.get("hours", []):
        seen.update(h["days"])
        times = time_range(site, h["opens"], h["closes"])
        label = f'<em>{T(hours_label(site, h))}</em>' if h.get("label") else ""
        rows += f'<li><span>{esc(days_text(site, h["days"]))}</span><span>{esc(times)}{label}</span></li>'
    closed = [d for d in DAYS if d not in seen]
    if rows and closed:
        rows += f'<li class="closed"><span>{esc(days_text(site, closed))}</span><span>{esc(site.t("closed"))}</span></li>'
    out = f'<ul class="hours">{rows}</ul>' if rows else ""
    if site.loc(loc, "hours_note"):
        out += f'<p class="note">{T(site.loc(loc, "hours_note"))}</p>'
    return out


def address_lines(site: Site, loc: dict, short=False) -> str:
    """Marathi pages show the address in Devanagari first, then in English for maps and taxis; the footer (short) only the first."""
    l1 = T(loc["street"])
    l2 = T(f'{loc["locality"]}, {loc["city"]} {loc["postal_code"]}'.strip())
    local = "<br>".join(T(x) for x in site.loc(loc, "address_lines") or [])
    if local and short:
        return local
    return f"{local}{'<br>' if local else ''}{l1}<br>{l2}, {T(loc['region'])}"


def maps_link(loc: dict) -> str:
    return loc.get("maps_url") or ("https://www.google.com/maps/search/?api=1&query=" + quote(loc["maps_query"]))


def locations_full(site: Site) -> str:
    out = ""
    for loc in site.d["locations"]:
        phone = loc.get("phone") or site.d["phone"]
        tel = digits10(phone)
        rp = loc.get("reception_phone", "")
        reception = (f'{esc(site.t("hospital_reception"))} <a href="tel:+{re.sub(r"[^0-9]", "", rp)}">{esc(rp)}</a>' if filled(rp) else "")
        embed = "https://www.google.com/maps?q=" + quote(loc["maps_query"]) + "&output=embed"
        site_link = (f'<p><a href="{esc(loc["url"])}" target="_blank" rel="noopener">{esc(site.t("view_hospital_profile"))} {ICONS["arrow"]}</a></p>'
                     if filled(loc.get("url", "")) else (f'<p class="note">{T(loc["url"])}</p>' if is_ph(loc.get("url", "")) else ""))
        out += f"""
<section class="loc-full" id="{esc(loc["id"])}" aria-labelledby="h-{esc(loc["id"])}">
  <div class="loc-info">
    <p class="eyebrow">{T(site.loc(loc, "kind"))}</p>
    <h2 id="h-{esc(loc["id"])}">{T(site.loc(loc, "name"))}</h2>
    <p class="addr">{ICONS["pin"]}<span>{address_lines(site, loc)}</span></p>
    <p class="addr">{ICONS["phone"]}<span>{reception or f'<a href="tel:+91{tel}">{esc(phone_display(phone))}</a>'}</span></p>
    <div class="addr">{ICONS["clock"]}<div>{hours_html(site, loc) or f'<p class="note">{esc(site.t("call_confirm"))}</p>'}</div></div>
    {site_link}
    <div class="cta-row">{btn_whatsapp(site, site.t("whatsapp")) if loc.get("show_whatsapp", True) else ""}<a class="btn btn-outline" href="{esc(maps_link(loc))}" target="_blank" rel="noopener">{ICONS["pin"]}<span>{esc(site.t("directions"))}</span></a></div>
  </div>
  <div class="map" data-map-src="{esc(embed)}" data-map-title="{esc(site.t("map_title", name=site.loc(loc, "name")))}">
    <div class="map-ph">
      <p>{ICONS["pin"]} {T(site.t("map_of", place=site.loc(loc, "locality") + ", " + site.loc(loc, "city")))}</p>
      <button type="button" class="btn btn-outline btn-sm map-load">{esc(site.t("show_map"))}</button>
      <p class="note">{esc(site.t("loads_maps"))}</p>
    </div>
  </div>
</section>"""
    return out


def conditions_grid(site: Site, exclude: str = "", only: list = None) -> str:
    items = ""
    for p in condition_pages(site):
        c = p["condition"]
        slug = p["path"].strip("/").split("/")[-1]
        if slug == "mr":
            slug = ""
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
  <span class="more">{esc(site.t("learn_more"))} {ICONS["arrow"]}</span>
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


def past_roles(site: Site) -> list:
    """Earlier jobs. The Marathi lines in i18n/mr.json are in the same order as about.experience in site.json."""
    facts, shown = site.d.get("about", {}).get("experience", []), site.about("experience")
    if len(facts) != len(shown):
        sys.exit("ERROR: about.experience in i18n/mr.json and site.json have different lengths")
    return [exp_line(s) if isinstance(s, dict) else s for e, s in zip(facts, shown) if not e.get("current")]


def about_training(site: Site) -> str:
    """About intro sentence(s) built from about.education and about.experience in site.json."""
    if site.lang == "mr":
        return T(site.about("training"))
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
        kind = site.t("pub_chapter") if pub.get("type") == "chapter" else site.t("pub_journal")
        venue = f'<em>{T(pub["venue"])}</em>' + (esc(site.t("pub_book")) if pub.get("type") == "chapter" else "")
        link = (f' <a href="https://doi.org/{esc(pub["doi"])}" target="_blank" rel="noopener">{esc(site.t("read_article"))} {ICONS["arrow"]}</a>'
                if pub.get("doi") else "")
        items += (f'<li><span class="pub-kind">{kind} · {esc(pub.get("year", ""))}</span>'
                  f'<span class="pub-title">{T(pub["title"])}</span><span class="pub-venue">{venue}{link}</span></li>')
    return f'<ul class="pubs">{items}</ul>' if items else ""


def registration_line(site: Site, sep: str = ": ") -> str:
    return (f'{T(site.f("registration_council"))}{sep}{esc(site.t("reg_no"))} {T(site.d["registration_number"])}')


def gst_app_privacy(site: Site) -> str:
    if not site.d.get("privacy_include_gst_app"):
        return ""
    src = ROOT / "pages" / "_partials" / "privacy_gst_app.html"
    return src.read_text(encoding="utf-8") if src.exists() else ""


def gland_map(site: Site) -> str:
    """The body drawing in the homepage hormone map: one file, shared by both languages."""
    svg = (ROOT / "pages" / "_partials" / "gland_map.svg").read_text(encoding="utf-8").strip()
    return svg.replace("{alt}", esc(site.t("gland_map_alt")))


def build_tokens(site: Site, page: dict) -> dict:
    d, a = site.d, site.d.get("about", {})
    return {
        "brand": T(d["brand"]), "brand_short": T(d["brand_short"]), "tagline": T(d["tagline"]),
        "doctor_name": T(site.f("doctor_name")), "doctor_title": T(site.f("doctor_title")),
        "qualifications": T(site.f("qualifications")),
        "registration_number": T(d["registration_number"]), "registration_council": T(site.f("registration_council")),
        "registration_line": registration_line(site), "registration_line_br": registration_line(site, "<br>"),
        "phone_display": esc(site.phone_disp), "phone_link": f'<a href="{esc(site.tel_href)}">{esc(site.phone_disp)}</a>', "tel_href": esc(site.tel_href), "wa_href": esc(site.wa_href),
        "experience_years": T(site.about("experience_years")), "experience_years_of": T(site.about("experience_years_of")), "languages": T(site.about("languages")),
        "about_education": ul([edu_line(e) if isinstance(e, dict) else e for e in site.about("education")]),
        "about_experience": ul([exp_line(e) if isinstance(e, dict) else e for e in site.about("experience")]),
        "about_training": about_training(site),
        "about_teaching": ul([f'{t["role"]}, Department of {t["department"]}, {t["institution"]}, {t["city"]}' + (f' (since {t["since"]})' if t.get("since") else "") if isinstance(t, dict) else t for t in site.about("teaching")]), "about_research": ul(site.about("research")),
        "about_publications": publications_html(site),
        "about_memberships": ul(site.about("memberships")),
        "btn_whatsapp": btn_whatsapp(site), "btn_call": btn_call(site), "cta_buttons": cta_buttons(site),
        "conditions_grid": conditions_grid(site), "locations_full": locations_full(site), "reviews_block": reviews_block(site),
        "privacy_gst_app": gst_app_privacy(site), "gland_map": gland_map(site),
        "trust_reviews": trust_reviews(site),
        "hospital_reception": hospital_reception(site),
        "home_week": home_week(site), "home_training": home_training(site),
        "home_past_roles": ul(past_roles(site) + site.about("research")),
        "online_hours": esc(online_hours(site)),
        "ask_message": esc(site.t("ask_message")), "ask_href": esc(ask_href(site)),
        "pimpri_address": address_lines(site, d["locations"][0]), "pimpri_maps": esc(maps_link(d["locations"][0])),
        "hospital_address": address_lines(site, d["locations"][1]), "hospital_maps": esc(maps_link(d["locations"][1])),
        "wa_number": "91" + digits10(d["whatsapp_number"]), "google_reviews_url": esc(d["google_reviews_url"]),
        # "updated" in the page meta: the date the page's text last changed (Privacy). Never the build date,
        # or every rebuild would re-date the policy.
        "updated_date": site.date(page["updated"]) if page.get("updated") else "",
        **{"icon_" + k.replace("-", "_"): v for k, v in ICONS.items()},
        "email_line": (f'<a href="mailto:{esc(d["email"])}">{esc(d["email"])}</a>' if filled(d.get("email", "")) else esc(site.t("email_fallback"))),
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
        "knowsAbout": list(dict.fromkeys(p["condition"]["name"] for p in condition_pages(site, "en"))),
        "employee": {"@id": site.abs("/#person")},
        "sameAs": [u for u in [d["google_reviews_url"]] + [l.get("url", "") for l in d["locations"]] + d.get("profiles", []) if filled(u)],
    })


def person_ld(site: Site, page: dict) -> list:
    """About page: a ProfilePage whose main entity is Dr Sajal as a Person, plus the publications.
    Facts come only from site.json (always English, so the same Person is described on both language versions)."""
    d, a = site.d, site.d.get("about", {})
    pid = site.abs("/#person")

    def place(city, state=""):
        return {"@type": "PostalAddress", "addressLocality": city, "addressRegion": state, "addressCountry": "IN"}

    def org_name(m):  # "Life member – Endocrine Society of India (ESI)" -> "Endocrine Society of India (ESI)"
        return re.split(r"\s+[–-]\s+", m, maxsplit=1)[-1]

    creds = [{"@type": "EducationalOccupationalCredential", "credentialCategory": "degree",
              "name": f'{e["degree"]} ({e["subject"]})' if e.get("subject") else e["degree"],
              "dateCreated": e.get("year", ""),
              "recognizedBy": {"@type": "CollegeOrUniversity", "name": e["institution"], "address": place(e["city"], e.get("state", ""))}}
             for e in a.get("education", [])]
    if filled(d.get("registration_number", "")):
        creds.append({"@type": "EducationalOccupationalCredential", "credentialCategory": "license",
                      "name": f'Medical registration {d["registration_number"]}',
                      "recognizedBy": {"@type": "Organization", "name": d.get("registration_council", "")}})
    current = [e for e in a.get("experience", []) if e.get("current")]
    person = {
        "@type": "Person",
        "@id": pid,
        "name": re.sub(r"^Dr\.?\s+", "", d["doctor_name"]),
        "honorificPrefix": "Dr",
        "honorificSuffix": d.get("qualifications", ""),
        "jobTitle": d["doctor_title"],
        "description": f'{d["doctor_name"]} is a {d["doctor_title"]} in Pune with {a.get("experience_years", "")} of clinical experience. Diabetes, thyroid and hormone care for adults, children and teenagers.',  # noqa: E501
        "image": site.abs("/assets/img/dr-sajal-kamat-900.webp"),
        "url": site.abs("/about/"),
        "worksFor": [{"@id": site.abs("/#physician")}] + [{"@type": "Hospital", "name": e["institution"],
                     "address": place(e.get("area", "") + ", " + e["city"] if e.get("area") else e["city"], e.get("state", ""))} for e in current],
        "hasOccupation": [{"@type": "Occupation", "name": d["doctor_title"]}] +
                         [{"@type": "Occupation", "name": f'{t["role"]}, Department of {t["department"]}, {t["institution"]}, {t["city"]}' +
                           (f' (since {t["since"]})' if t.get("since") else "")} for t in a.get("teaching", [])],
        "alumniOf": [{"@type": "CollegeOrUniversity", "name": e["institution"], "address": place(e["city"], e.get("state", ""))}
                     for e in a.get("education", [])],
        "hasCredential": creds,
        "memberOf": [{"@type": "Organization", "name": org_name(m)} for m in a.get("memberships", [])],
        "knowsLanguage": [x.strip() for x in a.get("languages", "").split(",") if x.strip()],
        "knowsAbout": list(dict.fromkeys(p["condition"]["name"] for p in condition_pages(site, "en"))),
        "sameAs": [u for u in d.get("profiles", []) if filled(u)],
    }
    out = [clean({"@context": "https://schema.org", "@type": "ProfilePage", "url": site.abs(page["path"]),
                  "inLanguage": LANGS[page_lang(page)]["html"], "mainEntity": person})]
    for pub in a.get("publications", []):
        doi = f'https://doi.org/{pub["doi"]}' if pub.get("doi") else ""
        if pub.get("type") == "chapter":
            item = {"@type": "Chapter", "name": pub["title"], "isPartOf": {"@type": "Book", "name": pub["venue"]}}
        else:
            item = {"@type": "ScholarlyArticle", "headline": pub["title"], "name": pub["title"],
                    "isPartOf": {"@type": "Periodical", "name": pub["venue"]}}
        item.update({"@context": "https://schema.org", "author": {"@id": pid}, "datePublished": pub.get("year", ""),
                     "url": doi, "sameAs": doi})
        out.append(clean(item))
    return out


def breadcrumbs(site: Site, page: dict) -> list:
    path = page["path"]
    pre = LANGS[page_lang(page)]["prefix"]
    if path in ("/", "/404.html", pre + "/"):
        return []
    crumbs = [(site.t("crumb_home"), pre + "/")]
    parts = [p for p in path[len(pre):].strip("/").split("/") if p]
    for i in range(1, len(parts) + 1):
        sub = pre + "/" + "/".join(parts[:i]) + "/"
        pg = page_by_path(site, sub)
        if pg:
            crumbs.append((pg.get("crumb") or pg.get("nav_label") or pg["h1"], sub))
    return crumbs


def page_ld(site: Site, page: dict) -> list:
    out = []
    kind = page.get("schema")
    lang_tag = LANGS[page_lang(page)]["html"]
    if kind in ("home", "about", "contact"):
        out.append(physician_ld(site))
    if kind == "about":
        out.extend(person_ld(site, page))
    if kind == "home" and page_lang(page) == "en":
        out.append({"@context": "https://schema.org", "@type": "WebSite", "@id": site.abs("/#website"),
                    "name": site.d["brand"], "url": site.abs("/"), "inLanguage": "en-IN",
                    "publisher": {"@id": site.abs("/#physician")}})
    if kind == "resource":
        wp = {"@context": "https://schema.org", "@type": "MedicalWebPage", "name": page["title"], "url": site.abs(page["path"]),
              "description": page["description"], "inLanguage": lang_tag, "audience": "https://schema.org/Patient"}
        if filled(reviewed_on(site, page)):
            wp["lastReviewed"] = reviewed_on(site, page)
            wp["reviewedBy"] = {"@id": site.abs("/#physician")}
        out.append(wp)
    if "condition" in page:
        c = page["condition"]
        wp = {"@context": "https://schema.org", "@type": "MedicalWebPage", "name": page["title"],
              "url": site.abs(page["path"]), "description": page["description"], "inLanguage": lang_tag,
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
# Content-Security-Policy (a <meta>, since GitHub Pages cannot send headers): only this site's own files, plus the
# Google Maps frame a visitor opens on Contact. The one inline script is allowed by its hash. Adding any other
# third-party embed (e.g. a video player) means adding its domain to frame-src here. No form may submit: the health
# checks work in the page, and if their script fails to load the answers must not end up in the page address.
JS_FLAG = 'document.documentElement.className="js"'
CSP = ("default-src 'self'; script-src 'self' 'sha256-"
       + base64.b64encode(hashlib.sha256(JS_FLAG.encode()).digest()).decode()
       + "'; style-src 'self'; img-src 'self' data:; font-src 'self'; connect-src 'self'; "
         "frame-src https://www.google.com https://maps.google.com; object-src 'none'; base-uri 'self'; "
         "form-action 'none'; upgrade-insecure-requests")
NAV = [("nav_home", "/"), ("nav_about", "/about/"), ("nav_areas", "/conditions/"), ("nav_children", "/paediatric-endocrinology/"),
       ("nav_resources", "/resources/"), ("nav_online", "/online-consultation/"), ("nav_contact", "/contact/")]


def nav_html(site: Site, page: dict) -> str:
    items = ""
    home = site.link("/")
    for key, href in NAV:
        href = site.link(href)
        target = page_by_path(site, href)
        if not linkable(site, target, page):
            continue  # never link the menu to a missing or unpublished page
        cur = page["path"] == href or (href != home and page["path"].startswith(href))
        attr = ' aria-current="page"' if cur else ""
        li = ' class="nav-home"' if href == home else ""  # desktop hides Home (the logo links home) to make room
        items += f'<li{li}><a href="{href}"{attr}>{esc(site.t(key))}</a></li>'
    return items


def footer_html(site: Site, page: dict) -> str:
    d = site.d
    cond_links = "".join(f'<li><a href="{p["path"]}">{esc(p["condition"]["card_title"])}</a></li>' for p in condition_pages(site)
                         if linkable(site, p, page))
    locs = "".join(f'<li><strong>{T(site.loc(l, "name"))}</strong><br>{address_lines(site, l, short=True)}</li>' for l in d["locations"])
    res = page_by_path(site, site.link("/resources/"))
    res_html = (f'<p class="f-h f-h2">{esc(site.t("f_resources"))}</p><ul class="f-links"><li><a href="{site.link("/resources/")}">{site.t("f_res_link")}</a></li></ul>'
                if linkable(site, res, page) else "")
    docs_pg = page_by_path(site, "/for-doctors/")  # English-only page: footer link on English pages only
    if site.lang == "en" and linkable(site, docs_pg, page):
        res_html += '<p class="f-h f-h2">For doctors</p><ul class="f-links"><li><a href="/for-doctors/">Referring a patient</a></li></ul>'
    legal = "".join(f'<a href="{site.link(u) if linkable(site, page_by_path(site, site.link(u)), page) else u}">{esc(site.t(k))}</a>'
                    for k, u in (("privacy", "/privacy/"), ("disclaimer", "/disclaimer/")))
    online = page_by_path(site, site.link("/online-consultation/"))
    online_li = (f'<li><a href="{site.link("/online-consultation/")}">{ICONS["video"]} {esc(site.t("f_online"))}</a></li>'
                 if linkable(site, online, page) else "")
    gst = f'<span>GSTIN {esc(d["gstin"])}</span>' if d.get("show_gstin") else ""
    return f"""
<footer class="site-footer">
  <div class="wrap footer-grid">
    <div>
      <p class="f-brand">{T(d["brand"])}</p>
      <p>{T(site.f("doctor_name"))}, {T(site.f("doctor_title"))}<br>{T(site.f("qualifications"))}</p>
      <p class="reg">{ICONS["id"]}<span>{registration_line(site)}</span></p>
      <ul class="f-links"><li><a href="{site.link("/about/")}">{esc(site.t("f_about"))}</a></li></ul>
    </div>
    <div>
      <p class="f-h">{esc(site.t("f_areas"))}</p>
      <ul class="f-links">{cond_links}</ul>
      {res_html}
    </div>
    <div>
      <p class="f-h">{esc(site.t("f_contact"))}</p>
      <ul class="f-links">
        <li><a href="{esc(site.tel_href)}">{ICONS["phone"]} {esc(site.phone_disp)}</a></li>
        <li><a href="{esc(site.wa_href)}" target="_blank" rel="noopener">{ICONS["whatsapp"]} {esc(site.t("whatsapp"))}</a></li>
        {online_li}
        <li><a href="{site.link("/contact/")}">{ICONS["clock"]} {esc(site.t("visit_times"))}</a></li>
      </ul>
      <ul class="f-locs">{locs}</ul>
    </div>
  </div>
  <div class="wrap f-bottom">
    <p>{site.t("f_disclaimer")}</p>
    <p class="f-meta"><span>© {T(d["brand"])}</span>{gst}{legal}</p>
  </div>
</footer>"""


def faq_html(site: Site, page: dict) -> str:
    if not page.get("faq"):
        return ""
    # Optional page settings: "faq_heading" replaces the usual heading, "faq_open" shows the first answer.
    items = "".join(f'<details class="faq"{" open" if i == 0 and page.get("faq_open") else ""}><summary>{esc(q)}</summary><div>{a}</div></details>'
                    for i, (q, a) in enumerate(page["faq"]))
    return f'<section class="section faq-sec" aria-labelledby="faq-h"><div class="wrap narrow"><h2 id="faq-h">{esc(page.get("faq_heading") or site.t("faq"))}</h2>{items}</div></section>'


def review_line(site: Site, reviewed: str) -> str:
    if filled(reviewed):
        about = f'<a href="{site.link("/about/")}">{esc(site.f("doctor_name"))}</a>'
        return esc(site.t("reviewed_by", doctor="{doctor}", date=site.date(reviewed))).replace("{doctor}", about)
    return f'<mark class="ph">{esc(site.t("review_pending"))}</mark>'


def contact_para(site: Site) -> str:
    phone = f'<a href="{esc(site.tel_href)}">{esc(site.phone_disp)}</a>'
    return site.t("contact_para", phone=phone, reception=hospital_reception(site))


def condition_footer(site: Site, page: dict) -> str:
    c = page["condition"]
    reviewed = reviewed_on(site, page)
    rev = review_line(site, reviewed)
    related = page.get("related", [])
    rel = ""
    if related:
        rel = f'<section class="section tint"><div class="wrap"><h2>{esc(site.t("related"))}</h2>{conditions_grid(site, exclude=page["path"], only=related)}</div></section>'
    res_items = ""
    for slug in page.get("resources", []):
        rp = page_by_path(site, site.link(f"/resources/{slug}/"))
        if linkable(site, rp, page):
            res_items += f'<li><a href="{rp["path"]}">{esc(rp.get("crumb") or rp["h1"])} {ICONS["arrow"]}</a></li>'
    res_box = (f'<div class="res-box"><h2>{esc(site.t("helpful_resources"))}</h2><ul class="aside-links">{res_items}</ul></div>' if res_items else "")
    return f"""
<section class="section section-follow">
  <div class="wrap narrow">
    {res_box}
    <div class="cta-box">
      <h2>{esc(site.t("questions_about", topic=c["short"]))}</h2>
      <p>{contact_para(site)}{site.t("bring_reports")}</p>
      {cta_buttons(site)}
      {visit_links(site)}
    </div>
    <p class="note med-note">{rev} {esc(site.t("general_info"))}</p>
  </div>
</section>
{faq_html(site, page)}
{rel}"""


def resource_footer(site: Site, page: dict) -> str:
    """Bottom of a Patient Resources page: contact box and the doctor's review line."""
    reviewed = reviewed_on(site, page)
    rev = review_line(site, reviewed)
    return f"""
<section class="section section-follow">
  <div class="wrap narrow">
    <div class="cta-box">
      <h2>{esc(page.get("cta_heading") or site.t("cta_result"))}</h2>
      <p>{contact_para(site)}</p>
      {cta_buttons(site)}
    </div>
    <p class="note med-note">{rev} {esc(site.t("general_info"))}{esc(site.t("nothing_stored")) if page.get("script") else ""}</p>
  </div>
</section>
{faq_html(site, page)}"""


def closing_box(site: Site, page: dict) -> str:
    """Contact box at the end of any other page with "cta_heading" and "cta_text" in its header ({phone} is filled in)."""
    phone = f'<a href="{esc(site.tel_href)}">{esc(site.phone_disp)}</a>'
    return f"""
<section class="section section-follow">
  <div class="wrap narrow">
    <div class="cta-box">
      <h2>{esc(page["cta_heading"])}</h2>
      <p>{esc(page["cta_text"]).replace("{phone}", phone)}</p>
      {cta_buttons(site)}
    </div>
  </div>
</section>"""


def crumbs_html(site: Site, page: dict) -> str:
    bc = breadcrumbs(site, page)
    if len(bc) < 2:
        return ""
    parts = []
    for i, (n, u) in enumerate(bc):
        parts.append(f'<li><a href="{u}">{esc(n)}</a></li>' if i < len(bc) - 1 else f'<li aria-current="page">{esc(n)}</li>')
    return f'<nav class="crumbs wrap" aria-label="{esc(site.t("crumb_aria"))}"><ol>{"".join(parts)}</ol></nav>'


HREF_RE = re.compile(r'(<a\b[^>]*?)href="(/[^"#?]*)([^"]*)"([^>]*>)')


def localise_links(site: Site, page: dict, html_text: str) -> str:
    """Marathi page bodies use the English paths (href="/about/"); point each one at its Marathi page when that exists.
    A link marked hreflang="en-IN" deliberately stays on the English page."""
    if page_lang(page) == "en":
        return html_text

    def sub(m):
        pre, path, rest, post = m.groups()
        if path.startswith(("/mr/", "/assets/")) or "hreflang=" in pre + post:
            return m.group(0)
        if linkable(site, page_by_path(site, "/mr" + path), page):
            return f'{pre}href="/mr{path}{rest}"{post}'
        return m.group(0)
    return HREF_RE.sub(sub, html_text)


NEWTAB_RE = re.compile(r'(<a\b[^>]*target="_blank"[^>]*>)(.*?)(</a>)', re.S)


def mark_new_tabs(html_text: str, note: str = " (opens in a new tab)") -> str:
    """Tell screen-reader users which links open a new tab (WhatsApp, Maps, Google, hospital site)."""
    def sub(m):
        open_tag, inner, close = m.groups()
        if "aria-label=" in open_tag:
            return re.sub(r'aria-label="([^"]*)"', lambda a: f'aria-label="{a.group(1)}{note}"', open_tag, count=1) + inner + close
        return open_tag + inner + f'<span class="sr-only">{note}</span>' + close
    return NEWTAB_RE.sub(sub, html_text)


def render_page(site: Site, page: dict, css_v: str, js_v: str) -> str:
    d = site.d
    tokens = build_tokens(site, page)
    body = render_tokens(page["_body"], tokens, page["_src"])
    if "condition" in page:
        body += condition_footer(site, page)
    elif page.get("schema") == "resource":
        body += resource_footer(site, page)
    else:
        body += faq_html(site, page)
        if page.get("cta_heading"):
            body += closing_box(site, page)
    body = localise_links(site, page, body)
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
    lang = page_lang(page)
    alt = page_by_path(site, counterpart(page["path"]))
    alt_ok = linkable(site, alt, page) or (PREVIEW_MR and alt is not None)
    hreflang = ""
    if alt and not alt.get("noindex") and not page.get("noindex") and site.domain_known:
        en_p, mr_p = (page["path"], alt["path"]) if lang == "en" else (alt["path"], page["path"])
        hreflang = (f'<link rel="alternate" hreflang="en-IN" href="{esc(site.abs(en_p))}">\n'
                    f'<link rel="alternate" hreflang="mr-IN" href="{esc(site.abs(mr_p))}">\n'
                    f'<link rel="alternate" hreflang="x-default" href="{esc(site.abs(en_p))}">')
    # A page's own stylesheet ("css") and script(s) ("script": one name or a list), after the shared ones.
    scripts = page.get("script") or []
    page_js = "\n".join(f'<script src="/assets/js/{esc(s)}?v={file_hash(DOCS / "assets/js" / s)}" defer></script>'
                        for s in ([scripts] if isinstance(scripts, str) else scripts))
    page_css = "".join(f'<link rel="stylesheet" href="/assets/css/{esc(c)}?v={file_hash(DOCS / "assets/css" / c)}">\n'
                       for c in EXTRA_CSS[lang] + ([page["css"]] if page.get("css") else []))
    other = "en" if lang == "mr" else "mr"
    switch = (f'<a class="lang-switch" href="{alt["path"]}" lang="{LANGS[other]["html"]}" hreflang="{LANGS[other]["html"]}" '
              f'aria-label="{esc(site.t("switch_aria"))}">{esc(site.t("switch_label"))}</a>') if alt_ok else ""
    return f"""<!doctype html>
<html lang="{LANGS[lang]["html"]}" class="no-js">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{CSP}">
<script>{JS_FLAG}</script>
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{esc(title)}</title>
<meta name="description" content="{esc(page["description"])}">
{robots}
{canon}
{hreflang}
<meta name="theme-color" content="#7D3082" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#1B141F" media="(prefers-color-scheme: dark)">
<meta name="color-scheme" content="light dark">
<meta name="format-detection" content="telephone=no">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{esc(d["brand"])}">
<meta property="og:locale" content="{LANGS[lang]["og"]}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(page["description"])}">
{og_url}
<meta property="og:image" content="{esc(site.abs(share_image(page)))}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/favicon.ico" sizes="48x48">
<link rel="icon" type="image/png" sizes="32x32" href="/assets/img/favicon-32.png">
<link rel="apple-touch-icon" href="/assets/img/apple-touch-icon.png">
<link rel="manifest" href="/site.webmanifest">
{"".join(f'<link rel="preload" href="/assets/fonts/{f}" as="font" type="font/woff2" crossorigin>' + chr(10) for f in FONT_FILES[lang])}<link rel="stylesheet" href="/assets/css/site.css?v={css_v}">
{page_css}{ld}
</head>
<body class="{esc((page.get("body_class", "") + (" is-condition" if "condition" in page else "")).strip())}">
<a class="skip" href="#main">{esc(site.t("skip"))}</a>
{banner}
<header class="site-header">
  <div class="wrap header-in">
    <a class="brand" href="{site.link("/")}" aria-label="{esc(d["brand"])}: {esc(site.t("home_aria"))}"><picture><source srcset="/assets/img/logo-header-dark.webp" media="screen and (prefers-color-scheme: dark)"><img src="/assets/img/logo-header.webp" width="259" height="56" alt="{esc(d["brand"])}"></picture></a>
    {switch}
    <button class="nav-toggle" type="button" aria-expanded="false" aria-controls="site-nav" data-close="{esc(site.t("close"))}">{ICONS["menu"]}{ICONS["close"]}<span>{esc(site.t("menu"))}</span></button>
    <nav id="site-nav" class="site-nav" aria-label="{esc(site.t("nav_aria"))}">
      <ul>{nav_html(site, page)}</ul>
      {btn_whatsapp(site, site.t("whatsapp"), "btn-sm nav-wa")}
    </nav>
  </div>
</header>
<main id="main">
{crumbs_html(site, page)}
{body}
</main>
{footer_html(site, page)}
<a class="wa-float" href="{esc(site.wa_href)}" target="_blank" rel="noopener" aria-label="{esc(site.t("wa_float_aria"))}">{ICONS["whatsapp"]}</a>
{action_bar(site, page)}
<script src="/assets/js/site.js?v={js_v}" defer></script>
{page_js}
</body>
</html>
"""


# ---------------------------------------------------------------- output
def out_path(page: dict) -> Path:
    p = page["path"]
    if p.endswith(".html"):
        return DOCS / p.lstrip("/")
    return DOCS / p.strip("/") / "index.html" if p != "/" else DOCS / "index.html"


def main_hash(page_html: str) -> str:
    """Fingerprint of what a reader sees in the page's <main>: its text and image alt text. Header, footer, stylesheet
    and markup-only changes (classes, ARIA, lang tags) do not re-date a page; a wording change does."""
    m = re.search(r'<main id="main">(.*)</main>', page_html, re.S)
    main = m.group(1) if m else page_html
    alts = " ".join(re.findall(r'\balt="([^"]*)"', main))
    text = re.sub(r"<[^>]+>", "", re.sub(r"<(script|style)\b.*?</\1>", " ", main, flags=re.S))
    text = " ".join(html.unescape(text + " " + alts).split())
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def first_published(src: Path, today: dt.date) -> str:
    """Date of the last commit that touched the page source (used once, when a page first enters lastmod.json)."""
    try:
        out = subprocess.run(["git", "log", "-1", "--format=%cs", "--", str(src)], cwd=ROOT,
                             capture_output=True, text=True, timeout=20).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        out = ""
    return out or today.isoformat()


_ENT = r"&(?:#\d+|#x[0-9a-fA-F]+|[a-zA-Z]+);"
_WORD = r"[A-Za-z][A-Za-z0-9]*"
_LATIN_RUN = re.compile(rf"(?<![&#\w]){_WORD}(?:(?:\s+|\s*(?:{_ENT}|[/\-–,.’'+])\s*)[A-Za-z0-9][A-Za-z0-9]*)*")
_SKIP = {"script", "style", "svg", "title", "textarea", "option"}


def open_conjuncts(page_html: str) -> str:
    """Marathi headings: the heading font (Tiro) stacks a tiny, blurred sa under the ta in "reports". A zero-width
    non-joiner after the halant keeps the letters side by side, as the text font already does."""
    return re.sub(r"<h([1-3])\b.*?</h\1>", lambda m: m.group(0).replace("\u091f\u094d\u0938", "\u091f\u094d\u200c\u0938"),
                  page_html, flags=re.S)


def mark_english(page_html: str) -> str:
    """Marathi pages: wrap runs of English words in the body text in <span lang="en">, so screen readers read
    "(Diabetes)" or "WhatsApp" with an English voice. Tags, attributes, scripts, SVG and elements that already
    carry a lang attribute are left alone.

    The page must look exactly the same. Many links, buttons, labels and address lines are flex boxes, where a run
    of text (with any <br> inside it) forms one item; a new element in the middle would split it into several
    items. So each stretch of text and <br> that gets marked is first wrapped whole in one plain <span>."""
    m = re.search(r"<body[^>]*>", page_html)
    if not m:
        return page_html
    out, skip, seg = [page_html[:m.end()]], [], []  # skip: open tags whose text is left alone; seg: text + <br>

    def flush():
        if not seg:
            return
        raw = "".join(seg)
        seg.clear()
        texts = re.split(r"(<br\s*/?>)", raw)
        marked = "".join(t if t.startswith("<br") else
                         _LATIN_RUN.sub(lambda r: f'<span lang="en">{r.group(0)}</span>', t) for t in texts)
        core = raw.strip()
        if marked == raw:
            out.append(raw)
        elif _LATIN_RUN.fullmatch(core):  # one English run and nothing else: its own span is the whole item
            out.append(marked)
        else:
            lead, trail = raw[:len(raw) - len(raw.lstrip())], raw[len(raw.rstrip()):]
            out.append(lead + f"<span>{marked.strip()}</span>" + trail)

    for part in re.split(r"(<[^>]+>)", page_html[m.end():]):
        if not part:
            continue
        if part.startswith("<"):
            if not skip and re.fullmatch(r"<br\s*/?>", part):
                seg.append(part)
                continue
            flush()
            t = re.match(r"<(/?)([a-zA-Z][\w-]*)", part)
            if t:
                closing, name = t.group(1) == "/", t.group(2).lower()
                if closing:
                    if skip and skip[-1] == name:
                        skip.pop()
                elif not part.endswith("/>") and (name in _SKIP or skip and skip[-1] == name
                                                  or re.search(r'\slang="', part)):
                    skip.append(name)
            out.append(part)
        elif skip:
            out.append(part)
        else:
            seg.append(part)
    flush()
    return "".join(out)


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
    hashes: dict = {}

    for page in site.pages:
        site.lang = page_lang(page)  # all generated text, links and facts follow the page's language
        site.wa_href = wa_link(site, page)  # every WhatsApp link on this page uses its own message
        page_html = mark_new_tabs(render_page(site, page, css_v, js_v), site.t("new_tab"))
        if site.lang == "mr":
            page_html = open_conjuncts(mark_english(page_html))
        write(out_path(page), page_html, written)
        hashes[page["path"]] = main_hash(page_html.replace("\u200c", ""))  # a display fix, not a change of wording

    # sitemap + robots
    urls = ""
    known = json.loads(LASTMOD.read_text(encoding="utf-8")) if LASTMOD.exists() else {}
    dates: dict = {}
    for page in site.pages:
        if page["path"].endswith(".html") or page.get("noindex"):
            continue
        entry, h = known.get(page["path"]), hashes[page["path"]]
        if entry and entry["hash"] == h:
            lastmod = entry["date"]
        else:
            lastmod = first_published(page["_src"], site.today) if not entry else site.today.isoformat()
        dates[page["path"]] = {"hash": h, "date": lastmod}
        urls += f"  <url><loc>{esc(site.abs(page['path']))}</loc><lastmod>{lastmod}</lastmod></url>\n"
    write(DOCS / "sitemap.xml", f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}</urlset>\n', written)
    if DOCS == ROOT / "docs" and dates != known:  # preview builds never change the recorded dates
        LASTMOD.write_text(json.dumps(dates, indent=1, sort_keys=True) + "\n", encoding="utf-8")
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
