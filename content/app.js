/* ============================================================================
   Ямигири — мир «Лед Доумы» (3D храм)
   Минимальный WebGL-движок без зависимостей: заледённый храм с куполом,
   алтарём и лунным светом; главы — парящие тома на пьедесталах.
   Управление: перетаскивание — обойти храм, WASD — поворот, колесо — зум,
   клик по тому — открыть главу в читателе (с ледяной коркой).
   ========================================================================== */
(function () {
  "use strict";

  var CFG = window.YG;
  if (!CFG || !CFG.chapters) return;
  var reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  var canvas = document.getElementById("world");
  var gl = canvas.getContext("webgl", { antialias: true, alpha: false })
        || canvas.getContext("experimental-webgl", { antialias: true, alpha: false });
  if (!gl) {
    var fb = document.createElement("div");
    fb.className = "nowebgl";
    fb.textContent = "В браузер не удалось запустить 3D-мир Ямигири.";
    document.body.appendChild(fb);
    return;
  }

  /* ---------------- матрицы (column-major) ---------------- */
  function mat4() { return new Float32Array(16); }
  function perspective(out, fovy, aspect, near, far) {
    var f = 1 / Math.tan(fovy / 2), nf = 1 / (near - far);
    out[0] = f / aspect; out[1] = 0; out[2] = 0; out[3] = 0;
    out[4] = 0; out[5] = f; out[6] = 0; out[7] = 0;
    out[8] = 0; out[9] = 0; out[10] = (far + near) * nf; out[11] = -1;
    out[12] = 0; out[13] = 0; out[14] = 2 * far * near * nf; out[15] = 0;
    return out;
  }
  function lookAt(out, eye, center, up) {
    var zx = eye[0] - center[0], zy = eye[1] - center[1], zz = eye[2] - center[2];
    var zl = Math.hypot(zx, zy, zz); zx /= zl; zy /= zl; zz /= zl;
    var xx = up[1] * zz - up[2] * zy, xy = up[2] * zx - up[0] * zz, xz = up[0] * zy - up[1] * zx;
    var xl = Math.hypot(xx, xy, xz) || 1; xx /= xl; xy /= xl; xz /= xl;
    var yx = zy * xz - zz * xy, yy = zz * xx - zx * xz, yz = zx * xy - zy * xx;
    out[0] = xx; out[1] = yx; out[2] = zx; out[3] = 0;
    out[4] = xy; out[5] = yy; out[6] = zy; out[7] = 0;
    out[8] = xz; out[9] = yz; out[10] = zz; out[11] = 0;
    out[12] = -(xx * eye[0] + xy * eye[1] + xz * eye[2]);
    out[13] = -(yx * eye[0] + yy * eye[1] + yz * eye[2]);
    out[14] = -(zx * eye[0] + zy * eye[1] + zz * eye[2]);
    out[15] = 1;
    return out;
  }
  function translate(out, x, y, z) {
    out.fill(0); out[15] = 1; out[12] = x; out[13] = y; out[14] = z; return out;
  }
  function scale(out, sx, sy, sz) {
    out.fill(0); out[0] = sx; out[5] = sy; out[10] = sz; out[15] = 1; return out;
  }
  function rotY(out, a) {
    var c = Math.cos(a), s = Math.sin(a);
    out.fill(0); out[0] = c; out[2] = s; out[8] = -s; out[10] = c; out[15] = 1; return out;
  }
  function rotX(out, a) {
    var c = Math.cos(a), s = Math.sin(a);
    out.fill(0); out[5] = c; out[6] = -s; out[9] = s; out[10] = c; out[15] = 1; return out;
  }
  // mul(out, a, b) -> out = a * b; mul(out, b) -> out = out * b
  function mul(out, a, b) {
    if (b === undefined) { b = a; a = out; }
    var o = [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0];
    for (var c = 0; c < 4; c++) for (var r = 0; r < 4; r++) {
      o[c * 4 + r] = a[r] * b[c * 4] + a[4 + r] * b[c * 4 + 1]
        + a[8 + r] * b[c * 4 + 2] + a[12 + r] * b[c * 4 + 3];
    }
    for (var i = 0; i < 16; i++) out[i] = o[i];
    return out;
  }
  function transformPoint(m, p) {
    var x = p[0], y = p[1], z = p[2];
    return [
      m[0] * x + m[4] * y + m[8] * z + m[12],
      m[1] * x + m[5] * y + m[9] * z + m[13],
      m[2] * x + m[6] * y + m[10] * z + m[14],
    ];
  }

  /* ---------------- геометрия ---------------- */
  function geo(pos, norm, idx, col) {
    return {
      pos: Float32Array.from(pos),
      norm: Float32Array.from(norm),
      idx: Uint16Array.from(idx),
      col: Float32Array.from(col),
      n: idx.length,
    };
  }
  function box(w, h, d, faceColors) {
    var hw = w / 2, hh = h / 2, hd = d / 2;
    var faces = [
      { n: [0, 0, 1], v: [[-hw, -hh, hd], [hw, -hh, hd], [hw, hh, hd], [-hw, hh, hd]] },
      { n: [0, 0, -1], v: [[hw, -hh, -hd], [-hw, -hh, -hd], [-hw, hh, -hd], [hw, hh, -hd]] },
      { n: [0, 1, 0], v: [[-hw, hh, hd], [hw, hh, hd], [hw, hh, -hd], [-hw, hh, -hd]] },
      { n: [0, -1, 0], v: [[-hw, -hh, -hd], [hw, -hh, -hd], [hw, -hh, hd], [-hw, -hh, hd]] },
      { n: [1, 0, 0], v: [[hw, -hh, hd], [hw, -hh, -hd], [hw, hh, -hd], [hw, hh, hd]] },
      { n: [-1, 0, 0], v: [[-hw, -hh, -hd], [-hw, -hh, hd], [-hw, hh, hd], [-hw, hh, -hd]] },
    ];
    var pos = [], norm = [], idx = [], col = [];
    faces.forEach(function (f, fi) {
      var c = faceColors[fi] || faceColors[0];
      f.v.forEach(function (v) {
        pos.push(v[0], v[1], v[2]);
        norm.push(f.n[0], f.n[1], f.n[2]);
        col.push(c[0], c[1], c[2]);
      });
      var b = fi * 4;
      idx.push(b, b + 1, b + 2, b, b + 2, b + 3);
    });
    return geo(pos, norm, idx, col);
  }
  function cyl(r, h, seg, topR, botR) {
    var pos = [], norm = [], idx = [], col = [];
    var dark = [0.30, 0.52, 0.68], light = [0.42, 0.66, 0.84];
    var i, a0, a1, x0, z0, x1, z1;
    for (i = 0; i <= seg; i++) {
      a0 = i / seg * Math.PI * 2;
      a1 = (i + 1) / seg * Math.PI * 2;
      x0 = Math.cos(a0); z0 = Math.sin(a0);
      x1 = Math.cos(a1); z1 = Math.sin(a1);
      var b = pos.length / 3;
      pos.push(x0 * botR, 0, z0 * botR, x1 * botR, 0, z1 * botR,
               x0 * topR, h, z0 * topR, x1 * topR, h, z1 * topR);
      norm.push(x0, 0, z0, x1, 0, z1, x0, 0, z0, x1, 0, z1);
      col.push(dark[0], dark[1], dark[2], dark[0], dark[1], dark[2],
               light[0], light[1], light[2], light[0], light[1], light[2]);
      idx.push(b, b + 1, b + 2, b + 1, b + 3, b + 2);
    }
    return geo(pos, norm, idx, col);
  }
  function cone(r, h, seg) {
    var pos = [], norm = [], idx = [], col = [];
    var i, a0, a1, x0, z0, x1, z1;
    for (i = 0; i <= seg; i++) {
      a0 = i / seg * Math.PI * 2;
      a1 = (i + 1) / seg * Math.PI * 2;
      x0 = Math.cos(a0); z0 = Math.sin(a0);
      x1 = Math.cos(a1); z1 = Math.sin(a1);
      var b = pos.length / 3;
      pos.push(x0 * r, 0, z0 * r, x1 * r, 0, z1 * r, 0, h, 0);
      var nx0 = x0 * 0.86, nz0 = z0 * 0.86, nx1 = x1 * 0.86, nz1 = z1 * 0.86;
      norm.push(nx0, 0.5, nz0, nx1, 0.5, nz1, 0, 1, 0);
      col.push(0.45, 0.70, 0.88, 0.45, 0.70, 0.88, 0.62, 0.84, 0.96);
      idx.push(b, b + 1, b + 2);
    }
    return geo(pos, norm, idx, col);
  }
  function plane(w, d, grid) {
    var hw = w / 2, hd = d / 2, seg = grid;
    var pos = [], norm = [], idx = [], col = [];
    var cA = [0.16, 0.34, 0.52], cB = [0.10, 0.24, 0.40];
    for (var j = 0; j <= seg; j++) for (var i = 0; i <= seg; i++) {
      var x = -hw + i / seg * w, z = -hd + j / seg * d;
      var c = ((i + j) % 2 === 0) ? cA : cB;
      pos.push(x, 0, z);
      norm.push(0, 1, 0);
      col.push(c[0], c[1], c[2]);
    }
    for (j = 0; j < seg; j++) for (i = 0; i < seg; i++) {
      var a = j * (seg + 1) + i, b2 = a + 1, c3 = a + seg + 1, d4 = c3 + 1;
      idx.push(a, b2, c3, b2, d4, c3);
    }
    return geo(pos, norm, idx, col);
  }
  function sphere(r, seg, rings) {
    var pos = [], norm = [], idx = [], col = [];
    for (var j = 0; j <= rings; j++) for (var i = 0; i <= seg; i++) {
      var th = j / rings * Math.PI, ph = i / seg * Math.PI * 2;
      var x = Math.sin(th) * Math.cos(ph) * r, y = Math.cos(th) * r, z = Math.sin(th) * Math.sin(ph) * r;
      pos.push(x, y, z);
      norm.push(x / r, y / r, z / r);
      col.push(0.55, 0.78, 0.92);
    }
    for (j = 0; j < rings; j++) for (i = 0; i < seg; i++) {
      var a = j * (seg + 1) + i, b5 = a + 1, c5 = a + seg + 2, d5 = c5 + 1;
      idx.push(a, b5, c5, b5, d5, c5);
    }
    return geo(pos, norm, idx, col);
  }
  function octa(r) {
    var v = [[0, r, 0], [r, 0, 0], [0, 0, r], [-r, 0, 0], [0, 0, -r], [0, -r, 0]];
    var f = [[0, 1, 2], [1, 3, 2], [2, 3, 4], [2, 4, 5], [0, 2, 5], [1, 2, 3]];
    var pos = [], norm = [], idx = [], col = [];
    f.forEach(function (tri) {
      var n = [0, 0, 0];
      for (var k = 0; k < 3; k++) {
        n[0] += v[tri[k]][0]; n[1] += v[tri[k]][1]; n[2] += v[tri[k]][2];
      }
      var l = Math.hypot(n[0], n[1], n[2]) || 1;
      n = [n[0] / l, n[1] / l, n[2] / l];
      tri.forEach(function (vi) {
        pos.push(v[vi][0], v[vi][1], v[vi][2]);
        norm.push(n[0], n[1], n[2]);
        col.push(0.5, 0.78, 0.92);
      });
      var b = pos.length / 3 - 3;
      idx.push(b, b + 1, b + 2);
    });
    return geo(pos, norm, idx, col);
  }

  /* ---------------- шейдеры ---------------- */
  var VERT = [
    "attribute vec3 aPos; attribute vec3 aNorm; attribute vec3 aCol;",
    "uniform mat4 uProj, uView, uModel;",
    "varying vec3 vN; varying vec3 vC; varying float vDist;",
    "void main() {",
    "  vec4 mv = uView * uModel * vec4(aPos, 1.0);",
    "  vDist = length(mv.xyz);",
    "  vN = normalize(mat3(uView) * aNorm);",
    "  vC = aCol;",
    "  gl_Position = uProj * mv;",
    "}",
  ].join("\n");
  var FRAG = [
    "precision mediump float;",
    "varying vec3 vN; varying vec3 vC; varying float vDist;",
    "uniform vec3 uLightDir; uniform vec3 uAmbient; uniform vec3 uFogColor;",
    "uniform vec3 uEmissive; uniform float uFogDensity;",
    "void main() {",
    "  float diff = max(dot(normalize(vN), normalize(uLightDir)), 0.0);",
    "  vec3 col = vC * (uAmbient + diff * 0.85) + uEmissive;",
    "  float fog = 1.0 - exp(-uFogDensity * uFogDensity * vDist * vDist);",
    "  col = mix(col, uFogColor, clamp(fog, 0.0, 1.0));",
    "  gl_FragColor = vec4(min(col, 1.0), 1.0);",
    "}",
  ].join("\n");
  var SKY_VERT = [
    "attribute vec3 aPos;",
    "uniform mat4 uProj, uView;",
    "varying vec3 vDir;",
    "void main() {",
    "  vec4 vp = uView * vec4(aPos, 1.0);",
    "  vDir = vp.xyz;",
    "  gl_Position = uProj * vp;",
    "}",
  ].join("\n");
  var SKY_FRAG = [
    "precision mediump float;",
    "varying vec3 vDir;",
    "uniform float uTime;",
    "void main() {",
    "  vec3 d = normalize(vDir);",
    "  float y = d.y * 0.5 + 0.5;",
    "  vec3 col = mix(vec3(0.02, 0.05, 0.10), vec3(0.06, 0.14, 0.24), smoothstep(0.0, 1.0, y));",
    "  col = mix(col, vec3(0.10, 0.20, 0.34), smoothstep(0.55, 1.0, y) * 0.8);",
    "  float band = smoothstep(0.55, 0.95, sin(d.x * 2.2 + uTime * 0.25) * 0.5 + 0.5)",
    "             * smoothstep(0.1, 0.7, d.y);",
    "  col += vec3(0.10, 0.42, 0.40) * band * 0.35;",
    "  float band2 = smoothstep(0.5, 0.9, sin(d.x * 1.7 - uTime * 0.18 + 2.0) * 0.5 + 0.5)",
    "              * smoothstep(0.15, 0.75, d.y);",
    "  col += vec3(0.30, 0.34, 0.66) * band2 * 0.22;",
    "  gl_FragColor = vec4(col, 1.0);",
    "}",
  ].join("\n");
  var GLOW_VERT = [
    "attribute vec2 aCorner;",
    "uniform mat4 uProj, uView; uniform vec3 uPos; uniform float uSize;",
    "varying vec2 vCorner;",
    "void main() {",
    "  vCorner = aCorner;",
    "  vec3 viewPos = (uView * vec4(uPos, 1.0)).xyz;",
    "  vec3 right = vec3(uView[0][0], uView[1][0], uView[2][0]);",
    "  vec3 up = vec3(uView[0][1], uView[1][1], uView[2][1]);",
    "  vec3 p = uPos + right * aCorner.x * uSize + up * aCorner.y * uSize;",
    "  gl_Position = uProj * uView * vec4(p, 1.0);",
    "}",
  ].join("\n");
  var GLOW_FRAG = [
    "precision mediump float;",
    "varying vec2 vCorner;",
    "uniform vec3 uGlow;",
    "void main() {",
    "  float d = length(vCorner);",
    "  float a = smoothstep(1.0, 0.0, d) * 0.55;",
    "  gl_FragColor = vec4(uGlow * a, a);",
    "}",
  ].join("\n");
  var POINT_VERT = [
    "attribute vec3 aPos; attribute float aPhase; attribute float aSize;",
    "uniform mat4 uProj, uView; uniform float uTime;",
    "varying float vA;",
    "void main() {",
    "  vec4 mv = uView * vec4(aPos, 1.0);",
    "  gl_Position = uProj * mv;",
    "  gl_PointSize = aSize * (300.0 / max(-mv.z, 1.0));",
    "  vA = 0.35 + 0.45 * sin(uTime * 0.8 + aPhase);",
    "}",
  ].join("\n");
  var POINT_FRAG = [
    "precision mediump float;",
    "varying float vA;",
    "void main() {",
    "  float d = length(gl_PointCoord - vec2(0.5));",
    "  float a = smoothstep(0.5, 0.05, d) * vA;",
    "  gl_FragColor = vec4(0.75, 0.92, 1.0, a);",
    "}",
  ].join("\n");

  function compile(type, src) {
    var s = gl.createShader(type);
    gl.shaderSource(s, src);
    gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) {
      throw new Error(gl.getShaderInfoLog(s));
    }
    return s;
  }
  function program(vs, fs) {
    var p = gl.createProgram();
    gl.attachShader(p, compile(gl.VERTEX_SHADER, vs));
    gl.attachShader(p, compile(gl.FRAGMENT_SHADER, fs));
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) {
      throw new Error(gl.getProgramInfoLog(p));
    }
    return p;
  }
  var progMesh = program(VERT, FRAG);
  var progSky = program(SKY_VERT, SKY_FRAG);
  var progGlow = program(GLOW_VERT, GLOW_FRAG);
  var progPoint = program(POINT_VERT, POINT_FRAG);

  function makeBuffers(g) {
    var buf = { n: g.n };
    ["pos", "norm", "col"].forEach(function (key) {
      if (!g[key]) return;              // у служебных квадов нет нормалей/цвета
      buf[key] = gl.createBuffer();
      gl.bindBuffer(gl.ARRAY_BUFFER, buf[key]);
      gl.bufferData(gl.ARRAY_BUFFER, g[key], gl.STATIC_DRAW);
    });
    buf.idx = gl.createBuffer();
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, buf.idx);
    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, g.idx, gl.STATIC_DRAW);
    return buf;
  }
  function locs(prog, names) {
    var out = {};
    names.forEach(function (n) { out[n] = gl.getUniformLocation(prog, n); });
    return out;
  }
  var LMesh = locs(progMesh, ["aPos", "aNorm", "aCol", "uProj", "uView", "uModel",
    "uLightDir", "uAmbient", "uFogColor", "uEmissive", "uFogDensity"]);
  var LSky = locs(progSky, ["aPos", "uProj", "uView", "uTime"]);
  var LGlow = locs(progGlow, ["aCorner", "uProj", "uView", "uPos", "uSize", "uGlow"]);
  var LPoint = locs(progPoint, ["aPos", "aPhase", "aSize", "uProj", "uView", "uTime"]);

  /* ---------------- сцена: храм ---------------- */
  var TAU = Math.PI * 2;
  var temple = [];   // {buf, model(), emissive}
  var glows = [];    // {pos:fn, size, color}
  var tomes = [];    // {cfg, angle, base:[x,y,z], model}
  var motes = { pos: [], phase: [], size: [] };

  var COL_ICE = [0.42, 0.66, 0.84];
  var COL_DEEP = [0.16, 0.34, 0.52];
  var COL_DARK = [0.10, 0.22, 0.36];

  function add(g, model, emissive) {
    temple.push({ buf: makeBuffers(g), model: model, emissive: emissive || [0, 0, 0] });
  }

  // пол-храма с мозаикой
  add(plane(90, 90, 18), function (m) { return m; }, [0, 0, 0]);
  // платформа
  add(box(24, 0.4, 24, [COL_ICE, COL_ICE, COL_DEEP, COL_DARK, COL_DEEP, COL_DEEP]), function (m) { return m; });
  // кольцо столпов
  var COL_N = 10, COL_R = 10.5;
  for (var ci = 0; ci < COL_N; ci++) {
    var a = ci / COL_N * TAU + 0.12;
    var cx = Math.cos(a) * COL_R, cz = Math.sin(a) * COL_R;
    (function (cx, cz, a) {
      var baseM = mat4(); translate(baseM, cx, 0.2, cz);
      add(cyl(0.38, 5.2, 12), function (m) { return mul(m, baseM); }, [0, 0, 0]);
      add(box(1.5, 0.4, 1.5, [COL_ICE, COL_ICE, COL_DEEP, COL_DARK, COL_DEEP, COL_DEEP]),
          function (m) { var t = mat4(); translate(t, cx, 0.2, cz); return mul(m, t); });
      add(box(1.7, 0.4, 1.7, [COL_ICE, COL_ICE, COL_DEEP, COL_DARK, COL_DEEP, COL_DEEP]),
          function (m) { var t = mat4(); translate(t, cx, 5.4, cz); return mul(m, t); });
      // ледяные шапки столпов
      var capM = mat4(); translate(capM, cx, 5.7, cz);
      add(cone(0.75, 0.9, 8), function (m) { return mul(m, capM); }, [0.10, 0.24, 0.36]);
    })(cx, cz, a);
  }
  // купол над храмом
  var domeBase = mat4(); translate(domeBase, 0, 5.6, 0);
  add(cone(11, 5.5, 14), function (m) { return mul(m, domeBase); }, [0.05, 0.12, 0.20]);
  // алтарь в центре
  (function () {
    var steps = [[3.2, 0.5, 3.2, 0.3], [2.2, 0.5, 2.2, 0.8], [1.3, 0.5, 1.3, 1.3]];
    steps.forEach(function (s, i) {
      var t = mat4(); translate(t, 0, s[3], 0);
      add(box(s[0], s[1], s[0], [COL_ICE, COL_ICE, COL_DEEP, COL_DARK, COL_DEEP, COL_DEEP]),
          function (m) { return mul(m, t); });
    });
    // кристалл вечного света
    add(octa(0.9), function (m) {
      var t = mat4(); translate(t, 0, 2.5, 0);
      return mul(m, t);
    }, [0.30, 0.55, 0.80]);
    glows.push({ pos: function () { return [0, 2.5, 0]; }, size: 2.4, color: [0.35, 0.65, 0.95] });
  })();
  // портал за алтарём
  (function () {
    [[-2.6, -9.5], [2.6, -9.5]].forEach(function (p) {
      add(cyl(0.4, 6.5, 10), function (m) {
        var t = mat4(); translate(t, p[0], 0.2, p[1]); return mul(m, t);
      }, [0, 0, 0]);
    });
    var lintel = mat4(); translate(lintel, 0, 6.6, -9.5);
    add(box(8, 0.6, 1.4, [COL_ICE, COL_ICE, COL_DEEP, COL_DARK, COL_DEEP, COL_DEEP]),
        function (m) { return mul(m, lintel); });
  })();
  // луна в небе и её свет
  var moonPos = [0, 30, -70];
  add(sphere(4.5, 24, 14), function (m) {
    var t = mat4(); translate(t, moonPos[0], moonPos[1], moonPos[2]);
    return mul(m, t);
  }, [0.55, 0.75, 0.95]);
  glows.push({ pos: function () { return moonPos; }, size: 9, color: [0.35, 0.6, 0.9] });
  // кристаллы вокруг
  for (var k = 0; k < 14; k++) {
    var ka = k / 14 * TAU + 0.3;
    var kr = 16 + (k % 4) * 4;
    var kx = Math.cos(ka) * kr, kz = Math.sin(ka) * kr;
    (function (kx, kz, k) {
      var r = 0.8 + (k % 3) * 0.5;
      add(octa(r), function (m) {
        var t = mat4(); translate(t, kx, r + 0.1, kz); return mul(m, t);
      }, [0.06, 0.16, 0.28]);
    })(kx, kz, k);
  }

  /* ---------------- тома-главы ---------------- */
  var TOME_R = 6.8;
  CFG.chapters.forEach(function (c, i) {
    var ang = i / CFG.chapters.length * TAU - Math.PI / 2;
    var x = Math.cos(ang) * TOME_R, z = Math.sin(ang) * TOME_R;
    (function (x, z, i) {
      var baseM = mat4(); translate(baseM, x, 0, z);
      // пьедестал
      add(cyl(0.75, 1.3, 10), function (m) { return mul(m, baseM); }, [0, 0, 0]);
      add(box(1.8, 0.35, 1.8, [COL_ICE, COL_ICE, COL_DEEP, COL_DARK, COL_DEEP, COL_DEEP]),
          function (m) {
            var t = mat4(); translate(t, x, 1.35, z); return mul(m, t);
          });
    })(x, z, i);
    tomes.push({
      cfg: c,
      base: [x, 0, z],
      bob: i * 0.9,
    });
  });

  /* ---------------- моты: снег-лёд ---------------- */
  (function () {
    var rnd = (function () { var s = 77; return function () { s = (s * 1664525 + 1013904223) % 4294967296; return s / 4294967296; }; })();
    var n = reduceMotion ? 60 : 260;
    for (var i = 0; i < n; i++) {
      motes.pos.push(
        (rnd() - 0.5) * 44,
        rnd() * 18,
        (rnd() - 0.5) * 44
      );
      motes.phase.push(rnd() * TAU);
      motes.size.push(1.5 + rnd() * 3.5);
    }
  })();

  /* ---------------- камера ---------------- */
  var cam = { az: 0.6, el: 0.28, radius: 14, target: [0, 2.6, 0], dampAz: 0.6, dampEl: 0.6, dampR: 14 };
  var eye = [0, 0, 0], fwd = [0, 0, -1], right = [1, 0, 0], upv = [0, 1, 0];

  function cameraUpdate() {
    var ce = Math.cos(cam.el), se = Math.sin(cam.el);
    eye[0] = cam.target[0] + cam.radius * ce * Math.sin(cam.az);
    eye[1] = cam.target[1] + cam.radius * se;
    eye[2] = cam.target[2] + cam.radius * ce * Math.cos(cam.az);
    var fl = Math.hypot(cam.target[0] - eye[0], cam.target[1] - eye[1], cam.target[2] - eye[2]);
    fwd = [(cam.target[0] - eye[0]) / fl, (cam.target[1] - eye[1]) / fl, (cam.target[2] - eye[2]) / fl];
    var rr = Math.hypot(fwd[2], fwd[0]);
    right = [fwd[2] / rr, 0, -fwd[0] / rr];
    upv = [
      right[1] * fwd[2] - right[2] * fwd[1],
      right[2] * fwd[0] - right[0] * fwd[2],
      right[0] * fwd[1] - right[1] * fwd[0],
    ];
  }

  /* ---------------- ввод ---------------- */
  var drag = { active: false, x: 0, y: 0, moved: 0 };
  var interacted = false;
  canvas.addEventListener("pointerdown", function (e) {
    drag.active = true; drag.x = e.clientX; drag.y = e.clientY; drag.moved = 0;
    interacted = true;
    canvas.classList.add("dragging");
    canvas.setPointerCapture(e.pointerId);
  });
  canvas.addEventListener("pointermove", function (e) {
    if (drag.active) {
      var dx = e.clientX - drag.x, dy = e.clientY - drag.y;
      drag.x = e.clientX; drag.y = e.clientY;
      drag.moved += Math.abs(dx) + Math.abs(dy);
      cam.az -= dx * 0.005;
      cam.el = Math.max(-0.18, Math.min(1.05, cam.el + dy * 0.005));
    } else {
      var hit = pickTome(e.clientX, e.clientY);
      canvas.style.cursor = hit ? "pointer" : "grab";
      hover = hit;
    }
  });
  canvas.addEventListener("pointerup", function (e) {
    if (!drag.active) return;
    drag.active = false;
    canvas.classList.remove("dragging");
    if (drag.moved < 8) {
      var hit = pickTome(e.clientX, e.clientY);
      if (hit) openChapter(tomes.indexOf(hit));
    }
  });
  canvas.addEventListener("wheel", function (e) {
    e.preventDefault();
    cam.radius = Math.max(5, Math.min(24, cam.radius + e.deltaY * 0.012));
    interacted = true;
  }, { passive: false });

  var keys = {};
  window.addEventListener("keydown", function (e) {
    keys[e.key] = true;
    if (e.key === "Escape" && readerOpen) closeReader();
  });
  window.addEventListener("keyup", function (e) { keys[e.key] = false; });

  /* ---------------- лучи и подсветка ---------------- */
  var hover = null;
  var tip = null;
  function makeTip() {
    tip = document.createElement("div");
    tip.className = "world-tip";
    document.body.appendChild(tip);
  }

  var tanHalf = Math.tan(0.62);
  function pickTome(px, py) {
    var ndcX = (px / W - 0.5) * 2;
    var ndcY = (1 - py / H) * 2 - 1;
    var d = [
      fwd[0] + right[0] * ndcX * tanHalf * (W / H) + upv[0] * ndcY * tanHalf,
      fwd[1] + right[1] * ndcX * tanHalf * (W / H) + upv[1] * ndcY * tanHalf,
      fwd[2] + right[2] * ndcX * tanHalf * (W / H) + upv[2] * ndcY * tanHalf,
    ];
    var dl = Math.hypot(d[0], d[1], d[2]);
    d = [d[0] / dl, d[1] / dl, d[2] / dl];
    var best = null, bestT = Infinity;
    for (var i = 0; i < tomes.length; i++) {
      var t = tomeBase(i);
      var t2 = rayAabb(eye, d, [t[0] - 0.7, t[1] - 0.7, t[2] - 0.7], [t[0] + 0.7, t[1] + 0.7, t[2] + 0.7]);
      if (t2 !== null && t2 < bestT) { bestT = t2; best = tomes[i]; }
    }
    return best;
  }
  function tomeBase(i) {
    var t = tomes[i];
    var bob = reduceMotion ? 0 : Math.sin(performance.now() * 0.0015 + t.bob) * 0.25;
    return [t.base[0], 2.4 + bob, t.base[2]];
  }
  function rayAabb(o, d, mn, mx) {
    var tmin = -Infinity, tmax = Infinity;
    for (var i = 0; i < 3; i++) {
      if (Math.abs(d[i]) < 1e-8) {
        if (o[i] < mn[i] || o[i] > mx[i]) return null;
      } else {
        var t1 = (mn[i] - o[i]) / d[i], t2 = (mx[i] - o[i]) / d[i];
        if (t1 > t2) { var tmp = t1; t1 = t2; t2 = tmp; }
        tmin = Math.max(tmin, t1);
        tmax = Math.min(tmax, t2);
        if (tmin > tmax) return null;
      }
    }
    return tmin > 0 ? tmin : (tmax > 0 ? 0 : null);
  }
  function project(p) {
    var m = mat4();
    mul(m, PROJ, VIEW);
    var clip = transformPoint(m, [p[0], p[1], p[2], 1]);
    var w = m[3] * p[0] + m[7] * p[1] + m[11] * p[2] + m[15];
    if (w <= 0 || clip[2] / w <= 0) return null;
    var ndcX = clip[0] / w;
    var ndcY = clip[1] / w;
    return { x: (ndcX * 0.5 + 0.5) * W, y: (1 - (ndcY * 0.5 + 0.5)) * H };
  }

  /* ---------------- читатель-книга (без изменений) ---------------- */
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
    if (i < 0 || i >= tomes.length) return;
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
  var htmlEl = document.documentElement;
  function crustOver(done) {
    if (reduceMotion || !crustEl) { done(); return; }
    htmlEl.classList.add("crust-over");
    window.setTimeout(done, 520);
  }
  function crustAway() {
    if (reduceMotion || !crustEl) return;
    htmlEl.classList.remove("crust-over");
    htmlEl.classList.add("crust-away");
    window.setTimeout(function () { htmlEl.classList.remove("crust-away"); }, 650);
  }
  function crustInThenOver(done) {
    if (reduceMotion || !crustEl) { done(); return; }
    htmlEl.classList.add("crust-in");
    window.setTimeout(function () {
      htmlEl.classList.remove("crust-in");
      htmlEl.classList.add("crust-over");
      window.setTimeout(done, 520);
    }, 50);
  }

  /* ---------------- UI: панель, заставка ---------------- */
  var panel = document.getElementById("chapters");
  document.getElementById("btn-chapters").addEventListener("click", function () {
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

  /* ---------------- рендер ---------------- */
  var W = 0, H = 0, DPR = 1;
  var PROJ = mat4(), VIEW = mat4(), MODEL = mat4();
  var eyeMat = mat4();
  function identity(m) {
    m.fill(0); m[0] = 1; m[5] = 1; m[10] = 1; m[15] = 1; return m;
  }

  function resize() {
    W = window.innerWidth;
    H = window.innerHeight;
    DPR = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = Math.floor(W * DPR);
    canvas.height = Math.floor(H * DPR);
    canvas.style.width = W + "px";
    canvas.style.height = H + "px";
    gl.viewport(0, 0, canvas.width, canvas.height);
    perspective(PROJ, 0.62, W / H, 0.1, 220);
  }

  function drawMesh(buf, model, emissive) {
    gl.useProgram(progMesh);
    gl.bindBuffer(gl.ARRAY_BUFFER, buf.pos);
    gl.enableVertexAttribArray(LMesh.aPos);
    gl.vertexAttribPointer(LMesh.aPos, 3, gl.FLOAT, false, 0, 0);
    gl.bindBuffer(gl.ARRAY_BUFFER, buf.norm);
    gl.enableVertexAttribArray(LMesh.aNorm);
    gl.vertexAttribPointer(LMesh.aNorm, 3, gl.FLOAT, false, 0, 0);
    gl.bindBuffer(gl.ARRAY_BUFFER, buf.col);
    gl.enableVertexAttribArray(LMesh.aCol);
    gl.vertexAttribPointer(LMesh.aCol, 3, gl.FLOAT, false, 0, 0);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, buf.idx);
    gl.uniformMatrix4fv(LMesh.uProj, false, PROJ);
    gl.uniformMatrix4fv(LMesh.uView, false, VIEW);
    gl.uniformMatrix4fv(LMesh.uModel, false, model);
    gl.uniform3fv(LMesh.uLightDir, lightDirView);
    gl.uniform3fv(LMesh.uAmbient, [0.30, 0.36, 0.44]);
    gl.uniform3fv(LMesh.uFogColor, [0.055, 0.115, 0.195]);
    gl.uniform3fv(LMesh.uEmissive, emissive);
    gl.uniform1f(LMesh.uFogDensity, 0.016);
    gl.drawElements(gl.TRIANGLES, buf.n, gl.UNSIGNED_SHORT, 0);
  }

  var skyBuf = makeBuffers(sphere(120, 20, 12));
  function drawSky() {
    gl.useProgram(progSky);
    gl.disable(gl.DEPTH_TEST);
    gl.depthMask(false);
    gl.cullFace(gl.FRONT);
    gl.enable(gl.CULL_FACE);
    gl.bindBuffer(gl.ARRAY_BUFFER, skyBuf.pos);
    gl.enableVertexAttribArray(LSky.aPos);
    gl.vertexAttribPointer(LSky.aPos, 3, gl.FLOAT, false, 0, 0);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, skyBuf.idx);
    gl.uniformMatrix4fv(LSky.uProj, false, PROJ);
    gl.uniformMatrix4fv(LSky.uView, false, VIEW);
    gl.uniform1f(LSky.uTime, TIME);
    gl.drawElements(gl.TRIANGLES, skyBuf.n, gl.UNSIGNED_SHORT, 0);
    gl.disable(gl.CULL_FACE);
    gl.depthMask(true);
    gl.enable(gl.DEPTH_TEST);
  }

  var glowBuf = null;
  function drawGlows() {
    if (!glowBuf) {
      var c = [-1, -1, 1, -1, -1, 1, 1, 1];
      var g = { pos: Float32Array.from(c), idx: Uint16Array.from([0, 1, 2, 1, 3, 2]), n: 6 };
      glowBuf = makeBuffers(g);
    }
    gl.useProgram(progGlow);
    gl.disable(gl.DEPTH_TEST);
    gl.depthMask(false);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.SRC_ALPHA, gl.ONE);
    gl.bindBuffer(gl.ARRAY_BUFFER, glowBuf.pos);
    gl.enableVertexAttribArray(LGlow.aCorner);
    gl.vertexAttribPointer(LGlow.aCorner, 2, gl.FLOAT, false, 0, 0);
    gl.uniformMatrix4fv(LGlow.uProj, false, PROJ);
    gl.uniformMatrix4fv(LGlow.uView, false, VIEW);
    for (var i = 0; i < glows.length; i++) {
      var g = glows[i];
      gl.uniform3fv(LGlow.uPos, g.pos());
      gl.uniform1f(LGlow.uSize, g.size);
      gl.uniform3fv(LGlow.uGlow, g.color);
      gl.drawElements(gl.TRIANGLES, glowBuf.n, gl.UNSIGNED_SHORT, 0);
    }
    // подсветка томе
    for (var t = 0; t < tomes.length; t++) {
      var p = tomeBase(t);
      gl.uniform3fv(LGlow.uPos, p);
      gl.uniform1f(LGlow.uSize, 1.7);
      gl.uniform3fv(LGlow.uGlow, [0.25, 0.55, 0.9]);
      gl.drawElements(gl.TRIANGLES, glowBuf.n, gl.UNSIGNED_SHORT, 0);
    }
    gl.disable(gl.BLEND);
    gl.depthMask(true);
    gl.enable(gl.DEPTH_TEST);
  }

  var moteBuf = null;
  function drawMotes() {
    if (!moteBuf) {
      moteBuf = {
        pos: Float32Array.from(motes.pos),
        phase: Float32Array.from(motes.phase),
        size: Float32Array.from(motes.size),
        n: motes.pos.length / 3,
      };
      moteBuf.p = gl.createBuffer();
      gl.bindBuffer(gl.ARRAY_BUFFER, moteBuf.p);
      gl.bufferData(gl.ARRAY_BUFFER, moteBuf.pos, gl.STATIC_DRAW);
      moteBuf.ph = gl.createBuffer();
      gl.bindBuffer(gl.ARRAY_BUFFER, moteBuf.ph);
      gl.bufferData(gl.ARRAY_BUFFER, moteBuf.phase, gl.STATIC_DRAW);
      moteBuf.sz = gl.createBuffer();
      gl.bindBuffer(gl.ARRAY_BUFFER, moteBuf.sz);
      gl.bufferData(gl.ARRAY_BUFFER, moteBuf.size, gl.STATIC_DRAW);
    }
    gl.useProgram(progPoint);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.SRC_ALPHA, gl.ONE);
    gl.depthMask(false);
    gl.bindBuffer(gl.ARRAY_BUFFER, moteBuf.p);
    gl.enableVertexAttribArray(LPoint.aPos);
    gl.vertexAttribPointer(LPoint.aPos, 3, gl.FLOAT, false, 0, 0);
    gl.bindBuffer(gl.ARRAY_BUFFER, moteBuf.ph);
    gl.enableVertexAttribArray(LPoint.aPhase);
    gl.vertexAttribPointer(LPoint.aPhase, 1, gl.FLOAT, false, 0, 0);
    gl.bindBuffer(gl.ARRAY_BUFFER, moteBuf.sz);
    gl.enableVertexAttribArray(LPoint.aSize);
    gl.vertexAttribPointer(LPoint.aSize, 1, gl.FLOAT, false, 0, 0);
    gl.uniformMatrix4fv(LPoint.uProj, false, PROJ);
    gl.uniformMatrix4fv(LPoint.uView, false, VIEW);
    gl.uniform1f(LPoint.uTime, TIME);
    gl.drawArrays(gl.POINTS, 0, moteBuf.n);
    gl.disable(gl.BLEND);
    gl.depthMask(true);
  }

  var TIME = 0;
  var lightDirView = new Float32Array([0, 1, 0]);
  var moonDir = normalize3([moonPos[0], moonPos[1], moonPos[2]]);

  function normalize3(v) {
    var l = Math.hypot(v[0], v[1], v[2]) || 1;
    return [v[0] / l, v[1] / l, v[2] / l];
  }

  function frame(now) {
    var dt = Math.min((now - (frame._t || now)) / 16.7, 3);
    frame._t = now;
    TIME = now / 1000;

    if (keys["a"] || keys["ArrowLeft"]) { cam.az -= 0.014 * dt; interacted = true; }
    if (keys["d"] || keys["ArrowRight"]) { cam.az += 0.014 * dt; interacted = true; }
    if (keys["w"] || keys["ArrowUp"]) { cam.el = Math.min(1.05, cam.el + 0.012 * dt); interacted = true; }
    if (keys["s"] || keys["ArrowDown"]) { cam.el = Math.max(-0.18, cam.el - 0.012 * dt); interacted = true; }
    if (!drag.active && !reduceMotion && !readerOpen) cam.az += 0.004 * dt;

    cameraUpdate();
    lookAt(VIEW, eye, cam.target, [0, 1, 0]);

    // свет луны в пространстве зрения
    var lm = transformPoint(VIEW, moonDir);
    lightDirView = new Float32Array(normalize3(lm));

    gl.clearColor(0.02, 0.045, 0.09, 1);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.enable(gl.DEPTH_TEST);

    drawSky();
    drawGlows();

    for (var i = 0; i < temple.length; i++) {
      var obj = temple[i];
      identity(MODEL);
      var m = obj.model(MODEL);
      drawMesh(obj.buf, m, obj.emissive);
    }
    // тома-главы (обложкой смотрят на камеру)
    for (var t = 0; t < tomes.length; t++) {
      var tb = tomes[t];
      var bob = reduceMotion ? 0 : Math.sin(now * 0.0015 + tb.bob) * 0.25;
      var tp = [tb.base[0], 2.4 + bob, tb.base[2]];
      var mm = mat4();
      translate(mm, tp[0], tp[1], tp[2]);
      var toCam = normalize3([eye[0] - tp[0], 0, eye[2] - tp[2]]);
      var rm = mat4();
      rotY(rm, Math.atan2(-toCam[0], toCam[2]));
      var bookM = mat4();
      mul(bookM, mm, rm);
      drawMesh(bookMesh.cover, bookM, [0.16, 0.40, 0.62]);
      drawMesh(bookMesh.pages, bookM, [0.05, 0.14, 0.24]);
    }

    drawMotes();

    // подсказка у тома
    if (tip) {
      if (hover) {
        var p = tomeBase(tomes.indexOf(hover));
        var s = project([p[0], p[1] + 1.2, p[2]]);
        if (s) {
          tip.style.display = "block";
          tip.style.left = s.x + "px";
          tip.style.top = s.y + "px";
          tip.textContent = hover.cfg.n + " · " + hover.cfg.title;
        }
      } else {
        tip.style.display = "none";
      }
    }

    requestAnimationFrame(frame);
  }

  // геометрия тома (обложка + страницы)
  var bookMesh = {
    cover: makeBuffers(box(0.85, 1.0, 0.16,
      [[0.10, 0.26, 0.44], [0.10, 0.26, 0.44], [0.13, 0.32, 0.52],
       [0.06, 0.16, 0.30], [0.13, 0.32, 0.52], [0.13, 0.32, 0.52]])),
    pages: makeBuffers(box(0.78, 0.94, 0.18,
      [[0.52, 0.68, 0.82], [0.52, 0.68, 0.82], [0.58, 0.74, 0.88],
       [0.46, 0.62, 0.78], [0.58, 0.74, 0.88], [0.58, 0.74, 0.88]])),
  };

  window.addEventListener("resize", resize);
  makeTip();
  resize();
  requestAnimationFrame(frame);
})();
