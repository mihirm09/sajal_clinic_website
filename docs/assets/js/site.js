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
    // Moving on with the keyboard closes it too, or it would cover the next link.
    nav.addEventListener("focusout", function (e) {
      if (e.relatedTarget && !nav.contains(e.relatedTarget) && e.relatedTarget !== btn) { setOpen(false); }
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
})();
