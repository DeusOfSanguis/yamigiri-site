# -*- coding: utf-8 -*-
"""Раскладка карточек лун сеткой + золотой акцент в заголовках карточек."""
import io
import sys

sys.stdout.reconfigure(encoding="utf-8")

PATH = r"C:\Dev\git\yamigiri-site\content\theme.css"
css = io.open(PATH, encoding="utf-8").read()

EXTRA = """
/* 14. карточки лун — сетка (в движке .moons без сетки, она была у .mooncols) */
.moons{
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: 16px;
}
@media (max-width: 640px){
  .moons{ grid-template-columns: 1fr; }
}

/* 15. имя луны — иней, подпись — золото */
.mooncol h3{
  margin: 0 0 10px;
  font-size: 22px;
  background-image: linear-gradient(160deg, #ffffff, var(--d-frost) 55%, var(--d-ice));
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
  -webkit-text-fill-color: transparent;
}
.mooncol__foot{
  margin: 0;
  font-size: 12.5px;
  letter-spacing: .1em;
  text-transform: uppercase;
  color: var(--d-gold);
  opacity: .8;
}
"""

if "14. карточки лун" not in css:
    css += EXTRA
    io.open(PATH, "w", encoding="utf-8").write(css)
    print("раскладка карточек лун добавлена")
else:
    print("уже есть")
