# -*- coding: utf-8 -*-
"""Мягкая ледяная корка вместо шумной: крупные кристаллы, светлее к краям."""
import io
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")

PATH = r"C:\Dev\git\yamigiri-site\content\theme.css"
css = io.open(PATH, encoding="utf-8").read()

NOISE = ("url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='300' height='300'%3E"
         "%3Cfilter id='f'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.55' numOctaves='2' seed='11'/%3E"
         "%3CfeColorMatrix type='saturate' values='0'/%3E"
         "%3CfeComponentTransfer%3E%3CfeFuncA type='linear' slope='0.75' intercept='-0.22'/%3E"
         "%3C/feComponentTransfer%3E%3C/filter%3E"
         "%3Crect width='100%25' height='100%25' filter='url(%23f)' opacity='.85'/%3E%3C/svg%3E\")")

# заменяем текстуру корки
css = re.sub(
    r'  background-image:\n    url\("data:image/svg\+xml,[^"]*"\),\n    repeating-conic-gradient\(from 12deg at 50% 50%,\n      rgba\(255,255,255,\.10\) 0deg 1\.2deg,\n      rgba\(191,232,255,0\) 1\.2deg 9deg\);\n  background-size: 420px 420px, 100% 100%;\n  mix-blend-mode: screen;',
    "  background-image:\n    " + NOISE + ",\n"
    "    repeating-conic-gradient(from 12deg at 50% 50%,\n"
    "      rgba(255,255,255,.055) 0deg 1deg,\n"
    "      rgba(191,232,255,0) 1deg 14deg);\n"
    "  background-size: 300px 300px, 100% 100%;\n"
    "  background-blend-mode: screen;",
    css,
)

# корка чуть тише
css = css.replace("html.leaving .frost::before{ opacity: .9; transform: scale(1); }",
                  "html.leaving .frost::before{ opacity: .62; transform: scale(1); }")
css = css.replace("html.from-nav .frost::before{ opacity: .9; transform: scale(1); transition: none; }",
                  "html.from-nav .frost::before{ opacity: .62; transform: scale(1); transition: none; }")
css = css.replace("html.leaving .frost::after{ opacity: .55; }",
                  "html.leaving .frost::after{ opacity: .35; }")
css = css.replace("html.from-nav .frost::after{ opacity: .55; transition: none; }",
                  "html.from-nav .frost::after{ opacity: .35; transition: none; }")

io.open(PATH, "w", encoding="utf-8").write(css)
print("корка смягчена:", "baseFrequency='0.55'" in css)
