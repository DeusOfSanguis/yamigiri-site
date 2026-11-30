# -*- coding: utf-8 -*-
"""Снег под контентом + морозная пыль на обложке (без глитчей слоёв)."""
import io
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")

ROOT = r"C:\Dev\git\yamigiri-site"

# 1) canvas — под контентом
js_path = ROOT + r"\content\app.js"
js = io.open(js_path, encoding="utf-8").read()
js = js.replace("z-index:1;opacity:.62;transform:translateZ(0);contain:strict",
                "z-index:0;opacity:.7")
io.open(js_path, "w", encoding="utf-8").write(js)
print("app.js: снег под контентом")

# 2) контент выше снега + морозная пыль
css_path = ROOT + r"\content\theme.css"
css = io.open(css_path, encoding="utf-8").read()

EXTRA = """
/* ======================= снег и морозная пыль ======================= */

/* контент всегда выше снежного слоя */
.nav{ z-index: 80; }
.hero, .hero--inner, .marquee, main, .footer{
  position: relative;
  z-index: 1;
}

/* морозная пыль на обложке: медленно плывущие крупинки */
.hero::before{
  content: "";
  position: absolute;
  inset: 0;
  z-index: 2;
  pointer-events: none;
  opacity: .5;
  background-image:
    radial-gradient(1.2px 1.2px at 12% 18%, rgba(234,247,255,.85), transparent 60%),
    radial-gradient(1.6px 1.6px at 28% 64%, rgba(234,247,255,.7), transparent 60%),
    radial-gradient(1px 1px at 44% 32%, rgba(234,247,255,.8), transparent 60%),
    radial-gradient(1.8px 1.8px at 61% 76%, rgba(234,247,255,.6), transparent 60%),
    radial-gradient(1.1px 1.1px at 73% 22%, rgba(234,247,255,.85), transparent 60%),
    radial-gradient(1.5px 1.5px at 86% 58%, rgba(234,247,255,.65), transparent 60%),
    radial-gradient(1px 1px at 92% 84%, rgba(234,247,255,.7), transparent 60%),
    radial-gradient(1.3px 1.3px at 8% 88%, rgba(234,247,255,.6), transparent 60%);
  background-size: 340px 260px, 420px 320px, 300px 240px, 480px 360px,
                   380px 300px, 460px 340px, 320px 260px, 440px 330px;
  animation: frostDrift 42s linear infinite;
}
@keyframes frostDrift{
  from{ background-position: 0 0, 0 0, 0 0, 0 0, 0 0, 0 0, 0 0, 0 0; }
  to{ background-position: 340px 260px, -420px 320px, 300px -240px, 480px 360px,
                          -380px 300px, 460px -340px, 320px 260px, -440px 330px; }
}

@media (prefers-reduced-motion: reduce){
  .hero::before{ animation: none; }
}
"""

if "морозная пыль на обложке" not in css:
    css += EXTRA
    io.open(css_path, "w", encoding="utf-8").write(css)
    print("theme.css: морозная пыль + слои")
else:
    print("theme.css: уже есть")
