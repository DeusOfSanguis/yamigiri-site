# -*- coding: utf-8 -*-
"""Усиливает тему Доумы: лёд, золото веера, радужный блик, лотос."""
import io
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")

PATH = r"C:\Dev\git\yamigiri-site\content\theme.css"
css = io.open(PATH, encoding="utf-8").read()

# убираем прошлый блок (если есть), чтобы не дублировать правила
css = re.split(r"\n/\* ============ стиль Доумы", css)[0].rstrip() + "\n"

EXTRA = """
/* ======================= стиль Доумы =======================
   Лёд, золото веера, радужный блик, лотос. Палитра: ночь, иней,
   пастельное золото; акцент — радужный градиент веера.
   ========================================================== */
:root{
  --d-ice: #bfe8ff;
  --d-frost: #eaf7ff;
  --d-gold: #e6cf9b;
  --d-gold-soft: rgba(230, 207, 155, .55);
  --d-void: #050a14;
  --irid: linear-gradient(90deg, #a9e7ff 0%, #c9b6ff 30%, #ffd9a8 55%, #bfe8ff 80%, #a9e7ff 100%);
  --irid-soft: linear-gradient(135deg, rgba(169,231,255,.55), rgba(201,182,255,.45) 40%, rgba(255,217,168,.5) 70%, rgba(191,232,255,.55));
}

/* 1. морозный фон: ледяное свечение сверху, радужная аура, тёмные края */
body::after{
  content: "";
  position: fixed;
  inset: 0;
  pointer-events: none;
  z-index: 0;
  background:
    radial-gradient(1100px 560px at 50% -8%, rgba(191,232,255,.14), transparent 62%),
    radial-gradient(760px 460px at 88% 14%, rgba(201,182,255,.09), transparent 66%),
    radial-gradient(640px 420px at 8% 82%, rgba(255,217,168,.07), transparent 68%),
    radial-gradient(900px 700px at 50% 120%, rgba(191,232,255,.06), transparent 70%);
}

/* 2. заголовки: второй цвет — радужный веер */
.hero__title .red,
.hero__title .w.red .ch{
  background-image: var(--irid);
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
  -webkit-text-fill-color: transparent;
}

/* 3. канзи: иней с лёгким золотым краем */
.shead__kanji,
.hero__kanji .v,
.hero__crest span{
  background-image: linear-gradient(160deg, #ffffff 0%, var(--d-frost) 40%, var(--d-ice) 72%, #d9c9a6 100%);
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
  -webkit-text-fill-color: transparent;
  filter: drop-shadow(0 0 24px rgba(191,232,255,.18));
}

/* 4. линии и разделители — радужный блик веера */
.shead__line,
.hero__eyebrow::before,
.hero__eyebrow::after,
hr,
.marquee__dot{
  background-image: var(--irid) !important;
  border: 0;
  opacity: .8;
}
hr{ height: 1px; }

/* 5. золото веера: активная печать, кнопки, стрелки, значки лун */
.seal--on{
  color: #fff6e2 !important;
  border-color: var(--d-gold-soft) !important;
  box-shadow: 0 0 0 1px rgba(230,207,155,.12), 0 0 22px rgba(230,207,155,.10) inset;
}
.seal:hover{ border-color: rgba(230,207,155,.35) !important; }

.btn--blood{
  background: linear-gradient(135deg, rgba(191,232,255,.18), rgba(230,207,155,.22)) !important;
  border-color: var(--d-gold-soft) !important;
  color: #f6fcff !important;
}

.mooncol h3,
.moon-card__name,
.rank__t{ letter-spacing: .02em; }

.mooncol,
.acc__item,
.member,
.card{
  border-color: rgba(191,232,255,.16) !important;
}
.mooncol:hover,
.acc__item[open]{
  border-color: rgba(230,207,155,.45) !important;
  box-shadow: inset 0 0 0 1px rgba(191,232,255,.06), 0 0 34px -18px rgba(230,207,155,.5);
}

/* 6. аккордеон: ледяная кромка и золотой плюс */
.acc__plus{
  color: var(--d-gold) !important;
  border-color: rgba(230,207,155,.35) !important;
}
.acc__num{ color: var(--d-ice) !important; }

/* 7. карточки-ссылки: радужная подсветка при наведении */
.chips .btn:hover,
.tile:hover{
  border-color: rgba(230,207,155,.5) !important;
  box-shadow: 0 0 30px -14px rgba(201,182,255,.65);
}

/* 8. лотос в углу обложки: тонкий радужный ореол */
.hero:not(.hero--inner) .hero__media::after{
  content: "";
  position: absolute;
  inset: -10% -10% auto -10%;
  height: 60%;
  background: radial-gradient(closest-side, rgba(201,182,255,.10), transparent 70%);
  pointer-events: none;
}

/* 9. прелоадер: ледяной кандзи и золотая полоса */
.preloader__kanji{
  background-image: linear-gradient(160deg, #ffffff, var(--d-frost) 45%, var(--d-ice));
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
  -webkit-text-fill-color: transparent;
}
.preloader__fill{
  background: var(--irid) !important;
}
"""

io.open(PATH, "w", encoding="utf-8").write(css + EXTRA)
print("тема Доумы переписана, файл:", len(css + EXTRA) // 1024, "KB")
