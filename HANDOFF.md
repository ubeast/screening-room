# Handoff: dvd-catalog

_Last updated: 2026-11-28. Rewritten at the end of each work session; history goes in git and `CHANGELOG.md`, not here._

## What this is

"Screening Room": turns a list of DVD barcodes into an offline HTML catalog with covers, trailers, trivia, a links graph and printable shelf QR stickers. The README has every feature; `AGENTS.md` has how to run and test it, the locked film page and the naming rules.

## Where things stand (checked 2026-11-28)

- **Version 1.0 is finished and public:** https://github.com/ubeast/screening-room (MIT license, tag `v1.0`). GitHub's CI (lint, tests, site scripts) passed on the first push. Dependabot is on and will open update pull requests.
- **Checks:** `uv run pytest -q`: 98 passed on `add-barcodes` (66 on local `main`). `uv run ruff check`: clean. Run both outside the Claude Code sandbox, which blocks `uv`'s cache, the local port the server tests need, and writes to `.git/config`. mypy is not set up.
- **Git:**
  - `main` tracks `origin/main`. It starts from one clean commit, "Screening Room 1.0", because the old history held the user's own shelf and Gmail address. Local `main` is **6 commits ahead** (handoff notes and the desktop apps): push them with the user's yes.
  - **Local-only, never push:** branches `history-before-github` and `mockup-changes`, and tag `v1.0-local`. They hold the old history.
  - This repo's git identity is `ubeast` with GitHub's noreply address (`git config user.email`), so new commits don't expose the Gmail address. Check it before any commit.
- **`images/`** (the six mockup images) is temporary and stays out of git. The user decided it will be deleted once the design is finalized. Ask before deleting it, and fix the links to it in `docs/improvement-ideas.md` then.
- **QR stickers from a phone:** the user doesn't use them, so `dvd-serve --lan` stays off. The feature stays in the app for other people. Without it, the server is needed only for trailers that play inside the page; everything else works from `site/index.html` opened from disk.
- **Shelf:** the 17-film public-domain sample shelf, not the user's own discs.
- **Film page: locked** by the user on 2026-11-28, as in tag `v1.0` (built in commit `6dec5be` of the local-only `history-before-github`; checked 2026-11-28 that nothing on the film page changed since). The rule is in `AGENTS.md`.
- **Confirmed by the user in a browser (2026-11-28):** everything below. Claude has not seen it in a browser itself (the Chrome extension wasn't connected).
- **Ideas and the user's choices:** [`docs/improvement-ideas.md`](docs/improvement-ideas.md). A choice is not a build; this table says what exists.

| Mockup image (pictures only, in `images/`) | Built? (on `main`) |
|---|---|
| 1. Hero | **Partly:** the shorter top of the main page; birthdays & anniversaries are one closed line above the filters in every view (at the bottom, long views hid them) |
| 2. Film detail (compact) | **Partly:** only the ticket style. The compact layout is not built |
| 3. Links | **Not built**, no change wanted. The app already had a Links view |
| 4. Theater, trivia, stickers | **Not built** as pictured. The features already existed |
| 5. Print booklet | **Not built**, no change wanted. The app already had printing |
| 6. Add barcodes | **Built** on branch `add-barcodes` (not merged); without shelf location and camera, as decided |

- **Also built:** the ticket shows picture shape, edition and any non-DVD format when known; clicking All or a genre clears the search and any year, actor/director or "without the disc" filter.

## Next steps

1. **The user tries "+ My Collection"** (branch `add-barcodes`, **Built**, not merged). Easiest in the
   desktop app: rebuild it (`uv run --group app python packaging/build.py`), quit the open one, open
   `output/dist/Screening Room.app`, click **+ My Collection** and paste a few of their own barcodes.
   Or `uv run dvd-serve` (uses the repository's own `data/`). The user's `Documents/Screening Room`
   will be migrated once (sample lines leave its `upcs.txt`; see README "Data files").
2. **Then release 1.1** (each step needs the user's yes): merge `add-barcodes` into `main`, push,
   `git tag v1.1 && git push origin v1.1`. GitHub builds Apple-chip Mac, Intel Mac and Windows zips
   into a **draft** release; check it, then publish. If the `macos-15-intel` runner name is refused,
   look up GitHub's current Intel runner label. Windows and Intel Mac builds have **not run yet**.
3. **Smaller, any time:** a "Release 1.0" page on GitHub (offered, not asked for yet); the user may
   want their real name instead of `ubeast` in `LICENSE`.
4. User to review the remaining ideas (blank Decision cells in `docs/improvement-ideas.md`).

## Desktop apps (Built, on `main` locally, 2026-11-28)

- Launcher window (`desktop.py`), data folder `Documents/Screening Room`, PyInstaller packaging
  (`packaging/`), release workflow (`.github/workflows/release.yml`), version 1.1.0. README
  "Desktop app" has the details. The user tried the Apple-chip build: window, Open catalog and a
  full Rebuild all worked.
- Changed from the agreed plan: two Mac downloads (Apple chip, Intel), because Pillow has no
  universal2 wheel; Windows is a zipped folder with `Screening Room.exe` (a single-file .exe starts
  slower and antivirus flags it more often).
- Unsigned: Apple signing costs $99/year. Ask before paying.

## Add-barcodes screen (C1): Built on branch `add-barcodes` (2026-11-28)

Built as in the approved plan (user decisions of 2026-11-28 kept: samples hidden not deleted, saving
needs the server, only this computer may change things, nothing OS-specific, 13-digit ticket barcode
left alone). What's where: README "Adding a DVD" and "Data files", `server.py`'s docstring (API and
the four-part write check), CHANGELOG.

- **Checked:** 98 tests; ruff clean. In headless Chrome against a live server on a throwaway copy:
  paste and checks, lookup of a real barcode, "Is this *Mona Lisa* (1986)?", search, add,
  background rebuild and reload with the panel open, remove/undo, hide/show samples, empty shelf,
  opened-from-disk note. Not yet tried by the user, not tried on a phone with `--lan` (the tests
  cover the refusal), not tried on Windows.
- **Different from the plan:** the rebuild doesn't skip streaming for old films (TMDB ids are
  cached, so it's quick anyway). Discs whose barcode UPCitemdb doesn't know are re-asked on every
  rebuild (existing behaviour, about 11 s each). "Ask an AI (copies a question for you)" copies a short
  "which film is this?" prompt and opens the search box, rather than the full curation prompt.
- **The user tried it (2026-11-28)** in the desktop app: added *Mona Lisa* and *Casablanca* ("it works
  perfectly"). Their feedback led to plainer button names and the app closing itself with the
  browser tab (they chose that over a Dock icon or keeping the window). Auto-close confirmed by the user in
  Safari (closing the tab with its ×); checked by Claude in headless Chrome.
- **Locked film page:** unchanged (`git diff v1.0` touches only three hooks in `app.js` outside it).

## Open questions

| Item | Observed | Don't know | How to find out | Options | Who decides |
|---|---|---|---|---|---|
| Ticket barcode for 13-digit codes | `upcSVG` in `site/app.js` cuts to 12 digits while printing the full code (not reproduced with a 13-digit disc). A fix touches the locked film page. The user chose 2026-11-28 to leave it until needed | Whether any of your discs has a 13-digit barcode | Check your barcodes when adding them | 1. Fix once a 13-digit disc turns up, after you confirm the page change. 2. Leave | User |
| Compact film detail (L5, L11) | You liked mockup image 2, then locked the built film page. On hold | Whether the compact layout is dropped for good | Ask the user | 1. Drop it (suggested: you like the page as it is). 2. Keep it on hold | User |
| Trivia and print picture cards | You like the look in mockup image 4, unsure how to fit it in | Where they go | Ask the user | 1. Two cards below the collection (suggested: covers stay high). 2. Larger visual ⋯ menu. 3. Restyle only the Trivia start screen and print page top | User |
| `docs/sharing-plan.md` and `docs/improvement-ideas.md` | Unbuilt ideas kept inside the project (and now public on GitHub) | Whether they belong in `docs/IDEAS.md` / the backlog too | Ask the user | 1. Leave in the project (they are project-specific). 2. Add a line to `IDEAS.md`/backlog pointing at them | User |
