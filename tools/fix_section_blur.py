# -*- coding: utf-8 -*-
"""Вход секций без filter: blur — иначе Chrome «съезжает» с фиксированной шапкой."""
import io
import sys

sys.stdout.reconfigure(encoding="utf-8")

PATH = r"C:\Dev\git\yamigiri-site\content\theme.css"
css = io.open(PATH, encoding="utf-8").read()

old = """@keyframes sectionIn{
  from{ opacity: 0; transform: translateY(22px); filter: blur(7px); }
  to{ opacity: 1; transform: none; filter: none; }
}"""
new = """@keyframes sectionIn{
  from{ opacity: 0; transform: translateY(24px); }
  to{ opacity: 1; transform: none; }
}"""

if old not in css:
    raise SystemExit("кейфрейм не найден")

css = css.replace(old, new, 1)
css = css.replace("main .s, main .hb-section{ will-change: opacity, transform; }",
                  "main .s, main .hb-section{ will-change: opacity; }", 1)

io.open(PATH, "w", encoding="utf-8").write(css)
print("вход секций без блюра")
