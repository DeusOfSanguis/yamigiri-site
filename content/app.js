/* =========================================================================
   ЯМИГИРИ — скрипты каркаса
   Снег, проявление блоков, переход «иней» без мерцания, меню-панель,
   ледяной курсор с откликом на клик.
   ========================================================================= */
(function () {
  "use strict";

  var reduce = !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  var root = document.documentElement;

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
  })();

  /* ------------------------------------------- заголовок по словам --- */
  (function titleIn() {
    var title = document.querySelector(".hero__title");
    if (!title || reduce) return;
    var words = title.querySelectorAll(".w");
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

  /* ------------------------------------------------------ переход «иней» ---
     Схема без мерцания:
     1) клик -> html.leaving: занавес плавно накрывает экран (220 мс)
     2) переход, флаг в sessionStorage
     3) новая страница: <html class="from-nav"> (ставится инлайн-скриптом в <head>)
        уже с непрозрачным занавесом -> сразу плавно убираем
     Никаких вспышек: занавес рисуется до первой отрисовки страницы.
  */
  (function pageTransition() {
    if (reduce) return;

    var frost = document.querySelector(".frost");
    var leaving = false;
    var pending = null;

    if (frost) {
      if (root.classList.contains("from-nav")) {
        // страница открыта после перехода: занавес уже на экране, убираем
        requestAnimationFrame(function () {
          requestAnimationFrame(function () {
            root.classList.add("nav-ready");
            setTimeout(function () {
              root.classList.remove("from-nav", "nav-ready");
              try { sessionStorage.removeItem("yg-nav"); } catch (e) {}
            }, 980);
          });
        });
      }
    }

    document.addEventListener("click", function (e) {
      if (e.defaultPrevented || e.button !== 0) return;
      if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;

      var a = e.target.closest && e.target.closest("a[href]");
      if (!a) return;

      var href = a.getAttribute("href");
      if (!href || href.charAt(0) === "#") return;
      if (a.target && a.target !== "_self") return;
      if (a.hasAttribute("download")) return;
      if (/^(mailto:|tel:|javascript:)/i.test(href)) return;
      if (a.host && a.host !== location.host) return;
      if (leaving) { e.preventDefault(); return; }

      e.preventDefault();
      leaving = true;
      pending = a.href;
      try { sessionStorage.setItem("yg-nav", "1"); } catch (err) {}
      root.classList.add("leaving");

      // если вкладку свернули — таймеры душит браузер, поэтому уходим сразу
      var go = function () {
        if (pending) { location.href = pending; pending = null; }
      };
      setTimeout(go, 620);
      // страховка: если по какой-то причине остались на странице — снимаем мороз
      setTimeout(function () {
        if (document.visibilityState === "hidden") return;
        if (!leaving) return;
        root.classList.remove("leaving");
        leaving = false;
        try { sessionStorage.removeItem("yg-nav"); } catch (err) {}
      }, 2200);
    });

    document.addEventListener("visibilitychange", function () {
      if (document.visibilityState === "hidden" && pending) {
        location.href = pending;
        pending = null;
      }
    });

    // назад/вперёд из кэша: снимаем возможные классы
    window.addEventListener("pageshow", function (ev) {
      leaving = false;
      if (ev.persisted) {
        root.classList.remove("leaving", "from-nav", "nav-ready");
      }
    });
  })();

  /* ------------------------------------------------------------ меню --- */
  (function menu() {
    var burger = document.querySelector(".top__burger");
    var panel = document.querySelector(".menu");
    if (!burger || !panel) return;

    function close() {
      panel.classList.remove("open");
      burger.classList.remove("open");
      document.body.classList.remove("menu-open");
    }

    burger.addEventListener("click", function () {
      var willOpen = !panel.classList.contains("open");
      panel.classList.toggle("open", willOpen);
      burger.classList.toggle("open", willOpen);
      document.body.classList.toggle("menu-open", willOpen);
    });

    panel.addEventListener("click", function (e) {
      if (e.target === panel) close();
    });

    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape") close();
    });
  })();

  /* -------------------------------------------------- курсор-снежинка --- */
  (function cursor() {
    if (reduce) return;
    if (!window.matchMedia || !window.matchMedia("(pointer: fine)").matches) return;

    var SPOKE = '<g stroke="currentColor" stroke-width="1" stroke-linecap="round">' +
      [0, 60, 120, 180, 240, 300].map(function (a) {
        return '<line x1="12" y1="12" x2="12" y2="2.6" transform="rotate(' + a + ' 12 12)"/>';
      }).join("") + "</g>" +
      '<g stroke="currentColor" stroke-width=".8" stroke-linecap="round" opacity=".85">' +
      [0, 60, 120, 180, 240, 300].map(function (a) {
        return '<path d="M12 5.4 L9.6 7.2 M12 5.4 L14.4 7.2" transform="rotate(' + a + ' 12 12)"/>';
      }).join("") + "</g>";

    var cur = document.createElement("div");
    cur.className = "cur";
    cur.innerHTML =
      '<div class="cur__halo"></div>' +
      '<div class="cur__wrap">' +
      '<svg class="cur__snow" viewBox="0 0 24 24" fill="none" aria-hidden="true">' + SPOKE + "</svg>" +
      "</div>";
    document.body.appendChild(cur);

    var mx = window.innerWidth / 2, my = window.innerHeight / 2;
    var cx = mx, cy = my, shown = false;

    document.addEventListener("mousemove", function (e) {
      if (!shown) { shown = true; root.classList.add("cursor-on"); }
      mx = e.clientX;
      my = e.clientY;
    }, { passive: true });

    (function loop() {
      cx += (mx - cx) * 0.22;
      cy += (my - cy) * 0.22;
      cur.style.transform = "translate3d(" + cx.toFixed(2) + "px," + cy.toFixed(2) + "px,0)";
      requestAnimationFrame(loop);
    })();

    var hot = "a, button, summary, .idx, .rail__link, .chips a, .mooncol, .acc__head";
    document.addEventListener("mouseover", function (e) {
      if (e.target.closest && e.target.closest(hot)) cur.classList.add("cur--hot");
    });
    document.addEventListener("mouseout", function (e) {
      if (e.target.closest && e.target.closest(hot)) cur.classList.remove("cur--hot");
    });

    function flake(x, y, angle) {
      var el = document.createElement("div");
      el.className = "cur-flake";
      el.style.left = x + "px";
      el.style.top = y + "px";
      el.innerHTML = '<svg viewBox="0 0 24 24" width="12" height="12" fill="none">' + SPOKE + "</svg>";
      document.body.appendChild(el);
      var dist = 26 + Math.random() * 34;
      var dx = Math.cos(angle) * dist;
      var dy = Math.sin(angle) * dist;
      requestAnimationFrame(function () {
        el.style.transform = "translate3d(" + dx.toFixed(1) + "px," + dy.toFixed(1) + "px,0) rotate(" + (angle * 57.3).toFixed(0) + "deg) scale(.4)";
        el.style.opacity = "0";
      });
      setTimeout(function () { el.remove(); }, 800);
    }

    document.addEventListener("mousedown", function () {
      for (var i = 0; i < 6; i++) {
        flake(mx, my, (Math.PI * 2 / 6) * i + Math.random() * 0.4);
      }
    });
  })();
})();
