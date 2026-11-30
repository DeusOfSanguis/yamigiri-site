# -*- coding: utf-8 -*-
"""Убирает упоминания «Пакта» из движка Ямигири (шапка, шторка, подпись меню)."""
import io
import sys

sys.stdout.reconfigure(encoding="utf-8")

ROOT = r"C:\Dev\git\yamigiri-site"

b = io.open(ROOT + r"\build.py", encoding="utf-8").read()
b = b.replace('data-nav-title="Пакт крови"', 'data-nav-title="Культ Вечного Рая"')
b = b.replace('<span>Пакт</span>', '<span>Ямигири</span>')
b = b.replace(
    '<span class="mmenu__foot">鬼 · кровь · честь · ночь не отпускает</span>',
    '<span class="mmenu__foot">闇 · вера · лёд · ночь не отпускает</span>',
)
# шторка перехода и подвал
b = b.replace('<span class="veil__label" data-veil-label>Пакт крови</span>',
              '<span class="veil__label" data-veil-label>Культ Вечного Рая</span>')
b = b.replace('<span class="stroke">Пакт</span> <span class="fill">Крови</span>',
              '<span class="stroke">Ями</span> <span class="fill">гири</span>')
b = b.replace('yamigiri · Фракция демонов', 'yamigiri · отряд Культа Вечного Рая')
b = b.replace('Культ Вечного Рая. Сайт фракции демонов.', 'Культ Вечного Рая. Отряд Ямигири.')
b = b.replace('def render_hero(page, data, prefix="", kind="site", compact=False):\n    """Обложка со статичной картинкой; встроенные видеоплееры отключены."""',
              'def render_hero(page, data, prefix="", kind="site", compact=False):\n    """Обложка со статичной картинкой; встроенные видеоплееры отключены."""')
io.open(ROOT + r"\build.py", "w", encoding="utf-8").write(b)

js = io.open(ROOT + r"\content\app.js", encoding="utf-8").read()
js = js.replace('read("bp-nav-label", "Пакт крови")', 'read("bp-nav-label", "Культ Вечного Рая")')
js = js.replace('read("bp-nav-sigil", "血")', 'read("bp-nav-sigil", "闇")')
io.open(ROOT + r"\content\app.js", "w", encoding="utf-8").write(js)

print("движок очищен от «Пакта»")
