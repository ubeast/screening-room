/* ==========================================================================
   Trivia (button or G) — a quiz built entirely from your own shelf.

   Question types (each needs certain data, so the mix adapts to your films):
     quote      a famous line -> which film?            (needs `quote`)
     blur       a cover that slowly sharpens -> title    (any film)
     lineup     three cast portraits -> which film?      (3+ portraits)
     character  "Who played Red?" -> pick the actor       (character + portrait)
     director   "Who directed X?"                         (director)
     first      which of two came out first?              (different years)
     year       what year was X released?                 (any film)

   Scoring: 100 per right answer + up to 50 for speed + 25 per streak step.
   Best score is kept in localStorage (works from file:// too).
   ========================================================================== */
(window.SR_MODULES ||= {}).trivia = (sr) => {
  "use strict";
  const { $, esc, safeUrl, avatar, shuffle, reduceMotion, SETTINGS } = sr;
  const FILMS = sr.FILMS, PEOPLE = sr.PEOPLE;
  const BEST_KEY = "screening-room.trivia.best";
  const RANKS = [[0.9, "Auteur"], [0.7, "Film critic"], [0.5, "Projectionist"], [0.3, "Usher"], [0, "Popcorn enthusiast"]];
  const NEXT_DELAY_MS = 450;   // ignore "next" presses right after answering

  let game = null, timer = null;
  const el = () => $("#trivia");
  const card = () => $("#triviaCard");
  const pick = (arr, n) => shuffle(arr).slice(0, n);
  const hasPhoto = (id) => !!PEOPLE[id]?.photo;
  const best = {
    get() { try { return +localStorage.getItem(BEST_KEY) || 0; } catch { return 0; } },
    set(v) { try { localStorage.setItem(BEST_KEY, String(v)); } catch { /* private mode */ } },
  };

  // ------------------------------------------------- question builders ---
  // Each returns {type, prompt (HTML), options:[{html, correct, after?}], reveal?, art?} or null.
  const filmOption = (f, correct) => ({
    html: `<img src="${safeUrl(f.poster)}" alt=""><span>${esc(f.title)}</span>`, correct, cls: "film",
  });
  const titleOption = (f, correct) => ({ html: `<span>${esc(f.title)}</span>`, correct, cls: "text" });
  const personOption = (p, correct) => ({
    html: `${avatar(p.id, p.name)}<span>${esc(p.name)}</span>`, correct, cls: "who",
  });
  const others = (f, n, keep = () => true) => pick(FILMS.filter((x) => x !== f && keep(x)), n);

  const BUILDERS = {
    quote(f) {
      if (!f.quote) return null;
      return { type: "Name the film", prompt: `<blockquote class="tq-quote">${esc(f.quote)}</blockquote>`,
        options: shuffle([filmOption(f, true), ...others(f, 3).map((x) => filmOption(x, false))]), film: f };
    },
    blur(f) {
      return { type: "Name this cover", prompt: `<div class="tq-blur"><img src="${safeUrl(f.poster)}" alt=""></div>`,
        options: shuffle([titleOption(f, true), ...others(f, 3).map((x) => titleOption(x, false))]), film: f, blur: true };
    },
    lineup(f) {
      const faces = (f.cast || []).filter((c) => hasPhoto(c.id)).slice(0, 3);
      if (faces.length < 3) return null;
      return { type: "These three share a film", prompt: `<div class="tq-lineup">${faces.map((c) =>
        `<figure>${avatar(c.id, c.name)}<figcaption>${esc(c.name)}</figcaption></figure>`).join("")}</div>`,
        options: shuffle([filmOption(f, true), ...others(f, 3).map((x) => filmOption(x, false))]), film: f, lineup: true };
    },
    character(f) {
      const c = shuffle((f.cast || []).slice(0, 5).filter((c) => c.character && hasPhoto(c.id)))[0];
      if (!c) return null;
      const pool = FILMS.filter((x) => x !== f).flatMap((x) => (x.cast || []).slice(0, 4))
        .filter((o) => hasPhoto(o.id) && o.id !== c.id);
      const distractors = pick([...new Map(pool.map((o) => [o.id, o])).values()], 3);
      if (distractors.length < 3) return null;
      return { type: "Who played…", prompt: `<p class="tq-big"><em>${esc(c.character)}</em><span>in ${esc(f.title)}</span></p>`,
        options: shuffle([personOption(c, true), ...distractors.map((o) => personOption(o, false))]), film: f };
    },
    director(f) {
      const d = (f.directors || [])[0]; if (!d) return null;
      const pool = [...new Map(FILMS.filter((x) => x !== f).flatMap((x) => x.directors || [])
        .filter((o) => !(f.directors || []).some((m) => m.id === o.id)).map((o) => [o.id, o])).values()];
      if (pool.length < 3) return null;
      return { type: "Who directed…", prompt: `<p class="tq-big"><em>${esc(f.title)}</em><span>${f.year}</span></p>`,
        options: shuffle([personOption(d, true), ...pick(pool, 3).map((o) => personOption(o, false))]), film: f };
    },
    first(f) {
      const other = others(f, 1, (x) => x.year !== f.year)[0]; if (!other) return null;
      const older = f.year < other.year ? f : other;
      return { type: "Which came out first?", prompt: "",
        options: shuffle([f, other]).map((x) => ({ ...filmOption(x, x === older), after: `${x.year}` })), film: older, duel: true };
    },
    year(f) {
      const deltas = shuffle([-6, -4, -3, -2, -1, 1, 2, 3, 4, 5]).slice(0, 3);
      return { type: "What year?", prompt: `<p class="tq-big"><em>${esc(f.title)}</em><span>was released in…</span></p>`,
        options: shuffle([f.year, ...deltas.map((d) => f.year + d)]).map((y) => ({ html: `<span>${y}</span>`, correct: y === f.year, cls: "text year" })), film: f };
    },
  };

  /** A varied round: cycle through types so no two in a row match. */
  function buildRound() {
    const types = Object.keys(BUILDERS);
    const qs = [];
    let films = shuffle(FILMS), guard = 0;
    while (qs.length < SETTINGS.triviaRounds && guard++ < 200) {
      if (!films.length) films = shuffle(FILMS);
      const type = types[(qs.length + guard) % types.length];
      const q = BUILDERS[type](films[0]);
      if (q && q.type !== qs.at(-1)?.type) { qs.push(q); films.shift(); }
    }
    return qs;
  }

  // ------------------------------------------------------------ screens ---
  function intro() {
    const b = best.get();
    card().innerHTML = `
      <div class="tq-intro">
        <p class="kicker">Screening Room</p>
        <h2>Trivia night</h2>
        <p>${SETTINGS.triviaRounds} questions, all about the ${FILMS.length} films on your shelf. Faster answers score more.</p>
        ${b ? `<p class="tq-best">Your best: <b>${b}</b></p>` : ""}
        <button class="btn btn-play" data-trivia-start>Start</button>
        <p class="tq-keys"><kbd>1</kbd>–<kbd>4</kbd> answer · <kbd>Enter</kbd> next · <kbd>Esc</kbd> quit</p>
      </div>`;
    card().querySelector("[data-trivia-start]").focus({ preventScroll: true });
  }

  function ask() {
    const q = game.qs[game.i];
    game.answered = false;
    const secs = SETTINGS.triviaSeconds;
    card().innerHTML = `
      <div class="tq-head">
        <span class="tq-n">${game.i + 1} / ${game.qs.length}</span>
        <span class="tq-type">${esc(q.type)}</span>
        <span class="tq-score">${game.score}${game.streak > 1 ? ` <i class="tq-streak">🔥${game.streak}</i>` : ""}</span>
      </div>
      <div class="tq-timer" style="--secs:${secs}s"><i></i></div>
      <div class="tq-prompt ${q.blur ? "blurring" : ""} ${q.lineup ? "masked" : ""}" style="--secs:${secs}s">${q.prompt}</div>
      <div class="tq-options ${q.duel ? "duel" : ""} n${q.options.length}">${q.options.map((o, k) =>
        `<button class="tq-opt ${o.cls}" data-k="${k}" style="--k:${k}"><kbd>${k + 1}</kbd>${o.html}${o.after ? `<span class="tq-after">${esc(o.after)}</span>` : ""}</button>`).join("")}</div>
      <div class="tq-foot"></div>`;
    game.t0 = performance.now();
    clearTimeout(timer);
    timer = setTimeout(() => answer(-1), secs * 1000);
  }

  function answer(k) {
    if (!game || game.answered) return;
    game.answered = true;
    game.answeredAt = performance.now();
    clearTimeout(timer);
    const q = game.qs[game.i];
    const right = k >= 0 && q.options[k].correct;
    const btns = [...card().querySelectorAll(".tq-opt")];
    btns.forEach((b, i) => { b.disabled = true; if (q.options[i].correct) b.classList.add("right"); });
    card().querySelector(".tq-prompt").classList.add("revealed");
    card().querySelector(".tq-timer").classList.add("stopped");
    let gained = 0;
    if (right) {
      const left = Math.max(0, 1 - (performance.now() - game.t0) / (SETTINGS.triviaSeconds * 1000));
      game.streak += 1;
      gained = 100 + Math.round(50 * left) + 25 * (game.streak - 1);
      game.score += gained; game.right += 1;
      confetti(btns[k]);
    } else {
      game.streak = 0;
      if (k >= 0) btns[k].classList.add("wrong");
      card().classList.remove("shake"); void card().offsetWidth; card().classList.add("shake");
    }
    const f = q.film;
    const verdict = right ? `+${gained}` : k < 0 ? "Time's up" : "Not quite";
    card().querySelector(".tq-foot").innerHTML = `
      <span class="tq-verdict ${right ? "ok" : "no"}">${verdict}</span>
      <span class="tq-film">${esc(f.title)} · ${f.year}</span>
      <button class="btn btn-glass tq-next" data-trivia-next>${game.i + 1 < game.qs.length ? "Next →" : "See score"}</button>`;
    card().querySelector(".tq-score").innerHTML = `${game.score}${game.streak > 1 ? ` <i class="tq-streak">🔥${game.streak}</i>` : ""}`;
    sr.tint(f);
    card().querySelector("[data-trivia-next]").focus({ preventScroll: true });
  }

  function next() {
    if (!game?.answered || performance.now() - game.answeredAt < NEXT_DELAY_MS) return;
    game.i += 1;
    if (game.i < game.qs.length) ask(); else finish();
  }

  function finish() {
    const ratio = game.right / game.qs.length;
    const rank = RANKS.find(([min]) => ratio >= min)[1];
    const prev = best.get(), isBest = game.score > prev;
    if (isBest) best.set(game.score);
    card().innerHTML = `
      <div class="tq-end">
        <p class="kicker">Final score</p>
        <div class="tq-total">${game.score}</div>
        <p class="tq-rank">${game.right} of ${game.qs.length} right · <b>${rank}</b></p>
        ${isBest ? `<p class="tq-best new">New personal best${prev ? ` (was ${prev})` : ""}</p>` : `<p class="tq-best">Your best: <b>${prev}</b></p>`}
        <div class="tq-end-btns">
          <button class="btn btn-play" data-trivia-start>Play again</button>
          <button class="btn btn-glass" data-trivia-close>Back to the shelf</button>
        </div>
      </div>`;
    if (isBest) confetti(card().querySelector(".tq-total"), 40);
    game = null;
  }

  /** Burst of little paper bits from an element (pure CSS animation). */
  function confetti(from, n = 22) {
    if (reduceMotion || !from) return;
    const r = from.getBoundingClientRect();
    const host = document.createElement("div");
    host.className = "confetti";
    host.style.left = `${r.left + r.width / 2}px`; host.style.top = `${r.top + r.height / 2}px`;
    host.innerHTML = Array.from({ length: n }, () => {
      const a = Math.random() * Math.PI * 2, d = 60 + Math.random() * 120;
      return `<i style="--x:${Math.cos(a) * d}px;--y:${Math.sin(a) * d - 40}px;--r:${Math.random() * 720 - 360}deg;--h:${Math.floor(Math.random() * 360)}"></i>`;
    }).join("");
    document.body.appendChild(host);
    setTimeout(() => host.remove(), 1200);
  }

  // ------------------------------------------------------- open / close ---
  function open() {
    if (!el().hidden || FILMS.length < 4) return;
    sr.lock();
    el().hidden = false;
    intro();
  }
  function close() {
    if (el().hidden) return;
    clearTimeout(timer);
    game = null;
    el().hidden = true;
    sr.unlock();
  }
  const isOpen = () => !el().hidden;

  el().addEventListener("click", (e) => {
    if (e.target.closest("[data-trivia-close]") || e.target === el()) return close();
    if (e.target.closest("[data-trivia-start]")) {
      game = { qs: buildRound(), i: 0, score: 0, right: 0, streak: 0 };
      return ask();
    }
    if (e.target.closest("[data-trivia-next]")) return next();
    const opt = e.target.closest(".tq-opt");
    if (opt) answer(+opt.dataset.k);
  });
  document.addEventListener("keydown", (e) => {
    if (!isOpen() || e.metaKey || e.ctrlKey || e.altKey) return;
    if (game && !game.answered && /^[1-4]$/.test(e.key)) {
      const k = +e.key - 1;
      if (k < game.qs[game.i].options.length) { e.preventDefault(); answer(k); }
    } else if (game?.answered && (e.key === "Enter" || e.key === " ")) {
      e.preventDefault(); next();
    }
  });

  return { open, close, isOpen };
};
