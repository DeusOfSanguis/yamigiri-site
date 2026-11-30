# -*- coding: utf-8 -*-
"""Разовая миграция Ямигири на движок «Пакта крови».

Делает три вещи:
1. Перекрашивает content/theme.css из кровавого в ледяной (палитра Воды).
2. Правит build.py: печати разделов (SIGIL), боковая шкала (SPINE), favicon, og-картинка.
3. Пишет content/pages.json и генерирует content/*.html из content/raw/site-pages.json
   в разметке Пакта (s / shead / lead / acc / moonrow / banlist / chips).

Запуск: python tools/migrate.py   (из корня проекта)
"""
import io
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONTENT = os.path.join(ROOT, "content")
RAW = os.path.join(CONTENT, "raw", "site-pages.json")

# ---------------------------------------------------------------- палитра ---

# кровавый -> ледяной (значения взяты из палитры «Дыхания воды»)
RGB = {
    "211,19,42": "58,180,224",     # акцент
    "92,10,18": "10,58,90",        # глубина
    "92,5,17": "10,58,90",
    "255,46,66": "159,212,255",    # вспышка
    "6,3,9": "5,12,24",            # фон
    "13,8,16": "10,26,42",
    "8,5,12": "7,16,28",
    "237,228,214": "224,240,248",  # основной текст
    "150,141,148": "138,176,194",  # приглушённый
    "255,0,0": "58,180,224",
    "212,0,0": "58,180,224",
    "242,81,81": "127,199,239",
    "200,60,60": "122,190,230",
    "246,37,61": "159,212,255",
}
HEX = {
    "#d3132a": "#3ab4e0",
    "#5c0a12": "#0a3a5a",
    "#ff2e42": "#9fd4ff",
    "#060309": "#050c18",
    "#0d0810": "#0a1a2a",
    "#ede4d6": "#e0f0f8",
    "#968d94": "#8ab0c2",
    "#100205": "#071018",
    "#0a060c": "#081420",
    "#170a11": "#0b1a2c",
    "#07050a": "#060e18",
    "#0c070d": "#081322",
    "#13080e": "#0b1628",
    "#08050a": "#060f1a",
    "#7a0e18": "#1d5f85",
    "#220409": "#071a2c",
    "#700b14": "#17506f",
    "#ff4d61": "#7fc7ef",
    "#ffc1c8": "#d6ecff",
}


def repaint_css():
    path = os.path.join(CONTENT, "theme.css")
    css = io.open(path, encoding="utf-8").read()
    for old, new in RGB.items():
        parts = [p.strip() for p in old.split(",")]
        pat = r"(rgba?\(\s*)" + r"\s*,\s*".join(parts) + r"(\s*[,)])"
        css = re.sub(pat, lambda m, n=new: m.group(1) + n + m.group(2), css)
    for old, new in HEX.items():
        css = css.replace(old, new)
    css = css.replace(
        "Пакт крови - оформление и стиль <Проклятие Луны>",
        "Культ Вечного Рая - оформление и стиль (движок Пакта крови)",
    )
    # значения в строках .moonrow: штатный .eye показывает только иконки
    marker = "/* yamigiri: значения строк */"
    if marker not in css:
        css += (
            "\n\n" + marker + "\n"
            ".moonrow .val{ font-size:14px; line-height:1.5; text-align:right;"
            " color:rgba(224,240,248,.75); max-width:58%; }\n"
            ".moonrow .who{ max-width:100%; }\n"
        )
    io.open(path, "w", encoding="utf-8").write(css)
    print("theme.css перекрашен")


# ----------------------------------------------------------------- build.py ---

SIGIL = {
    "index": "闇",
    "ierarhiya": "位",
    "shramy": "傷",
    "lotosy": "蓮",
    "blagosloveniya": "祝",
    "zhalovaniya": "俸",
    "meropriyatiya": "祭",
    "travy": "草",
    "molitvy": "祈",
    "magiya-krovi": "血",
    "otnosheniya": "縁",
}

SPINE = [
    ("faction", "01", "Отряд"),
    ("tasks", "02", "Задачи"),
    ("moons", "03", "Луны"),
    ("members", "04", "Состав"),
    ("codex", "05", "Разделы"),
]


def patch_build():
    path = os.path.join(ROOT, "build.py")
    s = io.open(path, encoding="utf-8").read()

    sigil_block = "SIGIL = {\n" + "".join(
        f'    "{k}": "{v}",\n' for k, v in SIGIL.items()) + "}\n"
    s = re.sub(r"SIGIL = \{.*?\n\}\n", sigil_block, s, count=1, flags=re.S)

    spine_block = "SPINE = [\n" + "".join(
        f'    ("{a}", "{n}", "{l}"),\n' for a, n, l in SPINE) + "]\n"
    s = re.sub(r"SPINE = \[.*?\n\]\n", spine_block, s, count=1, flags=re.S)

    s = s.replace('"%F0%9F%A9%B8"', '"%E9%97%87"')  # 🩸 -> 闇 в favicon
    s = s.replace('"/assets/img/blood-moon.jpg"', '"/assets/img/img-01.png"')

    io.open(path, "w", encoding="utf-8").write(s)
    print("build.py: печати, шкала, favicon, og")


# ------------------------------------------------------------------ контент ---

PAGES = [
    # slug, nav, title, cover_title, sigil, подпись над обложкой
    ("index", None, "Главная страница", "Ямигири", "闇", "Культ Вечного Рая"),
    ("ierarhiya", "Иерархия", "Внутренняя иерархия", "Внутренняя иерархия", "位", "Устав"),
    ("shramy", "Шрамы", "Шрамы культа", "Шрамы", "傷", "Устав"),
    ("lotosy", "Лотосы", "Лотосы", "Лотосы", "蓮", "Устав"),
    ("blagosloveniya", "Благословения", "Благословения", "Благословения", "祝", "Награды"),
    ("zhalovaniya", "Жалования", "Жалования", "Жалования", "俸", "Экономика"),
    ("meropriyatiya", "Мероприятия", "Мероприятия культа", "Мероприятия", "祭", "Культ"),
    ("travy", "Травы", "Энциклопедия трав", "Энциклопедия трав", "草", "Ресурсы"),
    ("molitvy", "Молитвы", "Проповеди и молитвы", "Проповеди и молитвы", "祈", "Культ"),
    ("magiya-krovi", "Магия крови", "Магия крови", "Магия крови", "血", "Сила"),
    ("otnosheniya", "Отношения", "Отношение к отрядам", "Отношения", "縁", "Дипломатия"),
]


def esc(t):
    return (str(t).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;"))


def shead(num, title, kanji):
    return (
        f'    <div class="shead">\n'
        f'      <span class="shead__kanji">{kanji}</span>\n'
        f'      <div class="shead__top"><span class="shead__num">{num}</span>'
        f'<span class="shead__line"></span></div>\n'
        f'      <h2 class="shead__title"><span class="mask"><span class="t">{esc(title)}</span></span></h2>\n'
        f'    </div>\n'
    )


def acc(items, icon="moon"):
    """items: [(title, short, [строки])] -> аккордеон Пакта."""
    out = ['  <div class="acc" data-acc="">']
    for i, (title, short, lines) in enumerate(items, 1):
        body = "".join(f"          <p>{esc(x)}</p>\n" for x in lines if x)
        out.append(
            f'    <details class="acc__item reveal">\n'
            f'      <summary class="acc__head">\n'
            f'        <span class="acc__num">{i:02d}</span>\n'
            f'        <span class="acc__icon ico" data-ico="{icon}"></span>\n'
            f'        <span class="acc__titles"><span class="acc__title">{esc(title)}</span>'
            f'<span class="acc__short">{esc(short)}</span></span>\n'
            f'        <span class="acc__plus">+</span>\n'
            f'      </summary>\n'
            f'      <div class="acc__body">\n{body}      </div>\n'
            f'    </details>'
        )
    out.append("  </div>")
    return "\n".join(out) + "\n"


def rows(items):
    """items: [(слева, справа)] -> строки .moonrow (как список лун в Пакте)."""
    out = []
    for i, (left, right) in enumerate(items, 1):
        out.append(
            f'      <div class="moonrow"><span class="r"><span class="num">{i:02d}</span>'
            f'<span class="who">{esc(left)}</span></span>'
            f'<span class="val">{esc(right)}</span></div>'
        )
    return "\n".join(out) + "\n"


def bullets(items, cls="banlist"):
    lis = "".join(f"        <li>{esc(x)}</li>\n" for x in items)
    return f'      <ul class="{cls}">\n{lis}      </ul>\n'


def build_pages_json():
    data = json.load(io.open(RAW, encoding="utf-8"))
    assets = {f"img-{i:02d}.png": f"assets/img/img-{i:02d}.png" for i in range(1, 12)}
    pages = []
    for slug, nav, title, cover_title, sigil, up in PAGES:
        p = {
            "slug": slug,
            "title": title,
            "nav": nav,
            "sigil": sigil,
            "source": "Google Sites",
            "cover_uptitle": up,
            "cover_title": cover_title,
            "cover_image": "img-01.png",
        }
        if slug == "index":
            p.update({
                "hero_title_1": "ЯМИ",
                "hero_title_2": "ГИРИ",
                "hero_quote": "Отряд демонов-культистов, что несёт веру под руководством смотрящей высшей луны.",
                "hero_quote_author": "Культ Вечного Рая",
                "cover_image": "img-01.png",
            })
        pages.append(p)

    out = {
        "site": {
            "name": "Культ Вечного Рая",
            "short": "yamigiri",
            "domain": "yamigiri.bloodpact.su",
            "pages_url": "https://yamigiri.bloodpact.su/",
            "home_label": "ЯМИГИРИ",
            "lang": "ru",
            "description": "Ямигири — отряд Культа Вечного Рая",
        },
        "assets": assets,
        "pages": pages,
        "quotes": {
            "marquee": [
                {"text": "Путь в Рай нам дашь в конце служения нашего, в конце жизни людской.",
                 "author": "Молитва выездного служения"},
                {"text": "Присно молящиеся покой да счастие покой находят подле стоп Твоих.",
                 "author": "Молитва воскресного служения"},
                {"text": "Вечное блаженство, вечное цветение.",
                 "author": "Молитва служения"},
            ],
            "footer": {
                "text": "Во имя Господина, Прародителя, и все могучего мы сделаем всë.",
                "author": "Молитва воскресного служения",
            },
            "not_found": {
                "text": "Слава тебе, о великий культ вечного рая, прими наши молитвы.",
                "author": "Молитва выездного служения",
            },
        },
    }
    io.open(os.path.join(CONTENT, "pages.json"), "w", encoding="utf-8").write(
        json.dumps(out, ensure_ascii=False, indent=2) + "\n")
    print("content/pages.json записан")
    return data["pages"]


# --------------------------------------------------------------- фрагменты ---

def frag_index(d):
    main = d["Главная страница"]
    leaders = main["tables"]["Руководство отряда"]
    members = main["tables"]["Выдающиеся члены Культа"]
    tasks = main["blocks"][2:]

    out = ['<!-- Главная: отряд, задачи, руководство, выдающиеся члены -->\n']
    out.append('<section class="s" id="faction">\n')
    out.append(shead("01", "Отряд", "闇"))
    out.append(f'  <p class="lead">{esc(main["blocks"][0])}</p>\n')
    out.append('</section>\n\n<hr>\n\n')

    out.append('<section class="s" id="tasks">\n')
    out.append(shead("02", "Задачи отряда", "務"))
    out.append("  <ol>\n" + "".join(f"    <li>{esc(t)}</li>\n" for t in tasks) + "  </ol>\n")
    out.append('</section>\n\n<hr>\n\n')

    out.append('<section class="s" id="moons">\n')
    out.append(shead("03", "Руководство отряда", "月"))
    out.append('  <div class="moons">\n')
    for l in leaders:
        rank = l["rank"] if l["rank"] != "—" else "Должность"
        out.append(
            '    <div class="mooncol reveal">\n'
            f'      <h3>{esc(l["name"])}</h3>\n'
            f'      <p class="mooncol__foot">{esc(rank)} · {esc(l["role"])}</p>\n'
            '    </div>\n'
        )
    out.append("  </div>\n</section>\n\n<hr>\n\n")

    out.append('<section class="s" id="members">\n')
    out.append(shead("04", "Выдающиеся члены", "誉"))
    items = [(m["name"], m["role"], [
        f'Причина ухода: {m["left"]}',
        f'Заслуги: {m["merits"]}',
    ]) for m in members]
    out.append(acc(items, icon="medal"))
    out.append('</section>\n\n<hr>\n\n')

    out.append('<section class="s" id="codex">\n')
    out.append(shead("05", "Разделы устава", "典"))
    out.append('  <div class="chips">\n')
    for slug, nav, *_ in PAGES[1:]:
        out.append(f'    <a class="btn btn--ghost" href="{{{{page:{slug}}}}}"><span>{esc(nav)}</span></a>\n')
    out.append("  </div>\n</section>\n")
    return "".join(out)


def frag_ierarhiya(d):
    p = d["Внутренняя иерархия"]
    out = [f'<section class="s">\n  <p class="lead">{esc(p["note"])}</p>\n</section>\n\n']
    items = []
    for r in p["ranks"]:
        lines = [f'Полномочия: {r["powers"]}', f'Требования: {r["requirements"]}']
        for c in r.get("current", []):
            lines.append(f'{c["name"]} — ранг {c["rank"]}, предел {c["limit"]}, {c["discord"]}, {c["steam"]}')
        items.append((r["rank"].replace("❄️| ", ""), f'слоты: {r["slots"]}', lines))
    out.append(acc(items, icon="shield"))
    return "".join(out)


def frag_shramy(d):
    p = d["Шрамы"]
    out = ['<section class="s">\n', shead("01", "Шрамы членов культа", "傷")]
    items = [(f'{m["from"]} → {m["to"]}', m.get("title") or "ступень", m["steps"]) for m in p["members"]]
    out.append(acc(items, icon="skull"))
    out.append('</section>\n\n<hr>\n\n<section class="s">\n')
    out.append(shead("02", "Шрамы КМД отряда", "隊"))
    items = [(f'{m["from"]} → {m["to"]}', m.get("title") or "ступень", m["steps"]) for m in p["cmd"]]
    out.append(acc(items, icon="crown"))
    out.append('</section>\n\n<hr>\n\n<section class="s">\n')
    out.append(shead("03", "Кулдаун на повышение", "時"))
    out.append("      " + rows([(c["range"], c["days"]) for c in p["cooldowns"]]))
    out.append("</section>\n")
    return "".join(out)


def frag_lotosy(d):
    p = d["Лотосы"]
    out = ['<section class="s">\n', shead("01", "Начисления", "蓮")]
    gain = []
    for b in p["blocks"]:
        if b.startswith("Поощрение") or b in ("Получение Лотосов:", "Работа поощрений в системе:"):
            continue
        if " - " in b:
            left, right = b.split(" - ", 1)
            gain.append((left, right))
    out.append("      " + rows(gain))
    out.append('</section>\n\n<hr>\n\n<section class="s">\n')
    out.append(shead("02", "Степени поощрений", "賞"))
    items = [
        ("Поощрение Третьей Степени", "повышение на 1 ранг", ["Даёт повышение на один ранг."]),
        ("Поощрение Второй степени", "половина лотосов",
         ["Даёт половину лотосов от основной суммы для повышения нужного ранга. "
          "Пример: на Хофуму нужно 20 — с рекомендацией требование снижается вдвое."]),
        ("Поощрение Первой степени", "четверть лотосов",
         ["Даёт четверть лотосов для повышения нужного ранга. Пример: для Хобуры нужно 40, делите на 4."]),
    ]
    out.append(acc(items, icon="medal"))
    out.append('  <p class="note">Поощрения не складываются. После повышения ранга рекомендацию нужно получать заново.</p>\n')
    out.append('</section>\n\n<hr>\n\n<section class="s">\n')
    out.append(shead("03", "Лестница рангов", "階"))
    out.append("      " + rows([(f'{r["from"]} → {r["to"]}', r["kanji"]) for r in p["ranks"]]))
    out.append(f'  <p class="note">{esc(p["note"])}</p>\n')
    out.append("</section>\n")
    return "".join(out)


def frag_blagosloveniya(d):
    p = d["Благословения"]
    out = ['<section class="s">\n', shead("01", "За что выдают", "祝")]
    out.append(acc([(a["name"].strip("“”"), "задание", [a["cond"]]) for a in p["awards"]], icon="medal"))
    out.append(f'  <p class="note">{esc(p["note"])}</p>\n')
    out.append('</section>\n\n<hr>\n\n<section class="s">\n')
    out.append(shead("02", "На что тратить", "費"))
    out.append("      " + rows([(s.split(" - ", 1)[0], s.split(" - ", 1)[1]) for s in p["spend"]]))
    out.append("</section>\n")
    return "".join(out)


def frag_zhalovaniya(d):
    p = d["Жалования"]
    out = ['<section class="s">\n', shead("01", "Жалование по должностям", "俸")]
    out.append(f'  <p class="lead">{esc(p["intro"])}</p>\n')
    out.append("      " + rows([(h["rank"], h["salary"]) for h in p["hierarchy"]]))
    out.append(f'  <p class="note">{esc(p["blessings"])}</p>\n')
    out.append('</section>\n\n<hr>\n\n<section class="s">\n')
    out.append(shead("02", "Мероприятия", "祭"))
    out.append(bullets(p["events"]))
    out.append("</section>\n")
    return "".join(out)


def frag_meropriyatiya(d):
    p = d["Мероприятия Культа"]
    out = ['<section class="s">\n', shead("01", "Список событий", "祭")]
    out.append(acc([(m["name"], "", [m["text"]]) for m in p["items"]], icon="flame"))
    out.append("</section>\n")
    return "".join(out)


def frag_travy(d):
    p = d["Энциклопедия трав"]
    out = []
    for i, loc in enumerate(p["locations"], 1):
        out.append('<section class="s">\n')
        out.append(shead(f"{i:02d}", loc["place"], "草"))
        out.append("      " + rows([(h["name"], f'{h["rarity"]} · {h["count"]} шт · {h["price"]}')
                                    for h in loc["herbs"]]))
        out.append("</section>\n\n<hr>\n\n")
    out.append('<section class="s">\n')
    out.append(shead(f"{len(p['locations']) + 1:02d}", "Правила", "規"))
    out.append(f'  <p class="lead">{esc(p["note"])}</p>\n')
    out.append("</section>\n")
    return "".join(out)


def frag_molitvy(d):
    p = d["Проповеди и молитвы"]
    out = []
    for i, s in enumerate(p["sections"], 1):
        out.append('<section class="s">\n')
        out.append(shead(f"{i:02d}", s["title"], "祈"))
        for prayer in s["prayers"]:
            out.append(f'  <p class="lead">{esc(prayer)}</p>\n')
        out.append("</section>\n\n<hr>\n\n")
    return "".join(out).rstrip("\n<hr>\n\n")


def frag_otnosheniya(d):
    p = d["Взаимоотношения с отрядами"]
    out = []
    for i, g in enumerate(p["groups"], 1):
        out.append('<section class="s">\n')
        out.append(shead(f"{i:02d}", g["group"], "縁"))
        out.append("      " + rows([(it["name"], f'{it["value"]} · {it["state"]}') for it in g["items"]]))
        out.append("</section>\n\n<hr>\n\n")
    return "".join(out).rstrip("\n<hr>\n\n")


def frag_magiya(d):
    p = d["Магия крови"]
    out = ['<section class="s">\n', shead("01", "Способности", "血")]
    items = []
    for a in p["abilities"]:
        items.append((f'Клавиша {a["key"]}', a["area"],
                      [f'Урон: {a["damage"]}', f'Эффекты: {a["effects"]}']))
    out.append(acc(items, icon="drops"))
    out.append(f'  <p class="note">{esc(p["notice"])}</p>\n')
    out.append("</section>\n")
    return "".join(out)


BUILDERS = {
    "index": frag_index,
    "ierarhiya": frag_ierarhiya,
    "shramy": frag_shramy,
    "lotosy": frag_lotosy,
    "blagosloveniya": frag_blagosloveniya,
    "zhalovaniya": frag_zhalovaniya,
    "meropriyatiya": frag_meropriyatiya,
    "travy": frag_travy,
    "molitvy": frag_molitvy,
    "magiya-krovi": frag_magiya,
    "otnosheniya": frag_otnosheniya,
}


def main():
    repaint_css()
    patch_build()
    pages = build_pages_json()
    for slug, fn in BUILDERS.items():
        html = fn(pages)
        io.open(os.path.join(CONTENT, slug + ".html"), "w", encoding="utf-8").write(html + "\n")
        print(f"  content/{slug}.html  {len(html) // 1024} KB")


if __name__ == "__main__":
    main()
