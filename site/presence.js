/* ==========================================================================
   Tells the catalog's server when this page opens and closes.

   The desktop app quits by itself once no catalog page has been open for a
   few seconds (server.Presence, desktop.py), so closing the catalog in the
   browser closes the app. A reload says goodbye and hello again within
   that time. Opened from disk there's no server: nothing is sent. Plain
   `dvd-serve` receives these and ignores them.
   ========================================================================== */
(() => {
  "use strict";
  // Neither has a server to tell: a file, or the GitHub Pages test drive.
  if (location.protocol === "file:" || document.documentElement.dataset.testdrive) return;
  const id = crypto.randomUUID ? crypto.randomUUID() : `p${Date.now()}${Math.random().toString(36).slice(2)}`;
  // keepalive: the goodbye must still go out while the page is closing.
  const send = (path) => fetch(path, {
    method: "POST", keepalive: true,
    headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id }),
  }).catch(() => { /* the app may already be closed */ });
  send("/api/hello");
  addEventListener("pagehide", () => send("/api/bye"));
  // Back/Forward can bring a closed page back from the browser's memory.
  addEventListener("pageshow", (e) => { if (e.persisted) send("/api/hello"); });
})();
