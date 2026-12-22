#!/usr/bin/env python3
"""Known-answer tests for the Patient Resources health checks (docs/assets/js/tools.js).

Runs the real tools.js in headless Chrome, so a later edit that breaks a formula, a cut-off or a range check
fails here (and in the push check) instead of going live. Stdlib only.

    python3 tools/test_tools.py          # set CHROME=/path/to/chrome if Chrome is not found
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS_JS = ROOT / "docs" / "assets" / "js" / "tools.js"

# (expression on window.ClinicTools as C, expected value). Sources: IDRS (Mohan 2005), WHO Asian BMI cut-offs,
# IDF/ICMR Asian Indian waist limits, ADAG eAG formula. Edge values sit exactly on each cut-off.
CASES = [
    ("C.idrsLevel(0)", "low"), ("C.idrsLevel(20)", "low"), ("C.idrsLevel(30)", "medium"),
    ("C.idrsLevel(50)", "medium"), ("C.idrsLevel(60)", "high"), ("C.idrsLevel(100)", "high"),
    ("Math.round(C.bmi(170, 70) * 10) / 10", 24.2), ("Math.round(C.bmi(160, 50) * 10) / 10", 19.5),
    ("C.bmiLevel(18.4)", "under"), ("C.bmiLevel(18.5)", "healthy"), ("C.bmiLevel(22.9)", "healthy"),
    ("C.bmiLevel(23)", "over"), ("C.bmiLevel(24.9)", "over"), ("C.bmiLevel(25)", "obese"),
    ("C.waistLimit('f')", 80), ("C.waistLimit('m')", 90),
    ("C.waistOk(8)", False), ("C.waistOk(40)", True), ("C.waistOk(200)", True), ("C.waistOk(850)", False),
    ("C.heightOk(99)", False), ("C.heightOk(170)", True), ("C.weightOk(24)", False), ("C.weightOk(70)", True),
    ("C.eagMg(5)", 97), ("C.eagMg(6)", 126), ("C.eagMg(7)", 154), ("C.eagMg(8)", 183), ("C.eagMg(10)", 240),
    ("C.eagMmol(6)", 7.0), ("C.eagMmol(7)", 8.5), ("C.eagMmol(10)", 13.3), ("C.a1cFromMg(125.5)", 6.0),
    ("C.a1cFromMg(154)", 7), ("C.a1cFromMg(126)", 6), ("C.a1cFromMg(240)", 10),
    ("C.a1cLevel(5.6)", "low"), ("C.a1cLevel(5.7)", "medium"), ("C.a1cLevel(6.4)", "medium"),
    ("C.a1cLevel(6.5)", "high"),
    ("C.a1cOk(3.9)", False), ("C.a1cOk(18)", True), ("C.glucoseOk(49)", False), ("C.glucoseOk(450)", True),
]

# Whole-form checks on a copy of the BMI form: (height, weight, waist, sex, expected class, text the result must contain)
FORM_CASES = [
    ("170", "70", "", "", "level-medium", "24.2"),
    ("170", "60", "", "", "level-low", "20.8"),
    ("170", "60", "8", "f", "level-info", "waist size between 40 and 200"),
    ("170", "60", "85", "f", "level-medium", "at or above 80"),
    ("170", "60", "85", "m", "level-low", "below the 90"),
    ("170", "60", "85", "", "level-low", "Select female or male"),
    ("50", "60", "", "", "level-info", "height between 100 and 230"),
]

PAGE = """<!doctype html><html lang="en"><meta charset="utf-8"><body>
<form id="bmi-form"><input id="bmi-height"><input id="bmi-weight"><input id="bmi-waist">
<input type="radio" name="sex" value="f" id="sf"><input type="radio" name="sex" value="m" id="sm"></form>
<div id="bmi-result" hidden tabindex="-1"></div><pre id="out"></pre>
<script src="TOOLS_JS"></script>
<script>
var C = window.ClinicTools, out = [], fails = 0;
function same(a, b) { return JSON.stringify(a) === JSON.stringify(b); }
CASES.forEach(function (c) {
  var got; try { got = eval(c[0]); } catch (e) { got = "error: " + e.message; }
  if (!same(got, c[1])) { fails++; out.push("FAIL " + c[0] + " = " + JSON.stringify(got) + ", expected " + JSON.stringify(c[1])); }
});
FORM_CASES.forEach(function (c) {
  document.getElementById("bmi-height").value = c[0];
  document.getElementById("bmi-weight").value = c[1];
  document.getElementById("bmi-waist").value = c[2];
  document.getElementById("sf").checked = c[3] === "f";
  document.getElementById("sm").checked = c[3] === "m";
  document.getElementById("bmi-form").dispatchEvent(new Event("submit", { cancelable: true }));
  var box = document.getElementById("bmi-result");
  if (box.className.indexOf(c[4]) < 0 || box.textContent.indexOf(c[5]) < 0) {
    fails++; out.push("FAIL form " + JSON.stringify(c.slice(0, 4)) + ": got " + box.className + " / " + box.textContent.slice(0, 120));
  }
});
out.push((fails ? "FAILED " + fails : "PASSED " + (CASES.length + FORM_CASES.length)) + " of " + (CASES.length + FORM_CASES.length));
document.getElementById("out").textContent = out.join("\\n");
</script></body></html>"""


def find_chrome():
    for c in [os.environ.get("CHROME"), "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
              shutil.which("google-chrome"), shutil.which("google-chrome-stable"), shutil.which("chromium"),
              shutil.which("chromium-browser")]:
        if c and Path(c).exists():
            return c
    sys.exit("Chrome not found: set CHROME=/path/to/chrome")


def main():
    import json
    py = lambda v: json.dumps(v)
    cases_js = "[" + ",".join("[%s,%s]" % (py(e), py(v)) for e, v in CASES) + "]"
    forms_js = "[" + ",".join(py(list(c)) for c in FORM_CASES) + "]"
    html = (PAGE.replace("TOOLS_JS", TOOLS_JS.as_uri())
            .replace("CASES.forEach", "var CASES = %s, FORM_CASES = %s;\nCASES.forEach" % (cases_js, forms_js), 1))
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "test.html"
        page.write_text(html, encoding="utf-8")
        res = subprocess.run([find_chrome(), "--headless=new", "--disable-gpu", "--no-sandbox",
                              "--allow-file-access-from-files", "--user-data-dir=" + str(Path(tmp) / "profile"),
                              "--virtual-time-budget=3000", "--dump-dom", page.as_uri()],
                             capture_output=True, text=True, timeout=60)
    dom = res.stdout
    start, end = dom.find('<pre id="out">'), dom.find("</pre>")
    report = dom[start + len('<pre id="out">'):end] if start >= 0 and end > start else ""
    report = report.replace("&gt;", ">").replace("&lt;", "<").replace("&amp;", "&").replace("&quot;", '"')
    print(report or "No result: the test page did not run.\n" + res.stderr[-2000:])
    sys.exit(0 if report.rstrip().split("\n")[-1].startswith("PASSED") else 1)


if __name__ == "__main__":
    main()
