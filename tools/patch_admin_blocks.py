# -*- coding: utf-8 -*-
"""Учит штатный конструктор блоков админки блокам сайта:
shead (шапка секции), acc (аккордеон), cards (луны), links (плитка ссылок).
Правки аддитивные: старые типы h2/p/list не меняются.
"""
import io
import sys

sys.stdout.reconfigure(encoding="utf-8")

PATH = r"C:\Dev\git\yamigiri-site\admin\index.html"
s = io.open(PATH, encoding="utf-8").read()
orig_len = len(s)


def insert_after(anchor, code, label):
    global s
    n = s.count(anchor)
    if n != 1:
        raise SystemExit(f"ЯКОРЬ НЕ НАЙДЕН ОДНОЗНАЧНО ({n}): {label}")
    s = s.replace(anchor, anchor + code, 1)
    print(f"  ok: {label}")


def insert_before(anchor, code, label):
    global s
    n = s.count(anchor)
    if n != 1:
        raise SystemExit(f"ЯКОРЬ НЕ НАЙДЕН ОДНОЗНАЧНО ({n}): {label}")
    s = s.replace(anchor, code + anchor, 1)
    print(f"  ok: {label}")


# ---------------------------------------------------------------- 1. парсер ---
insert_before(
    "function nodeToItem(el) {",
    'function nodeText(el) {\n'
    '  return el ? (el.textContent || "").trim() : "";\n'
    '}\n\n',
    "хелпер nodeText",
)

insert_after(
    '  const tag = el.tagName.toLowerCase();\n',
    '''  const cls = (el.className || "").toString();
  if (tag === "div" && /(^|\\s)shead(\\s|$)/.test(cls)) {
    return {
      type: "shead",
      num: nodeText(el.querySelector(".shead__num")),
      kanji: nodeText(el.querySelector(".shead__kanji")),
      title: nodeText(el.querySelector(".shead__title .t")) || nodeText(el.querySelector(".shead__title")),
    };
  }
  if (tag === "div" && /(^|\\s)acc(\\s|$)/.test(cls)) {
    const iconEl = el.querySelector(".acc__icon");
    return {
      type: "acc",
      icon: (iconEl && iconEl.dataset && iconEl.dataset.ico) || "moon",
      items: Array.from(el.querySelectorAll(":scope > details")).map(d => ({
        title: nodeText(d.querySelector(".acc__title")),
        short: nodeText(d.querySelector(".acc__short")),
        lines: Array.from(d.querySelectorAll(".acc__body > p")).map(p => p.innerHTML),
      })),
    };
  }
  if (tag === "div" && /(^|\\s)moons(\\s|$)/.test(cls)) {
    return {
      type: "cards",
      items: Array.from(el.querySelectorAll(":scope > div")).map(c => ({
        name: nodeText(c.querySelector("h3")),
        sub: nodeText(c.querySelector(".mooncol__foot")),
      })),
    };
  }
  if (tag === "div" && /(^|\\s)chips(\\s|$)/.test(cls)) {
    return {
      type: "links",
      items: Array.from(el.querySelectorAll(":scope > a")).map(a => ({
        label: nodeText(a),
        href: a.getAttribute("href") || "",
        cls: a.className || "btn btn--ghost",
      })),
    };
  }
''',
    "парсер: shead/acc/cards/links",
)

# ------------------------------------------------------------ 2. сериализатор ---
insert_after(
    "const inner = (sec.items || []).map(it => {\n",
    '''          if (it.type === "shead") {
            return '  <div class="shead">\\n' +
              '    <span class="shead__kanji">' + (it.kanji || "") + '</span>\\n' +
              '    <div class="shead__top"><span class="shead__num">' + (it.num || "") +
              '</span><span class="shead__line"></span></div>\\n' +
              '    <h2 class="shead__title"><span class="mask"><span class="t">' + (it.title || "") +
              '</span></span></h2>\\n' +
              '  </div>';
          }
          if (it.type === "acc") {
            const rows = (it.items || []).map((a, i) =>
              '    <details class="acc__item reveal">\\n' +
              '      <summary class="acc__head">\\n' +
              '        <span class="acc__num">' + String(i + 1).padStart(2, "0") + '</span>\\n' +
              '        <span class="acc__icon ico" data-ico="' + (it.icon || "moon") + '"></span>\\n' +
              '        <span class="acc__titles"><span class="acc__title">' + (a.title || "") +
              '</span><span class="acc__short">' + (a.short || "") + '</span></span>\\n' +
              '        <span class="acc__plus">+</span>\\n' +
              '      </summary>\\n' +
              '      <div class="acc__body">\\n' +
              (a.lines || []).map(l => "        <p>" + l + "</p>").join("\\n") + "\\n" +
              '      </div>\\n' +
              '    </details>').join("\\n");
            return '  <div class="acc" data-acc="">\\n' + rows + "\\n  </div>";
          }
          if (it.type === "cards") {
            const rows = (it.items || []).map(c =>
              '    <div class="mooncol reveal">\\n' +
              '      <h3>' + (c.name || "") + '</h3>\\n' +
              '      <p class="mooncol__foot">' + (c.sub || "") + '</p>\\n' +
              '    </div>').join("\\n");
            return '  <div class="moons">\\n' + rows + "\\n  </div>";
          }
          if (it.type === "links") {
            const rows = (it.items || []).map(a =>
              '    <a class="' + (a.cls || "btn btn--ghost") + '" href="' + (a.href || "#") +
              '"><span>' + (a.label || "") + '</span></a>').join("\\n");
            return '  <div class="chips">\\n' + rows + "\\n  </div>";
          }
''',
    "сериализатор: shead/acc/cards/links",
)

# ------------------------------------------------------------------ 3. UI ---
insert_after(
    'function renderSectionItem(slug, si, ii, it) {\n  const div = document.createElement("div");\n  div.className = "pair";\n',
    '''  const toolbar = `
      <div class="item-toolbar">
        <button class="ghost mini" data-act="item-up" data-slug="${slug}" data-si="${si}" data-ii="${ii}">↑</button>
        <button class="ghost mini" data-act="item-down" data-slug="${slug}" data-si="${si}" data-ii="${ii}">↓</button>
        <button class="ghost mini" data-act="item-duplicate" data-slug="${slug}" data-si="${si}" data-ii="${ii}">Копировать</button>
        <button class="ghost mini" data-act="del-item" data-slug="${slug}" data-si="${si}" data-ii="${ii}">✕ Удалить блок</button>
      </div>`;

  if (it.type === "shead") {
    div.innerHTML = `
      <div class="row">
        <div style="flex:0 0 80px"><label>№</label>
          <input type="text" data-item-field="num" data-slug="${slug}" data-si="${si}" data-ii="${ii}" value="${escapeAttr(it.num || "")}"></div>
        <div style="flex:0 0 80px"><label>Канзи</label>
          <input type="text" data-item-field="kanji" data-slug="${slug}" data-si="${si}" data-ii="${ii}" value="${escapeAttr(it.kanji || "")}"></div>
        <div style="flex:2 1 200px"><label>Заголовок секции</label>
          <input type="text" data-item-field="title" data-slug="${slug}" data-si="${si}" data-ii="${ii}" value="${escapeAttr(it.title || "")}"></div>
      </div>` + toolbar;
    return div;
  }

  if (it.type === "acc") {
    const rows = (it.items || []).map((a, ai) => `
      <div class="pair" style="border-left:2px solid var(--red);padding-left:10px;margin:8px 0">
        <div class="row">
          <div style="flex:2 1 160px"><label>Заголовок</label>
            <input type="text" data-nested="${slug}.${si}.${ii}.${ai}" data-nested-key="title" value="${escapeAttr(a.title || "")}"></div>
          <div style="flex:1 1 120px"><label>Подпись</label>
            <input type="text" data-nested="${slug}.${si}.${ii}.${ai}" data-nested-key="short" value="${escapeAttr(a.short || "")}"></div>
          <div style="flex:0 0 40px"><label>&nbsp;</label>
            <button class="ghost mini" data-act="acc-del" data-slug="${slug}" data-si="${si}" data-ii="${ii}" data-ai="${ai}">✕</button></div>
        </div>
        ${(a.lines || []).map((line, li) => `
          <div class="row">
            <div style="flex:1 1 240px"><label>строка ${li + 1}</label>
              <textarea data-nested-line="${slug}.${si}.${ii}.${ai}.${li}" style="min-height:52px">${escapeHtml(line)}</textarea></div>
            <div style="flex:0 0 40px"><label>&nbsp;</label>
              <button class="ghost mini" data-act="acc-line-del" data-slug="${slug}" data-si="${si}" data-ii="${ii}" data-ai="${ai}" data-li="${li}">✕</button></div>
          </div>`).join("")}
        <button class="ghost mini" data-act="acc-line-add" data-slug="${slug}" data-si="${si}" data-ii="${ii}" data-ai="${ai}">+ строка</button>
      </div>`).join("");
    div.innerHTML = `<label>Аккордеон (${(it.items || []).length} элем.)</label>` + rows +
      `<button class="ghost mini" data-act="acc-add" data-slug="${slug}" data-si="${si}" data-ii="${ii}">+ элемент</button>` + toolbar;
    return div;
  }

  if (it.type === "cards") {
    const rows = (it.items || []).map((c, ci) => `
      <div class="row">
        <div style="flex:1 1 160px"><label>Имя</label>
          <input type="text" data-nested="${slug}.${si}.${ii}.${ci}" data-nested-key="name" value="${escapeAttr(c.name || "")}"></div>
        <div style="flex:1 1 160px"><label>Подпись</label>
          <input type="text" data-nested="${slug}.${si}.${ii}.${ci}" data-nested-key="sub" value="${escapeAttr(c.sub || "")}"></div>
        <div style="flex:0 0 40px"><label>&nbsp;</label>
          <button class="ghost mini" data-act="card-del" data-slug="${slug}" data-si="${si}" data-ii="${ii}" data-ci="${ci}">✕</button></div>
      </div>`).join("");
    div.innerHTML = `<label>Карточки</label>` + rows +
      `<button class="ghost mini" data-act="card-add" data-slug="${slug}" data-si="${si}" data-ii="${ii}">+ карточка</button>` + toolbar;
    return div;
  }

  if (it.type === "links") {
    const rows = (it.items || []).map((a, li) => `
      <div class="row">
        <div style="flex:1 1 150px"><label>Подпись</label>
          <input type="text" data-nested="${slug}.${si}.${ii}.${li}" data-nested-key="label" value="${escapeAttr(a.label || "")}"></div>
        <div style="flex:1 1 180px"><label>Ссылка</label>
          <input type="text" data-nested="${slug}.${si}.${ii}.${li}" data-nested-key="href" value="${escapeAttr(a.href || "")}"></div>
        <div style="flex:0 0 40px"><label>&nbsp;</label>
          <button class="ghost mini" data-act="link-del" data-slug="${slug}" data-si="${si}" data-ii="${ii}" data-li="${li}">✕</button></div>
      </div>`).join("");
    div.innerHTML = `<label>Ссылки</label>` + rows +
      `<button class="ghost mini" data-act="link-add" data-slug="${slug}" data-si="${si}" data-ii="${ii}">+ ссылка</button>` + toolbar;
    return div;
  }

''',
    "UI блоков",
)

# -------------------------------------------------- 4. кнопки добавления ---
insert_after(
    '<button class="ghost mini" data-act="add-list" data-slug="${slug}" data-si="${si}">+ Список пунктов</button>\n',
    '''        <button class="ghost mini" data-act="add-shead" data-slug="${slug}" data-si="${si}">+ Шапка секции</button>
        <button class="ghost mini" data-act="add-acc" data-slug="${slug}" data-si="${si}">+ Аккордеон</button>
        <button class="ghost mini" data-act="add-cards" data-slug="${slug}" data-si="${si}">+ Карточки</button>
        <button class="ghost mini" data-act="add-links" data-slug="${slug}" data-si="${si}">+ Ссылки</button>
''',
    "кнопки добавления",
)

# ------------------------------------------------------- 5. обработчики ---
insert_before(
    '    } else if (act === "del-item") {',
    '''    } else if (act === "add-shead") {
      sections[si].items = sections[si].items || [];
      sections[si].items.unshift({ type: "shead", num: "01", kanji: "章", title: "Заголовок секции" });
    } else if (act === "add-acc") {
      sections[si].items = sections[si].items || [];
      sections[si].items.push({ type: "acc", icon: "moon", items: [{ title: "Новый элемент", short: "", lines: ["Описание"] }] });
    } else if (act === "add-cards") {
      sections[si].items = sections[si].items || [];
      sections[si].items.push({ type: "cards", items: [{ name: "Имя", sub: "Подпись" }] });
    } else if (act === "add-links") {
      sections[si].items = sections[si].items || [];
      sections[si].items.push({ type: "links", items: [{ label: "Раздел", href: "#", cls: "btn btn--ghost" }] });
    } else if (act === "acc-add") {
      sections[si].items[ii].items.push({ title: "Новый элемент", short: "", lines: ["Описание"] });
    } else if (act === "acc-del") {
      sections[si].items[ii].items.splice(+actBtn.dataset.ai, 1);
    } else if (act === "acc-line-add") {
      sections[si].items[ii].items[+actBtn.dataset.ai].lines.push("Строка");
    } else if (act === "acc-line-del") {
      sections[si].items[ii].items[+actBtn.dataset.ai].lines.splice(+actBtn.dataset.li, 1);
    } else if (act === "card-add") {
      sections[si].items[ii].items.push({ name: "Имя", sub: "Подпись" });
    } else if (act === "card-del") {
      sections[si].items[ii].items.splice(+actBtn.dataset.ci, 1);
    } else if (act === "link-add") {
      sections[si].items[ii].items.push({ label: "Раздел", href: "#", cls: "btn btn--ghost" });
    } else if (act === "link-del") {
      sections[si].items[ii].items.splice(+actBtn.dataset.li, 1);
''',
    "обработчики действий",
)

# ------------------------------------------- 6. поля вложенных элементов ---
insert_after(
    '''  if (el.dataset.itemField) {
    const slug = el.dataset.slug;
    const si = +el.dataset.si;
    const ii = +el.dataset.ii;
    const field = el.dataset.itemField;
    const sections = parseHtmlSections(state.models[slug].html || "");
    if (sections[si] && sections[si].items && sections[si].items[ii]) {
      sections[si].items[ii][field] = el.value;
      state.models[slug].html = serializeHtmlSections(sections);
      markDirty(slug);
    }
    return;
  }
''',
    '''
  if (el.dataset.nested) {
    const [ns, nsi, nii, nidx] = el.dataset.nested.split(".");
    const key = el.dataset.nestedKey || "";
    const secs = parseHtmlSections(state.models[ns].html || "");
    const it2 = secs[+nsi] && secs[+nsi].items && secs[+nsi].items[+nii];
    if (it2 && it2.items && it2.items[+nidx] && key) {
      it2.items[+nidx][key] = el.value;
      state.models[ns].html = serializeHtmlSections(secs);
      markDirty(ns);
    }
    return;
  }

  if (el.dataset.nestedLine) {
    const [ns, nsi, nii, nidx, nli] = el.dataset.nestedLine.split(".");
    const secs = parseHtmlSections(state.models[ns].html || "");
    const it2 = secs[+nsi] && secs[+nsi].items && secs[+nsi].items[+nii];
    if (it2 && it2.items && it2.items[+nidx] && it2.items[+nidx].lines) {
      it2.items[+nidx].lines[+nli] = el.value;
      state.models[ns].html = serializeHtmlSections(secs);
      markDirty(ns);
    }
    return;
  }
''',
    "поля вложенных элементов",
)

io.open(PATH, "w", encoding="utf-8").write(s)
print(f"\nадминка: {orig_len // 1024} KB -> {len(s) // 1024} KB")
