#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Сборка сайта Ямигири — каркас «Текст».

Структура страницы — только текст:
  <header class="top">   верхняя полоса: название + текстовое меню глав
  <main class="sheet">    заголовок (обложка главной /头 внутренней страницы),
                          свиток текста, подпись

Контент: content/pages.json (метаданные) + content/<slug>.html (фрагменты
чистой семантической разметки: section, h2/h3, p, ul/ol, blockquote, hr).
Тема и скрипты: content/theme.css, content/app.js -> assets/.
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
    "%3Crect width='100' height='100' rx='12' fill='%230a0c10'/%3E"
    "%3Ccircle cx='50' cy='44' r='26' fill='%238a1020'/%3E"
    "%3Ccircle cx='50' cy='44' r='26' fill='none' stroke='%23c01e34' stroke-width='2'/%3E"
    "%3Cpath d='M50 72 a7 7 0 1 0 0.1 0z' fill='%23c01e34'/%3E"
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


def resolve_pages(body, prefix):
    """{{page:slug}} -> относительная ссылка на главу."""
    def repl(m):
        slug = m.group(1)
        href = "./" if slug == "index" else f"{slug}/"
        return prefix + href
    return re.sub(r"\{\{page:([\w-]+)\}\}", repl, body)


def fragment(slug, prefix=""):
    path = os.path.join(CONTENT, slug + ".html")
    if not os.path.exists(path):
        return ""
    with open(path, encoding="utf-8") as f:
        return resolve_pages(f.read().strip(), prefix)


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


def topbar(data, current, prefix=""):
    site = data["site"]
    home = prefix or "./"
    items = []
    i = 0
    for p in data["pages"]:
        i += 1
        on = p["slug"] == current["slug"]
        href = home if p["slug"] == "index" else f"{prefix}{p['slug']}/"
        label = p.get("nav") or ("Главная" if p["slug"] == "index" else p["title"])
        items.append(
            f'<a class="top__link{" on" if on else ""}" href="{href}"'
            + (' aria-current="page"' if on else "")
            + f'><b>{i:02d}</b><span>{esc(label)}</span></a>'
        )
    links = "\n    ".join(items)
    return f"""<header class="top">
  <a class="top__mark" href="{home}">
    <span class="top__crest" aria-hidden="true"></span>
    <span class="top__name">{esc(site.get("home_label") or "Ямигири")}</span>
    <span class="top__cult">Культ Вечного Рая</span>
  </a>
  <nav class="top__nav" aria-label="Главы">
    {links}
  </nav>
</header>"""


def hero_index(data, prefix=""):
    site = data["site"]
    page = data["pages"][0]
    words = ((page.get("hero_title_1") or "ЯМИ") + " " + (page.get("hero_title_2") or "ГИРИ")).split()
    title = " ".join(f'<span class="w">{esc(w)}</span>' for w in words) or '<span class="w">ЯМИГИРИ</span>'
    items = []
    i = 0
    for p in data["pages"][1:]:
        i += 1
        items.append(
            f'<li><a href="{p["slug"]}/"><b>{i:02d}</b>{esc(p.get("nav") or p["title"])}</a></li>'
        )
    return f"""<section class="hero">
  <p class="hero__eyebrow">Культ Вечного Рая</p>
  <h1 class="hero__title">{title}</h1>
  <p class="hero__lead">{esc(page.get("hero_quote") or "")}</p>
  <p class="hero__by">{esc(page.get("hero_quote_author") or "")}</p>
  <p class="hero__cap">Главы</p>
  <ol class="chapters">
    {"".join(items)}
  </ol>
</section>"""


def page_head(page, prefix=""):
    return f"""<header class="page">
  <p class="page__uptitle">{esc(page.get("cover_uptitle") or "")}</p>
  <h1 class="page__title">{esc(page.get("cover_title") or page["title"])}</h1>
  <span class="page__rule"></span>
</header>"""


def document(data, page, body, css_link, js_link, body_class=""):
    site = data["site"]
    title = site["name"] if page["slug"] == "index" else f'{page["title"]} — {site["name"]}'
    return f"""<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(site.get("description"))}">
<meta name="theme-color" content="#0a0c10">
<link rel="icon" href="{FAVICON}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{FONTS}">
<link rel="stylesheet" href="{css_link}">
<noscript><style>.reveal{{opacity:1!important;transform:none!important}}</style></noscript>
</head>
<body class="p-{esc(page["slug"])} {body_class}">
{topbar(data, page, "" if page["slug"] == "index" else "../")}
<main class="sheet">
{body}
<footer class="foot">
  <span>Культ Вечного Рая · отряд Ямигири</span>
  <span class="foot__kanji" aria-hidden="true">蓮 · 氷 · 月</span>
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
        prefix = "" if is_index else "../"
        body = fragment(page["slug"], prefix)
        content = (hero_index(data, prefix) if is_index else page_head(page, prefix)) + body
        out = document(data, page, content,
                       f"{prefix}assets/style.css?v={VER}",
                       f"{prefix}assets/app.js?v={VER}")
        out_dir = SITE if is_index else os.path.join(SITE, page["slug"])
        os.makedirs(out_dir, exist_ok=True)
        with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as f:
            f.write(out)

    # 404
    page404 = {"slug": "404", "title": "Страница не найдена"}
    body404 = """<section>
  <p class="h-meta"><span class="h-num">404</span></p>
  <h2>Свиток не найден</h2>
  <p class="lead">Такой страницы нет. Вернитесь к главам в меню сверху.</p>
  <p><a href="/">На главную</a></p>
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
