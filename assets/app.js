/* ============================================================================
   Ямигири — каркас «Текст»
   Минимальный скрипт: только лёгкое проявление блоков админки при прокрутке.
   Ни частиц, ни курсора, ни занавеса, ни меню — текст читается сразу.
   ========================================================================== */
(function () {
  "use strict";
  document.documentElement.classList.add("js");

  function init() {
    var targets = document.querySelectorAll(".reveal");
    if (!targets.length) return;
    var reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduce || !("IntersectionObserver" in window)) {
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

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
