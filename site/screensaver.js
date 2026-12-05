/* ==========================================================================
   Idle screensaver — the bouncing-logo screensaver of every DVD player,
   with one of your discs as the logo.

   * Starts after SETTINGS.idleMs with no input, never during a trailer or
     while a dialog is open.
   * Every wall bounce swaps the disc art to the next film and re-tints the
     glow. Hitting a corner exactly gets a celebration and a running tally
     (kept in localStorage, because everyone has waited for that corner).
   * Any input dismisses it. The dismissing click is swallowed so it doesn't
     also press whatever was under the pointer.
   * Reduced motion: no bouncing; the disc sits centered and cross-fades.
   ========================================================================== */

/**
 * One animation frame of the bouncing logo. Pure (no page access), so
 * tests/js/screensaver.test.mjs can check it with Node.
 *
 * `s` holds {x, y, vx, vy, armed} and is updated in place; maxX/maxY are how
 * far the logo can travel (window size minus logo size). Returns whether it
 * bounced and whether that bounce counts as a corner hit.
 *
 * Why `armed`: arriving at a corner rarely touches both walls in the same
 * frame. The first wall counts (the other is within `slop` px), and a few
 * frames later the second wall would count again: one corner, two hits.
 * After a hit, no other hit counts until the logo has left the corner.
 *
 * An axis with no room to move (a window smaller than the logo) never
 * bounces; otherwise it would "bounce", and count corners, every frame.
 */
(window.SR_LIB ||= {}).bounceStep = (s, dt, maxX, maxY, slop) => {
  const axis = (pos, vel, max) => {
    if (max <= 0) return { pos: 0, vel, hit: false };
    pos += vel * dt;
    if (pos <= 0 || pos >= max) return { pos: Math.max(0, Math.min(max, pos)), vel: -vel, hit: true };
    return { pos, vel, hit: false };
  };
  const ax = axis(s.x, s.vx, maxX), ay = axis(s.y, s.vy, maxY);
  s.x = ax.pos; s.vx = ax.vel; s.y = ay.pos; s.vy = ay.vel;
  const nearX = maxX > 0 && (s.x <= slop || s.x >= maxX - slop);
  const nearY = maxY > 0 && (s.y <= slop || s.y >= maxY - slop);
  const inCorner = nearX && nearY;
  const corner = (ax.hit || ay.hit) && inCorner && s.armed !== false;
  if (corner) s.armed = false;
  else if (!inCorner) s.armed = true;
  return { bounced: ax.hit || ay.hit, corner };
};

(window.SR_MODULES ||= {}).screensaver = (sr) => {
  "use strict";
  const { $, shuffle, reduceMotion, SETTINGS } = sr;
  const CORNER_KEY = "screening-room.screensaver.corners";
  const SPEED = 130;           // px per second on each axis
  const CORNER_SLOP = 6;       // px: how close to a corner counts as a hit
  const FADE_SWAP_MS = 6000;   // reduced-motion cover change interval
  const ACTIVITY = ["pointermove", "pointerdown", "keydown", "wheel", "touchstart", "scroll"];
  // ?idle=5 shortens the wait to 5 seconds, for trying it out.
  const IDLE_MS = (+new URLSearchParams(location.search).get("idle") * 1000) || SETTINGS.idleMs;

  let idleTimer = null, raf = null, swapTimer = null, active = false;
  let x = 0, y = 0, vx = SPEED, vy = SPEED, last = 0, order = [], k = 0;
  const root = () => $("#screensaver");
  const corners = {
    get() { try { return +localStorage.getItem(CORNER_KEY) || 0; } catch { return 0; } },
    add() { const n = this.get() + 1; try { localStorage.setItem(CORNER_KEY, String(n)); } catch { /* ignore */ } return n; },
  };

  function nextDisc() {
    const f = order[k++ % order.length];
    $("#ssDisc").style.setProperty("--disc-art", `url('${f.poster}')`);
    root().style.setProperty("--ss-glow", f.palette?.accent || "#d4a873");
  }

  function showCorners(n, fresh) {
    const el = $("#ssCorners");
    el.textContent = n ? `Corner hits: ${n}` : "";
    if (fresh) { el.classList.remove("pop"); void el.offsetWidth; el.classList.add("pop"); }
  }

  function start() {
    if (active || sr.isBusy() || document.hidden || !sr.FILMS.length) return schedule();
    active = true;
    order = shuffle(sr.FILMS); k = 0;
    nextDisc();
    showCorners(corners.get(), false);
    const el = root(), logo = $("#ssLogo");
    el.hidden = false;
    sr.hero.pause(true);
    if (reduceMotion) {
      logo.style.transform = "translate(-50%, -50%)";
      logo.classList.add("centered");
      swapTimer = setInterval(nextDisc, FADE_SWAP_MS);
      return;
    }
    const w = logo.offsetWidth, h = logo.offsetHeight;
    x = Math.random() * Math.max(0, innerWidth - w); y = Math.random() * Math.max(0, innerHeight - h);
    vx = SPEED * (Math.random() < 0.5 ? -1 : 1); vy = SPEED * (Math.random() < 0.5 ? -1 : 1);
    last = performance.now();
    // Position and direction for this run; bounceStep updates them each frame.
    const s = { x, y, vx, vy, armed: true };
    const step = (now) => {
      const dt = Math.min(0.05, (now - last) / 1000); last = now;
      // A corner = both walls at once, or the other wall within a few px
      // (counted once per corner; see bounceStep above).
      const hit = window.SR_LIB.bounceStep(s, dt, innerWidth - w, innerHeight - h, CORNER_SLOP);
      if (hit.bounced) nextDisc();
      if (hit.corner) celebrate();
      logo.style.transform = `translate(${s.x}px, ${s.y}px)`;
      raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
  }

  function celebrate() {
    showCorners(corners.add(), true);
    const el = root();
    el.classList.remove("corner"); void el.offsetWidth; el.classList.add("corner");
  }

  function stop() {
    if (!active) return;
    active = false;
    cancelAnimationFrame(raf); clearInterval(swapTimer);
    root().hidden = true;
    root().classList.remove("corner");
    $("#ssLogo").classList.remove("centered");
    if (!sr.isBusy()) sr.hero.pause(false);
  }

  function schedule() {
    clearTimeout(idleTimer);
    idleTimer = setTimeout(start, IDLE_MS);
  }

  function onActivity(e) {
    if (active) {
      // Swallow the click that wakes the screen.
      if (e.type === "pointerdown") {
        e.preventDefault(); e.stopPropagation();
        const swallow = (c) => { c.preventDefault(); c.stopPropagation(); };
        addEventListener("click", swallow, { capture: true, once: true });
        // If the press never becomes a click (e.g. a drag), don't eat the next real one.
        setTimeout(() => removeEventListener("click", swallow, { capture: true }), 600);
      }
      if (e.type === "keydown") { e.preventDefault(); e.stopPropagation(); }
      stop();
    }
    schedule();
  }

  ACTIVITY.forEach((t) => addEventListener(t, onActivity, { capture: true, passive: t !== "pointerdown" && t !== "keydown" }));
  document.addEventListener("visibilitychange", () => (document.hidden ? clearTimeout(idleTimer) : schedule()));
  schedule();

  return { start, stop };
};
