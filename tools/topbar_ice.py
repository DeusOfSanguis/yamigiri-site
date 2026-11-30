# -*- coding: utf-8 -*-
"""Верхняя навигация вместо боковой панели + ледяной переход без вспышки."""
import io
import sys

sys.stdout.reconfigure(encoding="utf-8")

ROOT = r"C:\Dev\git\yamigiri-site"

# ---------------------------------------------------------------- CSS ---
CSS = r"""
/* ======================= верхняя навигация =======================
   Боковая панель убрана: главы живут в тонкой полосе сверху,
   на мобиле — бургер и полноэкранный список.
   ================================================================= */
:root{ --rail: 0px; --top-h: 62px; }

body{
  padding-left: 0 !important;
  padding-top: var(--top-h);
}

.rail{ display: none !important; }

.top{
  position: fixed;
  top: 0; left: 0; right: 0;
  z-index: 60;
  height: var(--top-h);
  display: flex;
  align-items: center;
  gap: 20px;
  padding: 0 clamp(14px, 3vw, 34px);
  background: linear-gradient(180deg, rgba(5,10,20,.92), rgba(5,10,20,.72));
  backdrop-filter: blur(10px);
  border-bottom: 1px solid var(--line);
}
.top::after{
  content: "";
  position: absolute;
  left: 0; right: 0; bottom: -1px;
  height: 1px;
  background-image: var(--irid);
  opacity: .28;
}

.top__mark{
  display: flex;
  align-items: center;
  gap: 10px;
  flex: 0 0 auto;
}
.top__kanji{
  font-family: var(--serif);
  font-size: 24px;
  line-height: 1;
  color: transparent;
  background-image: linear-gradient(160deg, #ffffff, var(--ice-soft) 50%, var(--ice));
  -webkit-background-clip: text;
  background-clip: text;
  -webkit-text-fill-color: transparent;
}
.top__name{
  font-family: var(--serif);
  font-size: 14px;
  letter-spacing: .22em;
  text-transform: uppercase;
  white-space: nowrap;
}

.top__nav{
  display: flex;
  align-items: center;
  gap: 2px;
  margin-left: auto;
  overflow-x: auto;
  scrollbar-width: none;
}
.top__nav::-webkit-scrollbar{ display: none; }

.top__link{
  position: relative;
  display: flex;
  align-items: baseline;
  gap: 7px;
  padding: 8px 10px;
  white-space: nowrap;
  font-size: 12px;
  letter-spacing: .05em;
  color: rgba(191,232,255,.58);
  transition: color .3s var(--ease);
}
.top__link b{
  font-family: var(--serif);
  font-weight: 500;
  font-size: 10px;
  letter-spacing: .14em;
  color: rgba(226,203,154,.5);
  transition: color .3s var(--ease);
}
.top__link::after{
  content: "";
  position: absolute;
  left: 10px; right: 10px; bottom: 2px;
  height: 1px;
  background-image: var(--irid);
  transform: scaleX(0);
  transform-origin: left;
  transition: transform .4s var(--ease);
  opacity: .9;
}
.top__link:hover{ color: var(--frost); }
.top__link:hover::after{ transform: scaleX(1); }
.top__link.on{ color: #ffffff; }
.top__link.on b{ color: var(--gold); }
.top__link.on::after{ transform: scaleX(1); }

.top__burger{ display: none; }

/* ======================= ледяной переход =======================
   Не вспышка: экран подёргивается морозом — подложка мутнеет,
   от краёв наползает иней, страница чуть отступает и расфокусируется.
   ============================================================== */
.frost{
  background:
    radial-gradient(118% 118% at 50% 50%,
      rgba(5,10,20,0) 40%,
      rgba(107,163,196,.20) 66%,
      rgba(191,232,255,.42) 84%,
      rgba(234,247,255,.62) 100%),
    linear-gradient(180deg, rgba(5,10,20,.30), rgba(5,10,20,.46));
  backdrop-filter: blur(0px) saturate(1);
  -webkit-backdrop-filter: blur(0px) saturate(1);
  transition: opacity .34s ease, backdrop-filter .34s ease;
}
html.leaving .frost{
  opacity: 1;
  backdrop-filter: blur(7px) saturate(.8);
  -webkit-backdrop-filter: blur(7px) saturate(.8);
}
html.from-nav .frost{
  opacity: 1;
  backdrop-filter: blur(7px) saturate(.8);
  -webkit-backdrop-filter: blur(7px) saturate(.8);
  transition: none;
}
html.from-nav.nav-ready .frost{
  opacity: 0;
  backdrop-filter: blur(0px) saturate(1);
  -webkit-backdrop-filter: blur(0px) saturate(1);
  transition: opacity .5s ease, backdrop-filter .5s ease;
}

.sheet{
  transition: transform .34s var(--ease), filter .34s var(--ease), opacity .34s var(--ease);
}
html.leaving .sheet{
  transform: scale(.988);
  filter: blur(1.5px);
  opacity: .82;
}
html.from-nav .sheet{
  transform: scale(.988);
  filter: blur(1.5px);
  opacity: .82;
  transition: none;
}
html.from-nav.nav-ready .sheet{
  transform: none;
  filter: none;
  opacity: 1;
  transition: transform .55s var(--ease), filter .55s var(--ease), opacity .55s var(--ease);
}

/* ======================= мобилка ======================= */
@media (max-width: 980px){
  .top__nav{ display: none; }
  .top__burger{
    display: flex;
    flex-direction: column;
    justify-content: center;
    gap: 5px;
    margin-left: auto;
    width: 40px; height: 38px;
    padding: 0 9px;
    border: 1px solid var(--line);
    border-radius: 9px;
    background: rgba(191,232,255,.04);
  }
  .top__burger span{
    display: block;
    height: 1px;
    background: rgba(234,246,255,.75);
    transition: transform .3s var(--ease), opacity .3s var(--ease);
  }
  .top__burger.open span:nth-child(1){ transform: translateY(6px) rotate(45deg); }
  .top__burger.open span:nth-child(2){ opacity: 0; }
  .top__burger.open span:nth-child(3){ transform: translateY(-6px) rotate(-45deg); }

  .menu{ padding-top: calc(var(--top-h) + 18px); }
  .menu__list .top__link{
    display: flex;
    padding: 15px 2px;
    border-bottom: 1px solid var(--line);
    font-family: var(--serif);
    font-size: 22px;
    letter-spacing: .01em;
    color: rgba(234,246,255,.82);
  }
  .menu__list .top__link b{ font-size: 11px; color: var(--gold-dim); }
  .menu__list .top__link::after{ display: none; }
  .menu__list .top__link.on{ color: #fff; }
  .menu__list .top__link.on b{ color: var(--gold); }
}

@media (prefers-reduced-motion: reduce){
  html.leaving .sheet,
  html.from-nav .sheet{ transform: none; filter: none; opacity: 1; }
  .frost{ display: none; }
}
"""

path = ROOT + r"\content\theme.css"
css = io.open(path, encoding="utf-8").read()
marker = "верхняя навигация"
if marker in css:
    css = css.split("/* ======================= верхняя навигация")[0].rstrip()
css = css.rstrip() + "\n" + CSS
io.open(path, "w", encoding="utf-8").write(css)
print("theme.css: верхняя панель и ледяной переход")

# ---------------------------------------------------------------- JS ---
js_path = ROOT + r"\content\app.js"
js = io.open(js_path, encoding="utf-8").read()
js = js.replace('document.querySelector(".rail__burger")', 'document.querySelector(".top__burger")')
io.open(js_path, "w", encoding="utf-8").write(js)
print("app.js: бургер верхней панели")
