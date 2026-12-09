/* ==========================================================================
   Practice answers for "+ My Collection" in the test drive.

   The GitHub Pages copy has no server, so visitors couldn't see how adding a
   disc works. This stands in for the server's API, in memory only: nothing is
   looked up, saved or sent, and reloading starts over. It does nothing unless
   the page is marked as a test drive (pages.yml; collection.js asks for it).

   The example "discs" are films already on the sample shelf, so every title,
   cover and detail shown is real catalog data. Their barcodes start with 2,
   the range shop products don't use, so they can't be mistaken for a real
   disc's.
   ========================================================================== */
window.SR_PRACTICE = (() => {
  "use strict";
  // Practice barcode -> sample film's barcode. null: "the lookup doesn't know
  // this disc", so the visitor also sees how adding by title works.
  const DISCS = {
    "200000000011": "025192117404",   // Charade
    "200000000028": "715515189514",   // His Girl Friday
    "200000000035": null,
  };
  const TITLE_HINT = "Metropolis";    // a sample film to type for the unknown disc
  const DELAY_MS = 600;               // long enough to see "Looking up…"
  const REAL_DISC = "The test drive can't look up real barcodes; the app does. Try the example barcodes.";

  /** An in-memory stand-in for the server, over the sample shelf `films`. */
  function server(films, delayMs = DELAY_MS) {
    const added = [];                 // newest first, like the real "Your discs"
    const candidate = (f) => ({
      title: f.title, year: f.year, runtime: f.runtime, genres: f.genres, poster: f.poster,
      director: f.director ? [f.director] : [],
    });
    const answers = {
      "/api/status": () => ({ can_edit: true, own: [...added], samples: { count: 0 } }),
      "/api/lookup": ({ upc }) => {
        if (!(upc in DISCS)) throw new Error(REAL_DISC);
        const film = films.find((f) => f.upc === DISCS[upc]);
        return { candidates: film ? [candidate(film)] : [] };
      },
      "/api/search": ({ title, year }) => ({
        candidates: films
          .filter((f) => f.title.toLowerCase().includes(title.toLowerCase()) && (!year || f.year === year))
          .map(candidate),
      }),
      "/api/add": ({ upc, title, year }) => {
        added.unshift({ upc, title, year });
        return {};
      },
      "/api/remove": ({ upc }) => {
        const i = added.findIndex((d) => d.upc === upc);
        return { removed: i < 0 ? { title: upc } : added.splice(i, 1)[0] };
      },
    };
    return (path, body) => new Promise((resolve, reject) => {
      setTimeout(() => {
        try { resolve(answers[path](body)); } catch (err) { reject(err); }
      }, path === "/api/status" ? 0 : delayMs);
    });
  }

  return { codes: Object.keys(DISCS), titleHint: TITLE_HINT, server };
})();
