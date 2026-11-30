# -*- coding: utf-8 -*-
"""Сборка сайта Ямигири.

Контент: content/raw/site-pages.json (снимок Google Sites, снят из редактора).
Скрипт раскладывает его в index.html + 10 страниц разделов.
Данные не дублируются: тексты берутся из JSON как есть.
"""

import html
import json
import pathlib

ROOT = pathlib.Path(__file__).parent
RAW = ROOT / "content" / "raw" / "site-pages.json"
V = "9"

NAV = [
    ("index.html", "Отряд"),
    ("ierarhiya.html", "Иерархия"),
    ("shramy.html", "Шрамы"),
    ("lotosy.html", "Лотосы"),
    ("blagosloveniya.html", "Благословения"),
    ("zhalovaniya.html", "Жалования"),
    ("meropriyatiya.html", "Мероприятия"),
    ("travy.html", "Травы"),
    ("molitvy.html", "Молитвы"),
    ("magiya-krovi.html", "Магия крови"),
    ("otnosheniya.html", "Отношения"),
]

HEAD = """<!doctype html>
<html lang="ru">
<head>
\t<meta charset="utf-8">
\t<meta name="viewport" content="width=device-width, initial-scale=1">
\t<title>{title} — Ямигири</title>
\t<meta name="description" content="Ямигири — отряд демонов-культистов Культа Вечного Рая.">
\t<meta name="theme-color" content="#04060b">
\t<link rel="preconnect" href="https://fonts.googleapis.com">
\t<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
\t<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,400;0,500;0,600;1,400&family=Manrope:wght@300;400;600;700&display=swap">
\t<link rel="stylesheet" href="assets/style.css?v={v}">
</head>
<body class="{bodyclass}">

<canvas id="snow" aria-hidden="true"></canvas>
<div class="grain" aria-hidden="true"></div>
<div class="vignette" aria-hidden="true"></div>

<header class="nav">
\t<div class="nav__in">
\t\t<a class="nav__logo" href="index.html"><span class="nav__drop">闇</span>Ямигири</a>
\t\t<nav class="nav__seals nav__seals--wide">
{nav}
\t\t</nav>
\t</div>
</header>

<main>
"""

FOOT = """</main>

<footer class="foot">
\t<div class="foot__seal">楽</div>
\t<div class="foot__title">Культ Вечного Рая</div>
\t<div class="foot__note">Отряд Ямигири · yamigiri.bloodpact.su</div>
</footer>

<script src="assets/app.js?v={v}" defer></script>
</body>
</html>
"""


def e(value):
    return html.escape(str(value))


def esc_lines(text):
    return e(text).replace("\n", "<br>")


def nav_html(current):
    parts = []
    for href, label in NAV:
        cls = "seal seal--on" if href == current else "seal"
        parts.append(f'\t\t\t<a class="{cls}" href="{href}">{e(label)}</a>')
    return "\n".join(parts)


def page(title, body, current, body_class=""):
    html_out = HEAD.format(title=e(title), v=V, nav=nav_html(current), bodyclass=body_class)
    html_out += body
    html_out += FOOT.format(v=V)
    return html_out


def page_hero(title, glyph="╾ 行 ☖ 事 ╾", lead_text=""):
    sub = f'\n\t\t\t<p class="page-hero__lead">{e(lead_text)}</p>' if lead_text else ""
    return f"""
\t<section class="page-hero">
\t\t<div class="page-hero__in">
\t\t\t<h1>{e(title)}</h1>
\t\t\t<div class="page-hero__glyph">{e(glyph)}</div>{sub}
\t\t</div>
\t</section>
"""


def section(inner, ident="", extra_class=""):
    cls = "section" + (" " + extra_class if extra_class else "")
    idattr = f' id="{ident}"' if ident else ""
    return f'\t<section class="{cls}"{idattr}>\n{inner}\n\t</section>\n'


def sh(num, title):
    return (
        f'\t\t<div class="sh reveal">\n'
        f'\t\t\t<span class="sh__num">{e(num)}</span>\n'
        f'\t\t\t<h2>{e(title)}</h2>\n'
        f'\t\t\t<span class="sh__line"></span>\n'
        f'\t\t</div>'
    )


def lead(text, delay=60):
    return f'\t\t<p class="lead reveal" data-delay="{delay}">{esc_lines(text)}</p>'


def cards(items, cols=3):
    cls = "cards cards--2" if cols == 2 else "cards"
    out = [f'\t\t<div class="{cls}">']
    for i, (title, text) in enumerate(items):
        out.append(
            f'\t\t\t<article class="card reveal" data-delay="{60 + i * 60}">\n'
            f'\t\t\t\t<h3 class="card__t">{e(title)}</h3>\n'
            f'\t\t\t\t<p class="card__d">{esc_lines(text)}</p>\n'
            f'\t\t\t</article>'
        )
    out.append("\t\t</div>")
    return "\n".join(out)


def steps_block(title, steps, meta=""):
    items = "".join(f"\n\t\t\t\t<li>{esc_lines(s)}</li>" for s in steps)
    meta_html = f'\n\t\t\t\t<span class="rank__meta">{e(meta)}</span>' if meta else ""
    return (
        f'\t\t\t<article class="rank reveal">\n'
        f'\t\t\t\t<h3 class="rank__t">{e(title)}</h3>{meta_html}\n'
        f'\t\t\t\t<ol class="rank__list">{items}\n\t\t\t\t</ol>\n'
        f'\t\t\t</article>'
    )


def table(headers, rows, cls=""):
    head = "".join(f"<th>{e(h)}</th>" for h in headers)
    body = "\n".join(
        "\t\t\t\t<tr>" + "".join(f"<td>{esc_lines(c)}</td>" for c in row) + "</tr>"
        for row in rows
    )
    return (
        f'\t\t<div class="table-wrap reveal{(" " + cls) if cls else ""}">\n'
        f'\t\t\t<table class="table">\n'
        f'\t\t\t\t<thead><tr>{head}</tr></thead>\n'
        f"\t\t\t\t<tbody>\n{body}\n\t\t\t\t</tbody>\n"
        f'\t\t\t</table>\n'
        f'\t\t</div>'
    )


def build_index(pages):
    main = pages["Главная страница"]
    leaders = main["tables"]["Руководство отряда"]
    members = main["tables"]["Выдающиеся члены Культа"]

    moon_cards = []
    badges = {"4-я Высшая луна": "肆", "2-я Высшая луна": "弐", "6-я Низшая луна": "陸"}
    for i, l in enumerate(leaders):
        low = "moon-card--low" if "Низшая" in l["rank"] else ""
        badge = badges.get(l["rank"], "隊")
        rank = l["rank"] if l["rank"] != "—" else "Должность"
        moon_cards.append(
            f'\t\t\t<article class="moon-card {low} reveal" data-delay="{80 + i * 60}">\n'
            f'\t\t\t\t<div class="moon-badge">{badge}</div>\n'
            f'\t\t\t\t<span class="moon-card__rank">{e(rank)}</span>\n'
            f'\t\t\t\t<h3 class="moon-card__name">{e(l["name"])}</h3>\n'
            f'\t\t\t\t<p class="moon-card__role">{e(l["role"])}</p>\n'
            f'\t\t\t</article>'
        )

    member_cards = []
    for i, m in enumerate(members):
        member_cards.append(
            f'\t\t\t<article class="member reveal" data-delay="{80 + i * 70}">\n'
            f'\t\t\t\t<div class="member__top">\n'
            f'\t\t\t\t\t<h3 class="member__name">{e(m["name"])}</h3>\n'
            f'\t\t\t\t\t<span class="member__tag">{e(m["role"])}</span>\n'
            f'\t\t\t\t</div>\n'
            f'\t\t\t\t<div class="member__row"><span class="member__k">Причина ухода</span>'
            f'<span class="member__v">{e(m["left"])}</span></div>\n'
            f'\t\t\t\t<div class="member__row"><span class="member__k">Заслуги</span>'
            f'\t\t\t\t<span class="member__v">{e(m["merits"])}</span></div>\n'
            f'\t\t\t</article>'
        )

    link_cards = []
    for href, label in NAV[1:]:
        link_cards.append(
            f'\t\t\t<a class="tile reveal" href="{href}">\n'
            f'\t\t\t\t<span class="tile__t">{e(label)}</span>\n'
            f'\t\t\t\t<span class="tile__arrow">→</span>\n'
            f'\t\t\t</a>'
        )

    tasks = main["blocks"][2:]
    task_cards = "\n".join(
        f'\t\t\t<article class="task reveal" data-delay="{120 + i * 80}">\n'
        f'\t\t\t\t<span class="task__n">0{i + 1}</span>\n'
        f'\t\t\t\t<p class="task__t">{e(t)}</p>\n'
        f'\t\t\t</article>'
        for i, t in enumerate(tasks)
    )

    body = f"""
\t<section class="hero">
\t\t<div class="moon" aria-hidden="true"></div>
\t\t<div class="orbit" aria-hidden="true"></div>
\t\t<div class="orbit orbit--2" aria-hidden="true"></div>

\t\t<div class="hero__in">
\t\t\t<div class="eyebrow">Культ Вечного Рая</div>
\t\t\t<h1>Ямигири</h1>
\t\t\t<p class="hero__sub">{e(main["blocks"][0])}</p>
\t\t\t<div class="hero__chips">
\t\t\t\t<span class="chip">Работа в культе</span>
\t\t\t\t<span class="chip">Распространение веры</span>
\t\t\t\t<span class="chip">Проведение пиров</span>
\t\t\t</div>
\t\t</div>

\t\t<div class="cue" aria-hidden="true">
\t\t\t<span>листать</span>
\t\t\t<span class="cue__line"></span>
\t\t</div>
\t</section>

\t<div class="marquee" aria-hidden="true">
\t\t<div class="marquee__track">
\t\t\t<span>Работа в культе<i>·</i></span>
\t\t\t<span>Распространение веры<i>·</i></span>
\t\t\t<span>Проведение пиров<i>·</i></span>
\t\t\t<span>Храм Вечного Рая<i>·</i></span>
\t\t\t<span>Благословенный лёд<i>·</i></span>
\t\t\t<span>Работа в культе<i>·</i></span>
\t\t\t<span>Распространение веры<i>·</i></span>
\t\t\t<span>Проведение пиров<i>·</i></span>
\t\t\t<span>Храм Вечного Рая<i>·</i></span>
\t\t\t<span>Благословенный лёд<i>·</i></span>
\t\t</div>
\t</div>
"""

    body += section(
        sh("01", "Отряд")
        + "\n\t\t<p class=\"lead reveal\" data-delay=\"60\">" + e(main["blocks"][1]) + "</p>\n"
        + f'\t\t<div class="tasks">\n{task_cards}\n\t\t</div>',
        "squad",
    )

    body += section(
        sh("02", "Разделы")
        + '\n\t\t<p class="lead reveal" data-delay="60">Устав отряда целиком: иерархия, система повышений, '
          'награды и наказания, экономика, мероприятия и магия крови.</p>\n'
        + f'\t\t<div class="tiles">\n{chr(10).join(link_cards)}\n\t\t</div>',
        "sections",
    )

    body += section(
        sh("03", "Руководство отряда")
        + f'\n\t\t<div class="moons">\n{chr(10).join(moon_cards)}\n\t\t</div>',
        "leaders",
    )

    body += section(
        sh("04", "Выдающиеся члены")
        + f'\n\t\t<div class="members">\n{chr(10).join(member_cards)}\n\t\t</div>',
        "members",
    )

    return page("Отряд Ямигири", body, "index.html")


def build_ierarhiya(pages):
    d = pages["Внутренняя иерархия"]
    blocks = [f'\t\t<p class="note reveal">{e(d["note"])}</p>']
    for i, r in enumerate(d["ranks"]):
        cur = ""
        if r.get("current"):
            rows = []
            for c in r["current"]:
                rows.append(
                    f'\t\t\t\t\t<div class="person">\n'
                    f'\t\t\t\t\t\t<span class="person__name">{e(c["name"])}</span>\n'
                    f'\t\t\t\t\t\t<span class="person__meta">Ранг: {e(c["rank"])} · Предел: {e(c["limit"])} · '
                    f'{e(c["discord"])} · {e(c["steam"])}</span>\n'
                    f'\t\t\t\t\t</div>'
                )
            cur = ('\n\t\t\t\t<div class="rank__current"><span class="rank__label">Сейчас</span>'
                   + "".join(rows) + "</div>")
        blocks.append(
            f'\t\t\t<article class="rank reveal" data-delay="{60 + i * 60}">\n'
            f'\t\t\t\t<div class="rank__head">\n'
            f'\t\t\t\t\t<h3 class="rank__t">{e(r["rank"])}</h3>\n'
            f'\t\t\t\t\t<span class="rank__slots">слоты: {e(r["slots"])}</span>\n'
            f'\t\t\t\t</div>\n'
            f'\t\t\t\t<p class="rank__powers">{esc_lines(r["powers"])}</p>\n'
            f'\t\t\t\t<p class="rank__req"><span class="rank__label">Требования</span> {esc_lines(r["requirements"])}</p>'
            f'{cur}\n'
            f'\t\t\t</article>'
        )
    body = page_hero("Внутренняя иерархия", d["glyphs"],
                     "Система рангов внутри Культа, созданная для поддержания порядка.")
    body += section(sh("01", "Должности") + "\n" + "\n".join(blocks), "ranks")
    return page("Внутренняя иерархия", body, "ierarhiya.html")


def build_shramy(pages):
    d = pages["Шрамы"]
    body = page_hero("Шрамы культа", d["glyphs"], "Членов культа → КМД: задания на каждый этап становления.")

    mem = "".join(
        f"\n{steps_block(m['from'] + ' → ' + m['to'] + ((' · ' + m['title']) if m.get('title') else ''), m['steps'])}"
        for m in d["members"]
    )
    body += section(sh("01", "Шрамы членов культа") + f'\n\t\t<div class="ranks">{mem}\n\t\t</div>', "members")

    cmd = "".join(
        f"\n{steps_block(m['from'] + ' → ' + m['to'] + ((' · ' + m['title']) if m.get('title') else ''), m['steps'])}"
        for m in d["cmd"]
    )
    body += section(sh("02", "Шрамы КМД отряда") + f'\n\t\t<div class="ranks">{cmd}\n\t\t</div>', "cmd")

    rows = [[c["range"], c["days"]] for c in d["cooldowns"]]
    body += section(
        sh("03", "Кулдаун на повышение")
        + "\n\t\t<p class=\"lead reveal\">Между повышениями ранга должно пройти указанное время.</p>\n"
        + table(["Переход", "КД"], rows),
        "cooldowns",
    )
    return page("Шрамы культа", body, "shramy.html")


def build_lotosy(pages):
    d = pages["Лотосы"]
    body = page_hero("Лотосы", d["glyphs"],
                     "Балльная система: способ оценки личностного роста и допуск к повышению ранга.")

    rows = []
    for b in d["blocks"]:
        if b in ("Получение Лотосов:", "Работа поощрений в системе:"):
            continue
        if b.startswith("Поощрение"):
            continue
        if " - " in b:
            left, right = b.split(" - ", 1)
            rows.append([left, right])
    body += section(sh("01", "Начисления") + "\n" + table(["Действие", "Награда и лимит"], rows), "gain")

    awards = [
        ("Поощрение Третьей Степени", "Повышение на 1 ранг."),
        ("Поощрение Второй степени",
         "Половина лотосов от основной суммы для повышения нужного ранга. Пример: на Хофуму нужно 20 — "
         "с рекомендацией требование снижается вдвое, было 20, стало 10, и так до Киноэ: вместо 60 нужно 30."),
        ("Поощрение Первой степени",
         "Четверть лотосов для повышения нужного ранга. Пример: для Хобуры нужно 40, делите на 4."),
    ]
    body += section(
        sh("02", "Степени поощрений")
        + "\n" + cards(awards)
        + '\n\t\t<p class="note reveal">Поощрения не складываются. После повышения ранга рекомендацию нужно получать '
          'заново. Использовать поощрения 2 и 3 степени можно во время процесса повышения; повторные рекомендации '
          'в процессе не суммируются.</p>',
        "awards",
    )

    ladder = []
    for r in d["ranks"]:
        ladder.append(
            f'\t\t\t<div class="ladder__row reveal">\n'
            f'\t\t\t\t<span class="ladder__kanji">{e(r["kanji"])}</span>\n'
            f'\t\t\t\t<span class="ladder__from">{e(r["from"])}</span>\n'
            f'\t\t\t\t<span class="ladder__arrow">→</span>\n'
            f'\t\t\t\t<span class="ladder__to">{e(r["to"])}</span>\n'
            f'\t\t\t</div>'
        )
    body += section(
        sh("03", "Лестница рангов")
        + f'\n\t\t<div class="ladder">\n{chr(10).join(ladder)}\n\t\t</div>\n'
        + f'\t\t<p class="note reveal">{e(d["note"])}</p>',
        "ladder",
    )
    return page("Лотосы", body, "lotosy.html")


def build_blagosloveniya(pages):
    d = pages["Благословения"]
    body = page_hero("Благословения", d["glyphs"],
                     "Особая награда, выдаваемая членам Культа за выполнение особых заданий и личных достижений.")

    awards = [(a["name"], a["cond"]) for a in d["awards"]]
    body += section(sh("01", "За что выдают") + "\n" + cards(awards, cols=2), "award")

    body += section(
        sh("02", "Правила")
        + f'\n\t\t<p class="lead reveal">{e(d["note"])}</p>\n'
        + f'\t\t<p class="note reveal">Максимум благословений — 5 штук.</p>',
        "rules",
    )

    spend = []
    for s in d["spend"]:
        if " - " in s:
            left, right = s.split(" - ", 1)
            spend.append((f"Уровень {left.strip()}", right.strip()))
    body += section(sh("03", "На что тратить") + "\n" + cards(spend, cols=2), "spend")
    return page("Благословения", body, "blagosloveniya.html")


def build_zhalovaniya(pages):
    d = pages["Жалования"]
    body = page_hero("Жалования культа", d["glyphs"], d["intro"])

    rows = [[h["rank"], h["salary"]] for h in d["hierarchy"]]
    body += section(
        sh("01", "Жалование по должностям") + "\n" + table(["Должность", "Жалование"], rows)
        + f'\n\t\t<p class="note reveal">{e(d["blessings"])}</p>',
        "salary",
    )

    events = [("Посещение мероприятия", "40к за каждое посещённое мероприятие."),
              ("Проведение мероприятия", "80к за каждое проведённое + 1 благословение за каждые 5.")]
    body += section(
        sh("02", "Мероприятия")
        + "\n" + cards(events, cols=2)
        + "\n" + "".join(f'\t\t<p class="note reveal">{e(x)}</p>' for x in d["events"][2:]),
        "events",
    )
    return page("Жалования", body, "zhalovaniya.html")


def build_meropriyatiya(pages):
    d = pages["Мероприятия Культа"]
    body = page_hero("Мероприятия культа", d["glyphs"],
                     "Особые события, связанные с работой в Культе. Обязательны для посещения.")
    items = [(m["name"], m["text"]) for m in d["items"]]
    body += section(sh("01", "Список событий") + "\n" + cards(items, cols=2), "list")
    return page("Мероприятия", body, "meropriyatiya.html")


def build_travy(pages):
    d = pages["Энциклопедия трав"]
    body = page_hero("Энциклопедия трав", "花 · 草 · 薬",
                     "Травы — ингредиенты для таблеток. Сбор сдаётся руководству Культа.")

    for i, loc in enumerate(d["locations"]):
        rows = [[h["name"], h["rarity"], h["count"], h["price"]] for h in loc["herbs"]]
        body += section(
            sh(f"0{i + 1}", loc["place"])
            + "\n" + table(["Трава", "Редкость", "Количество", "Цена"], rows),
            "loc-" + str(i),
        )

    body += section(sh("05", "Правила") + f'\n\t\t<p class="lead reveal">{e(d["note"])}</p>', "rules")
    return page("Энциклопедия трав", body, "travy.html")


def build_molitvy(pages):
    d = pages["Проповеди и молитвы"]
    body = page_hero("Проповеди и молитвы", d["glyphs"], "Тексты для служений, жертвоприношений и выездов.")

    for i, s in enumerate(d["sections"]):
        prayers = "".join(
            f'\n\t\t\t<blockquote class="prayer reveal">\n\t\t\t\t<p>{esc_lines(p)}</p>\n\t\t\t</blockquote>'
            for p in s["prayers"]
        )
        body += section(sh(f"0{i + 1}", s["title"]) + prayers, "prayer-" + str(i))

    return page("Проповеди и молитвы", body, "molitvy.html")


def build_otnosheniya(pages):
    d = pages["Взаимоотношения с отрядами"]
    body = page_hero("Отношение к отрядам", d["glyphs"],
                     "Отношение Культа к другим отрядам, выраженное в шкале от -100 до 100.")

    idx = 1
    for g in d["groups"]:
        rows = []
        for it in g["items"]:
            value = int(it["value"].split("/")[0])
            state = it["state"].lower()
            tone = "good" if value >= 50 else ("warn" if value >= 1 else "neutral")
            rows.append(
                f'\t\t\t<div class="rel rel--{tone} reveal">\n'
                f'\t\t\t\t<span class="rel__name">{e(it["name"])}</span>\n'
                f'\t\t\t\t<span class="rel__bar"><i style="width:{max(value, 0)}%"></i></span>\n'
                f'\t\t\t\t<span class="rel__val">{e(it["value"])}</span>\n'
                f'\t\t\t\t<span class="rel__state">{e(it["state"])}</span>\n'
                f'\t\t\t</div>'
            )
        body += section(
            sh(f"0{idx}", g["group"]) + f'\n\t\t<div class="rels">\n{chr(10).join(rows)}\n\t\t</div>',
            "grp-" + str(idx),
        )
        idx += 1

    return page("Отношения с отрядами", body, "otnosheniya.html")


def build_magiya(pages):
    d = pages["Магия крови"]
    body = page_hero("Магия крови", d["glyphs"],
                     "Благословенный лёд — дар, вручённый лидером культа, Г. Доумой.")
    rows = [[a["key"], a["damage"], a["effects"], a["area"]] for a in d["abilities"]]
    body += section(
        sh("01", "Способности") + "\n" + table(["Клавиша", "Урон", "Эффекты", "Вид"], rows)
        + f'\n\t\t<p class="note reveal">{e(d["notice"])}</p>',
        "abilities",
    )
    return page("Магия крови", body, "magiya-krovi.html")


def main():
    pages = json.loads(RAW.read_text(encoding="utf-8"))["pages"]
    outputs = {
        "index.html": build_index(pages),
        "ierarhiya.html": build_ierarhiya(pages),
        "shramy.html": build_shramy(pages),
        "lotosy.html": build_lotosy(pages),
        "blagosloveniya.html": build_blagosloveniya(pages),
        "zhalovaniya.html": build_zhalovaniya(pages),
        "meropriyatiya.html": build_meropriyatiya(pages),
        "travy.html": build_travy(pages),
        "molitvy.html": build_molitvy(pages),
        "magiya-krovi.html": build_magiya(pages),
        "otnosheniya.html": build_otnosheniya(pages),
    }
    for name, content in outputs.items():
        (ROOT / name).write_text(content, encoding="utf-8")
        print(f"{name:24} {len(content) // 1024:>4} KB")


if __name__ == "__main__":
    main()
