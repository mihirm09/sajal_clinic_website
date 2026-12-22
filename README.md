# Dr Sajal's Diabetes Thyroid and Hormone Care — website

A static website (plain HTML/CSS, no framework) at https://drsajalkamat.com, in English and Marathi (`/mr/`). It is published free on GitHub Pages from the `docs/` folder.

## Everyday edits
1. Change facts (phone, WhatsApp, timings, address, registration, reviews link) in **`site.json`**.
   Change page text in **`pages/`** (one file per page; Marathi pages in `pages/mr/`, same file names).
   Marathi menu, footer and button text is in **`i18n/mr.json`**.
2. Rebuild and check:
   ```bash
   python3 tools/build.py
   python3 tools/check.py
   ```
3. Preview: `cd docs && python3 -m http.server 8790` → open http://127.0.0.1:8790
4. Publish: commit and push; GitHub Pages updates in about a minute.

## Draft mode and hidden pages
While `site.json` contains `[[placeholders]]` or `to_confirm` items, every page is built with
`noindex` and a yellow draft banner, so Google will not index an unfinished site. `tools/build.py`
lists what is still missing.

A single page can be kept hidden (out of the menu, footer and sitemap) with `"noindex": true` in its
meta header, for example a new medical page waiting for the doctor's review.

## Clinic timings format
In `site.json` → `locations[n].hours`, e.g.
`{"days": ["Mo","Tu","We"], "opens": "17:30", "closes": "19:00"}`.
Optional: `"label"` (shown with the times) and `"online": true` (shown on the site but not given to
Google as opening hours). Days not listed show as Closed.

## Dark mode
The site follows the phone or computer setting. Colours are CSS variables at the top of
`docs/assets/css/site.css`, with one dark block (screen only, so printing stays light). Use the
variables rather than fixed colours, and check both modes after a CSS change.

## Images and other tools
Image tools need Pillow (and numpy for the dark logo), installed in the git-ignored `.venv`.

| Command | What it makes |
|---|---|
| `.venv/bin/python tools/make_assets.py` | Header logo, favicons, app icons and default share image, from `source/Sajal_Clinic_Logo.jpeg` |
| `.venv/bin/python tools/make_dark_logo.py` | The dark-mode versions of the logos |
| `.venv/bin/python tools/make_photo.py` | The doctor's photo at 160, 600 and 900 px, from `source/Sajal_Photo.jpeg` (then re-run the share cards) |
| `.venv/bin/python tools/make_share_cards.py` | A link-preview card for each published English page (re-run after adding a page or changing a heading) |
| `python3 tools/check_live.py` | Checks the live site: DNS, certificate expiry, redirects. Also runs every Monday on GitHub |

## Other folders
These are working material, not part of the website:
- `front-office/`: WhatsApp review message and QR card, WhatsApp Business setup guide
- `google-posts/`: Google Business Profile posts (paused 22 Dec 2026)
- `videos/`: scripts for the clinic's short videos
