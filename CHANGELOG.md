# Changelog: screening-room

What changed in this project and why, newest first. Add a dated entry at the end of each work
session that changed something. A Mac app build or an artifact publish also gets a line with
its version (standard §1, "App versions"). Never rewrite old entries.

---

## 2026-12-08: practise adding discs in the test drive (branch `testdrive-adding`)

- My Collection in the online test drive only said "get the app". It now shows the real add screens
  with three example barcodes: two are recognised, one is not (add it by title). Nothing is looked up
  or saved. The downloaded app behaves as before.
- The test drive now shows the version under the name, stamped from `pyproject.toml` when published.
- The test drive's bar has **← Back to GitHub**: there was no obvious way back to the project page.
- The bar now starts with a **DEMO** badge on a solid amber background: it wasn't evident enough.
- My Collection's demo box got the same badge and colour, a large "Click to fill in sample barcodes"
  button and three numbered steps.

## 2026-12-08: birthdays & anniversaries open by default (branch `almanac-open`)

- The user asked for the cards to show without a click. The section above the filters now opens on
  every load; clicking its line still closes it. Film page untouched. Mac app 1.2.0 rebuilt locally.

## 2026-12-08: finishing touches before 1.2 is published (branch `finish-1.2`)

- A failed barcode lookup now offers **Search by title instead** beside Try again and Skip, so adding
  a disc never dead-ends (before, only the daily-limit case led to the title box).
- Between 561 and about 1000 px wide, the search box and buttons overflowed to the left, over the
  name and off the screen. The search box now sits beside the name, the buttons take their own row,
  and the name and version show down to 561 px (before, hidden from 720 px). Film page untouched.
- "Your films" became "your catalog" where it meant what the app stores (README, release notes,
  app window, `READ ME.txt`): the app keeps a list of discs, not the films.

## 2026-12-08: version 1.2.0 tagged `v1.2`

- Test drive, update bar and version number merged into `main` and pushed; GitHub Pages switched
  on. Release notes list what's new. Tagged `v1.2`; draft release with Apple-chip Mac, Intel Mac
  and Windows downloads, all self-tested. Not yet published.

## 2026-12-08: version bigger and white (branch `test-drive`)

- Small grey text was too easy to miss; it is now larger and white.
  Apple-chip app 1.2.0 rebuilt and self-tested (a test build, not released).

## 2026-12-08: version moved to the main page (branch `test-drive`)

- It was too hidden in the ⋯ menu: "Version 1.2.0" now sits under the "Screening Room"
  name at the top left, and is gone from the menu. Film page untouched.
- Checked: 151 Python + 6 Node tests, ruff, mypy; headless Chrome; Apple-chip app 1.2.0 rebuilt
  and self-tested (a test build, not released).

## 2026-12-08: version shown in the catalog's ⋯ menu (branch `test-drive`)

- The app window starts hidden, so the version there was hard to find. The bottom of the ⋯ menu
  now says "Version 1.2.0"; `/api/update` also reports the running version. Film page untouched.
- Checked: 151 Python + 6 Node tests, ruff, mypy; the open menu in headless Chrome; Apple-chip
  app 1.2.0 rebuilt and self-tested (a test build, not released).

## 2026-12-08: version shown in the app window (branch `test-drive`)

- The app window lists "Version: 1.2.0" under the catalog address and films folder, so someone
  reporting a problem can say which app they have. Nothing changes on the catalog pages.
- Checked: 151 Python + 6 Node tests, ruff, mypy. Apple-chip app 1.2.0 built and self-tested
  (a test build in `output/`, not released); the window not yet seen on screen.

## 2026-12-07: test drive on GitHub Pages (branch `test-drive`)

- Visitors can try the catalog before downloading: `.github/workflows/pages.yml` publishes the
  sample shelf; the published copy shows a "Test drive" bar, My Collection points to
  the download, and nothing looks for the app's server. README gains "Try it in your browser".
- Checked: 150 Python + 6 Node tests, ruff, mypy; headless Chrome on a marked copy under a
  subfolder (main page, My Collection, trailer, print page, narrow window). Not published.

## 2026-12-07: "new version available" bar, version 1.2.0 (branch `update-note`)

- The downloaded app asks GitHub once a day for the latest published release and, if it's newer,
  shows a bar on the main page with **Download** and **Not now** (`updates.py`, `site/update.js`).
  Off when running from the code, and with `SCREENING_ROOM_UPDATE_CHECK=off`. It must ship in
  1.2: version 1.1 can't announce anything.
- README's privacy list now mentions the daily check; release notes say what's new.
- Checked: 148 Python + 6 Node tests, ruff, mypy; the bar in headless Chrome (wide, narrow,
  scrolled, "Not now", film page unchanged); the live GitHub question (answers v1.1).
- Mac app 1.2.0 test build (Apple chip) passed its self-test; not released, no tag.

## 2026-12-05: notes only

- CI and a build-only "Release apps" run passed after the push: all three apps built and passed
  their self-tests.
- Decided by the user: no new Mac or Windows release until C12 (the "new version available" note)
  is built; it ships in 1.2. A plan is in the local ideas list, not yet approved.
- Two open questions in `HANDOFF.md`: QR stickers printed from the desktop app can't be opened by
  a phone, and the "your films" wording (the app keeps the list, not the films).

## 2026-12-05: pushed; CI fix for the page tests

- Both reviews' fixes pushed to GitHub with the user's yes, as one commit (the 20 local commits
  combined, so in-between notes stayed private).
- CI's first run of the page tests failed: Node 24 on GitHub reads `node --test tests/js/` as one
  script to run. Now `node --test "tests/js/*.test.mjs"`, which works there and locally.

## 2026-12-05: fixes from a second review (merged into `main`, pushed)

A second full review found what the first missed; the user asked to fix everything.

- **Streaming step no longer stops on one film** (`streaming.py`): a TMDB id that had gone
  (404) failed the whole step on every rebuild, and any outage did too. Now a film that can't be
  checked keeps its last result, a gone id is forgotten and looked up again, ids are saved as it
  goes, and after 3 failures in a row it stops asking. Inside a build, films checked in the last
  7 days keep their result (adding one disc no longer re-asks about the whole shelf);
  `dvd-streaming` and `dvd-build --refresh` check all. The page's "Checked" date is the oldest.
- **Correcting a wrong match now updates the cover and streaming:** `covers.json` and
  `tmdb_ids.json` remember which film each was for, so a barcode re-added as a different film
  gets a new cover and TMDB id. Covers saved before are adopted, not all fetched again; entries
  of removed discs are kept so a re-add is recognised.
- **Barcode database's daily limit** (`lookup.py`, `match.py`, `site/collection.js`): once it's
  used up, a build stops looking up barcodes for that run instead of waiting a minute per
  barcode, and the panel asks for the title (the disc can still be added). An hour later it tries
  again.
- `upc_lookup.json`: the panel and a rebuild no longer overwrite each other's new lookups.
- Plainer page messages for a catalog opened from its file: they point to the Screening Room app
  first (theater note and opening note; the locked film page is untouched).
- `READ ME.txt` in the data folder: how to find the hidden window, and the new
  `.screening-room-running.json`.
- **mypy set up** (dev tools, `[tool.mypy]`, CI): 2 errors fixed in `enrich.py`, one stale
  ignore removed.
- Not done on purpose: portraits and covers of removed discs stay on disk (deleting them would
  re-download the sample shelf's pictures after "Hide samples" then "Show"; they're never shown
  wrongly now).
- Checked: 121 Python tests (13 new; 12 of them fail on the old code), 6 Node tests, ruff, mypy,
  site scripts parse; Mac app (Apple chip) built and passed its self-test. Nothing pushed.

## 2026-12-05: fixes from a full review (merged into `main`, pushed)

From a whole-project review the user asked for, then asked to carry out.

- **Screensaver corner count fixed** (`site/screensaver.js`): one corner usually counted twice,
  because arriving a frame or two apart, each wall's bounce counted. Now one hit per corner, and
  a window smaller than the disc no longer "bounces" every frame. The bounce is a small pure
  function with 6 Node tests (`tests/js/`), the project's first tests of page code.
- **iTunes trailer fallback removed** (`enrich.py`, `config.py`): it fetched a `.m4v` for every film
  without a YouTube id, but the page never played it, and its security policy blocks Apple's
  videos. The saved field is dropped from `catalog.json` and older caches.
- **One deleted Wikidata item no longer stops every rebuild:** `net.get_json` now gives up at
  once on a final answer (404, 403...) instead of asking again 5 times with 5 retries each;
  `enrich.wikidata_entity` treats a missing item as "no details" with a warning, and follows
  merged items. Outages still stop the build as before ("Nothing was changed").
- **Desktop app: one copy per data folder** (`desktop.py`): a second start (double-clicking on
  Windows) opens the running copy's catalog instead of a second server on another port with a
  second rebuilder. Lock file `.screening-room-running.json` in the data folder.
- Crashes on odd answers fixed: a non-numeric `Content-Length` on the panel API (now 400), a
  non-JSON reply from UPCitemdb (now "will retry next run").
- Picture pass-through capped at 2 MB per picture (was 25 MB), so its 200-picture memory cache
  stays small.
- The User-Agent sent to Wikimedia reads the version from `pyproject.toml` (was fixed at 1.1);
  the desktop app now carries `pyproject.toml`, and its self-test checks that.
- CI lints `packaging` and `demo` too and runs the Node tests. `DEVELOPMENT.md`: a release check
  (try a new app on a data folder made by the previous release), the single-copy rule, iTunes
  claim removed. Stale comments fixed (`config.py`, `index.html`).
- Checked: 108 Python tests, 6 Node tests, ruff clean, all site scripts parse; Mac app (Apple
  chip) built locally and passed its self-test. Windows/Intel builds not run. Nothing pushed.

## 2026-12-05: dependency updates

- Merged Dependabot's httpx 0.28.1 → 0.29.0 (the app's web library) and setup-uv 10.4.0 → 10.4.2
  (GitHub build workflows). Checked first: both match their official releases, and all three desktop
  apps built and passed their self-tests. 102 tests and ruff pass locally. Nothing released.
- `HANDOFF.md`: a plain `git fetch` also deletes the local-only tag `v1.0-local` (it did, and was
  restored); use `git fetch --no-prune`.

## 2026-12-05: notes brought up to date

- `HANDOFF.md`: dropped two next steps that were no longer needed. Recorded why the README looks different in a local editor. No code or public page changed.
- The local planning notes (not in the repository) were tidied, and `AGENTS.md` no longer
  names removed idea numbers.
- `docs/ai-curation-prompt.md`: removed two mentions of a `dvd-prompt` command that was
  never built.

## 2026-11-30: commit credit without a link

- `AGENTS.md` has a new rule, "Commit credit": commits name Claude as
  `Assisted-by: Claude … (Anthropic AI)` with no email address. Why: the user is happy to credit
  Claude, but GitHub turned the email in the old `Co-Authored-By` line into a link to Anthropic's
  account and a Contributors entry, and Anthropic had no part in the project. Older commits keep
  the old line (rewriting published history isn't worth it).
- `HANDOFF.md`: the rename is finished (folder moved, `.venv` rebuilt, `dev` index updated).

## 2026-11-30: one name, Screening Room

- The project had two names (folder `dvd-catalog`, GitHub repo `screening-room`), which was
  confusing. Now everything is `screening-room`: the package (`pyproject.toml`), the code folder
  `src/screening_room/`, and the optional settings `SCREENING_ROOM_PORT`/`_REGION`/`_USER_AGENT`.
  The old `DVD_CATALOG_*` settings still work, so an older `.env` needs no change (4 new tests).
- The Wikimedia User-Agent now says `ScreeningRoom/1.1`.
- The `dvd-*` commands keep their names: they describe what they do.
- The folder itself (`~/dev/projects/active/dvd-catalog` → `screening-room`) is moved by the
  user after this session, together with Claude Code's chats and memory for the project.

## 2026-11-30: branch cleanup

- Deleted the GitHub branch left over from Dependabot's merged PR #2, and turned on GitHub's
  "Automatically delete head branches" so merged branches don't pile up.
- Deleted the local `mockup-changes` branch: it was merged on 2026-11-28 and all its commits are
  in `history-before-github`. Git called it "not merged" only because `main` has a fresh history.
- `git fetch --prune` removed the local-only tag `v1.0-local` (global `fetch.pruneTags`); it was
  restored from its tag object. HANDOFF.md now warns about this.

## 2026-11-29: the GitHub page for collectors

- `README.md` rewritten as the public page: tagline, a 31-second looping tour of the real app
  (`docs/media/screening-room.webp`, recorded by `demo/make_loop.py`), six captioned screenshots,
  adding films, getting it, privacy, credits, "Made by Michael Schertz". All technical content moved
  unchanged to the new `DEVELOPMENT.md`. `LICENSE` names Michael Schertz.
- Social preview image (`demo/social-preview.html`), About text, topics, website link, the clip at
  the top of the 1.1 release text and the release template. Wiki and Projects off; Issues on.
- Dependabot updates merged (checkout 7.0.1, setup-uv 10.4.0), also applied to the release
  workflow; a build-only test run passed on all three platforms.

## 2026-11-29: wrap-up of the release day

- GitHub: ruleset "Protect main" (no force-push or deletion of `main`) at the user's request.
- Demo video: `demo/slideshow.html` + `demo/make_video.py` turn the user's 15 screenshots into a
  2-minute captioned slideshow (countdown, title, twelve features, ending), output in
  `output/demo/`. Ruff's async rules are switched off for `demo/` (a one-step-at-a-time script).
- The six inspiration pictures (`images/`) moved to the Trash at the user's request; two settled
  questions (compact film page, trivia/print tiles) closed in the handoff.

## 2026-11-28: planning notes made private

- `docs/improvement-ideas.md` and `docs/sharing-plan.md` taken out of the repository at the
  user's request; they stay on this Mac, git-ignored. The README's "Future plans" link to them
  is gone. They remain visible in older commits on GitHub.

## 2026-11-28: version 1.1 released (published by the user)

- `add-barcodes` merged into `main`, pushed, tagged `v1.1` with the user's yes. The first release
  run built Windows but both Mac builds failed their self-test: GitHub's macOS runners' Python
  has no tkinter and uv chose it. Fixed by `UV_PYTHON_PREFERENCE=only-managed` in the workflow
  (and a clear early stop in `build.py`); with the user's yes the tag was moved onto the fix while
  the release was still a draft. Second run: all three downloads built and passed.
- The user's own catalog (`~/Documents/Screening Room`) reset at their request: test discs
  removed, samples shown.

## 2026-11-28: "+ My Collection", the add-barcodes screen (branch `add-barcodes`)

- New panel (`site/collection.js`, `site/collection.css`, `#collection`): paste barcodes, each
  checked as you type; "Look up & match" shows "Is this <film> (year)?" with picture, director,
  runtime and genres; Confirm & Add, search by title, copy a prompt for your AI, or skip. Your
  discs list with Remove and Undo; Remove samples / Show them again. The catalog rebuilds in
  the background and the page reloads with the panel still open.
- `server.py` (moved out of `cli.py`): JSON API for the panel. Changes only from this computer:
  loopback client, localhost Host, the server's own Origin, JSON body; everything else 403.
  One background rebuild worker, shared with the desktop app's button. Film pictures pass
  through `/api/thumb`, only from Wikimedia's image hosts.
- `match.py`: shop title -> clean title and year guess (edition.py's patterns, noise words,
  studio prefixes) -> Wikipedia search + Wikidata facts, three requests per search.
- `collection.py`: writes `upcs.txt`/`overrides.json` like a person would, keeping comments.
  Samples moved to `data/samples.txt`; `data/library.json` (git-ignored) says whether they show.
  Older data folders are migrated once.
- The page's security policy allows talking to its own server (`connect-src 'self'`). An empty
  shelf now shows "Your screening room is empty · + Add your discs" instead of "No catalog
  found". The locked film page is unchanged (checked with `git diff v1.0`).
- Desktop window text points to the panel. Version stays 1.1.0 (not released yet). 30 new
  tests (96 in all). Checked in headless Chrome against a live server in a throwaway folder:
  paste, match, search, add, rebuild and reload, remove, hide samples, empty shelf, opened from disk.
- After the user's first try: plainer answers on each match ("Yes, add it to my collection",
  "No, it's a different film", "Ask an AI (copies a question for you)", "Skip this disc for now",
  which can be undone), a line on what to type when searching, and a note that a new film takes
  about a minute to appear.
- Desktop app closes itself when the catalog is closed in the browser (the user's choice of three):
  pages say hello/goodbye (`site/presence.js`, also on the print page), the app quits once none
  has been open for 10 s, never mid-rebuild. Checked with the built app and headless Chrome: a
  reload kept it running, closing the tab quit it after 10.6 s. `uv run screening-room` now finds
  Python's Tcl/Tk files ("Can't find a usable init.tcl" before). 98 tests.
- The window now starts hidden (the user's choice: "not display at all"): Mac keeps the Dock
  icon, which shows the window when clicked; Windows/Linux start minimised, since a hidden
  window there has no way back. The window's log says when catalog pages open and close and
  when the app will close, to explain (and debug) the self-closing.
- Full screen: a button in the top bar and the F key (also in the shortcuts list). The user asked
  for the catalog to open full screen; browsers only allow that after a click or key press, so
  it's one click instead. Hidden where the browser can't do it. Headless Chrome refuses full
  screen outright, so only the button, key and refusal message were checked there.
- The user couldn't find the full-screen icon, so it's now a labelled **Full screen** button
  (**Exit full screen** while on). To fit it, the view tabs take a second row up to 1899px
  (was 1279px) and the search box shrinks first. Measured in headless Chrome from 390 to 2560px:
  the ⋯ menu was off-screen at several widths (1600, 1366, 1280, 1100, 1024) and now always fits.
- The samples strip explains itself (the user found the small "Remove samples" link easy to
  miss): "Your catalog includes 17 sample films", what they are, that nothing is deleted, and a
  real button, **Hide the 17 sample films** / **Show the sample films again**, which then says
  the catalog updates in about a minute.

## 2026-11-28: desktop apps for Mac and Windows, version 1.1.0 (branch `desktop-apps`)

- New launcher window (`desktop.py`, `uv run screening-room`): serves the catalog, opens the
  browser, and has Open catalog / Rebuild catalog / Open my films folder / Quit. tkinter, so no
  new dependency, and it gives the app a real window to quit on a Mac.
- The built app keeps each person's films in `Documents/Screening Room` (`config.PROJECT_ROOT`;
  `SCREENING_ROOM_HOME` overrides it), filled from the sample shelf on first start. App updates
  refresh the page code but never the person's data or built catalog.
- Packaging with PyInstaller (`packaging/`): spec, icon drawn in code, a build script that
  self-tests the app before zipping it. Only git-tracked files are bundled.
- `.github/workflows/release.yml`: version tags build Apple-chip Mac, Intel Mac and Windows zips
  into a draft GitHub Release. Two Mac builds instead of one universal app, because Pillow has
  no universal2 wheel. Unsigned; `packaging/release-notes.md` explains the first-open warnings.
- `cli.py`: the pipeline and the server setup are now functions the app reuses
  (`run_pipeline`, `make_server`); `dvd-build` and `dvd-serve` behave as before.
- Version 1.1.0 (User-Agent too). 7 new tests (66 in all).
- After the user's first try: the window's log no longer lists every file the browser loads
  (it buried the rebuild progress); `dvd-serve` in Terminal still shows them.

## 2026-11-28: public on GitHub

- Published at https://github.com/ubeast/screening-room under the MIT license (`LICENSE`).
  The public history starts from one clean 1.0 commit: the earlier history held the owner's
  own shelf and personal email address, so it stays on a local-only branch.
- README: a "Getting started" section for Mac, Windows and Linux, and a License section.

## 2026-11-28: version 1.0 (tag `v1.0`)

- The first finished version, tagged at the user's request. `pyproject.toml` and the User-Agent
  sent to Wikimedia now say 1.0. The add-barcodes screen is planned for the next version.

## 2026-11-28: `mockup-changes` merged into `main`

- The user tried the branch in a browser and said everything looks good, so the shorter top,
  the ticket details, the filter fixes and the new birthdays line are now the main version.

## 2026-11-28: birthdays & anniversaries above the filters (branch `mockup-changes`)

- The strip moved from the bottom of the page to one closed line above the genre buttons,
  which opens to show the cards. At the bottom, long views (List, Cast, a big Wall) pushed it
  out of sight. It sits inside the collection section so switching views keeps it on screen.

## 2026-11-28: genre buttons reset every filter (branch `mockup-changes`)

- Clicking All or a genre now also clears an actor/director, year or "without the disc"
  filter, not just the search. The user picked an actor, then clicked a genre, and nothing
  changed.

## 2026-11-28: plan for the add-barcodes screen

- Wrote the plan for the add-barcodes screen (C1) in `HANDOFF.md` with the user's answers:
  samples are hidden (not deleted), saving needs `dvd-serve`, the 13-digit ticket barcode is
  left alone, and only the computer running the server may add discs. The app will be offered
  to anyone, so it must not be Mac-only. Nothing built yet.
- The user approved the plan and parked it for the next version: the first version is to be
  finished and made available first.
- The user wants the first version finished locally, then put on GitHub once it's done.

## 2026-11-28: naming for mockup images

- Added naming rules to `AGENTS.md` and a built / not built table to `HANDOFF.md`, because
  calling pictures and the app by similar names confused the user.

## 2026-11-28: film page design locked

- The user locked the film detail page as it stands in commit `6dec5be`; the rule is in
  `AGENTS.md`. The compact film detail (L5, L11) is on hold because it would change the page.

## 2026-11-28: genre buttons clear the search (branch `mockup-changes`)

- Clicking All or a genre now empties the search. Before, the search stayed applied, so the
  user could not get back to the collection that way.

## 2026-11-28: copy details back on the ticket (branch `mockup-changes`)

- The ticket shows picture shape and edition name again, plus a non-DVD format, on their own
  line when known: the user wants to see them. The year is not repeated (it is in the date).

## 2026-11-28: new ticket stub (branch `mockup-changes`)

- Restyled the film page's ticket as in mockup 2 (upright paper ticket: Admit one, title,
  release date, wider barcode), because the user liked it better.
- The ticket no longer lists picture format or edition (both are in "your copy" when filled
  in); it still names a format other than DVD.

## 2026-11-28: shorter hero (branch `mockup-changes`)

- Shortened the top of the page (smaller title, case and stats; header on one row from
  1280 px) so covers show on a laptop's first screen, as in mockup 1.
- Moved "Birthdays & anniversaries" below the collection; the mockup leaves it out.
- README: removed a claim that the strip folds into one line (no such code exists).

## 2026-11-28: improvement ideas recorded

- Added `docs/improvement-ideas.md` so the ideas from the OpenBot and Gemini reviews and
  the `images/` mockups can be reviewed later. No code changed.
- Recorded the owner's review of the six mockups in that file.
- Corrected the Git line in `HANDOFF.md`: it listed merged branches that no longer exist.

## 2026-11-28: changelog started

Added because every project now keeps its own changelog (workspace standard §1). The entries
below were rebuilt from the git commit messages, so they say what changed but rarely why. Work before its first commit isn't in git.

## 2026-11-28 (from git)

- Update HANDOFF.md with commit state
- Bring into ~/dev workspace: add AGENTS.md, CLAUDE.md, HANDOFF.md; ignore .claude/

## 2026-11-27 (from git)

- Harden security and robustness from two review passes
- Replace the shelf with a public-domain sample shelf and polish the UI
- Add List view, shortcut badges, More menu and collection navigation polish
- Fix review findings: reliable fetching, safe links, single-writer data files, tests

## 2026-11-25 (from git)

- Add Links view, trivia, almanac, print/QR, streaming and theater polish
- Baseline: Screening Room catalog before the improvement batch
