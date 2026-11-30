# -*- coding: utf-8 -*-
"""Настройка скопированной админки под Ямигири: репозиторий и вкладки."""
import io
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")

PATH = r"C:\Dev\git\yamigiri-site\admin\index.html"
s = io.open(PATH, encoding="utf-8").read()

# 1) репозиторий
s = s.replace('repo: "bloodpact-site"', 'repo: "yamigiri-site"')
s = s.replace('"https://github.com/DeusOfSanguis/bloodpact-site/actions"',
              '"https://github.com/DeusOfSanguis/yamigiri-site/actions"')
s = s.replace("<title>Админка — Пакт крови</title>", "<title>Админка — Культ Вечного Рая</title>")

# 2) убираем чужие вкладки (кланы/рейтинги) — в Ямигири их нет
for tab in ("squads", "ranking"):
    s = re.sub(r'\s*<button[^>]*data-tab="' + tab + r'"[^>]*>.*?</button>', "", s, flags=re.S)
    s = re.sub(r'\s*<section[^>]*id="tab-' + tab + r'"[^>]*>.*?</section>', "", s, flags=re.S)

# 3) в конфиге оставляем только реальные файлы
s = s.replace('    squads: "content/data/squads.json",\n', "")
s = s.replace('    ranking: "content/data/ranking.json",\n', "")

# 4) палитра админки: кровь -> лёд
PALETTE = {
    "--bg: #090607;": "--bg: #050c18;",
    "--panel: #130d10;": "--panel: #0a1a2a;",
    "--panel2: #1b1216;": "--panel2: #0c2234;",
    "--panel3: #22161b;": "--panel3: #10293e;",
    "--text: #ede4d6;": "--text: #e0f0f8;",
    "--muted: #9b8f84;": "--muted: #8ab0c2;",
    "--red: #b81e2c;": "--red: #3ab4e0;",
    "--red2: #e3313f;": "--red2: #5ac8e8;",
}
for old, new in PALETTE.items():
    s = s.replace(old, new)
s = re.sub(r"rgba\(\s*211,\s*19,\s*42", "rgba(58,180,224", s)
s = re.sub(r"rgba\(\s*237,\s*228,\s*214", "rgba(224,240,248", s)

# второй :root (переопределяет первый) — тоже в лёд
SECOND_ROOT = """--bg:#080607; --panel:#120d10; --panel2:#191216; --panel3:#20171b;
    --line:rgba(224,240,248,.13); --text:#f1e9df; --muted:#a89a90;
    --red:#a91d2a; --red2:#e33b49; --gold:#d8bc52;"""
SECOND_ROOT_ICE = """--bg:#050c18; --panel:#0a1a2a; --panel2:#0c2234; --panel3:#10293e;
    --line:rgba(224,240,248,.13); --text:#e0f0f8; --muted:#8ab0c2;
    --red:#3ab4e0; --red2:#5ac8e8; --gold:#d8bc52;"""
s = s.replace(SECOND_ROOT, SECOND_ROOT_ICE)

# 5) тексты про Пакт
s = s.replace("name=bloodpact-admin", "name=yamigiri-admin")
s = s.replace("только DeusOfSanguis/bloodpact-site", "только DeusOfSanguis/yamigiri-site")
s = s.replace("bloodpact.su не меняется", "yamigiri.bloodpact.su не меняется")
s = s.replace("обновится на bloodpact.su", "обновится на yamigiri.bloodpact.su")

# 6) скрываем чужие блоки (кланы/рейтинги) — в Ямигири их нет
HIDE = """
<script>
/* Ямигири: в этом сайте нет кланов и рейтингов — прячем их карточки. */
(function () {
  var hide = ["Схема кланов", "Редактор кланов", "Личный рейтинг", "Рейтинг Кланов"];
  function run() {
    document.querySelectorAll("section.card").forEach(function (card) {
      var h = card.querySelector("h2");
      if (!h) return;
      var text = h.textContent || "";
      if (hide.some(function (t) { return text.indexOf(t) >= 0; })) card.style.display = "none";
    });
  }
  document.addEventListener("DOMContentLoaded", run);
  setTimeout(run, 600);
})();
</script>
</body>"""
if "Ямигири: в этом сайте нет кланов" not in s:
    s = s.replace("</body>", HIDE, 1)

io.open(PATH, "w", encoding="utf-8").write(s)

print("админка настроена")
print("  вкладки:", sorted(set(re.findall(r'data-tab="([a-z-]+)"', s))))
print("  репозиторий:", "yamigiri-site" in s)
