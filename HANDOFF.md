# Handoff: screening-room

_Last updated: 2026-11-30. Rewritten at the end of each work session; history goes in git and `CHANGELOG.md`, not here._

## What this is

"Screening Room": turns a list of DVD barcodes into an offline HTML catalog with covers, trailers, trivia, a links graph and printable shelf QR stickers. The README is the public page for collectors; `DEVELOPMENT.md` has every feature and all technical detail; `AGENTS.md` has how to run and test it, the locked film page and the naming rules.

## Where things stand (checked 2026-11-30)

- **Public:** https://github.com/ubeast/screening-room (MIT license). Tags `v1.0` and `v1.1`. **Version 1.1** (desktop apps, "+ My Collection", full screen) is pushed and tagged; its GitHub Release was **published by the user on 2026-11-28** and is the latest release: https://github.com/ubeast/screening-room/releases/tag/v1.1, with three downloads that built and passed their self-tests on GitHub (Apple-chip Mac, Intel Mac, Windows). CI passed. Dependabot's two updates (actions/checkout 7.0.1, setup-uv 10.4.0) were merged on 2026-11-29 and applied to the release workflow too; a test run of "Release apps" (build only, nothing published) passed on all three platforms.
- **Name (2026-11-30):** one name everywhere: folder `screening-room` (the user moves the folder from `dvd-catalog` by hand after the rename session; if `~/dev/projects/active/dvd-catalog` still exists, that hasn't happened yet), package `screening-room` / `src/screening_room/`, settings `SCREENING_ROOM_*` (old `DVD_CATALOG_*` still read as a fallback). The commands keep their `dvd-*` names (`dvd-build`, `dvd-serve`, …) because they say what they do. Chats and memory live under `~/.claude/projects/-Users-michaelschertz-dev-projects-active-screening-room/`.
- **Checks (2026-11-30, after the rename):** `uv run pytest -q`: 102 passed. Desktop app build + self-test passed. `uv run ruff check src tests packaging demo`: clean. Site scripts parse. Run both outside the Claude Code sandbox, which blocks `uv`'s cache, the local port the server tests need, and writes to `.git/config`. mypy is not set up.
- **Git:**
  - `main` tracks `origin/main`; **ahead of GitHub, not pushed** (branch cleanup, the rename and the wrap up, 2026-11-30; `git status -sb` shows how many). It starts from one clean commit, "Screening Room 1.0", because the old history held the user's own shelf and Gmail address. Tag `v1.1` = commit `46c88ea` (the released code); `main` has notes, the demo-video source and the two planning notes made private on top. **GitHub protects `main`** with the ruleset "Protect main" (no force-push, no deletion), added 2026-11-28 at the user's request; ordinary pushes still work. Push only with the user's yes. The `v1.1` tag was moved once, with the user's yes, from the first attempt (`a9a92ca`), whose Mac builds failed (GitHub's macOS Python had no tkinter); the release was still a hidden draft.
  - **Local-only, never push:** branch `history-before-github` and tag `v1.0-local`. They hold the old history (its last commit has the same files as `main`'s first). `mockup-changes` (already merged, and contained in that branch) was deleted 2026-11-30 with the user's yes. **Careful:** the user's global git config has `fetch.pruneTags=true`, so `git fetch --prune` deletes `v1.0-local` (it isn't on GitHub). Use plain `git fetch`. If it happens, restore it with `git update-ref refs/tags/v1.0-local 1b971a980974281dd9730cdc44d8879f386bd709`.
  - **GitHub branches:** only `main`. "Automatically delete head branches" is on (set 2026-11-30), so merged Dependabot branches go away by themselves.
  - This repo's git identity is `ubeast` with GitHub's noreply address (`git config user.email`), so new commits don't expose the Gmail address. Check it before any commit.
- **The six inspiration pictures** (the old `images/` folder) were moved to the Trash at the user's request on 2026-11-28, the design being finished. They were never in git. Links to them in the local `docs/improvement-ideas.md` no longer work.
- **QR stickers from a phone:** the user doesn't use them, so `dvd-serve --lan` stays off. The feature stays in the app for other people. Without it, the server is needed only for trailers that play inside the page; everything else works from `site/index.html` opened from disk.
- **Shelf:** the repository keeps the 17-film public-domain sample shelf. The user's own catalog is in `~/Documents/Screening Room` (outside `~/dev`), reset on 2026-11-28 to the samples only, ready for their discs.
- **Film page: locked** by the user on 2026-11-28, as in tag `v1.0` (built in commit `6dec5be` of the local-only `history-before-github`; checked 2026-11-28 that nothing on the film page changed since). The rule is in `AGENTS.md`.
- **Seen working:** by the user in Safari and the desktop app (2026-11-28), and by Claude in headless Chrome (the Chrome extension wasn't connected).
- **Ideas and the user's choices:** `docs/improvement-ideas.md` (with `docs/sharing-plan.md`): **local only**, git-ignored since 2026-11-28 at the user's request, so they're on this Mac but not on GitHub (they remain in older public commits). A choice is not a build; this table says what exists.
- **GitHub page (2026-11-29):** `README.md` is the public page for collectors: tagline, a 31-second looping clip of the real app (`docs/media/screening-room.webp`, from `demo/make_loop.py`), six captioned screenshots, adding films, getting it, privacy, credits, "Made by Michael Schertz". All technical content is in `DEVELOPMENT.md`. `LICENSE` names Michael Schertz. Approved by the user before pushing. Also set on 2026-11-29 (repository settings, not files): About text matching the tagline, ten topics, website link = the latest-release page, a custom **social preview** image (made from `demo/social-preview.html`, uploaded by the user; see `DEVELOPMENT.md`), the 1.1 release text opening with the clip (as does `packaging/release-notes.md`), Wiki and Projects off, **Issues on** (the user chose this; GitHub emails them per issue).
- **Screenshots and demo video (private, git-ignored):** 15 screenshots of the sample shelf in `output/screenshots/` (taken by the user), and a 2-minute captioned slideshow video made from them in `output/demo/` (`screening-room-demo.mp4` 147 MB, `-share.mp4` 18 MB). Remake with `uv run --group demo python demo/make_video.py` (source in `demo/`, needs Chrome and Homebrew ffmpeg). No sound. The user hasn't commented on it yet.

| Inspiration picture (not the app; files deleted 2026-11-28) | What came of it in the app |
|---|---|
| 1. Hero | **Partly:** the shorter top of the main page; birthdays & anniversaries are one closed line above the filters in every view (at the bottom, long views hid them) |
| 2. Film detail (compact) | **Done:** the built film page came from it; the user locked it as it is (2026-11-28). Nothing more to do |
| 3. Links | **Not built**, no change wanted. The app already had a Links view |
| 4. Theater, trivia, stickers | **Done:** the features already exist (Trivia button, Print); no picture tiles wanted. Nothing more to do |
| 5. Print booklet | **Not built**, no change wanted. The app already had printing |
| 6. Add barcodes | **Built** ("+ My Collection", in 1.1); without shelf location and camera, as decided |

- **Also built:** the ticket shows picture shape, edition and any non-DVD format when known; clicking All or a genre clears the search and any year, actor/director or "without the disc" filter.

## Next steps

0. **Finish the rename:** if the folder is still `dvd-catalog`, the user runs the move commands (folder, `~/.claude/projects/…` chats and memory, `rm -rf .venv && uv sync`, `dev index && dev projects && dev hub`). Then push the unpushed commits, with the user's yes.
0b. **A dated task (due by Sunday 2026-12-06)** is in the local, git-ignored `docs/sharing-plan.md`, under "To do". Read it at the start of the next session.
1. **The user adds their own discs** with "+ My Collection" and hides the samples (when they want to).
2. **The user watches the demo video** (`output/demo/`, private) and says what to change. Known fix:
   two "private cinema" lines in `demo/slideshow.html` (the app catalogs discs; it doesn't play films).
3. **Windows and Intel Mac downloads** have been checked only by their self-test on GitHub, never
   opened by a person; the user plans to have someone try Windows later. If an issue comes in, start there.
4. **Issues are on:** new GitHub issues may arrive; read them with the user before acting.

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

## Open questions

| Item | Observed | Don't know | How to find out | Options | Who decides |
|---|---|---|---|---|---|
| Ticket barcode for 13-digit codes | `upcSVG` in `site/app.js` cuts to 12 digits while printing the full code (not reproduced with a 13-digit disc). A fix touches the locked film page. The user chose 2026-11-28 to leave it until needed | Whether any of your discs has a 13-digit barcode | Check your barcodes when adding them | 1. Fix once a 13-digit disc turns up, after you confirm the page change. 2. Leave | User |
| `docs/sharing-plan.md` and `docs/improvement-ideas.md` | Unbuilt ideas, now local-only (git-ignored) at the user's request | Whether they belong in `docs/IDEAS.md` / the backlog too | Ask the user | 1. Leave in the project (they are project-specific). 2. Add a line to `IDEAS.md`/backlog pointing at them | User |
