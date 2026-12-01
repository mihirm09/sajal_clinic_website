/* Patient Resources health checks. Everything is calculated in the browser:
   nothing is stored, sent or tracked. Each result points back to the doctor. */
(function () {
  function $(sel, root) { return (root || document).querySelector(sel); }
  function num(el) { var v = parseFloat(String(el.value).replace(",", ".")); return isFinite(v) ? v : NaN; }
  function show(box, level, title, html) {
    box.hidden = false;
    box.className = "tool-result level-" + level;
    box.innerHTML = "<p class=\"tool-result-title\">" + title + "</p>" + html;
  }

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
      if (missing) { show(box, "info", "Please answer all four questions.", ""); return; }
      var level, title, msg;
      if (total >= 60) {
        level = "high"; title = "Your score: " + total + " (high risk)";
        msg = "A score of 60 or more means a high chance of having or developing type 2 diabetes. A blood sugar test (fasting sugar or HbA1c) is recommended soon. Please discuss this with a doctor.";
      } else if (total >= 30) {
        level = "medium"; title = "Your score: " + total + " (moderate risk)";
        msg = "A score of 30 to 50 means a moderate risk. A blood sugar test and healthy changes to weight, food and activity are worth discussing with a doctor.";
      } else {
        level = "low"; title = "Your score: " + total + " (low risk)";
        msg = "A score below 30 means a low risk at present. Staying active and keeping a healthy waist size help keep it low. Regular check-ups are still advised as you get older.";
      }
      show(box, level, title, "<p>" + msg + "</p><p class=\"note\">This score estimates risk. It does not diagnose diabetes.</p>");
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
      if (!(h >= 100 && h <= 230) || !(w >= 25 && w <= 300)) {
        show(box, "info", "Please enter a height between 100 and 230 cm and a weight between 25 and 300 kg.", ""); return;
      }
      var b = w / Math.pow(h / 100, 2), r = Math.round(b * 10) / 10, cat, level;
      if (b < 18.5) { cat = "below the healthy range (underweight)"; level = "medium"; }
      else if (b < 23) { cat = "in the healthy range for Asian Indians"; level = "low"; }
      else if (b < 25) { cat = "in the overweight range for Asian Indians"; level = "medium"; }
      else { cat = "in the obesity range for Asian Indians"; level = "high"; }
      var html = "<p>Your BMI is " + r + ", which is " + cat + ".</p>";
      if (isFinite(waist) && waist > 0) {
        if (!sex) { html += "<p>Select female or male to check your waist size.</p>"; }
        else {
          var limit = sex.value === "f" ? 80 : 90;
          if (waist >= limit) {
            html += "<p>Your waist of " + waist + " cm is at or above " + limit + " cm, which indicates excess fat around the abdomen. This is linked to a higher risk of diabetes and heart disease, even when BMI is normal.</p>";
            if (level === "low") { level = "medium"; }
          } else {
            html += "<p>Your waist of " + waist + " cm is below the " + limit + " cm limit used for Asian Indian " + (sex.value === "f" ? "women" : "men") + ".</p>";
          }
        }
      }
      html += "<p class=\"note\">BMI does not distinguish muscle from fat and is not used in the same way for children, pregnancy or older adults.</p>";
      show(box, level, "Your result", html);
      box.focus();
    });
  }

  /* 3. HbA1c and estimated average glucose (ADAG study: eAG mg/dL = 28.7 x HbA1c - 46.7) */
  var a1c = $("#a1c-form");
  if (a1c) {
    var aIn = $("#a1c-value"), gIn = $("#a1c-glucose"), box = $("#a1c-result");
    function band(v) {
      if (v < 5.7) { return ["low", "An HbA1c below 5.7% is in the normal range."]; }
      if (v < 6.5) { return ["medium", "An HbA1c of 5.7% to 6.4% is in the prediabetes range."]; }
      return ["high", "An HbA1c of 6.5% or more is in the diabetes range. A diagnosis needs to be confirmed by a doctor, usually with a repeat test. For people already treated for diabetes, the right target is individual."];
    }
    function fromA1c() {
      var v = num(aIn);
      if (!(v >= 4 && v <= 18)) { show(box, "info", "Please enter an HbA1c between 4 and 18%.", ""); return; }
      var mg = Math.round(28.7 * v - 46.7), mmol = Math.round((1.59 * v - 2.59) * 10) / 10, b = band(v);
      gIn.value = mg;
      show(box, b[0], "HbA1c " + v + "% ≈ average glucose " + mg + " mg/dL (" + mmol + " mmol/L)", "<p>" + b[1] + "</p>");
    }
    function fromGlucose() {
      var g = num(gIn);
      if (!(g >= 50 && g <= 450)) { show(box, "info", "Please enter an average glucose between 50 and 450 mg/dL.", ""); return; }
      var v = Math.round(((g + 46.7) / 28.7) * 10) / 10, b = band(v);
      aIn.value = v;
      show(box, b[0], "Average glucose " + g + " mg/dL ≈ HbA1c " + v + "%", "<p>" + b[1] + "</p>");
    }
    a1c.addEventListener("submit", function (e) { e.preventDefault(); fromA1c(); box.focus(); });
    $("#a1c-reverse").addEventListener("click", function () { fromGlucose(); box.focus(); });
  }
})();
