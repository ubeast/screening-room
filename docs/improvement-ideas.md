# Improvement ideas (for later review)

Status: recorded 2026-11-28. Building started the same day on branch
`mockup-changes`; `../HANDOFF.md` says what is built. The "Today" notes describe
the code before that. The owner has reviewed the six mockups (next section); the OpenBot
and Gemini ideas are still unreviewed. A blank Decision means undecided.

## Sources

| Tag | Source |
|---|---|
| **O** | OpenBot review (text supplied by the owner) |
| **G** | Gemini review (text supplied by the owner) |
| **M** | Mockups in [`../images/`](../images/) (untracked in git), as reviewed by Claude |

"Today" was checked by reading the code on 2026-11-28 (commit `9c3c4e6`), plus
screenshots for the layout points. The suggestions themselves were not
prototyped. "Size" is a rough guess: S = part of a session, M = about a session,
L = several.

## Owner's review of the mockups (2026-11-28)

| Mockup | Owner's comment | Recorded as |
|---|---|---|
| 1. [Hero](../images/01-hero-wall.jpeg) | "I like the shorter hero version." | **Yes** (L1) |
| 2. [Film detail](../images/02-film-detail.jpeg) | "I like the shorter version" | **Yes**: the more compact detail page (L5, L11). This covers the shorter synopsis and tighter layout (confirmed by the owner) |
| 3. [Links](../images/03-links-six-degrees.jpeg) | "no opinion. I am fine with what we have." | **No change** (L4) |
| 4. [Theater, trivia, stickers](../images/04-theater-trivia-qr.jpeg) | "seems to be a combination of features we have. I like the graphical display of the trivia and print but not sure how to incorporate" | **Liked, placement undecided** (L10) |
| 5. [Print booklet](../images/05-print-catalog-booklet.jpg) | "we already have this." | **No change** (L3). Confirmed by the owner. The one difference: the mockup's index has Director and Genres columns; ours has Rating instead (each film's full entry already shows director and genres) |
| 6. [Add barcodes](../images/6-add-upcs.jpeg) | "agreed about the photo scanning option but would like to be able to add upcs and this looks like an awesome screen to add upcs. really like the design. we don't use shelf location. also like that we can easily remove samples." | **Yes** to the screen (C1), with sample removal and without shelf location. Barcodes are typed or pasted; no camera scanning for now (C2). Confirmed by the owner |

### What the liked designs involve

**Shorter hero (L1).** In mockup 1 the title, buttons, collection stats, genre
chips and the top of the covers all fit in one laptop-height window.

- The logo, view tabs, search and buttons share one row. Today the tabs sit on a
  second row in a 1376 px wide window.
- Keep the real stats; the mockup's watched and wishlist counts are invented.
- The mockup omits "Birthdays & anniversaries". Decided 2026-11-28: one closed line above the filters, in every view (built on `mockup-changes`).

**Compact film detail (L5, L11).** Mockup 2 fits one window: case, disc and
ticket on the left; title, quote, a short plot synopsis, a compact credits block
and a single scrolling row of cast on the right.

- Today the synopsis is a long encyclopedia introduction and the cast wraps onto
  two rows.
- Where the short synopsis comes from is undecided.
- Keep the real data; the mockup's ticket date and cast captions are wrong.

**Trivia and print cards (L10).** Both features exist; what is liked is the
visual presentation. Where to use it is undecided.

**Add barcodes screen, "My Collection" (C1).** From mockup 6:

- A "+ My Collection" button in the top bar opens it over the collection.
- A "Sample shelf active (17 classics)" banner with **Remove samples**.
- Left: a box to paste UPC or EAN barcodes, each marked valid or not, and
  "Look up & match".
- Right: "Confirm matches (2 of 3)": cover, "Is this *Gladiator* (2000)?",
  director, runtime and genres, with **Confirm & Add**, "No, search for it" and
  "Copy prompt for your AI". Then a progress line for the next barcode.
- Below: "Recently added", each with edit and delete.

Changes from the mockup:

- No "Scan with camera" button for now.
- No shelf location in "Recently added" (see C9).
- Flag barcodes already on the shelf: two of the three in the mockup are sample
  discs (*Charade* and *Metropolis*).
- Show unknown barcodes in a "couldn't find" list so none are silently dropped.
- Use the app's own header and views; the mockup's tabs are not real.

The screen could only save while `dvd-serve` is running, not when `index.html`
is opened directly. More design notes (daily lookup limit, keeping samples
separate) are in [`sharing-plan.md`](sharing-plan.md).

Undecided points for all of the liked designs are listed under "Open questions"
in [`../HANDOFF.md`](../HANDOFF.md).

## Corrections to the source reviews

Read these first; some suggestions rest on them.

| Claim | What the code shows |
|---|---|
| O: edition details, shelf location and ratings live only in the browser | Edition details and shelf location are in `data/overrides.json` (tracked in git). The browser stores only cover size, trivia best score, screensaver corner count and the print page's QR address. There are no personal ratings. |
| O: no search across people | The toolbar search covers directors, cast, characters and composer. There are also Director and Actor filter panels. |
| O: no empty state | Shows "Nothing on the shelf matches that." |
| O: no "clear all" or match count | "N of M films" is always shown; "Clear all" appears when two or more filters are active. |
| O: no hint for keyboard shortcuts | Buttons carry key badges and the footer says "Press ? for keyboard shortcuts" (badges are hidden on touch screens). |
| O: add `.env.example` guidance for TMDB | `.env.example` and the README already explain it. No `.env` exists here, so streaming is off. An in-page prompt does not exist. |
| O: `ui-improvements` branch should be pruned | Only `main` exists. Nothing to prune. |
| G: add EAN-13 support | Partly there: `lookup.py` accepts 12 and 13 digit barcodes. The ticket stub does not (see "Problem found" below). Whether the rest of the pipeline handles a 13-digit disc is untested. |

## Problem found while checking

**13-digit barcodes would draw a wrong ticket barcode.** `upcSVG` in
`site/app.js` cuts the code to 12 digits and draws it as UPC-A, while the digits
printed underneath are the full code. No effect on the current sample shelf,
whose 17 barcodes are all 12 digits. Not reproduced with a 13-digit disc.
Size S. Decision:

## Layout and polish

| ID | Idea | From | Today / notes | Size | Decision |
|---|---|---|---|---|---|
| L1 | Shorter hero so covers show on the first screen | M | Hero, stats and birthdays put the first cover about 1,400 px down in a 1376 px wide screenshot | S | Yes |
| L2 | Hide empty box office; replace the box office stat (for example with directors or genres) | M | Only 4 of 17 films have box office | S | |
| L3 | Director and genres in the printed index | M | Index is Title, Year, Rating, Runtime; only 2 of 17 films have a rating | S | No: have it |
| L4 | Brighter Links lines, bigger nodes | M | Lines are faint; 10 of 17 films share nobody. Six Degrees chain display already exists | S | No |
| L5 | Short plot synopsis instead of the encyclopedia intro | M | Needs a new text source or a hand-written override | M | On hold: film page locked |
| L6 | Studio field on the detail page | M | Not shown today; needs a new data field | S | |
| L7 | Cross-fade or morph between views | O | Cards animate in; the View Transitions API is not used. Must respect reduced motion | S | |
| L8 | Phone filter panel (bottom sheet) | O | The toolbar is deliberately not pinned on phones | M | |
| L9 | First-run tour; "sample shelf" banner | O, G | Neither exists. An empty catalog shows only "No catalog found". Banner is also in [`sharing-plan.md`](sharing-plan.md) | S to M | Sample banner: yes. Tour: open |
| L10 | Picture cards for Trivia and Print | M (owner liked) | Both features exist; placement undecided (see `../HANDOFF.md`) | S to M | Liked, placement open |
| L11 | Compact film detail that fits one window | M (owner liked) | Cast wraps onto two rows; pairs with L5 | S to M | On hold: film page locked |

## Collection management

| ID | Idea | From | Today / notes | Size | Decision |
|---|---|---|---|---|---|
| C1 | "My Collection" page: paste barcodes, confirm each match, add, rebuild one disc at a time | G, M | **Built** on branch `add-barcodes` (2026-11-28): `site/collection.js`, `server.py` (write endpoints with a four-part check, so `--lan` phones can't change anything), `connect-src 'self'`. See README "Adding a DVD" | L | Yes |
| C2 | Phone camera barcode scanning (to open a film or queue a new one) | G, M | See "Constraints" | M to L | Not now |
| C3 | Watched, want to watch, personal ratings, loaned to (person and date) | G, M (O mentions ratings) | None exist. Needs a storage decision; see "Constraints" | M | |
| C4 | Export and import of your own data as a backup | O | Edition data is already in files under git. Only becomes important if C3 stores data in the browser | S | |
| C5 | Box sets: one barcode mapped to several films | G | One entry per barcode today | M to L | |
| C6 | Finish EAN-13 support | G | See corrections and "Problem found" | S to M | |
| C7 | Fix a poster or trailer from the detail page | G | Done by editing `overrides.json`. Needs the same write endpoints as C1 | M | |
| C8 | Prompt in the page to enable streaming | O | Setting up a TMDB key is the owner's step (free account) | S | |
| C9 | Group Shelf view rows by shelf location, with plaques and arrow-key browsing | G | `edition.location` exists but the shelf rows ignore it | M | No: shelf location unused |
| C10 | Spine-sized labels (14 mm: title, year, small QR) | G | Stickers come in three sizes, none spine shaped. A QR that small may not scan; test a print first | S | |

## Discovery, play and atmosphere

| ID | Idea | From | Today / notes | Size | Decision |
|---|---|---|---|---|---|
| P1 | "You might like" / "watch next" from shared genres and people | O | Not present. Could share logic with P2 and the Links graph | M | |
| P2 | Double feature picker, showing what links the two films | G | Extends Surprise me | S to M | |
| P3 | Sound: projector hum, case snap, roulette clicks | O, G | No audio today. Muted by default with a toggle | M | |
| P4 | Flip the case to a back cover | O, G | No back-cover art is collected. G's version builds a back from synopsis and cast, which avoids needing (copyrighted) scans | M | |
| P5 | Lobby / kiosk mode for a TV or tablet (`?lobby=1`) | G | Extends the screensaver | M | |
| P6 | Seasonal visuals (for example December snow) | O | Seasonal hero picks exist; no visual themes | S | |
| P7 | Trivia history, leaderboard, difficulty that adapts | O | Only the best score is kept, in the browser | M | |
| P8 | Share a shelf with a friend (link or mini page) | O | See [`sharing-plan.md`](sharing-plan.md). Publishing exposes notes and locations, and cover scans | L | |

## Code and quality

| ID | Idea | From | Today / notes | Size | Decision |
|---|---|---|---|---|---|
| Q1 | Allow specific live requests from the page (for example streaming) | O | C1 needed it: now `connect-src 'self'` (the page's own server only). Streaming is still fetched at build time | S | Done for C1 |
| Q2 | Screenshot comparison tests | O | None. The GitHub workflow never runs (no remote), so this would have to run locally | M | |

## Constraints to settle before building

- **Writing from the page.** The site is static and `dvd-serve` is read-only.
  C1, C7 and a file-based C3 all need it to accept changes, which is a security
  change, especially with `--lan`.
- **Camera over Wi-Fi.** Browsers generally allow live camera access only on
  `https` or `localhost`, so a phone on the plain `http` LAN address would be
  refused. Built-in barcode reading (`BarcodeDetector`) is also missing in some
  browsers, Safari included, as far as known (not tested). A "take a photo"
  upload with a bundled decoder may work instead (not tested).
- **Personal information.** Loan tracking records people's names. Anything in
  `overrides.json` is tracked in git and copied into `site/catalog.js`, and the
  workspace rules keep personal information out of `~/dev`. Decide where it
  would live before building C3.
- **Mockups are illustrations.** They contain invented counts and garbled text
  (for example "4K DVD", "ROMEDY", a 1926 date on the *Metropolis* ticket, a
  "968 MIN" runtime). Take layout ideas only.

## Suggested order (Claude's suggestion, not a decision)

Covers the owner's choices so far.

1. L1, the shorter hero: small and visible.
2. L5 and L11, the compact film detail: on hold, the film page is locked
   (`../AGENTS.md`).
3. C1, the add-barcodes screen with sample removal: the largest piece (about a
   week in `sharing-plan.md`).
4. L10, once a placement is chosen.

The barcode problem above belongs with C1, since that screen accepts 13-digit
codes.
