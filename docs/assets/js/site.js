/* Mobile menu toggle and click-to-load maps. No tracking, no cookies. */
(function () {
  var btn = document.querySelector(".nav-toggle");
  var nav = document.getElementById("site-nav");
  if (btn && nav) {
    var label = btn.querySelector("span"), menuText = label.textContent, closeText = btn.getAttribute("data-close") || menuText;
    function setOpen(open) {
      nav.classList.toggle("open", open);
      btn.setAttribute("aria-expanded", open ? "true" : "false");
      label.textContent = open ? closeText : menuText;
    }
    btn.addEventListener("click", function () { setOpen(!nav.classList.contains("open")); });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && nav.classList.contains("open")) { setOpen(false); btn.focus(); }
    });
    // A tap on the dimmed page below the open menu closes it.
    document.addEventListener("click", function (e) {
      if (nav.classList.contains("open") && !nav.contains(e.target) && !btn.contains(e.target)) { setOpen(false); }
    });
  }

  // Google Maps loads only when the visitor asks for it (faster pages, no third-party cookies by default).
  document.querySelectorAll(".map .map-load").forEach(function (b) {
    b.addEventListener("click", function () {
      var box = b.closest(".map");
      var f = document.createElement("iframe");
      f.src = box.getAttribute("data-map-src");
      f.title = box.getAttribute("data-map-title") || "Map";
      f.loading = "lazy";
      f.referrerPolicy = "strict-origin";  // Google gets only the domain, not the page address
      f.setAttribute("allowfullscreen", "");
      box.innerHTML = "";
      box.appendChild(f);
    });
  });

  // "Print this page" buttons on printable sheets.
  document.querySelectorAll("[data-print]").forEach(function (b) {
    b.addEventListener("click", function () { window.print(); });
  });

  // Home: "Pimpri clinic today" line, from the published timings, in India time.
  var today = document.querySelector(".today[data-hours]");
  if (today) {
    try {
      var hours = JSON.parse(today.getAttribute("data-hours"));
      var parts = new Intl.DateTimeFormat("en-GB", { timeZone: "Asia/Kolkata", weekday: "short", hour: "2-digit", minute: "2-digit", hour12: false }).formatToParts(new Date());
      var get = function (t) { var p = parts.filter(function (x) { return x.type === t; })[0]; return p ? p.value : ""; };
      var day = get("weekday").slice(0, 2);
      var mins = parseInt(get("hour"), 10) % 24 * 60 + parseInt(get("minute"), 10);
      var toMin = function (s) { var a = s.split(":"); return +a[0] * 60 + +a[1]; };
      var fmt = function (s) { var a = s.split(":"), h = +a[0], m = +a[1], ap = h < 12 ? "am" : "pm"; h = h % 12 || 12; return h + (m ? ":" + (m < 10 ? "0" : "") + m : "") + " " + ap; };
      var mr = (document.documentElement.lang || "").indexOf("mr") === 0;
      if (mr) {
        fmt = function (s) { var a = s.split(":"), h = +a[0], m = +a[1]; return (h % 12 || 12) + ":" + (m < 10 ? "0" : "") + m; };
        var period = function (s) { var h = +s.split(":")[0]; return h < 12 ? "सकाळी" : h < 16 ? "दुपारी" : h < 20 ? "संध्याकाळी" : "रात्री"; };
      }
      var slot = hours.filter(function (h) { return h.days.indexOf(day) !== -1; })[0];
      var text;
      if (!slot) {
        text = mr ? "पिंपरी क्लिनिक आज बंद आहे. भेटीसाठी WhatsApp वर संदेश पाठवा."
                  : "Pimpri clinic is closed today. Send a WhatsApp message to arrange a visit.";
      } else {
        var range = mr ? period(slot.opens) + " " + fmt(slot.opens) + " – " + fmt(slot.closes)
                       : fmt(slot.opens) + " – " + fmt(slot.closes);
        var st = mins < toMin(slot.opens) ? 0 : (mins < toMin(slot.closes) ? (slot.label ? 1 : 2) : 3);
        var status = mr ? ["", " · आता उपलब्ध", " · आता सुरू आहे", " · आजची वेळ संपली"][st]
                        : ["", " · available now", " · open now", " · closed for the day"][st];
        if (mr) {
          text = slot.label ? "आज: " + slot.label + ", " + range + status : "पिंपरी क्लिनिक आज: " + range + status;
        } else {
          text = slot.label ? "Today: " + slot.label.toLowerCase() + ", " + range + status
                            : "Pimpri clinic today: " + range + status;
        }
      }
      today.querySelector("span").textContent = text;
      today.hidden = false;
    } catch (e) { /* leave the line hidden */ }
  }
})();
