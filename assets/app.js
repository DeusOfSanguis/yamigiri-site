/* ============================================================================
   Ямигири — база: каталог, поиск, читалка, URL и режимы.
   Старый WebGL-храм живёт отдельно в content/temple/main.js и грузится
   динамическим import() только по кнопке «Войти в храм».
   ========================================================================== */
(function () {
  "use strict";

  var CFG = window.YG;
  if (!CFG) return;

  var chapters = Array.isArray(CFG.chapters) ? CFG.chapters : [];
  var siteName = CFG.homeLabel || CFG.name || "Ямигири";
  var bySlug = new Map();
  chapters.forEach(function (c, i) { bySlug.set(c.slug, i); });

  var templates = new Map();
  Array.prototype.forEach.call(document.querySelectorAll("template[data-chapter]"), function (tpl) {
    templates.set(tpl.getAttribute("data-chapter"), tpl);
  });

  /* ---------------- элементы оболочки ---------------- */
  var homeEl = document.getElementById("home");
  var libEl = document.getElementById("library");
  var templeEl = document.getElementById("temple");
  var stageEl = document.getElementById("temple-stage");
  var templeStatus = document.getElementById("temple-status");
  var readerEl = document.getElementById("reader");
  var readerBody = document.getElementById("reader-body");
  var readerFlow = document.getElementById("reader-flow");
  var readerPager = document.getElementById("reader-pager");
  var readerPageCountEl = document.getElementById("reader-page-count");
  var readerPagePrev = document.getElementById("reader-page-prev");
  var readerPageNext = document.getElementById("reader-page-next");
  var registryEl = document.getElementById("registry");
  var registryList = document.getElementById("registry-list");
  var creditsEl = document.getElementById("credits");
  var creditsBody = document.getElementById("credits-body");
  var helpEl = document.getElementById("help");
  var helpTabsEl = document.getElementById("help-tabs");
  var helpBodyEl = document.getElementById("help-body");
  var helpBtn = document.getElementById("btn-temple-help");
  var readerCount = document.getElementById("reader-count");
  var readerPrev = document.getElementById("reader-prev");
  var readerNext = document.getElementById("reader-next");
  var fastArticle = document.getElementById("fast-article");
  var fastBody = document.getElementById("fast-body");
  var fastCount = document.getElementById("fast-count");
  var fastPrev = document.getElementById("fast-prev");
  var fastNext = document.getElementById("fast-next");
  var placeholder = document.getElementById("lib-placeholder");
  var tocList = document.getElementById("toc-list");
  var libEmpty = document.getElementById("lib-empty");
  var libNotice = document.getElementById("lib-notice");
  var searchInput = document.getElementById("search-input");
  var fastTitle = document.getElementById("fast-title");
  var libCatalogTitle = document.getElementById("lib-catalog-title");
  var libTopEl = document.querySelector(".lib__top");

  var state = {
    mode: "home",        // home | library | temple
    slug: null,          // открытая глава в быстром режиме
    overlaySlug: null,   // открытая глава поверх храма
    query: "",
    notice: "",
    pendingBlock: null,
    direct: false,
    lastFocus: null,
    registryOpen: false,
    registryFocus: null,
    creditsOpen: false,
    creditsFocus: null,
    helpOpen: false,
    helpFocus: null,
    initializing: false
  };

  /* ---------------- поиск по шаблонам глав ---------------- */
  var BLOCK_SELECTOR = "h2,h3,h4,p,li,blockquote";

  function norm(value) {
    return String(value || "")
      .replace(/\s+/g, " ")
      .trim()
      .toLowerCase()
      .replace(/ё/g, "е");
  }

  var searchIndex = chapters.map(function (c, i) {
    var tpl = templates.get(c.slug);
    var root = tpl ? tpl.content : null;
    var fullText = root ? (root.textContent || "") : "";
    var titleText = [c.title, c.full, c.uptitle].filter(Boolean).join(" ");
    var blocks = [];
    if (root) {
      var els = root.querySelectorAll(BLOCK_SELECTOR);
      for (var j = 0; j < els.length; j++) {
        var raw = String(els[j].textContent || "").replace(/\s+/g, " ").trim();
        if (raw) blocks.push({ raw: raw, norm: norm(raw) });
      }
    }
    return {
      idx: i,
      chapter: c,
      fullNorm: norm(titleText + " " + fullText),
      blocks: blocks
    };
  });

  function makeSnippet(raw, tokens, queryNorm) {
    var display = String(raw || "").replace(/\s+/g, " ").trim();
    if (!display) return "";
    var lower = display.toLowerCase().replace(/ё/g, "е");
    var pos = lower.indexOf(queryNorm);
    var token = queryNorm;
    if (pos < 0) {
      for (var i = 0; i < tokens.length; i++) {
        var p = lower.indexOf(tokens[i]);
        if (p >= 0) { pos = p; token = tokens[i]; break; }
      }
    }
    if (pos < 0) return display.length > 150 ? display.slice(0, 150) + "…" : display;
    var start = Math.max(0, pos - 48);
    var end = Math.min(display.length, pos + token.length + 96);
    return (start > 0 ? "…" : "") + display.slice(start, end) + (end < display.length ? "…" : "");
  }

  function searchChapters(rawQuery) {
    var q = norm(rawQuery);
    var tokens = q ? q.split(" ").filter(Boolean) : [];
    if (!tokens.length) {
      return {
        query: q,
        tokens: tokens,
        results: searchIndex.map(function (entry) {
          return { entry: entry, block: null, snippet: "" };
        })
      };
    }
    var results = [];
    searchIndex.forEach(function (entry) {
      var matchAll = tokens.every(function (tok) {
        return entry.fullNorm.indexOf(tok) >= 0;
      });
      if (!matchAll) return;
      var blockIdx = null;
      var snippet = "";
      var b;
      for (b = 0; b < entry.blocks.length; b++) {
        if (entry.blocks[b].norm.indexOf(q) >= 0) {
          blockIdx = b;
          snippet = makeSnippet(entry.blocks[b].raw, tokens, q);
          break;
        }
      }
      if (blockIdx === null) {
        for (b = 0; b < entry.blocks.length; b++) {
          var bn = entry.blocks[b].norm;
          var hasAll = tokens.every(function (tok) { return bn.indexOf(tok) >= 0; });
          if (hasAll) {
            blockIdx = b;
            snippet = makeSnippet(entry.blocks[b].raw, tokens, q);
            break;
          }
        }
      }
      if (blockIdx === null) {
        snippet = entry.chapter.title || entry.chapter.full || "";
      }
      results.push({ entry: entry, block: blockIdx, snippet: snippet });
    });
    return { query: q, tokens: tokens, results: results };
  }

  /* Оглавление пересоздаётся только при смене запроса. При обычных
     открытиях/закрытиях главы и resize узлы кнопок остаются прежними,
     чтобы не терять фокус; меняются только is-active/aria-current. */
  var tocBuilt = false;
  var tocQuery = null;

  function updateTocActive() {
    var btns = tocList.children;
    for (var i = 0; i < btns.length; i++) {
      var btn = btns[i];
      var active = !!state.slug && btn.dataset.slug === state.slug;
      btn.classList.toggle("is-active", active);
      if (active) btn.setAttribute("aria-current", "page");
      else btn.removeAttribute("aria-current");
    }
  }

  function clearSearch() {
    searchInput.value = "";
    state.query = "";
    if (state.notice) {
      state.notice = "";
      libNotice.hidden = true;
      libNotice.textContent = "";
    }
    renderToc();
    try { searchInput.focus(); } catch (err) { /* ignore */ }
  }

  function renderToc() {
    if (searchInput.value !== state.query) searchInput.value = state.query;
    searchInput.disabled = !chapters.length;

    libNotice.hidden = !state.notice;
    libNotice.textContent = state.notice || "";

    if (tocBuilt && tocQuery === state.query) {
      updateTocActive();
      return;
    }
    tocBuilt = true;
    tocQuery = state.query;

    var res = searchChapters(state.query);
    while (tocList.firstChild) tocList.removeChild(tocList.firstChild);

    if (!res.results.length) {
      libEmpty.hidden = false;
      libEmpty.textContent = "";
      var emptyMsg = document.createElement("span");
      emptyMsg.textContent = !chapters.length
        ? "Глав пока нет."
        : "По запросу ничего не найдено. Попробуйте другое слово.";
      libEmpty.appendChild(emptyMsg);
      if (chapters.length) {
        var clearBtn = document.createElement("button");
        clearBtn.type = "button";
        clearBtn.className = "lib__empty-btn";
        clearBtn.textContent = "Очистить поиск";
        clearBtn.addEventListener("click", clearSearch);
        libEmpty.appendChild(clearBtn);
      }
      return;
    }
    libEmpty.hidden = true;
    libEmpty.textContent = "";

    var frag = document.createDocumentFragment();
    res.results.forEach(function (r) {
      var c = r.entry.chapter;
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "chap";
      var active = state.slug === c.slug;
      if (active) {
        btn.classList.add("is-active");
        btn.setAttribute("aria-current", "page");
      }
      btn.dataset.slug = c.slug;
      if (r.block !== null) btn.dataset.block = String(r.block);

      var kanji = document.createElement("i");
      kanji.className = "chap__kanji";
      kanji.setAttribute("lang", "ja");
      kanji.setAttribute("aria-hidden", "true");
      kanji.textContent = c.kanji || "";

      var num = document.createElement("b");
      num.textContent = c.n;

      var textWrap = document.createElement("span");
      textWrap.className = "chap__text";
      var title = document.createElement("span");
      title.className = "chap__title";
      title.textContent = c.title;
      textWrap.appendChild(title);
      if (r.snippet) {
        var snippet = document.createElement("span");
        snippet.className = "chap__snippet";
        snippet.textContent = r.snippet;
        textWrap.appendChild(snippet);
      }

      btn.appendChild(kanji);
      btn.appendChild(num);
      btn.appendChild(textWrap);
      frag.appendChild(btn);
    });
    tocList.appendChild(frag);
  }

  /* ---------------- отрисовка главы ---------------- */
  function populateHeader(root, c) {
    var kanji = root.querySelector(".reader__kanji");
    var up = root.querySelector(".reader__uptitle");
    var title = root.querySelector(".reader__title");
    if (kanji) kanji.textContent = c.kanji || "";
    if (up) up.textContent = c.uptitle || "";
    if (title) title.textContent = c.full || c.title || "";
  }

  function renderChapterBody(container, c) {
    var tpl = templates.get(c.slug);
    while (container.firstChild) container.removeChild(container.firstChild);
    if (!tpl) {
      var p = document.createElement("p");
      p.textContent = "Текст главы недоступен.";
      container.appendChild(p);
      return;
    }
    container.appendChild(tpl.content.cloneNode(true));
  }

  function renderedBlocks(container) {
    var all = container.querySelectorAll(BLOCK_SELECTOR);
    var out = [];
    for (var i = 0; i < all.length; i++) {
      if (String(all[i].textContent || "").trim()) out.push(all[i]);
    }
    return out;
  }

  function scrollToBlock(container, blockIndex) {
    if (blockIndex === null || blockIndex === undefined || blockIndex < 0) return;
    var blocks = renderedBlocks(container);
    var target = blocks[blockIndex];
    if (!target) return;
    window.requestAnimationFrame(function () {
      window.requestAnimationFrame(function () {
        try {
          target.scrollIntoView({ block: "center", behavior: "auto" });
        } catch (err) {
          target.scrollIntoView();
        }
        target.classList.add("is-hit");
        window.setTimeout(function () { target.classList.remove("is-hit"); }, 1600);
      });
    });
  }

  function setTitle(chapterTitle) {
    // Главная — тот же заголовок, что статический <title> сборки («Ямигири — Культ Вечного Рая»),
    // каталог и главы — с тем же коротким именем («Каталог — ЯМИГИРИ», «Шрамы — ЯМИГИРИ»).
    document.title = chapterTitle
      ? chapterTitle + " — " + siteName
      : (CFG.title || CFG.name || siteName);
  }

  var fastRenderedSlug = null;
  var overlayRenderedSlug = null;

  function renderFastArticle(c, slug) {
    var idx = bySlug.get(slug);
    populateHeader(fastArticle, c);
    if (fastRenderedSlug !== slug) {
      renderChapterBody(fastBody, c);
      fastRenderedSlug = slug;
    }
    fastCount.textContent = c.n + " / " + String(chapters.length).padStart(2, "0");
    fastPrev.disabled = idx === undefined || idx <= 0;
    fastNext.disabled = idx === undefined || idx >= chapters.length - 1;
  }

  /* ---------------- писания в храме: книга с разворотом / свиток / лист ---------------- */
  var KINDS = CFG.kinds || {};
  var readerKind = "scroll";
  var readerPaged = false;
  var readerPage = 0;
  var readerPages = 1;
  var readerStep = 0;

  function kindOf(slug) {
    var k = KINDS[slug];
    return (k === "book" || k === "scroll" || k === "sheet") ? k : "scroll";
  }

  /* Разворот книги (CSS columns) только для kind=book и достаточной ширины.
     На узком экране, при увеличенном тексте и проблемах вёрстки — прокрутка.
     Порог ширины колонки 270px; поля/зазор/ширина книги берутся из CSS
     (getComputedStyle), а не дублируются числами. */
  var MIN_COLUMN_WIDTH = 270;

  function applyReaderPage() {
    if (!readerPaged) return;
    readerFlow.style.transform = "translateX(" + (-readerPage * readerStep) + "px)";
    readerPageCountEl.textContent = "Страница " + (readerPage + 1) + " из " + readerPages;
    readerPagePrev.disabled = readerPage <= 0;
    readerPageNext.disabled = readerPage >= readerPages - 1;
  }

  function layoutOverlayReader(resetPage) {
    if (readerEl.hidden || state.mode !== "temple" || !state.overlaySlug) return;
    readerEl.dataset.kind = readerKind;
    var wantPaged = false;
    var pages = 1;
    var step = 0;
    if (readerKind === "book" && window.innerWidth >= 760) {
      var fs = parseFloat(window.getComputedStyle(readerFlow).fontSize) || 16;
      if (fs <= 21.5) {
        // Сначала показать пейджер и включить разворот: пейджер меняет высоту
        // колонок, поэтому мерить scrollWidth/clientWidth нужно уже с ним.
        readerEl.classList.add("is-paged");
        readerPager.hidden = false;
        readerFlow.style.transform = "translateX(0px)";
        var cs = window.getComputedStyle(readerFlow);
        var padL = parseFloat(cs.paddingLeft) || 0;
        var padR = parseFloat(cs.paddingRight) || 0;
        var gap = parseFloat(cs.columnGap) || 0;
        var width = readerBody.clientWidth;
        var colW = (width - padL - padR - gap) / 2;
        step = 2 * (colW + gap);
        // «проблемы вёрстки»: блок шире колонки → переключаемся на прокрутку
        var blocks = readerFlow.children;
        var tooWide = false;
        for (var bi = 0; bi < blocks.length && !tooWide; bi++) {
          if (blocks[bi].scrollWidth > colW + 3) tooWide = true;
        }
        if (colW >= MIN_COLUMN_WIDTH && step > 0 && !tooWide) {
          wantPaged = true;
          var cols = Math.max(2, Math.round((readerFlow.scrollWidth - padL - padR + gap) / (colW + gap)));
          pages = Math.max(1, Math.ceil(cols / 2));
        }
      }
    }
    if (!wantPaged) {
      readerEl.classList.remove("is-paged");
      readerFlow.style.transform = "";
      readerPaged = false;
      readerPages = 1;
      readerPage = 0;
      readerStep = 0;
      readerPager.hidden = true;
      readerPageCountEl.textContent = "";
      readerPagePrev.disabled = true;
      readerPageNext.disabled = true;
      return;
    }
    readerPaged = true;
    readerPages = pages;
    readerStep = step;
    if (resetPage) readerPage = 0;
    if (readerPage > readerPages - 1) readerPage = readerPages - 1;
    if (readerPage < 0) readerPage = 0;
    readerPager.hidden = false;
    applyReaderPage();
  }

  function flipReaderPage(delta) {
    if (!readerPaged || readerEl.hidden) return false;
    var next = readerPage + delta;
    if (next < 0 || next >= readerPages) return false;
    readerPage = next;
    applyReaderPage();
    return true;
  }

  /* Пересчёт разворота после загрузки шрифтов / resize. */
  function refreshOverlayLayout() {
    if (readerEl.hidden || state.mode !== "temple" || !state.overlaySlug) return;
    layoutOverlayReader(false);
  }

  function showReaderOverlay(c, slug) {
    var idx = bySlug.get(slug);
    var slugChanged = overlayRenderedSlug !== slug;
    populateHeader(readerEl, c);
    if (slugChanged) {
      renderChapterBody(readerFlow, c);
      overlayRenderedSlug = slug;
      readerKind = kindOf(slug);
      readerPage = 0;
      readerFlow.style.transform = "";
    }
    readerCount.textContent = c.n + " / " + String(chapters.length).padStart(2, "0");
    readerPrev.disabled = idx === undefined || idx <= 0;
    readerNext.disabled = idx === undefined || idx >= chapters.length - 1;
    readerEl.dataset.kind = readerKind;
    if (readerEl.hidden) {
      readerEl.hidden = false;
      readerEl.classList.add("is-open");
      layoutOverlayReader(false);
      // сброс прокрутки — уже после показа и раскладки (у скрытого элемента
      // присваивание scrollTop не сохраняется)
      if (slugChanged) readerBody.scrollTop = 0;
      window.setTimeout(function () {
        try { readerEl.focus({ preventScroll: true }); } catch (err) { readerEl.focus(); }
      }, 0);
    } else {
      layoutOverlayReader(false);
      if (slugChanged) readerBody.scrollTop = 0;
    }
  }

  function hideReaderOverlay() {
    if (!readerEl.hidden) readerEl.hidden = true;
    readerEl.classList.remove("is-open");
    overlayRenderedSlug = null;
    readerPaged = false;
    readerEl.classList.remove("is-paged");
    readerFlow.style.transform = "";
    readerPager.hidden = true;
    readerPageCountEl.textContent = "";
    delete readerEl.dataset.kind;
  }

  function renderRegistry() {
    while (registryList.firstChild) registryList.removeChild(registryList.firstChild);
    if (!chapters.length) {
      var empty = document.createElement("p");
      empty.className = "lib__empty";
      empty.textContent = "Глав пока нет.";
      registryList.appendChild(empty);
      return;
    }
    var frag = document.createDocumentFragment();
    chapters.forEach(function (c) {
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "chap";
      btn.dataset.slug = c.slug;
      var kanji = document.createElement("i");
      kanji.className = "chap__kanji";
      kanji.setAttribute("lang", "ja");
      kanji.setAttribute("aria-hidden", "true");
      kanji.textContent = c.kanji || "";
      var num = document.createElement("b");
      num.textContent = c.n;
      var text = document.createElement("span");
      text.className = "chap__text";
      var title = document.createElement("span");
      title.className = "chap__title";
      title.textContent = c.title;
      text.appendChild(title);
      btn.appendChild(kanji);
      btn.appendChild(num);
      btn.appendChild(text);
      frag.appendChild(btn);
    });
    registryList.appendChild(frag);
  }

  function hideRegistryOverlay() {
    if (!registryEl.hidden) registryEl.hidden = true;
    registryEl.classList.remove("is-open");
  }

  function showRegistryOverlayEl() {
    if (registryEl.hidden) {
      registryEl.hidden = false;
      registryEl.classList.add("is-open");
    }
  }

  function openRegistryOverlay() {
    if (state.mode !== "temple" || state.overlaySlug) return;
    if (!state.registryOpen) {
      state.registryFocus = stageEl.querySelector("canvas") || focusCandidate(document.activeElement);
      state.registryOpen = true;
    }
    renderRegistry();
    updateLayout();
    window.setTimeout(function () {
      try { registryEl.focus({ preventScroll: true }); } catch (err) { registryEl.focus(); }
    }, 0);
  }

  function closeRegistryOverlay() {
    if (!state.registryOpen) return;
    var focusTarget = state.registryFocus;
    state.registryOpen = false;
    state.registryFocus = null;
    updateLayout();
    focusReturn(focusTarget);
  }

  /* body/html не считаем целью фокуса: .focus() на них формально «успешен»,
     но activeElement остаётся body — такой кандидат не принимается. */
  function focusCandidate(el) {
    if (!el || el === document.body || el === document.documentElement) return null;
    return el;
  }

  function isFocusableVisible(el) {
    if (!el || !el.isConnected) return false;
    if (el === document.body || el === document.documentElement) return false;
    if (el.closest && el.closest("[hidden]")) return false;
    if (el.getClientRects && el.getClientRects().length) return true;
    return el.offsetWidth > 0 || el.offsetHeight > 0;
  }

  function focusSilently(el) {
    if (!isFocusableVisible(el) || typeof el.focus !== "function") return false;
    try {
      el.focus({ preventScroll: true });
      if (document.activeElement === el) return true;
    } catch (err) { /* fallback */ }
    try {
      el.focus();
      if (document.activeElement === el) return true;
    } catch (err2) { /* ignore */ }
    return false;
  }

  /* Кнопка главы в оглавлении (если есть) или поле поиска. */
  function tocButtonFor(slug) {
    if (!slug) return null;
    var btns = tocList.querySelectorAll(".chap");
    for (var i = 0; i < btns.length; i++) {
      if (btns[i].dataset.slug === slug) return btns[i];
    }
    return null;
  }

  function focusCatalogReturn(slug) {
    if (focusSilently(tocButtonFor(slug))) return;
    focusSilently(searchInput);
  }

  /* Фокус в открытую статью быстрого режима (заголовок h1 с tabindex=-1). */
  function focusFastTitle() {
    if (!fastTitle) return;
    if (focusSilently(fastTitle)) return;
    window.setTimeout(function () { focusSilently(fastTitle); }, 0);
  }

  /* Возврат фокуса к инициатору диалога; если инициатор недоступен —
     разумный запасной элемент текущего экрана (каталог/главная/храм). */
  function focusReturn(el) {
    if (focusSilently(el)) return;
    var view = effectiveView();
    var fallback = null;
    if (view === "library") {
      fallback = (state.slug && tocButtonFor(state.slug)) || searchInput;
    } else if (view === "home") {
      fallback = homeEl.querySelector("#btn-enter-temple") || homeEl.querySelector("[data-credits-open]");
    } else {
      fallback = document.getElementById("btn-temple-catalog");
    }
    focusSilently(fallback);
  }

  /* ---------------- титры «Авторы» (включая музыку CC BY) ---------------- */
  var CREDIT_GROUPS = [
    ["audio", "Музыка"],
    ["models", "Модели и архитектура"],
    ["textures", "Текстуры"],
    ["libraries", "Библиотеки"]
  ];

  function externalLink(url, text) {
    var a = document.createElement("a");
    a.href = url;
    a.target = "_blank";
    a.rel = "noopener noreferrer";
    a.textContent = text;
    return a;
  }

  function renderCredits() {
    while (creditsBody.firstChild) creditsBody.removeChild(creditsBody.firstChild);
    var credits = CFG.credits || {};
    CREDIT_GROUPS.forEach(function (group) {
      var items = Array.isArray(credits[group[0]]) ? credits[group[0]] : [];
      if (!items.length) return;
      var sec = document.createElement("section");
      sec.className = "credits__group";
      var head = document.createElement("h3");
      head.textContent = group[1];
      sec.appendChild(head);
      items.forEach(function (it) {
        if (!it || typeof it !== "object") return;
        var row = document.createElement("div");
        row.className = "credits__item";
        var line = document.createElement("p");
        line.className = "credits__title";
        var strong = document.createElement("strong");
        strong.textContent = it.title || "";
        line.appendChild(strong);
        if (it.author) line.appendChild(document.createTextNode(" — " + it.author));
        if (it.license) {
          line.appendChild(document.createTextNode(" · "));
          if (/^https?:\/\//.test(it.licenseUrl || "")) line.appendChild(externalLink(it.licenseUrl, it.license));
          else line.appendChild(document.createTextNode(it.license));
        }
        row.appendChild(line);
        if (it.source) {
          var meta = document.createElement("p");
          meta.className = "credits__meta";
          meta.appendChild(document.createTextNode("Источник: "));
          if (/^https?:\/\//.test(it.source)) meta.appendChild(externalLink(it.source, it.source));
          else meta.appendChild(document.createTextNode(it.source));
          row.appendChild(meta);
        }
        if (it.file) {
          var fp = document.createElement("p");
          fp.className = "credits__meta";
          fp.textContent = "Файл: " + it.file;
          row.appendChild(fp);
        }
        if (it.changes) {
          var cp = document.createElement("p");
          cp.className = "credits__meta";
          cp.textContent = "Изменения: " + it.changes;
          row.appendChild(cp);
        }
        sec.appendChild(row);
      });
      creditsBody.appendChild(sec);
    });
    if (!creditsBody.firstChild) {
      var empty = document.createElement("p");
      empty.textContent = "Сведения об авторах отсутствуют.";
      creditsBody.appendChild(empty);
    }
  }

  function openCredits() {
    if (state.creditsOpen) return;
    state.creditsOpen = true;
    state.creditsFocus = focusCandidate(document.activeElement);
    renderCredits();
    updateLayout();
    window.setTimeout(function () {
      try { creditsEl.focus({ preventScroll: true }); } catch (err) { creditsEl.focus(); }
    }, 0);
  }

  function closeCredits() {
    if (!state.creditsOpen) return;
    var target = state.creditsFocus;
    state.creditsOpen = false;
    state.creditsFocus = null;
    updateLayout();
    focusReturn(target);
  }

  /* ---------------- меню «Клавиши»: вкладки «Управление» и «Авторы музыки» (этап 12A) ---------------- */
  var HELP_ROWS = [
    { keys: ["W", "A", "S", "D"], text: "идти (или стрелки)" },
    { keys: ["Мышь"], text: "обзор (в захвате курсора)" },
    { keys: ["Перетаскивание"], text: "повернуть взгляд (без захвата)" },
    { keys: ["ЛКМ"], text: "выбрать предмет / читать" },
    { keys: ["E"], text: "читать или открыть вблизи" },
    { keys: ["Колесо"], text: "зум" },
    { keys: ["Esc"], text: "освободить курсор / выйти из полноэкранного режима" },
    { keys: ["H"], text: "открыть справку «Клавиши»" },
    { keys: ["К главам"], text: "каталог глав" },
    { keys: ["Авторы"], text: "титры" }
  ];

  function renderHelpControls(panel) {
    var dl = document.createElement("dl");
    dl.className = "help__keys";
    HELP_ROWS.forEach(function (row) {
      var item = document.createElement("div");
      item.className = "help__row";
      var dt = document.createElement("dt");
      dt.className = "help__k";
      row.keys.forEach(function (label) {
        var kbd = document.createElement("kbd");
        kbd.textContent = label;
        dt.appendChild(kbd);
      });
      var dd = document.createElement("dd");
      dd.className = "help__d";
      dd.textContent = row.text;
      item.appendChild(dt);
      item.appendChild(dd);
      dl.appendChild(item);
    });
    panel.appendChild(dl);
  }

  function renderHelpMusic(panel) {
    var credits = CFG.credits || {};
    var items = Array.isArray(credits.audio) ? credits.audio : [];
    var it = items.length && items[0] && typeof items[0] === "object" ? items[0] : null;
    if (!it) {
      var empty = document.createElement("p");
      empty.textContent = "Сведения о музыке отсутствуют.";
      panel.appendChild(empty);
      return;
    }
    var line = document.createElement("p");
    line.className = "credits__title";
    var strong = document.createElement("strong");
    strong.textContent = it.title || "";
    line.appendChild(strong);
    if (it.author) line.appendChild(document.createTextNode(" — " + it.author));
    panel.appendChild(line);

    if (it.license) {
      var lic = document.createElement("p");
      lic.className = "credits__meta";
      lic.appendChild(document.createTextNode("Лицензия: "));
      if (/^https?:\/\//.test(it.licenseUrl || "")) lic.appendChild(externalLink(it.licenseUrl, it.license));
      else lic.appendChild(document.createTextNode(it.license));
      panel.appendChild(lic);
    }
    if (it.source) {
      var src = document.createElement("p");
      src.className = "credits__meta";
      src.appendChild(document.createTextNode("Источник (карточка трека): "));
      if (/^https?:\/\//.test(it.source)) src.appendChild(externalLink(it.source, it.source));
      else src.appendChild(document.createTextNode(it.source));
      panel.appendChild(src);
    }
    if (it.file) {
      var fp = document.createElement("p");
      fp.className = "credits__meta";
      fp.textContent = "Файл: " + it.file;
      panel.appendChild(fp);
    }
    if (it.changes) {
      var cp = document.createElement("p");
      cp.className = "credits__meta";
      cp.textContent = "Изменения: " + it.changes;
      panel.appendChild(cp);
    }
    var play = document.createElement("p");
    play.className = "credits__meta";
    play.textContent = "Воспроизведение: цикл (loop), громкость 15 %; музыка включена по умолчанию при входе в храм, пауза — кнопкой «Выключить музыку» и при скрытии вкладки.";
    panel.appendChild(play);
  }

  var HELP_TABS = [
    { id: "controls", label: "Управление", render: renderHelpControls },
    { id: "music", label: "Авторы музыки", render: renderHelpMusic }
  ];
  var helpBuilt = false;
  var helpTab = 0;
  var helpTabButtons = [];
  var helpPanels = [];

  function setHelpTab(index, focusTab) {
    if (index < 0 || index >= HELP_TABS.length) return;
    helpTab = index;
    helpTabButtons.forEach(function (btn, i) {
      var on = i === index;
      btn.setAttribute("aria-selected", on ? "true" : "false");
      btn.tabIndex = on ? 0 : -1;
      btn.classList.toggle("is-active", on);
    });
    helpPanels.forEach(function (panel, i) { panel.hidden = i !== index; });
    if (focusTab && helpTabButtons[index]) {
      try { helpTabButtons[index].focus(); } catch (err) { /* ignore */ }
    }
  }

  function renderHelp() {
    if (helpBuilt || !helpTabsEl || !helpBodyEl) return;
    helpBuilt = true;
    helpTabButtons = [];
    helpPanels = [];
    while (helpTabsEl.firstChild) helpTabsEl.removeChild(helpTabsEl.firstChild);
    while (helpBodyEl.firstChild) helpBodyEl.removeChild(helpBodyEl.firstChild);
    HELP_TABS.forEach(function (tab, i) {
      var btn = document.createElement("button");
      btn.type = "button";
      btn.id = "help-tab-" + tab.id;
      btn.className = "help__tab";
      btn.setAttribute("role", "tab");
      btn.setAttribute("aria-controls", "help-panel-" + tab.id);
      btn.textContent = tab.label;
      btn.addEventListener("click", function () { setHelpTab(i, false); });
      helpTabsEl.appendChild(btn);
      helpTabButtons.push(btn);

      var panel = document.createElement("div");
      panel.id = "help-panel-" + tab.id;
      panel.className = "help__panel";
      panel.setAttribute("role", "tabpanel");
      panel.setAttribute("aria-labelledby", "help-tab-" + tab.id);
      panel.tabIndex = 0;
      tab.render(panel);
      helpBodyEl.appendChild(panel);
      helpPanels.push(panel);
    });
    setHelpTab(0, false);
  }

  /* Стрелки ←/→/Home/End по вкладкам (roving tabindex, активация по фокусу). */
  function helpTabKey(e) {
    var cur = helpTab;
    var next = cur;
    if (e.key === "ArrowRight") next = (cur + 1) % HELP_TABS.length;
    else if (e.key === "ArrowLeft") next = (cur - 1 + HELP_TABS.length) % HELP_TABS.length;
    else if (e.key === "Home") next = 0;
    else if (e.key === "End") next = HELP_TABS.length - 1;
    else return false;
    setHelpTab(next, true);
    return true;
  }

  function showHelpEl() {
    if (helpEl.hidden) {
      helpEl.hidden = false;
      helpEl.classList.add("is-open");
    }
  }

  function hideHelpOverlay() {
    if (!helpEl) return;
    if (!helpEl.hidden) helpEl.hidden = true;
    helpEl.classList.remove("is-open");
  }

  function openHelp() {
    if (!helpEl || state.mode !== "temple") return;
    if (state.overlaySlug || state.registryOpen || state.creditsOpen || state.helpOpen) return;
    state.helpFocus = (helpBtn && isFocusableVisible(helpBtn)) ? helpBtn : focusCandidate(document.activeElement);
    state.helpOpen = true;
    renderHelp();
    setHelpTab(0, false);
    updateLayout();
    window.setTimeout(function () {
      try { helpEl.focus({ preventScroll: true }); } catch (err) { helpEl.focus(); }
    }, 0);
  }

  function closeHelp() {
    if (!state.helpOpen) return;
    var target = state.helpFocus;
    state.helpOpen = false;
    state.helpFocus = null;
    updateLayout();
    // при закрытии фокус возвращается на кнопку «Клавиши» (или разумный fallback)
    focusReturn(target || helpBtn);
  }

  /* ---------------- храм: ленивая загрузка и освобождение ---------------- */
  var scene = null;
  var sceneToken = 0;
  var templePending = null;

  function destroyTemple() {
    sceneToken++;
    templePending = null;
    if (scene) {
      try { scene.destroy(); } catch (err) { /* ignore */ }
      scene = null;
    }
    // Захват/полный экран/музыка могли быть запрошены из обработчика входа в app.js
    // ещё до готовности сцены (или сцена не успела их отпустить) — снимаем здесь.
    releaseTempleEntry();
    try { delete window.__YG_TEMPLE__; } catch (err) { window.__YG_TEMPLE__ = null; }
    while (stageEl.firstChild) stageEl.removeChild(stageEl.firstChild);
    templeEl.hidden = true;
    templeStatus.hidden = true;
    templeStatus.textContent = "";
  }

  /* ---------------- вход в храм: захват+полный экран и музыка по умолчанию (этап 12A) ---------------- */
  var templeAudio = null;      // Audio, созданный синхронно в обработчике клика входа
  var TEMPLE_LOADING_TEXT = "Загрузка храма…";

  function fullscreenTarget() {
    return document.fullscreenElement || document.webkitFullscreenElement || null;
  }

  function requestFullscreenQuiet() {
    if (fullscreenTarget()) return;
    var el = document.documentElement;
    var fn = el.requestFullscreen || el.webkitRequestFullscreen;
    if (!fn) return;
    try {
      var res = fn.call(el);
      if (res && typeof res.then === "function") res.catch(function () { /* fullscreen не обязателен */ });
    } catch (err) { /* ignore */ }
  }

  function exitFullscreenQuiet() {
    if (!fullscreenTarget()) return;
    try {
      var fn = document.exitFullscreen || document.webkitExitFullscreen;
      if (!fn) return;
      var res = fn.call(document);
      if (res && typeof res.then === "function") res.catch(function () { /* ignore */ });
    } catch (err) { /* ignore */ }
  }

  function releaseTempleAudio() {
    if (!templeAudio) return;
    var a = templeAudio;
    templeAudio = null;
    try { a.pause(); } catch (err) { /* ignore */ }
    try { a.removeAttribute("src"); a.load(); } catch (err) { /* ignore */ }
  }

  /* Снять захват/полный экран/музыку, запрошенные при входе (уход, ошибка, отмена). */
  function releaseTempleEntry() {
    var pe = document.pointerLockElement;
    if (pe && (pe.id === "world" || (stageEl && stageEl.contains && stageEl.contains(pe)))) {
      try { document.exitPointerLock(); } catch (err) { /* ignore */ }
    }
    exitFullscreenQuiet();
    releaseTempleAudio();
  }

  function startTempleAudio() {
    releaseTempleAudio();
    var temple = CFG.temple || {};
    if (!temple.base) return;
    var a;
    try {
      a = new Audio(temple.base + "music.mp3");
    } catch (err) {
      return;
    }
    a.loop = true;
    a.volume = 0.15;
    templeAudio = a;
    try {
      var p = a.play();
      if (p && typeof p.catch === "function") p.catch(function () { /* автоплей отклонён — main.js покажет «Включить музыку» */ });
    } catch (err) { /* ignore */ }
  }

  /* Синхронно в обработчике клика «Войти в храм»: canvas#world уже вставлен в
     ensureTemple() до import(entry). Порядок: Pointer Lock, затем fullscreen
     (fullscreen расходует user activation), затем музыка. */
  function startTempleEntry() {
    if (state.mode !== "temple") return;
    var canvas = stageEl.querySelector("canvas#world");
    if (canvas && document.pointerLockElement !== canvas && typeof canvas.requestPointerLock === "function") {
      try {
        var res = canvas.requestPointerLock();
        if (res && typeof res.catch === "function") res.catch(function () { /* тихо: main.js перейдёт в «вооружённый» захват */ });
      } catch (err) { /* ignore */ }
    }
    requestFullscreenQuiet();
    startTempleAudio();
  }

  function showTempleError(err) {
    templeStatus.hidden = false;
    var reason = err && err.message ? err.message : "не удалось загрузить сцену";
    templeStatus.textContent = "3D-храм недоступен: " + reason + ". Текст глав доступен в разделе «К главам».";
  }

  /* Потеря WebGL-контекста: вернуть каталог (если читалась глава — открыть её
     в быстром режиме, чтение не прерывается) и предложить повторный вход. */
  function handleTempleContextLost() {
    if (state.mode !== "temple") return;
    var slug = state.overlaySlug;
    destroyTemple();
    if (slug && bySlug.has(slug)) {
      state.mode = "library";
      state.overlaySlug = null;
      state.registryOpen = false;
      state.registryFocus = null;
      state.helpOpen = false;
      state.helpFocus = null;
      state.direct = true;
      showCatalogView({});
      openBySlug(slug, "direct");
      state.notice = "3D-храм недоступен: потерян WebGL-контекст. Чтение продолжено в каталоге; «Войти в храм» — повторный вход.";
      updateLayout();
      return;
    }
    showCatalogView({ notice: "3D-храм недоступен: потерян WebGL-контекст. Нажмите «Войти в храм» для повторного входа." });
    replaceUrl({ view: "catalog", query: state.query }, "/?mode=read");
  }

  function ensureTemple() {
    if (scene) return Promise.resolve(scene);
    // Пока идёт загрузка — не пересоздавать canvas и не запускать import заново
    // (resize/updateLayout дёргают ensureTemple многократно).
    if (templePending) return templePending;
    var temple = CFG.temple || {};
    var entry = temple.entry;
    if (!entry) return Promise.reject(new Error("сцена храма не собрана"));
    var token = ++sceneToken;
    templeStatus.hidden = false;
    templeStatus.textContent = TEMPLE_LOADING_TEXT;

    var canvas = document.createElement("canvas");
    canvas.id = "world";
    canvas.tabIndex = -1;
    canvas.setAttribute("aria-label", "Заледённый храм Ямигири. Перетащите, чтобы осмотреться.");
    while (stageEl.firstChild) stageEl.removeChild(stageEl.firstChild);
    stageEl.appendChild(canvas);

    var pending = import(entry).then(function (mod) {
      if (token !== sceneToken || state.mode !== "temple") {
        throw new Error("__cancelled__");
      }
      if (!mod || typeof mod.mountTemple !== "function") {
        throw new Error("модуль храма не найден");
      }
      // Audio, созданный в обработчике клика входа, передаётся сцене (main.js
      // настраивает loop/volume, вешает обработчики и отпускает при destroy/ошибке).
      // Ссылку templeAudio держим до успешного mount: пока сцена не создана,
      // releaseTempleAudio()/releaseTempleEntry()/destroyTemple() должны уметь
      // остановить и отпустить звук (уход/отмена/ошибка загрузки или WebGL).
      var inst = mod.mountTemple({
        canvas: canvas,
        container: stageEl,
        cfg: CFG,
        audio: templeAudio || undefined,
        isCancelled: function () { return token !== sceneToken || state.mode !== "temple"; },
        isReading: function () {
          return state.mode === "temple" && (!!state.overlaySlug || state.registryOpen || state.creditsOpen || state.helpOpen);
        },
        onOpenChapter: function (slug) {
          if (slug === "registry") {
            openRegistryOverlay();
            return;
          }
          openBySlug(slug, "temple");
        },
        onContextLost: handleTempleContextLost,
      });
      return Promise.resolve(inst).then(function (realInst) {
        if (token !== sceneToken || state.mode !== "temple") {
          try { if (realInst && realInst.destroy) realInst.destroy(); } catch (err) { /* ignore */ }
          throw new Error("__cancelled__");
        }
        scene = realInst;
        // Владение Audio перешло к сцене (main.js отпустит его в destroy/cleanupAll).
        templeAudio = null;
        if (templePending === pending) templePending = null;
        // Не затираем статус, если сцена уже показала подсказку «вооружённого» захвата.
        if (templeStatus.textContent === TEMPLE_LOADING_TEXT) {
          templeStatus.hidden = true;
          templeStatus.textContent = "";
        }
        try { window.__YG_TEMPLE__ = realInst; } catch (err) { /* ignore */ }
        return scene;
      });
    }).catch(function (err) {
      if (templePending === pending) templePending = null;
      throw err;
    });
    templePending = pending;
    return pending;
  }

  /* ---------------- история и маршруты ---------------- */
  function pushUrl(stateObj, url) {
    try { history.pushState(stateObj, "", url); } catch (err) { /* ignore */ }
  }
  function replaceUrl(stateObj, url) {
    try { history.replaceState(stateObj, "", url); } catch (err) { /* ignore */ }
  }
  function isMobile() {
    return window.matchMedia("(max-width: 900px)").matches;
  }
  function effectiveView() {
    if (state.mode === "temple") return "temple";
    if (state.mode === "home" && !isMobile()) return "home";
    return "library";
  }

  function updateLayout() {
    var view = effectiveView();
    homeEl.hidden = view !== "home";
    libEl.hidden = view !== "library";
    templeEl.hidden = view !== "temple";
    if (state.creditsOpen) {
      if (creditsEl.hidden) {
        creditsEl.hidden = false;
        creditsEl.classList.add("is-open");
      }
    } else {
      if (!creditsEl.hidden) creditsEl.hidden = true;
      creditsEl.classList.remove("is-open");
    }
    document.body.dataset.view = view;
    document.body.classList.toggle("mode-temple", view === "temple");

    if (view === "library") {
      var chapterOpen = !!state.slug && bySlug.has(state.slug);
      libEl.classList.toggle("is-catalog", !chapterOpen);
      libEl.classList.toggle("is-chapter", chapterOpen);
      fastArticle.hidden = !chapterOpen;
      placeholder.hidden = chapterOpen;
      if (libCatalogTitle) libCatalogTitle.hidden = chapterOpen;
      if (chapterOpen) {
        renderFastArticle(chapters[bySlug.get(state.slug)], state.slug);
      } else {
        fastRenderedSlug = null;
      }
      renderToc();
      syncLibTopHeight();
    }

    if (state.mode !== "temple") {
      state.registryOpen = false;
      state.registryFocus = null;
      state.helpOpen = false;
      state.helpFocus = null;
    }
    if (state.mode === "temple" && state.overlaySlug && bySlug.has(state.overlaySlug)) {
      hideRegistryOverlay();
      hideHelpOverlay();
      showReaderOverlay(chapters[bySlug.get(state.overlaySlug)], state.overlaySlug);
    } else if (state.mode === "temple" && state.registryOpen) {
      hideReaderOverlay();
      hideHelpOverlay();
      showRegistryOverlayEl();
    } else if (state.mode === "temple" && state.helpOpen) {
      hideReaderOverlay();
      hideRegistryOverlay();
      showHelpEl();
    } else {
      hideReaderOverlay();
      hideRegistryOverlay();
      hideHelpOverlay();
    }

    syncDialogBackground();

    if (view === "temple") {
      templeEl.hidden = false;
      if (!scene && !templePending) {
        ensureTemple().catch(function (err) {
          if (err && err.message === "__cancelled__") return;
          if (state.mode === "temple") {
            releaseTempleEntry();
            showTempleError(err);
          }
        });
      }
      if (scene) {
        try {
          scene.setPaused(!!state.overlaySlug || !!state.registryOpen || !!state.creditsOpen || !!state.helpOpen);
        } catch (err) { /* ignore */ }
      }
    } else {
      destroyTemple();
    }
  }

  /* Пока открыт любой диалог (#reader/#registry/#credits/#help), фон недоступен:
     inert (+ aria-hidden для браузеров без inert) и запрет прокрутки body. */
  function activeDialog() {
    if (!creditsEl.hidden) return creditsEl;
    if (!readerEl.hidden) return readerEl;
    if (!registryEl.hidden) return registryEl;
    if (helpEl && !helpEl.hidden) return helpEl;
    return null;
  }

  function syncDialogBackground() {
    var dialog = activeDialog();
    var sections = [homeEl, libEl, templeEl];
    for (var i = 0; i < sections.length; i++) {
      var sec = sections[i];
      if (!sec) continue;
      if (dialog) {
        sec.setAttribute("inert", "");
        sec.setAttribute("aria-hidden", "true");
      } else {
        sec.removeAttribute("inert");
        sec.removeAttribute("aria-hidden");
      }
    }
    document.body.classList.toggle("has-dialog", !!dialog);
  }

  /* Высота шапки каталога для sticky-сайдбара (без магического 71px). */
  var libTopHeight = 0;
  function syncLibTopHeight() {
    if (!libTopEl || libEl.hidden) return;
    var h = Math.round(libTopEl.getBoundingClientRect().height);
    if (h > 0 && h !== libTopHeight) {
      libTopHeight = h;
      document.documentElement.style.setProperty("--lib-top-h", h + "px");
    }
  }

  function openBySlug(slug, origin) {
    origin = origin || "catalog";
    var block = state.pendingBlock;
    state.pendingBlock = null;

    if (!chapters.length) {
      state.query = state.query || "";
      showCatalogView({ notice: "Глав пока нет." });
      if (origin === "direct" || origin === "pop") {
        replaceUrl({ view: "catalog", query: state.query }, "/?mode=read");
      } else {
        pushUrl({ view: "catalog", query: state.query }, "/?mode=read");
      }
      if (!state.initializing) focusSilently(searchInput);
      return false;
    }
    var idx = bySlug.get(slug);
    if (idx === undefined) {
      state.notice = "Глава «" + String(slug || "") + "» не найдена.";
      state.mode = "library";
      state.slug = null;
      state.overlaySlug = null;
      state.direct = false;
      hideReaderOverlay();
      destroyTemple();
      updateLayout();
      setTitle("Каталог");
      if (origin === "direct" || origin === "pop") {
        replaceUrl({ view: "catalog", query: state.query }, "/?mode=read");
      } else {
        pushUrl({ view: "catalog", query: state.query }, "/?mode=read");
      }
      if (!state.initializing) focusCatalogReturn(null);
      return false;
    }

    var c = chapters[idx];
    state.notice = "";

    if (origin === "direct") {
      state.mode = "library";
      state.slug = slug;
      state.overlaySlug = null;
      state.lastFocus = null;
      var keepDirect = !!state.direct;
      replaceUrl({ view: "reader", direct: keepDirect, slug: slug, query: state.query }, "/?b=" + encodeURIComponent(slug));
      updateLayout();
      setTitle(c.full);
      window.scrollTo(0, 0);
      scrollToBlock(fastBody, block);
      if (!state.initializing) focusFastTitle();
      return true;
    }

    if (origin === "pop") {
      if (state.mode === "temple") {
        state.overlaySlug = slug;
        state.slug = null;
        updateLayout();
        setTitle(c.full);
        scrollToBlock(readerBody, block);
        // Если фокус был на ссылке заменённой главы — вернуть его в диалог.
        if (!readerEl.contains(document.activeElement)) focusSilently(readerEl);
      } else {
        state.mode = "library";
        state.slug = slug;
        state.overlaySlug = null;
        updateLayout();
        setTitle(c.full);
        window.scrollTo(0, 0);
        scrollToBlock(fastBody, block);
        focusFastTitle();
      }
      return true;
    }

    var inTemple = state.mode === "temple" || origin === "temple" || origin === "temple-link";
    if (inTemple) {
      if (!state.lastFocus) {
        state.lastFocus = stageEl.querySelector("canvas") || focusCandidate(document.activeElement);
      }
      state.mode = "temple";
      state.slug = null;
      state.overlaySlug = slug;
      state.registryOpen = false;
      state.registryFocus = null;
      state.helpOpen = false;
      state.helpFocus = null;
      state.direct = false;
      pushUrl({ view: "reader", from: "temple", slug: slug, query: state.query }, "/?b=" + encodeURIComponent(slug));
      updateLayout();
      setTitle(c.full);
      scrollToBlock(readerBody, block);
      return true;
    }

    state.mode = "library";
    state.slug = slug;
    state.overlaySlug = null;
    state.direct = false;
    pushUrl({ view: "reader", direct: false, from: origin, slug: slug, query: state.query }, "/?b=" + encodeURIComponent(slug));
    updateLayout();
    setTitle(c.full);
    window.scrollTo(0, 0);
    scrollToBlock(fastBody, block);
    focusFastTitle();
    return true;
  }

  function showCatalogView(opts) {
    opts = opts || {};
    state.mode = "library";
    state.slug = null;
    state.overlaySlug = null;
    state.direct = false;
    state.registryOpen = false;
    state.registryFocus = null;
    state.helpOpen = false;
    state.helpFocus = null;
    if (opts.query !== undefined) state.query = opts.query;
    state.notice = opts.notice || "";
    state.lastFocus = null;
    hideReaderOverlay();
    destroyTemple();
    updateLayout();
    setTitle("Каталог");
    window.scrollTo(0, 0);
  }

  function goCatalog(opts) {
    opts = opts || {};
    showCatalogView({ query: opts.query, notice: opts.notice });
    if (opts.replace) {
      replaceUrl({ view: "catalog", query: state.query }, "/?mode=read");
    } else if (!opts.noHistory) {
      pushUrl({ view: "catalog", query: state.query }, "/?mode=read");
    }
    focusSilently(searchInput);
  }

  function closeFastReader() {
    if (!state.slug) return;
    var wasDirect = state.direct;
    var query = state.query;
    var closedSlug = state.slug;
    showCatalogView({ query: query });
    if (wasDirect) {
      replaceUrl({ view: "catalog", query: query }, "/?mode=read");
    } else {
      pushUrl({ view: "catalog", query: query }, "/?mode=read");
    }
    focusCatalogReturn(closedSlug);
  }

  function showHomeView() {
    hideReaderOverlay();
    state.mode = "home";
    state.slug = null;
    state.overlaySlug = null;
    state.direct = false;
    state.registryOpen = false;
    state.registryFocus = null;
    state.helpOpen = false;
    state.helpFocus = null;
    state.notice = "";
    state.lastFocus = null;
    destroyTemple();
    updateLayout();
    setTitle(null);
  }

  function showTempleView() {
    hideReaderOverlay();
    state.mode = "temple";
    state.slug = null;
    state.overlaySlug = null;
    state.direct = false;
    state.registryOpen = false;
    state.registryFocus = null;
    state.helpOpen = false;
    state.helpFocus = null;
    state.notice = "";
    state.lastFocus = null;
    updateLayout();
    setTitle(null);
  }

  function enterTemple() {
    showTempleView();
    pushUrl({ view: "temple" }, "/?mode=temple");
    // Этап 12A: Pointer Lock + полный экран + музыка — синхронно в жесте клика
    // (canvas#world уже вставлен в DOM в updateLayout → ensureTemple).
    startTempleEntry();
  }

  function closeTempleReader() {
    if (state.mode !== "temple" || !state.overlaySlug) return;
    var focusTarget = state.lastFocus;
    state.overlaySlug = null;
    state.lastFocus = null;
    updateLayout();
    setTitle(null);
    replaceUrl({ view: "temple" }, "/?mode=temple");
    focusReturn(focusTarget);
  }

  function stepChapter(delta, mode) {
    var slug = mode === "temple" ? state.overlaySlug : state.slug;
    if (!slug) return;
    var idx = bySlug.get(slug);
    if (idx === undefined) return;
    var next = idx + delta;
    if (next < 0 || next >= chapters.length) return;
    state.pendingBlock = null;
    openBySlug(chapters[next].slug, mode === "temple" ? "temple" : "fast-link");
  }

  function slugFromPath(pathname) {
    var clean = String(pathname || "").replace(/^\/+|\/+$/g, "");
    if (!clean) return null;
    var parts = clean.split("/");
    if (parts.length === 1 && parts[0] !== "index.html") return parts[0];
    if (parts.length === 2 && parts[1] === "index.html") return parts[0];
    return null;
  }

  function routeFromLocation(opts) {
    opts = opts || {};
    var params = new URLSearchParams(location.search);
    var b = params.get("b");
    var modeParam = params.get("mode");
    var hs = opts.historyState || history.state || null;
    var previousMode = state.mode;

    if (b !== null && b !== "") {
      state.pendingBlock = null;
      state.notice = "";
      if (opts.isPop && hs && hs.from === "temple" && previousMode === "temple" && scene) {
        state.mode = "temple";
        state.direct = false;
        openBySlug(b, "pop");
      } else {
        state.mode = "library";
        state.direct = hs ? !!hs.direct : true;
        state.slug = null;
        state.overlaySlug = null;
        openBySlug(b, "direct");
      }
      return;
    }
    if (modeParam === "temple") {
      // «Назад» в храм (из читалки/реестра или просто по истории): диалоги
      // закрываются, а фокус возвращается к инициатору (canvas#world) —
      // как при Esc/крестике, а не остаётся на body.
      var regFocus = state.registryFocus;
      var helpFocus = state.helpFocus;
      var focusTarget = state.lastFocus || regFocus || helpFocus || stageEl.querySelector("canvas") || null;
      hideReaderOverlay();
      state.mode = "temple";
      state.slug = null;
      state.overlaySlug = null;
      state.direct = false;
      state.notice = "";
      state.lastFocus = null;
      state.registryOpen = false;
      state.registryFocus = null;
      state.helpOpen = false;
      state.helpFocus = null;
      updateLayout();
      setTitle(null);
      if (opts.isPop) focusReturn(focusTarget);
      return;
    }
    if (modeParam === "read") {
      // «Назад» из главы/храма в каталог: фокус не остаётся в скрытом диалоге —
      // к кнопке закрытой главы или на поиск.
      var prevSlug = state.slug;
      showCatalogView({ query: state.query });
      if (opts.isPop && !activeDialog()) focusCatalogReturn(prevSlug);
      return;
    }
    // «Назад» на главную (в т.ч. из храма с реестром/читалкой): фокус — на
    // «Войти в храм» (ПК) или на поиск (≤900, там показывается каталог).
    showHomeView();
    if (opts.isPop && !activeDialog()) focusReturn(null);
  }

  function handleContentClick(e, mode) {
    if (e.defaultPrevented) return;
    if (e.button !== undefined && e.button !== 0) return;
    if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    var a = e.target && e.target.closest ? e.target.closest("a[href]") : null;
    if (!a) return;
    if (a.hasAttribute("download")) return;
    var target = a.getAttribute("target");
    if (target && target !== "_self") return;
    var href = a.getAttribute("href");
    if (!href) return;
    if (href.charAt(0) === "#") return;
    if (/^[a-zA-Z][a-zA-Z0-9+.-]*:/.test(href) || href.indexOf("//") === 0) return;
    var url;
    try { url = new URL(href, location.href); } catch (err) { return; }
    if (url.origin !== location.origin) return;

    var slug = null;
    var clean = url.pathname.replace(/^\/+|\/+$/g, "");
    var firstSeg = clean.split("/")[0];
    if (firstSeg === "admin" || firstSeg === "assets" || firstSeg === "docs") return;

    if (url.searchParams.has("b")) {
      slug = url.searchParams.get("b");
    } else if (clean === "") {
      slug = "index";
    } else if (clean.indexOf("/") === -1) {
      slug = clean;
    } else {
      var parts = clean.split("/");
      if (parts.length === 2 && parts[1] === "index.html") slug = parts[0];
    }
    if (!slug) return;

    e.preventDefault();
    state.pendingBlock = null;
    openBySlug(slug, mode === "temple" ? "temple-link" : "fast-link");
  }

  function trapFocus(e, root) {
    var scope = root || readerEl;
    var all = scope.querySelectorAll(
      'button:not([disabled]), a[href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'
    );
    var focusables = [];
    for (var i = 0; i < all.length; i++) {
      if (isFocusableVisible(all[i])) focusables.push(all[i]);
    }
    if (!focusables.length) {
      e.preventDefault();
      return;
    }
    var first = focusables[0];
    var last = focusables[focusables.length - 1];
    var active = document.activeElement;
    // Фокус снаружи диалога (body, инертная шапка и т.п.) — вернуть внутрь.
    if (!active || !scope.contains(active)) {
      e.preventDefault();
      (e.shiftKey ? last : first).focus();
      return;
    }
    if (e.shiftKey) {
      if (active === first || active === scope) {
        e.preventDefault();
        last.focus();
      }
    } else if (active === last) {
      e.preventDefault();
      first.focus();
    } else if (active === scope) {
      e.preventDefault();
      first.focus();
    }
  }

  /* ---------------- события ---------------- */
  function onSearchChange() {
    if (searchInput.value === state.query) return;
    state.query = searchInput.value;
    if (state.notice) {
      state.notice = "";
      libNotice.hidden = true;
      libNotice.textContent = "";
    }
    renderToc();
  }
  searchInput.addEventListener("input", onSearchChange);
  // Chrome при Esc очищает type=search и шлёт событие search (без input).
  searchInput.addEventListener("search", onSearchChange);

  tocList.addEventListener("keydown", function (e) {
    if (e.key !== "ArrowDown" && e.key !== "ArrowUp") return;
    var btn = e.target && e.target.closest ? e.target.closest(".chap") : null;
    if (!btn) return;
    var items = tocList.querySelectorAll(".chap");
    var i = Array.prototype.indexOf.call(items, btn);
    if (i < 0) return;
    var next = items[i + (e.key === "ArrowDown" ? 1 : -1)];
    if (!next) return;
    e.preventDefault();
    next.focus();
  });

  tocList.addEventListener("click", function (e) {
    var btn = e.target && e.target.closest ? e.target.closest(".chap") : null;
    if (!btn) return;
    var slug = btn.dataset.slug;
    if (!slug) return;
    state.pendingBlock = btn.dataset.block !== undefined ? Number(btn.dataset.block) : null;
    openBySlug(slug, "catalog");
  });

  document.getElementById("btn-read-fast").addEventListener("click", function () {
    goCatalog({ query: state.query });
  });
  document.getElementById("btn-enter-temple").addEventListener("click", enterTemple);
  document.getElementById("btn-temple-from-catalog").addEventListener("click", enterTemple);
  document.getElementById("btn-temple-catalog").addEventListener("click", function () {
    goCatalog({ query: state.query });
  });
  document.getElementById("btn-fast-close").addEventListener("click", closeFastReader);
  fastPrev.addEventListener("click", function () { stepChapter(-1, "fast"); });
  fastNext.addEventListener("click", function () { stepChapter(1, "fast"); });
  readerPrev.addEventListener("click", function () { stepChapter(-1, "temple"); });
  readerNext.addEventListener("click", function () { stepChapter(1, "temple"); });
  readerPagePrev.addEventListener("click", function () { flipReaderPage(-1); });
  readerPageNext.addEventListener("click", function () { flipReaderPage(1); });

  Array.prototype.forEach.call(readerEl.querySelectorAll("[data-close]"), function (el) {
    el.addEventListener("click", closeTempleReader);
  });

  Array.prototype.forEach.call(registryEl.querySelectorAll("[data-registry-close]"), function (el) {
    el.addEventListener("click", closeRegistryOverlay);
  });
  Array.prototype.forEach.call(document.querySelectorAll("[data-credits-open]"), function (el) {
    el.addEventListener("click", function (e) {
      e.preventDefault();
      openCredits();
    });
  });
  Array.prototype.forEach.call(creditsEl.querySelectorAll("[data-credits-close]"), function (el) {
    el.addEventListener("click", closeCredits);
  });
  if (helpBtn) helpBtn.addEventListener("click", openHelp);
  if (helpEl) {
    Array.prototype.forEach.call(helpEl.querySelectorAll("[data-help-close]"), function (el) {
      el.addEventListener("click", closeHelp);
    });
  }
  registryList.addEventListener("click", function (e) {
    var btn = e.target && e.target.closest ? e.target.closest(".chap") : null;
    if (!btn) return;
    var slug = btn.dataset.slug;
    if (!slug) return;
    if (!state.lastFocus && state.registryFocus) state.lastFocus = state.registryFocus;
    state.registryOpen = false;
    state.registryFocus = null;
    state.pendingBlock = null;
    openBySlug(slug, "temple");
  });

  fastBody.addEventListener("click", function (e) { handleContentClick(e, "fast"); });
  readerBody.addEventListener("click", function (e) { handleContentClick(e, "temple"); });

  Array.prototype.forEach.call(document.querySelectorAll("[data-home-link]"), function (a) {
    a.addEventListener("click", function (e) {
      if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.button !== 0) return;
      e.preventDefault();
      if (state.mode === "home" && !state.slug && !state.overlaySlug) return;
      pushUrl({ view: "home" }, "/");
      showHomeView();
      focusReturn(null);
    });
  });

  document.addEventListener("keydown", function (e) {
    var target = e.target;
    var tag = target && target.tagName ? target.tagName.toUpperCase() : "";
    var typing = tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" ||
      (target && target.isContentEditable);
    if (state.creditsOpen) {
      if (e.key === "Escape") {
        e.preventDefault();
        closeCredits();
        return;
      }
      if (e.key === "Tab") trapFocus(e, creditsEl);
      return;
    }
    if (state.mode === "temple" && state.overlaySlug) {
      if (e.key === "Escape") {
        e.preventDefault();
        closeTempleReader();
        return;
      }
      if (!typing && readerPaged && (e.key === "ArrowRight" || e.key === "PageDown")) {
        if (flipReaderPage(1)) { e.preventDefault(); return; }
      }
      if (!typing && readerPaged && (e.key === "ArrowLeft" || e.key === "PageUp")) {
        if (flipReaderPage(-1)) { e.preventDefault(); return; }
      }
      if (e.key === "Tab") trapFocus(e, readerEl);
      return;
    }
    if (state.mode === "temple" && state.registryOpen) {
      if (e.key === "Escape") {
        e.preventDefault();
        closeRegistryOverlay();
        return;
      }
      if (e.key === "Tab") trapFocus(e, registryEl);
      return;
    }
    if (state.helpOpen) {
      if (e.key === "Escape") {
        e.preventDefault();
        closeHelp();
        return;
      }
      if (e.key === "Tab") {
        trapFocus(e, helpEl);
        return;
      }
      if (target && target.getAttribute && target.getAttribute("role") === "tab" && helpTabKey(e)) {
        e.preventDefault();
        return;
      }
      return;
    }
    if (state.mode === "temple" && !typing && (e.code === "KeyH" || e.key === "?")) {
      // Шорткат справки «Клавиши» в храме (не конфликтует с WASD/E/Digit1-3).
      e.preventDefault();
      openHelp();
      return;
    }
    if (state.mode === "library" && state.slug && e.key === "Escape" && !typing) {
      e.preventDefault();
      closeFastReader();
    }
  });

  window.addEventListener("popstate", function (ev) {
    var hs = ev.state || null;
    if (hs && typeof hs.query === "string") state.query = hs.query;
    routeFromLocation({ isPop: true, historyState: hs });
  });

  var resizeTimer = 0;
  window.addEventListener("resize", function () {
    if (resizeTimer) window.clearTimeout(resizeTimer);
    resizeTimer = window.setTimeout(function () {
      resizeTimer = 0;
      updateLayout();
      refreshOverlayLayout();
    }, 120);
  });

  if (typeof ResizeObserver === "function" && libTopEl) {
    try {
      new ResizeObserver(function () { syncLibTopHeight(); }).observe(libTopEl);
    } catch (err) { /* ignore */ }
  }

  /* После загрузки шрифтов метрики колонок меняются — пересчитываем разворот. */
  if (document.fonts && document.fonts.ready) {
    document.fonts.ready.then(function () { refreshOverlayLayout(); });
    if (typeof document.fonts.addEventListener === "function") {
      document.fonts.addEventListener("loadingdone", function () { refreshOverlayLayout(); });
    }
  }

  function init() {
    var params = new URLSearchParams(location.search);
    var b = params.get("b");
    var modeParam = params.get("mode");
    var pathSlug = slugFromPath(location.pathname);

    state.initializing = true;
    try {
      if (b === null && modeParam === null && pathSlug && bySlug.has(pathSlug)) {
        replaceUrl({ view: "reader", direct: true, slug: pathSlug, query: state.query }, "/?b=" + encodeURIComponent(pathSlug));
        b = pathSlug;
      }

      if (b !== null && b !== "") {
        state.direct = true;
        state.mode = "library";
        openBySlug(b, "direct");
      } else if (modeParam === "temple") {
        replaceUrl({ view: "temple" }, "/?mode=temple");
        showTempleView();
      } else if (modeParam === "read") {
        replaceUrl({ view: "catalog", query: state.query }, "/?mode=read");
        showCatalogView({});
      } else {
        replaceUrl({ view: "home", query: state.query }, "/");
        showHomeView();
      }
    } finally {
      state.initializing = false;
      // Серверная разметка до JS показывает главную (ПК) / каркас каталога (≤900);
      // после инициализации видимостью управляет только updateLayout.
      document.body.classList.remove("is-booting");
      syncLibTopHeight();
    }
  }

  init();
})();
