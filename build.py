#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Сборка сайта Ямигири — свой каркас, без «Пакта крови».

Структура страницы:
  <aside class="rail">  — вертикальные главы слева (на мобиле — полоса сверху)
  <main>                — обложка (только главная) + свиток раздела
  <footer>              — подпись

Контент: content/pages.json (метаданные) + content/<slug>.html (свиток).
Тема и скрипты: content/theme.css, content/app.js -> assets/.
"""
import html
import json
import os
import shutil

ROOT = os.path.dirname(os.path.abspath(__file__))
CONTENT = os.path.join(ROOT, "content")
SITE = ROOT
IMG = os.path.join(SITE, "assets", "img")

FONTS = (
    "https://fonts.googleapis.com/css2?"
    "family=Cormorant+Garamond:ital,wght@0,300;0,400;0,500;0,600;1,400"
    "&family=Manrope:wght@300;400;500;600;700&display=swap"
)

FAVICON = (
    "data:image/svg+xml,"
    "%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'%3E"
    "%3Crect width='100' height='100' fill='%23050a14'/%3E"
    "%3Ctext x='50' y='72' font-size='62' text-anchor='middle' fill='%23bfe8ff'%3E"
    "%E9%97%87%3C/text%3E%3C/svg%3E"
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
    """Версия для ссылок на CSS/JS: браузер не должен держать старьё."""
    parts = []
    for name in ("theme.css", "app.js"):
        path = os.path.join(CONTENT, name)
        try:
            parts.append(str(int(os.path.getmtime(path))))
        except OSError:
            parts.append("0")
    return "".join(parts[-2:])[-10:]


VER = asset_version()


def fragment(slug):
    path = os.path.join(CONTENT, slug + ".html")
    if not os.path.exists(path):
        return ""
    with open(path, encoding="utf-8") as f:
        return f.read().strip()


def esc(value):
    return html.escape(str(value or ""))


def asset(name, prefix=""):
    """Картинка из assets/img или внешний URL."""
    if not name:
        return ""
    if name.startswith("http"):
        return name
    if os.path.exists(os.path.join(IMG, name)):
        return f"{prefix}assets/img/{name}"
    return f"{prefix}assets/img/{name}"


def page_href(page):
    return "./" if page["slug"] == "index" else "../"


def nav(page_list, current, prefix=""):
    items = []
    i = 0
    for p in page_list:
        i += 1
        on = p["slug"] == current["slug"]
        href = "./" if p["slug"] == "index" else f"{prefix}{p['slug']}/"
        items.append(
            f'<a class="rail__link{" on" if on else ""}" href="{href}"'
            + (' aria-current="page"' if on else "")
            + f'><b>{i:02d}</b><span>{esc(p.get("nav") or p["title"])}</span>'
            + f'<i aria-hidden="true">{esc(p.get("sigil"))}</i></a>'
        )
    return "\n      ".join(items)


def topbar(data, current, prefix=""):
    site = data["site"]
    home = prefix or "./"
    items = []
    for i, p in enumerate(data["pages"], start=1):
        on = p["slug"] == current["slug"]
        href = home if p["slug"] == "index" else f"{prefix}{p['slug']}/"
        label = p.get("nav") or ("Главная" if p["slug"] == "index" else p["title"])
        items.append(
            f'<a class="top__link{" on" if on else ""}" href="{href}"'
            + (' aria-current="page"' if on else "")
            + f'><b>{i:02d}</b><span>{esc(label)}</span></a>'
        )
    links = "\n      ".join(items)
    return f"""<header class="top">
  <a class="top__mark" href="{home}">
    <span class="top__kanji">闇</span>
    <span class="top__name">{esc(site.get("home_label") or "Ямигири")}</span>
  </a>

  <nav class="top__nav" aria-label="Главы">
      {links}
  </nav>

  <button class="top__burger" type="button" aria-label="Открыть главы" aria-expanded="false">
    <span></span><span></span><span></span>
  </button>
</header>

<div class="menu" role="dialog" aria-label="Главы">
  <p class="menu__cap">Главы</p>
  <nav class="menu__list">
      {links}
  </nav>
  <p class="menu__foot">Культ Вечного Рая · отряд Ямигири</p>
</div>
"""


def hero_index(data, prefix=""):
    site = data["site"]
    page = data["pages"][0]
    words = ((page.get("hero_title_1") or "ЯМИ") + " " + (page.get("hero_title_2") or "ГИРИ")).split()
    title = " ".join(
        f'<span class="w">{esc(w)}</span>' for w in words
    ) or '<span class="w">ЯМИГИРИ</span>'
    cards = []
    for i, p in enumerate(data["pages"][1:], start=1):
        cards.append(
            f'<a class="idx" href="{p["slug"]}/">'
            f'<b>{i:02d}</b><span>{esc(p.get("nav") or p["title"])}</span>'
            f'<i aria-hidden="true">{esc(p.get("sigil"))}</i></a>'
        )
    return f"""<section class="hero">
  <div class="hero__bg" style="background-image:url('{asset(page.get("cover_image") or "img-01.png", prefix)}')"></div>
  <div class="hero__veil"></div>
  <div class="hero__in">
    <p class="hero__eyebrow">Культ Вечного Рая</p>
    <h1 class="hero__title">{title}</h1>
    <p class="hero__lead">{esc(page.get("hero_quote") or "")}</p>
    <p class="hero__by">{esc(page.get("hero_quote_author") or "")}</p>
    <div class="idx-grid">
      {"".join(cards)}
    </div>
  </div>
</section>
"""


def page_head(page, prefix=""):
    return f"""<header class="page">
  <span class="page__kanji" aria-hidden="true">{esc(page.get("sigil"))}</span>
  <p class="page__uptitle">{esc(page.get("cover_uptitle") or "")}</p>
  <h1 class="page__title">{esc(page.get("cover_title") or page["title"])}</h1>
  <span class="page__rule"></span>
</header>
"""


def document(data, page, body, css_link, js_link, body_class=""):
    site = data["site"]
    title = site["name"] if page["slug"] == "index" else f'{page["title"]} — {site["name"]}'
    base = (site.get("pages_url") or "").rstrip("/")
    return f"""<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(site.get("description"))}">
<meta name="theme-color" content="#050a14">
<link rel="icon" href="{FAVICON}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{FONTS}">
<link rel="stylesheet" href="{css_link}">
<script>try{{if(sessionStorage.getItem("yg-nav"))document.documentElement.classList.add("from-nav");}}catch(e){{}}</script>
</head>
<body class="p-{esc(page["slug"])} {body_class}">
<canvas id="snow" aria-hidden="true"></canvas>
<div class="frost" aria-hidden="true"></div>

{topbar(data, page, "" if page["slug"] == "index" else "../")}
<main class="sheet">
{body}
<footer class="foot">
  <span>Культ Вечного Рая · отряд Ямигири</span>
  <span>蓮 · 氷 · 月</span>
</footer>
</main>
<script src="{js_link}" defer></script>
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

    for page in data["pages"]:
        is_index = page["slug"] == "index"
        up = "" if is_index else "../"
        body = fragment(page["slug"])
        content = (hero_index(data, up) if is_index else page_head(page, up)) + body
        out = document(data, page, content,
                       f"{up}assets/style.css?v={VER}",
                       f"{up}assets/app.js?v={VER}")
        out_dir = SITE if is_index else os.path.join(SITE, page["slug"])
        os.makedirs(out_dir, exist_ok=True)
        with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as f:
            f.write(out)

    # 404
    page404 = {"slug": "404", "title": "Страница не найдена"}
    body404 = """<section class="s">
  <div class="shead"><span class="shead__num">404</span>
    <h2 class="shead__title"><span class="mask"><span class="t">Свиток не найден</span></span></h2>
    <span class="shead__line"></span></div>
  <p class="lead">Такой страницы нет. Вернитесь к главам слева.</p>
  <p><a class="btn" href="/">На главную</a></p>
</section>"""
    out404 = document(data, page404, body404, "/assets/style.css", "/assets/app.js", "p-404")
    with open(os.path.join(SITE, "404.html"), "w", encoding="utf-8") as f:
        f.write(out404)

    print("Собрано страниц:", len(data["pages"]))
    for p in data["pages"]:
        print(f"  /{'' if p['slug'] == 'index' else p['slug'] + '/'}  ({p['title']})")
    if domain:
        print("Домен:", domain)


if __name__ == "__main__":
    build()
