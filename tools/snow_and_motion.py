# -*- coding: utf-8 -*-
"""Снег на canvas + входы секций + мелкие культовые штрихи (Ямигири)."""
import io
import sys

sys.stdout.reconfigure(encoding="utf-8")

ROOT = r"C:\Dev\git\yamigiri-site"

JS = r"""

/* ======================= Ямигири: снег и входы секций =======================
   Холодный снег поверх фона, мягкий вход секций с расфокусом, лёгкий
   параллакс обложки. Всё уважает prefers-reduced-motion.
   ========================================================================= */
(function () {
  if (window.__yamigiriSnow) return;
  window.__yamigiriSnow = true;

  var reduce = !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);

  /* ---------- снег ---------- */
  var canvas = null;
  var ctx = null;
  var flakes = [];
  var w = 0, h = 0, dpr = 1, last = 0;

  function makeCanvas() {
    if (canvas) return;
    canvas = document.createElement("canvas");
    canvas.id = "jjk-snow";
    canvas.setAttribute("aria-hidden", "true");
    canvas.style.cssText =
      "position:fixed;inset:0;width:100%;height:100%;pointer-events:none;" +
      "z-index:1;opacity:.55;mix-blend-mode:screen";
    document.body.appendChild(canvas);
    ctx = canvas.getContext("2d");
  }

  function resize() {
    if (!canvas) return;
    dpr = Math.min(window.devicePixelRatio || 1, 2);
    w = window.innerWidth;
    h = window.innerHeight;
    canvas.width = Math.floor(w * dpr);
    canvas.height = Math.floor(h * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    build();
  }

  function build() {
    var count = Math.min(140, Math.round((w * h) / 22000));
    flakes.length = 0;
    for (var i = 0; i < count; i++) {
      flakes.push({
        x: Math.random() * w,
        y: Math.random() * h,
        r: 0.5 + Math.random() * 1.9,
        vy: 0.15 + Math.random() * 0.5,
        vx: -0.12 + Math.random() * 0.24,
        a: 0.15 + Math.random() * 0.45,
        ph: Math.random() * Math.PI * 2,
        sp: 0.2 + Math.random() * 0.7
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
      f.x += (f.vx + Math.sin(f.ph) * 0.35) * dt;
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

  if (!reduce) {
    makeCanvas();
    resize();
    var rt;
    window.addEventListener("resize", function () {
      clearTimeout(rt);
      rt = setTimeout(resize, 180);
    });
    requestAnimationFrame(frame);
  }

  /* ---------- вход секций: расфокус -> резкость ---------- */
  (function sections() {
    var list = Array.prototype.slice.call(document.querySelectorAll("main .s, main .hb-section"));
    if (!list.length) return;
    if (reduce || !("IntersectionObserver" in window)) {
      list.forEach(function (el) { el.classList.add("sg-in"); });
      return;
    }
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (!e.isIntersecting) return;
        e.target.classList.add("sg-in");
        io.unobserve(e.target);
      });
    }, { rootMargin: "0px 0px -8% 0px", threshold: 0.08 });
    list.forEach(function (el) { io.observe(el); });
  })();

  /* ---------- лёгкий параллакс обложки ---------- */
  (function heroParallax() {
    if (reduce) return;
    var media = document.querySelector(".hero__media .bg, .hero__media img");
    var hero = document.querySelector(".hero");
    if (!media || !hero) return;
    var ticking = false;
    window.addEventListener("scroll", function () {
      if (ticking) return;
      ticking = true;
      requestAnimationFrame(function () {
        var y = window.scrollY || 0;
        if (y < window.innerHeight * 1.2) {
          media.style.transform = "translate3d(0," + (y * 0.12).toFixed(1) + "px,0) scale(1.04)";
        }
        ticking = false;
      });
    }, { passive: true });
  })();

  /* ---------- снежинки в шапке: мерцание печатей ---------- */
  (function sealGlow() {
    if (reduce) return;
    document.querySelectorAll(".nav__seals .seal").forEach(function (seal, i) {
      seal.style.animation = "sealBreath 7s ease-in-out " + (i * 0.35).toFixed(2) + "s infinite";
    });
  })();
})();
"""

CSS = r"""

/* ======================= Ямигири: снег, входы, мерцание ================== */

/* вход секций: из расфокуса в резкость */
main .s,
main .hb-section{
  transition: opacity .9s cubic-bezier(.22,.61,.36,1),
              transform .9s cubic-bezier(.22,.61,.36,1),
              filter .9s cubic-bezier(.22,.61,.36,1);
}
main .s:not(.sg-in),
main .hb-section:not(.sg-in){
  opacity: 0;
  transform: translateY(22px);
  filter: blur(7px);
}
main .s.sg-in,
main .hb-section.sg-in{
  opacity: 1;
  transform: none;
  filter: none;
}

/* мерцание печатей в шапке */
@keyframes sealBreath{
  0%, 100%{ box-shadow: 0 0 0 1px rgba(191,232,255,.06), inset 0 0 0 rgba(191,232,255,0); }
  50%{ box-shadow: 0 0 18px -6px rgba(191,232,255,.55), inset 0 0 14px rgba(191,232,255,.10); }
}

/* иней на кромке обложки */
.hero::after{
  content: "";
  position: absolute;
  left: 0; right: 0; bottom: -1px;
  height: 140px;
  pointer-events: none;
  background: linear-gradient(180deg, transparent, rgba(5,10,20,.85)),
              radial-gradient(60% 120% at 50% 100%, rgba(191,232,255,.18), transparent 70%);
  mask-image: radial-gradient(120% 100% at 50% 100%, #000 45%, transparent 85%);
  -webkit-mask-image: radial-gradient(120% 100% at 50% 100%, #000 45%, transparent 85%);
}

/* шторка перехода: ледяной градиент вместо крови */
.veil__fill{
  background: linear-gradient(180deg, #0b1a2a 0%, #123a52 45%, #1b4a66 100%) !important;
}
.veil__bar i,
.veil__fill::after{
  background-image: var(--irid) !important;
}

/* карточки: морозный подъём */
.mooncol,
.acc__item,
.card,
.tile{
  transition: transform .45s cubic-bezier(.22,.61,.36,1),
              border-color .45s ease,
              box-shadow .45s ease;
}
.mooncol:hover,
.card:hover{
  transform: translateY(-4px);
  box-shadow: 0 24px 60px -34px rgba(191,232,255,.55);
}

/* аккордеон: плавное раскрытие */
.acc__body{
  animation: accIn .35s ease both;
}
@keyframes accIn{
  from{ opacity: 0; transform: translateY(-4px); }
  to{ opacity: 1; transform: none; }
}

/* цитаты в бегущей строке: лёгкое дыхание */
.marquee__item{
  animation: none;
}

@media (prefers-reduced-motion: reduce){
  main .s,
  main .hb-section{ opacity: 1 !important; transform: none !important; filter: none !important; }
  #jjk-snow{ display: none !important; }
}
"""


def patch_js():
    path = ROOT + r"\content\app.js"
    s = io.open(path, encoding="utf-8").read()
    if "yamigiriSnow" in s:
        print("app.js: снег уже есть")
        return
    io.open(path, "w", encoding="utf-8").write(s + JS)
    print("app.js: добавлен снег и входы секций")


def patch_css():
    path = ROOT + r"\content\theme.css"
    s = io.open(path, encoding="utf-8").read()
    if "Ямигири: снег, входы, мерцание" in s:
        print("theme.css: снег уже есть")
        return
    io.open(path, "w", encoding="utf-8").write(s + CSS)
    print("theme.css: добавлены снег и переходы")


patch_js()
patch_css()
