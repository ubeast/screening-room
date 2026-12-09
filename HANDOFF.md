# Handoff: screening-room

_Last updated: 2026-12-08 (test drive improvements live; 1.2 draft rebuilt, still unpublished). Rewritten at the end of each work session; history goes in git and `CHANGELOG.md`, not here._

## What this is

"Screening Room": turns a list of DVD barcodes into an offline HTML catalog with covers, trailers, trivia, a links graph and printable shelf QR stickers. The README is the public page for collectors; `DEVELOPMENT.md` has every feature and all technical detail; `AGENTS.md` has how to run and test it, the locked film page and the naming rules.

## Where things stand (checked 2026-12-08)

- **Version 1.2: tagged `v1.2` (moved to commit `fba6217` with the user's yes), draft release rebuilt, NOT published** (2026-12-08). Checked after the rebuild: CI, Test drive and Release apps passed; the draft has three new downloads and the updated text. The draft has the three downloads, each built and self-tested on GitHub. Also checked: the new app on a data folder made by 1.1 (self-test, main page and film page in headless Chrome). Until the user presses "Publish release", people still get 1.1. Where this says "not released" below, it means until then.
- **Version line: Built, on `main`** (pushed 2026-12-08, not released): under the name at the top left of the catalog, and in the app window. Seen and approved by the user in the Mac app. Not shown when the page is opened from disk; shown in the test drive too.
- **Test drive: Built, live** since 2026-12-08 at https://ubeast.github.io/screening-room/ (Pages on, Source: GitHub Actions). Checked after the push: CI and the Pages run passed; the link loads with its "Test drive" bar (headless Chrome). `DEVELOPMENT.md` "Test drive".
- **Update bar: Built, on `main`** (pushed 2026-12-08, **not released**). Version 1.2.0. The downloaded app checks GitHub's latest published release once a day and shows a bar with Download / Not now. `DEVELOPMENT.md` "Desktop app" has the details. Not seen by the user yet. The README's line about the daily check is public, but 1.1 downloads don't do it, so release 1.2 soon.
- **Second review's fixes (2026-12-05, merged into `main` and pushed with the user's yes):** fixes from a second full review: streaming step survives a gone TMDB id or an outage and only rechecks old results inside a build; a re-matched disc gets a new cover and TMDB id; the barcode database's daily limit fails fast and the panel asks for the title; plainer opened-from-file messages; `READ ME.txt`; mypy in CI. Details in `CHANGELOG.md`. Checked on `main` after the merge: 121 Python + 6 Node tests, ruff, mypy; Apple-chip app build + self-test (on the branch). The two review branches were deleted with the user's yes (both merged).

- **Review fixes (2026-12-05, merged into `main` and pushed with the user's yes):** fixes from a full review the user asked for: screensaver corner double count, unused iTunes fallback removed, a deleted Wikidata item no longer stops rebuilds, desktop app runs one copy per data folder, small crash fixes, CI lints more and runs new Node tests. Details in `CHANGELOG.md`. Checked on `main` after the merge: 108 Python + 6 Node tests, ruff; Apple-chip app build + self-test (on the branch). This is real code, so the 15 note commits ride along with its push: before pushing, reword the private lines (see Git below) and show the user. Before a release, run "Release apps" (build only) to check Windows and Intel.

- **Public:** https://github.com/ubeast/screening-room (MIT license). Tags `v1.0` and `v1.1`. **Version 1.1** (desktop apps, "+ My Collection", full screen) is pushed and tagged; its GitHub Release was **published by the user on 2026-11-28** and is the latest release: https://github.com/ubeast/screening-room/releases/tag/v1.1, with three downloads that built and passed their self-tests on GitHub (Apple-chip Mac, Intel Mac, Windows). CI passed. Dependabot's two updates (actions/checkout 7.0.1, setup-uv 10.4.0) were merged on 2026-11-29 and applied to the release workflow too; a test run of "Release apps" (build only, nothing published) passed on all three platforms.
- **Name (2026-11-30):** one name everywhere: folder `screening-room` (moved by the user; checked 2026-11-30: old folder gone, `.venv` rebuilt, `dev` index updated), package `screening-room` / `src/screening_room/`, settings `SCREENING_ROOM_*` (old `DVD_CATALOG_*` still read as a fallback). The commands keep their `dvd-*` names (`dvd-build`, `dvd-serve`, …) because they say what they do.
- **Dependencies (2026-12-05):** Dependabot's PRs #3 (setup-uv 10.4.2) and #4 (httpx 0.29.0) are merged with the user's yes. Before merging, a build-only "Release apps" run passed on all three platforms for each branch; CI passed on `main` afterwards. The published 1.1 downloads still contain httpx 0.28.1; 0.29.0 ships with the next release.
- **Checks (2026-12-05, after the review fixes, on `main`):** `uv run pytest -q`: 121 passed; `uv run mypy`: clean; `node --test "tests/js/*.test.mjs"`: 6 passed. CI passed on GitHub (5742cec, first run of the Node tests and mypy). "Release apps" build-only run on 2026-12-05 after both reviews: all three apps built and passed their self-tests (Apple-chip Mac, Intel Mac, Windows); nothing published. `uv run ruff check src tests packaging demo`: clean. Site scripts parse. Run both outside the Claude Code sandbox, which blocks `uv`'s cache, the local port the server tests need, and writes to `.git/config`.
- **Git:**
  - `main` tracks `origin/main`; the rename and its notes were pushed on 2026-11-30 with the user's yes (CI passed). It starts from one clean commit, "Screening Room 1.0", because the old history held the user's own shelf and Gmail address. Tag `v1.1` = commit `46c88ea` (the released code); `main` has notes, the demo-video source and the two planning notes made private on top. **GitHub protects `main`** with the ruleset "Protect main" (no force-push, no deletion), added 2026-11-28 at the user's request; ordinary pushes still work. Push only with the user's yes. The `v1.1` tag was moved once, with the user's yes, from the first attempt (`a9a92ca`), whose Mac builds failed (GitHub's macOS Python had no tkinter); the release was still a hidden draft.
  - **Local-only, never push:** branch `history-before-github` and tag `v1.0-local`. They hold the old history (its last commit has the same files as `main`'s first). `mockup-changes` (already merged, and contained in that branch) was deleted 2026-11-30 with the user's yes. **Careful:** the user's global git config has `fetch.pruneTags=true`, so `git fetch --prune` deletes `v1.0-local` (it isn't on GitHub). **A plain `git fetch` deletes it too** (global `fetch.prune=true` as well; happened 2026-12-05): use `git fetch --no-prune`. If it happens, restore it with `git update-ref refs/tags/v1.0-local 1b971a980974281dd9730cdc44d8879f386bd709`.
  - **GitHub branches:** only `main`. "Automatically delete head branches" is on (set 2026-11-30), so merged Dependabot branches go away by themselves.
  - This repo's git identity is `ubeast` with GitHub's noreply address (`git config user.email`), so new commits don't expose the Gmail address. Check it before any commit.
  - **Commit credit (user's rule, 2026-11-30):** end commits with `Assisted-by: Claude … (Anthropic AI)`, no email, so GitHub doesn't link to Anthropic's account (`AGENTS.md`, "Commit credit"). The 37 older published commits keep the old Co-Authored-By line; don't rewrite history.
  - **Pushed 2026-12-05** with the user's yes: both reviews' fixes and the notes since 2026-11-30. Notes on their own don't need a push; they go with the next code push. Before any push, check that nothing pushed records the user's discussions or ideas (those stay in the local planning notes).
- **The six inspiration pictures** (the old `images/` folder) were moved to the Trash at the user's request on 2026-11-28, the design being finished. They were never in git. Links to them in the local `docs/improvement-ideas.md` no longer work.
- **QR stickers from a phone:** the user doesn't use them, so `dvd-serve --lan` stays off. The feature stays in the app for other people. Without it, the server is needed only for trailers that play inside the page; everything else works from `site/index.html` opened from disk.
- **Shelf:** the repository keeps the 17-film public-domain sample shelf. The user's own catalog is in `~/Documents/Screening Room` (outside `~/dev`), reset on 2026-11-28 to the samples only.
- **Film page: locked** by the user on 2026-11-28, as in tag `v1.0` (built in commit `6dec5be` of the local-only `history-before-github`; checked 2026-11-28 that nothing on the film page changed since). The rule is in `AGENTS.md`.
- **Seen working:** by the user in Safari and the desktop app (2026-11-28), and by Claude in headless Chrome (the Chrome extension wasn't connected).
- **Ideas and the user's choices:** `docs/improvement-ideas.md` (with `docs/sharing-plan.md`): **local only**, git-ignored since 2026-11-28 at the user's request, so they're on this Mac but not on GitHub (they remain in older public commits). A choice is not a build; this table says what exists. Trimmed on 2026-12-05 with the user's yes to 15 unbuilt ideas, then two added from the sharing plan (copy of the earlier file: `output/improvement-ideas-before-trim-2026-12-05.md`). On 2026-11-30 the user added their own list of possible features (section "Owner's feature list" at the end): kept for if and when they decide to add features; nothing decided.
- **GitHub page (2026-11-29):** `README.md` is the public page for collectors: tagline, a 31-second looping clip of the real app (`docs/media/screening-room.webp`, from `demo/make_loop.py`), six captioned screenshots, adding films, getting it, privacy, credits, "Made by Michael Schertz". All technical content is in `DEVELOPMENT.md`. `LICENSE` names Michael Schertz. Approved by the user before pushing. Also set on 2026-11-29 (repository settings, not files): About text matching the tagline, ten topics, website link = the test drive and the About text ending "Try it in your browser ↓" (changed 2026-12-08; before, the latest-release page), a custom **social preview** image (made from `demo/social-preview.html`, uploaded by the user; see `DEVELOPMENT.md`), the 1.1 release text opening with the clip (as does `packaging/release-notes.md`), Wiki and Projects off, **Issues on** (the user chose this; GitHub emails them per issue).
- **README on this Mac (checked 2026-12-05):** identical to GitHub's. It looks different in the user's editor, which shows its HTML as code and its pictures as descriptions. Local preview (a snapshot, git-ignored): `output/preview/readme-preview.html`. The older `output/preview/README.html` is out of date with broken picture links; moving it to the Trash was offered, not decided.
- **Private notes folder:** the user asked on 2026-12-05 about grouping ignored files. Offered: move the two planning notes into an ignored `private/` folder (optional). Not decided; nothing moved.
- **Screenshots and demo video (private, git-ignored):** 15 screenshots of the sample shelf in `output/screenshots/` (taken by the user), and a 2-minute captioned slideshow video made from them in `output/demo/` (`screening-room-demo.mp4` 147 MB, `-share.mp4` 18 MB). Remake with `uv run --group demo python demo/make_video.py` (source in `demo/`, needs Chrome and Homebrew ffmpeg). No sound. The user said on 2026-12-05 that it and the GitHub clip are fine as they are: no changes wanted.

| Inspiration picture (not the app; files deleted 2026-11-28) | What came of it in the app |
|---|---|
| 1. Hero | **Partly:** the shorter top of the main page; birthdays & anniversaries sit above the filters in every view (at the bottom, long views hid them), open by default |
| 2. Film detail (compact) | **Done:** the built film page came from it; the user locked it as it is (2026-11-28). Nothing more to do |
| 3. Links | **Not built**, no change wanted. The app already had a Links view |
| 4. Theater, trivia, stickers | **Done:** the features already exist (Trivia button, Print); no picture tiles wanted. Nothing more to do |
| 5. Print booklet | **Not built**, no change wanted. The app already had printing |
| 6. Add barcodes | **Built** ("+ My Collection", in 1.1); without shelf location and camera, as decided |

- **Also built:** the ticket shows picture shape, edition and any non-DVD format when known; clicking All or a genre clears the search and any year, actor/director or "without the disc" filter.

## Next steps

1. **Windows and Intel Mac downloads** have been checked only by their self-test on GitHub, never
   opened by a person; the user plans to have someone try Windows later. If an issue comes in, start there.
2. **Issues are on:** new GitHub issues may arrive; read them with the user before acting.
3. **Do not publish the 1.2 draft yet** (user, 2026-12-08: not until everything else is done).
   - **Built, on `main`, not released:** "Search by title instead" after a failed lookup, the
     narrow-window top bar, "your catalog" wording (`CHANGELOG.md`). Pushed 2026-12-08 with the
     user's yes ("don't publish yet"). Checked: 151 Python + 6 Node tests, ruff, mypy; headless
     Chrome. The app window's new wording has not been seen on screen.
   - The user tried a local Mac build of `main` on 2026-12-08: "it works". The update bar was not
     part of it (a 1.2 build has nothing newer to announce).
   - **Built, on `main`, pushed:** birthdays & anniversaries open by
     default (user's request). Checked: 151 Python + 6 Node tests, app self-test, headless Chrome.
     The user saw it in the local Mac build ("perfect"). At 1440×900 the covers now start below the first screen.
   - The draft now holds everything built so far. Publish only when the user says, at
     https://github.com/ubeast/screening-room/releases.
   - **Built, pushed and live on the test drive:** My Collection in the test drive
     can be practised with example barcodes (`site/testdrive.js`), the demo shows its version, and its bar has "← Back to GitHub". Checked: 151 Python + 10 Node
     tests, headless Chrome. Live page checked after the push (version, back link); the user
     hasn't seen it yet. The 1.2 draft needs no rebuild for it.
   - **Built, on branch `demo-bar`, not merged or pushed:** the test drive's bar starts with a DEMO
     badge on solid amber (user: it wasn't evident), and My Collection's
     demo box has a large sample-barcodes button and numbered steps. Checked in headless Chrome, wide and narrow.
   - **Asked, not answered (2026-12-08):** move the README's demo link above the clip and add it to
     the 1.2 release text.
   - **User's decision (2026-12-08):** once 1.2 is published, it should be the only release: remove
     the 1.1 release and tags `v1.0` and `v1.1` (confirm at the time; publish first). Before removing
     `v1.0`, point the locked-film-page rule in `AGENTS.md` at commit `575207f` instead.
   - Local branches `test-drive`, `update-note`, `finish-1.2`, `almanac-open` and `testdrive-adding` are merged; deleting them needs the user's yes.
4. **Still open after both reviews:**
   - Most page code still has no tests (only the screensaver's bounce).
   - The two-copies guard can still be beaten by two starts in the same instant (no OS-level lock); fine for double-clicks.
   - `output/preview/README.html` is out of date (moving it to the Trash was offered, never decided).

## Desktop apps (Built, in 1.1)

- Launcher window (`desktop.py`), data folder `Documents/Screening Room`, PyInstaller packaging
  (`packaging/`), release workflow (`.github/workflows/release.yml`), version 1.1.0. `DEVELOPMENT.md`
  "Desktop app" has the details. The user tried the Apple-chip build: window, Open catalog and a
  full Rebuild all worked.
- Changed from the agreed plan: two Mac downloads (Apple chip, Intel), because Pillow has no
  universal2 wheel; Windows is a zipped folder with `Screening Room.exe` (a single-file .exe starts
  slower and antivirus flags it more often).
- Unsigned: Apple signing costs $99/year. Ask before paying.

## Add-barcodes screen (C1): Built, in 1.1

Built as in the approved plan (user decisions of 2026-11-28 kept: samples hidden not deleted, saving
needs the server, only this computer may change things, nothing OS-specific, 13-digit ticket barcode
left alone). What's where: `DEVELOPMENT.md` "Adding a DVD" and "Data files", `server.py`'s docstring (API and
the four-part write check), CHANGELOG.

- **Checked:** 98 tests; ruff clean. In headless Chrome against a live server on a throwaway copy:
  paste and checks, lookup of a real barcode, "Is this *Mona Lisa* (1986)?", search, add,
  background rebuild and reload with the panel open, remove/undo, hide/show samples, empty shelf,
  opened-from-disk note. Not tried on a phone with `--lan` (the tests cover the refusal), not tried
  on Windows.
- **Different from the plan:** the rebuild doesn't skip streaming for old films (TMDB ids are
  cached, so it's quick anyway). Discs whose barcode UPCitemdb doesn't know are re-asked on every
  rebuild (existing behaviour, about 11 s each). "Ask an AI (copies a question for you)" copies a short
  "which film is this?" prompt and opens the search box, rather than the full curation prompt.
- **The user tried it (2026-11-28)** in the desktop app: added *Mona Lisa* and *Casablanca* ("it works
  perfectly"). Their feedback led to plainer button names and the app closing itself with the
  browser tab (they chose that over a Dock icon or keeping the window). Auto-close confirmed by the user in
  Safari (closing the tab with its ×); checked by Claude in headless Chrome.
- **Locked film page:** unchanged (`git diff v1.0` touches only three hooks in `app.js` outside it).

## Parked by the user (don't raise)

- One item, kept in the local planning notes (`docs/sharing-plan.md`, "To do"). Pick it up only when the user does.

## Open questions

| Item | Observed | Don't know | How to find out | Options | Who decides |
|---|---|---|---|---|---|
| QR stickers from the desktop app | 2026-12-05: `site/print.js` puts the page's own address in each code. In the desktop app that is `http://127.0.0.1:…`, which a phone can't open, so printed stickers only work from `dvd-serve --lan` (code users). Printing them works everywhere | Whether people using the app expect to scan them. The user (2026-12-05) sees no need to scan anything: people pick a film in the app and put the disc in the player | Print stickers from the app; scan with a phone | 1. Desktop app gets a "phone on this Wi-Fi" option (like `--lan`; needs care: anyone on the network can browse). 2. Print page says plainly that scanning needs that. 3. Leave | User |
| Ticket barcode for 13-digit codes | `upcSVG` in `site/app.js` cuts to 12 digits while printing the full code (not reproduced with a 13-digit disc). A fix touches the locked film page. The user chose 2026-11-28 to leave it until needed | Whether anyone using the app has a disc with a 13-digit barcode | Watch GitHub issues | 1. Fix once a 13-digit disc turns up, after you confirm the page change. 2. Leave | User |
| `docs/sharing-plan.md` and `docs/improvement-ideas.md` | Unbuilt ideas, now local-only (git-ignored) at the user's request | Whether they belong in `docs/IDEAS.md` / the backlog too | Ask the user | 1. Leave in the project (they are project-specific). 2. Add a line to `IDEAS.md`/backlog pointing at them | User |
