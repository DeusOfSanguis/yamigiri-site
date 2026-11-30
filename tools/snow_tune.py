# -*- coding: utf-8 -*-
"""Снег заметнее: крупнее, светлее, плотнее."""
import io
import sys

sys.stdout.reconfigure(encoding="utf-8")

PATH = r"C:\Dev\git\yamigiri-site\content\app.js"
s = io.open(PATH, encoding="utf-8").read()

pairs = [
    ('"z-index:1;opacity:.55;mix-blend-mode:screen"', '"z-index:1;opacity:.75;mix-blend-mode:screen"'),
    ('var count = Math.min(140, Math.round((w * h) / 22000));',
     'var count = Math.min(220, Math.round((w * h) / 15000));'),
    ('r: 0.5 + Math.random() * 1.9,', 'r: 0.8 + Math.random() * 2.4,'),
    ('a: 0.15 + Math.random() * 0.45,', 'a: 0.28 + Math.random() * 0.5,'),
]

for old, new in pairs:
    if old not in s:
        print("не найдено:", old[:50])
    s = s.replace(old, new)

io.open(PATH, "w", encoding="utf-8").write(s)
print("снег усилен")
