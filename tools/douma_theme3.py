# -*- coding: utf-8 -*-
"""Доума: боковая печать обложки, золотые номера, радужный блок за словом."""
import io
import sys

sys.stdout.reconfigure(encoding="utf-8")

ROOT = r"C:\Dev\git\yamigiri-site"

# 1) build.py: боковая печать обложки -> Вечный Рай
bp = ROOT + r"\build.py"
s = io.open(bp, encoding="utf-8").read()
s = s.replace('<span class="v">鬼ノ契約</span>', '<span class="v">永遠の楽園</span>')
s = s.replace('<span class="t">клятва демона</span>', '<span class="t">вечный рай</span>')
s = s.replace('href="#faction"', 'href="#faction"')
io.open(bp, "w", encoding="utf-8").write(s)
print("build.py: печать обложки -> 永遠の楽園")

# 2) theme.css: золотые номера секций, радужный блок за вторым словом
cp = ROOT + r"\content\theme.css"
css = io.open(cp, encoding="utf-8").read()
extra = """
/* 10. номера секций и строк — пастельное золото */
.shead__num,
.moonrow .num,
.ladder__kanji,
.acc__num{
  color: var(--d-gold) !important;
  opacity: .9;
}

/* 11. плашка за вторым словом заголовка — радужный веер */
.hero__title .w.red{
  background: var(--irid-soft);
  -webkit-background-clip: padding-box;
  background-clip: padding-box;
  box-shadow: 0 0 60px -20px rgba(201,182,255,.55);
}

/* 12. печати разделов в шапке — лёд с золотом */
.nav__seals .seal i{
  color: var(--d-ice);
  opacity: .85;
}
.seal--on i{ color: var(--d-gold); opacity: 1; }

/* 13. вертикальная печать обложки — иней */
.hero__kanji .v{
  background-image: linear-gradient(180deg, #ffffff, var(--d-frost) 45%, var(--d-ice));
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
  -webkit-text-fill-color: transparent;
}
"""
if "11. плашка за вторым словом" not in css:
    css += extra
io.open(cp, "w", encoding="utf-8").write(css)
print("theme.css: золото и веер")
