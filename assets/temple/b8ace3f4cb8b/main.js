/* ============================================================================
   Ямигири — новый Three.js-храм (этапы 3–4: полная комната 10×14×4.6 м и
   свободный ход с автоподходом).
   Архитектура, алтарь с лед-лотосом и круглым окном, архив, травы/хозяйство,
   11 документов с якорями DOC_<slug>, реестр у входа, фонари, коллизии из
   manifest.json. Состояния: loading / explore / approach / inspect / reading.
   Выбор цели — по ближайшей непрозрачной преграде; при наведении — светлый
   край и название, «E · Читать» до 1.7 м или «Подойти» (автоподход A*).
   Подключается динамическим import() только по явному входу.
   ========================================================================== */
import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { createPreviewNavigation } from "./navigation.js";
import { createDocuments } from "./documents.js";

export async function mountTemple(opts) {
  "use strict";
  opts = opts || {};
  var canvas = opts.canvas;
  if (!canvas) throw new Error("Не передан canvas для храма.");
  var isReading = typeof opts.isReading === "function" ? opts.isReading : function () { return false; };
  var onOpenChapter = typeof opts.onOpenChapter === "function" ? opts.onOpenChapter : function () {};
  var onContextLost = typeof opts.onContextLost === "function" ? opts.onContextLost : null;
  // Этап 12A (фикс P1): app.js может отменить загрузку (уход из храма/новый вход) —
  // прерываем осиротевший mount после ближайшего await, до тяжёлой сборки сцены.
  var isCancelled = typeof opts.isCancelled === "function" ? opts.isCancelled : function () { return false; };
  if (isCancelled()) throw new Error("__cancelled__");
  var reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  var destroyed = false;
  var paused = false;
  var contextLost = false;
  var rafId = 0;
  var lastTime = performance.now();
  var elapsed = 0;
  var renderer = null;
  var scene = null;
  var camera = null;
  var navigation = null;
  var documents = null;
  var manifest = null;
  var loadedRoots = [];
  var cleanups = [];
  var lanternLights = [];
  var audio = null;            // один Audio на храм (по умолчанию создан в app.js при входе из клика)
  var musicOn = false;
  if (opts.audio && typeof opts.audio.pause === "function") {
    // Этап 12A: Audio создан и play() вызван синхронно в обработчике клика входа;
    // здесь подхватываем его, настраиваем и вешаем обработчики.
    audio = opts.audio;
    musicOn = !audio.paused;
    try {
      audio.loop = true;
      audio.volume = 0.15;
    } catch (err) { /* ignore */ }
    attachAudioEvents(audio);
  }
  var envRT = null;            // PMREM-окружение (сцена.environment)
  var hoverLight = null;       // тёплый источник у наведённого предмета (intensity 0 в покое)
  var hoverGlowCache = new Map(); // slug -> [{ mesh, orig, clone }] (эмиссив 0.15 при наведении)
  var HOVER_EMISSIVE = new THREE.Color("#FFBD74").multiplyScalar(0.15);
  var shadowFrozen = false;    // shadowMap.autoUpdate=false после первого кадра
  // Клавиши 1/2/3 (отладочные виды) — только при ?debug в исходном адресе навигации:
  // app.js к моменту загрузки сцены уже заменяет URL на /?mode=temple, поэтому
  // смотрим navigation.name (исходный документ) с запасным вариантом location.href.
  function debugAllowed() {
    try {
      var nav = performance.getEntriesByType && performance.getEntriesByType("navigation")[0];
      var u = new URL((nav && nav.name) || window.location.href);
      return u.searchParams.has("debug");
    } catch (err) {
      return false;
    }
  }
  var debugViewsAllowed = debugAllowed();

  var NEAR_DISTANCE = 1.7;          // м: ближе — «E · Читать», дальше — «Подойти»
  var OUTLINE_EXPAND = 0.011;       // м: светлый край подсветки (этап 8: 6 → 11 мм, видно с 3 м)
  var INSPECT_OPEN_SECONDS = 0.75;  // с: анимация осмотра писания (этап 12A: 0.7–0.8 с)
  var INSPECT_CLOSE_SECONDS = 0.5;  // с: возврат трансформаций после закрытия (этап 12A: 0.5 с)
  var BOOK_OPEN_ANGLE = 1.95;       // рад (~112°): на какой угол открывается крышка книги
  var INSPECT_OVERSHOOT = 0.16;     // нормированный «довод» крышки/полотна в конце открытия (~3.6°)
  var INSPECT_TILT = 0.07;          // рад (~4°): лёгкий наклон предмета к читателю
  var INSPECT_YAW = 0.06;           // рад (~3.4°): лёгкий доворот предмета к читателю
  var RIG_SPIN = 0.6;               // рад (~34°): лёгкий проворот валиков свитка вокруг своей оси
  var SHEET_ARC = 0.12;             // м: дуга камеры к листу (чуть выше в середине пути)
  var ARM_HINT = "Кликните по залу — захват мыши и полный экран (Esc — освободить курсор)";
  var inspect = null;               // { rig, slug, phase: "open"|"close", t, dur, onDone }
  var inspectRecord = null;         // осмотренный предмет (исходные трансформации до осмотра)
  var state = "loading";       // loading | explore | approach | inspect | reading
  var armed = false;           // «вооружённый» захват: первый клик по сцене вернёт Pointer Lock + fullscreen
  var hover = null;            // { slug, near } — цель под курсором/прицелом
  var hoverTimer = 0;
  var cursorPos = { x: 0, y: 0, inside: false };
  var occluders = [];
  var outlineCache = new Map();
  var outlineMat = null;
  var statusTimer = 0;
  var titlesBySlug = {};
  var approachBySlug = {};

  var hoverEl = document.getElementById("temple-hover");
  var hoverNameEl = document.getElementById("temple-hover-name");
  var hoverActionEl = document.getElementById("temple-hover-action");
  var crosshairEl = document.getElementById("temple-crosshair");
  var lockBtn = document.getElementById("btn-temple-lock");
  var musicBtn = document.getElementById("btn-temple-music");
  var statusEl = document.getElementById("temple-status");

  function trackCleanup(fn) {
    cleanups.push(fn);
  }

  function disposeRoot(root) {
    if (!root || !root.traverse) return;
    var materials = new Set();
    var textures = new Set();
    root.traverse(function (obj) {
      if (!obj.isMesh) return;
      if (obj.geometry) {
        try { obj.geometry.dispose(); } catch (err) { /* ignore */ }
      }
      var mats = Array.isArray(obj.material) ? obj.material : [obj.material];
      mats.forEach(function (mat) {
        if (!mat) return;
        materials.add(mat);
        ["map", "normalMap", "roughnessMap", "metalnessMap", "emissiveMap", "aoMap"].forEach(function (key) {
          if (mat[key]) textures.add(mat[key]);
        });
      });
    });
    materials.forEach(function (mat) {
      try { mat.dispose(); } catch (err) { /* ignore */ }
    });
    textures.forEach(function (tex) {
      try { tex.dispose(); } catch (err) { /* ignore */ }
    });
  }

  function cleanupAll() {
    // Инстанс ещё «владеет» DOM храма, только пока его canvas в документе (штатный
    // destroyTemple/уход/ошибка до удаления canvas). Отменённый осиротевший mount
    // после ухода и быстрого повторного входа уже отключён от DOM и НЕ должен
    // трогать fullscreen/захват/HUD новой сессии (P2-гонка этапа 12A).
    var ownsDom = !!(canvas && canvas.isConnected);
    if (navigation) {
      try { navigation.destroy(); } catch (err) { /* ignore */ }
      navigation = null;
    }
    // Захват мог быть запрошен из app.js ещё до готовности сцены (этап 12A).
    if (document.pointerLockElement === canvas) {
      try { document.exitPointerLock(); } catch (err) { /* ignore */ }
    }
    try {
      if (ownsDom && fullscreenElement && fullscreenElement()) exitFullscreenMode();
    } catch (err) { /* ignore */ }
    if (outlineCache.size) {
      outlineCache.forEach(function (shells) {
        shells.forEach(function (shell) {
          if (shell.parent) shell.parent.remove(shell);
          try { shell.geometry.dispose(); } catch (err) { /* ignore */ }
        });
      });
      outlineCache.clear();
    }
    if (outlineMat) {
      try { outlineMat.dispose(); } catch (err) { /* ignore */ }
      outlineMat = null;
    }
    if (hoverGlowCache.size) {
      hoverGlowCache.forEach(function (entries) {
        entries.forEach(function (entry) {
          if (entry.mesh) entry.mesh.material = entry.orig;
          try { entry.clone.dispose(); } catch (err) { /* ignore */ }
        });
      });
      hoverGlowCache.clear();
    }
    hoverLight = null;
    if (statusTimer) {
      clearTimeout(statusTimer);
      statusTimer = 0;
    }
    inspect = null;
    inspectRecord = null;
    hover = null;
    if (audio) {
      try {
        audio.pause();
        audio.removeAttribute("src");
        audio.load();
      } catch (err) { /* ignore */ }
      audio = null;
    }
    musicOn = false;
    if (ownsDom && hoverEl) hoverEl.hidden = true;
    if (ownsDom && crosshairEl) crosshairEl.hidden = true;
    if (ownsDom && lockBtn) {
      lockBtn.hidden = true;
      lockBtn.textContent = "Захват мыши";
      lockBtn.removeAttribute("aria-pressed");
    }
    if (ownsDom && musicBtn) {
      musicBtn.hidden = true;
      musicBtn.textContent = "Включить музыку";
      musicBtn.setAttribute("aria-pressed", "false");
    }
    armed = false;
    cleanups.forEach(function (fn) {
      try { fn(); } catch (err) { /* ignore */ }
    });
    cleanups = [];
    loadedRoots.forEach(disposeRoot);
    loadedRoots = [];
    lanternLights = [];
    if (envRT) {
      try { envRT.dispose(); } catch (err) { /* ignore */ }
      envRT = null;
      if (scene) scene.environment = null;
    }
    if (renderer) {
      try { renderer.dispose(); } catch (err) { /* ignore */ }
      try { renderer.forceContextLoss(); } catch (err) { /* ignore */ }
      renderer = null;
    }
    try {
      canvas.classList.remove("dragging");
      canvas.style.cursor = "";
    } catch (err) { /* ignore */ }
  }

  function stopLoop() {
    if (rafId) cancelAnimationFrame(rafId);
    rafId = 0;
  }

  function schedule() {
    if (destroyed || paused || rafId) return;
    rafId = requestAnimationFrame(frame);
  }

  function frame(now) {
    rafId = 0;
    if (destroyed || paused || contextLost) return;
    var dt = Math.min((now - lastTime) / 1000, 0.05);
    lastTime = now;
    elapsed += dt;
    var nowReading = isReading();
    if (nowReading && state !== "reading") enterReading();
    else if (!nowReading && state === "reading") leaveReading();
    // Музыка: play() мог быть отклонён (autoplay-политика) уже после монтирования —
    // без ошибки возвращаем кнопку в «Включить музыку».
    if (musicOn && audio && audio.paused) {
      musicOn = false;
      updateMusicUi();
    }
    if (inspect) {
      updateInspect(dt);
      // движущиеся крышка/валики/предмет меняют тень — обновляем карту теней
      if (renderer) renderer.shadowMap.needsUpdate = true;
    }
    if (navigation) {
      // во время анимации осмотра/возврата ходьба и обзор отключены
      if (!(state === "inspect" && !navigation.isRouting())) navigation.update(dt);
    }
    if (dust) dust.update(elapsed);
    if (renderer && scene && camera) renderer.render(scene, camera);
    if (renderer && !shadowFrozen) {
      // сцена статична: после первого кадра карта теней не пересчитывается
      // (needsUpdate — при смене вида/осмотра, см. applyView/updateInspect)
      shadowFrozen = true;
      renderer.shadowMap.autoUpdate = false;
    }
    hoverTimer += dt;
    if (hoverTimer >= 0.05) {
      hoverTimer = 0;
      refreshHover();
    }
    positionHover();
    schedule();
  }

  function enterReading() {
    if (state === "reading") return;
    state = "reading";
    clearHover();
    if (navigation) navigation.exitLock();
    syncChrome();
  }

  /* Диалог закрыт: если до чтения был осмотрен предмет — возвращаем его
     исходные трансформации (и камеру для листа), затем состояние explore.
     Этап 12A: после закрытия диалога снова «вооружаем» захват — следующий
     клик по сцене вернёт Pointer Lock + полный экран (без автоперезахвата). */
  function leaveReading() {
    if (state !== "reading") return;
    if (inspectRecord) {
      startInspectClose();
      return;
    }
    state = "explore";
    armCapture();
    syncChrome();
  }

  function setPaused(value) {
    var next = !!value;
    if (paused === next) return;
    paused = next;
    if (navigation) navigation.cancel();
    if (paused) {
      stopLoop();
      if (isReading()) enterReading();
      clearHover();
      if (navigation) navigation.exitLock();
      syncChrome();
    } else {
      if (state === "reading" && !isReading()) leaveReading();
      lastTime = performance.now();
      syncChrome();
      schedule();
    }
  }

  function destroy() {
    if (destroyed) return;
    destroyed = true;
    stopLoop();
    cleanupAll();
  }

  /* ---------------- рендерер и сцена ---------------- */
  // Синхронная инициализация может бросить (нет WebGL-контекста, ошибка PMREM):
  // cleanupAll() снимает захват/fullscreen/audio и слушатели, затем ошибка уходит в app.js.
  try {
  try {
    renderer = new THREE.WebGLRenderer({
      canvas: canvas,
      antialias: true,
      alpha: false,
      powerPreference: "high-performance",
    });
  } catch (err) {
    throw new Error("Не удалось создать WebGL-рендерер");
  }
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
  renderer.setSize(window.innerWidth, window.innerHeight, false);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.08;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;

  scene = new THREE.Scene();
  scene.background = new THREE.Color("#10192B");
  // Туман с плотностью 0.022 на 14 м давал ≈0.91 (почти не работал) → 0.03 и цвет глубже (§8, этап 8).
  scene.fog = new THREE.FogExp2("#16233a", 0.03);

  // Окружение для PBR-бликов (золото, металл): PMREM из простой градиентной сцены —
  // сверху холодный «лёд», снизу тёплый янтарь. Без новых файлов и зависимостей.
  (function setupEnvironment() {
    var envScene = new THREE.Scene();
    var envGeo = new THREE.SphereGeometry(10, 24, 16);
    var posAttr = envGeo.getAttribute("position");
    var colors = new Float32Array(posAttr.count * 3);
    var envTop = new THREE.Color("#c4e4f7");
    var envMid = new THREE.Color("#5d6d7e");
    var envBottom = new THREE.Color("#ffb45e");
    var tmpColor = new THREE.Color();
    for (var ei = 0; ei < posAttr.count; ei++) {
      var et = Math.max(-1, Math.min(1, posAttr.getY(ei) / 10));
      if (et >= 0) tmpColor.copy(envMid).lerp(envTop, Math.pow(et, 0.8));
      else tmpColor.copy(envMid).lerp(envBottom, Math.pow(-et, 0.8));
      colors[ei * 3] = tmpColor.r;
      colors[ei * 3 + 1] = tmpColor.g;
      colors[ei * 3 + 2] = tmpColor.b;
    }
    envGeo.setAttribute("color", new THREE.BufferAttribute(colors, 3));
    var envMat = new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.BackSide });
    envScene.add(new THREE.Mesh(envGeo, envMat));
    var pmrem = new THREE.PMREMGenerator(renderer);
    try {
      envRT = pmrem.fromScene(envScene, 0.04);
      scene.environment = envRT.texture;
    } catch (err) {
      envRT = null;
    }
    pmrem.dispose();
    envGeo.dispose();
    envMat.dispose();
  })();

  var start = [0, 1.58, 5.6];
  var fov = 60;

  camera = new THREE.PerspectiveCamera(fov, window.innerWidth / Math.max(window.innerHeight, 1), 0.05, 120);
  } catch (initErr) {
    destroyed = true;
    cleanupAll();
    throw initErr;
  }

  /* ---------------- загрузка manifest и GLB ---------------- */
  var loader = new GLTFLoader();
  var baseUrl = new URL("./", import.meta.url);
  var roomGltf = null;
  var propsGltf = null;
  var room = null;
  var props = null;

  try {
    var manifestRes = await fetch(new URL("manifest.json", baseUrl).href);
    if (!manifestRes.ok) throw new Error("manifest.json HTTP " + manifestRes.status);
    manifest = await manifestRes.json();
    if (destroyed || isCancelled()) throw new Error("__cancelled__");
    if (Array.isArray(manifest.start) && manifest.start.length === 3) start = manifest.start;
    if (typeof manifest.fov === "number") fov = manifest.fov;
    camera.fov = fov;
    camera.updateProjectionMatrix();

    roomGltf = await loader.loadAsync(new URL("room.glb", baseUrl).href);
    if (destroyed || isCancelled()) throw new Error("__cancelled__");
    room = roomGltf.scene;
    room.name = "Room";
    loadedRoots.push(room);
    propsGltf = await loader.loadAsync(new URL("props.glb", baseUrl).href);
    if (destroyed || isCancelled()) throw new Error("__cancelled__");
    props = propsGltf.scene;
    props.name = "Props";
    loadedRoots.push(props);
  } catch (err) {
    cleanupAll();
    if (err && err.message === "__cancelled__") throw err;
    throw new Error("Не удалось загрузить сцену храма: " + (err && err.message ? err.message : "ошибка загрузки"));
  }

  scene.add(room);
  scene.add(props);
  scene.updateMatrixWorld(true);

  documents = createDocuments([room, props], manifest);
  if (documents.missingAnchors.length || documents.missingItems.length) {
    var problem = documents.missingAnchors.concat(documents.missingItems).join(", ");
    cleanupAll();
    throw new Error("Сцена не соответствует manifest: отсутствуют " + problem);
  }

  // Свет: заполнение (светлее и теплее снизу — потолок и стены больше не чёрные)
  // + холодная луна из круглого окна северной стены с тенью на весь зал.
  var hemi = new THREE.HemisphereLight("#A6D6EF", "#6a5040", 0.95);
  scene.add(hemi);

  var moon = new THREE.DirectionalLight("#A6D6EF", 2.35);
  moon.position.set(0, 3.4, -12);
  moon.target.position.set(0, 0.4, 3);
  moon.castShadow = true;
  moon.shadow.mapSize.set(2048, 2048);
  moon.shadow.camera.left = -9;
  moon.shadow.camera.right = 9;
  moon.shadow.camera.top = 9;
  moon.shadow.camera.bottom = -9;
  moon.shadow.camera.near = 0.5;
  moon.shadow.camera.far = 26;
  moon.shadow.bias = -0.0005;
  moon.shadow.normalBias = 0.02;
  moon.shadow.radius = 3;
  scene.add(moon);
  scene.add(moon.target);

  // Настройка теней/анизотропии и материалов.
  // Тень от cold directional бросают только крупные объёмы: мелкие детали и
  // декоративные корешки не тратят вызовы отрисовки в shadow pass.
  var skipShadowNames = {
    Floor: 1, Ceiling: 1, ShojiPaper: 1, WindowSky: 1, WindowMoon: 1, WindowTrees: 1,
    LotusOuter: 1, LotusInner: 1, LotusCore: 1, BackCover: 1, SpineBands: 1,
    CoverTrim: 1, CoverLabel: 1, CoverSeal: 1, Ribbon: 1, RegistryTrim: 1, RegistryPages: 1,
    ShadowBlobs: 1,
  };
  // Этап 8: стены и рама окна теперь бросают тень — луна проходит только сквозь
  // круглый проём, спицы и ступица рисуют узор на полу/алтаре.
  var skipShadowPrefixes = [
    "Decor_", "LanternPaper", "Ends", "Seal_", "Seals_",
    "Trim_", "Ribbon_", "Label_", "Emblems_", "Center_", "Sheet_",
    "BackCover", "SpineBands",
  ];
  function castsShadow(name) {
    if (skipShadowNames[name]) return false;
    for (var si = 0; si < skipShadowPrefixes.length; si++) {
      if (name.indexOf(skipShadowPrefixes[si]) === 0) return false;
    }
    return true;
  }
  var maxAniso = Math.min(4, renderer.capabilities.getMaxAnisotropy());
  var emissiveBoost = {
    lantern_paper: 0.75,
    shoji_paper: 1.0,
    window_night: 1.05,
    window_moon: 1.05,
    lotus_outer: 1.15,
    lotus_inner: 1.35,
    lotus_core: 1.3,
  };
  // Сила отражения окружения по материалам: по умолчанию 0.5 (золото/металл),
  // дерево столешницы/пола и кожа — слабее, иначе холодный «лёд» окружения
  // выбеливает тёплые поверхности (столешница выглядела «сланцем»).
  var envIntensityByMat = { table_planks: 0.12, floor_wood: 0.35, book_leather: 0.3 };
  var seenMats = new Set();
  [room, props].forEach(function (root) {
    root.traverse(function (obj) {
      if (!obj.isMesh) return;
      if (obj.name && obj.name.indexOf("COL_") === 0) {
        obj.visible = false;
        return;
      }
      var n = obj.name || "";
      obj.castShadow = castsShadow(n);
      obj.receiveShadow = true;
      var mats = Array.isArray(obj.material) ? obj.material : [obj.material];
      mats.forEach(function (mat) {
        if (!mat) return;
        ["map", "normalMap", "roughnessMap", "metalnessMap", "emissiveMap"].forEach(function (key) {
          if (mat[key]) mat[key].anisotropy = maxAniso;
        });
        if (seenMats.has(mat)) return;
        seenMats.add(mat);
        if (Object.prototype.hasOwnProperty.call(emissiveBoost, mat.name)) {
          mat.emissiveIntensity = emissiveBoost[mat.name];
        }
        if (mat.name === "book_leather") mat.roughness = 0.8;
        if (mat.isMeshStandardMaterial) {
          mat.envMapIntensity = Object.prototype.hasOwnProperty.call(envIntensityByMat, mat.name)
            ? envIntensityByMat[mat.name] : 0.5;
        }
        // Бумага фонарей/сёдзи: диффузный цвет приглушён (×0.25), свет даёт emissive-градиент.
        if (mat.name === "lantern_paper" || mat.name === "shoji_paper") {
          mat.color.multiplyScalar(0.25);
        }
      });
    });
  });

  // Тёплые фонари без динамических теней (тень только у холодного directional).
  // Этап 8: якорь перенесён в верхнюю крышку (0.65 м до бумаги), intensity 6.2 → 2.4.
  props.updateMatrixWorld(true);
  props.traverse(function (obj) {
    if (!obj.name || obj.name.indexOf("LIGHT_lantern") !== 0) return;
    var pos = new THREE.Vector3();
    obj.getWorldPosition(pos);
    var light = new THREE.PointLight("#FFBD74", 2.4, 5.6, 2.0);
    light.position.copy(pos);
    scene.add(light);
    lanternLights.push(light);
  });

  // Мягкая подсветка лед-лотоса (этап 8: 2.4 → 0.8, лотос не пересвечен).
  room.updateMatrixWorld(true);
  var lotusLightAnchor = documents.nodeByName.get("LIGHT_lotus");
  if (lotusLightAnchor) {
    var lp = new THREE.Vector3();
    lotusLightAnchor.getWorldPosition(lp);
    var lotusLight = new THREE.PointLight("#BFE6FF", 0.8, 4.2, 2.0);
    lotusLight.position.copy(lp);
    scene.add(lotusLight);
  }

  // Тёплый акцент при наведении (этап 8): постоянный источник с intensity 0 в покое,
  // чтобы число источников в шейдерах не менялось при hover.
  hoverLight = new THREE.PointLight("#FFBD74", 0, 1.6, 2.0);
  hoverLight.position.set(0, -10, 0);
  scene.add(hoverLight);

  // Ореол окна: мягкий additive-quad у круглого окна (без bloom/post, этап 8).
  if (manifest.window) {
    var glowCenter = manifest.window;
    var glowCanvas = document.createElement("canvas");
    glowCanvas.width = 128;
    glowCanvas.height = 128;
    var glowCtx = glowCanvas.getContext("2d");
    if (glowCtx) {
      var glowGrad = glowCtx.createRadialGradient(64, 64, 4, 64, 64, 64);
      glowGrad.addColorStop(0, "rgba(214,238,255,0.85)");
      glowGrad.addColorStop(0.45, "rgba(150,200,240,0.35)");
      glowGrad.addColorStop(1, "rgba(120,170,220,0)");
      glowCtx.fillStyle = glowGrad;
      glowCtx.fillRect(0, 0, 128, 128);
      var glowTex = new THREE.CanvasTexture(glowCanvas);
      glowTex.colorSpace = THREE.SRGBColorSpace;
      var glowMat = new THREE.MeshBasicMaterial({
        map: glowTex,
        transparent: true,
        opacity: 0.5,
        depthWrite: false,
        blending: THREE.AdditiveBlending,
        fog: false,
      });
      var glowSize = (glowCenter.radius || 1.0) * 2.9;
      var glowGeo = new THREE.PlaneGeometry(glowSize, glowSize);
      var glowMesh = new THREE.Mesh(glowGeo, glowMat);
      glowMesh.name = "WindowGlow";
      glowMesh.position.set(glowCenter.center[0], glowCenter.center[1], glowCenter.center[2] + 0.11);
      glowMesh.renderOrder = 1;
      scene.add(glowMesh);
      trackCleanup(function () {
        scene.remove(glowMesh);
        glowGeo.dispose();
        glowMat.dispose();
        glowTex.dispose();
      });
    }
  }

  // Частицы только в зоне окна (по §4). Этап 8: 60 шт., 1–3 px, opacity 0.35.
  var dust = null;
  if (manifest.window && !reduceMotion) {
    var win = manifest.window;
    var count = 60;
    var positions = new Float32Array(count * 3);
    var phases = new Float32Array(count);
    var seed = 4242;
    var rnd = function () {
      seed = (seed * 1664525 + 1013904223) >>> 0;
      return seed / 4294967296;
    };
    for (var pi = 0; pi < count; pi++) {
      var a = rnd() * Math.PI * 2;
      var rr = Math.sqrt(rnd()) * (win.radius || 1.0);
      positions[pi * 3] = win.center[0] + Math.cos(a) * rr;
      positions[pi * 3 + 1] = win.center[1] + Math.sin(a) * rr;
      positions[pi * 3 + 2] = win.center[2] + 0.08 + rnd() * 0.55;
      phases[pi] = rnd() * Math.PI * 2;
    }
    var dustGeo = new THREE.BufferGeometry();
    dustGeo.setAttribute("position", new THREE.BufferAttribute(positions, 3));
    var dustMat = new THREE.PointsMaterial({
      color: "#A6D6EF",
      size: 0.06,
      transparent: true,
      opacity: 0.35,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
      sizeAttenuation: true,
    });
    var dustPoints = new THREE.Points(dustGeo, dustMat);
    scene.add(dustPoints);
    dust = {
      update: function (time) {
        var attr = dustGeo.getAttribute("position");
        for (var i = 0; i < count; i++) {
          var b = positions[i * 3 + 2];
          attr.array[i * 3] = positions[i * 3] + Math.sin(time * 0.25 + phases[i]) * 0.04;
          attr.array[i * 3 + 1] = positions[i * 3 + 1] + Math.sin(time * 0.18 + phases[i] * 1.7) * 0.05;
          attr.array[i * 3 + 2] = b + Math.sin(time * 0.12 + phases[i]) * 0.03;
        }
        attr.needsUpdate = true;
      },
    };
    trackCleanup(function () {
      scene.remove(dustPoints);
      dustGeo.dispose();
      dustMat.dispose();
    });
  }

  /* ---------------- интерфейс: заголовки, подсказки, захват мыши ---------------- */
  var cfgChapters = (opts.cfg && Array.isArray(opts.cfg.chapters)) ? opts.cfg.chapters : [];
  cfgChapters.forEach(function (c) {
    titlesBySlug[c.slug] = c.title || c.full || c.slug;
  });
  (manifest.documents || []).forEach(function (doc) {
    if (Array.isArray(doc.approach)) approachBySlug[doc.slug] = doc.approach;
  });
  if (manifest.registry) {
    var regSlug = manifest.registry.slug || "registry";
    if (!titlesBySlug[regSlug]) titlesBySlug[regSlug] = manifest.registry.title || "Реестр глав";
    if (Array.isArray(manifest.registry.approach)) approachBySlug[regSlug] = manifest.registry.approach;
  }

  function showStatus(text) {
    if (!statusEl) return;
    statusEl.textContent = text || "";
    statusEl.hidden = !text;
    if (statusTimer) {
      clearTimeout(statusTimer);
      statusTimer = 0;
    }
    if (text) {
      statusTimer = window.setTimeout(function () {
        statusTimer = 0;
        if (!destroyed && statusEl.textContent === text) {
          statusEl.hidden = true;
          statusEl.textContent = "";
        }
      }, 6000);
    }
  }

  function updateCursor() {
    if (!canvas) return;
    if (navigation && navigation.isLocked()) {
      canvas.style.cursor = "";
      return;
    }
    canvas.style.cursor = hover ? "pointer" : "";
  }

  function syncChrome() {
    var locked = !!(navigation && navigation.isLocked());
    if (crosshairEl) crosshairEl.hidden = !(locked && state === "explore" && !paused && !isReading());
    if (lockBtn) {
      if (state !== "loading") lockBtn.hidden = false;
      var label = locked ? "Освободить курсор" : "Захват мыши";
      if (lockBtn.textContent !== label) lockBtn.textContent = label;
      lockBtn.setAttribute("aria-pressed", locked ? "true" : "false");
    }
    updateMusicUi();
    updateCursor();
  }

  /* Этап 12A: «вооружённый» захват. Если Pointer Lock/полный экран не получены
     сразу при входе (прямой заход /?mode=temple, отказ автозапроса, политика),
     работаем со свободным курсором, а первый клик по сцене запрашивает
     захват + полный экран и не выбирает цель в этот клик. */
  function armCapture() {
    if (!navigation || navigation.isLocked()) return;
    armed = true;
    showStatus(ARM_HINT);
  }

  function attemptCapture() {
    if (!navigation) return;
    armed = false;
    // Сначала Pointer Lock: requestFullscreen расходует user activation.
    navigation.requestLock();
    if (armed) return; // requestLock отклонён синхронно (onLockError уже вернул «вооружение»)
    requestFullscreenMode();
    startAudioFromGesture();
    syncChrome();
  }

  /* Полноэкранный режим вместе с захватом мыши (как в играх от первого лица):
     «Захват мыши» разворачивает страницу на весь экран и запрашивает Pointer Lock;
     освобождение курсора (Esc/кнопка/уход из храма) выходит и из полноэкранного режима. */
  function fullscreenElement() {
    return document.fullscreenElement || document.webkitFullscreenElement || null;
  }

  function requestFullscreenMode() {
    if (fullscreenElement()) return;
    var el = document.documentElement;
    var fn = el.requestFullscreen || el.webkitRequestFullscreen;
    if (!fn) return;
    try {
      var res = fn.call(el);
      if (res && typeof res.then === "function") res.catch(function () { /* полноэкранный режим не обязателен для захвата */ });
    } catch (err) { /* ignore */ }
  }

  function exitFullscreenMode() {
    if (!fullscreenElement()) return;
    try {
      var fn = document.exitFullscreen || document.webkitExitFullscreen;
      if (!fn) return;
      var res = fn.call(document);
      if (res && typeof res.then === "function") res.catch(function () { /* ignore */ });
    } catch (err) { /* ignore */ }
  }

  function onFullscreenChange() {
    if (!fullscreenElement() && navigation && navigation.isLocked()) navigation.exitLock();
    syncChrome();
  }
  document.addEventListener("fullscreenchange", onFullscreenChange);
  document.addEventListener("webkitfullscreenchange", onFullscreenChange);
  trackCleanup(function () {
    document.removeEventListener("fullscreenchange", onFullscreenChange);
    document.removeEventListener("webkitfullscreenchange", onFullscreenChange);
  });

  function handleLockChange(locked) {
    if (locked) {
      armed = false;
      if (statusEl && statusEl.textContent === ARM_HINT) showStatus("");
      try { canvas.focus({ preventScroll: true }); } catch (err) { /* ignore */ }
    } else {
      // Явное освобождение пользователем (Esc, кнопка, выход из fullscreen) —
      // свободный режим без «вооружения» (этап 12A).
      armed = false;
      exitFullscreenMode();
      cursorPos.inside = false;
      clearHover();
      if (navigation && (state === "approach" || state === "inspect")) navigation.cancelRoute("unlock");
    }
    syncChrome();
  }

  function onLockError() {
    exitFullscreenMode();
    if (state === "explore" && !paused && !isReading()) {
      // Тихо: свободный курсор + «вооружённый» захват (первый клик по сцене повторит запрос).
      armCapture();
    }
    syncChrome();
  }

  function onLockButton() {
    if (!navigation) return;
    if (navigation.isLocked()) {
      navigation.exitLock();
    } else {
      // Сначала Pointer Lock: запрос полноэкранного режима расходует user activation,
      // и следующий за ним requestPointerLock() был бы отклонён (NotAllowedError).
      armed = false;
      navigation.requestLock();
      if (!armed) requestFullscreenMode();
      try { lockBtn.blur(); } catch (err) { /* ignore */ }
    }
  }

  if (lockBtn) {
    lockBtn.addEventListener("click", onLockButton);
    trackCleanup(function () { lockBtn.removeEventListener("click", onLockButton); });
  }

  /* ---------------- музыка: один Audio; по умолчанию играет с входа в храм (этап 12A) ---------------- */
  function musicInfo() {
    var info = {
      exists: !!audio, on: musicOn, paused: true, volume: null, loop: null,
      preload: null, currentTime: 0, src: null,
    };
    if (audio) {
      info.paused = audio.paused;
      info.volume = audio.volume;
      info.loop = audio.loop;
      info.preload = audio.preload;
      info.currentTime = audio.currentTime;
      info.src = audio.src;
    } else if (manifest && manifest.music && manifest.music.file) {
      info.src = new URL(manifest.music.file, baseUrl).href;
    }
    return info;
  }

  function updateMusicUi() {
    if (!musicBtn) return;
    var has = !!(manifest && manifest.music && manifest.music.file);
    if (state !== "loading") musicBtn.hidden = !has;
    var label = musicOn ? "Выключить музыку" : "Включить музыку";
    if (musicBtn.textContent !== label) musicBtn.textContent = label;
    musicBtn.setAttribute("aria-pressed", musicOn ? "true" : "false");
  }

  function attachAudioEvents(a) {
    if (!a || typeof a.addEventListener !== "function") return;
    a.addEventListener("pause", function () {
      if (audio && musicOn && audio.paused) {
        // пауза пришла извне (скрытие вкладки, отклонённый autoplay и т.п.) —
        // кнопка возвращается в исходное состояние
        musicOn = false;
        updateMusicUi();
      }
    });
  }

  function ensureAudio() {
    if (audio) return audio;
    var music = manifest && manifest.music;
    if (!music || !music.file) return null;
    try {
      audio = new Audio(new URL(music.file, baseUrl).href);
    } catch (err) {
      audio = null;
      return null;
    }
    audio.preload = "none";
    audio.loop = true;
    audio.volume = 0.15;
    attachAudioEvents(audio);
    return audio;
  }

  /* Тихий запуск музыки из жеста пользователя (клик по сцене в «вооружённом»
     режиме): если браузер отклонил play() — без сообщений, кнопка остаётся
     «Включить музыку» (этап 12A). */
  function startAudioFromGesture() {
    var a = ensureAudio();
    if (!a) return;
    if (!a.paused) {
      if (!musicOn) {
        musicOn = true;
        updateMusicUi();
      }
      return;
    }
    musicOn = true;
    updateMusicUi();
    var p;
    try {
      p = a.play();
    } catch (err) {
      musicOn = false;
      updateMusicUi();
      return;
    }
    if (p && typeof p.then === "function") {
      p.catch(function () {
        musicOn = false;
        try { a.pause(); } catch (err) { /* ignore */ }
        updateMusicUi();
      });
    }
  }

  function onMusicButton() {
    var a = ensureAudio();
    if (!a) {
      showStatus("Музыка недоступна.");
      updateMusicUi();
      return;
    }
    if (musicOn && !a.paused) {
      musicOn = false;
      try { a.pause(); } catch (err) { /* ignore */ }
      updateMusicUi();
      return;
    }
    musicOn = true;
    updateMusicUi();
    var p;
    try {
      p = a.play();
    } catch (err) {
      musicOn = false;
      updateMusicUi();
      showStatus("Не удалось включить музыку.");
      return;
    }
    if (p && typeof p.then === "function") {
      p.catch(function () {
        musicOn = false;
        try { a.pause(); } catch (err) { /* ignore */ }
        updateMusicUi();
        showStatus("Не удалось включить музыку — браузер отклонил воспроизведение.");
      });
    }
  }

  function onVisibilityChange() {
    if (document.hidden && musicOn && audio && !audio.paused) {
      musicOn = false;
      try { audio.pause(); } catch (err) { /* ignore */ }
      updateMusicUi();
    }
  }

  if (musicBtn) {
    musicBtn.addEventListener("click", onMusicButton);
    trackCleanup(function () { musicBtn.removeEventListener("click", onMusicButton); });
  }
  document.addEventListener("visibilitychange", onVisibilityChange);
  trackCleanup(function () { document.removeEventListener("visibilitychange", onVisibilityChange); });

  /* ---------------- выбор цели: ближайшая непрозрачная преграда ---------------- */
  var raycaster = new THREE.Raycaster();
  var ndc = new THREE.Vector2();
  var tmpVec = new THREE.Vector3();
  var startLook = [0, 0.88, 2.6];
  var indexAnchor = documents.getAnchor("index");
  if (indexAnchor) {
    var indexPos = new THREE.Vector3();
    indexAnchor.getWorldPosition(indexPos);
    startLook = [indexPos.x, indexPos.y, indexPos.z];
  }

  occluders = [];
  [room, props].forEach(function (root) {
    root.traverse(function (obj) {
      if (!obj.isMesh || !obj.visible) return;
      if (obj.name && (obj.name.indexOf("COL_") === 0 || obj.name === "ShadowBlobs")) return;
      occluders.push(obj);
    });
  });

  function anchorDistance(slug) {
    var anchor = documents.getAnchor(slug);
    if (!anchor) return Infinity;
    anchor.getWorldPosition(tmpVec);
    return camera.position.distanceTo(tmpVec);
  }

  /* { slug, distance, near, point } или null. Учитывается ближайшая непрозрачная
     преграда: если луч сначала попал в стену, стеллаж, стол или декоративный
     предмет — цели нет (книгу за шкафом выбрать нельзя). */
  function pickNdc(x, y) {
    ndc.set(x, y);
    raycaster.setFromCamera(ndc, camera);
    var hits = raycaster.intersectObjects(occluders, false);
    if (!hits.length) return null;
    var hit = hits[0];
    var slug = hit.object && hit.object.userData ? hit.object.userData._docSlug : null;
    if (!slug) return null;
    var dist = anchorDistance(slug);
    return { slug: slug, distance: dist, near: dist <= NEAR_DISTANCE, point: hit.point };
  }

  function pickAtClient(clientX, clientY) {
    var rect = canvas.getBoundingClientRect();
    if (!rect.width || !rect.height) return null;
    return pickNdc(((clientX - rect.left) / rect.width) * 2 - 1, -((clientY - rect.top) / rect.height) * 2 + 1);
  }

  /* ---------------- светлый край и подпись при наведении ---------------- */
  function ensureOutline(slug) {
    if (outlineCache.has(slug)) return outlineCache.get(slug);
    if (!outlineMat) {
      outlineMat = new THREE.MeshBasicMaterial({
        color: 0xffe9c9,
        side: THREE.BackSide,
        transparent: true,
        opacity: 0.9,
        depthWrite: false,
        fog: false,
      });
    }
    var shells = [];
    var targets = documents.picks.get(slug) || [];
    targets.forEach(function (mesh) {
      var geo = mesh.geometry;
      if (!geo) return;
      var pos = geo.getAttribute("position");
      var nrm = geo.getAttribute("normal");
      if (!pos || !nrm) return;
      var arr = new Float32Array(pos.count * 3);
      for (var i = 0; i < pos.count; i++) {
        arr[i * 3] = pos.getX(i) + nrm.getX(i) * OUTLINE_EXPAND;
        arr[i * 3 + 1] = pos.getY(i) + nrm.getY(i) * OUTLINE_EXPAND;
        arr[i * 3 + 2] = pos.getZ(i) + nrm.getZ(i) * OUTLINE_EXPAND;
      }
      var og = new THREE.BufferGeometry();
      og.setAttribute("position", new THREE.BufferAttribute(arr, 3));
      if (geo.index) og.setIndex(geo.index.clone());
      var shell = new THREE.Mesh(og, outlineMat);
      shell.name = "Outline_" + slug;
      shell.visible = false;
      shell.castShadow = false;
      shell.receiveShadow = false;
      shell.renderOrder = 2;
      mesh.add(shell);
      shells.push(shell);
    });
    outlineCache.set(slug, shells);
    return shells;
  }

  function setOutlineVisible(slug, visible) {
    var shells = ensureOutline(slug);
    shells.forEach(function (shell) { shell.visible = !!visible; });
  }

  /* Тёплый «эмиссив 0.15» у мешей цели: материалы клонируются лениво (общие
     материалы других предметов не задеваются), при уходе возвращаются исходные. */
  function ensureHoverGlow(slug) {
    if (hoverGlowCache.has(slug)) return hoverGlowCache.get(slug);
    var entries = [];
    var targets = documents.picks.get(slug) || [];
    targets.forEach(function (mesh) {
      var mat = mesh.material;
      if (!mat || Array.isArray(mat) || !mat.emissive) return;
      var clone = mat.clone();
      clone.emissive.r = Math.min(1, clone.emissive.r + HOVER_EMISSIVE.r);
      clone.emissive.g = Math.min(1, clone.emissive.g + HOVER_EMISSIVE.g);
      clone.emissive.b = Math.min(1, clone.emissive.b + HOVER_EMISSIVE.b);
      entries.push({ mesh: mesh, orig: mat, clone: clone });
    });
    hoverGlowCache.set(slug, entries);
    return entries;
  }

  function setHoverGlow(slug, on) {
    var entries = ensureHoverGlow(slug);
    entries.forEach(function (entry) {
      entry.mesh.material = on ? entry.clone : entry.orig;
    });
    if (on) {
      var anchor = documents.getAnchor(slug);
      if (anchor && hoverLight) {
        anchor.getWorldPosition(tmpVec);
        hoverLight.position.copy(tmpVec);
        hoverLight.intensity = 1.2;
      }
    } else if (hoverLight && !(hover && hover.slug)) {
      hoverLight.intensity = 0;
    }
  }

  function actionLabel(slug, near) {
    if (slug === "registry") return near ? "E · Открыть" : "Подойти";
    return near ? "E · Читать" : "Подойти";
  }

  function setHover(hit) {
    var next = hit && hit.slug ? { slug: hit.slug, near: !!hit.near } : null;
    var prevSlug = hover ? hover.slug : null;
    var nextSlug = next ? next.slug : null;
    if (prevSlug !== nextSlug) {
      if (prevSlug) {
        setOutlineVisible(prevSlug, false);
        setHoverGlow(prevSlug, false);
      }
      if (nextSlug) setOutlineVisible(nextSlug, true);
    }
    hover = next;
    if (nextSlug && prevSlug !== nextSlug) setHoverGlow(nextSlug, true);
    if (!nextSlug && hoverLight) hoverLight.intensity = 0;
    if (hoverEl) {
      if (!next) {
        hoverEl.hidden = true;
      } else {
        hoverEl.hidden = false;
        var title = titlesBySlug[next.slug] || next.slug;
        if (hoverNameEl && hoverNameEl.textContent !== title) hoverNameEl.textContent = title;
        if (hoverActionEl) {
          var label = actionLabel(next.slug, next.near);
          if (hoverActionEl.textContent !== label) hoverActionEl.textContent = label;
        }
      }
    }
    updateCursor();
  }

  function clearHover() {
    if (hover || (hoverEl && !hoverEl.hidden)) setHover(null);
  }

  function refreshHover() {
    if (state !== "explore" || paused || isReading()) {
      if (hover) setHover(null);
      return;
    }
    var hit = null;
    if (navigation && navigation.isLocked()) {
      hit = pickNdc(0, 0);
    } else if (cursorPos.inside) {
      hit = pickAtClient(cursorPos.x, cursorPos.y);
    }
    if (hit && !documents.getAnchor(hit.slug)) hit = null;
    setHover(hit);
  }

  function positionHover() {
    if (!hover || !hoverEl || hoverEl.hidden) return;
    var anchor = documents.getAnchor(hover.slug);
    if (!anchor) return;
    anchor.getWorldPosition(tmpVec);
    tmpVec.project(camera);
    if (tmpVec.z > 1) {
      hoverEl.style.opacity = "0";
      return;
    }
    var w = window.innerWidth;
    var h = window.innerHeight;
    var x = (tmpVec.x * 0.5 + 0.5) * w;
    var y = (1 - (tmpVec.y * 0.5 + 0.5)) * h - 14;
    x = Math.max(110, Math.min(w - 110, x));
    y = Math.max(64, Math.min(h - 28, y));
    hoverEl.style.opacity = "1";
    hoverEl.style.transform = "translate(" + Math.round(x) + "px," + Math.round(y) + "px) translate(-50%, -100%)";
  }

  /* ---------------- анимации осмотра писаний (этапы 5, 12A) ---------------- */
  /* ease-in-out cubic: нулевая скорость на старте и в конце — без резких стартов. */
  function easeInOut(k) {
    if (k <= 0) return 0;
    if (k >= 1) return 1;
    return k < 0.5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2;
  }

  /* Собственная ось валика свитка (самое длинное измерение его геометрии):
     вокруг неё валик «проворачивается» при разворачивании. */
  function rollAxisOf(roll) {
    var geo = roll && roll.geometry;
    if (!geo) return 0;
    if (!geo.boundingBox) geo.computeBoundingBox();
    var bb = geo.boundingBox;
    if (!bb) return 0;
    var sx = bb.max.x - bb.min.x;
    var sy = bb.max.y - bb.min.y;
    var sz = bb.max.z - bb.min.z;
    if (sy >= sx && sy >= sz) return 1;
    if (sz >= sx && sz >= sy) return 2;
    return 0;
  }

  /* Исходные трансформации предмета до осмотра + целевые параметры анимации.
     book: книга сдвигается и слегка наклоняется к читателю, открывает крышку
       (Cover — pivot на корешке), страницы чуть приподнимаются/веером;
     scroll: валики расходятся вдоль оси свитка и проворачиваются вокруг своей
       оси, полотно растягивается между ними, предмет слегка доворачивается;
     sheet: камера едет к закреплённому листу по лёгкой дуге (чуть выше
       в середине пути). Все исходные значения запоминаются для точного возврата. */
  function resolveRig(slug) {
    var doc = null;
    var docs = manifest.documents || [];
    for (var i = 0; i < docs.length; i++) {
      if (docs[i].slug === slug) {
        doc = docs[i];
        break;
      }
    }
    if (!doc) return null;
    var itemNode = documents.nodeByName.get(doc.itemNode || ("Item_" + slug));
    if (!itemNode) return null;
    var kind = doc.kind || "book";
    var rig = { slug: slug, kind: kind, itemNode: itemNode };
    if (kind === "book") {
      var coverName = slug === "index" ? "Cover" : ("Cover_" + slug);
      var cover = documents.nodeByName.get(coverName);
      if (!cover) return null;
      rig.cover = cover;
      rig.coverRotZ = cover.rotation.z;
      rig.itemPos = itemNode.position.clone();
      rig.itemRot = itemNode.rotation.clone();
      var pages = documents.nodeByName.get(slug === "index" ? "Pages" : ("Pages_" + slug));
      if (pages) {
        rig.pages = pages;
        rig.pagesPos = pages.position.clone();
        rig.pagesRot = pages.rotation.clone();
      }
      itemNode.getWorldPosition(tmpVec);
      var ddx = camera.position.x - tmpVec.x;
      var ddz = camera.position.z - tmpVec.z;
      var dl = Math.hypot(ddx, ddz);
      rig.dirX = dl > 1e-4 ? ddx / dl : 0;
      rig.dirZ = dl > 1e-4 ? ddz / dl : 1;
      return rig;
    }
    if (kind === "scroll") {
      var suffix = slug === "molitvy" ? "" : ("_" + slug);
      var paper = documents.nodeByName.get("Paper" + suffix);
      var rollTop = documents.nodeByName.get("RollTop" + suffix);
      var rollBottom = documents.nodeByName.get("RollBottom" + suffix);
      if (!paper || !rollTop || !rollBottom) return null;
      var sep3 = [
        Math.abs(rollTop.position.x - rollBottom.position.x),
        Math.abs(rollTop.position.y - rollBottom.position.y),
        Math.abs(rollTop.position.z - rollBottom.position.z),
      ];
      var axis = 0;
      if (sep3[1] > sep3[axis]) axis = 1;
      if (sep3[2] > sep3[axis]) axis = 2;
      var sep = sep3[axis];
      if (sep < 1e-4) return null;
      if (!paper.geometry.boundingBox) paper.geometry.computeBoundingBox();
      var bb = paper.geometry.boundingBox;
      var paperLen = bb.max.getComponent(axis) - bb.min.getComponent(axis);
      if (!(paperLen > 1e-3)) return null;
      var extra = 0.07 * sep;
      rig.paper = paper;
      rig.rollTop = rollTop;
      rig.rollBottom = rollBottom;
      rig.axis = axis;
      rig.extra = extra;
      rig.paperGrow = 1 + (2 * extra * 0.85) / paperLen;
      rig.topRest = rollTop.position.clone();
      rig.botRest = rollBottom.position.clone();
      rig.topRot = rollTop.rotation.clone();
      rig.botRot = rollBottom.rotation.clone();
      rig.rollAxis = rollAxisOf(rollTop);
      rig.paperRestScale = paper.scale.clone();
      rig.itemRot = itemNode.rotation.clone();
      itemNode.getWorldPosition(tmpVec);
      var sdx = camera.position.x - tmpVec.x;
      var sdz = camera.position.z - tmpVec.z;
      var sl = Math.hypot(sdx, sdz);
      rig.dirX = sl > 1e-4 ? sdx / sl : 0;
      rig.dirZ = sl > 1e-4 ? sdz / sl : 1;
      return rig;
    }
    if (kind === "sheet") {
      var anchor = documents.getAnchor(slug);
      if (!anchor) return null;
      anchor.getWorldPosition(tmpVec);
      var ax = tmpVec.x;
      var ay = tmpVec.y;
      var az = tmpVec.z;
      rig.camPos0 = camera.position.clone();
      // prefers-reduced-motion: движение камеры листа сокращается (30 % от обычного),
      // дуга тоже масштабируется, без overshoot/пружин.
      var sheetMotion = reduceMotion ? 0.3 : 1;
      rig.sheetMotion = sheetMotion;
      rig.arc = SHEET_ARC * sheetMotion;
      rig.camPos1 = new THREE.Vector3(
        rig.camPos0.x + (ax - 0.78 - rig.camPos0.x) * sheetMotion,
        rig.camPos0.y + (Math.max(1.15, ay - 0.03) - rig.camPos0.y) * sheetMotion,
        rig.camPos0.z + (az - rig.camPos0.z) * sheetMotion
      );
      rig.fov0 = camera.fov;
      rig.fov1 = rig.fov0 + (50 - rig.fov0) * sheetMotion;
      rig.yaw0 = camera.rotation.y;
      rig.pitch0 = camera.rotation.x;
      var dx = ax - rig.camPos1.x;
      var dy = ay - rig.camPos1.y;
      var dz = az - rig.camPos1.z;
      var yawT = Math.atan2(-dx, -dz);
      var pitchT = Math.atan2(dy, Math.hypot(dx, dz));
      var yawDelta = yawT - rig.yaw0;
      while (yawDelta > Math.PI) yawDelta -= Math.PI * 2;
      while (yawDelta < -Math.PI) yawDelta += Math.PI * 2;
      rig.yawDelta = yawDelta;
      rig.pitchDelta = pitchT - rig.pitch0;
      return rig;
    }
    return null;
  }

  /* e: 0 — исходное состояние (до осмотра), 1 — полностью раскрыто/приближено;
     bump: добавка только во время открытия («довод» с затуханием). При вызовах
     applyRig(rig, 0) / applyRig(rig, 1) (старт/финиш) bump = 0 — конечные состояния
     и возврат трансформаций точные. */
  function applyRig(rig, e, bump) {
    if (!rig) return;
    var b = typeof bump === "number" ? bump : 0;
    if (rig.kind === "book") {
      if (rig.itemNode) {
        rig.itemNode.position.set(
          rig.itemPos.x + rig.dirX * 0.07 * e,
          rig.itemPos.y + 0.012 * e,
          rig.itemPos.z + rig.dirZ * 0.07 * e
        );
        if (rig.itemRot) {
          // лёгкий наклон-разворот книги к читателю (вокруг осей X/Z к камере + yaw)
          var tilt = INSPECT_TILT * e;
          rig.itemNode.rotation.set(
            rig.itemRot.x + tilt * rig.dirZ,
            rig.itemRot.y + INSPECT_YAW * rig.dirX * e,
            rig.itemRot.z - tilt * rig.dirX
          );
        }
      }
      if (rig.cover) rig.cover.rotation.z = rig.coverRotZ + BOOK_OPEN_ANGLE * (e + b);
      if (rig.pages) {
        // страницы: лёгкий «веер» (2 мм вверх + 0.02 рад вокруг корешка)
        rig.pages.position.copy(rig.pagesPos);
        rig.pages.position.y += 0.002 * (e + b * 0.5);
        rig.pages.rotation.copy(rig.pagesRot);
        rig.pages.rotation.z += 0.02 * (e + b * 0.5);
      }
    } else if (rig.kind === "scroll") {
      var a = rig.axis;
      rig.rollTop.position.setComponent(a, rig.topRest.getComponent(a) + rig.extra * e);
      rig.rollBottom.position.setComponent(a, rig.botRest.getComponent(a) - rig.extra * e);
      rig.paper.scale.setComponent(a, rig.paperRestScale.getComponent(a) * (1 + (rig.paperGrow - 1) * (e + b * 0.35)));
      // валики «проворачиваются» вокруг своей оси навстречу друг другу
      if (rig.topRot) rig.rollTop.rotation.copy(rig.topRot);
      if (rig.botRot) rig.rollBottom.rotation.copy(rig.botRot);
      var spin = RIG_SPIN * (e + b * 0.4);
      if (rig.rollAxis === 0) { rig.rollTop.rotation.x += spin; rig.rollBottom.rotation.x -= spin; }
      else if (rig.rollAxis === 1) { rig.rollTop.rotation.y += spin; rig.rollBottom.rotation.y -= spin; }
      else { rig.rollTop.rotation.z += spin; rig.rollBottom.rotation.z -= spin; }
      if (rig.itemNode && rig.itemRot) {
        // лёгкий доворот свитка к читателю (~2–3°)
        var stilt = INSPECT_TILT * 0.75 * e;
        rig.itemNode.rotation.set(
          rig.itemRot.x + stilt * rig.dirZ,
          rig.itemRot.y + INSPECT_YAW * rig.dirX * e,
          rig.itemRot.z - stilt * rig.dirX
        );
      }
    } else if (rig.kind === "sheet") {
      camera.position.set(
        rig.camPos0.x + (rig.camPos1.x - rig.camPos0.x) * e,
        rig.camPos0.y + (rig.camPos1.y - rig.camPos0.y) * e + (rig.arc || 0) * Math.sin(Math.PI * e),
        rig.camPos0.z + (rig.camPos1.z - rig.camPos0.z) * e
      );
      camera.fov = rig.fov0 + (rig.fov1 - rig.fov0) * e;
      camera.updateProjectionMatrix();
      camera.rotation.set(rig.pitch0 + rig.pitchDelta * e, rig.yaw0 + rig.yawDelta * e, 0);
    }
  }

  function updateInspect(dt) {
    if (!inspect) return;
    inspect.t += dt;
    var k = Math.min(1, inspect.t / inspect.dur);
    var e, bump = 0;
    if (inspect.phase === "open") {
      e = easeInOut(k);
      // лёгкий «довод» крышки/полотна в конце открытия (в пределах ~3–4°);
      // при prefers-reduced-motion — без overshoot/пружин.
      if (!reduceMotion) bump = INSPECT_OVERSHOOT * Math.sin(Math.PI * k) * k * k * k;
    } else {
      e = 1 - easeInOut(k);
    }
    applyRig(inspect.rig, e, bump);
    if (k >= 1) {
      var finished = inspect;
      inspect = null;
      applyRig(finished.rig, finished.phase === "open" ? 1 : 0, 0);
      if (finished.phase === "close") {
        inspectRecord = null;
        // Колесо-FOV (35–75) не должно оставаться после закрытия листа — возвращаем кадровый FOV.
        if (finished.rig && finished.rig.kind === "sheet") {
          camera.fov = fov;
          camera.updateProjectionMatrix();
        }
        if (renderer) renderer.shadowMap.needsUpdate = true;
        state = "explore";
        armCapture();
        syncChrome();
      }
      if (typeof finished.onDone === "function") finished.onDone();
    }
  }

  function startInspectOpen(slug, onDone) {
    var rig = resolveRig(slug);
    if (!rig) return false;
    if (navigation) navigation.cancel();
    inspectRecord = rig;
    inspect = { rig: rig, slug: slug, phase: "open", t: 0, dur: INSPECT_OPEN_SECONDS, onDone: onDone };
    state = "inspect";
    applyRig(rig, 0);
    syncChrome();
    return true;
  }

  function startInspectClose() {
    if (!inspectRecord) {
      state = "explore";
      syncChrome();
      return;
    }
    inspect = { rig: inspectRecord, slug: inspectRecord.slug, phase: "close", t: 0, dur: INSPECT_CLOSE_SECONDS, onDone: null };
    state = "inspect";
    applyRig(inspectRecord, 1);
    syncChrome();
  }

  /* ---------------- действия: читать / подойти ---------------- */
  function openChapter(slug) {
    if (navigation) navigation.exitLock();
    clearHover();
    onOpenChapter(slug);
  }

  /* Писание: сначала короткая 3D-анимация осмотра, затем DOM-читалка.
     У реестра анимации нет — диалог открывается сразу. */
  function requestOpen(slug) {
    if (slug === "registry") {
      openChapter(slug);
      return;
    }
    var started = startInspectOpen(slug, function () { openChapter(slug); });
    if (!started) openChapter(slug);
  }

  function beginApproach(slug) {
    if (!navigation || state !== "explore") return;
    var approach = approachBySlug[slug];
    if (!approach) {
      showStatus("Нет точки подхода для главы «" + (titlesBySlug[slug] || slug) + "». Откройте её через «К главам».");
      return;
    }
    var anchor = documents.getAnchor(slug);
    if (!anchor) {
      showStatus("У главы «" + (titlesBySlug[slug] || slug) + "» нет 3D-предмета. Откройте её через «К главам».");
      return;
    }
    anchor.getWorldPosition(tmpVec);
    var lookAt = [tmpVec.x, tmpVec.y, tmpVec.z];
    clearHover();
    var started = navigation.startRoute({
      goal: approach,
      lookAt: lookAt,
      onPhase: function (phase) {
        state = phase === "turn" ? "inspect" : "approach";
        syncChrome();
      },
      onArrive: function () {
        requestOpen(slug);
      },
      onCancel: function () {
        if (state === "approach" || state === "inspect") state = "explore";
        syncChrome();
      },
      onFail: function () {
        if (state === "approach" || state === "inspect") state = "explore";
        syncChrome();
        showStatus("Путь к главе «" + (titlesBySlug[slug] || slug) + "» перекрыт. Остановитесь и откройте её через «К главам».");
      },
    });
    if (started) {
      state = navigation.routePhase() === "turn" ? "inspect" : "approach";
      syncChrome();
    }
  }

  function activateTarget(hit) {
    if (!hit || !hit.slug) return;
    if (hit.near) requestOpen(hit.slug);
    else beginApproach(hit.slug);
  }

  function handleClick(clientX, clientY) {
    if (paused || isReading() || state !== "explore") return;
    if (armed && !(navigation && navigation.isLocked())) {
      // «Вооружённый» захват: первый клик по сцене возвращает Pointer Lock +
      // полный экран (и пробует запустить музыку) и НЕ выбирает цель в этот клик.
      attemptCapture();
      return;
    }
    var hit = navigation.isLocked() ? pickNdc(0, 0) : pickAtClient(clientX, clientY);
    if (!hit) return;
    activateTarget(hit);
  }

  function onPointerMove(e) {
    cursorPos.x = e.clientX;
    cursorPos.y = e.clientY;
    cursorPos.inside = true;
  }
  function onPointerLeave() {
    cursorPos.inside = false;
  }
  canvas.addEventListener("pointermove", onPointerMove);
  canvas.addEventListener("pointerleave", onPointerLeave);
  trackCleanup(function () {
    canvas.removeEventListener("pointermove", onPointerMove);
    canvas.removeEventListener("pointerleave", onPointerLeave);
  });

  var roomSize = (manifest.room && manifest.room.size) || [10, 4.6, 14];
  navigation = createPreviewNavigation(camera, canvas, {
    eye: start,
    look: startLook,
    colliders: manifest.colliders || [],
    radius: manifest.playerRadius || 0.28,
    bounds: {
      minX: -roomSize[0] / 2 + 0.1,
      maxX: roomSize[0] / 2 - 0.1,
      minZ: -roomSize[2] / 2 + 0.1,
      maxZ: roomSize[2] / 2 - 0.1,
    },
    isPaused: function () { return paused || isReading(); },
    onClick: handleClick,
    onLockChange: handleLockChange,
    onLockError: onLockError,
  });

  function applyView(name) {
    var frame = manifest.frames && manifest.frames[name];
    if (!frame) return false;
    navigation.setView(frame.eye, frame.look);
    camera.fov = frame.fov || fov;
    camera.updateProjectionMatrix();
    if (renderer) renderer.shadowMap.needsUpdate = true;
    clearHover();
    return true;
  }

  function currentHit() {
    if (!navigation) return null;
    if (navigation.isLocked()) return pickNdc(0, 0);
    if (hover && hover.slug) {
      return { slug: hover.slug, near: anchorDistance(hover.slug) <= NEAR_DISTANCE };
    }
    return null;
  }

  function onKeyDown(e) {
    if (paused || isReading()) return;
    var target = e.target;
    if (target && target.tagName) {
      var tag = target.tagName.toUpperCase();
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || target.isContentEditable) return;
    }
    if (state === "approach" || state === "inspect") {
      if (e.key === "Escape") {
        e.preventDefault();
        navigation.cancelRoute("esc");
      }
      return;
    }
    if (state !== "explore") return;
    if (e.code === "KeyE") {
      if (e.repeat) return;
      var hit = currentHit();
      if (hit) {
        e.preventDefault();
        activateTarget(hit);
      }
      return;
    }
    if (debugViewsAllowed) {
      // отладочные виды камеры — только при ?debug в URL (этап 8)
      if (e.code === "Digit1") applyView("door");
      else if (e.code === "Digit2") applyView("altar");
      else if (e.code === "Digit3") applyView("book");
    }
  }
  window.addEventListener("keydown", onKeyDown);
  trackCleanup(function () { window.removeEventListener("keydown", onKeyDown); });

  function resize() {
    var w = window.innerWidth;
    var h = Math.max(window.innerHeight, 1);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
    renderer.setSize(w, h, false);
  }
  resize();
  window.addEventListener("resize", resize);
  trackCleanup(function () { window.removeEventListener("resize", resize); });

  function handleContextLost(e) {
    e.preventDefault();
    stopLoop();
    if (destroyed || contextLost) return;
    contextLost = true;
    // обработчик приложения: вернуть каталог (с текущей главой) и предложить повторный вход
    window.setTimeout(function () {
      if (!destroyed && onContextLost) onContextLost();
    }, 0);
  }
  canvas.addEventListener("webglcontextlost", handleContextLost, false);
  trackCleanup(function () { canvas.removeEventListener("webglcontextlost", handleContextLost, false); });

  state = "explore";
  if (navigation && !navigation.isLocked()) {
    // Этап 12A: захват не активен (прямой заход /?mode=temple или автозапрос
    // отклонён) — свободный курсор + «вооружённый» захват с подсказкой в статусе.
    armCapture();
  }
  syncChrome();
  lastTime = performance.now();
  schedule();

  var debug = {
    scene: scene,
    camera: camera,
    renderer: renderer,
    documents: documents,
    manifest: manifest,
    navigation: navigation,
    setView: applyView,
    lanterns: lanternLights,
    pick: pickNdc,
    getHover: function () { return hover ? { slug: hover.slug, near: hover.near } : null; },
    getState: function () { return state; },
    getInspect: function () {
      if (inspect) return { slug: inspect.slug, phase: inspect.phase, t: inspect.t, dur: inspect.dur };
      if (inspectRecord) return { slug: inspectRecord.slug, phase: "held" };
      return null;
    },
    getMusic: musicInfo,
  };
  Object.defineProperty(debug, "state", { get: function () { return state; } });

  return {
    destroy: destroy,
    setPaused: setPaused,
    resize: resize,
    isPaused: function () { return paused; },
    _debug: debug,
  };
}
