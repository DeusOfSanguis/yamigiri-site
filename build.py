#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Сборка сайта Ямигири — свой каркас, без «Пакта крови».

Структура страницы:
  <header class="top">   — тонкая полоса: печать Ямигири + бургер (мобильный)
  <div class="tape">     — тонкая бегущая строка цитат (если есть в pages.json)
  <aside class="rail">   — вертикальный рельс глав слева (на мобиле — полный экран)
  <main class="sheet">   — обложка (только главная) + свиток раздела
  <footer class="foot">  — подпись

Контент: content/pages.json (метаданные) + content/<slug>.html (свиток).
Тема и скрипты: content/theme.css, content/app.js -> assets/.
"""
import html
import json
import os
import re
import shutil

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
    "%3Crect width='100' height='100' rx='12' fill='%230b0808'/%3E"
    "%3Ccircle cx='50' cy='50' r='40' fill='none' stroke='%23c9a24a' stroke-width='3'/%3E"
    "%3Ctext x='50' y='74' font-size='52' text-anchor='middle' fill='%23c9a24a'"
    " font-family='serif'%3E%E9%97%87%3C/text%3E%3C/svg%3E"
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


def nav_items(page_list, current, prefix=""):
    items = []
    i = 0
    for p in page_list:
        i += 1
        on = p["slug"] == current["slug"]
        href = "./" if p["slug"] == "index" else f"{prefix}{p['slug']}/"
        label = p.get("nav") or ("Главная" if p["slug"] == "index" else p["title"])
        items.append(
            f'<a class="rail__link{" on" if on else ""}" href="{href}"'
            + (' aria-current="page"' if on else "")
            + f'><b>{i:02d}</b><span>{esc(label)}</span>'
            + f'<i class="rail__seal" aria-hidden="true">{esc(p.get("sigil"))}</i></a>'
        )
    return "\n      ".join(items)


def topbar(data, current, prefix=""):
    site = data["site"]
    home = prefix or "./"
    chap = len(data["pages"])
    return f"""<header class="top">
  <a class="top__mark" href="{home}">
    <span class="seal seal--lg" aria-hidden="true">{esc(data["pages"][0].get("sigil"))}</span>
    <span class="top__name">{esc(site.get("home_label") or "Ямигири")}</span>
    <span class="top__cult">Культ Вечного Рая</span>
  </a>

  <button class="top__burger" type="button" aria-label="Открыть главы" aria-expanded="false" aria-controls="menu">
    <span></span><span></span><span></span>
  </button>
</header>"""


def menu(data, current):
    links = nav_items(data["pages"], current, "../" if current["slug"] != "index" else "")
    return f"""<div class="menu" role="dialog" aria-modal="true" aria-label="Главы" id="menu">
  <div class="menu__in">
    <p class="menu__cap">Главы</p>
    <nav class="menu__list">
      {links}
    </nav>
    <p class="menu__foot">Культ Вечного Рая · отряд Ямигири</p>
  </div>
</div>"""


def tape(data):
    """Бегущая строка цитат: тонкая полоса под верхней штендерной."""
    quotes = (data.get("quotes") or {}).get("marquee") or []
    if not quotes:
        return ""
    cells = []
    for q in quotes:
        cells.append(
            f'<span class="tape__q"><span class="tape__dot" aria-hidden="true"></span>'
            f'<span>{esc(q.get("text"))}</span>'
            f'<em class="tape__by">— {esc(q.get("author"))}</em></span>'
        )
    row = "\n      ".join(cells)
    return f"""<div class="tape" aria-hidden="true">
  <div class="tape__track">
      {row}
      {row}
  </div>
</div>"""


def rail(data, current):
    prefix = "../" if current["slug"] != "index" else ""
    links = nav_items(data["pages"], current, prefix)
    return f"""<aside class="rail">
  <p class="rail__cap">Главы</p>
  <nav class="rail__nav" aria-label="Главы">
      {links}
  </nav>
  <p class="rail__foot">Культ Вечного Рая · отряд Ямигири</p>
</aside>"""


def hero_index(data, prefix=""):
    site = data["site"]
    page = data["pages"][0]
    words = ((page.get("hero_title_1") or "ЯМИ") + " " + (page.get("hero_title_2") or "ГИРИ")).split()
    title = " ".join(
        f'<span class="w">{esc(w)}</span>' for w in words
    ) or '<span class="w">ЯМИГИРИ</span>'
    cards = []
    i = 0
    for p in data["pages"][1:]:
        i += 1
        cards.append(
            f'<a class="idx" href="{p["slug"]}/">'
            f'<i class="seal" aria-hidden="true">{esc(p.get("sigil"))}</i>'
            f'<b>{i:02d}</b><span>{esc(p.get("nav") or p["title"])}</span></a>'
        )
    return f"""<section class="hero">
  <div class="hero__bg" style="background-image:url('{asset(page.get("cover_image") or "img-01.png", prefix)}')"></div>
  <div class="hero__veil"></div>
  <div class="hero__in">
    <p class="hero__eyebrow"><span class="hero__eyebrow-line"></span>Культ Вечного Рая<span class="hero__eyebrow-line"></span></p>
    <h1 class="hero__title">{title}</h1>
    <p class="hero__lead">{esc(page.get("hero_quote") or "")}</p>
    <p class="hero__by">{esc(page.get("hero_quote_author") or "")}</p>
    <div class="idx-grid">
      {"".join(cards)}
    </div>
  </div>
</section>"""


def page_head(page, prefix=""):
    return f"""<header class="page">
  <span class="seal seal--xl" aria-hidden="true">{esc(page.get("sigil"))}</span>
  <p class="page__uptitle">{esc(page.get("cover_uptitle") or "")}</p>
  <h1 class="page__title">{esc(page.get("cover_title") or page["title"])}</h1>
  <span class="page__rule"></span>
</header>"""


def document(data, page, body, css_link, js_link, body_class=""):
    site = data["site"]
    title = site["name"] if page["slug"] == "index" else f'{page["title"]} — {site["name"]}'
    base = (site.get("pages_url") or "").rstrip("/")
    tape_html = tape(data) if page["slug"] == "index" else ""
    return f"""<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(site.get("description"))}">
<meta name="theme-color" content="#0b0808">
<link rel="icon" href="{FAVICON}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{FONTS}">
<link rel="stylesheet" href="{css_link}">
<script>try{{if(sessionStorage.getItem("yg-nav"))document.documentElement.classList.add("from-nav");}}catch(e){{}}</script>
<noscript><style>.reveal{{opacity:1!important;transform:none!important}}.mask{{overflow:visible}}.mask.is-in .t{{transform:none}}.curtain{{display:none}}</style></noscript>
</head>
<body class="p-{esc(page["slug"])} {body_class}">
<canvas id="embers" aria-hidden="true"></canvas>

{topbar(data, page, "" if page["slug"] == "index" else "../")}
{tape_html}
{rail(data, page)}
{menu(data, page)}

<main class="sheet">
{body}
<footer class="foot">
  <span>Культ Вечного Рая · отряд Ямигири</span>
  <span class="foot__kanji" aria-hidden="true">蓮 · 氷 · 月</span>
</footer>
</main>
<div class="curtain" aria-hidden="true"><span class="curtain__seal">闇</span></div>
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
    body404 = """<section class="s">
  <div class="shead">
    <span class="shead__kanji" aria-hidden="true">404</span>
    <div class="shead__top"><span class="shead__num">404</span><span class="shead__line"></span></div>
    <h2 class="shead__title"><span class="mask"><span class="t">Свиток не найден</span></span></h2>
  </div>
  <p class="lead">Такой страницы нет. Вернитесь к главам слева.</p>
  <p><a class="btn btn--ghost" href="/"><span>На главную</span></a></p>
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
