# Handoff: dvd-catalog

_Last updated: 2026-11-28. Rewritten at the end of each work session; history goes in git and `CHANGELOG.md`, not here._

## What this is

"Screening Room": turns a list of DVD barcodes into an offline HTML catalog with covers, trailers, trivia, a links graph and printable shelf QR stickers. The README has every feature; `AGENTS.md` has how to run and test it, the locked film page and the naming rules.

## Where things stand (checked 2026-11-28)

- **Location:** `~/dev/projects/active/dvd-catalog`.
- **Checks:** `uv run pytest -q`: 59 passed. `uv run ruff check`: clean. Run both outside the Claude Code sandbox, which blocks `uv`'s cache and the local port three tests need. mypy is not set up.
- **Git:** `main` is public at https://github.com/ubeast/screening-room (pushed 2026-11-28, MIT license). It starts from one clean commit, "Screening Room 1.0" (tag `v1.0`), because the old history held the user's own shelf and Gmail address. That old history is kept on the **local-only** branch `history-before-github` (with `mockup-changes`): never push those two. This repo's git identity is set to `ubeast` and GitHub's noreply address (`git config user.email`), so new commits don't expose the Gmail address. Push only with the user's yes.
- **`images/`** (the six mockup images) is temporary and stays out of git. The user decided 2026-11-28 that it will be deleted once the design is finalized. Ask before deleting it, and fix the links to it in `docs/improvement-ideas.md` then.
- **QR stickers from a phone:** the user doesn't use them (said 2026-11-28), so `dvd-serve --lan` stays off. The feature is still in the app. Without it, the server is needed only for trailers that play inside the page; everything else works from `site/index.html` opened from disk.
- **Shelf:** the 17-film public-domain sample shelf, not the user's own discs.
- **Film page: locked** by the user on 2026-11-28, as built in commit `6dec5be`. The rule is in `AGENTS.md`.
- **Ideas and the user's choices:** [`docs/improvement-ideas.md`](docs/improvement-ideas.md). A choice is not a build; this table says what exists.

| Mockup image (pictures only, in `images/`) | Built? (on `main`) |
|---|---|
| 1. Hero | **Partly:** the shorter top of the main page, with birthdays & anniversaries as one closed line above the filters (moved there 2026-11-28: at the bottom, long views hid it) |
| 2. Film detail (compact) | **Partly:** only the ticket style. The compact layout is not built |
| 3. Links | **Not built**, no change wanted. The app already had a Links view |
| 4. Theater, trivia, stickers | **Not built** as pictured. The features already existed |
| 5. Print booklet | **Not built**, no change wanted. The app already had printing |
| 6. Add barcodes | **Not built** |

- **Also built:** the ticket shows picture shape, edition and any non-DVD format when known; clicking All or a genre clears the search and any year, actor/director or "without the disc" filter.
- **Confirmed by the user (2026-11-28, in a browser):** all of the above, including the film page and its ticket. Claude has not seen it in a browser itself (the Chrome extension wasn't connected).

## Next steps

1. **Finish the first version locally** (the user's priority from 2026-11-28: "local is fine, will send to GitHub when this is finished"). Without the add-barcodes screen, discs are added the current way: `data/upcs.txt`, an AI with `docs/ai-curation-prompt.md`, then `dvd-build`.
   1. Done 2026-11-28: merged into `main` and tagged `v1.0`. Further fixes become 1.0.1, 1.0.2…, each with its own tag.
2. Done 2026-11-28: public on GitHub. Still worth doing: turn the "No catalog found" screen into a friendly start (sharing-plan.md, blocker 3); CI passed on GitHub for the first push (lint, tests, site scripts); Dependabot runs there too and will open update PRs.
3. Next version: the add-barcodes screen, as in the parked Plan below, on a new branch `add-barcodes` from `main`.
4. **Mac and Windows apps: the user wants them (said 2026-11-28, "remember").** What was agreed:
   - Keep Python (a Go rewrite was considered and rejected: days of work, same result for the user). Package with PyInstaller: a `.app` for Mac, built to run on both Apple-chip and Intel Macs, and an `.exe` for Windows.
   - Each is built on its own system: the Mac one locally, the Windows one by a GitHub Actions workflow (no Windows PC needed). Both attached as downloads to a GitHub Release per version tag.
   - Double-clicking starts the server and opens the catalog in the browser, so in-page trailers work. Each person's data lives in a normal folder outside the app (e.g. `Documents/Screening Room`), starting with the sample shelf, so updating the app never touches their films. Not Mac-only anywhere: Windows and Linux must keep working.
   - Unsigned at first: Mac and Windows warn on first open (instructions go on the download page). Signing costs money (Apple $99/year): ask the user before paying.
   - Most useful together with the add-barcodes screen (step 3): without it, adding discs still means editing two text files and clicking a "Rebuild catalog" button. For the user's own Mac, the workspace's usual `~/Applications` app ("make it an app") can come sooner if they ask.
5. User to review the remaining ideas (blank Decision cells in `docs/improvement-ideas.md`).

## Plan: add-barcodes screen (C1), approved and parked for the next version

Everything here is **Not built**. Written 2026-11-28 on Opus. **The user approved it on 2026-11-28 and parked it for the next version of the app.** The first version is to be finished and made available without it. Don't start it until the user picks it up again.

### The user's decisions (2026-11-28)

- **Remove samples** hides the 17 sample films and can be undone. Nothing is deleted.
- **Saving needs `uv run dvd-serve`.** Opened straight from disk, the screen explains that instead.
- **13-digit ticket barcode:** left as it is (the film page stays locked).
- **Only the computer running `dvd-serve` can add or remove discs.** Phones on the Wi-Fi (`--lan`) can look, not change. "Computer", not "Mac": the app **will be offered for anyone to use**, so nothing in it may be Mac-only (Windows and Linux must work too).

### What the user sees

As mockup image 6, without shelf location and without camera scanning (C2, not now):

- A **"+ My Collection"** button in the top bar opens a panel over the collection (its own URL, `#collection`, so Back closes it).
- **Samples banner:** "Sample shelf active (17 classics) · Remove samples". Once hidden: "Samples hidden · Show them again".
- **Left: paste box.** Any separators (new lines, commas, spaces). Each code is marked *Valid UPC*, *Valid EAN*, *Wrong check digit (typo?)*, *Already in your collection* or *Not a barcode*, as you type. Then **Look up & match**.
- **Right: Confirm matches (n of m).** For each barcode: the film's picture, "Is this *Charade* (1963)?", director · runtime · genres, and:
  - **Confirm & Add**
  - **No, search for it**: type a title (year optional); up to five film matches to pick from.
  - **Copy prompt for your AI**: the prompt from `docs/ai-curation-prompt.md` with this barcode and its shop title filled in (`sharing-plan.md` suggests it).
  - **Skip**
- **Status line:** "Looking up the next barcode…". The free barcode database allows about 6 lookups a minute and 100 a day, so a long paste is slow; the line says so.
- **Recently added:** each film with a **Remove** button and an Undo. No edit pencil (it was for shelf location).
- After adding, the catalog updates in the background ("Updating catalog…"), then the page reloads with the new films, panel still open.
- **On a phone, or opened from disk:** the panel shows a short note in place of the paste box ("Add discs on the computer that runs dvd-serve" / "Start `uv run dvd-serve`, then add discs there").

### How it works

**Data files** (still plain files you can edit by hand):
- The 17 samples move from `data/upcs.txt` to a new `data/samples.txt`. `data/upcs.txt` becomes *your* discs only (empty at first). A new `data/library.json` holds `{"show_samples": true}`. `lookup.load_upcs` reads both, skipping samples when hidden, so the wall, Links, Trivia and Print all agree.
- Adding writes the same things you would by hand: a line in `data/upcs.txt` (`<barcode>  # Title (year)`) and `{"title", "year"}` in `data/overrides.json`. Removing takes both out again. Comments and other entries are kept.
- New module `src/dvd_catalog/collection.py` does all of this, through the atomic writes in `files.py`.

**Finding the film** (new `src/dvd_catalog/match.py`):
1. Barcode → shop title via UPCitemdb (`lookup.lookup_upc`, cached in `upc_lookup.json` as now).
2. Shop title → clean title and year guess (drop "[DVD]", "Widescreen", edition words, reusing `edition.py`'s patterns).
3. Wikipedia search for that title as a film, checked with the existing `enrich.description_matches`; director, runtime and genres from Wikidata. Unknown barcode → straight to "search for it".

**Server** (`dvd-serve`; its code moves from `cli.py` into a new `src/dvd_catalog/server.py`):
- `GET /api/status`: whether this browser may edit, sample count and whether shown, build state.
- `POST /api/lookup`, `/api/search`, `/api/add`, `/api/remove`, `/api/samples`.
- `GET /api/thumb?url=…`: passes film pictures through the server, **only from `upload.wikimedia.org`**, because the page's security policy allows only its own images.
- **Changes are accepted only when all four hold:** the request comes from this computer (loopback address), is addressed to `localhost`/`127.0.0.1`, carries this server's own `Origin`, and is JSON. Each stops a different trick: phones on the Wi-Fi, DNS rebinding, other websites posting to it, and plain form posts. Everything else gets 403. Works the same on every OS.
- The page's security policy changes `connect-src 'none'` to `'self'` (needed to talk to its own server; still nothing else).

**Rebuild:** a single background worker runs the pipeline after additions settle (a few seconds' pause, so pasting ten films means one rebuild). It skips the barcode step's waits for codes already looked up, and checks streaming only for the new films. Trade-off: the people step re-asks Wikidata about everyone on each run (a few batched requests per 50 people); fine for a home shelf, worth a cache only if shelves get into the hundreds.

**Settings:** new values in `config.py` (pause before rebuild, number of search matches, Wikipedia search URL) and in the `SETTINGS` block of `site/app.js`.

### The locked film page

Nothing in `openDetail`, its helpers, the detail/ticket/cast styles or the shared pieces listed in `AGENTS.md` changes. The panel uses its own new classes (not `.btn` restyled). Check before merging: `git diff 6dec5be` shows no change in those parts. Known and accepted: a 13-digit disc's ticket barcode draws only 12 digits.

### Order of work (several sessions)

1. Branch `add-barcodes` from `main`. Samples split, `library.json`, `collection.py`, tests.
2. `server.py`: API and the four-part write check, tests (these need local binding, see `AGENTS.md`).
3. `match.py`: title cleaning and Wikipedia search, tests with stubbed web replies.
4. The panel (HTML, CSS, JS) and the background rebuild.
5. README, `AGENTS.md` (test count, run notes), `docs/ai-curation-prompt.md` (the screen replaces most hand steps), C1 row in `improvement-ideas.md`, CHANGELOG.
6. The user tries it in a browser with a few of their own discs.

## Open questions

| Item | Observed | Don't know | How to find out | Options | Who decides |
|---|---|---|---|---|---|
| Ticket barcode for 13-digit codes | `upcSVG` in `site/app.js` cuts to 12 digits while printing the full code (read 2026-11-28; not reproduced with a 13-digit disc). A fix touches the locked film page. The user chose 2026-11-28 to leave it until needed | Whether any of your discs has a 13-digit barcode | Check your barcodes when adding them | 1. Fix once a 13-digit disc turns up, after you confirm the page change. 2. Leave | User |
| Compact film detail (L5, L11) | You liked mockup image 2, then locked the built film page. On hold | Whether the compact layout is dropped for good | Ask the user | 1. Drop it (suggested: you like the page as it is). 2. Keep it on hold | User |
| Trivia and print picture cards | You like the look in mockup image 4, unsure how to fit it in | Where they go | Ask the user | 1. Two cards below the collection (suggested: covers stay high). 2. Larger visual ⋯ menu. 3. Restyle only the Trivia start screen and print page top | User |
| `.github/` (CI workflow `ci.yml`, `dependabot.yml`) | The repo has no remote, so they never run | Whether you want them kept for a future GitHub copy | Ask the user | 1. Keep (harmless, ready if pushed later). 2. Remove (needs a yes: deletion) | User |
| `docs/sharing-plan.md` and `docs/improvement-ideas.md` | Unbuilt ideas kept inside the project | Whether they belong in `docs/IDEAS.md` / the backlog too | Ask the user | 1. Leave in the project (they are project-specific). 2. Add a line to `IDEAS.md`/backlog pointing at them | User |
