/* =========================================================================
   ЯМИГИРИ — скрипты нового каркаса
   Снег, проявление блоков, «морозная вспышка» при переходе между главами.
   ========================================================================= */
(function () {
  "use strict";

  var reduce = !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);

  /* ------------------------------------------------------------ снег --- */
  (function snow() {
    if (reduce) return;
    var canvas = document.getElementById("snow");
    if (!canvas) return;
    var ctx = canvas.getContext("2d");
    var flakes = [];
    var w = 0, h = 0, dpr = 1, last = 0;

    function resize() {
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      w = window.innerWidth;
      h = window.innerHeight;
      canvas.width = Math.floor(w * dpr);
      canvas.height = Math.floor(h * dpr);
      canvas.style.width = w + "px";
      canvas.style.height = h + "px";
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      build();
    }

    function build() {
      var count = Math.min(200, Math.round((w * h) / 16000));
      flakes.length = 0;
      for (var i = 0; i < count; i++) {
        flakes.push({
          x: Math.random() * w,
          y: Math.random() * h,
          r: 0.7 + Math.random() * 2.1,
          vy: 0.12 + Math.random() * 0.45,
          vx: -0.1 + Math.random() * 0.2,
          a: 0.18 + Math.random() * 0.5,
          ph: Math.random() * Math.PI * 2,
          sp: 0.2 + Math.random() * 0.8
        });
      }
    }

    function frame(now) {
      if (!last) last = now;
      var dt = Math.min(48, now - last) / 16.67;
      last = now;

      ctx.clearRect(0, 0, w, h);
      for (var i = 0; i < flakes.length; i++) {
        var f = flakes[i];
        f.ph += 0.012 * f.sp * dt;
        f.x += (f.vx + Math.sin(f.ph) * 0.32) * dt;
        f.y += f.vy * dt;
        if (f.y > h + 6) { f.y = -6; f.x = Math.random() * w; }
        if (f.x < -8) f.x = w + 8;
        if (f.x > w + 8) f.x = -8;

        ctx.beginPath();
        ctx.arc(f.x, f.y, f.r, 0, Math.PI * 2);
        ctx.fillStyle = "rgba(216,242,255," + f.a + ")";
        ctx.fill();
      }
      requestAnimationFrame(frame);
    }

    var rt;
    window.addEventListener("resize", function () {
      clearTimeout(rt);
      rt = setTimeout(resize, 180);
    });

    resize();
    requestAnimationFrame(frame);
  })();

  /* ------------------------------------------------- проявление блоков --- */
  (function reveal() {
    var sections = Array.prototype.slice.call(document.querySelectorAll(".s"));
    var heads = Array.prototype.slice.call(document.querySelectorAll(".shead"));
    var listed = Array.prototype.slice.call(document.querySelectorAll(".acc__item, .mooncol, .page, .hero__in"));

    sections.forEach(function (el, i) {
      el.classList.add("reveal");
      el.style.transitionDelay = Math.min(i * 40, 160) + "ms";
    });
    heads.forEach(function (el) { el.classList.add("reveal"); });
    listed.forEach(function (el) { el.classList.add("reveal"); });

    var all = Array.prototype.slice.call(document.querySelectorAll(".reveal"));

    if (reduce || !("IntersectionObserver" in window)) {
      all.forEach(function (el) { el.classList.add("in"); });
      return;
    }

    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        entry.target.classList.add("in");
        io.unobserve(entry.target);
      });
    }, { rootMargin: "0px 0px -8% 0px", threshold: 0.05 });

    all.forEach(function (el) { io.observe(el); });
    document.documentElement.classList.add("js-anim");
  })();

  /* ------------------------------------------- заголовок по словам --- */
  (function titleIn() {
    var title = document.querySelector(".hero__title");
    if (!title) return;
    var words = title.querySelectorAll(".w");
    if (!words.length) return;
    Array.prototype.forEach.call(words, function (w, i) {
      w.style.opacity = "0";
      w.style.transform = "translateY(26px)";
      w.style.transition = "opacity .9s cubic-bezier(.22,.61,.36,1) " + (0.15 + i * 0.12) + "s, transform .9s cubic-bezier(.22,.61,.36,1) " + (0.15 + i * 0.12) + "s";
      requestAnimationFrame(function () {
        requestAnimationFrame(function () {
          w.style.opacity = "1";
          w.style.transform = "none";
        });
      });
    });
  })();

  /* --------------------------------------- морозная вспышка перехода --- */
  (function transition() {
    if (reduce) return;

    var layer = document.createElement("div");
    layer.setAttribute("aria-hidden", "true");
    layer.style.cssText =
      "position:fixed;inset:0;z-index:90;pointer-events:none;opacity:0;" +
      "background:radial-gradient(circle at 50% 50%, rgba(234,247,255,.92), rgba(191,232,255,.55) 38%, rgba(5,10,20,0) 72%);" +
      "transition:opacity .28s ease";
    document.body.appendChild(layer);

    document.addEventListener("click", function (e) {
      var a = e.target.closest && e.target.closest("a[href]");
      if (!a) return;
      var href = a.getAttribute("href");
      if (!href || href.charAt(0) === "#" || a.target === "_blank") return;
      if (/^(https?:)?\/\//.test(href) && a.host !== location.host) return;
      if (a.hasAttribute("download")) return;

      e.preventDefault();
      layer.style.opacity = "1";
      setTimeout(function () { location.href = href; }, 210);
    });

    window.addEventListener("pageshow", function () {
      layer.style.opacity = "0";
    });
  })();

  /* ------------------------------ подсветка текущей главы в рельсе --- */
  (function railState() {
    var path = location.pathname.replace(/\/+$/, "");
    var links = document.querySelectorAll(".rail__link");
    Array.prototype.forEach.call(links, function (a) {
      var href = a.getAttribute("href") || "";
      if (href === "./" && (path === "" || path === "/" || /\/index\.html$/.test(path))) {
        a.classList.add("on");
      }
    });
  })();
})();
