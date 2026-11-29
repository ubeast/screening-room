# Handoff: dvd-catalog

_Last updated: 2026-11-28. Rewritten at the end of each work session; history goes in git and `CHANGELOG.md`, not here._

## What this is

"Screening Room": turns a list of DVD barcodes into an offline HTML catalog with covers, trailers, trivia, a links graph and printable shelf QR stickers. The README has every feature; `AGENTS.md` has how to run and test it, the locked film page and the naming rules.

## Where things stand (checked 2026-11-28, evening)

- **Public:** https://github.com/ubeast/screening-room (MIT license). Tags `v1.0` and `v1.1`. **Version 1.1** (desktop apps, "+ My Collection", full screen) is pushed and tagged; its GitHub Release was **published by the user on 2026-11-28** and is the latest release: https://github.com/ubeast/screening-room/releases/tag/v1.1, with three downloads that built and passed their self-tests on GitHub (Apple-chip Mac, Intel Mac, Windows). CI passed. Dependabot is on and will open update pull requests.
- **Checks:** `uv run pytest -q`: 98 passed. `uv run ruff check`: clean. Run both outside the Claude Code sandbox, which blocks `uv`'s cache, the local port the server tests need, and writes to `.git/config`. mypy is not set up.
- **Git:**
  - `main` tracks `origin/main`. It starts from one clean commit, "Screening Room 1.0", because the old history held the user's own shelf and Gmail address. `main` = `origin/main` = tag `v1.1` (commit `46c88ea`), apart from handoff commits made after it. The `v1.1` tag was moved once, with the user's yes, from the first attempt (`a9a92ca`), whose Mac builds failed (GitHub's macOS Python had no tkinter); the release was still a hidden draft.
  - **Local-only, never push:** branches `history-before-github` and `mockup-changes`, and tag `v1.0-local`. They hold the old history.
  - This repo's git identity is `ubeast` with GitHub's noreply address (`git config user.email`), so new commits don't expose the Gmail address. Check it before any commit.
- **`images/`** (the six mockup images) is temporary and stays out of git. The user decided it will be deleted once the design is finalized. Ask before deleting it, and fix the links to it in `docs/improvement-ideas.md` then.
- **QR stickers from a phone:** the user doesn't use them, so `dvd-serve --lan` stays off. The feature stays in the app for other people. Without it, the server is needed only for trailers that play inside the page; everything else works from `site/index.html` opened from disk.
- **Shelf:** the repository keeps the 17-film public-domain sample shelf. The user's own catalog is in `~/Documents/Screening Room` (outside `~/dev`), reset on 2026-11-28 to the samples only, ready for their discs.
- **Film page: locked** by the user on 2026-11-28, as in tag `v1.0` (built in commit `6dec5be` of the local-only `history-before-github`; checked 2026-11-28 that nothing on the film page changed since). The rule is in `AGENTS.md`.
- **Confirmed by the user in a browser (2026-11-28):** everything below. Claude has not seen it in a browser itself (the Chrome extension wasn't connected).
- **Ideas and the user's choices:** `docs/improvement-ideas.md` (with `docs/sharing-plan.md`): **local only**, git-ignored since 2026-11-28 at the user's request, so they're on this Mac but not on GitHub (they remain in older public commits). A choice is not a build; this table says what exists.

| Mockup image (pictures only, in `images/`) | Built? (on `main`) |
|---|---|
| 1. Hero | **Partly:** the shorter top of the main page; birthdays & anniversaries are one closed line above the filters in every view (at the bottom, long views hid them) |
| 2. Film detail (compact) | **Partly:** only the ticket style. The compact layout is not built |
| 3. Links | **Not built**, no change wanted. The app already had a Links view |
| 4. Theater, trivia, stickers | **Not built** as pictured. The features already existed |
| 5. Print booklet | **Not built**, no change wanted. The app already had printing |
| 6. Add barcodes | **Built** ("+ My Collection", in 1.1); without shelf location and camera, as decided |

- **Also built:** the ticket shows picture shape, edition and any non-DVD format when known; clicking All or a genre clears the search and any year, actor/director or "without the disc" filter.

## Next steps

1. **Windows and Intel Mac downloads** have been checked only by their self-test on GitHub, never
   opened by a person. If anyone reports a problem, start there.
2. **The user adds their own discs** with "+ My Collection" and hides the samples.
3. **Smaller, any time:** the user may want their real name instead of `ubeast` in `LICENSE`.
   Dependabot has open update pull requests (setup-uv, checkout): merge with the user's yes after CI.
4. User to review the remaining ideas (blank Decision cells in `docs/improvement-ideas.md`).

## Desktop apps (Built, in 1.1)

- Launcher window (`desktop.py`), data folder `Documents/Screening Room`, PyInstaller packaging
  (`packaging/`), release workflow (`.github/workflows/release.yml`), version 1.1.0. README
  "Desktop app" has the details. The user tried the Apple-chip build: window, Open catalog and a
  full Rebuild all worked.
- Changed from the agreed plan: two Mac downloads (Apple chip, Intel), because Pillow has no
  universal2 wheel; Windows is a zipped folder with `Screening Room.exe` (a single-file .exe starts
  slower and antivirus flags it more often).
- Unsigned: Apple signing costs $99/year. Ask before paying.

## Add-barcodes screen (C1): Built, in 1.1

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
| `docs/sharing-plan.md` and `docs/improvement-ideas.md` | Unbuilt ideas, now local-only (git-ignored) at the user's request | Whether they belong in `docs/IDEAS.md` / the backlog too | Ask the user | 1. Leave in the project (they are project-specific). 2. Add a line to `IDEAS.md`/backlog pointing at them | User |
