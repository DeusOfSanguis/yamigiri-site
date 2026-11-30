# -*- coding: utf-8 -*-
"""Рельс глав в духе Доумы: ледяная черта, золотой канзи, шёлковый блик."""
import io
import sys

sys.stdout.reconfigure(encoding="utf-8")

PATH = r"C:\Dev\git\yamigiri-site\content\theme.css"
css = io.open(PATH, encoding="utf-8").read()

EXTRA = r"""
/* ======================= рельс глав: Доума =======================
   Вместо рамки-кнопки — ледяная черта слева, золотой канзи,
   шёлковый блик при наведении и медленное дыхание у активной главы.
   ================================================================= */
.rail{ position: fixed; }
.rail::after{
  content: "闇";
  position: absolute;
  left: 50%;
  bottom: 96px;
  transform: translateX(-50%);
  font-family: var(--serif);
  font-size: 190px;
  line-height: 1;
  color: rgba(191,232,255,.028);
  pointer-events: none;
  z-index: 0;
}
.rail > *{ position: relative; z-index: 1; }

.rail__nav{
  position: relative;
  padding-left: 2px;
}
.rail__nav::before{
  content: "";
  position: absolute;
  left: 0; top: 6px; bottom: 6px;
  width: 1px;
  background: linear-gradient(180deg, transparent, rgba(191,232,255,.16) 18%, rgba(191,232,255,.16) 82%, transparent);
}

.rail__link{
  position: relative;
  padding: 9px 10px 9px 16px;
  border-radius: 0;
  background: none;
  overflow: hidden;
  opacity: 0;
  transform: translateX(-8px);
  animation: railIn .55s var(--ease) forwards;
}
@keyframes railIn{
  to{ opacity: 1; transform: none; }
}
.rail__link:nth-child(1){ animation-delay: .04s; }
.rail__link:nth-child(2){ animation-delay: .08s; }
.rail__link:nth-child(3){ animation-delay: .12s; }
.rail__link:nth-child(4){ animation-delay: .16s; }
.rail__link:nth-child(5){ animation-delay: .20s; }
.rail__link:nth-child(6){ animation-delay: .24s; }
.rail__link:nth-child(7){ animation-delay: .28s; }
.rail__link:nth-child(8){ animation-delay: .32s; }
.rail__link:nth-child(9){ animation-delay: .36s; }
.rail__link:nth-child(10){ animation-delay: .40s; }
.rail__link:nth-child(11){ animation-delay: .44s; }

/* ледяная черта: у активной — во всю высоту, у наведения — половина */
.rail__link::before{
  content: "";
  position: absolute;
  left: 0; top: 50%;
  width: 2px;
  height: 72%;
  transform: translateY(-50%) scaleY(0);
  transform-origin: center;
  background-image: var(--irid);
  opacity: 0;
  transition: transform .45s var(--ease), opacity .45s var(--ease);
}
.rail__link:hover::before{ transform: translateY(-50%) scaleY(.6); opacity: .7; }
.rail__link.on::before{
  transform: translateY(-50%) scaleY(1);
  opacity: 1;
  animation: barBreath 7s ease-in-out infinite;
}
@keyframes barBreath{
  50%{ opacity: .45; }
}

/* шёлковый блик при наведении */
.rail__link::after{
  content: "";
  position: absolute;
  inset: 0;
  pointer-events: none;
  background: linear-gradient(105deg, transparent 32%, rgba(216,242,255,.13) 50%, transparent 68%);
  transform: translateX(-130%);
  transition: transform .75s var(--ease);
}
.rail__link:hover::after{ transform: translateX(130%); }

/* активная глава: без рамки, но с белым текстом и золотым канзи */
.rail__link.on{
  background: none;
  box-shadow: none;
  color: #ffffff;
}
.rail__link.on b{ color: #fff; }

.rail__link.on i{
  color: var(--gold);
  opacity: 1;
  animation: kanjiBreath 7s ease-in-out infinite;
}
@keyframes kanjiBreath{
  0%, 100%{ opacity: .95; transform: scale(1); }
  50%{ opacity: .55; transform: scale(1.07); }
}

.rail__link i{
  transition: opacity .3s var(--ease), color .3s var(--ease), transform .45s var(--ease);
}
.rail__link:hover i{
  opacity: .9;
  color: var(--ice);
  transform: rotate(-6deg) scale(1.08);
}

/* шапка рельса: тонкая ледяная линия с ромбом */
.rail__mark{
  position: relative;
}
.rail__mark::after{
  content: "";
  position: absolute;
  left: 0; right: 0; bottom: -1px;
  height: 1px;
  background-image: var(--irid);
  opacity: .45;
}

/* меню на мобиле повторяет ту же логику, но крупнее */
.menu__list .rail__link{ animation: none; opacity: 1; transform: none; }
.menu__list .rail__link::before{ height: 60%; }
.menu__list .rail__link::after{ display: none; }

@media (prefers-reduced-motion: reduce){
  .rail__link{ opacity: 1; transform: none; animation: none; }
  .rail__link.on::before,
  .rail__link.on i{ animation: none; }
  .rail__link::after{ display: none; }
}
"""

marker = "рельс глав: Доума"
if marker in css:
    # перезаписываем прошлый блок, чтобы не плодить правила
    head = css.split("/* ======================= рельс глав: Доума")[0].rstrip()
    css = head + "\n" + EXTRA
else:
    css = css.rstrip() + "\n" + EXTRA

io.open(PATH, "w", encoding="utf-8").write(css)
print("theme.css: рельс Доумы")
