/* ============================================================================
   Ямигири — каркас «Лед»
   Минимальный скрипт: лёгкое проявление блоков админки и переход между
   страницами ледяной коркой.
   ========================================================================== */
(function () {
  "use strict";
  document.documentElement.classList.add("js");

  var reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ---------------- проявление (только для блоков админки) ---------------- */
  function initReveal() {
    var targets = document.querySelectorAll(".reveal");
    if (!targets.length) return;
    if (reduceMotion || !("IntersectionObserver" in window)) {
      targets.forEach(function (el) { el.classList.add("is-in"); });
      return;
    }
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (e.isIntersecting) {
          e.target.classList.add("is-in");
          io.unobserve(e.target);
        }
      });
    }, { rootMargin: "0px 0px -6% 0px", threshold: 0.08 });
    targets.forEach(function (el) { io.observe(el); });
  }

  /* ---------------- ледяная корка: переход ---------------- */
  function initCrust() {
    if (reduceMotion) return;
    var crust = document.querySelector(".crust");
    if (!crust) return;
    var html = document.documentElement;

    // Заходим: корка нарастает сверху вниз, потом — переход.
    function cover(href) {
      html.classList.add("crust-over");
      window.setTimeout(function () {
        try { sessionStorage.setItem("yg-crust", "1"); } catch (e) {}
        location.href = href;
      }, 520);
    }

    // Приходим: корка накрыла экран, затем отступает снизу вверх.
    if (sessionStorage.getItem("yg-crust")) {
      html.classList.add("crust-in");
      window.setTimeout(function () {
        html.classList.remove("crust-in");
        html.classList.add("crust-away");
        window.setTimeout(function () {
          html.classList.remove("crust-away");
          try { sessionStorage.removeItem("yg-crust"); } catch (e) {}
        }, 620);
      }, 60);
    }

    document.addEventListener("click", function (e) {
      var a = e.target.closest && e.target.closest("a[href]");
      if (!a) return;
      var href = a.getAttribute("href");
      if (!href || href.charAt(0) === "#" || a.target === "_blank"
        || a.hasAttribute("download") || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) {
        return;
      }
      try {
        var url = new URL(a.href, location.href);
        if (url.origin !== location.origin || url.pathname === location.pathname) return;
      } catch (err) { return; }
      e.preventDefault();
      cover(a.href);
    });
  }

  function init() {
    initReveal();
    initCrust();
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
