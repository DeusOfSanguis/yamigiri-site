# -*- coding: utf-8 -*-
"""Безопасный вход секций: анимация по классу, без «спрятать по умолчанию»."""
import io
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")

PATH = r"C:\Dev\git\yamigiri-site\content\theme.css"
css = io.open(PATH, encoding="utf-8").read()

old_block = re.compile(
    r"/\* вход секций: из расфокуса в резкость \*/.*?main \.s\.sg-in,\s*main \.hb-section\.sg-in\{\s*opacity: 1;\s*transform: none;\s*filter: none;\s*\}",
    re.S,
)

new_block = """/* вход секций: из расфокуса в резкость (контент виден всегда, анимация — бонус) */
@keyframes sectionIn{
  from{ opacity: 0; transform: translateY(22px); filter: blur(7px); }
  to{ opacity: 1; transform: none; filter: none; }
}
main .s.sg-in,
main .hb-section.sg-in{
  animation: sectionIn .9s cubic-bezier(.22,.61,.36,1) both;
}"""

if old_block.search(css):
    css = old_block.sub(new_block, css, count=1)
    print("блок входа секций заменён")
else:
    print("старый блок не найден — правлю по частям")

# убираем прятанье по умолчанию, если осталось
css = re.sub(r"main \.s:not\(\.sg-in\),\s*main \.hb-section:not\(\.sg-in\)\{[^}]*\}", "", css)

# снимаем прежние transition-правила для .s (конфликтуют с анимацией)
css = re.sub(
    r"main \.s,\s*main \.hb-section\{\s*transition:[^}]*\}",
    "main .s, main .hb-section{ will-change: opacity, transform; }",
    css,
    count=1,
)

io.open(PATH, "w", encoding="utf-8").write(css)
print("готово")
