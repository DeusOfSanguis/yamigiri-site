#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Разовая конвертация: старые компонентные фрагменты -> чистая семантическая
разметка текста. Взята только текстовая структура: заголовки, абзацы, списки,
цитаты, ссылки. Старые классы-компоненты (shead, acc, moons, moonrow, mask)
убраны. Запуск: python3 tools/to_text.py (деструктивно, из backed-up содержимого).
"""
import os
import re
import sys
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONTENT = os.path.join(ROOT, "content")

VOID = {"hr", "br", "img", "meta", "link", "input"}


class Node:
    def __init__(self, tag, attrs, parent):
        self.tag = tag
        self.attrs = dict(attrs)
        self.parent = parent
        self.children = []

    def cls(self):
        return (self.attrs.get("class") or "").split()

    def text(self):
        out = []
        for c in self.children:
            if isinstance(c, str):
                out.append(c)
            else:
                out.append(c.text())
        return re.sub(r"\s+", " ", "".join(out)).strip()

    def find(self, cls):
        for c in self.children:
            if not isinstance(c, str):
                if cls in c.cls():
                    return c
                found = c.find(cls)
                if found is not None:
                    return found
        return None


class Builder(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("#root", {}, None)
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs, self.stack[-1])
        self.stack[-1].children.append(node)
        if tag not in VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.stack[-1].children.append(Node(tag, attrs, self.stack[-1]))

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                return

    def handle_data(self, data):
        self.stack[-1].children.append(data)

    def handle_comment(self, data):
        self.stack[-1].children.append("<!--" + data + "-->")


def attrs_str(node, extra_cls=None):
    parts = []
    for k, v in node.attrs.items():
        if k == "class" and extra_cls:
            v = extra_cls
        parts.append(f' {k}="{v}"')
    return "".join(parts)


def render_children(node, out):
    for c in node.children:
        if isinstance(c, str):
            if c.strip() or "<!--" in c:
                out.append(c.strip() if not c.startswith("<!--") else c)
            continue
        render(c, out)


def render(node, out):
    tag, cls = node.tag, node.cls()

    if tag == "#root":
        render_children(node, out)
        return

    if "shead" in cls:
        num = node.find("shead__num")
        kanji = node.find("shead__kanji")
        title = node.find("shead__title")
        meta = []
        if kanji is not None and kanji.text():
            meta.append(f'<span class="h-kanji">{kanji.text()}</span>')
        if num is not None and num.text():
            meta.append(f'<span class="h-num">{num.text()}</span>')
        if meta:
            out.append('<p class="h-meta">' + "".join(meta) + "</p>")
        if title is not None and title.text():
            out.append(f"<h2>{title.text()}</h2>")
        return

    if "moonrow" in cls:
        r = node.find("r")
        num = r.find("num") if r else None
        who = r.find("who") if r else None
        val = node.find("val")
        parts = []
        if num is not None and num.text():
            parts.append(f'<i class="kv-num">{num.text()}</i>')
        if who is not None and who.text():
            parts.append(f"<b>{who.text()}</b>")
        if val is not None and val.text():
            parts.append(f'<span class="kv-val">{val.text()}</span>')
        out.append("<p class=\"kv\">" + "".join(parts) + "</p>")
        return

    if "acc" in cls:
        for item in node.children:
            if isinstance(item, str) or item.tag != "details":
                continue
            head = item.find("acc__head")
            body = item.find("acc__body")
            num = head.find("acc__num") if head else None
            title = head.find("acc__title") if head else None
            short = head.find("acc__short") if head else None
            num_html = (
                f'<span class="h-num">{num.text()}</span>'
                if num is not None and num.text() else ""
            )
            if title is not None and title.text():
                out.append(f"<h3>{num_html}{title.text()}</h3>")
            if short is not None and short.text():
                out.append(f'<p class="h-sub">{short.text()}</p>')
            if body is not None:
                render_children(body, out)
        return

    if "moons" in cls:
        for card in node.children:
            if isinstance(card, str) or card.tag != "div":
                continue
            h = card.find("h3")
            foot = card.find("mooncol__foot")
            if h is not None and h.text():
                out.append(f"<h3>{h.text()}</h3>")
            if foot is not None and foot.text():
                out.append(f"<p>{foot.text()}</p>")
        return

    if "chips" in cls:
        out.append('<p class="chips">')
        for link in node.children:
            if isinstance(link, str) or link.tag != "a":
                continue
            out.append(
                f'<a{attrs_str(link)}>{link.text()}</a>'
            )
        out.append("</p>")
        return

    if tag == "section":
        ident = node.attrs.get("id")
        ident_html = f' id="{ident}"' if ident else ""
        out.append(f"<section{ident_html}>")
        render_children(node, out)
        out.append("</section>")
        return

    if tag == "p":
        if "lead" in cls:
            out.append(f'<p class="lead">{node.text()}</p>')
        elif "note" in cls:
            variant = next((v for v in cls if v.startswith("note--")), "")
            cls_html = "note " + variant if variant else "note"
            out.append(f'<blockquote class="{cls_html}">{node.text()}</blockquote>')
        elif cls:
            out.append(f'<p class="{" ".join(cls)}">{node.text()}</p>')
        else:
            out.append(f"<p>{node.text()}</p>")
        return

    if tag in ("ul", "ol"):
        items = [c for c in node.children if not isinstance(c, str) and c.tag == "li"]
        lis = []
        for li in items:
            if li.children and not isinstance(li.children[0], str):
                inner = render_inline(li)
            else:
                inner = li.text()
            lis.append(f"<li>{inner}</li>")
        ol = "ol" if tag == "ol" else "ul"
        cls_html = f' class="{" ".join(cls)}"' if cls else ""
        out.append(f"<{ol}{cls_html}>\n" + "\n".join(lis) + f"\n</{ol}>")
        return

    if tag in ("h2", "h3", "h4"):
        out.append(f"<{tag}>{node.text()}</{tag}>")
        return

    if tag == "hr":
        out.append("<hr>")
        return

    if tag == "a":
        out.append(f"<a{attrs_str(node)}>{node.text()}</a>")
        return

    if tag == "span" or tag == "div":
        render_children(node, out)
        return

    # неизвестный тег — оставляем как есть
    out.append(f"<{tag}{attrs_str(node)}>")
    render_children(node, out)
    out.append(f"</{tag}>")


def render_inline(node):
    parts = []
    for c in node.children:
        if isinstance(c, str):
            parts.append(c)
        else:
            if c.tag == "a":
                parts.append(f"<a{attrs_str(c)}>{c.text()}</a>")
            elif c.tag in ("b", "strong"):
                parts.append(f"<b>{c.text()}</b>")
            elif c.tag in ("i", "em"):
                parts.append(f"<i>{c.text()}</i>")
            elif c.tag in ("u", "span"):
                parts.append(c.text())
            else:
                parts.append(c.text())
    return re.sub(r"\s+", " ", "".join(parts)).strip()


def convert(slug):
    path = os.path.join(CONTENT, slug + ".html")
    with open(path, encoding="utf-8") as f:
        src = f.read()
    builder = Builder()
    builder.feed(src)
    out = []
    render(builder.root, out)
    text = "\n\n".join(x for x in out if x.strip()).strip() + "\n"
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print(f"  {slug}.html: {len(src)} -> {len(text)} байтов")


def main():
    slugs = sys.argv[1:]
    if not slugs:
        slugs = sorted(
            f[:-5] for f in os.listdir(CONTENT)
            if f.endswith(".html") and not f.startswith(".")
        )
    for slug in slugs:
        convert(slug)


if __name__ == "__main__":
    main()
