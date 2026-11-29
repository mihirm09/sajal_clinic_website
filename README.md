# Dr Sajal's Diabetes Thyroid and Hormone Care — website

A static website (plain HTML/CSS, no framework) published free on GitHub Pages from the `docs/` folder.

## Everyday edits
1. Change facts (phone, WhatsApp, timings, address, registration, reviews link) in **`site.json`**.
   Change page text in **`pages/`** (one file per page).
2. Rebuild and check:
   ```bash
   python3 tools/build.py
   python3 tools/check.py
   ```
3. Preview: `cd docs && python3 -m http.server 8790` → open http://127.0.0.1:8790
4. Publish: commit and push; GitHub Pages updates in about a minute.

## Draft mode
While `site.json` contains `[[placeholders]]` or `to_confirm` items, every page is built with
`noindex` and a yellow draft banner, so Google will not index an unfinished site. `tools/build.py`
lists what is still missing.

## Clinic timings format
In `site.json` → `locations[n].hours`, e.g.
`{"days": ["Mo","Tu","We","Th","Fr","Sa"], "opens": "17:00", "closes": "20:00"}`.

## Logo / images
`tools/make_assets.py` builds the header logo, favicons and share image from
`source/Sajal_Clinic_Logo.jpeg` (needs Pillow: `.venv/bin/python tools/make_assets.py`).
