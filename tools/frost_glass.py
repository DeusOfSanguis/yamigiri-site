# -*- coding: utf-8 -*-
"""Корка как замёрзшее стекло: радиальные грани и круги, без шума."""
import io
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")

PATH = r"C:\Dev\git\yamigiri-site\content\theme.css"
css = io.open(PATH, encoding="utf-8").read()

NEW_BEFORE = r"""/* корка: замёрзшее стекло — грани расходятся от центра к краям */
.frost::before{
  content: "";
  position: absolute;
  inset: -4%;
  pointer-events: none;
  opacity: 0;
  transform: scale(1.08);
  background-image:
    repeating-conic-gradient(from 0deg at 50% 50%,
      rgba(255,255,255,.085) 0deg .7deg,
      rgba(255,255,255,0) .7deg 6deg),
    repeating-radial-gradient(circle at 50% 50%,
      rgba(216,242,255,.10) 0 1.5px,
      rgba(216,242,255,0) 1.5px 86px),
    radial-gradient(120% 120% at 50% 50%,
      rgba(255,255,255,0) 38%,
      rgba(216,242,255,.22) 72%,
      rgba(255,255,255,.45) 100%);
  -webkit-mask-image: radial-gradient(circle at 50% 50%, transparent 20%, #000 70%);
  mask-image: radial-gradient(circle at 50% 50%, transparent 20%, #000 70%);
  transition: opacity .85s cubic-bezier(.3,.05,.2,1),
              transform 1.1s cubic-bezier(.3,.05,.2,1);
}"""

css = re.sub(r"/\* корка: [^\n]*\n\.frost::before\{.*?\n\}", NEW_BEFORE, css, count=1, flags=re.S)

# прожилки: тоньше и реже
css = re.sub(
    r"\.frost::after\{.*?\n\}",
    """.frost::after{
  content: "";
  position: absolute;
  inset: 0;
  pointer-events: none;
  opacity: 0;
  background-image:
    repeating-linear-gradient(118deg, rgba(255,255,255,.055) 0 1px, transparent 1px 42px),
    repeating-linear-gradient(62deg, rgba(216,242,255,.045) 0 1px, transparent 1px 56px);
  -webkit-mask-image: radial-gradient(circle at 50% 50%, transparent 34%, #000 78%);
  mask-image: radial-gradient(circle at 50% 50%, transparent 34%, #000 78%);
  transition: opacity .9s cubic-bezier(.3,.05,.2,1);
}""",
    css, count=1, flags=re.S,
)

io.open(PATH, "w", encoding="utf-8").write(css)
print("корка переписана на грани и круги")
