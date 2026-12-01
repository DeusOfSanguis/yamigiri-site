/* ============================================================================
   Ямигири — интерактив темы «Тьма обряда»
   Остины-искры · проявление секций · аккордеоны · занавес перехода · курсор.
   ========================================================================== */
(function () {
  "use strict";
  document.documentElement.classList.add("js");

  var reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ---------------- иконки-печати ---------------- */
  var ICONS = {
    crown: '<path d="M3 18h18l-1.5-9.2 3.6 3.2L12 6l-3.1 6 3.6-3.2L3 18zm-1.5 2h15v1.6H1.5V20z"/>',
    drops: '<path d="M12 3s6 6.4 6 10.2a6 6 0 0 1-12 0C6 9.4 12 3 12 3z"/>',
    flame: '<path d="M12 2c1.5 4.3-1 5.8-2.3 7.4C8.3 11.4 7 13.2 7 15.5A5 5 0 0 0 17 15.2c0-2.6-1.4-4.7-3.2-6.3C12.9 7.4 12.4 4.2 12 2z"/>',
    medal: '<path d="M12 2a5.8 5.8 0 0 0-3.5 10.5l-1.4 4.9 5.9-2.4 5.9 2.4-1.4-4.9A5.8 5.8 0 0 0 12 2zm0 2.1a3.7 3.7 0 1 1 0 7.4 3.7 3.7 0 0 1 0-7.4z"/>',
    shield: '<path d="M12 2 4 5.2v6c0 5 3.4 9.4 8 10.8 4.6-1.4 8-5.8 8-10.8v-6L12 2z"/>',
    skull: '<path d="M12 2a5 5 0 0 0-4.6 7.4L5.3 12H3v1.7h2.4l.6 2.9H3V19h18v-2.4h-2.7l.6-2.9H21V12h-2.3L16.6 9.4A5 5 0 0 0 12 2zm-2.4 5.1a2.2 2.2 0 1 1 4.8 0 2.2 2.2 0 0 1-4.8 0z"/>',
    moon: '<path d="M12.2 2a9.6 9.6 0 1 0 9.6 9.6A9.8 9.8 0 0 0 12.2 2z"/>'
  };
  function paintIcons() {
    document.querySelectorAll(".ico[data-ico]").forEach(function (el) {
      var name = el.getAttribute("data-ico");
      var path = ICONS[name] || ICONS.moon;
      if (el.dataset.done) return;
      el.innerHTML = '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">' + path + "</svg>";
      el.dataset.done = "1";
    });
  }

  /* ---------------- остины-искры ---------------- */
  function startEmbers() {
    if (reduceMotion) return;
    var canvas = document.getElementById("embers");
    if (!canvas) return;
    var ctx = canvas.getContext("2d");
    var parts = [];
    var W = 0, H = 0, dpr = Math.min(window.devicePixelRatio || 1, 2);

    function resize() {
      W = window.innerWidth;
      H = window.innerHeight;
      canvas.width = Math.floor(W * dpr);
      canvas.height = Math.floor(H * dpr);
      canvas.style.width = W + "px";
      canvas.style.height = H + "px";
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      var want = Math.min(90, Math.floor(W * H / 19000));
      parts.length = 0;
      for (var i = 0; i < want; i++) parts.push(spawn(true));
    }
    function spawn(initial) {
      var t = Math.random();
      return {
        x: Math.random() * W,
        y: initial ? Math.random() * H : H + Math.random() * 40,
        r: 0.6 + Math.random() * 1.8,
        vy: -(0.14 + Math.random() * 0.5),
        vx: (Math.random() - 0.5) * 0.22,
        drift: Math.random() * Math.PI * 2,
        driftSpeed: 0.004 + Math.random() * 0.012,
        life: 0,
        maxLife: 340 + Math.random() * 420,
        crimson: t > 0.62
      };
    }
    var running = true;
    function frame() {
      if (!running) return;
      ctx.clearRect(0, 0, W, H);
      for (var i = 0; i < parts.length; i++) {
        var p = parts[i];
        p.drift += p.driftSpeed;
        p.x += p.vx + Math.sin(p.drift) * 0.28;
        p.y += p.vy;
        p.vy -= 0.0009;
        p.life++;
        if (p.y < -12 || p.life > p.maxLife) {
          parts[i] = spawn(false);
          continue;
        }
        var fade = Math.sin(Math.min(p.life / p.maxLife, 1) * Math.PI);
        var color = p.crimson
          ? "rgba(179, 32, 47," + (0.5 * fade).toFixed(3) + ")"
          : "rgba(229, 199, 122," + (0.55 * fade).toFixed(3) + ")";
        ctx.beginPath();
        ctx.fillStyle = color;
        ctx.arc(p.x, p.y, p.r * (0.7 + fade * 0.6), 0, Math.PI * 2);
        ctx.fill();
      }
      requestAnimationFrame(frame);
    }
    document.addEventListener("visibilitychange", function () {
      if (document.hidden) { running = false; }
      else if (!running) { running = true; requestAnimationFrame(frame); }
    });
    window.addEventListener("resize", resize);
    resize();
    requestAnimationFrame(frame);
  }

  /* ---------------- проявление при прокрутке ---------------- */
  function startReveals() {
    var targets = document.querySelectorAll(".reveal, .mask");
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
    }, { rootMargin: "0px 0px -8% 0px", threshold: 0.08 });
    targets.forEach(function (el) { io.observe(el); });

    var heroTitle = document.querySelector(".hero__title");
    if (heroTitle) {
      requestAnimationFrame(function () { heroTitle.classList.add("is-in"); });
    }
  }

  /* ---------------- аккордеоны: плавная высота ---------------- */
  function startAccordions() {
    document.querySelectorAll(".acc").forEach(function (box) {
      var items = box.querySelectorAll("details.acc__item");
      items.forEach(function (item) {
        var body = item.querySelector(".acc__body");
        item.addEventListener("toggle", function () {
          if (reduceMotion || !body) return;
          if (item.open) {
            body.style.height = "0px";
            body.style.overflow = "hidden";
            body.style.transition = "height .45s cubic-bezier(.22,.61,.36,1)";
            requestAnimationFrame(function () {
              body.style.height = body.scrollHeight + "px";
            });
            item.addEventListener("transitionend", function done() {
              if (item.open) {
                body.style.height = "";
                body.style.overflow = "";
                body.style.transition = "";
              }
              item.removeEventListener("transitionend", done);
            });
          } else {
            body.style.height = body.scrollHeight + "px";
            body.style.overflow = "hidden";
            body.style.transition = "height .35s cubic-bezier(.22,.61,.36,1)";
            requestAnimationFrame(function () { body.style.height = "0px"; });
            item.addEventListener("transitionend", function done() {
              if (!item.open) {
                body.style.height = "";
                body.style.overflow = "";
                body.style.transition = "";
              }
              item.removeEventListener("transitionend", done);
            });
          }
        });
      });
    });
  }

  /* ---------------- мобильное меню ---------------- */
  function startMenu() {
    var burger = document.querySelector(".top__burger");
    var menu = document.getElementById("menu");
    if (!burger || !menu) return;
    function setOpen(open) {
      document.body.classList.toggle("menu-open", open);
      burger.setAttribute("aria-expanded", open ? "true" : "false");
      if (open) {
        var first = menu.querySelector(".rail__link");
        if (first) window.setTimeout(function () { first.focus(); }, 60);
      }
    }
    burger.addEventListener("click", function () {
      setOpen(!document.body.classList.contains("menu-open"));
    });
    menu.addEventListener("click", function (e) {
      if (e.target.closest(".rail__link")) setOpen(false);
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && document.body.classList.contains("menu-open")) setOpen(false);
    });
  }

  /* ---------------- занавес перехода ---------------- */
  function startCurtain() {
    if (reduceMotion) return;
    var curtain = document.querySelector(".curtain");
    if (!curtain) return;

    if (document.documentElement.classList.contains("from-nav")) {
      document.documentElement.classList.add("curtain-out");
      window.setTimeout(function () {
        try { sessionStorage.removeItem("yg-nav"); } catch (e) {}
        document.documentElement.classList.remove("from-nav");
      }, 900);
    }

    var trigger = function (e) {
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
      document.body.classList.add("curtain-go");
      window.setTimeout(function () {
        try { sessionStorage.setItem("yg-nav", "1"); } catch (err) {}
        location.href = a.href;
      }, 430);
    };
    document.addEventListener("click", trigger);
  }

  /* ---------------- золотой курсор ---------------- */
  function startCursor() {
    if (reduceMotion || window.matchMedia("(hover: none)").matches) return;
    var dot = document.createElement("div");
    dot.className = "cursor";
    var ring = document.createElement("div");
    ring.className = "cursor__ring";
    document.body.append(dot, ring);

    var mx = window.innerWidth / 2, my = window.innerHeight / 2;
    var rx = mx, ry = my;
    window.addEventListener("mousemove", function (e) {
      mx = e.clientX; my = e.clientY;
      dot.style.transform = "translate(" + (mx - 3) + "px," + (my - 3) + "px)";
    });
    document.addEventListener("mouseover", function (e) {
      var hot = e.target.closest && e.target.closest("a, button, .idx, .acc__head, .mooncol, .rail__link");
      ring.classList.toggle("hot", !!hot);
    });
    (function loop() {
      rx += (mx - rx) * 0.18;
      ry += (my - ry) * 0.18;
      var s = ring.classList.contains("hot") ? 26 : 17;
      ring.style.transform = "translate(" + (rx - s) + "px," + (ry - s) + "px)";
      requestAnimationFrame(loop);
    })();
  }

  /* ---------------- инициализация ---------------- */
  function init() {
    paintIcons();
    startEmbers();
    startReveals();
    startAccordions();
    startMenu();
    startCurtain();
    startCursor();
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
