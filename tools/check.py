"""Check the built site in docs/ (run after tools/build.py).

    python3 tools/check.py

Standard library only. Fails (exit 1) on: broken internal links or images, pages missing from the
sitemap, invalid JSON-LD, missing/duplicate <title>/description, not exactly one <h1>,
images without alt, missing or out-of-date link-preview cards, published pages linking to unpublished drafts (except HIDDEN_LINK_OK), and WhatsApp/phone links that are still pending while the site claims to be READY.
Warns on long titles/descriptions.
"""
from __future__ import annotations

import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse, unquote

ROOT = Path(__file__).resolve().parent.parent
# Hidden pages that published pages may link to on purpose (the GST app's OAuth home page, linked from Privacy).
HIDDEN_LINK_OK = {"/gst-bill-manager/"}
DOCS = ROOT / "docs"


class P(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links, self.imgs, self.h1, self.ld, self.meta = [], [], 0, [], {}
        self.og_image = ""
        self.title, self._in_title, self._in_ld, self._buf = "", False, False, ""

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "a" and "href" in a:
            self.links.append(a["href"])
        if tag == "link" and a.get("rel") in ("stylesheet", "icon", "apple-touch-icon", "manifest"):
            self.links.append(a.get("href", ""))
        if tag == "script" and a.get("src"):
            self.links.append(a["src"])
        if tag == "img":
            self.imgs.append(a)
            self.links.append(a.get("src", ""))
        if tag == "h1":
            self.h1 += 1
        if tag == "title":
            self._in_title = True
        if tag == "meta" and a.get("property") == "og:image":
            self.og_image = a.get("content", "")
        if tag == "meta" and a.get("name"):
            self.meta[a["name"]] = a.get("content", "")
        if tag == "script" and a.get("type") == "application/ld+json":
            self._in_ld, self._buf = True, ""

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        if tag == "script" and self._in_ld:
            self.ld.append(self._buf)
            self._in_ld = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        if self._in_ld:
            self._buf += data


def resolve(href: str) -> Path | None:
    u = urlparse(href)
    if u.scheme or href.startswith(("#", "mailto:", "tel:")) or not href:
        return None
    path = unquote(u.path)
    if not path.startswith("/"):
        return None  # all site links are root-relative by design
    target = DOCS / path.lstrip("/")
    if path.endswith("/"):
        target = target / "index.html"
    return target


def share_card_errors(url_path: str, og_image: str, metas: dict, cards: dict) -> list:
    """The preview picture must exist; published English pages need an up-to-date card of their own."""
    img = urlparse(og_image).path
    if not img or not (DOCS / img.lstrip("/")).exists():
        return [f"{url_path}: link-preview image missing ({og_image or 'none'})"]
    meta = metas.get(url_path, {})
    if url_path.startswith("/mr/") or url_path == "/404.html" or meta.get("noindex") or meta.get("hidden"):
        return []
    own = img.startswith("/assets/img/share/")
    if meta.get("share_card") is False:
        return [f"{url_path}: share_card is false but the page uses {img}"] if own else []
    if not own or cards.get(url_path) != meta.get("h1"):
        return [f"{url_path}: link-preview card missing or out of date (run tools/make_share_cards.py, then build)"]
    return []


def page_metas() -> dict:
    out = {}
    for f in (ROOT / "pages").rglob("*.html"):
        m = re.match(r"\s*<!--meta\s*(\{.*?\})\s*-->", f.read_text(encoding="utf-8"), re.S)
        if m:
            meta = json.loads(m.group(1))
            out[meta["path"]] = meta
    return out


def hidden_paths() -> set:
    """Pages whose <!--meta--> sets "noindex": true are deliberately left out of the sitemap."""
    return {path for path, meta in page_metas().items() if meta.get("noindex")}


def main() -> int:
    errors, warnings = [], []
    pages = sorted(DOCS.rglob("*.html"))
    sitemap = (DOCS / "sitemap.xml").read_text()
    sm_paths = {urlparse(u).path for u in re.findall(r"<loc>(.*?)</loc>", sitemap)}
    hidden = hidden_paths()
    metas = page_metas()
    cards = json.loads((ROOT / "tools" / "share_cards.json").read_text(encoding="utf-8"))
    titles, descs = {}, {}
    draft = None
    for f in pages:
        rel = "/" + f.relative_to(DOCS).as_posix()
        url_path = rel[: -len("index.html")] if rel.endswith("index.html") else rel
        text = f.read_text(encoding="utf-8")
        p = P()
        p.feed(text)
        is_draft = "noindex" in p.meta.get("robots", "")
        if url_path != "/404.html":
            draft = is_draft if draft is None else draft
        for href in p.links:
            t = resolve(href)
            if t is not None and not t.exists():
                errors.append(f"{url_path}: broken link {href}")
            hp = urlparse(href).path
            if not is_draft and t is not None and hp in hidden and hp not in HIDDEN_LINK_OK:
                errors.append(f"{url_path}: published page links to an unpublished draft {href}")
        errors += share_card_errors(url_path, p.og_image, metas, cards)
        for img in p.imgs:
            if "alt" not in img:
                errors.append(f"{url_path}: <img src={img.get('src')}> has no alt attribute")
        if p.h1 != 1:
            errors.append(f"{url_path}: has {p.h1} <h1> elements (want 1)")
        if not p.title.strip():
            errors.append(f"{url_path}: missing <title>")
        desc = p.meta.get("description", "")
        if not desc:
            errors.append(f"{url_path}: missing meta description")
        if url_path != "/404.html":
            if url_path in hidden:
                if url_path in sm_paths:
                    errors.append(f"{url_path}: marked noindex but listed in sitemap.xml")
                if "noindex" not in p.meta.get("robots", ""):
                    errors.append(f"{url_path}: marked noindex but has no robots noindex meta")
            elif url_path not in sm_paths:
                errors.append(f"{url_path}: not in sitemap.xml")
            if len(p.title) > 70:
                warnings.append(f"{url_path}: title is {len(p.title)} chars (Google shows ~60)")
            if len(desc) > 170:
                warnings.append(f"{url_path}: description is {len(desc)} chars (Google shows ~155)")
            if p.title in titles:
                errors.append(f"{url_path}: duplicate title with {titles[p.title]}")
            if desc in descs:
                errors.append(f"{url_path}: duplicate description with {descs[desc]}")
            titles[p.title], descs[desc] = url_path, url_path
        for i, block in enumerate(p.ld):
            try:
                data = json.loads(block)
                if "@context" not in data or "@type" not in data:
                    errors.append(f"{url_path}: JSON-LD #{i + 1} lacks @context/@type")
            except json.JSONDecodeError as e:
                errors.append(f"{url_path}: JSON-LD #{i + 1} invalid: {e}")
        if not is_draft:
            if "pending" in text and ("#whatsapp-number-pending" in text or "#phone-pending" in text):
                errors.append(f"{url_path}: READY build but WhatsApp/phone link is pending")
            if 'class="ph"' in text:
                errors.append(f"{url_path}: READY build but page still shows a placeholder mark")
    for u in sm_paths:
        t = resolve(u if u.startswith("/") else "/" + u)
        if t is not None and not t.exists():
            errors.append(f"sitemap lists {u} but the page does not exist")

    print(f"Checked {len(pages)} pages · mode: {'DRAFT (noindex)' if draft else 'READY (indexable)'}")
    for w in warnings:
        print("  warn:", w)
    for e in errors:
        print("  ERROR:", e)
    print("OK" if not errors else f"{len(errors)} error(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
