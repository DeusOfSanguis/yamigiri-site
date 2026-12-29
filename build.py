#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Сборка сайта Ямигири — храмовая читальня.

Контент: content/pages.json (метаданные) + content/<slug>.html (текст
главы в чистой семантической разметке). build.py собирает:

  index.html            — оболочка сайта (каталог, читалка, храм)
  <slug>/index.html     — редирект на /?b=<slug>
  404.html              — минимальная страница
  assets/app.js         — базовый клиент: каталог, поиск, читалка, URL
  assets/style.css      — оформление
  assets/temple/<hash>/ — собранное дерево content/temple

Храм (Three.js) лежит в content/temple/main.js и подключается
динамическим import() только по явному входу в храм (кнопка «Войти в храм»).
"""
import hashlib
import html
import json
import os
import re
import shutil
import sys
import urllib.parse
from xml.sax.saxutils import escape as xml_escape

# Консоль/пайп в Windows может быть не в UTF-8 (cp1251) — не падаем на иероглифах.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

ROOT = os.path.dirname(os.path.abspath(__file__))
CONTENT = os.path.join(ROOT, "content")
SITE = ROOT
TEMPLE_SRC = os.path.join(CONTENT, "temple")
TEMPLE_OUT = os.path.join(SITE, "assets", "temple")
TEMPLE_ENTRIES = {"entry": "main.js"}
TEMPLE_HASH_RE = re.compile(r"^[0-9a-f]{12}$")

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

# Тот же знак отдельным файлом /favicon.svg (для поисковиков и закладок).
FAVICON_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
    '<rect width="100" height="100" rx="12" fill="#04080f"/>'
    '<circle cx="50" cy="44" r="26" fill="#6fb8ec"/>'
    '<circle cx="58" cy="40" r="26" fill="#04080f"/>'
    "</svg>\n"
)

# Правила slug: одинаковые в админке (admin/index.html) и здесь.
SLUG_RE = re.compile(r"^[a-z][a-z0-9-]{1,40}$")
# Зарезервированные каталоги/адреса: главу с таким slug делать нельзя.
# (index — это главная страница, она допустима только как существующая глава.)
RESERVED_SLUGS = {"admin", "assets", "docs", "content", "tools", "404", ".github", ".git"}
# Каталоги, которые сборка никогда не удаляет как «осиротевшие».
PROTECTED_DIRS = {"admin", "assets", "docs", "content", "tools", ".github", ".git"}
PAGE_REF_RE = re.compile(r"\{\{page:([^}]*)\}\}")
REDIRECT_MARKER = "<!-- yg-redirect -->"
# Кандзи в тексте глав: язык ja + скрытие от скринридеров (этап 10).
KANJI_SPAN = '<span class="h-kanji">'
KANJI_SPAN_A11Y = '<span class="h-kanji" lang="ja" aria-hidden="true">'
DEFAULT_DESCRIPTION = "Ямигири — отряд Культа Вечного Рая"
DEFAULT_NOT_FOUND = "Такой страницы нет в заледённом мире. Вернитесь к главным томам."


class BuildError(Exception):
    """Ошибка данных/конфига сборки (показывается в stderr и валит сборку)."""


def load():
    with open(os.path.join(CONTENT, "pages.json"), encoding="utf-8") as f:
        data = json.load(f)
    with open(os.path.join(CONTENT, "theme.css"), encoding="utf-8") as f:
        css = f.read()
    with open(os.path.join(CONTENT, "app.js"), encoding="utf-8") as f:
        js = f.read()
    return data, css, js


def content_hash(*parts):
    h = hashlib.sha256()
    for part in parts:
        if isinstance(part, str):
            part = part.encode("utf-8")
        h.update(part)
        h.update(b"\0")
    return h.hexdigest()[:12]


def tree_hash(directory):
    h = hashlib.sha256()
    for base, dirs, files in os.walk(directory):
        dirs.sort()
        for name in sorted(files):
            path = os.path.join(base, name)
            rel = os.path.relpath(path, directory).replace(os.sep, "/")
            h.update(rel.encode("utf-8"))
            h.update(b"\0")
            with open(path, "rb") as f:
                h.update(f.read())
            h.update(b"\0")
    return h.hexdigest()[:12]


def write_if_changed(path, text):
    try:
        with open(path, encoding="utf-8") as f:
            if f.read() == text:
                return False
    except OSError:
        pass
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    return True


def clean_temple_tmp():
    """Убрать незавершённые копии assets/temple/*.tmp."""
    if not os.path.isdir(TEMPLE_OUT):
        return
    for name in os.listdir(TEMPLE_OUT):
        if not name.endswith(".tmp"):
            continue
        path = os.path.join(TEMPLE_OUT, name)
        try:
            if os.path.isdir(path) and not os.path.islink(path):
                shutil.rmtree(path)
            else:
                os.remove(path)
        except OSError:
            pass


def sync_temple():
    """Скопировать content/temple в assets/temple/<hash>/. Вернуть URL входов."""
    clean_temple_tmp()
    if not os.path.isdir(TEMPLE_SRC):
        return None
    entries = {}
    for key, filename in TEMPLE_ENTRIES.items():
        if os.path.isfile(os.path.join(TEMPLE_SRC, filename)):
            entries[key] = filename
    if not entries:
        return None
    digest = tree_hash(TEMPLE_SRC)
    dest = os.path.join(TEMPLE_OUT, digest)
    os.makedirs(TEMPLE_OUT, exist_ok=True)
    if not os.path.isdir(dest):
        tmp = dest + ".tmp"
        if os.path.isdir(tmp):
            shutil.rmtree(tmp)
        shutil.copytree(TEMPLE_SRC, tmp)
        os.replace(tmp, dest)
    clean_temple_tmp()
    # Удаляем только ранние сгенерированные каталоги нашего формата.
    for name in os.listdir(TEMPLE_OUT):
        if not TEMPLE_HASH_RE.match(name) or name == digest:
            continue
        path = os.path.join(TEMPLE_OUT, name)
        if os.path.isdir(path):
            try:
                shutil.rmtree(path)
            except OSError:
                # Каталог старой сцены может быть занят (например, открытая вкладка
                # проигрывает music.mp3 из прошлой сборки) — не валим сборку:
                # новый каталог уже на месте, старый уберётся при следующей сборке.
                pass
    base = f"/assets/temple/{digest}/"
    info = {"base": base}
    for key, filename in entries.items():
        info[key] = base + filename
    return info


def sync_entry_image():
    """content/entry-room.jpg -> assets/entry-<hash8>.jpg (статичное превью входа)."""
    src = os.path.join(CONTENT, "entry-room.jpg")
    if not os.path.isfile(src):
        return None
    with open(src, "rb") as f:
        data = f.read()
    name = "entry-" + hashlib.sha256(data).hexdigest()[:8] + ".jpg"
    dest = os.path.join(SITE, "assets", name)
    same = False
    if os.path.isfile(dest):
        with open(dest, "rb") as f:
            same = f.read() == data
    if not same:
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "wb") as f:
            f.write(data)
    assets_dir = os.path.join(SITE, "assets")
    for other in os.listdir(assets_dir):
        if other != name and re.match(r"^entry-[0-9a-f]{8}\.jpg$", other):
            try:
                os.remove(os.path.join(assets_dir, other))
            except OSError:
                pass
    return "/assets/" + name


def validate_pages(data):
    """Проверить pages.json и content/*.html. При ошибке — stderr и SystemExit(1)."""
    errors = []
    pages = data.get("pages")
    if not isinstance(pages, list):
        errors.append("pages.json: поле pages должно быть списком")
        pages = []
    seen = set()
    slugs = []
    for i, page in enumerate(pages):
        if not isinstance(page, dict):
            errors.append(f"pages[{i}]: ожидается объект главы")
            continue
        slug = page.get("slug")
        if not isinstance(slug, str) or not SLUG_RE.match(slug):
            errors.append(
                f"pages[{i}]: недопустимый slug {slug!r} — нужно ^[a-z][a-z0-9-]{{1,40}}$ "
                "(строчные a-z, 0-9, дефис; первая — буква; 2–41 символ)"
            )
            continue
        if slug in RESERVED_SLUGS:
            errors.append(f"pages[{i}]: зарезервированный slug {slug!r} — этот адрес занят")
        if slug in seen:
            errors.append(f"pages[{i}]: дубликат slug {slug!r}")
        seen.add(slug)
        slugs.append(slug)
        if not os.path.isfile(os.path.join(CONTENT, slug + ".html")):
            errors.append(f"глава {slug!r}: нет файла content/{slug}.html")
    slug_set = set(slugs)
    # Все ссылки {{page:slug}} во ВСЕХ content/*.html должны вести на существующую
    # главу. Исключение — пустой pages (0 глав): тогда проверка ссылок не выполняется,
    # чтобы пустой pages.json не ронял сборку (B3).
    if slug_set and os.path.isdir(CONTENT):
        for name in sorted(os.listdir(CONTENT)):
            if not name.endswith(".html"):
                continue
            path = os.path.join(CONTENT, name)
            if not os.path.isfile(path):
                continue
            with open(path, encoding="utf-8") as f:
                body = f.read()
            for ref in PAGE_REF_RE.findall(body):
                if ref not in slug_set:
                    errors.append(
                        f"content/{name}: ссылка {{{{page:{ref}}}}} ведёт на несуществующую главу"
                    )
    if errors:
        for msg in errors:
            print("Ошибка сборки:", msg, file=sys.stderr)
        sys.exit(1)
    return slug_set


def resolve_pages(body, prefix, slugs):
    """{{page:slug}} -> относительная ссылка на главу (только на существующую)."""
    def repl(m):
        slug = m.group(1)
        if slug not in slugs:
            raise BuildError(f"ссылка {{{{page:{slug}}}}} ведёт на несуществующую главу")
        href = "./" if slug == "index" else f"{slug}/"
        return prefix + href
    return PAGE_REF_RE.sub(repl, body)


def fragment(slug, slugs):
    if slug not in slugs:
        raise BuildError(f"глава {slug!r} не описана в pages.json")
    path = os.path.join(CONTENT, slug + ".html")
    if not os.path.isfile(path):
        raise BuildError(f"глава {slug!r}: нет файла content/{slug}.html")
    with open(path, encoding="utf-8") as f:
        body = resolve_pages(f.read().strip(), "", slugs).strip()
    # Одиночные кандзи-подписи разделов: lang="ja" + aria-hidden (контент не правим).
    return body.replace(KANJI_SPAN, KANJI_SPAN_A11Y)


def esc(value):
    return html.escape(str(value or ""))


def json_for_script(value):
    """JSON, безопасный для встраивания внутрь <script>."""
    text = json.dumps(value, ensure_ascii=False)
    return (
        text.replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def site_urls(data):
    """Базовый URL сайта (с завершающим слэшем) и домен из pages.json."""
    site = data.get("site") or {}
    domain = (site.get("domain") or "").strip().lower()
    pages_url = (site.get("pages_url") or "").strip()
    if not pages_url:
        pages_url = f"https://{domain}/" if domain else "/"
    if not pages_url.endswith("/"):
        pages_url += "/"
    return pages_url, domain


def site_title(site):
    """Заголовок сайта: «Ямигири — Культ Вечного Рая» (одно имя)."""
    home = (site.get("home_label") or "Ямигири").strip() or "Ямигири"
    name = (site.get("name") or "").strip()
    if not name:
        return home
    if home.lower() in name.lower():
        return name
    return f"{home.title()} — {name}"


def build_config(data, slugs):
    """Конфиг мира: все главы с текстом, вложенный в страницу."""
    pages = data.get("pages") or []
    chapters = []
    for i, p in enumerate(pages, start=1):
        chapters.append({
            "n": f"{i:02d}",
            "slug": p["slug"],
            "kanji": p.get("sigil") or "",
            "title": p.get("nav") or ("Главная" if p["slug"] == "index" else p["title"]),
            "full": p["title"],
            "uptitle": p.get("cover_uptitle") or "",
            "html": fragment(p["slug"], slugs),
        })
    site = data.get("site") or {}
    # Главная = страница со slug == "index" (не зависит от позиции в списке).
    index_page = next((p for p in pages if isinstance(p, dict) and p.get("slug") == "index"), {})
    # Вид писания для читалки в храме (этап 5): book / scroll / sheet — из manifest.json.
    kinds = {}
    manifest_path = os.path.join(TEMPLE_SRC, "manifest.json")
    if os.path.isfile(manifest_path):
        try:
            with open(manifest_path, encoding="utf-8") as mf:
                manifest = json.load(mf)
            for doc in manifest.get("documents", []):
                if doc.get("slug") and doc.get("kind"):
                    kinds[doc["slug"]] = doc["kind"]
        except (OSError, ValueError):
            kinds = {}
    # Титры «Авторы» (включая музыку CC BY и лицензии) — из content/temple/credits.json.
    credits = {}
    credits_path = os.path.join(TEMPLE_SRC, "credits.json")
    if os.path.isfile(credits_path):
        try:
            with open(credits_path, encoding="utf-8") as cf:
                credits = json.load(cf)
        except (OSError, ValueError):
            credits = {}
    pages_url, domain = site_urls(data)
    quotes = data.get("quotes") if isinstance(data.get("quotes"), dict) else {}
    nf = quotes.get("not_found") if isinstance(quotes.get("not_found"), dict) else {}
    nf_text = (nf.get("text") or "").strip() or DEFAULT_NOT_FOUND
    nf_author = (nf.get("author") or "").strip()
    lang = (site.get("lang") or "ru").strip() or "ru"
    description = (site.get("description") or "").strip() or DEFAULT_DESCRIPTION
    return {
        "name": site.get("name"),
        "siteName": (site.get("name") or site.get("home_label") or "Ямигири"),
        "title": site_title(site),
        "description": description,
        "lang": lang,
        "pagesUrl": pages_url,
        "domain": domain,
        "homeLabel": site.get("home_label") or "Ямигири",
        "cult": "Культ Вечного Рая",
        "quote": index_page.get("hero_quote") or "",
        "quoteBy": index_page.get("hero_quote_author") or "",
        "notFound": {"text": nf_text, "author": nf_author},
        "chapters": chapters,
        "kinds": kinds,
        "credits": credits,
    }


def document_world(cfg, css_link, js_link, entry_image=None):
    cfg_json = json_for_script(cfg)
    entry_style = ""
    if entry_image:
        entry_style = (
            '<style>:root { --entry-image: url("' + html.escape(entry_image) + '"); }</style>\n'
        )
    import_map = ""
    temple = cfg.get("temple")
    if temple and temple.get("base"):
        base = temple["base"]
        imports = {
            "three": base + "vendor/three.module.js",
            "three/addons/": base + "vendor/addons/",
        }
        import_map = (
            '<script type="importmap">\n'
            + json.dumps({"imports": imports}, ensure_ascii=False, indent=2)
            + "\n</script>\n"
        )
    templates = "\n".join(
        f'<template data-chapter="{esc(c["slug"])}">{c["html"]}</template>'
        for c in cfg["chapters"]
    )
    pages_url = cfg.get("pagesUrl") or "/"
    if not pages_url.endswith("/"):
        pages_url += "/"
    title = cfg.get("title") or cfg.get("homeLabel") or "Ямигири"
    description = cfg.get("description") or DEFAULT_DESCRIPTION
    lang = cfg.get("lang") or "ru"
    site_name = cfg.get("siteName") or title
    og_locale = "ru_RU" if lang.lower().startswith("ru") else lang
    og_image = ""
    if entry_image:
        og_image = entry_image if entry_image.startswith("http") else pages_url + entry_image.lstrip("/")
    image_meta = ""
    if og_image:
        image_meta = (
            f'<meta property="og:image" content="{esc(og_image)}">\n'
            f'<meta name="twitter:image" content="{esc(og_image)}">\n'
        )
    chapter_links = []
    for c in cfg["chapters"]:
        slug = c["slug"]
        href = "/" if slug == "index" else f"/{slug}/"
        label = c.get("full") or c.get("title") or slug
        chapter_links.append(
            f'<li><a class="noscript__link" href="{esc(href)}">{esc(label)}</a></li>'
        )
    noscript = (
        "<noscript>\n"
        '<div class="noscript">\n'
        '<p class="noscript__title">Для чтения нужен JavaScript…</p>\n'
        '<p class="noscript__text">Включите JavaScript или откройте главы по ссылкам:</p>\n'
        '<ul class="noscript__list">\n'
        + "\n".join(chapter_links)
        + "\n</ul>\n"
        '<p class="noscript__foot"><a class="noscript__link" href="/?mode=read">Каталог глав</a></p>\n'
        "</div>\n"
        "</noscript>\n"
    )
    return f"""<!doctype html>
<html lang="{esc(lang)}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<link rel="canonical" href="{esc(pages_url)}">
<meta property="og:type" content="website">
<meta property="og:url" content="{esc(pages_url)}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
{image_meta}<meta property="og:locale" content="{esc(og_locale)}">
<meta property="og:site_name" content="{esc(site_name)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(title)}">
<meta name="twitter:description" content="{esc(description)}">
<meta name="theme-color" content="#04080f">
<link rel="icon" href="{FAVICON}">
<link rel="icon" type="image/svg+xml" href="/favicon.svg">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{FONTS}">
<link rel="stylesheet" href="{css_link}">
{entry_style}{import_map}</head>
<body class="world-body is-booting" data-view="home">
{noscript}<section class="home" id="home" aria-label="Вход в Ямигири">
  <div class="home__bg" aria-hidden="true"></div>
  <div class="home__in">
    <p class="intro__eyebrow">{esc(cfg["cult"])}</p>
    <h1 class="intro__title">{esc(cfg["homeLabel"])}</h1>
    <p class="intro__quote">{esc(cfg["quote"])}</p>
    <div class="home__actions">
      <button class="intro__enter" type="button" id="btn-enter-temple">Войти в храм</button>
      <button class="intro__enter intro__enter--ghost" type="button" id="btn-read-fast">Читать без 3D</button>
    </div>
    <button class="home__credits" type="button" data-credits-open>Авторы</button>
  </div>
</section>

<div class="lib" id="library" hidden>
  <h1 class="visually-hidden" id="lib-catalog-title">Каталог глав</h1>
  <header class="lib__top">
    <a class="hud__mark" href="/" data-home-link>
      <span class="hud__name">{esc(cfg["homeLabel"])}</span>
      <span class="hud__cult">{esc(cfg["cult"])}</span>
    </a>
    <div class="lib__top-actions">
      <button class="hud__btn" type="button" data-credits-open>Авторы</button>
      <button class="hud__btn lib__temple-btn" type="button" id="btn-temple-from-catalog">Войти в храм</button>
    </div>
  </header>
  <div class="lib__layout">
    <aside class="lib__side" id="lib-side" aria-label="Каталог глав">
      <label class="lib__search">
        <span class="visually-hidden">Поиск по главам</span>
        <input id="search-input" type="search" placeholder="Поиск по заголовкам и тексту…" autocomplete="off" spellcheck="false">
      </label>
      <p class="lib__notice" id="lib-notice" role="status" hidden></p>
      <nav class="lib__toc" id="toc-list" aria-label="Главы"></nav>
      <p class="lib__empty" id="lib-empty" role="status" hidden></p>
    </aside>
    <main class="lib__main" id="lib-main">
      <div class="lib__placeholder" id="lib-placeholder">
        <p class="lib__placeholder-cap">Каталог глав</p>
        <p>Выберите главу в оглавлении.</p>
      </div>
      <article class="lib__article" id="fast-article" hidden>
        <div class="lib__chapter-bar">
          <button class="hud__btn lib__back" type="button" id="btn-fast-close">← К списку</button>
        </div>
        <header class="reader__head lib__head">
          <span class="reader__kanji" lang="ja" aria-hidden="true"></span>
          <div class="reader__heading">
            <p class="reader__uptitle"></p>
            <h1 class="reader__title" id="fast-title" tabindex="-1"></h1>
          </div>
        </header>
        <div class="reader__body doc-body" id="fast-body"></div>
        <nav class="reader__nav" aria-label="Навигация по главам">
          <button type="button" id="fast-prev">← Предыдущая глава</button>
          <span class="reader__count" id="fast-count"></span>
          <button type="button" id="fast-next">Следующая глава →</button>
        </nav>
      </article>
    </main>
  </div>
</div>

<div class="temple" id="temple" hidden>
  <div class="temple__stage" id="temple-stage"></div>
  <header class="hud">
    <a class="hud__mark" href="/" data-home-link>
      <span class="hud__name">{esc(cfg["homeLabel"])}</span>
      <span class="hud__cult">{esc(cfg["cult"])}</span>
    </a>
    <div class="hud__actions">
      <button class="hud__btn" type="button" data-credits-open>Авторы</button>
      <button class="hud__btn" type="button" id="btn-temple-help" aria-haspopup="dialog">
        <span class="hud__btn-ico" aria-hidden="true">⌨</span>Клавиши
      </button>
      <button class="hud__btn" type="button" id="btn-temple-music" aria-pressed="false" hidden>Включить музыку</button>
      <button class="hud__btn" type="button" id="btn-temple-lock" aria-pressed="false" hidden>Захват мыши</button>
      <button class="hud__btn" type="button" id="btn-temple-catalog">
        <span class="hud__btn-ico" aria-hidden="true">☰</span>К главам
      </button>
    </div>
  </header>
  <div class="temple__crosshair" id="temple-crosshair" aria-hidden="true" hidden></div>
  <div class="temple__hover" id="temple-hover" aria-hidden="true" hidden>
    <span class="temple__hover-name" id="temple-hover-name"></span>
    <span class="temple__hover-act" id="temple-hover-action"></span>
  </div>
  <div class="temple__status" id="temple-status" role="status" hidden></div>
</div>

<div class="reader" id="reader" role="dialog" aria-modal="true" aria-labelledby="reader-title" tabindex="-1" hidden>
  <div class="reader__veil" data-close></div>
  <div class="reader__book">
    <header class="reader__head">
      <span class="reader__kanji" lang="ja" aria-hidden="true"></span>
      <div class="reader__heading">
        <p class="reader__uptitle"></p>
        <h1 class="reader__title" id="reader-title"></h1>
      </div>
      <button class="reader__close" type="button" data-close aria-label="Закрыть">✕</button>
    </header>
    <div class="reader__body doc-body" id="reader-body"><div class="reader__flow" id="reader-flow"></div></div>
    <div class="reader__pager" id="reader-pager" hidden>
      <button type="button" id="reader-page-prev">← Страница</button>
      <span class="reader__page-count" id="reader-page-count"></span>
      <button type="button" id="reader-page-next">Страница →</button>
    </div>
    <nav class="reader__nav" aria-label="Навигация по главам">
      <button type="button" id="reader-prev">← Предыдущая глава</button>
      <span class="reader__count" id="reader-count"></span>
      <button type="button" id="reader-next">Следующая глава →</button>
    </nav>
  </div>
</div>

<div class="reader registry" id="registry" role="dialog" aria-modal="true" aria-labelledby="registry-title" tabindex="-1" hidden>
  <div class="reader__veil" data-registry-close></div>
  <div class="reader__book">
    <header class="reader__head">
      <span class="reader__kanji" lang="ja" aria-hidden="true">録</span>
      <div class="reader__heading">
        <p class="reader__uptitle">Реестр храма</p>
        <h2 class="reader__title" id="registry-title">Реестр глав</h2>
      </div>
      <button class="reader__close" type="button" data-registry-close aria-label="Закрыть">✕</button>
    </header>
    <div class="reader__body" id="registry-body">
      <p class="registry__note">Выберите главу из общего реестра храма.</p>
      <nav class="registry__list" id="registry-list" aria-label="Все главы"></nav>
    </div>
  </div>
</div>

<div class="reader credits" id="credits" role="dialog" aria-modal="true" aria-labelledby="credits-title" tabindex="-1" hidden>
  <div class="reader__veil" data-credits-close></div>
  <div class="reader__book">
    <header class="reader__head">
      <span class="reader__kanji" lang="ja" aria-hidden="true">作</span>
      <div class="reader__heading">
        <p class="reader__uptitle">Список работ</p>
        <h2 class="reader__title" id="credits-title">Авторы</h2>
      </div>
      <button class="reader__close" type="button" data-credits-close aria-label="Закрыть">✕</button>
    </header>
    <div class="reader__body" id="credits-body"></div>
  </div>
</div>

<div class="reader help" id="help" role="dialog" aria-modal="true" aria-labelledby="help-title" tabindex="-1" hidden>
  <div class="reader__veil" data-help-close></div>
  <div class="reader__book">
    <header class="reader__head">
      <span class="reader__kanji" lang="ja" aria-hidden="true">鍵</span>
      <div class="reader__heading">
        <p class="reader__uptitle">Справка храма</p>
        <h2 class="reader__title" id="help-title">Клавиши</h2>
      </div>
      <button class="reader__close" type="button" data-help-close aria-label="Закрыть">✕</button>
    </header>
    <div class="help__tabs" id="help-tabs" role="tablist" aria-label="Разделы справки"></div>
    <div class="reader__body help__body" id="help-body"></div>
  </div>
</div>

{templates}

<script>window.YG = {cfg_json};</script>
<script src="{js_link}" defer></script>
</body>
</html>
"""


def redirect_page(page, pages_url, lang="ru"):
    slug = page["slug"]
    s = esc(slug)
    canonical = esc(f"{pages_url}?b={slug}")
    title = page.get("title") or slug
    return f"""<!doctype html>
<html lang="{esc(lang)}">
<head>
<meta charset="utf-8">
<meta name="robots" content="noindex">
<meta http-equiv="refresh" content="0; url=/?b={s}">
<link rel="canonical" href="{canonical}">
<meta name="theme-color" content="#04080f">
<link rel="icon" href="{FAVICON}">
<link rel="icon" type="image/svg+xml" href="/favicon.svg">
<title>{esc(title)} — Ямигири</title>
</head>
<body>
{REDIRECT_MARKER}
<p>Переход в мир Ямигири… <a href="/?b={s}">открыть</a>.</p>
</body>
</html>
"""


def page404(cfg, ver):
    nf = cfg.get("notFound") or {}
    text = (nf.get("text") or "").strip() or DEFAULT_NOT_FOUND
    author = (nf.get("author") or "").strip()
    author_html = f'\n  <p class="notfound__author">— {esc(author)}</p>' if author else ""
    lang = cfg.get("lang") or "ru"
    return f"""<!doctype html>
<html lang="{esc(lang)}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>Страница не найдена — Ямигири</title>
<meta name="theme-color" content="#04080f">
<link rel="icon" href="{FAVICON}">
<link rel="icon" type="image/svg+xml" href="/favicon.svg">
<link rel="stylesheet" href="/assets/style.css?v={esc(ver)}">
</head>
<body class="world-body">
<div class="notfound">
  <p class="notfound__kanji" aria-hidden="true">404</p>
  <h1>Свиток не найден</h1>
  <p>{esc(text)}</p>{author_html}
  <p><a class="notfound__btn" href="/">На главную</a> <a class="notfound__btn" href="/?mode=read">К главам</a></p>
</div>
</body>
</html>
"""


def robots_txt(pages_url):
    return (
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /admin/\n"
        "\n"
        f"Sitemap: {pages_url}sitemap.xml\n"
    )


def sitemap_xml(data, pages_url):
    urls = [pages_url]
    for page in data.get("pages") or []:
        if not isinstance(page, dict):
            continue
        slug = page.get("slug")
        if isinstance(slug, str) and slug:
            urls.append(f"{pages_url}?b={urllib.parse.quote(slug, safe='')}")
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    for url in urls:
        lines.append(f"  <url><loc>{xml_escape(url)}</loc></url>")
    lines.append("</urlset>")
    return "\n".join(lines) + "\n"


def cleanup_orphan_redirects(slugs):
    """Удалить каталоги <slug>/ с редирект-заглушкой, которых больше нет в pages.json."""
    keep = set(slugs) | PROTECTED_DIRS
    removed = []
    for name in sorted(os.listdir(SITE)):
        if name in keep:
            continue
        path = os.path.join(SITE, name)
        if not os.path.isdir(path) or os.path.islink(path):
            continue
        index = os.path.join(path, "index.html")
        if not os.path.isfile(index):
            continue
        try:
            with open(index, encoding="utf-8", errors="replace") as f:
                text = f.read()
        except OSError:
            continue
        low = text.lower()
        is_stub = (REDIRECT_MARKER in text) or (
            'http-equiv="refresh"' in low and "url=/?b=" in low
        )
        if not is_stub:
            continue
        try:
            shutil.rmtree(path)
            removed.append(name)
        except OSError:
            pass
    return removed


def build():
    data, css, js = load()
    # Валидация до любых записей на диск: битый конфиг не должен ничего ломать.
    slugs = validate_pages(data)
    try:
        cfg = build_config(data, slugs)
    except BuildError as exc:
        print("Ошибка сборки:", exc, file=sys.stderr)
        sys.exit(1)
    pages_url = cfg["pagesUrl"]

    os.makedirs(os.path.join(SITE, "assets"), exist_ok=True)
    write_if_changed(os.path.join(SITE, "assets", "style.css"), css)
    write_if_changed(os.path.join(SITE, "assets", "app.js"), js)
    write_if_changed(os.path.join(SITE, ".nojekyll"), "")

    temple_url = sync_temple()
    entry_image = sync_entry_image()

    domain = cfg["domain"]
    if domain:
        write_if_changed(os.path.join(SITE, "CNAME"), domain + "\n")

    ver = content_hash(css, js)
    cfg["temple"] = temple_url
    world = document_world(cfg, f"/assets/style.css?v={ver}", f"/assets/app.js?v={ver}", entry_image)
    write_if_changed(os.path.join(SITE, "index.html"), world)

    for page in data["pages"]:
        if page["slug"] == "index":
            continue
        out_dir = os.path.join(SITE, page["slug"])
        os.makedirs(out_dir, exist_ok=True)
        write_if_changed(
            os.path.join(out_dir, "index.html"),
            redirect_page(page, pages_url, cfg["lang"]),
        )

    # Осиротевшие заглушки удалённых глав (только с сигнатурой редиректа).
    removed = cleanup_orphan_redirects(slugs)

    write_if_changed(os.path.join(SITE, "404.html"), page404(cfg, ver))
    write_if_changed(os.path.join(SITE, "favicon.svg"), FAVICON_SVG)
    write_if_changed(os.path.join(SITE, "robots.txt"), robots_txt(pages_url))
    write_if_changed(os.path.join(SITE, "sitemap.xml"), sitemap_xml(data, pages_url))

    print("Мир собран. Глав-томов:", len(cfg["chapters"]))
    for c in cfg["chapters"]:
        print(f"  {c['n']} · {c['kanji']} {c['title']}  ({c['slug']})")
    if domain:
        print("Домен:", domain)
    if temple_url:
        print("Храм (лениво):", temple_url.get("entry"))
    if removed:
        print("Удалены заглушки удалённых глав:", ", ".join(removed))


if __name__ == "__main__":
    build()
