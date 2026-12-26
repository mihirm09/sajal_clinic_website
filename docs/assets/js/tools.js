/* Patient Resources health checks. Everything is calculated in the browser:
   nothing is stored, sent or tracked. Each result points back to the doctor.
   Text follows the page language (<html lang="mr-IN"> for the Marathi pages). */
(function () {
  function $(sel, root) { return (root || document).querySelector(sel); }
  function num(el) { var v = parseFloat(String(el.value).replace(",", ".")); return isFinite(v) ? v : NaN; }
  function show(box, level, title, html) {
    box.hidden = false;
    box.className = "tool-result level-" + level;
    box.innerHTML = "<p class=\"tool-result-title\">" + title + "</p>" + html;
  }
  var MR = (document.documentElement.lang || "").indexOf("mr") === 0;
  var T = MR ? {
    allFour: "कृपया चारही प्रश्नांची उत्तरे द्या.",
    score: function (t, l) { return "तुमचा स्कोअर: " + t + " (" + l + ")"; },
    high: "जास्त धोका", medium: "मध्यम धोका", low: "कमी धोका",
    highMsg: "60 किंवा अधिक स्कोअर म्हणजे टाइप 2 मधुमेह असण्याची किंवा होण्याची जास्त शक्यता. लवकरच रक्तातील साखरेची तपासणी (उपाशीपोटीची साखर किंवा HbA1c) करून घेणे योग्य ठरेल. कृपया डॉक्टरांशी चर्चा करा.",
    medMsg: "30 ते 50 स्कोअर म्हणजे मध्यम धोका. रक्तातील साखरेची तपासणी आणि वजन, आहार व व्यायामातील आरोग्यदायी बदल यांबद्दल डॉक्टरांशी चर्चा करणे उपयुक्त ठरेल.",
    lowMsg: "30 पेक्षा कमी स्कोअर म्हणजे सध्या कमी धोका. सक्रिय राहणे आणि कंबरेचा घेर निरोगी ठेवणे यांमुळे धोका कमी राहतो. वय वाढेल तसे नियमित तपासण्या तरीही आवश्यक आहेत.",
    idrsNote: "हा स्कोअर धोक्याचा अंदाज देतो. तो मधुमेहाचे निदान करत नाही.",
    idrsAny: "स्कोअर कितीही असला, तरी तुमचे वय 30 किंवा जास्त असेल, PMOS असेल, गर्भावस्थेत मधुमेह झाला असेल, किंवा जास्त तहान, वारंवार लघवी किंवा वजन कमी होणे अशी लक्षणे असतील, तर रक्तातील साखरेची तपासणी करून घ्या.",
    bmiRange: "कृपया 100 ते 230 सेमी दरम्यान उंची आणि 25 ते 300 किलो दरम्यान वजन भरा.",
    waistRange: "कृपया कंबरेचा घेर 40 ते 200 सेमी दरम्यान भरा, किंवा तो रिकामा ठेवा.",
    under: "निरोगी मर्यादेपेक्षा कमी (कमी वजन)", healthy: "भारतीयांसाठी निरोगी मर्यादेत",
    over: "भारतीयांसाठी जास्त वजनाच्या मर्यादेत", obese: "भारतीयांसाठी स्थूलतेच्या मर्यादेत",
    bmiIs: function (r, c) { return "तुमचा BMI " + r + " आहे, जो " + c + " आहे."; },
    pickSex: "कंबरेचा घेर तपासण्यासाठी स्त्री किंवा पुरुष निवडा.",
    waistHigh: function (w, l) { return "तुमच्या कंबरेचा घेर " + w + " सेमी आहे, जो " + l + " सेमी किंवा अधिक आहे. याचा अर्थ पोटाभोवती जास्त चरबी आहे. BMI सामान्य असला तरीही याचा संबंध मधुमेह व हृदयविकाराच्या जास्त धोक्याशी आहे."; },
    waistOk: function (w, l, f) { return "तुमच्या कंबरेचा घेर " + w + " सेमी आहे, जो भारतीय " + (f ? "स्त्रियांसाठी" : "पुरुषांसाठी") + " वापरल्या जाणाऱ्या " + l + " सेमी मर्यादेपेक्षा कमी आहे."; },
    bmiNote: "BMI च्या मर्यादा स्त्रिया व पुरुषांसाठी सारख्याच आहेत. BMI स्नायू व चरबी यांतील फरक सांगत नाही, आणि मुले, गर्भावस्था व वयस्कर व्यक्तींमध्ये त्याचा वापर वेगळ्या प्रकारे होतो.",
    result: "तुमचा निकाल",
    a1cLow: "5.7% पेक्षा कमी HbA1c सामान्य मर्यादेत आहे.",
    a1cMid: "5.7% ते 6.4% HbA1c प्रीडायबेटीसच्या मर्यादेत आहे.",
    a1cHigh: "6.5% किंवा अधिक HbA1c मधुमेहाच्या मर्यादेत आहे. निदान डॉक्टरांकडून, सहसा पुन्हा तपासणी करून, निश्चित करणे आवश्यक आहे. आधीच मधुमेहावर उपचार घेणाऱ्यांसाठी योग्य उद्दिष्ट प्रत्येकासाठी वेगळे असते.",
    a1cRange: "कृपया 4 ते 18% दरम्यान HbA1c भरा.",
    gluRange: "कृपया 50 ते 450 mg/dL दरम्यान सरासरी साखर भरा.",
    a1cTitle: function (v, mg, mmol) { return "HbA1c " + v + "% ≈ सरासरी साखर " + mg + " mg/dL (" + mmol + " mmol/L)"; },
    gluTitle: function (g, v) { return "सरासरी साखर " + g + " mg/dL ≈ HbA1c " + v + "%"; }
  } : {
    allFour: "Please answer all four questions.",
    score: function (t, l) { return "Your score: " + t + " (" + l + ")"; },
    high: "high risk", medium: "moderate risk", low: "low risk",
    highMsg: "A score of 60 or more means a high chance of having or developing type 2 diabetes. A blood sugar test (fasting sugar or HbA1c) is recommended soon. Please discuss this with a doctor.",
    medMsg: "A score of 30 to 50 means a moderate risk. A blood sugar test and healthy changes to weight, food and activity are worth discussing with a doctor.",
    lowMsg: "A score below 30 means a low risk at present. Staying active and keeping a healthy waist size help keep it low. Regular check-ups are still advised as you get older.",
    idrsNote: "This score estimates risk. It does not diagnose diabetes.",
    idrsAny: "Whatever your score, have a blood sugar test if you are 30 or over, have PMOS, had diabetes in pregnancy, or have thirst, frequent urination or weight loss.",
    bmiRange: "Please enter a height between 100 and 230 cm and a weight between 25 and 300 kg.",
    waistRange: "Please enter a waist size between 40 and 200 cm, or leave it blank.",
    under: "below the healthy range (underweight)", healthy: "in the healthy range for Asian Indians",
    over: "in the overweight range for Asian Indians", obese: "in the obesity range for Asian Indians",
    bmiIs: function (r, c) { return "Your BMI is " + r + ", which is " + c + "."; },
    pickSex: "Select female or male to check your waist size.",
    waistHigh: function (w, l) { return "Your waist of " + w + " cm is at or above " + l + " cm, which indicates excess fat around the abdomen. This is linked to a higher risk of diabetes and heart disease, even when BMI is normal."; },
    waistOk: function (w, l, f) { return "Your waist of " + w + " cm is below the " + l + " cm limit used for Asian Indian " + (f ? "women" : "men") + "."; },
    bmiNote: "The BMI ranges are the same for men and women. BMI does not distinguish muscle from fat and is not used in the same way for children, pregnancy or older adults.",
    result: "Your result",
    a1cLow: "An HbA1c below 5.7% is in the normal range.",
    a1cMid: "An HbA1c of 5.7% to 6.4% is in the prediabetes range.",
    a1cHigh: "An HbA1c of 6.5% or more is in the diabetes range. A diagnosis needs to be confirmed by a doctor, usually with a repeat test. For people already treated for diabetes, the right target is individual.",
    a1cRange: "Please enter an HbA1c between 4 and 18%.",
    gluRange: "Please enter an average glucose between 50 and 450 mg/dL.",
    a1cTitle: function (v, mg, mmol) { return "HbA1c " + v + "% ≈ average glucose " + mg + " mg/dL (" + mmol + " mmol/L)"; },
    gluTitle: function (g, v) { return "Average glucose " + g + " mg/dL ≈ HbA1c " + v + "%"; }
  };

  /* The calculations, kept apart from the forms so tools/test_tools.py can check them with known answers. */
  /* Round to dp places after trimming binary noise, so 28.7 x 6 - 46.7 (125.4999...) gives 126 like the ADAG table */
  function round(x, dp) { var f = Math.pow(10, dp || 0); return Math.round(Number((x * f).toFixed(6))) / f; }
  var calc = {
    /* IDRS total -> level: below 30 low, 30 to 50 moderate, 60 or more high */
    idrsLevel: function (total) { return total >= 60 ? "high" : total >= 30 ? "medium" : "low"; },
    bmi: function (cm, kg) { return kg / Math.pow(cm / 100, 2); },
    /* The BMI as shown, to one decimal. The category is chosen from this number, so the two always agree. */
    bmiShown: function (b) { return round(b, 1); },
    /* Asian Indian BMI cut-offs: 18.5, 23, 25 */
    bmiLevel: function (b) { return b < 18.5 ? "under" : b < 23 ? "healthy" : b < 25 ? "over" : "obese"; },
    /* Asian Indian waist limits: 80 cm women, 90 cm men */
    waistLimit: function (sex) { return sex === "f" ? 80 : 90; },
    heightOk: function (cm) { return cm >= 100 && cm <= 230; },
    weightOk: function (kg) { return kg >= 25 && kg <= 300; },
    waistOk: function (cm) { return cm >= 40 && cm <= 200; },
    /* ADAG: eAG mg/dL = 28.7 x HbA1c - 46.7; mmol/L = 1.59 x HbA1c - 2.59 */
    eagMg: function (a1c) { return round(28.7 * a1c - 46.7); },
    eagMmol: function (a1c) { return round(1.59 * a1c - 2.59, 1); },
    a1cFromMg: function (mg) { return round((mg + 46.7) / 28.7, 1); },
    a1cOk: function (v) { return v >= 4 && v <= 18; },
    glucoseOk: function (mg) { return mg >= 50 && mg <= 450; },
    /* HbA1c bands: below 5.7 normal, 5.7 to 6.4 prediabetes, 6.5 or more diabetes */
    a1cLevel: function (v) { return v < 5.7 ? "low" : v < 6.5 ? "medium" : "high"; }
  };
  /* The result wording above, for the risk check on the Marathi homepage (home.js) */
  calc.riskText = { low: [T.low, T.lowMsg], medium: [T.medium, T.medMsg], high: [T.high, T.highMsg] };
  window.ClinicTools = calc;

  /* 1. Indian Diabetes Risk Score (Mohan V et al., J Assoc Physicians India 2005) */
  var idrs = $("#idrs-form");
  if (idrs) {
    idrs.addEventListener("submit", function (e) {
      e.preventDefault();
      var box = $("#idrs-result"), total = 0, missing = false;
      ["age", "waist", "activity", "family"].forEach(function (n) {
        var c = idrs.querySelector("input[name=" + n + "]:checked");
        if (!c) { missing = true; } else { total += parseInt(c.value, 10); }
      });
      if (missing) { show(box, "info", T.allFour, ""); return; }
      var level = calc.idrsLevel(total);
      var title = T.score(total, T[level]), msg = { high: T.highMsg, medium: T.medMsg, low: T.lowMsg }[level];
      show(box, level, title, "<p>" + msg + "</p><p>" + T.idrsAny + "</p><p class=\"note\">" + T.idrsNote + "</p>");
      box.focus();
    });
  }

  /* 2. BMI and waist, using Asian Indian cut-offs */
  var bmi = $("#bmi-form");
  if (bmi) {
    bmi.addEventListener("submit", function (e) {
      e.preventDefault();
      var box = $("#bmi-result");
      var h = num($("#bmi-height")), w = num($("#bmi-weight")), waist = num($("#bmi-waist"));
      var sex = bmi.querySelector("input[name=sex]:checked");
      if (!calc.heightOk(h) || !calc.weightOk(w)) {
        show(box, "info", T.bmiRange, ""); return;
      }
      var hasWaist = String($("#bmi-waist").value).trim() !== "";
      if (hasWaist && !calc.waistOk(waist)) {
        show(box, "info", T.waistRange, ""); return;
      }
      var b = calc.bmi(h, w), r = calc.bmiShown(b).toFixed(1), cat = calc.bmiLevel(calc.bmiShown(b));
      var level = { under: "medium", healthy: "low", over: "medium", obese: "high" }[cat];
      var html = "<p>" + T.bmiIs(r, T[cat]) + "</p>";
      if (hasWaist) {
        if (!sex) { html += "<p>" + T.pickSex + "</p>"; }
        else {
          var limit = calc.waistLimit(sex.value);
          if (waist >= limit) {
            html += "<p>" + T.waistHigh(waist, limit) + "</p>";
            if (level === "low") { level = "medium"; }
          } else {
            html += "<p>" + T.waistOk(waist, limit, sex.value === "f") + "</p>";
          }
        }
      }
      html += "<p class=\"note\">" + T.bmiNote + "</p>";
      show(box, level, T.result, html);
      box.focus();
    });
  }

  /* 3. HbA1c and estimated average glucose (ADAG study: eAG mg/dL = 28.7 x HbA1c - 46.7) */
  var a1c = $("#a1c-form");
  if (a1c) {
    var aIn = $("#a1c-value"), gIn = $("#a1c-glucose"), box = $("#a1c-result");
    function band(v) {
      var l = calc.a1cLevel(v);
      return [l, { low: T.a1cLow, medium: T.a1cMid, high: T.a1cHigh }[l]];
    }
    function fromA1c() {
      var v = num(aIn);
      if (!calc.a1cOk(v)) { show(box, "info", T.a1cRange, ""); return; }
      var mg = calc.eagMg(v), mmol = calc.eagMmol(v), b = band(v);
      gIn.value = mg;
      show(box, b[0], T.a1cTitle(v, mg, mmol), "<p>" + b[1] + "</p>");
    }
    function fromGlucose() {
      var g = num(gIn);
      if (!calc.glucoseOk(g)) { show(box, "info", T.gluRange, ""); return; }
      /* No range here: a single fasting or after-meal reading typed by mistake has different cut-offs */
      var v = calc.a1cFromMg(g);
      aIn.value = v;
      show(box, "info", T.gluTitle(g, v), "");
    }
    a1c.addEventListener("submit", function (e) { e.preventDefault(); fromA1c(); box.focus(); });
    $("#a1c-reverse").addEventListener("click", function () { fromGlucose(); box.focus(); });
  }
})();
