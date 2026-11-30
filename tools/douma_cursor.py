# -*- coding: utf-8 -*-
"""Курсор-снежинка и медленные «ледяные» анимации в духе Доумы."""
import io
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")

ROOT = r"C:\Dev\git\yamigiri-site"
CSS_PATH = ROOT + r"\content\theme.css"
JS_PATH = ROOT + r"\content\app.js"

# ---------------------------------------------------------------- CSS ---
css = io.open(CSS_PATH, encoding="utf-8").read()

# вырезаем старый курсор (точка + кольцо)
css = re.sub(r"/\* =+ курсор «лёд» =+ \*/.*?html\.cursor-on,\nhtml\.cursor-on a,\nhtml\.cursor-on button,\nhtml\.cursor-on summary\{ cursor: none; \}",
             "", css, flags=re.S)

NEW_CURSOR = r"""
/* ======================= курсор-снежинка (Доума) ======================= */
.cur{
  position: fixed;
  left: 0; top: 0;
  z-index: 120;
  pointer-events: none;
  opacity: 0;
  will-change: transform;
  transition: opacity .3s ease;
}
html.cursor-on .cur{ opacity: 1; }

.cur__wrap{
  position: absolute;
  left: 0; top: 0;
  width: 0; height: 0;
  transition: transform .3s cubic-bezier(.22,.61,.36,1);
}
.cur--hot .cur__wrap{ transform: scale(1.45); }

.cur__halo{
  position: absolute;
  left: -34px; top: -34px;
  width: 68px; height: 68px;
  border-radius: 50%;
  background: radial-gradient(circle, rgba(191,232,255,.20), rgba(191,232,255,.05) 55%, transparent 72%);
  opacity: .55;
  transition: opacity .3s ease, transform .3s ease;
}
.cur--hot .cur__halo{ opacity: 1; transform: scale(1.25); }

.cur__snow{
  position: absolute;
  left: -13px; top: -13px;
  width: 26px; height: 26px;
  color: #dff3ff;
  filter: drop-shadow(0 0 9px rgba(191,232,255,.55));
  animation: curSpin 22s linear infinite;
  transition: color .3s ease;
}
.cur--hot .cur__snow{ color: #fff2d6; }
@keyframes curSpin{ to{ transform: rotate(360deg); } }

/* вспышка при клике: шесть снежинок разлетаются */
.cur-flake{
  position: fixed;
  z-index: 119;
  width: 12px; height: 12px;
  margin: -6px 0 0 -6px;
  pointer-events: none;
  color: #e6f7ff;
  opacity: .95;
  transition: transform .75s cubic-bezier(.18,.72,.28,1), opacity .75s ease;
}

html.cursor-on,
html.cursor-on a,
html.cursor-on button,
html.cursor-on summary{ cursor: none; }

/* ======================= медленные «ледяные» пульсы ======================= */

/* дыхание свечения обложки */
.hero__veil::after{
  content: "";
  position: absolute;
  inset: 0;
  background: radial-gradient(60% 50% at 50% 40%, rgba(191,232,255,.14), transparent 72%);
  animation: breath 11s ease-in-out infinite;
}
@keyframes breath{
  0%, 100%{ opacity: .35; transform: scale(1); }
  50%{ opacity: .75; transform: scale(1.04); }
}

/* канзи-водяной знак мерцает, как иней на свету */
.page__kanji,
.shead__kanji{
  animation: frostGlow 9s ease-in-out infinite;
}
@keyframes frostGlow{
  0%, 100%{ opacity: .55; }
  50%{ opacity: .95; }
}

/* линия под заголовком главы медленно переливается */
.shead__line,
.page__rule{
  background-size: 220% 100%;
  animation: iridShift 14s linear infinite;
}
@keyframes iridShift{
  from{ background-position: 0% 50%; }
  to{ background-position: 200% 50%; }
}

/* карточка при наведении покрывается инеем */
.mooncol::after,
.acc__item::after{
  content: "";
  position: absolute;
  inset: 0;
  border-radius: inherit;
  pointer-events: none;
  opacity: 0;
  background: radial-gradient(120% 80% at 50% 0%, rgba(216,242,255,.12), transparent 70%);
  transition: opacity .5s ease;
}
.mooncol, .acc__item{ position: relative; }
.mooncol:hover::after,
.acc__item:hover::after{ opacity: 1; }

@media (prefers-reduced-motion: reduce){
  .cur{ display: none; }
  .hero__veil::after,
  .page__kanji,
  .shead__kanji,
  .shead__line,
  .page__rule{ animation: none; }
}
"""

css = css.rstrip() + "\n" + NEW_CURSOR
io.open(CSS_PATH, "w", encoding="utf-8").write(css)
print("theme.css: курсор-снежинка и пульсы")

# ---------------------------------------------------------------- JS ---
js = io.open(JS_PATH, encoding="utf-8").read()

start = js.find("  /* ------------------------------------------------------ курсор «лёд» --- */")
end = js.find("})();", js.rfind("  })();"))
if start < 0:
    raise SystemExit("блок курсора не найден")

CURSOR_JS = r'''  /* -------------------------------------------------- курсор-снежинка --- */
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
'''

js = js[:start] + CURSOR_JS + js[end:]
io.open(JS_PATH, "w", encoding="utf-8").write(js)
print("app.js: курсор-снежинка")
