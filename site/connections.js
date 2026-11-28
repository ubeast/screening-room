/* ==========================================================================
   Connections view ("Links", key 5) — how the films on your shelf are linked.

   * Nodes: every visible film, plus each actor / director / composer who
     appears in 2+ of those films (people in only one film can't link
     anything, so they'd just be clutter).
   * Layout: a tiny force simulation (repulsion + springs + gravity), no
     library. Small graphs compare every pair of nodes each frame; above
     SIM.gridAbove nodes that gets slow (500 nodes = 125k pairs per frame),
     so only nodes within SIM.cutoff of each other push apart, found via a
     grid. Beyond that distance the push is too weak to matter.
   * Six degrees: breadth-first search over the same film↔person graph
     finds the shortest chain between two films, then animates it.

   Registers itself on window.SR_MODULES; app.js calls it with shared helpers.
   ========================================================================== */
(window.SR_MODULES ||= {}).connections = (sr) => {
  "use strict";
  const { esc, safeUrl, avatar, reduceMotion } = sr;

  const SIM = {
    repulsion: 9000,      // node-node push
    spring: 0.018,        // edge pull toward restLength
    restLength: 140,
    gravity: 0.011,       // pull toward the center; keeps "islands" in orbit
    maxSpeed: 14,         // px per frame; stops nodes being flung into the walls
    damping: 0.82,
    alphaDecay: 0.992,    // simulation cools and stops on its own
    alphaMin: 0.015,
    pad: 46,              // keep nodes this far from the stage edge
    gridAbove: 150,       // nodes; bigger graphs use the grid (see header)
    cutoff: 360,          // px; repulsion there is ~1/16 of a spring's pull
  };

  let g = null;           // current graph {nodes, edges, byId, adj}
  let raf = null, alpha = 0, stage = null, W = 0, H = 0, drag = null;

  // ------------------------------------------------------------ graph ---
  function buildGraph(films) {
    const nodes = [], edges = [], byId = new Map();
    const add = (n) => { n.i = nodes.length; byId.set(n.id, n); nodes.push(n); return n; };
    films.forEach((f) => add({ id: `f:${f.upc}`, kind: "film", f, label: f.title }));

    // Who links what: people by Wikidata id, composers by name.
    const linkers = new Map();
    const credit = (id, name, kind, f, role) => {
      const e = linkers.get(id) || { id, name, kind, films: new Map() };
      const roles = e.films.get(f.upc) || [];
      if (!roles.includes(role)) roles.push(role);
      e.films.set(f.upc, roles);
      linkers.set(id, e);
    };
    // Composers are only known by name, so a composer who also acted in or
    // directed a film on the shelf (Chaplin scored his own films) would get a
    // second, photo-less node. Match them to that person instead.
    const personByName = new Map();
    films.forEach((f) => [...(f.directors || []), ...(f.cast || [])]
      .forEach((p) => { if (p.id && !personByName.has(p.name)) personByName.set(p.name, p.id); }));
    films.forEach((f) => {
      (f.directors || []).forEach((d) => credit(`p:${d.id}`, d.name, "person", f, "Director"));
      (f.cast || []).forEach((c) => credit(`p:${c.id}`, c.name, "person", f, c.character ? `as ${c.character}` : "Actor"));
      if (f.composer) {
        const pid = personByName.get(f.composer);
        if (pid) credit(`p:${pid}`, f.composer, "person", f, "Music");
        else credit(`c:${f.composer}`, f.composer, "composer", f, "Music");
      }
    });
    for (const e of linkers.values()) {
      if (e.films.size < 2) continue;
      const n = add({ id: e.id, kind: e.kind, label: e.name, pid: e.id.slice(2), films: e.films });
      for (const [upc, roles] of e.films) edges.push({ a: `f:${upc}`, b: n.id, roles });
    }
    const adj = new Map(nodes.map((n) => [n.id, []]));
    edges.forEach((e) => { adj.get(e.a).push(e.b); adj.get(e.b).push(e.a); });
    return { nodes, edges, byId, adj };
  }

  /** Shortest film→…→film chain (node ids), or null. */
  function shortestPath(fromId, toId) {
    const prev = new Map([[fromId, null]]);
    const queue = [fromId];
    while (queue.length) {
      const cur = queue.shift();
      if (cur === toId) break;
      for (const nb of g.adj.get(cur) || []) {
        if (!prev.has(nb)) { prev.set(nb, cur); queue.push(nb); }
      }
    }
    if (!prev.has(toId)) return null;
    const path = [];
    for (let at = toId; at; at = prev.get(at)) path.unshift(at);
    return path;
  }

  // ----------------------------------------------------------- render ---
  function nodeHTML(n, i) {
    if (n.kind === "film") {
      return `<button class="ln film" data-node="${esc(n.id)}" data-upc="${n.f.upc}" style="--i:${i};--c:${n.f.palette?.accent}" aria-label="${esc(n.f.title)} (${n.f.year})">
        <img src="${safeUrl(n.f.poster)}" alt=""><span class="ln-label">${esc(n.f.title)}</span></button>`;
    }
    const face = n.kind === "composer"
      ? `<span class="ph mono ln-note" aria-hidden="true">♪</span>`
      : avatar(n.pid, n.label);
    // Composers have no portrait, so say what the note means under the name.
    const role = n.kind === "composer" ? `<small class="ln-role">Composer</small>` : "";
    const what = n.kind === "composer" ? "composer" : "";
    return `<button class="ln who ${n.kind}" data-node="${esc(n.id)}" style="--i:${i}" aria-label="${esc(n.label)}, ${what ? `${what}, ` : ""}in ${n.films.size} films">
      ${face}<span class="ln-label">${esc(n.label)}${role}</span></button>`;
  }

  function render(view, list) {
    stop();
    view.className = "view";
    g = buildGraph(list);
    const islands = g.nodes.filter((n) => n.kind === "film" && !g.adj.get(n.id).length).length;
    const options = list.slice().sort((a, b) => a.title.localeCompare(b.title))
      .map((f) => `<option value="f:${f.upc}">${esc(f.title)}</option>`).join("");
    view.innerHTML = `
      <div class="six" role="group" aria-label="Six degrees">
        <span class="six-k">Six degrees</span>
        <select id="sixFrom" aria-label="From film">${options}</select>
        <span class="six-arrow" aria-hidden="true">→</span>
        <select id="sixTo" aria-label="To film">${options}</select>
        <button class="btn-ghost" id="sixGo">Show the chain</button>
        <button class="six-rand" id="sixRand">Try two random films</button>
        <p class="six-help">Pick two films to see the shortest chain of shared actors, directors or composers linking them.</p>
      </div>
      <div class="six-result" id="sixResult" aria-live="polite"></div>
      <div class="links-stage" id="linksStage">
        <svg class="links-svg" aria-hidden="true">${g.edges.map((e, i) => `<line data-i="${i}"/>`).join("")}</svg>
        ${g.nodes.map(nodeHTML).join("")}
      </div>
      <p class="links-legend">Lines join films that share an actor, director or composer · drag to rearrange
        ${islands ? ` · ${islands} film${islands > 1 ? "s share" : " shares"} no one with the rest of the shelf` : ""}</p>`;

    stage = view.querySelector("#linksStage");
    measure();
    const els = new Map([...stage.querySelectorAll(".ln")].map((el) => [el.dataset.node, el]));
    const lines = [...stage.querySelectorAll("line")];
    // Start everyone near the middle so the first frames "burst" outward.
    g.nodes.forEach((n) => {
      n.x = W / 2 + (Math.random() - 0.5) * 80; n.y = H / 2 + (Math.random() - 0.5) * 80;
      n.vx = n.vy = 0; n.el = els.get(n.id);
      n.r = n.kind === "film" ? 44 : 34;   // collision radius
    });
    g.edges.forEach((e, i) => { e.el = lines[i]; e.na = g.byId.get(e.a); e.nb = g.byId.get(e.b); });

    // Six degrees controls: default to an interesting (connected) pair.
    const from = view.querySelector("#sixFrom"), to = view.querySelector("#sixTo");
    const pick = randomPair();
    if (pick) { from.value = pick[0]; to.value = pick[1]; }
    view.querySelector("#sixGo").addEventListener("click", () => connect(from.value, to.value));
    view.querySelector("#sixRand").addEventListener("click", () => {
      const p = randomPair(); if (!p) return;
      from.value = p[0]; to.value = p[1]; connect(p[0], p[1]);
    });

    wireStage();
    alpha = 1;
    if (reduceMotion) { for (let k = 0; k < 400; k++) tick(); paint(); stage.classList.add("settled"); }
    else loop();
  }

  /** A pair of different films that are actually connected, preferring longer chains. */
  function randomPair() {
    const films = sr.shuffle(g.nodes.filter((n) => n.kind === "film" && g.adj.get(n.id).length));
    let best = null;
    for (let i = 0; i < films.length; i++) {
      for (let j = i + 1; j < films.length && j < i + 6; j++) {
        const p = shortestPath(films[i].id, films[j].id);
        if (p && (!best || p.length > best.length)) best = p;
      }
      if (best && best.length >= 5) break;
    }
    return best ? [best[0], best.at(-1)] : null;
  }

  // ------------------------------------------------------- six degrees ---
  function connect(fromId, toId) {
    const out = document.getElementById("sixResult");
    clearPath();
    if (fromId === toId) { out.innerHTML = `<p class="six-none">Pick two different films.</p>`; return; }
    const path = shortestPath(fromId, toId);
    if (!path) {
      out.innerHTML = `<p class="six-none">No connection on your shelf, yet. A film that shares someone with both would bridge them.</p>`;
      return;
    }
    const hops = (path.length - 1) / 2;
    const chips = path.map((id, k) => {
      const n = g.byId.get(id);
      const delay = `style="--k:${k}"`;
      if (n.kind === "film") {
        return `<button class="six-chip film" data-open="${n.f.upc}" ${delay}><img src="${safeUrl(n.f.poster)}" alt=""><span>${esc(n.f.title)}</span></button>`;
      }
      // What this person did on the films either side of them in the chain.
      // (Deduped, so a composer reads "Music", not "Music · Music".)
      const roles = [...new Set([path[k - 1], path[k + 1]].map((fid) => n.films.get(fid.slice(2))?.join(", ")).filter(Boolean))];
      return `<span class="six-link" ${delay} aria-hidden="true"></span>
        <button class="six-chip who" ${n.kind === "person" ? `data-person="${n.pid}"` : ""} ${delay}>
          ${n.kind === "composer" ? '<span class="ph mono">♪</span>' : avatar(n.pid, n.label)}
          <span>${esc(n.label)}<small>${esc(roles.join(" · "))}</small></span></button>
        <span class="six-link" ${delay} aria-hidden="true"></span>`;
    }).join("");
    out.innerHTML = `<p class="six-count">${hops} degree${hops > 1 ? "s" : ""} of separation</p><div class="six-chain">${chips}</div>`;

    // Light the chain up in the graph, one segment after another.
    stage.classList.add("pathing");
    path.forEach((id, k) => {
      const n = g.byId.get(id);
      n.el.classList.add("path"); n.el.style.setProperty("--k", k);
      if (k) {
        const e = g.edges.find((e) => (e.a === id && e.b === path[k - 1]) || (e.b === id && e.a === path[k - 1]));
        if (e) { e.el.classList.add("path"); e.el.style.setProperty("--k", k); }
      }
    });
  }
  function clearPath() {
    if (!stage) return;
    stage.classList.remove("pathing");
    stage.querySelectorAll(".path").forEach((el) => el.classList.remove("path"));
  }

  // -------------------------------------------------------- simulation ---
  function measure() { W = stage.clientWidth; H = stage.clientHeight; }

  /** Push two nodes apart (inverse-square repulsion + hard-ish collision). */
  function repel(a, b) {
    let dx = b.x - a.x, dy = b.y - a.y;
    const d2 = dx * dx + dy * dy || 0.01;
    const d = Math.sqrt(d2), min = a.r + b.r;
    let f = SIM.repulsion / d2;
    if (d < min) f += (min - d) * 0.5;
    dx /= d; dy /= d;
    a.vx -= dx * f; a.vy -= dy * f; b.vx += dx * f; b.vy += dy * f;
  }

  /** Every pair once: exact, and cheap for the usual few dozen nodes. */
  function repelAll(N) {
    for (let i = 0; i < N.length; i++) for (let j = i + 1; j < N.length; j++) repel(N[i], N[j]);
  }

  /** Only pairs closer than SIM.cutoff: bucket nodes into cutoff-sized
   *  cells, then compare each node with its own and neighboring cells. */
  function repelNearby(N) {
    const c = SIM.cutoff, cells = new Map(), key = (cx, cy) => cx * 100003 + cy;
    for (const n of N) {
      n.cx = Math.floor(n.x / c); n.cy = Math.floor(n.y / c);
      const k = key(n.cx, n.cy);
      (cells.get(k) || cells.set(k, []).get(k)).push(n);
    }
    for (let i = 0; i < N.length; i++) {
      const a = N[i];
      for (let ox = -1; ox <= 1; ox++) for (let oy = -1; oy <= 1; oy++) {
        for (const b of cells.get(key(a.cx + ox, a.cy + oy)) || []) {
          if (b.i > a.i && (b.x - a.x) ** 2 + (b.y - a.y) ** 2 < c * c) repel(a, b);
        }
      }
    }
  }

  function tick() {
    const N = g.nodes;
    if (N.length > SIM.gridAbove) repelNearby(N); else repelAll(N);
    for (const e of g.edges) {
      const a = e.na, b = e.nb;
      const dx = b.x - a.x, dy = b.y - a.y, d = Math.hypot(dx, dy) || 0.01;
      const f = (d - SIM.restLength) * SIM.spring;
      a.vx += (dx / d) * f; a.vy += (dy / d) * f; b.vx -= (dx / d) * f; b.vy -= (dy / d) * f;
    }
    for (const n of N) {
      // Weaker sideways pull on wide stages, so the graph fills the width.
      n.vx += (W / 2 - n.x) * SIM.gravity * Math.min(1, H / W); n.vy += (H / 2 - n.y) * SIM.gravity;
      if (n === drag?.node) continue;
      n.vx *= SIM.damping; n.vy *= SIM.damping;
      const sp = Math.hypot(n.vx, n.vy);
      if (sp > SIM.maxSpeed) { n.vx *= SIM.maxSpeed / sp; n.vy *= SIM.maxSpeed / sp; }
      n.x += n.vx * alpha; n.y += n.vy * alpha;
      n.x = Math.max(SIM.pad, Math.min(W - SIM.pad, n.x));
      n.y = Math.max(SIM.pad, Math.min(H - SIM.pad, n.y));
    }
    alpha *= SIM.alphaDecay;
  }

  function paint() {
    for (const n of g.nodes) n.el.style.transform = `translate(${n.x}px, ${n.y}px) translate(-50%, -50%)`;
    for (const e of g.edges) {
      e.el.setAttribute("x1", e.na.x); e.el.setAttribute("y1", e.na.y);
      e.el.setAttribute("x2", e.nb.x); e.el.setAttribute("y2", e.nb.y);
    }
  }

  function loop() {
    cancelAnimationFrame(raf);
    const step = () => {
      tick(); paint();
      if (alpha > SIM.alphaMin || drag) raf = requestAnimationFrame(step);
      else { raf = null; stage.classList.add("settled"); }
    };
    raf = requestAnimationFrame(step);
  }
  const reheat = (to = 0.5) => { alpha = Math.max(alpha, to); if (!raf && !reduceMotion) loop(); };

  // ------------------------------------------------------ interaction ---
  function wireStage() {
    const neighbors = (id) => new Set([id, ...g.adj.get(id)]);
    stage.addEventListener("pointerover", (e) => {
      const el = e.target.closest(".ln"); if (!el || drag) return;
      const keep = neighbors(el.dataset.node);
      stage.classList.add("focus");
      g.nodes.forEach((n) => n.el.classList.toggle("hl", keep.has(n.id)));
      g.edges.forEach((ed) => ed.el.classList.toggle("hl", ed.a === el.dataset.node || ed.b === el.dataset.node));
    });
    stage.addEventListener("pointerout", (e) => {
      if (e.target.closest(".ln") && !e.relatedTarget?.closest?.(".ln")) stage.classList.remove("focus");
    });
    stage.addEventListener("pointerdown", (e) => {
      const el = e.target.closest(".ln"); if (!el) return;
      const node = g.byId.get(el.dataset.node);
      drag = { node, x0: e.clientX, y0: e.clientY, moved: false };
      el.setPointerCapture(e.pointerId);
      reheat(0.3);
    });
    stage.addEventListener("pointermove", (e) => {
      if (!drag) return;
      if (Math.hypot(e.clientX - drag.x0, e.clientY - drag.y0) > 4) drag.moved = true;
      const r = stage.getBoundingClientRect();
      drag.node.x = e.clientX - r.left; drag.node.y = e.clientY - r.top;
      drag.node.vx = drag.node.vy = 0;
      if (reduceMotion) paint();
    });
    const end = () => { if (drag) { setTimeout(() => (drag = null)); reheat(0.2); } };
    stage.addEventListener("pointerup", end);
    stage.addEventListener("pointercancel", end);
    // Click (not drag) opens the film or the person's profile.
    stage.addEventListener("click", (e) => {
      const el = e.target.closest(".ln"); if (!el) return;
      e.stopPropagation();
      if (drag?.moved) return;
      const n = g.byId.get(el.dataset.node);
      if (n.kind === "film") sr.openDetail(n.f.upc);
      else if (n.kind === "person") sr.openPerson(n.pid);
      else sr.toast(`<b>${esc(n.label)}</b> scored ${n.films.size} films on your shelf`);
    });
  }

  addEventListener("resize", () => { if (stage?.isConnected) { measure(); reheat(0.3); } });

  function stop() { cancelAnimationFrame(raf); raf = null; drag = null; }

  return { render, stop };
};
