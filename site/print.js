/* ==========================================================================
   Print layouts: a catalog booklet and shelf QR stickers.

   QR codes encode  <base URL>#film/<upc>, which the main page already
   deep-links to. For a phone to open them, the base URL must be reachable
   from the phone: run `uv run dvd-serve --lan` and open this page via the
   address it prints (the box then pre-fills itself), or type wherever you
   host the site. The value is remembered in localStorage.

   QR encoding: vendor/qrcode.js (Kazuhiko Arase, MIT). We only use its
   module matrix and draw our own compact SVG path.
   ========================================================================== */
(() => {
  "use strict";

  const SETTINGS = {
    qrErrorCorrection: "M",   // ~15% damage tolerance: fine for indoor stickers
    qrQuietZone: 4,           // modules of white border the QR spec asks for
    synopsisChars: 420,       // trim long synopses so entries stay one block
    castShown: 5,
  };
  const BASE_KEY = "screening-room.print.base";
  const FILMS = window.CATALOG || [];
  const $ = (s) => document.querySelector(s);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  /** Attribute-safe URL (same rule as app.js): http(s) or relative only, quotes escaped. */
  const safeUrl = (u) => {
    const s = String(u ?? "").trim();
    const scheme = /^([a-z][a-z0-9+.-]*):/i.exec(s);
    return esc(scheme && !/^https?$/i.test(scheme[1]) ? "#" : s);
  };
  const pad2 = (n) => String(n).padStart(2, "0");
  const fmtRuntime = (m) => (m ? `${Math.floor(m / 60)}h ${pad2(m % 60)}m` : "—");
  const sortKey = (t) => t.replace(/^(The|A|An)\s+/i, "");
  const state = { mode: new URLSearchParams(location.search).get("mode") === "stickers" ? "stickers" : "catalog" };

  // ------------------------------------------------------------ QR ---
  /** QR code as an SVG string: one <path> of 1×1 squares, crisp at any size. */
  function qrSVG(text, label) {
    const qr = window.qrcode(0, SETTINGS.qrErrorCorrection);   // 0 = smallest version that fits
    qr.addData(text);
    qr.make();
    const n = qr.getModuleCount(), q = SETTINGS.qrQuietZone, size = n + q * 2;
    let d = "";
    for (let r = 0; r < n; r++) {
      for (let c = 0; c < n; c++) if (qr.isDark(r, c)) d += `M${c + q} ${r + q}h1v1h-1z`;
    }
    return `<svg class="qr" viewBox="0 0 ${size} ${size}" shape-rendering="crispEdges" role="img" aria-label="${esc(label)}">
      <rect width="${size}" height="${size}" fill="#fff"/><path d="${d}" fill="#000"/></svg>`;
  }

  /** Default base URL: this page's own folder when served over http. */
  function defaultBase() {
    if (location.protocol.startsWith("http")) return new URL(".", location.href).href;
    return "";
  }
  function baseUrl() {
    let b = $("#baseUrl").value.trim();
    if (b && !/[/#]$/.test(b) && !/\.html?$/.test(b)) b += "/";
    return b;
  }
  const filmUrl = (f) => `${baseUrl()}#film/${f.upc}`;

  function checkBase() {
    const b = baseUrl(), warn = $("#baseWarn");
    let msg = "";
    if (!b) msg = "Enter the address your phone can open, or the QR codes will lead nowhere. Tip: run uv run dvd-serve --lan and open this page from the address it prints.";
    else if (/^file:/i.test(b)) msg = "file:// addresses only work on this computer. Phones need an http address: run uv run dvd-serve --lan.";
    else if (/\/\/(127\.0\.0\.1|localhost)\b/i.test(b)) msg = "localhost only works on this computer. Use your LAN address instead (uv run dvd-serve --lan prints it).";
    warn.textContent = msg;
    warn.hidden = !msg;
  }

  // ------------------------------------------------------- catalog ---
  const runtimeTotal = () => FILMS.reduce((s, f) => s + (f.runtime || 0), 0);
  const editionLine = (f) => {
    const e = f.edition || {};
    return [e.format || "DVD", e.label, e.aspect, e.discs > 1 ? `${e.discs} discs` : "", e.case, ...(e.extras || [])].filter(Boolean).join(" · ");
  };
  const trim = (s, n) => (s && s.length > n ? `${s.slice(0, s.lastIndexOf(" ", n))}…` : s || "");

  function renderCatalog() {
    const films = [...FILMS].sort((a, b) => sortKey(a.title).localeCompare(sortKey(b.title)));
    const withSyn = $("#withSynopsis").checked, withQR = $("#withQR").checked;
    const mins = runtimeTotal();
    const years = FILMS.map((f) => f.year);
    const today = new Date().toLocaleDateString(undefined, { year: "numeric", month: "long", day: "numeric" });

    const cover = `
      <section class="page cover">
        <div class="mosaic">${FILMS.slice(0, 24).map((f) => `<img src="${safeUrl(f.poster)}" alt="">`).join("")}</div>
        <div class="cover-copy">
          <p class="kicker">A private DVD collection</p>
          <h1>Screening <em>Room</em></h1>
          <p class="cover-stats">${FILMS.length} films · ${Math.floor(mins / 60)} hours ${mins % 60} minutes · ${Math.min(...years)}–${Math.max(...years)}</p>
          <p class="cover-date">Catalog printed ${esc(today)}</p>
        </div>
      </section>`;

    const index = `
      <section class="page index">
        <h2>Index</h2>
        <table>
          <thead><tr><th>Title</th><th>Year</th><th>Rating</th><th>Runtime</th></tr></thead>
          <tbody>${films.map((f) => `<tr><td>${esc(f.title)}</td><td>${f.year}</td><td>${esc(f.rating || "NR")}</td>
            <td>${fmtRuntime(f.runtime)}</td></tr>`).join("")}</tbody>
        </table>
      </section>`;

    const entries = films.map((f) => `
      <article class="entry">
        <img class="entry-cover" src="${safeUrl(f.poster)}" alt="">
        <div class="entry-body">
          <h3>${esc(f.title)} <span>${f.year}</span></h3>
          <p class="entry-meta">${[f.rating, fmtRuntime(f.runtime), (f.genres || []).join(" / ")].filter(Boolean).map(esc).join(" · ")}</p>
          ${f.director ? `<p class="entry-credit"><b>Directed by</b> ${esc(f.director)}${f.composer ? ` · <b>Music</b> ${esc(f.composer)}` : ""}</p>` : ""}
          ${f.cast?.length ? `<p class="entry-credit"><b>Starring</b> ${f.cast.slice(0, SETTINGS.castShown).map((c) =>
            `${esc(c.name)}${c.character ? ` <i>(${esc(c.character)})</i>` : ""}`).join(", ")}</p>` : ""}
          ${f.quote ? `<p class="entry-quote">“${esc(f.quote)}”</p>` : ""}
          ${withSyn && f.synopsis ? `<p class="entry-syn">${esc(trim(f.synopsis, SETTINGS.synopsisChars))}</p>` : ""}
          <p class="entry-copy">${esc(editionLine(f))}${f.edition?.location ? ` · ${esc(f.edition.location)}` : ""} · UPC ${f.upc}</p>
        </div>
        ${withQR ? `<div class="entry-qr">${qrSVG(filmUrl(f), `QR code for ${f.title}`)}<span>Scan to open</span></div>` : ""}
      </article>`).join("");

    $("#sheet").className = "catalog";
    $("#sheet").innerHTML = cover + index + `<section class="entries">${entries}</section>`;
  }

  // ------------------------------------------------------ stickers ---
  function renderStickers() {
    const size = $("#stickerSize").value;
    const films = [...FILMS].sort((a, b) => a.title.localeCompare(b.title));
    $("#sheet").className = `stickers size-${size}`;
    $("#sheet").innerHTML = `
      <p class="sticker-help">Cut along the dashed lines and stick each code on its case spine or shelf edge. Scanning opens that film's page.</p>
      <div class="sticker-grid">${films.map((f) => `
        <div class="sticker">
          ${qrSVG(filmUrl(f), `QR code for ${f.title}`)}
          <div class="st-text"><b>${esc(f.title)}</b><span>${f.year}</span></div>
        </div>`).join("")}</div>`;
  }

  // ---------------------------------------------------------- wiring ---
  function render() {
    document.querySelectorAll(".modes button").forEach((b) => b.setAttribute("aria-selected", b.dataset.mode === state.mode));
    document.querySelectorAll(".opt").forEach((o) => (o.hidden = o.dataset.for !== state.mode));
    checkBase();
    (state.mode === "catalog" ? renderCatalog : renderStickers)();
    const url = new URL(location.href);
    state.mode === "catalog" ? url.searchParams.delete("mode") : url.searchParams.set("mode", state.mode);
    history.replaceState(null, "", url);
  }

  function boot() {
    if (!FILMS.length) { $("#sheet").innerHTML = "<p>No catalog found. Run <code>uv run dvd-build</code> first.</p>"; return; }
    let saved = "";
    try { saved = localStorage.getItem(BASE_KEY) || ""; } catch { /* private mode */ }
    // Opened via a LAN/hosted address? That's exactly what phones can reach.
    // Opened via localhost or from disk? A previously typed address wins.
    const live = defaultBase();
    const liveIsLocal = !live || /\/\/(127\.0\.0\.1|localhost)\b/i.test(live);
    $("#baseUrl").value = liveIsLocal ? saved || live : live;
    document.querySelector(".modes").addEventListener("click", (e) => {
      const b = e.target.closest("[data-mode]"); if (b) { state.mode = b.dataset.mode; render(); }
    });
    let t;
    $("#baseUrl").addEventListener("input", () => {
      clearTimeout(t);
      t = setTimeout(() => { try { localStorage.setItem(BASE_KEY, $("#baseUrl").value.trim()); } catch { /* ignore */ } render(); }, 250);
    });
    ["#stickerSize", "#withSynopsis", "#withQR"].forEach((s) => $(s).addEventListener("change", render));
    $("#printBtn").addEventListener("click", () => window.print());
    render();
  }

  boot();
})();
