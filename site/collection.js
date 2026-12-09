/* ==========================================================================
   "+ My Collection" (#collection): add and remove your own discs.

   Paste barcodes -> each is checked as you type -> "Look up & match" asks
   the server (dvd-serve / the desktop app) what film each one is -> you
   confirm, search, or skip -> the server saves it to data/upcs.txt and
   data/overrides.json and rebuilds the catalog in the background -> the
   page reloads with the new films, panel still open.

   Saving needs the server, and only the computer running it may change
   anything (server.py checks). Opened from disk or on a phone, the panel
   explains that instead of showing the paste box.

   Its own classes (coll-*) only: the locked film page's styles and shared
   pieces (.btn, .badge, ...) are not used or changed here.
   ========================================================================== */
(window.SR_MODULES ||= {}).collection = (sr) => {
  "use strict";
  const { $, esc, toast } = sr;
  const SETTINGS = {
    statusPollMs: 1500,        // how often to check the background rebuild
    reloadDelayMs: 600,        // a moment to read "Catalog updated" first
    // The free barcode database's limits (see config.UPC_REQUEST_DELAY_S).
    slowNote: "The free barcode database answers about 6 lookups a minute and 100 a day, so a long list takes a while.",
  };
  const HASH = "#collection";
  const isFile = location.protocol === "file:";
  // The GitHub Pages copy has no server behind it (see pages.yml): the page is
  // marked with the download address, and testdrive.js answers for the server.
  const testDrive = document.documentElement.dataset.testdrive;
  let practice = null;        // the stand-in server, made on first use
  const el = $("#collection");

  let status = null;          // last /api/status reply
  let built = false;          // skeleton rendered?
  let pushed = false;         // did opening add a history entry (so close = Back)?
  let cards = [];             // one per barcode being matched
  let working = false;        // a lookup is in flight
  let watching = null;        // {from: generation} while a rebuild is awaited
  const removed = new Map();  // upc -> {title, year}: "Removed · Undo" rows

  // ---------------------------------------------------------- barcodes ---
  // Same rules as collection.classify / lookup.check_digit_ok on the server.
  const checkDigitOk = (code) => {
    const d = [...code].map(Number), check = d.pop();
    const total = d.reverse().reduce((s, n, i) => s + n * (i % 2 === 0 ? 3 : 1), 0);
    return (10 - (total % 10)) % 10 === check;
  };
  const owned = () => new Set([...(sr.FILMS || []).map((f) => f.upc), ...(status?.own || []).map((d) => d.upc)]);
  const classify = (code, have) => {
    if (!/^\d{12,13}$/.test(code)) return "not_barcode";
    if (!checkDigitOk(code)) return "bad_check";
    if (have.has(code)) return "owned";
    return code.length === 12 ? "upc" : "ean";
  };
  const LABELS = {
    upc: ["ok", "Valid UPC"], ean: ["ok", "Valid EAN"], owned: ["dim", "Already in your collection"],
    bad_check: ["bad", "Wrong check digit (typo?)"], not_barcode: ["bad", "Not a barcode"],
    queued: ["dim", "Already in the list below"],
  };
  const parse = (text) => [...new Set(text.split(/[\s,;]+/).map((s) => s.trim()).filter(Boolean))];

  // --------------------------------------------------------------- api ---
  async function api(path, body) {
    if (testDrive) return (practice ||= window.SR_PRACTICE.server(sr.FILMS))(path, body);
    const opts = body === undefined ? {} : {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    };
    const resp = await fetch(path, opts);
    let data = {};
    try { data = await resp.json(); } catch { /* not JSON: an error page */ }
    if (!resp.ok) {
      throw new Error(data.error || (resp.status === 403
        ? "Only the computer running the catalog can change it."
        : `The catalog server answered ${resp.status}.`));
    }
    return data;
  }

  // ------------------------------------------------------------ render ---
  function skeleton() {
    el.innerHTML = `
      <div class="coll-card">
        <header class="coll-head">
          <div>
            <p class="coll-kicker">Your shelf</p>
            <h2 class="coll-title" id="collTitle">My Collection</h2>
          </div>
          <button class="icon-btn coll-close" type="button" data-coll-close aria-label="Close My Collection">✕</button>
        </header>
        <div class="coll-banner" id="collBanner" hidden></div>
        <div class="coll-note" id="collNote" hidden></div>
        <div class="coll-cols" id="collCols" hidden>
          <section class="coll-col" aria-labelledby="collPasteH">
            <h3 class="coll-h" id="collPasteH">1 · Paste barcodes</h3>
            <p class="coll-hint">The numbers under the barcode on each case. Separate them any way you like: new lines, commas or spaces.</p>
            <textarea class="coll-input" id="collInput" rows="5" spellcheck="false" autocomplete="off"
              aria-describedby="collChecks" placeholder="Paste or type barcodes here"></textarea>
            <ul class="coll-checks" id="collChecks" aria-live="polite"></ul>
            <button class="coll-btn coll-primary" type="button" id="collLookup" disabled>Look up &amp; match</button>
          </section>
          <section class="coll-col" aria-labelledby="collMatchH">
            <h3 class="coll-h" id="collMatchH">2 · Confirm matches <span id="collCount"></span></h3>
            <div class="coll-matches" id="collMatches"><p class="coll-hint">Matches appear here, one barcode at a time.</p></div>
          </section>
        </div>
        <p class="coll-status" id="collStatus" role="status" aria-live="polite"></p>
        <section class="coll-recent" id="collRecentWrap" hidden aria-labelledby="collRecentH">
          <h3 class="coll-h" id="collRecentH">Your discs <span class="coll-dim">newest first</span></h3>
          <ul class="coll-list" id="collRecent"></ul>
        </section>
      </div>`;
    built = true;
  }

  function showNote(html) {
    $("#collNote").innerHTML = html;
    $("#collNote").hidden = false;
    $("#collCols").hidden = true;
    $("#collBanner").hidden = true;
  }

  function renderBanner() {
    const s = status.samples, b = $("#collBanner");
    b.hidden = !s.count;
    // Spelled out, with a real button: a small "Remove samples" link was
    // easy to miss and didn't say what would happen (user, 2026-11-28).
    b.innerHTML = s.shown
      ? `<div class="coll-banner-text">
           <p class="coll-banner-h">Your catalog includes ${s.count} sample films</p>
           <p>Public-domain classics, so there's something to look at before you add your own.
             Hide them to see only your discs. Nothing is deleted: you can bring them back here any time.</p>
         </div>
         <button class="coll-btn coll-banner-btn" type="button" data-samples="0">Hide the ${s.count} sample films</button>`
      : `<div class="coll-banner-text">
           <p class="coll-banner-h">The ${s.count} sample films are hidden</p>
           <p>Your catalog shows only your own discs.</p>
         </div>
         <button class="coll-btn coll-banner-btn" type="button" data-samples="1">Show the sample films again</button>`;
  }

  function renderChecks() {
    const codes = parse($("#collInput").value), have = owned();
    const inCards = new Set(cards.map((c) => c.upc));
    $("#collChecks").innerHTML = codes.map((code) => {
      const kind = inCards.has(code) ? "queued" : classify(code, have);
      const [tone, label] = LABELS[kind];
      return `<li class="coll-check coll-${tone}"><code>${esc(code)}</code><span>${label}</span></li>`;
    }).join("");
    $("#collLookup").disabled = !codes.some((c) => !inCards.has(c) && ["upc", "ean"].includes(classify(c, have)));
  }

  const thumb = (c) => c.thumb || c.poster
    ? `<img class="coll-thumb" src="${c.poster ? esc(c.poster) : `/api/thumb?url=${encodeURIComponent(c.thumb)}`}" alt="" loading="lazy">`
    : `<span class="coll-thumb coll-thumb-none" aria-hidden="true"></span>`;
  const meta = (c) => [c.director?.join(" & "), c.runtime && `${c.runtime} min`, c.genres?.join(", ")]
    .filter(Boolean).map(esc).join(" · ");

  function searchForm(card) {
    const guess = card.guess || {};
    const results = card.results ?? card.candidates.filter((_, i) => i !== card.idx);
    return `
      <p class="coll-hint">Type the film's title as it's printed on the case. Adding the year helps when there are remakes.</p>
      <form class="coll-search" data-search="${card.upc}">
        <label class="coll-field"><span>Title</span><input name="title" value="${esc(guess.title || "")}" required></label>
        <label class="coll-field coll-year"><span>Year <i>(optional)</i></span><input name="year" inputmode="numeric" pattern="\\d{4}" value="${esc(guess.year || "")}"></label>
        <button class="coll-btn" type="submit">Find film</button>
      </form>
      ${card.searching ? `<p class="coll-hint">Searching…</p>` : ""}
      ${card.searchError ? `<p class="coll-err">${esc(card.searchError)}</p>` : ""}
      ${results.length ? `<ul class="coll-results">${results.slice(0, 5).map((c, i) => `
        <li>${thumb(c)}<div><b>${esc(c.title)}</b> (${c.year})<small>${meta(c)}</small></div>
          <button class="coll-btn" type="button" data-pick="${card.upc}" data-i="${i}">This one</button></li>`).join("")}</ul>`
        : (card.results ? `<p class="coll-hint">No films found. Try a shorter title, or leave out the year.</p>` : "")}`;
  }

  function cardHTML(card) {
    const head = `<p class="coll-code"><code>${esc(card.upc)}</code>${card.shop ? ` <span title="What the shop database calls it">“${esc(card.shop)}”</span>` : ""}</p>`;
    switch (card.state) {
      case "queued": return `${head}<p class="coll-hint">Waiting to look up…</p>`;
      case "looking": return `${head}<p class="coll-hint">Looking up…</p>`;
      case "added": return `${head}<p class="coll-done">✓ Added <b>${esc(card.film.title)}</b> (${card.film.year})</p>
        <p class="coll-hint">${testDrive
          ? "That's it. In the app it appears in your catalog in about a minute, with its poster and cast."
          : "It appears in your catalog in about a minute, while its poster and cast are fetched. This page reloads by itself."}</p>`;
      case "skipped": return `${head}<p class="coll-dim">Skipped: not added.
        <button class="coll-link" type="button" data-act="unskip" data-upc="${card.upc}">Look at it again</button></p>`;
      case "error": return `${head}<p class="coll-err">${esc(card.error)}</p>
        <div class="coll-actions"><button class="coll-btn" type="button" data-act="retry" data-upc="${card.upc}">Try again</button>
        ${card.lookupFailed ? `<button class="coll-btn" type="button" data-act="bytitle" data-upc="${card.upc}">Search by title instead</button>` : ""}
        <button class="coll-link" type="button" data-act="skip" data-upc="${card.upc}">Skip this disc for now</button></div>`;
    }
    const c = card.candidates[card.idx];
    const ask = c && !card.searchOpen
      ? `<div class="coll-film">${thumb(c)}<div>
           <p class="coll-ask">Is this <em>${esc(c.title)}</em> (${c.year})?</p>
           <p class="coll-meta">${meta(c)}</p>
           <p class="coll-hint coll-compare">Compare the picture and title with the case in your hand.</p></div></div>`
      : `<p class="coll-ask-sm">${c ? "Which film is it?"
          : card.lookupFailed ? "Type the film's title to add it without the barcode lookup."
          : card.limit ? "The free barcode database has used up today's lookups (about 100 a day). Type the film's title to add it anyway."
          : card.shop ? "No film found for this disc. Which film is it?"
          : "The barcode database doesn't know this disc. Which film is it?"}</p>`;
    return `${head}${ask}
      ${card.searchOpen || !c ? searchForm(card) : ""}
      ${c && !card.searchOpen ? `<div class="coll-actions">
        <button class="coll-btn coll-primary" type="button" data-act="add" data-upc="${card.upc}">Yes, add it to my collection</button>
        <button class="coll-btn" type="button" data-act="search" data-upc="${card.upc}">No, it's a different film</button>
      </div>` : ""}
      <p class="coll-more">
        Not sure what film it is?
        <button class="coll-link" type="button" data-act="prompt" data-upc="${card.upc}"
          title="Copies a question about this barcode to paste into ChatGPT, Claude or another AI">Ask an AI (copies a question for you)</button>
        <span aria-hidden="true">·</span>
        <button class="coll-link" type="button" data-act="skip" data-upc="${card.upc}">Skip this disc for now</button>
      </p>`;
  }

  function renderCards() {
    const done = cards.filter((c) => ["added", "skipped"].includes(c.state)).length;
    $("#collCount").textContent = cards.length ? `(${done} of ${cards.length})` : "";
    if (!cards.length) return;
    // Keep what's being typed in a search box across re-renders.
    const focused = document.activeElement?.closest?.("[data-search]");
    const keep = focused && { upc: focused.dataset.search, name: document.activeElement.name, value: document.activeElement.value };
    $("#collMatches").innerHTML = cards.map((c) => `<article class="coll-match coll-${c.state}">${cardHTML(c)}</article>`).join("");
    if (keep) {
      const input = $(`[data-search="${keep.upc}"] [name="${keep.name}"]`);
      if (input) { input.value = keep.value; input.focus(); }
    }
  }

  function renderRecent() {
    const list = status.own || [];
    $("#collRecentWrap").hidden = !list.length && !removed.size;
    const rows = list.map((d) => `<li><span><b>${esc(d.title || "(no title)")}</b>${d.year ? ` (${d.year})` : ""} <code>${esc(d.upc)}</code></span>
        <button class="coll-link" type="button" data-remove="${d.upc}">Remove</button></li>`);
    for (const [upc, d] of removed) {
      rows.unshift(`<li class="coll-removed"><span>Removed <b>${esc(d.title || upc)}</b></span>
        <button class="coll-link" type="button" data-undo="${upc}">Undo</button></li>`);
    }
    $("#collRecent").innerHTML = rows.join("");
  }

  function setStatus(html) { $("#collStatus").innerHTML = html; }

  function renderAll() {
    if (!status) return;
    if (status.error) setStatus(`<span class="coll-err">${esc(status.error)}</span>`);
    renderBanner(); renderChecks(); renderCards(); renderRecent();
  }

  // ------------------------------------------------------------- flows ---
  async function refresh() {
    if (testDrive) {
      showNote(`<p class="coll-demo-head"><strong>Demo</strong> Try adding discs here. Nothing is saved.</p>
        <button class="coll-btn coll-demo-btn" type="button" data-examples>Click to fill in sample barcodes</button>
        <ol>
          <li>Click the yellow button.</li>
          <li>Click <b>Look up &amp; match</b>, then confirm each film.</li>
          <li>The third disc isn't recognized: type <b>${esc(window.SR_PRACTICE.titleHint)}</b> as its title.</li>
        </ol>
        <p>Want your own films? <a href="${esc(testDrive)}" target="_blank" rel="noopener noreferrer">Get the free app ↗</a></p>`);
      $("#collNote").classList.add("coll-demo");
      status = await api("/api/status");
      $("#collCols").hidden = false;
      renderAll();
      return;
    }
    if (isFile) {
      showNote(`<b>Adding discs needs the catalog running.</b> Open the Screening Room app, or run
        <code>uv run dvd-serve</code>, then add discs there. (This page was opened straight from disk.)`);
      return;
    }
    try {
      status = await api("/api/status");
    } catch {
      showNote(`<b>Couldn't reach the catalog server.</b> Is the Screening Room app (or <code>uv run dvd-serve</code>) still running?`);
      return;
    }
    if (!status.can_edit) {
      showNote(`<b>Add discs on the computer that runs the catalog.</b> On this device you can look, not change.`);
      return;
    }
    $("#collNote").hidden = true;
    $("#collCols").hidden = false;
    renderAll();
  }

  async function lookUpQueue() {
    if (working) return;
    const next = cards.find((c) => c.state === "queued");
    if (!next) { if (!watching) setStatus(""); return; }
    working = true;
    next.state = "looking";
    const left = cards.filter((c) => c.state === "queued").length;
    setStatus(`Looking up the next barcode…${left ? ` (${left} more waiting)` : ""} <span class="coll-dim">${left ? SETTINGS.slowNote : ""}</span>`);
    renderCards();
    try {
      const r = await api("/api/lookup", { upc: next.upc });
      Object.assign(next, { state: "ready", shop: r.shop_title, guess: r.guess, candidates: r.candidates, idx: 0, limit: !!r.limit });
    } catch (err) {
      Object.assign(next, { state: "error", error: err.message, lookupFailed: true });
    }
    working = false;
    renderCards();
    lookUpQueue();
  }

  function startLookups() {
    const have = owned(), inCards = new Set(cards.map((c) => c.upc));
    for (const code of parse($("#collInput").value)) {
      if (!inCards.has(code) && ["upc", "ean"].includes(classify(code, have))) {
        cards.push({ upc: code, state: "queued", candidates: [], idx: 0 });
      }
    }
    $("#collInput").value = "";
    renderChecks(); renderCards();
    lookUpQueue();
  }

  async function addFilm(card, film) {
    try {
      await api("/api/add", { upc: card.upc, title: film.title, year: film.year });
      Object.assign(card, { state: "added", film });
      watchRebuild();
    } catch (err) {
      Object.assign(card, { state: "error", error: err.message });
    }
    renderCards();
    refreshOwn();
  }

  async function refreshOwn() {
    try { status = await api("/api/status"); renderBanner(); renderRecent(); renderChecks(); } catch { /* shown on next open */ }
  }

  function copyPrompt(card) {
    const text = `I own a DVD with the barcode ${card.upc}. A shop database calls it: "${card.shop || "unknown"}".\n`
      + `Which film is on it? Answer with just the film's title and its original release year, like: Charade (1963). `
      + `If you aren't sure, say so rather than guess.`;
    const copied = navigator.clipboard ? navigator.clipboard.writeText(text) : Promise.reject();
    copied.then(
      () => toast("Question copied. Paste it into ChatGPT, Claude or another AI, then type its answer in the title box."),
      () => toast("Couldn't copy. Your browser blocked the clipboard."),
    );
    card.searchOpen = true;
    renderCards();
  }

  async function search(card, form) {
    // form.elements, not form.title: a form's own .title is its title attribute.
    const title = form.elements.title.value.trim(), year = Number(form.elements.year.value) || undefined;
    if (!title) return;
    card.guess = { title, year };
    Object.assign(card, { searching: true, searchError: null });
    renderCards();
    try {
      card.results = (await api("/api/search", { title, year })).candidates;
    } catch (err) {
      card.searchError = err.message;
    }
    card.searching = false;
    renderCards();
  }

  // Rebuild: wait for the server's background rebuild, then reload so the
  // new films appear. Not while matches are still waiting for an answer:
  // reloading would lose them, so offer a button instead.
  function watchRebuild() {
    if (testDrive) return;   // nothing is saved, so there is nothing to rebuild
    if (!watching) watching = { from: status?.build?.generation ?? 0 };
    clearTimeout(watchRebuild.t);
    const tick = async () => {
      let s;
      try { s = await api("/api/status"); } catch { watchRebuild.t = setTimeout(tick, SETTINGS.statusPollMs * 2); return; }
      status = s;
      const b = s.build;
      if (b.generation > watching.from && b.state === "idle") {
        watching = null;
        if (b.error) { setStatus(`<span class="coll-err">The catalog update failed: ${esc(b.error)}</span>`); return; }
        const pending = cards.some((c) => ["queued", "looking", "ready", "error"].includes(c.state));
        if (pending) {
          setStatus(`Catalog updated. <button class="coll-link" type="button" data-reload>Reload to see the new films</button>`);
        } else {
          setStatus("Catalog updated. Reloading…");
          setTimeout(() => location.reload(), SETTINGS.reloadDelayMs);
        }
        return;
      }
      if (!working) setStatus(`Updating catalog… <span class="coll-dim">${b.state === "running" ? "fetching film details, covers and cast" : "waiting a moment for more changes"}</span>`);
      watchRebuild.t = setTimeout(tick, SETTINGS.statusPollMs);
    };
    tick();
  }

  // ---------------------------------------------------- open and close ---
  function open({ push = true } = {}) {
    if (!built) skeleton();
    if (push && location.hash !== HASH) { history.pushState(null, "", HASH); pushed = true; }
    if (!el.hidden) return;
    el.hidden = false;
    sr.lock?.();
    refresh().then(() => { if (!$("#collCols").hidden) $("#collInput").focus(); });
  }

  function close({ fromHistory = false } = {}) {
    if (el.hidden) return;
    el.hidden = true;
    sr.unlock?.();
    if (!fromHistory && location.hash === HASH) {
      if (pushed) history.back();
      else history.replaceState(null, "", location.pathname + location.search);
    }
    pushed = false;
    $("#collectionBtn")?.focus();
  }

  // ------------------------------------------------------------ wiring ---
  const cardOf = (upc) => cards.find((c) => c.upc === upc);
  el.addEventListener("input", (e) => { if (e.target.id === "collInput") renderChecks(); });
  el.addEventListener("keydown", (e) => {
    if (e.key === "Escape") { e.stopPropagation(); close(); }
    if (e.target.id === "collInput" && e.key === "Enter" && (e.metaKey || e.ctrlKey)) startLookups();
  });
  el.addEventListener("submit", (e) => {
    const form = e.target.closest("[data-search]");
    if (!form) return;
    e.preventDefault();
    search(cardOf(form.dataset.search), form);
  });
  el.addEventListener("click", async (e) => {
    const t = e.target.closest("button");
    if (!t) return;
    if (t.matches("[data-coll-close]")) return close();
    if (t.id === "collLookup") return startLookups();
    if (t.matches("[data-reload]")) return location.reload();
    if (t.matches("[data-examples]")) {
      $("#collInput").value = window.SR_PRACTICE.codes.join("\n");
      renderChecks();
      return $("#collLookup").focus();
    }
    if (t.dataset.samples) {
      t.disabled = true;
      const showing = t.dataset.samples === "1";
      t.textContent = showing ? "Bringing them back…" : "Hiding them…";
      try {
        await api("/api/samples", { show: showing });
        setStatus(`${showing ? "Bringing back" : "Hiding"} the sample films. The catalog updates in about a minute and this page reloads by itself.`);
        watchRebuild(); refreshOwn();
      }
      catch (err) { setStatus(`<span class="coll-err">${esc(err.message)}</span>`); t.disabled = false; }
      return;
    }
    if (t.dataset.remove) {
      t.disabled = true;
      try {
        const r = await api("/api/remove", { upc: t.dataset.remove });
        removed.set(t.dataset.remove, r.removed);
        watchRebuild(); refreshOwn();
      } catch (err) { setStatus(`<span class="coll-err">${esc(err.message)}</span>`); t.disabled = false; }
      return;
    }
    if (t.dataset.undo) {
      const d = removed.get(t.dataset.undo);
      t.disabled = true;
      try {
        await api("/api/add", { upc: t.dataset.undo, title: d.title, year: d.year });
        removed.delete(t.dataset.undo);
        watchRebuild(); refreshOwn();
      } catch (err) { setStatus(`<span class="coll-err">${esc(err.message)}</span>`); t.disabled = false; }
      return;
    }
    if (t.dataset.pick) {
      const card = cardOf(t.dataset.pick);
      const list = card.results ?? card.candidates.filter((_, i) => i !== card.idx);
      return addFilm(card, list[Number(t.dataset.i)]);
    }
    const card = t.dataset.upc && cardOf(t.dataset.upc);
    if (!card) return;
    switch (t.dataset.act) {
      case "add": return addFilm(card, card.candidates[card.idx]);
      case "search": card.searchOpen = true; return renderCards();
      case "prompt": return copyPrompt(card);
      case "skip": card.state = "skipped"; return renderCards();
      case "unskip": card.state = "ready"; return renderCards();
      // The title search asks Wikipedia only, so it works when the barcode service doesn't.
      case "bytitle": card.state = "ready"; return renderCards();
      case "retry": card.lookupFailed = false; card.state = "queued"; renderCards(); return lookUpQueue();
    }
  });
  document.addEventListener("click", (e) => { if (e.target.closest("[data-coll-open]")) open(); });
  addEventListener("popstate", () => {
    if (location.hash === HASH) open({ push: false }); else close({ fromHistory: true });
  });
  if (location.hash === HASH) open({ push: false });

  return { open, close, isOpen: () => !el.hidden };
};
