/* Homepages. Hormone map, diabetes risk check, WhatsApp message, clinic hours. Text follows <html lang>.
   Nothing is stored or sent. The risk levels come from tools.js (ClinicTools.idrsLevel), loaded before this file. */
(function () {
  function $(id) { return document.getElementById(id); }
  function all(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }
  function text(id, s) { $(id).textContent = s; }
  var MR = /^mr/.test(document.documentElement.lang);
  var DAYS_MR = ["रविवार", "सोमवार", "मंगळवार", "बुधवार", "गुरुवार", "शुक्रवार", "शनिवार"];
  var DAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];

  /* Kept apart from the page so tools/test_tools.py can check them with known answers. */
  var home = {
    /* The hours panel. week: Sunday first, null when closed (from site.json, written into the page by the build).
       Always India time (UTC+5:30), whatever the visitor's device says. */
    now: function (week, ms, mr) {
      var t = new Date(ms + 19800000), d = t.getUTCDay(), m = t.getUTCHours() * 60 + t.getUTCMinutes(), h = week[d];
      if (h && m < h.closes) {
        var open = m >= h.opens;
        if (mr) {
          return { day: d, label: h.online ? "आज: फक्त ऑनलाइन अपॉइंटमेंट" : open ? "पिंपरी क्लिनिक, आता सुरू आहे" : "पिंपरी क्लिनिक आज",
                   time: open ? h.until + " पर्यंत" : h.text };
        }
        return { day: d, label: h.online ? "Online appointments today" : open ? "Pimpri clinic, open now" : "Pimpri clinic today",
                 time: open ? "Until " + h.until : h.text };
      }
      for (var i = 1; i <= 7; i++) {
        var n = (d + i) % 7;
        if (week[n] && mr) {
          return { day: d, label: week[n].online ? "पुढची ऑनलाइन अपॉइंटमेंट" : "पिंपरी क्लिनिक, पुढची वेळ", time: DAYS_MR[n] + ", " + week[n].text };
        }
        if (week[n]) {
          return { day: d, label: week[n].online ? "Next: online appointments" : "Pimpri clinic, next open", time: DAYS[n] + ", " + week[n].text };
        }
      }
      return null;
    },
    /* who: "" for the sender, which the message need not say. what: null until a topic is chosen, and then left out. */
    message: function (who, what, where, mr) {
      if (mr) {
        return "नमस्कार डॉ. सजल, मला" + (who ? " " + who : "") + (what ? " " + what : "") + (where === "video" ? " गुरुवारी व्हिडिओ सल्ला हवा आहे." : " पिंपरी क्लिनिकमध्ये अपॉइंटमेंट हवी आहे.") + " कृपया उपलब्ध वेळ कळवा.";
      }
      return "Hello Dr Sajal, I would like " + (where === "video" ? "a Thursday video consultation" : "an appointment at the Pimpri clinic") +
        (who ? " for " + who : "") + (what ? (who ? "," : "") + " about " + what : "") + ". Please let me know the available times.";
    }
  };
  window.ClinicHome = home;

  /* The choices are disabled in the page until this script runs: if it never loads, they do not look usable. */
  function enable(form) { all("fieldset", form).forEach(function (f) { f.disabled = false; }); }
  function chosen(form, name) { var c = form.querySelector("input[name=" + name + "]:checked"); return c ? c.value : null; }

  /* Hormone map */
  var pick = $("pick"), map = $("gland-map");
  if (pick && map) {
    var show = function (g) {
      all("button", pick).forEach(function (b) { b.setAttribute("aria-pressed", b.getAttribute("data-g") === g ? "true" : "false"); });
      all("#gland-map .g, #glands .hx-gland").forEach(function (e) { e.classList.toggle("on", e.getAttribute("data-g") === g); });
    };
    pick.addEventListener("click", function (e) { var b = e.target.closest("button"); if (b) { show(b.getAttribute("data-g")); } });
    map.addEventListener("click", function (e) { var g = e.target.closest(".g"); if (g) { show(g.getAttribute("data-g")); } });
  }

  /* Diabetes risk check: the points are the radio values in the page */
  var risk = $("risk");
  if (risk && window.ClinicTools) {
    var LEVEL = MR ? window.ClinicTools.riskText : {
      low: ["Low risk", "Staying active and keeping a healthy waist size help keep it low. Regular check-ups are still advised as you get older."],
      medium: ["Moderate risk", "A blood sugar test and healthy changes to weight, food and activity are worth discussing with a doctor."],
      high: ["High risk", "This means a high chance of having or developing type 2 diabetes. A blood sugar test (fasting sugar or HbA1c) is recommended soon. Please discuss this with a doctor."]
    };
    var score = function () {
      var v = ["age", "waist", "activity", "family"].map(function (n) { return chosen(risk, n); }).filter(function (x) { return x !== null; });
      if (v.length < 4) { text("risk-text", MR ? "4 पैकी " + v.length + " प्रश्नांची उत्तरे दिली." : v.length + " of 4 answered."); return; }
      var total = v.reduce(function (a, b) { return a + parseInt(b, 10); }, 0), l = LEVEL[window.ClinicTools.idrsLevel(total)];
      text("risk-num", total); text("risk-level", l[0]); text("risk-text", l[1]);
      $("risk-pin").hidden = false; $("risk-pin").style.left = total + "%";
    };
    risk.addEventListener("change", score);
    risk.addEventListener("submit", function (e) { e.preventDefault(); });
    enable(risk);
    score();
  }

  /* WhatsApp message */
  var ask = $("ask");
  if (ask) {
    var base = $("ask-go").getAttribute("href").split("?")[0];
    /* Phone bar: Appointment leads to this section. While the section is on screen the button acts on it instead. */
    var bar = document.querySelector(".action-bar-2"), here = false;
    var setBar = function (hospital) {
      if (!bar) { return; }
      bar.querySelector(".ab-book").hidden = here;
      $("bar-send").hidden = !here || hospital;
      $("bar-hospital").hidden = !here || !hospital;
      bar.classList.toggle("ab-one", here && hospital);
    };
    var write = function () {
      var where = chosen(ask, "where"), hospital = where === "hospital";
      var msg = home.message(chosen(ask, "who"), chosen(ask, "what"), where, MR);
      $("ask-wa").hidden = hospital; $("ask-call").hidden = !hospital;
      text("ask-msg", msg);
      $("ask-go").href = base + "?text=" + encodeURIComponent(msg);
      if (bar) { $("bar-send").href = $("ask-go").href; }
      setBar(hospital);
    };
    ask.addEventListener("change", write);
    ask.addEventListener("submit", function (e) { e.preventDefault(); });
    enable(ask);
    write();
    if (bar && window.IntersectionObserver) {
      new IntersectionObserver(function (seen) {
        here = seen[seen.length - 1].isIntersecting;
        setBar(chosen(ask, "where") === "hospital");
      }, { rootMargin: "-45% 0px -45% 0px" }).observe($("book"));
    }
  }

  /* Clinic hours: today's row and the panel on the portrait */
  var week = $("week");
  if (week) {
    var hours = JSON.parse(week.getAttribute("data-hours"));
    var tick = function () {
      var n = home.now(hours, Date.now(), MR);
      if (!n) { return; }
      all("li", week).forEach(function (li) {
        var on = li.getAttribute("data-day") === String(n.day);
        li.classList.toggle("on", on);
        if (on) { li.setAttribute("aria-current", "date"); } else { li.removeAttribute("aria-current"); }
      });
      $("now").querySelector("span").textContent = n.label;
      $("now").querySelector("b").textContent = MR ? n.time.replace(/ – /g, "\u00a0–\u00a0").replace(" पर्यंत", "\u00a0पर्यंत") : n.time.replace(/([^,]) /g, "$1\u00a0");  // may break only after the day (Marathi: also after "evening")
    };
    tick();
    setInterval(tick, 60000);
  }
})();
