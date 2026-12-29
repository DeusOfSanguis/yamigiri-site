# tools/temple — сборка храма

`build_scene.py` — процедурный генератор glTF 2.0 (Python, без Blender/Node).
Им собраны `content/temple/room.glb`, `props.glb`, `manifest.json` и `credits.json`.

```sh
python3 tools/temple/build_scene.py --cache /path/to/cache
# или просто: python3 tools/temple/build_scene.py (скачает текстуры в tools/temple/cache)
```

Текстуры Poly Haven (`old_wooden_floor_02`, `old_planks_02`, CC0) скачиваются
в кэш и встраиваются в GLB; сырые файлы в репозиторий не входят
(`tools/temple/cache/` в `.gitignore`). Для roughness собирается упакованный
RGB PNG (G = roughness, B = 0) для `metallicRoughnessTexture`;
`pack_roughness_png(path, gain)` умеет усилить roughness (для planks `gain=1.5`
→ ≈1.0, столешница/потолок матовые — этап 8).

## Узлы и данные

- `room.glb`: `Floor`, `Wall_Left/Right/North/South`, `Ceiling`, `Beams`,
  `Door_South`, `Shoji` (`ShojiFrame`, `ShojiPaper`), `WindowSky`, `WindowMoon`,
  `WindowTrees`, `WindowFrame`, `Table`, `Archive_Shelves`, `Right_Shelves`,
  `Altar`, `LotusBase`, `IceLotus` (`LotusOuter`, `LotusInner`, `LotusCore`),
  `Decor` (декоративные книги/травы/склянки — не интерактивные),
  `ShadowBlobs` (контактные тени, этап 8), `LIGHT_lotus`, скрытые прокси `COL_*`.
  - Этап 8: `Wall_North` — плита с круглым проёмом (`MeshBuilder.add_holed_wall`,
    32 сегмента, лицевая/тыльная сторона + внутренняя боковина), чтобы свет луны
    шёл только сквозь окно; `Ceiling` — материал `ceiling_planks` (Old Planks 02
    с тёплым тинтом `[0.62,0.50,0.40]`), `Wall_*` — `wall_dark #35455e`.
  - Окно: кольцо (0.12), ступица r 0.18, 8 коротких спиц, кроны деревьев
    кластерами 0.12–0.18 м; `WindowSky` — градиент `sky_grad` (светлее у луны,
    UV 0.34/0.71), `WindowMoon`/`WindowTrees` без изменений имён.
  - Сёдзи (`SHOJI_PANELS`): left z=−5.0 (w 2.4) и z=5.75 (w 1.7); right z=−5.85
    (w 1.7) и z=5.75 (w 1.7) — в свободных зонах стен, без пересечения стеллажей;
    бумага с `unit_uv=True` под `em_shoji`.
  - `ShadowBlobs` (`shadow_blob`, `baseColorTexture` = `blob` RGBA, `alphaMode:
    BLEND`): мягкие чёрные «кляксы» на 1–4 мм над полом/опорами — под фонарями,
    столом, стендом реестра, алтарями и под активными предметами на опорах.
  - Плоские AABB мебели (`Table`, `Archive_Shelves`, `Right_Shelves`, `Altar`,
    `LotusBase`) записываются в `SURFACES` через `add_solid()` и используются
    в проверке пересечений.
- `props.glb`: `Item_<slug>` для всех 11 глав + `Item_registry`, у каждого
  якорь `DOC_<slug>` / `DOC_registry`.
  - `index`: `Cover` (верхняя крышка, pivot на корешке; дети `CoverTrim`,
    `CoverLabel`, `CoverSeal`), `BackCover` (низ + корешок), `Spine`,
    `SpineBands`, `Pages`, `Ribbon`.
  - закрытые книги (`shramy`, `lotosy`, `zhalovaniya`, `travy`,
    `magiya-krovi`): `Cover_<slug>` (верхняя крышка, pivot на корешке; дети
    `Trim_<slug>`, `Label_<slug>` / `Seal_<slug>`), `BackCover_<slug>`,
    `SpineBands_<slug>`, `Pages_<slug>`, `Ribbon_<slug>`.
  - свитки (`ierarhiya`, `blagosloveniya`, `otnosheniya`, `molitvy`):
    `Paper_<slug>` (дети `Seal_*` / `Emblems_*` / `Center_*` / `Ribbon_*`),
    `RollTop_<slug>` и `RollBottom_<slug>` (дети `EndsTop_<slug>` /
    `EndsBottom_<slug>` — золотые наконечники). У `molitvy` имена полотна и
    валиков без суффикса: `Paper`, `RollTop`, `RollBottom`.
  - лист на доске `meropriyatiya`: `Board_meropriyatiya`,
    `Sheet_meropriyatiya`, `Seals_meropriyatiya`.
  - фонари `Lantern_1..3` (`LanternFrame_*`, `LanternPaper_*`,
    `LIGHT_lantern_*`). Этап 8: `LIGHT_lantern_*` — в верхней крышке
    `(0, 1.18, 0)` (было `(0, 0.55, 0)`), бумага `unit_uv=True` под
    `em_lantern` (тёплый градиент к центру панели).
  - материалы этапа 8: `book_label`/`book_seal`/`book_ribbon` с тёплым
    emissive-акцентом (`#FFBD74` 0.30/0.25/0.10); `lantern_paper` —
    `emissiveTexture` `em_lantern`, `emissiveFactor [1,1,1]`; текстуры
    `em_shoji`, `em_lotus` — градиентные emissive-карты.
  - посадка предметов (этап 8): трансляции узлов `Item_*` задаются `ITEM_POS`
    от опорных плоскостей `TABLE_TOP=0.73`, `PEDESTAL_TOP=0.945`,
    `PODIUM_TOP=0.93`, `LECTERN_TOP=0.54`, `REGISTRY_TOP=1.03` (низ предмета =
    верх опоры); якорь `DOC_index` — на 0.15 м выше книги (manifest `0.88`).
    `ierarhiya` сдвинут на +0.06 по X (не врезается в стеллаж);
    `meropriyatiya` — доска/лист/печати перед тонким щитом (`x 4.45..4.51`);
    у `blagosloveniya` добавлена `Seal_blagosloveniya`.
- `manifest.json`: размеры комнаты, старт, FOV, три контрольных кадра
  (`door`, `altar`, `book`), 11 документов (`slug`, `title`, `anchor`,
  `itemNode`, `object`, `approach`, `kind`: `book` / `scroll` / `sheet`),
  реестр (anchor, itemNode, object, approach `[1.9, 5.9]`), фонари,
  12 коллайдеров (`min`/`max` по XZ), радиус 0.28 м, `music` (файл `music.mp3`,
  название, автор, источник, лицензия CC BY 4.0, изменения). Точки подхода
  документов и реестра — для автоподхода A* (сетка 0.2 м, этап 4);
  `kind` — вид писания для анимации осмотра (этап 5) и оформления
  DOM-читалки (`build.py` кладёт его в `window.YG.kinds`).
- `content/temple/credits.json` (пишется `build_scene.py`, читается `build.py`
  в `window.YG.credits`): модели (процедурные, CC0), текстуры Poly Haven
  (CC0), `audio` — «Eastern Thought» Kevin MacLeod (incompetech.com),
  CC BY 4.0, ссылки на трек и лицензию, без изменений файла (loop, 15 %),
  библиотеки (three.js 0.187.0, MIT). В интерфейсе — диалог «Авторы».
- `content/temple/music.mp3` — оригинальный MP3 с incompetech.com
  (10 477 322 байт, SHA-256 `5daab860…552d`), CC BY 4.0; грузится только по
  кнопке «Включить музыку» (`preload="none"`, `loop`, громкость 15 %).
  В быстром режиме чтения и в каталоге не запрашивается.
- Старый рендер (`legacy.js`) и временный `?preview=temple` удалены на
  этапе 6: «Войти в храм» открывает эту сцену по `/?mode=temple`.
- Декоративные корешки (`decor_*` в `build_room`) приглушены на этапе 6;
  `content/entry-room.jpg` — статичное превью входа (кадр из стартовой точки,
  1920×1080), `build.py` кладёт его в `assets/entry-<hash8>.jpg` и отдаёт
  только на ПК-главной.

## Анимации осмотра (этап 5, `content/temple/main.js`)

- `book`: `Item_<slug>` сдвигается к читателю (на 7 см по горизонтали + 1.2 см
  вверх), `Cover` / `Cover_<slug>` поворачивается вокруг локальной оси Z
  (pivot на корешке) на 1.75 рад (~100°); `Trim/Label/Seal` — дети крышки.
- `scroll`: `RollTop` / `RollBottom` расходятся вдоль продольной оси на 7 %
  разноса, `Paper` масштабируется по той же оси, чтобы края дошли до валиков;
  печати/эмблемы/лента — дети полотна. У `blagosloveniya` ось — Z (лежит).
- `sheet`: камера за 0.6 с подъезжает к листу на 0.78 м (FOV 60 → 50) и
  разворачивается на якорь.
- Длительность открытия 0.6 с, возврата 0.45 с (ease-in-out). Исходные
  трансформации запоминаются до осмотра и восстанавливаются после закрытия
  диалога; во время анимации ходьба/выбор отключены.

После генерации скрипт сверяет якоря `DOC_*` с координатами manifest,
наличие всех `Item_*` и `COL_*`, доступность всех точек подхода с радиусом
0.28 м и печатает итог; при ошибке завершается с кодом 1.

Этап 8 добавил в `verify_glb_and_manifest` AABB-проверки (мировые AABB мешей
по `POSITION` min/max + `translation` узлов, `glb_mesh_boxes`):
- детали каждого `Item_*` (кроме свисающих лент `Ribbon*`) не пересекают
  `SURFACES` (стол/стеллажи/подставки/алтарь) — допуск 2 мм;
- посадка `SEATING`: низ предмета (без `Ribbon*`) = верх опоры ±1.5 мм
  для `index`, `shramy`, `lotosy`, `blagosloveniya`, `zhalovaniya`, `travy`,
  `molitvy`, `magiya-krovi`, `otnosheniya`, `registry`;
- панели `SHOJI_PANELS` (AABB) не пересекают мебель.
Проверка падает с кодом 1 при нарушении (проверено негативным тестом).

Этап 8 в `content/temple/main.js`: `HemisphereLight("#A6D6EF", "#6a5040", 0.95)`;
луна `DirectionalLight` из `(0, 3.4, −12)` в `(0, 0.4, 3)`, `mapSize 2048`,
`radius 3`, орто ±9; тени бросают стены и рама окна; PMREM-окружение из
градиентной сферы (лёд сверху, янтарь снизу), `envMapIntensity` 0.5 (0.12
`table_planks`, 0.35 `floor_wood`, 0.3 `book_leather`); `emissiveBoost`
`lantern_paper 0.75`, `window_night/window_moon 1.05`; `lantern_paper`/
`shoji_paper` диффузный цвет ×0.25; фонари `PointLight` 2.4 (d=5.6, decay 2),
`lotusLight` 0.8; hover — оболочка края 11 мм, `PointLight('#FFBD74', 1.2, 1.6)`
у якоря и эмиссив-добавка `#FFBD74 × 0.15` через клоны материалов; ореол окна
(additive `WindowGlow`); туман `FogExp2("#16233a", 0.03)`; пыль 60 × size 0.06,
opacity 0.35; `renderer.shadowMap.autoUpdate=false` после первого кадра
(`needsUpdate` при смене вида/осмотра); `prefers-reduced-motion` сокращает
движение камеры листа (30 %) и возвращает кадровый FOV; `Digit1/2/3` —
только при `?debug` в **исходном** адресе навигации
(`performance.getEntriesByType("navigation")[0].name`, т.к. `app.js` заменяет
URL на `/?mode=temple`). `_debug` API и порядок
`requestPointerLock → requestFullscreen` не менялись.

## Проверка GLB (2026-12-17)

- Khronos glTF Validator 2.0.0-dev.3.10: `room.glb` и `props.glb` — 0 ошибок,
  0 предупреждений. Информационные сообщения только `UNUSED_OBJECT`
  (`TEXCOORD_0` у мешей без текстуры). Ранее было 2 предупреждения
  `UNEXPECTED_PROPERTY`: `normalTexture` лежал внутри `pbrMetallicRoughness`
  (исправлено в `add_material`), после чего проявилось
  `MESH_PRIMITIVE_GENERATED_TANGENT_SPACE` — для материалов с normal map
  (пол, стол) теперь генерируется атрибут `TANGENT` (vec4, w — handedness).
- `npx @gltf-transform/cli inspect`: `room.glb` — 41 меш, 26 188 вершин,
  13 094 треугольника, 20 материалов, 7 изображений (1K JPEG/PNG, встроены);
  `props.glb` (после этапа 5) — 110 узлов, 80 мешей, 5 040 вершин,
  2 520 треугольников, 15 материалов, 5 изображений. Дубли валиков
  `RollTop/RollBottom` у свитков устранены; у закрытых книг верхняя крышка
  выделена в отдельный узел с pivot на корешке.
- Контрольные кадры (1366×768) сняты в Chrome: `docs/screenshots/temple-door.png`,
  `temple-altar.png`, `temple-book.png`; читалка в храме — `temple-reader-book.png`
  (разворот, `shramy`), `temple-reader-scroll.png` (`molitvy`),
  `temple-reader-sheet.png` (`meropriyatiya`).

Blender-скрипт `tools/temple/build_room.py` не писался: модели процедурные,
экспорт `bpy` не выполнялся.

## Проверка GLB и приёмка (2026-12-29, этап 8)

- Khronos glTF Validator 2.0.0-dev.3.10: `room.glb` (4 042 780 Б) и `props.glb`
  (665 328 Б) — 0 ошибок, 0 предупреждений (info только `UNUSED_OBJECT`:
  `room` 34, `props` 45). `room.glb`: 46 узлов, 42 меша, 26 924 вершины,
  13 462 треугольника, 22 материала, 11 изображений; `props.glb`: 111 узлов,
  81 меш, 5 064 вершины, 2 532 треугольника, 15 материалов, 6 изображений.
- Генератор детерминирован (повторный запуск даёт побайтно те же GLB/manifest/
  credits), `python build.py` идемпотентен.
- Проверка в браузере и замеры: сцена `assets/temple/5e4d2ade77fc/`,
  `assets/entry-ea21cacb.jpg`; 30 с прогулки @1920×1080 — 75.0 FPS, p99 13.5 мс,
  calls max 92 (первый кадр с тенью 135), tris max 15 168; вход в храм
  7.31 МБ (≤12 МБ); холодный каталог 202 КБ.
- Скриншоты `docs/screenshots/` (`temple-door/altar/book/hover/aim-lock.png`,
  читательские, `entry-home.png`) и `content/entry-room.jpg` пересняты.
- Старые регрессионные скрипты этапов 1–7 в `%TEMP%\opencode\yg-test`
  (`accept3..7.js`, `stage1.js`, `perf.js`, `validate.js`) и `node_modules`
  были утрачены при очистке; пересозданы вне репозитория `accept8.js`
  (покрывает ключевые сценарии этапов 1–7 + этапа 8, 30/30 PASS), `perf8.js`,
  `validate8.js`, `shoot8.js`, `aabb.py`, `treehash.py`. Полный паритет
  со старыми наборами (включая админку/Edge/потерю WebGL) не воспроизводился.
