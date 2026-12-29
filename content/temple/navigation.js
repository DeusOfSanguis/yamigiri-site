/* Управление камерой для храма (этапы 3–4).
   - Без захвата мыши: перетаскивание поворачивает, короткий клик (< 5 px)
     выбирает по позиции курсора, колесо — зум.
   - С захватом мыши (Pointer Lock): мышь — обзор, прицел в центре, ЛКМ —
     выбор цели под прицелом. Захват только после жеста, Esc освобождает.
   - Ходьба: WASD/стрелки по KeyboardEvent.code (работает с русской раскладкой),
     скорость 2.1 м/с, диагональ нормализуется, dt ограничен 50 мс.
   - Коллизии: круг радиусом 0.28 м по XZ против прямоугольников manifest,
     скольжение по осям; при blur клавиши сбрасываются.
   - Автоподход: сначала проверка прямого пути; иначе A* по сетке 0.2 м
     (препятствия расширены на радиус, без среза углов), сглаживание только
     видимых отрезков. Затем разворот к точке взгляда. WASD/Esc/blur/потеря
     захвата отменяют маршрут. */
export function createPreviewNavigation(camera, domElement, opts) {
  "use strict";
  opts = opts || {};
  var isPaused = typeof opts.isPaused === "function" ? opts.isPaused : function () { return false; };
  var onClick = typeof opts.onClick === "function" ? opts.onClick : function () {};
  var onLockChange = typeof opts.onLockChange === "function" ? opts.onLockChange : function () {};
  var onLockError = typeof opts.onLockError === "function" ? opts.onLockError : function () {};
  var colliders = Array.isArray(opts.colliders) ? opts.colliders : [];
  var radius = typeof opts.radius === "number" ? opts.radius : 0.28;
  var bounds = opts.bounds || { minX: -4.9, maxX: 4.9, minZ: -6.9, maxZ: 6.9 };

  var WALK_SPEED = 2.1;      // м/с
  var DRAG_SENS = 0.0038;    // рад/px при перетаскивании
  var LOCK_SENS = 0.0022;    // рад/px в захвате мыши
  var CLICK_MOVE_LIMIT = 5;  // px: короче — клик, длиннее — поворот
  var TURN_SECONDS = 0.35;   // разворот к цели после подхода
  var GRID = 0.2;            // шаг сетки A*, м

  var eye = opts.eye || [0, 1.58, 5.6];
  var look = opts.look || [0, 0.82, 2.6];
  var yaw = 0;
  var pitch = 0;
  var eyeY = eye[1];
  var keys = {};
  var drag = null;
  var locked = false;
  var lockClick = null;
  var route = null;
  var listeners = [];

  function applyLook(eyePos, target) {
    eyeY = eyePos[1];
    var dx = target[0] - eyePos[0];
    var dy = target[1] - eyePos[1];
    var dz = target[2] - eyePos[2];
    yaw = Math.atan2(-dx, -dz);
    pitch = Math.atan2(dy, Math.hypot(dx, dz));
    camera.position.set(eyePos[0], eyePos[1], eyePos[2]);
    camera.rotation.order = "YXZ";
    camera.rotation.set(pitch, yaw, 0);
  }
  applyLook(eye, look);

  function on(target, type, fn, opt) {
    target.addEventListener(type, fn, opt);
    listeners.push([target, type, fn, opt]);
  }

  function isTextTarget(target) {
    if (!target || !target.tagName) return false;
    var tag = target.tagName.toUpperCase();
    return tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || target.isContentEditable;
  }

  function isMoveKey(code) {
    return code === "KeyW" || code === "KeyA" || code === "KeyS" || code === "KeyD" ||
      code === "ArrowUp" || code === "ArrowDown" || code === "ArrowLeft" || code === "ArrowRight";
  }

  /* ---------------- коллизии ---------------- */
  function blocked(x, z) {
    if (x < bounds.minX || x > bounds.maxX || z < bounds.minZ || z > bounds.maxZ) return true;
    for (var i = 0; i < colliders.length; i++) {
      var c = colliders[i];
      if (!c || !c.min || !c.max) continue;
      var minX = Math.min(c.min[0], c.max[0]) - radius;
      var maxX = Math.max(c.min[0], c.max[0]) + radius;
      var minZ = Math.min(c.min[1], c.max[1]) - radius;
      var maxZ = Math.max(c.min[1], c.max[1]) + radius;
      if (x > minX && x < maxX && z > minZ && z < maxZ) return true;
    }
    return false;
  }

  /* ---------------- захват мыши (Pointer Lock) ---------------- */
  function isLocked() { return locked; }

  function requestLock() {
    if (locked || isPaused()) return;
    if (typeof domElement.requestPointerLock !== "function") {
      onLockError();
      return;
    }
    try {
      var res = domElement.requestPointerLock();
      if (res && typeof res.catch === "function") {
        res.catch(function () { onLockError(); });
      }
    } catch (err) {
      onLockError();
    }
  }

  function exitLock() {
    if (!locked && document.pointerLockElement !== domElement) return;
    try { document.exitPointerLock(); } catch (err) { /* ignore */ }
  }

  function handleLockChange() {
    var now = document.pointerLockElement === domElement;
    if (now === locked) return;
    locked = now;
    lockClick = null;
    drag = null;
    try { domElement.classList.remove("dragging"); } catch (err) { /* ignore */ }
    if (!locked && route) cancelRoute("unlock");
    onLockChange(locked);
  }

  on(document, "pointerlockchange", handleLockChange);
  on(document, "pointerlockerror", function () { onLockError(); });
  // Захват мог быть запрошен до создания навигации (app.js синхронно в обработчике
  // клика «Войти в храм», этап 12A): подхватываем уже активный Pointer Lock, чтобы
  // pointerlockchange не потерялся, а HUD сразу показал «Освободить курсор».
  if (document.pointerLockElement === domElement) locked = true;
  on(document, "mousemove", function (e) {
    if (!locked || isPaused() || route) return;
    yaw -= (e.movementX || 0) * LOCK_SENS;
    pitch = Math.max(-1.05, Math.min(0.85, pitch - (e.movementY || 0) * LOCK_SENS));
    camera.rotation.set(pitch, yaw, 0);
  });

  /* ---------------- указатель ---------------- */
  on(domElement, "pointerdown", function (e) {
    if (isPaused() || route) return;
    if (locked) {
      if (e.button === 0) lockClick = e.pointerId;
      return;
    }
    drag = { id: e.pointerId, x: e.clientX, y: e.clientY, moved: 0 };
    try { domElement.setPointerCapture(e.pointerId); } catch (err) { /* ignore */ }
    domElement.classList.add("dragging");
  });

  on(domElement, "pointermove", function (e) {
    if (isPaused() || locked || !drag || route) return;
    var mx = e.clientX - drag.x;
    var my = e.clientY - drag.y;
    drag.x = e.clientX;
    drag.y = e.clientY;
    drag.moved += Math.abs(mx) + Math.abs(my);
    yaw -= mx * DRAG_SENS;
    pitch = Math.max(-1.05, Math.min(0.85, pitch - my * DRAG_SENS));
    camera.rotation.set(pitch, yaw, 0);
  });

  on(domElement, "pointerup", function (e) {
    if (locked) {
      if (lockClick === e.pointerId) {
        lockClick = null;
        if (e.button === 0 && !isPaused() && !route) onClick(e.clientX, e.clientY);
      }
      return;
    }
    if (!drag) return;
    var moved = drag.moved;
    drag = null;
    domElement.classList.remove("dragging");
    try { domElement.releasePointerCapture(e.pointerId); } catch (err) { /* ignore */ }
    if (isPaused() || route) return;
    if (moved < CLICK_MOVE_LIMIT) onClick(e.clientX, e.clientY);
  });

  on(domElement, "pointercancel", function () {
    drag = null;
    lockClick = null;
    try { domElement.classList.remove("dragging"); } catch (err) { /* ignore */ }
  });

  on(domElement, "wheel", function (e) {
    if (isPaused()) return;
    e.preventDefault();
    camera.fov = Math.max(35, Math.min(75, camera.fov + e.deltaY * 0.02));
    camera.updateProjectionMatrix();
  }, { passive: false });

  /* ---------------- клавиатура и ходьба ---------------- */
  on(window, "keydown", function (e) {
    if (isPaused() || isTextTarget(e.target)) return;
    if (route && (isMoveKey(e.code) || e.code === "Escape")) cancelRoute("key");
    keys[e.code] = true;
  });
  on(window, "keyup", function (e) { keys[e.code] = false; });
  on(window, "blur", function () {
    keys = {};
    drag = null;
    lockClick = null;
    try { domElement.classList.remove("dragging"); } catch (err) { /* ignore */ }
  });

  function updateWalk(dt) {
    var fwd = 0, strafe = 0;
    if (keys.KeyW || keys.ArrowUp) fwd += 1;
    if (keys.KeyS || keys.ArrowDown) fwd -= 1;
    if (keys.KeyD || keys.ArrowRight) strafe += 1;
    if (keys.KeyA || keys.ArrowLeft) strafe -= 1;
    if (!fwd && !strafe) return;
    var len = Math.hypot(fwd, strafe) || 1;
    fwd /= len;
    strafe /= len;
    var speed = WALK_SPEED * Math.min(dt, 0.05);
    var fx = -Math.sin(yaw);
    var fz = -Math.cos(yaw);
    var rx = Math.cos(yaw);
    var rz = -Math.sin(yaw);
    var mx = (fx * fwd + rx * strafe) * speed;
    var mz = (fz * fwd + rz * strafe) * speed;
    var px = camera.position.x;
    var pz = camera.position.z;
    var nx = px + mx;
    var nz = pz + mz;
    if (!blocked(nx, pz)) px = nx;
    if (!blocked(px, nz)) pz = nz;
    camera.position.set(px, eyeY, pz);
  }

  /* ---------------- поиск пути (сетка 0.2 м + A*) ---------------- */
  var grid = null;

  function ensureGrid() {
    if (grid) return grid;
    var cols = Math.round((bounds.maxX - bounds.minX) / GRID) + 1;
    var rows = Math.round((bounds.maxZ - bounds.minZ) / GRID) + 1;
    var walk = new Uint8Array(cols * rows);
    for (var j = 0; j < rows; j++) {
      var z = bounds.minZ + j * GRID;
      for (var i = 0; i < cols; i++) {
        walk[j * cols + i] = blocked(bounds.minX + i * GRID, z) ? 0 : 1;
      }
    }
    grid = { cols: cols, rows: rows, walk: walk, minX: bounds.minX, minZ: bounds.minZ };
    return grid;
  }

  function nodeX(g, i) { return g.minX + i * GRID; }
  function nodeZ(g, j) { return g.minZ + j * GRID; }
  function walkable(g, i, j) {
    return i >= 0 && j >= 0 && i < g.cols && j < g.rows && g.walk[j * g.cols + i] === 1;
  }

  /* Точная проверка пересечения отрезка с открытым прямоугольником
     (Liang–Barsky): срез углов на доли миллиметра не проходит. */
  function segHitsRect(ax, az, bx, bz, minX, maxX, minZ, maxZ) {
    var dx = bx - ax;
    var dz = bz - az;
    var t0 = 0;
    var t1 = 1;
    if (Math.abs(dx) < 1e-12) {
      if (ax <= minX || ax >= maxX) return false;
    } else {
      var tx1 = (minX - ax) / dx;
      var tx2 = (maxX - ax) / dx;
      if (tx1 > tx2) { var sx = tx1; tx1 = tx2; tx2 = sx; }
      if (tx1 > t0) t0 = tx1;
      if (tx2 < t1) t1 = tx2;
      if (t0 >= t1) return false;
    }
    if (Math.abs(dz) < 1e-12) {
      if (az <= minZ || az >= maxZ) return false;
    } else {
      var tz1 = (minZ - az) / dz;
      var tz2 = (maxZ - az) / dz;
      if (tz1 > tz2) { var sz = tz1; tz1 = tz2; tz2 = sz; }
      if (tz1 > t0) t0 = tz1;
      if (tz2 < t1) t1 = tz2;
      if (t0 >= t1) return false;
    }
    return t1 - t0 > 1e-9;
  }

  /* Прямой просвет между двумя точками XZ (концы внутри комнаты, ни один
     расширенный прямоугольник препятствий не пересекается отрезком). */
  function lineClear(ax, az, bx, bz) {
    if (blocked(ax, az) || blocked(bx, bz)) return false;
    for (var i = 0; i < colliders.length; i++) {
      var c = colliders[i];
      if (!c || !c.min || !c.max) continue;
      var minX = Math.min(c.min[0], c.max[0]) - radius;
      var maxX = Math.max(c.min[0], c.max[0]) + radius;
      var minZ = Math.min(c.min[1], c.max[1]) - radius;
      var maxZ = Math.max(c.min[1], c.max[1]) + radius;
      if (segHitsRect(ax, az, bx, bz, minX, maxX, minZ, maxZ)) return false;
    }
    return true;
  }

  function nearestFreeNode(g, x, z, needSight) {
    var ci = Math.round((x - g.minX) / GRID);
    var cj = Math.round((z - g.minZ) / GRID);
    var best = null;
    var bestD = Infinity;
    var R = 8;
    for (var dj = -R; dj <= R; dj++) {
      for (var di = -R; di <= R; di++) {
        var i = ci + di;
        var j = cj + dj;
        if (!walkable(g, i, j)) continue;
        var nx = nodeX(g, i);
        var nz = nodeZ(g, j);
        var d = (nx - x) * (nx - x) + (nz - z) * (nz - z);
        if (d >= bestD) continue;
        if (needSight && d > 1e-6 && !lineClear(x, z, nx, nz)) continue;
        best = { i: i, j: j };
        bestD = d;
      }
    }
    return best;
  }

  function astar(g, si, sj, gi, gj) {
    var cols = g.cols;
    var total = g.cols * g.rows;
    var start = sj * cols + si;
    var goal = gj * cols + gi;
    if (start === goal) return [[nodeX(g, si), nodeZ(g, sj)]];
    var came = new Int32Array(total);
    came.fill(-1);
    var gScore = new Float64Array(total);
    gScore.fill(Infinity);
    var closed = new Uint8Array(total);
    var heapF = [];
    var heapN = [];
    function push(f, n) {
      var k = heapF.length;
      heapF.push(f);
      heapN.push(n);
      while (k > 0) {
        var p = (k - 1) >> 1;
        if (heapF[p] <= heapF[k]) break;
        var tf = heapF[p]; heapF[p] = heapF[k]; heapF[k] = tf;
        var tn = heapN[p]; heapN[p] = heapN[k]; heapN[k] = tn;
        k = p;
      }
    }
    function pop() {
      var top = heapN[0];
      var lastF = heapF.pop();
      var lastN = heapN.pop();
      if (heapF.length) {
        heapF[0] = lastF;
        heapN[0] = lastN;
        var p = 0;
        for (;;) {
          var l = p * 2 + 1;
          var r = l + 1;
          var m = p;
          if (l < heapF.length && heapF[l] < heapF[m]) m = l;
          if (r < heapF.length && heapF[r] < heapF[m]) m = r;
          if (m === p) break;
          var tf = heapF[p]; heapF[p] = heapF[m]; heapF[m] = tf;
          var tn = heapN[p]; heapN[p] = heapN[m]; heapN[m] = tn;
          p = m;
        }
      }
      return top;
    }
    function heur(i, j) {
      var dx = Math.abs(i - gi);
      var dz = Math.abs(j - gj);
      return Math.max(dx, dz) + (Math.SQRT2 - 1) * Math.min(dx, dz);
    }
    var DIRS = [
      [1, 0, 1], [-1, 0, 1], [0, 1, 1], [0, -1, 1],
      [1, 1, Math.SQRT2], [1, -1, Math.SQRT2], [-1, 1, Math.SQRT2], [-1, -1, Math.SQRT2],
    ];
    gScore[start] = 0;
    push(heur(si, sj), start);
    var found = false;
    while (heapF.length) {
      var cur = pop();
      if (closed[cur]) continue;
      closed[cur] = 1;
      if (cur === goal) { found = true; break; }
      var ci = cur % cols;
      var cj = (cur / cols) | 0;
      for (var k = 0; k < 8; k++) {
        var d = DIRS[k];
        var ni = ci + d[0];
        var nj = cj + d[1];
        if (!walkable(g, ni, nj)) continue;
        var nIdx = nj * cols + ni;
        if (closed[nIdx]) continue;
        var diag = d[0] !== 0 && d[1] !== 0;
        if (diag) {
          // без среза углов: обе смежные клетки свободны и есть прямой просвет
          if (!walkable(g, ci + d[0], cj) || !walkable(g, ci, cj + d[1])) continue;
          if (!lineClear(nodeX(g, ci), nodeZ(g, cj), nodeX(g, ni), nodeZ(g, nj))) continue;
        }
        var tentative = gScore[cur] + d[2];
        if (tentative < gScore[nIdx]) {
          gScore[nIdx] = tentative;
          came[nIdx] = cur;
          push(tentative + heur(ni, nj), nIdx);
        }
      }
    }
    if (!found || came[goal] === -1) return null;
    var out = [];
    var node = goal;
    for (var guard = 0; guard < total; guard++) {
      out.push([nodeX(g, node % cols), nodeZ(g, (node / cols) | 0)]);
      if (node === start) { out.reverse(); return out; }
      node = came[node];
      if (node === -1) return null;
    }
    return null;
  }

  function smoothPath(path) {
    if (!path || path.length <= 2) return path;
    var out = [path[0]];
    var i = 0;
    while (i < path.length - 1) {
      var j = path.length - 1;
      while (j > i + 1 && !lineClear(path[i][0], path[i][1], path[j][0], path[j][1])) j--;
      out.push(path[j]);
      i = j;
    }
    return out;
  }

  /* Возвращает массив точек [[x,z],...] от старта до цели или null, если пути нет. */
  function planPath(fromX, fromZ, toX, toZ) {
    if (blocked(fromX, fromZ) || blocked(toX, toZ)) return null;
    if (lineClear(fromX, fromZ, toX, toZ)) {
      if (Math.hypot(toX - fromX, toZ - fromZ) < 0.01) return [[toX, toZ]];
      return [[fromX, fromZ], [toX, toZ]];
    }
    var g = ensureGrid();
    var s = nearestFreeNode(g, fromX, fromZ, true);
    var t = nearestFreeNode(g, toX, toZ, true);
    if (!s || !t) return null;
    var gridPath = astar(g, s.i, s.j, t.i, t.j);
    if (!gridPath) return null;
    var full = [];
    var sx = nodeX(g, s.i);
    var sz = nodeZ(g, s.j);
    if (Math.hypot(sx - fromX, sz - fromZ) > 0.01) full.push([fromX, fromZ]);
    for (var i = 0; i < gridPath.length; i++) {
      var p = gridPath[i];
      if (!full.length || Math.hypot(p[0] - full[full.length - 1][0], p[1] - full[full.length - 1][1]) > 1e-4) full.push(p);
    }
    var tx = nodeX(g, t.i);
    var tz = nodeZ(g, t.j);
    if (Math.hypot(tx - toX, tz - toZ) > 0.01) full.push([toX, toZ]);
    // сглаживаем только видимые отрезки (lineClear внутри smoothPath)
    return smoothPath(full);
  }

  /* ---------------- автоподход ---------------- */
  function beginTurn() {
    route.phase = "turn";
    route.phaseT = 0;
    var lookAt = route.lookAt;
    if (lookAt) {
      var dx = lookAt[0] - camera.position.x;
      var dy = lookAt[1] - eyeY;
      var dz = lookAt[2] - camera.position.z;
      route.targetYaw = Math.atan2(-dx, -dz);
      route.targetPitch = Math.max(-1.05, Math.min(0.85, Math.atan2(dy, Math.hypot(dx, dz))));
    } else {
      route.targetYaw = yaw;
      route.targetPitch = pitch;
    }
    route.startYaw = yaw;
    route.startPitch = pitch;
    var delta = route.targetYaw - yaw;
    while (delta > Math.PI) delta -= Math.PI * 2;
    while (delta < -Math.PI) delta += Math.PI * 2;
    route.yawDelta = delta;
    if (route.cb && castFn(route.cb.onPhase)) route.cb.onPhase("turn");
  }

  function castFn(fn) { return typeof fn === "function"; }

  function cancelRoute(reason) {
    if (!route) return false;
    var cb = route.cb;
    route = null;
    if (cb && castFn(cb.onCancel)) cb.onCancel(reason || "cancel");
    return true;
  }

  /* options: { goal: [x,z], lookAt: [x,y,z], onPhase("walk"|"turn"), onArrive(), onCancel(reason), onFail() } */
  function startRoute(options) {
    options = options || {};
    if (isPaused() || route) return false;
    var goal = options.goal;
    if (!goal || goal.length < 2) return false;
    var cb = {
      onPhase: options.onPhase,
      onArrive: options.onArrive,
      onCancel: options.onCancel,
      onFail: options.onFail,
    };
    var path = planPath(camera.position.x, camera.position.z, goal[0], goal[1]);
    if (!path || !path.length) {
      if (castFn(cb.onFail)) cb.onFail();
      return false;
    }
    keys = {};
    drag = null;
    lockClick = null;
    try { domElement.classList.remove("dragging"); } catch (err) { /* ignore */ }
    route = {
      path: path,
      idx: 0,
      phase: "walk",
      phaseT: 0,
      cb: cb,
      lookAt: options.lookAt || null,
      targetYaw: yaw,
      targetPitch: pitch,
      startYaw: yaw,
      startPitch: pitch,
      yawDelta: 0,
    };
    if (path.length <= 1 || Math.hypot(camera.position.x - goal[0], camera.position.z - goal[1]) < 0.02) {
      camera.position.set(goal[0], eyeY, goal[1]);
      beginTurn();
    } else if (castFn(cb.onPhase)) {
      cb.onPhase("walk");
    }
    return true;
  }

  function updateRoute(dt) {
    if (route.phase === "turn") {
      route.phaseT += dt;
      var k = Math.min(1, route.phaseT / TURN_SECONDS);
      var e = k * k * (3 - 2 * k);
      yaw = route.startYaw + route.yawDelta * e;
      pitch = route.startPitch + (route.targetPitch - route.startPitch) * e;
      camera.rotation.set(pitch, yaw, 0);
      if (k >= 1) {
        var cb = route.cb;
        route = null;
        if (cb && castFn(cb.onArrive)) cb.onArrive();
      }
      return;
    }
    var speed = WALK_SPEED * Math.min(dt, 0.05);
    var px = camera.position.x;
    var pz = camera.position.z;
    while (speed > 0 && route && route.phase === "walk") {
      var wp = route.path[route.idx];
      var dx = wp[0] - px;
      var dz = wp[1] - pz;
      var dist = Math.hypot(dx, dz);
      if (dist <= speed || dist < 1e-4) {
        px = wp[0];
        pz = wp[1];
        speed -= dist;
        route.idx++;
        if (route.idx >= route.path.length) {
          camera.position.set(px, eyeY, pz);
          beginTurn();
          return;
        }
      } else {
        px += (dx / dist) * speed;
        pz += (dz / dist) * speed;
        speed = 0;
      }
    }
    camera.position.set(px, eyeY, pz);
  }

  /* ---------------- обновление ---------------- */
  function update(dt) {
    if (isPaused() || !dt) return;
    if (route) {
      updateRoute(dt);
      return;
    }
    updateWalk(dt);
  }

  function setView(eyePos, target) {
    if (!eyePos || !target) return false;
    cancel();
    applyLook(eyePos, target);
    return true;
  }

  function cancel() {
    keys = {};
    drag = null;
    lockClick = null;
    if (route) cancelRoute("cancel");
    try { domElement.classList.remove("dragging"); } catch (err) { /* ignore */ }
  }

  function destroy() {
    if (route) { route = null; }
    keys = {};
    drag = null;
    lockClick = null;
    if (locked || document.pointerLockElement === domElement) {
      try { document.exitPointerLock(); } catch (err) { /* ignore */ }
    }
    listeners.forEach(function (item) {
      try { item[0].removeEventListener(item[1], item[2], item[3]); } catch (err) { /* ignore */ }
    });
    listeners = [];
  }

  return {
    update: update,
    cancel: cancel,
    destroy: destroy,
    setView: setView,
    blocked: blocked,
    planPath: planPath,
    startRoute: startRoute,
    cancelRoute: cancelRoute,
    isRouting: function () { return !!route; },
    routePhase: function () { return route ? route.phase : null; },
    isLocked: isLocked,
    requestLock: requestLock,
    exitLock: exitLock,
  };
}
