#!/usr/bin/env python3
"""Known-answer tests for the Patient Resources health checks (docs/assets/js/tools.js) and the English homepage
(docs/assets/js/home.js: risk check, WhatsApp message, clinic hours panel). Run tools/build.py first.

Runs the real scripts in headless Chrome, so a later edit that breaks a formula, a cut-off or a range check
fails here (and in the push check) instead of going live. Stdlib only.

    python3 tools/test_tools.py          # set CHROME=/path/to/chrome if Chrome is not found
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
TOOLS_JS = ROOT / "docs" / "assets" / "js" / "tools.js"
HOME_JS = ROOT / "docs" / "assets" / "js" / "home.js"
HOME_PAGE = ROOT / "docs" / "index.html"
IDRS_PAGES = [HOME_PAGE, ROOT / "docs" / "resources" / "diabetes-risk-check" / "index.html",
              ROOT / "docs" / "mr" / "index.html", ROOT / "docs" / "mr" / "resources" / "diabetes-risk-check" / "index.html"]
# Indian Diabetes Risk Score points, in the order the choices are shown. All four risk-check forms must match.
IDRS = {"age": [0, 20, 30], "waist": [0, 10, 20], "activity": [0, 10, 20, 30], "family": [0, 10, 20]}

# The message each homepage shows and links to before any choice is made. It must match what home.js writes.
ASK = {"docs/index.html": "Hello Dr Sajal, I would like an appointment at the Pimpri clinic. Please let me know the available times.",
       "docs/mr/index.html": "नमस्कार डॉ. सजल, मला पिंपरी क्लिनिकमध्ये अपॉइंटमेंट हवी आहे. कृपया उपलब्ध वेळ कळवा."}

# (expression on window.ClinicTools as C, expected value). Sources: IDRS (Mohan 2005), WHO Asian BMI cut-offs,
# IDF/ICMR Asian Indian waist limits, ADAG eAG formula. Edge values sit exactly on each cut-off.
CASES = [
    ("C.idrsLevel(0)", "low"), ("C.idrsLevel(20)", "low"), ("C.idrsLevel(30)", "medium"),
    ("C.idrsLevel(50)", "medium"), ("C.idrsLevel(60)", "high"), ("C.idrsLevel(100)", "high"),
    ("Math.round(C.bmi(170, 70) * 10) / 10", 24.2), ("Math.round(C.bmi(160, 50) * 10) / 10", 19.5),
    ("C.bmiLevel(18.4)", "under"), ("C.bmiLevel(18.5)", "healthy"), ("C.bmiLevel(22.9)", "healthy"),
    ("C.bmiLevel(C.bmiShown(C.bmi(170, 66.4)))", "over"), ("C.bmiLevel(C.bmiShown(C.bmi(170, 72.2)))", "obese"),
    ("C.bmiLevel(C.bmiShown(C.bmi(165, 50.3)))", "healthy"),
    ("C.bmiLevel(23)", "over"), ("C.bmiLevel(24.9)", "over"), ("C.bmiLevel(25)", "obese"),
    ("C.waistLimit('f')", 80), ("C.waistLimit('m')", 90),
    ("C.waistOk(8)", False), ("C.waistOk(40)", True), ("C.waistOk(200)", True), ("C.waistOk(850)", False),
    ("C.heightOk(99)", False), ("C.heightOk(170)", True), ("C.weightOk(24)", False), ("C.weightOk(70)", True),
    ("C.eagMg(5)", 97), ("C.eagMg(6)", 126), ("C.eagMg(7)", 154), ("C.eagMg(8)", 183), ("C.eagMg(10)", 240),
    ("C.eagMmol(6)", 7.0), ("C.eagMmol(7)", 8.5), ("C.eagMmol(10)", 13.3), ("C.a1cFromMg(125.5)", 6.0),
    ("C.a1cFromMg(154)", 7), ("C.a1cFromMg(126)", 6), ("C.a1cFromMg(240)", 10),
    ("C.a1cLevel(5.6)", "low"), ("C.a1cLevel(5.7)", "medium"), ("C.a1cLevel(6.4)", "medium"),
    ("C.a1cLevel(6.5)", "high"),
    # Homepage hours panel (H.now) on a fixed test week, not the live timings: Thu online only, Sun closed. Times are UTC.
    ("now('2026-12-23T12:30Z')", "Pimpri clinic, open now|Until 7 pm"),            # Wed 6 pm in India
    ("now('2026-12-23T04:30Z')", "Pimpri clinic today|5:30 to 7 pm"),              # Wed 10 am
    ("now('2026-12-23T19:00Z')", "Online appointments today|5 to 7 pm"),           # already Thu 00:30 in India
    ("now('2026-12-24T12:00Z')", "Online appointments today|Until 7 pm"),          # Thu 5:30 pm
    ("now('2026-12-24T13:30Z')", "Pimpri clinic, next open|Friday, 5:30 to 7 pm"),  # Thu 7 pm exactly
    ("now('2026-12-26T14:00Z')", "Pimpri clinic, next open|Monday, 5:30 to 7 pm"),  # Sat 7:30 pm
    ("now('2026-12-27T06:30Z')", "Pimpri clinic, next open|Monday, 5:30 to 7 pm"),  # Sun
    # The Marathi homepage's words for the same moments (test week times stay in English).
    ("now('2026-12-23T12:30Z', true)", "पिंपरी क्लिनिक, आता सुरू आहे|7 pm पर्यंत"),
    ("now('2026-12-23T04:30Z', true)", "पिंपरी क्लिनिक आज|5:30 to 7 pm"),
    ("now('2026-12-23T19:00Z', true)", "आज: फक्त ऑनलाइन अपॉइंटमेंट|5 to 7 pm"),
    ("now('2026-12-23T14:00Z', true)", "पुढची ऑनलाइन अपॉइंटमेंट|गुरुवार, 5 to 7 pm"),
    ("now('2026-12-27T06:30Z', true)", "पिंपरी क्लिनिक, पुढची वेळ|सोमवार, 5:30 to 7 pm"),
    ("H.message('', 'diabetes', 'clinic')", "Hello Dr Sajal, I would like an appointment at the Pimpri clinic about diabetes. Please let me know the available times."),  # noqa: E501
    ("H.message('', 'मधुमेहाबद्दल', 'clinic', true)", "नमस्कार डॉ. सजल, मला मधुमेहाबद्दल पिंपरी क्लिनिकमध्ये अपॉइंटमेंट हवी आहे. कृपया उपलब्ध वेळ कळवा."),
    ("H.message('माझ्या मुलासाठी/मुलीसाठी', 'थायरॉईडबद्दल', 'video', true)", "नमस्कार डॉ. सजल, मला माझ्या मुलासाठी/मुलीसाठी थायरॉईडबद्दल गुरुवारी व्हिडिओ सल्ला हवा आहे. कृपया उपलब्ध वेळ कळवा."),
    ("H.message('my child', 'thyroid', 'video')", "Hello Dr Sajal, I would like a Thursday video consultation for my child, about thyroid. Please let me know the available times."),  # noqa: E501
    # No topic chosen yet: the message leaves it out (the pages start this way, see main()).
    ("H.message('', null, 'clinic')", ASK["docs/index.html"]), ("H.message('', null, 'clinic', true)", ASK["docs/mr/index.html"]),
    ("H.message('', null, 'video', true)", "नमस्कार डॉ. सजल, मला गुरुवारी व्हिडिओ सल्ला हवा आहे. कृपया उपलब्ध वेळ कळवा."),
    ("H.message('a family member', null, 'clinic')", "Hello Dr Sajal, I would like an appointment at the Pimpri clinic for a family member. Please let me know the available times."),  # noqa: E501
    # Homepage risk check, on the real form: nothing until all four are answered, then the score follows each change.
    ("pick('age', 20), pick('waist', 10), pick('activity', 20)", "\u2013|Answer all four to see your score"),
    ("pick('family', 10)", "60|High risk"), ("pick('age', 0)", "40|Moderate risk"), ("pick('activity', 0)", "20|Low risk"),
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
RISK_FORM<p id="risk-num">\u2013</p><p id="risk-level">Answer all four to see your score</p><p id="risk-text"></p><b id="risk-pin" hidden></b>
<script src="TOOLS_JS"></script><script src="HOME_JS"></script>
<script>
var C = window.ClinicTools, H = window.ClinicHome, out = [], fails = 0;
function day(o, c, text, online) { return { opens: o, closes: c, online: !!online, text: text, until: "7 pm" }; }
var wd = day(1050, 1140, "5:30 to 7 pm"), WEEK = [null, wd, wd, wd, day(1020, 1140, "5 to 7 pm", true), wd, day(990, 1140, "4:30 to 7 pm")];
function now(iso, mr) { var n = H.now(WEEK, Date.parse(iso), mr); return n.label + "|" + n.time; }
function pick(name, v) {
  document.querySelector("#risk input[name=" + name + "][value='" + v + "']").click();
  return document.getElementById("risk-num").textContent + "|" + document.getElementById("risk-level").textContent;
}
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


def idrs_points(page):
    """{question: [points]} for the radio buttons of a built page's risk check."""
    text = page.read_text(encoding="utf-8")
    return {n: [int(v) for v in re.findall(r'<input type="radio" name="%s" value="(\d+)"' % n, text)] for n in IDRS}


def main():
    import json
    for page in IDRS_PAGES:
        if idrs_points(page) != IDRS:
            sys.exit("FAIL %s: risk-check points %s, expected %s" % (page.relative_to(ROOT), idrs_points(page), IDRS))
    for name, msg in ASK.items():
        text = (ROOT / name).read_text(encoding="utf-8")
        shown = re.sub(r"<[^>]+>", "", re.search(r'id="ask-msg">(.*?)</p>', text, re.S).group(1))
        if shown != msg or text.count("?text=" + quote(msg)) != 2:  # the builder's button and the phone bar
            sys.exit("FAIL %s: the message shown or linked before any choice is not: %s" % (name, msg))
    form = re.search(r'<form id="risk".*?</form>', HOME_PAGE.read_text(encoding="utf-8"), re.S)
    if not form:
        sys.exit("FAIL docs/index.html has no risk-check form")
    py = lambda v: json.dumps(v)
    cases_js = "[" + ",".join("[%s,%s]" % (py(e), py(v)) for e, v in CASES) + "]"
    forms_js = "[" + ",".join(py(list(c)) for c in FORM_CASES) + "]"
    html = (PAGE.replace("TOOLS_JS", TOOLS_JS.as_uri()).replace("HOME_JS", HOME_JS.as_uri()).replace("RISK_FORM", form.group(0))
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
