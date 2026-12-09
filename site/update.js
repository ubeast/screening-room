/* ==========================================================================
   The bar at the top of the main page: "a new version is available" in the
   app, or "this is a test drive" on the GitHub Pages copy (pages.yml marks
   <html data-testdrive="download address">).


   The same answer names the running version, shown under the name at the top left.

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

  // "Not now" is offered only when there is something to put off (onLater).
  function show(message, linkText, url, onLater) {
    const bar = document.createElement("aside");
    bar.className = "up-bar";
    bar.setAttribute("aria-label", onLater ? "App update" : "Test drive");
    const text = document.createElement("p");
    text.textContent = message;
    // A new tab: leaving the catalog's own tab would close the app.
    const link = document.createElement("a");
    link.href = url;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.textContent = linkText;
    bar.append(text, link);
    if (onLater) {
      const later = document.createElement("button");
      later.type = "button";
      later.textContent = "Not now";
      later.addEventListener("click", () => {
        onLater();
        bar.remove();
        document.body.classList.remove("has-update");
      });
      bar.append(later);
    }
    document.getElementById("topbar").prepend(bar);
    document.body.classList.add("has-update");
  }

  const testDrive = document.documentElement.dataset.testdrive;
  if (testDrive) {
    show("Test drive with sample films", "Get the app ↗", testDrive);
    return;
  }

  fetch("/api/update")
    .then((r) => (r.ok ? r.json() : null))
    .then((u) => {
      // The running version, for under the name at the top left.
      const line = document.getElementById("appVersion");
      if (u?.current && line) {
        line.textContent = `Version ${u.current}`;
        line.hidden = false;
      }
      if (!u?.version || !u.url || u.version === dismissed()) return;
      show(`Screening Room ${u.version} is available`, "Download ↗", u.url, () => dismiss(u.version));
    })
    .catch(() => { /* no server, or it has closed: nothing to say */ });
})();
