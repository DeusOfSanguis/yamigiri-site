# -*- coding: utf-8 -*-
"""Медленный переход с ледяной коркой: иней нарастает от краёв."""
import io
import sys

sys.stdout.reconfigure(encoding="utf-8")

ROOT = r"C:\Dev\git\yamigiri-site"

# ---------------------------------------------------------------- CSS ---
CSS = r"""
/* ======================= переход: ледяная корка =======================
   Медленно (0.8 с): страница уходит в мороз, от краёв нарастает корка
   из кристаллов, по центру остаётся прозрачное окно.
   ===================================================================== */

/* слой тумана и размытия */
.frost{
  background:
    radial-gradient(120% 120% at 50% 50%,
      rgba(5,10,20,0) 34%,
      rgba(122,178,210,.26) 60%,
      rgba(200,236,255,.50) 80%,
      rgba(240,250,255,.72) 100%),
    linear-gradient(180deg, rgba(5,10,20,.28), rgba(5,10,20,.44));
  backdrop-filter: blur(0px) saturate(1);
  -webkit-backdrop-filter: blur(0px) saturate(1);
  transition: opacity .8s cubic-bezier(.3,.05,.2,1),
              backdrop-filter .8s cubic-bezier(.3,.05,.2,1);
}

/* корка: кристаллическая текстура, растёт от краёв к центру */
.frost::before{
  content: "";
  position: absolute;
  inset: -6%;
  pointer-events: none;
  opacity: 0;
  transform: scale(1.12);
  background-image:
    url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='420' height='420'%3E%3Cfilter id='f'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='4' seed='7'/%3E%3CfeColorMatrix type='saturate' values='0'/%3E%3CfeComponentTransfer%3E%3CfeFuncA type='linear' slope='1.4' intercept='-.32'/%3E%3C/feComponentTransfer%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23f)' opacity='.9'/%3E%3C/svg%3E"),
    repeating-conic-gradient(from 12deg at 50% 50%,
      rgba(255,255,255,.10) 0deg 1.2deg,
      rgba(191,232,255,0) 1.2deg 9deg);
  background-size: 420px 420px, 100% 100%;
  mix-blend-mode: screen;
  -webkit-mask-image: radial-gradient(circle at 50% 50%, transparent 22%, #000 68%);
  mask-image: radial-gradient(circle at 50% 50%, transparent 22%, #000 68%);
  transition: opacity .85s cubic-bezier(.3,.05,.2,1),
              transform 1.1s cubic-bezier(.3,.05,.2,1);
}

/* тонкие прожилки льда поверх корки */
.frost::after{
  content: "";
  position: absolute;
  inset: 0;
  pointer-events: none;
  opacity: 0;
  background-image:
    repeating-linear-gradient(115deg, rgba(255,255,255,.10) 0 1px, transparent 1px 26px),
    repeating-linear-gradient(65deg, rgba(216,242,255,.08) 0 1px, transparent 1px 34px);
  -webkit-mask-image: radial-gradient(circle at 50% 50%, transparent 30%, #000 76%);
  mask-image: radial-gradient(circle at 50% 50%, transparent 30%, #000 76%);
  transition: opacity .9s cubic-bezier(.3,.05,.2,1);
}

/* уход */
html.leaving .frost{
  opacity: 1;
  backdrop-filter: blur(9px) saturate(.72);
  -webkit-backdrop-filter: blur(9px) saturate(.72);
}
html.leaving .frost::before{ opacity: .9; transform: scale(1); }
html.leaving .frost::after{ opacity: .55; }

/* страница под коркой: отступает и мутнеет медленно */
.sheet{
  transition: transform .8s cubic-bezier(.3,.05,.2,1),
              filter .8s cubic-bezier(.3,.05,.2,1),
              opacity .8s cubic-bezier(.3,.05,.2,1);
}
html.leaving .sheet{
  transform: scale(.975);
  filter: blur(3px) saturate(.85);
  opacity: .7;
}

/* приход: корка уже на экране, отпускаем её плавно */
html.from-nav .frost{
  opacity: 1;
  backdrop-filter: blur(9px) saturate(.72);
  -webkit-backdrop-filter: blur(9px) saturate(.72);
  transition: none;
}
html.from-nav .frost::before{ opacity: .9; transform: scale(1); transition: none; }
html.from-nav .frost::after{ opacity: .55; transition: none; }

html.from-nav .sheet{
  transform: scale(.975);
  filter: blur(3px) saturate(.85);
  opacity: .7;
  transition: none;
}

html.from-nav.nav-ready .frost{
  opacity: 0;
  backdrop-filter: blur(0px) saturate(1);
  -webkit-backdrop-filter: blur(0px) saturate(1);
  transition: opacity 1s cubic-bezier(.3,.05,.2,1),
              backdrop-filter 1s cubic-bezier(.3,.05,.2,1);
}
html.from-nav.nav-ready .frost::before{
  opacity: 0;
  transform: scale(1.08);
  transition: opacity .95s cubic-bezier(.3,.05,.2,1),
              transform 1.2s cubic-bezier(.3,.05,.2,1);
}
html.from-nav.nav-ready .frost::after{
  opacity: 0;
  transition: opacity .8s cubic-bezier(.3,.05,.2,1);
}
html.from-nav.nav-ready .sheet{
  transform: none;
  filter: none;
  opacity: 1;
  transition: transform 1.05s cubic-bezier(.3,.05,.2,1),
              filter 1.05s cubic-bezier(.3,.05,.2,1),
              opacity 1.05s cubic-bezier(.3,.05,.2,1);
}

@media (prefers-reduced-motion: reduce){
  .frost{ display: none; }
  html.leaving .sheet,
  html.from-nav .sheet{ transform: none; filter: none; opacity: 1; }
}
"""

path = ROOT + r"\content\theme.css"
css = io.open(path, encoding="utf-8").read()
marker = "переход: ледяная корка"
if marker in css:
    css = css.split("/* ======================= переход: ледяная корка")[0].rstrip()
css = css.rstrip() + "\n" + CSS
io.open(path, "w", encoding="utf-8").write(css)
print("theme.css: медленный переход с коркой")

# ---------------------------------------------------------------- JS ---
js_path = ROOT + r"\content\app.js"
js = io.open(js_path, encoding="utf-8").read()

js = js.replace("      }, 230);", "      }, 620);")
js = js.replace("            }, 520);", "            }, 980);")

io.open(js_path, "w", encoding="utf-8").write(js)
print("app.js: тайминги перехода замедлены")
