# -*- coding: utf-8 -*-
"""Подключает сгенерированную морозную текстуру как ледяную корку."""
import glob
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")

ROOT = r"C:\Dev\git\yamigiri-site"
IMG_DIR = os.path.join(ROOT, "assets", "img")

# ищем сгенерированный файл
candidates = []
for ext in ("png", "jpg", "webp", "gif"):
    candidates += glob.glob(os.path.join(IMG_DIR, "frost*." + ext))
if not candidates:
    raise SystemExit("текстура frost.* не найдена — сначала генерация")

path = sorted(candidates, key=os.path.getmtime)[-1]
name = os.path.basename(path)
size_kb = os.path.getsize(path) // 1024
print(f"текстура: {name} ({size_kb} KB)")

CSS_PATH = os.path.join(ROOT, "content", "theme.css")
css = io.open(CSS_PATH, encoding="utf-8").read()

NEW_BEFORE = f"""/* корка: настоящая морозная текстура + грани (blend screen убирает чёрный фон) */
.frost::before{{
  content: "";
  position: absolute;
  inset: -6%;
  pointer-events: none;
  opacity: 0;
  transform: scale(1.06);
  background-image:
    url("../assets/img/{name}"),
    url("../assets/img/{name}"),
    repeating-conic-gradient(from 0deg at 50% 50%,
      rgba(255,255,255,.10) 0deg .7deg,
      rgba(255,255,255,0) .7deg 6deg);
  background-size: 118% 118%, 62% 62%, 100% 100%;
  background-position: center center, 30% 70%, center center;
  background-repeat: no-repeat, no-repeat, no-repeat;
  mix-blend-mode: screen;
  -webkit-mask-image: radial-gradient(circle at 50% 50%, transparent 24%, #000 72%);
  mask-image: radial-gradient(circle at 50% 50%, transparent 24%, #000 72%);
  transition: opacity .85s cubic-bezier(.3,.05,.2,1),
              transform 1.1s cubic-bezier(.3,.05,.2,1);
}}"""

css = re.sub(r"/\* корка: [^\n]*\n\.frost::before\{.*?\n\}", NEW_BEFORE, css, count=1, flags=re.S)

# корку делаем плотнее: это уже настоящий лёд, а не линии
css = css.replace("html.leaving .frost::before{ opacity: .62; transform: scale(1); }",
                  "html.leaving .frost::before{ opacity: .9; transform: scale(1); }")
css = css.replace("html.from-nav .frost::before{ opacity: .62; transform: scale(1); transition: none; }",
                  "html.from-nav .frost::before{ opacity: .9; transform: scale(1); transition: none; }")

io.open(CSS_PATH, "w", encoding="utf-8").write(css)
print("theme.css: корка из текстуры")
