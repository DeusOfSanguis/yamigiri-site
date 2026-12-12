/* ============================================================================
   Ямигири — мир «Лед Доумы»
   canvas-панорама: по заледённой равнине можно двигаться (перетаскивание,
   WASD, колесо), главы — парящие тома-кристаллы. Клик по тому открывает
   главу в читателе-книге с переходом ледяной коркой.
   ========================================================================== */
(function () {
  "use strict";
  document.documentElement.classList.add("js");

  var CFG = window.YG;
  if (!CFG || !CFG.chapters) return;
  var reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  var canvas = document.getElementById("world");
  var ctx = canvas.getContext("2d");
  var W = 0, H = 0, DPR = Math.min(window.devicePixelRatio || 1, 2);

  /* ---------------- камера и мир ---------------- */
  var WORLD_W = 3800;
  var HORIZON = 0.62;

  var books = CFG.chapters.map(function (c, i) {
    var n = CFG.chapters.length;
    return {
      x: 260 + (i * (WORLD_W - 520)) / Math.max(n - 1, 1),
      depth: 0.78 + (i % 3) * 0.11,
      bob: i * 1.7,
      cfg: c,
    };
  });
  var cam = {
    x: books.length ? books[0].x : WORLD_W / 2,
    zoom: 1,
    targetX: null,
  };
  function clampCam() {
    var half = W / (2 * cam.zoom);
    var min = -200, max = WORLD_W + 200;
    if (books.length) {
      min = Math.min.apply(null, books.map(function (b) { return b.x; })) - half - 90;
      max = Math.max.apply(null, books.map(function (b) { return b.x; })) + half + 90;
    }
    cam.x = Math.max(min, Math.min(max, cam.x));
  }

  /* ---------------- детерминированный рандом ---------------- */
  function rng(seed) {
    var s = seed;
    return function () {
      s = (s * 1664525 + 1013904223) % 4294967296;
      return s / 4294967296;
    };
  }
  var rnd = rng(20261201);

  var stars = [];
  var crystals = [];
  var mountainsFar = [];
  var mountainsNear = [];

  function buildScene() {
    var i;
    stars = [];
    for (i = 0; i < 120; i++) {
      stars.push({
        x: rnd(), y: rnd() * HORIZON,
        r: 0.5 + rnd() * 1.4,
        tw: rnd() * Math.PI * 2,
      });
    }
    crystals = [];
    for (i = 0; i < 46; i++) {
      crystals.push({
        wx: rnd() * WORLD_W,
        depth: 0.35 + rnd() * 0.55,
        h: 60 + rnd() * 150,
        w: 16 + rnd() * 34,
        tilt: (rnd() - 0.5) * 0.5,
        shade: rnd(),
      });
    }
    function ridge(count, baseY, amp, step) {
      var pts = [];
      var x = 0;
      while (x < 2600) {
        pts.push([x, baseY - amp * (0.35 + rnd() * 0.9)]);
        x += step * (0.5 + rnd());
      }
      return pts;
    }
    mountainsFar = ridge(1, HORIZON + 0.02, 0.11, 150);
    mountainsNear = ridge(1, HORIZON + 0.045, 0.085, 110);
  }

  /* ---------------- частицы-снег ---------------- */
  var snow = [];
  function buildSnow() {
    snow = [];
    var n = reduceMotion ? 0 : Math.min(110, Math.floor(W * H / 16000));
    for (var i = 0; i < n; i++) {
      snow.push({
        x: rnd() * W,
        y: rnd() * H,
        r: 0.6 + rnd() * 2.2,
        vy: 0.12 + rnd() * 0.45,
        vx: (rnd() - 0.5) * 0.25,
        a: 0.25 + rnd() * 0.5,
      });
    }
  }

  /* ---------------- resize ---------------- */
  function resize() {
    W = window.innerWidth;
    H = window.innerHeight;
    DPR = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = Math.floor(W * DPR);
    canvas.height = Math.floor(H * DPR);
    canvas.style.width = W + "px";
    canvas.style.height = H + "px";
    ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
    buildScene();
    buildSnow();
    clampCam();
  }

  /* ---------------- ввод: перетаскивание, колесо, клавиши ---------------- */
  var drag = { active: false, x: 0, moved: 0 };

  canvas.addEventListener("pointerdown", function (e) {
    drag.active = true;
    drag.x = e.clientX;
    drag.moved = 0;
    canvas.classList.add("dragging");
    canvas.setPointerCapture(e.pointerId);
  });
  canvas.addEventListener("pointermove", function (e) {
    if (drag.active) {
      var dx = e.clientX - drag.x;
      drag.x = e.clientX;
      drag.moved += Math.abs(dx);
      cam.x += dx / cam.zoom;
      clampCam();
    } else {
      var hit = hitBook(e.clientX, e.clientY);
      canvas.style.cursor = hit ? "pointer" : "grab";
      hover = hit;
    }
  });
  canvas.addEventListener("pointerup", function (e) {
    if (!drag.active) return;
    drag.active = false;
    canvas.classList.remove("dragging");
    if (drag.moved < 8) {
      var hit = hitBook(e.clientX, e.clientY);
      if (hit) openChapter(books.indexOf(hit));
    }
  });
  canvas.addEventListener("wheel", function (e) {
    e.preventDefault();
    var f = e.deltaY < 0 ? 1.12 : 1 / 1.12;
    cam.zoom = Math.max(0.6, Math.min(5, cam.zoom * f));
    clampCam();
  }, { passive: false });

  var keys = {};
  window.addEventListener("keydown", function (e) {
    keys[e.key] = true;
    if (e.key === "Escape" && readerOpen) closeReader();
  });
  window.addEventListener("keyup", function (e) { keys[e.key] = false; });

  /* ---------------- книги: hit-test и экранные координаты ---------------- */
  function bookScreen(b) {
    return {
      x: (b.x - cam.x) * cam.zoom + W / 2,
      y: H * HORIZON + (0.3 - (b.depth - 0.78) * 0.35) * H,
      size: (34 + (b.depth - 0.7) * 60) * cam.zoom,
    };
  }
  var hover = null;
  function hitBook(px, py) {
    var best = null, bestD = Infinity;
    for (var i = 0; i < books.length; i++) {
      var s = bookScreen(books[i]);
      var d = Math.hypot(px - s.x, py - s.y);
      var r = Math.max(s.size * 0.9, 34);
      if (d < r && d < bestD) { bestD = d; best = books[i]; }
    }
    return best;
  }

  /* ---------------- читер: читатель-книга ---------------- */
  var reader = document.getElementById("reader");
  var rBody = document.getElementById("reader-body");
  var rKanji = reader.querySelector(".reader__kanji");
  var rUp = reader.querySelector(".reader__uptitle");
  var rTitle = reader.querySelector(".reader__title");
  var rCount = document.getElementById("reader-count");
  var rPrev = document.getElementById("reader-prev");
  var rNext = document.getElementById("reader-next");
  var readerOpen = false;
  var current = -1;

  function chapterBySlug(slug) {
    for (var i = 0; i < CFG.chapters.length; i++) {
      if (CFG.chapters[i].slug === slug) return i;
    }
    return -1;
  }

  function showReader(i) {
    current = i;
    var c = CFG.chapters[i];
    rKanji.textContent = c.kanji;
    rUp.textContent = c.uptitle || "";
    rTitle.textContent = c.full;
    rBody.innerHTML = c.html || "";
    rCount.textContent = c.n + " / " + String(CFG.chapters.length).padStart(2, "0");
    rPrev.disabled = i <= 0;
    rNext.disabled = i >= CFG.chapters.length - 1;
    reader.hidden = false;
    rBody.scrollTop = 0;
    try { history.replaceState(null, "", "/?b=" + c.slug); } catch (e) {}
  }

  function openChapter(i) {
    if (i < 0 || i >= books.length) return;
    if (readerOpen) { showReader(i); return; }
    crustOver(function () {
      showReader(i);
      crustAway();
    });
    readerOpen = true;
  }

  function closeReader() {
    if (!readerOpen) return;
    readerOpen = false;
    reader.hidden = true;
    try { history.replaceState(null, "", "/"); } catch (e) {}
    crustInThenOver(function () {});
  }

  rPrev.addEventListener("click", function () { openChapter(current - 1); });
  rNext.addEventListener("click", function () { openChapter(current + 1); });
  reader.querySelectorAll("[data-close]").forEach(function (el) {
    el.addEventListener("click", closeReader);
  });
  rBody.addEventListener("click", function (e) {
    var a = e.target.closest && e.target.closest("a[href]");
    if (!a) return;
    var href = a.getAttribute("href") || "";
    var slug = href.replace(/^\.\//, "").replace(/\/+$/, "").split("?")[0];
    var idx = chapterBySlug(slug === "" ? "index" : slug);
    if (idx >= 0) {
      e.preventDefault();
      openChapter(idx);
    }
  });

  /* ---------------- ледяная корка ---------------- */
  var crustEl = document.querySelector(".crust");
  var html = document.documentElement;
  function crustOver(done) {
    if (reduceMotion || !crustEl) { done(); return; }
    html.classList.add("crust-over");
    window.setTimeout(done, 520);
  }
  function crustAway() {
    if (reduceMotion || !crustEl) return;
    html.classList.remove("crust-over");
    html.classList.add("crust-away");
    window.setTimeout(function () { html.classList.remove("crust-away"); }, 650);
  }
  function crustInThenOver(done) {
    if (reduceMotion || !crustEl) { done(); return; }
    html.classList.add("crust-in");
    window.setTimeout(function () {
      html.classList.remove("crust-in");
      html.classList.add("crust-over");
      window.setTimeout(done, 520);
    }, 50);
  }

  /* ---------------- UI: панель глав, заставка ---------------- */
  var panel = document.getElementById("chapters");
  var btnChapters = document.getElementById("btn-chapters");
  btnChapters.addEventListener("click", function () {
    panel.hidden = !panel.hidden;
  });
  panel.querySelectorAll(".chap").forEach(function (btn) {
    btn.addEventListener("click", function () {
      panel.hidden = true;
      openChapter(chapterBySlug(btn.dataset.slug));
    });
  });

  var intro = document.getElementById("intro");
  var introDone = false;
  function dismissIntro() {
    if (introDone) return;
    introDone = true;
    intro.classList.add("is-out");
    var q = new URLSearchParams(location.search).get("b");
    if (q) {
      var idx = chapterBySlug(q);
      if (idx >= 0) window.setTimeout(function () { openChapter(idx); }, 500);
    }
  }
  document.getElementById("btn-enter").addEventListener("click", dismissIntro);
  if (new URLSearchParams(location.search).get("b")) dismissIntro();

  /* ---------------- отрисовка ---------------- */
  var t0 = performance.now();
  var lastT = t0;

  function drawSky() {
    var g = ctx.createLinearGradient(0, 0, 0, H);
    g.addColorStop(0, "#071222");
    g.addColorStop(0.5, "#0a1626");
    g.addColorStop(HORIZON, "#0c1c2e");
    g.addColorStop(1, "#081420");
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, W, H);
  }

  function drawStars(time) {
    for (var i = 0; i < stars.length; i++) {
      var s = stars[i];
      var x = (s.x * W + cam.x * 0.02) % W;
      if (x < 0) x += W;
      var tw = 0.55 + 0.45 * Math.sin(time * 0.0008 + s.tw);
      ctx.globalAlpha = tw * 0.8;
      ctx.fillStyle = "#cfe9ff";
      ctx.beginPath();
      ctx.arc(x, s.y * H, s.r, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.globalAlpha = 1;
  }

  function drawAurora(time) {
    var layers = [
      { y: 0.14, amp: 26, ph: 0, w: 0.0035, a: 0.16, col: "94, 220, 200" },
      { y: 0.22, amp: 34, ph: 1.7, w: 0.0028, a: 0.14, col: "120, 160, 255" },
      { y: 0.1, amp: 20, ph: 3.1, w: 0.0042, a: 0.1, col: "143, 202, 245" },
    ];
    ctx.save();
    ctx.globalCompositeOperation = "lighter";
    for (var l = 0; l < layers.length; l++) {
      var L = layers[l];
      var ph = reduceMotion ? L.ph : time * 0.00018 + L.ph;
      ctx.beginPath();
      ctx.moveTo(0, L.y * H);
      for (var x = 0; x <= W; x += 24) {
        var y = L.y * H
          + Math.sin(x * L.w + ph) * L.amp
          + Math.sin(x * L.w * 2.7 + ph * 1.6) * L.amp * 0.35;
        ctx.lineTo(x, y);
      }
      ctx.lineTo(W, L.y * H + 90);
      ctx.lineTo(0, L.y * H + 90);
      ctx.closePath();
      var g = ctx.createLinearGradient(0, L.y * H - 60, 0, L.y * H + 90);
      g.addColorStop(0, "rgba(" + L.col + ",0)");
      g.addColorStop(0.5, "rgba(" + L.col + "," + L.a + ")");
      g.addColorStop(1, "rgba(" + L.col + ",0)");
      ctx.fillStyle = g;
      ctx.shadowColor = "rgba(" + L.col + "," + (L.a * 1.6) + ")";
      ctx.shadowBlur = 40;
      ctx.fill();
    }
    ctx.restore();
  }

  function drawMoon() {
    var mx = W * 0.82 - cam.x * 0.05;
    var my = H * 0.16;
    var r = Math.min(W, H) * 0.09;
    var g = ctx.createRadialGradient(mx, my, r * 0.3, mx, my, r * 3.2);
    g.addColorStop(0, "rgba(215, 240, 255, 0.9)");
    g.addColorStop(0.25, "rgba(143, 202, 245, 0.35)");
    g.addColorStop(1, "rgba(111, 184, 236, 0)");
    ctx.fillStyle = g;
    ctx.beginPath();
    ctx.arc(mx, my, r * 3.2, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = "#e8f6ff";
    ctx.beginPath();
    ctx.arc(mx, my, r, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = "rgba(143, 202, 245, 0.5)";
    ctx.beginPath();
    ctx.arc(mx + r * 0.3, my - r * 0.15, r * 0.16, 0, Math.PI * 2);
    ctx.arc(mx - r * 0.4, my + r * 0.25, r * 0.1, 0, Math.PI * 2);
    ctx.fill();
  }

  function drawRidge(ridge, horizonY, color, camOffset, time) {
    var tile = 2600;
    var off = -((cam.x * camOffset) % tile + tile) % tile;
    var baseY = horizonY * H;
    ctx.fillStyle = color;
    for (var off2 = off - tile; off2 < W + tile; off2 += tile) {
      ctx.beginPath();
      ctx.moveTo(off2, H);
      ctx.lineTo(off2, baseY);
      for (var i = 0; i < ridge.length; i++) {
        ctx.lineTo(off2 + ridge[i][0], baseY + ridge[i][1] * H);
      }
      ctx.lineTo(off2 + tile, baseY);
      ctx.lineTo(off2 + tile, H);
      ctx.closePath();
      ctx.fill();
    }
  }

  function drawGround() {
    var horizonY = H * HORIZON;
    var g = ctx.createLinearGradient(0, horizonY, 0, H);
    g.addColorStop(0, "rgba(14, 34, 52, 0.95)");
    g.addColorStop(1, "rgba(6, 14, 24, 1)");
    ctx.fillStyle = g;
    ctx.fillRect(0, horizonY, W, H - horizonY);

    ctx.strokeStyle = "rgba(126, 196, 240, 0.16)";
    ctx.lineWidth = 1;
    var shelves = 14;
    for (var k = 1; k <= shelves; k++) {
      var p = k / shelves;
      var y = horizonY + (H - horizonY) * Math.pow(p, 1.8);
      ctx.globalAlpha = 0.12 + p * 0.35;
      ctx.beginPath();
      ctx.moveTo(0, y);
      ctx.lineTo(W, y);
      ctx.stroke();
    }
    ctx.globalAlpha = 0.14;
    var vanishX = W / 2;
    var lines = 26;
    for (var i = -lines; i <= lines; i++) {
      var xTop = vanishX + i * (W / lines) * 0.9 + (cam.x * cam.zoom * 0.06) % (W / lines);
      ctx.beginPath();
      ctx.moveTo(xTop, horizonY);
      ctx.lineTo(vanishX + (xTop - vanishX) * 3.2, H);
      ctx.stroke();
    }
    ctx.globalAlpha = 1;
  }

  function drawCrystals() {
    var horizonY = H * HORIZON;
    for (var i = 0; i < crystals.length; i++) {
      var c = crystals[i];
      var sx = (c.wx - cam.x * 0.55) * cam.zoom + W / 2;
      if (sx < -120 || sx > W + 120) continue;
      var sy = horizonY + (0.05 + c.depth * 0.28) * (H - horizonY);
      var h = c.h * cam.zoom * (0.5 + c.depth * 0.7);
      var w = c.w * cam.zoom * (0.5 + c.depth * 0.7);
      var alpha = 0.22 + c.shade * 0.28;
      ctx.save();
      ctx.translate(sx, sy);
      ctx.rotate(c.tilt);
      ctx.fillStyle = "rgba(143, 202, 245, " + alpha.toFixed(3) + ")";
      ctx.beginPath();
      ctx.moveTo(0, -h);
      ctx.lineTo(w * 0.5, -h * 0.35);
      ctx.lineTo(w * 0.2, 0);
      ctx.lineTo(-w * 0.3, 0);
      ctx.lineTo(-w * 0.5, -h * 0.35);
      ctx.closePath();
      ctx.fill();
      ctx.strokeStyle = "rgba(215, 240, 255, " + (alpha * 0.8).toFixed(3) + ")";
      ctx.lineWidth = 1;
      ctx.stroke();
      ctx.restore();
    }
  }

  function drawBook(b, time, isHover) {
    var s = bookScreen(b);
    if (s.x < -140 || s.x > W + 140) return;
    var pulse = 0.5 + 0.5 * Math.sin(time * 0.002 + b.bob);
    var bobY = reduceMotion ? 0 : Math.sin(time * 0.0016 + b.bob) * 7 * cam.zoom;

    // светящееся кольцо
    var glowR = s.size * (isHover ? 2.0 : 1.5) + pulse * 8 * cam.zoom;
    var g = ctx.createRadialGradient(s.x, s.y + bobY, s.size * 0.3, s.x, s.y + bobY, glowR);
    g.addColorStop(0, "rgba(143, 202, 245, " + (0.32 + pulse * 0.12).toFixed(3) + ")");
    g.addColorStop(1, "rgba(111, 184, 236, 0)");
    ctx.fillStyle = g;
    ctx.beginPath();
    ctx.arc(s.x, s.y + bobY, glowR, 0, Math.PI * 2);
    ctx.fill();

    // летящие кристаллы-спутники
    if (!reduceMotion) {
      var ang = time * 0.0007 + b.bob;
      ctx.fillStyle = "rgba(215, 240, 255, 0.75)";
      for (var k = 0; k < 3; k++) {
        var a = ang + k * (Math.PI * 2 / 3);
        var r = s.size * 1.35;
        ctx.beginPath();
        ctx.arc(s.x + Math.cos(a) * r, s.y + bobY + Math.sin(a) * r * 0.7,
                Math.max(1.5, 2.4 * cam.zoom), 0, Math.PI * 2);
        ctx.fill();
      }
    }

    // коробка-том
    var bw = s.size * 0.95, bh = s.size * 1.25;
    ctx.save();
    ctx.translate(s.x, s.y + bobY);
    if (isHover) { ctx.scale(1.06, 1.06); }

    ctx.shadowColor = "rgba(143, 202, 245, 0.75)";
    ctx.shadowBlur = 24;
    ctx.fillStyle = "#0e2436";
    roundRect(ctx, -bw / 2, -bh / 2, bw, bh, Math.min(bw, bh) * 0.18);
    ctx.fill();
    ctx.shadowBlur = 0;

    // обложка с канзи
    ctx.fillStyle = "rgba(143, 202, 245, " + (0.55 + pulse * 0.2).toFixed(3) + ")";
    ctx.font = "600 " + Math.max(10, s.size * 0.5).toFixed(1) + "px 'Playfair Display', Georgia, serif";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(b.cfg.kanji || "書", 0, -bh * 0.08);

    // корешок и страницы
    ctx.strokeStyle = "rgba(126, 196, 240, 0.5)";
    ctx.lineWidth = Math.max(1, cam.zoom);
    ctx.beginPath();
    ctx.moveTo(-bw / 2 + bw * 0.12, -bh / 2 + bh * 0.1);
    ctx.lineTo(-bw / 2 + bw * 0.12, bh / 2 - bh * 0.1);
    ctx.stroke();
    ctx.strokeStyle = "rgba(215, 240, 255, 0.35)";
    for (var p = 1; p <= 3; p++) {
      ctx.beginPath();
      ctx.moveTo(bw / 2 - bw * 0.06 - p * bw * 0.05, -bh / 2 + bh * 0.18);
      ctx.lineTo(bw / 2 - bw * 0.06 - p * bw * 0.05, bh / 2 - bh * 0.22);
      ctx.stroke();
    }

    // полировка при наведении
    if (isHover) {
      ctx.strokeStyle = "rgba(215, 240, 255, 0.9)";
      ctx.lineWidth = Math.max(1.2, cam.zoom * 1.4);
      roundRect(ctx, -bw / 2, -bh / 2, bw, bh, Math.min(bw, bh) * 0.18);
      ctx.stroke();
    }
    ctx.restore();

    // подпись при наведении
    if (isHover) {
      var label = b.cfg.n + " · " + b.cfg.title;
      ctx.font = "500 " + Math.max(11, 14 * cam.zoom).toFixed(1) + "px Manrope, sans-serif";
      var tw = ctx.measureText(label).width;
      var lx = s.x - tw / 2 - 14, ly = s.y + bobY - bh / 2 - 46 * cam.zoom;
      ctx.fillStyle = "rgba(6, 14, 22, 0.85)";
      ctx.strokeStyle = "rgba(126, 196, 240, 0.5)";
      ctx.lineWidth = 1;
      roundRect(ctx, lx, ly, tw + 28, 30 * cam.zoom, 8);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = "#d7f0ff";
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText(label, s.x, ly + 15 * cam.zoom);
    }
  }

  function roundRect(c, x, y, w, h, r) {
    c.beginPath();
    c.moveTo(x + r, y);
    c.arcTo(x + w, y, x + w, y + h, r);
    c.arcTo(x + w, y + h, x, y + h, r);
    c.arcTo(x, y + h, x, y, r);
    c.arcTo(x, y, x + w, y, r);
    c.closePath();
  }

  function drawSnow() {
    ctx.fillStyle = "#d7f0ff";
    for (var i = 0; i < snow.length; i++) {
      var p = snow[i];
      p.y += p.vy;
      p.x += p.vx + Math.sin((p.y + p.x) * 0.01) * 0.2;
      if (p.y > H) { p.y = -4; p.x = Math.random() * W; }
      if (p.x > W) p.x = 0;
      if (p.x < 0) p.x = W;
      ctx.globalAlpha = p.a;
      ctx.beginPath();
      ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.globalAlpha = 1;
  }

  function drawVignette() {
    var g = ctx.createRadialGradient(
      W / 2, H * 0.55, Math.min(W, H) * 0.4,
      W / 2, H * 0.55, Math.max(W, H) * 0.75
    );
    g.addColorStop(0, "rgba(4, 8, 15, 0)");
    g.addColorStop(1, "rgba(4, 8, 15, 0.55)");
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, W, H);
  }

  /* ---------------- основной цикл ---------------- */
  function frame(now) {
    var dt = Math.min((now - lastT) / 16.7, 3);
    lastT = now;
    var time = now;

    if (keys["a"] || keys["ArrowLeft"]) { cam.x -= 2.6 * dt * cam.zoom; clampCam(); }
    if (keys["d"] || keys["ArrowRight"]) { cam.x += 2.6 * dt * cam.zoom; clampCam(); }

    drawSky();
    drawStars(time);
    drawAurora(time);
    drawMoon();
    drawRidge(mountainsFar, HORIZON + 0.02, "rgba(20, 48, 74, 0.9)", 0.12, time);
    drawRidge(mountainsNear, HORIZON + 0.045, "rgba(14, 38, 58, 0.95)", 0.22, time);
    drawGround();
    drawCrystals();

    var sorted = books.slice().sort(function (a, b) { return a.depth - b.depth; });
    for (var i = 0; i < sorted.length; i++) {
      drawBook(sorted[i], time, sorted[i] === hover);
    }

    drawSnow();
    drawVignette();
    requestAnimationFrame(frame);
  }

  window.addEventListener("resize", resize);
  resize();
  requestAnimationFrame(frame);
})();
