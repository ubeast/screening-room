/* ==========================================================================
   The "a new version is available" bar at the top of the main page.

   Asks the catalog's own server (GET /api/update; updates.py does the
   asking of GitHub, and only in the downloaded app). Nothing shows unless
   the answer names a newer version. "Not now" hides that version for good;
   the next one shows again. Opened from disk there's no server: nothing
   happens.

   The bar sits inside the fixed top bar, which grows to make room, so the
   sticky filter toolbar follows by itself (app.js watches the height). Its
   own up-* classes only: the locked film page is not touched.
   ========================================================================== */
(() => {
  "use strict";
  if (location.protocol === "file:") return;
  const DISMISSED_KEY = "sr-update-dismissed";
  // Private browsing can refuse storage: then "Not now" lasts for this visit.
  const dismissed = () => { try { return localStorage.getItem(DISMISSED_KEY); } catch { return null; } };
  const dismiss = (v) => { try { localStorage.setItem(DISMISSED_KEY, v); } catch { /* see above */ } };

  function show({ version, url }) {
    const bar = document.createElement("aside");
    bar.className = "up-bar";
    bar.setAttribute("aria-label", "App update");
    const text = document.createElement("p");
    text.textContent = `Screening Room ${version} is available`;
    // A new tab: leaving the catalog's own tab would close the app.
    const link = document.createElement("a");
    link.href = url;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.textContent = "Download ↗";
    const later = document.createElement("button");
    later.type = "button";
    later.textContent = "Not now";
    later.addEventListener("click", () => {
      dismiss(version);
      bar.remove();
      document.body.classList.remove("has-update");
    });
    bar.append(text, link, later);
    document.getElementById("topbar").prepend(bar);
    document.body.classList.add("has-update");
  }

  fetch("/api/update")
    .then((r) => (r.ok ? r.json() : null))
    .then((u) => { if (u?.version && u.url && u.version !== dismissed()) show(u); })
    .catch(() => { /* no server, or it has closed: nothing to say */ });
})();
