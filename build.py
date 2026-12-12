#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Сборка сайта Ямигири — мир «Лед Доумы».

Вся старая обёртка страниц удалена: сайт — это одна интерактивная
панорама-мир на canvas, где по заледённой равнине можно «ходить»
(перетаскивание / WASD / колесо), а главы представлены парящими
томами-кристаллами. Клик по тому открывает главу в читателе-книге
с переходом ледяной коркой.

Контент: content/pages.json (метаданные) + content/<slug>.html (текст
главы в чистой семантической разметке). build.py инкапсулирует текст
глав в конфиг мира и генерирует:
  index.html            — мир
  <slug>/index.html     — редирект на /?b=<slug>
  404.html              — минимальная страница
"""
import html
import json
import os
import re

ROOT = os.path.dirname(os.path.abspath(__file__))
CONTENT = os.path.join(ROOT, "content")
SITE = ROOT
IMG = os.path.join(SITE, "assets", "img")

FONTS = (
    "https://fonts.googleapis.com/css2?family=Playfair+Display:ital,wght@0,500;0,600;0,700;0,800;1,500"
    "&family=Manrope:wght@300;400;500;600;700&display=swap"
)

FAVICON = (
    "data:image/svg+xml,"
    "%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'%3E"
    "%3Crect width='100' height='100' rx='12' fill='%2304080f'/%3E"
    "%3Ccircle cx='50' cy='44' r='26' fill='%236fb8ec'/%3E"
    "%3Ccircle cx='58' cy='40' r='26' fill='%2304080f'/%3E"
    "%3C/svg%3E"
)


def load():
    with open(os.path.join(CONTENT, "pages.json"), encoding="utf-8") as f:
        data = json.load(f)
    with open(os.path.join(CONTENT, "theme.css"), encoding="utf-8") as f:
        css = f.read()
    with open(os.path.join(CONTENT, "app.js"), encoding="utf-8") as f:
        js = f.read()
    return data, css, js


def asset_version():
    parts = []
    for name in ("theme.css", "app.js"):
        path = os.path.join(CONTENT, name)
        try:
            parts.append(str(int(os.path.getmtime(path))))
        except OSError:
            parts.append("0")
    return "".join(parts[-2:])[-10:]


VER = asset_version()


def resolve_pages(body, prefix):
    """{{page:slug}} -> относительная ссылка на главу."""
    def repl(m):
        slug = m.group(1)
        href = "./" if slug == "index" else f"{slug}/"
        return prefix + href
    return re.sub(r"\{\{page:([\w-]+)\}\}", repl, body)


def fragment(slug):
    path = os.path.join(CONTENT, slug + ".html")
    if not os.path.exists(path):
        return ""
    with open(path, encoding="utf-8") as f:
        return resolve_pages(f.read().strip(), "").strip()


def esc(value):
    return html.escape(str(value or ""))


def build_config(data):
    """Конфиг мира: все главы с текстом, вложенный в страницу."""
    chapters = []
    for i, p in enumerate(data["pages"], start=1):
        chapters.append({
            "n": f"{i:02d}",
            "slug": p["slug"],
            "kanji": p.get("sigil") or "",
            "title": p.get("nav") or ("Главная" if p["slug"] == "index" else p["title"]),
            "full": p["title"],
            "uptitle": p.get("cover_uptitle") or "",
            "html": fragment(p["slug"]),
        })
    site = data["site"]
    return {
        "name": site.get("name"),
        "homeLabel": site.get("home_label") or "Ямигири",
        "cult": "Культ Вечного Рая",
        "quote": data["pages"][0].get("hero_quote") or "",
        "quoteBy": data["pages"][0].get("hero_quote_author") or "",
        "chapters": chapters,
    }


def document_world(cfg, css_link, js_link):
    cfg_json = json.dumps(cfg, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{esc(cfg["name"])}</title>
<meta name="description" content="Ямигири — отряд Культа Вечного Рая">
<meta name="theme-color" content="#04080f">
<link rel="icon" href="{FAVICON}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{FONTS}">
<link rel="stylesheet" href="{css_link}">
</head>
<body class="world-body">
<canvas id="world" aria-label="Заледённый мир Ямигири. Перетащите, чтобы двигаться."></canvas>

<div class="crust" aria-hidden="true"></div>

<header class="hud">
  <a class="hud__mark" href="/">
    <span class="hud__name">{esc(cfg["homeLabel"])}</span>
    <span class="hud__cult">{esc(cfg["cult"])}</span>
  </a>
  <button class="hud__btn" type="button" id="btn-chapters">
    <span class="hud__btn-ico" aria-hidden="true">☰</span>Главы
  </button>
</header>

<div class="panel chapters" id="chapters" role="dialog" aria-label="Главы" hidden>
  <p class="panel__cap">Тома</p>
  <nav class="panel__list">
    {"".join(
        f'<button type="button" class="chap" data-slug="{esc(c["slug"])}">'
        f'<i class="chap__kanji" aria-hidden="true">{esc(c["kanji"])}</i>'
        f'<b>{esc(c["n"])}</b><span>{esc(c["title"])}</span></button>'
        for c in cfg["chapters"]
    )}
  </nav>
  <p class="panel__foot">{esc(cfg["cult"])} · отряд Ямигири</p>
</div>

<p class="hint" id="hint">Перетащите — обойти храм · колесо — зум · клик по тому — глава</p>

<div class="intro" id="intro">
  <div class="intro__in">
    <p class="intro__eyebrow">{esc(cfg["cult"])}</p>
    <h1 class="intro__title">{esc(cfg["homeLabel"])}</h1>
    <p class="intro__quote">{esc(cfg["quote"])}</p>
    <button class="intro__enter" type="button" id="btn-enter">Войти в мир</button>
  </div>
</div>

<div class="reader" id="reader" hidden>
  <div class="reader__veil" data-close></div>
  <div class="reader__book">
    <header class="reader__head">
      <span class="reader__kanji" aria-hidden="true"></span>
      <div class="reader__heading">
        <p class="reader__uptitle"></p>
        <h2 class="reader__title"></h2>
      </div>
      <button class="reader__close" type="button" data-close aria-label="Закрыть">✕</button>
    </header>
    <div class="reader__body" id="reader-body"></div>
    <nav class="reader__nav">
      <button type="button" id="reader-prev">← Предыдущая</button>
      <span class="reader__count" id="reader-count"></span>
      <button type="button" id="reader-next">Следующая →</button>
    </nav>
  </div>
</div>

<script>window.YG = {cfg_json};</script>
<script src="{js_link}" defer></script>
</body>
</html>
"""


def redirect_page(slug):
    return f"""<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta http-equiv="refresh" content="0; url=/?b={slug}">
<link rel="canonical" href="/?b={slug}">
<title>Ямигири — мир</title>
</head>
<body>
<p>Переход в мир Ямигири… <a href="/?b={slug}">открыть</a>.</p>
</body>
</html>
"""


def page404():
    return """<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Страница не найдена — Ямигири</title>
<link rel="stylesheet" href="/assets/style.css">
</head>
<body class="world-body">
<div class="notfound">
  <p class="notfound__kanji" aria-hidden="true">404</p>
  <h1>Свиток не найден</h1>
  <p>Такой страницы нет в заледённом мире. Вернитесь к главным томам.</p>
  <p><a class="notfound__btn" href="/">На главную</a></p>
</div>
</body>
</html>
"""


def build():
    data, css, js = load()
    os.makedirs(os.path.join(SITE, "assets"), exist_ok=True)
    with open(os.path.join(SITE, "assets", "style.css"), "w", encoding="utf-8") as f:
        f.write(css)
    with open(os.path.join(SITE, "assets", "app.js"), "w", encoding="utf-8") as f:
        f.write(js)
    open(os.path.join(SITE, ".nojekyll"), "w").close()

    domain = (data["site"].get("domain") or "").strip().lower()
    if domain:
        with open(os.path.join(SITE, "CNAME"), "w", encoding="utf-8") as f:
            f.write(domain + "\n")

    cfg = build_config(data)
    world = document_world(cfg, f"/assets/style.css?v={VER}", f"/assets/app.js?v={VER}")
    with open(os.path.join(SITE, "index.html"), "w", encoding="utf-8") as f:
        f.write(world)

    for page in data["pages"]:
        if page["slug"] == "index":
            continue
        out_dir = os.path.join(SITE, page["slug"])
        os.makedirs(out_dir, exist_ok=True)
        with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as f:
            f.write(redirect_page(page["slug"]))

    with open(os.path.join(SITE, "404.html"), "w", encoding="utf-8") as f:
        f.write(page404())

    print("Мир собран. Глав-томов:", len(cfg["chapters"]))
    for c in cfg["chapters"]:
        print(f"  {c['n']} · {c['kanji']} {c['title']}  ({c['slug']})")
    if domain:
        print("Домен:", domain)


if __name__ == "__main__":
    build()
