# -*- coding: utf-8 -*-
"""Перекраска сайта Ямигири в стиль Доумы: лёд, лотос, радужный веер, пастельное золото.

Палитра Доумы:
  лёд          #8fd6ff
  глубокий лёд #123a52
  иней         #d8f2ff
  ночь         #050a14
  веер-золото  #e6cf9b
  радуга       #a9e7ff → #c9b6ff → #ffd9a8
"""
import io
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")

ROOT = r"C:\Dev\git\yamigiri-site"

# ------------------------------------------------------------------ палитра ---
RGB = {
    "58,180,224": "143,214,255",   # акцент -> лёд
    "10,58,90": "18,58,82",        # глубина
    "159,212,255": "216,242,255",  # вспышка -> иней
    "5,12,24": "5,10,20",          # фон
    "10,26,42": "10,21,34",
    "7,16,28": "7,14,24",
    "224,240,248": "234,246,255",  # основной текст
    "138,176,194": "147,179,199",  # приглушённый
    "127,199,239": "185,231,255",
    "122,190,230": "170,220,250",
}

HEX = {
    "#3ab4e0": "#8fd6ff",
    "#0a3a5a": "#123a52",
    "#9fd4ff": "#d8f2ff",
    "#050c18": "#050a14",
    "#0a1a2a": "#0a1522",
    "#0c2234": "#0d1b2b",
    "#10293e": "#132538",
    "#e0f0f8": "#eaf6ff",
    "#8ab0c2": "#93b3c7",
    "#d2b500": "#e6cf9b",
    "#d8bc52": "#e6cf9b",
    "#071018": "#070c15",
    "#081420": "#08111c",
    "#0b1a2c": "#0b1727",
    "#060e18": "#060c15",
    "#081322": "#08111f",
    "#0b1628": "#0b1424",
    "#060f1a": "#060c16",
    "#1d5f85": "#2a6f92",
    "#071a2c": "#08192a",
    "#17506f": "#1e5470",
    "#7fc7ef": "#b9e7ff",
    "#d6ecff": "#e9f7ff",
}

CSS_EXTRA = """
/* ============ стиль Доумы: лёд, лотос, радужный веер ============ */
:root{
  --d-ice: #8fd6ff;
  --d-frost: #d8f2ff;
  --d-gold: #e6cf9b;
  --d-void: #050a14;
  --irid: linear-gradient(90deg, #a9e7ff 0%, #c9b6ff 35%, #ffd9a8 65%, #a9e7ff 100%);
}

/* тонкая радужная линия вместо однотонной */
.shead__line,
.mooncol__foot + *,
.hero__eyebrow::before,
.footer__glow{
  background-image: var(--irid) !important;
  opacity: .75;
}

/* канзи — как иней с радужным краем */
.shead__kanji,
.hero__kanji .v,
.hero__crest span,
.preloader__kanji{
  background-image: linear-gradient(160deg, #ffffff 0%, var(--d-frost) 35%, var(--d-ice) 70%, #b9a8ff 100%);
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
  -webkit-text-fill-color: transparent;
}

/* золото веера — на акцентах и печатях */
.seal--on,
.seal:hover,
.btn--blood,
.nav__cta{
  border-color: rgba(230,207,155,.55) !important;
}
.btn--blood{
  background: linear-gradient(135deg, rgba(143,214,255,.22), rgba(230,207,155,.22)) !important;
  color: #f4fbff !important;
}

/* фон: морозная дымка и лёд по краям */
body::after{
  content: "";
  position: fixed;
  inset: 0;
  pointer-events: none;
  z-index: 0;
  background:
    radial-gradient(900px 520px at 82% 8%, rgba(143,214,255,.10), transparent 62%),
    radial-gradient(700px 420px at 12% 88%, rgba(201,182,255,.07), transparent 66%),
    radial-gradient(600px 380px at 50% 0%, rgba(230,207,155,.05), transparent 70%);
}

/* аккордеон: ледяная кромка */
.acc__item[open]{
  border-color: rgba(143,214,255,.35) !important;
  box-shadow: inset 0 0 0 1px rgba(216,242,255,.06);
}

/* карточки лун — иней по контуру */
.mooncol{
  border-color: rgba(143,214,255,.18) !important;
}
.mooncol:hover{
  border-color: rgba(230,207,155,.45) !important;
}
"""


def repaint():
    path = ROOT + r"\content\theme.css"
    css = io.open(path, encoding="utf-8").read()
    for old, new in RGB.items():
        parts = [p.strip() for p in old.split(",")]
        pat = r"(rgba?\(\s*)" + r"\s*,\s*".join(parts) + r"(\s*[,)])"
        css = re.sub(pat, lambda m, n=new: m.group(1) + n + m.group(2), css)
    for old, new in HEX.items():
        css = css.replace(old, new)
    if "стиль Доумы" not in css:
        css += CSS_EXTRA
    io.open(path, "w", encoding="utf-8").write(css)
    print("theme.css: палитра Доумы")


def rebrand():
    path = ROOT + r"\build.py"
    s = io.open(path, encoding="utf-8").read()

    s = s.replace('<span class="preloader__kanji">血</span>',
                  '<span class="preloader__kanji">蓮</span>')
    s = s.replace("<span>Возгордись</span>", "<span>Вечный Рай</span>")
    s = s.replace("своей расой, своей кровью", "лёд, лотос и вечность")
    s = s.replace('sig = (sig or "").strip() or "血"', 'sig = (sig or "").strip() or "蓮"')
    s = s.replace("<p>鬼 · 血 · 月</p>", "<p>鬼 · 蓮 · 氷</p>")
    s = s.replace('data-veil-sigil', 'data-veil-sigil')

    io.open(path, "w", encoding="utf-8").write(s)
    print("build.py: тексты прелоадера и шторки")


repaint()
rebrand()
