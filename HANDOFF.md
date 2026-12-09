# Handoff: screening-room

_Last updated: 2026-12-08. Rewritten at the end of each work session; history goes in git and `CHANGELOG.md`, not here._

## What this is

"Screening Room": turns a list of DVD barcodes into an offline HTML catalog with covers, trailers, trivia, a links graph and printable shelf QR stickers. The README is the public page for collectors; `DEVELOPMENT.md` has every feature and all technical detail; `AGENTS.md` has how to run and test it, the locked film page and the naming rules.

## Where things stand (checked 2026-12-08)

- **Public:** https://github.com/ubeast/screening-room (MIT license).
- **Version 1.2 is the only release:** https://github.com/ubeast/screening-room/releases/tag/v1.2,
  three downloads (Apple-chip Mac, Intel Mac, Windows) built from tag `v1.2` (commit `66a63f6`) and
  self-tested on GitHub.
- **Test drive:** live at https://ubeast.github.io/screening-room/.
- **Checked on `main`:** 151 Python + 10 Node tests, ruff, mypy: all passed. These need to run
  outside the Claude Code sandbox, which blocks `uv`'s cache and the local port the server tests use.
- **Film page: locked,** as in commit `575207f`. The rule is in `AGENTS.md`.

## Git

- `main` tracks `origin/main`. GitHub protects `main` (no force-push, no deletion). Ask before pushing.
- **Local-only, never push:** branch `history-before-github` and tag `v1.0-local` (the old history).
- **Use `git fetch --no-prune`:** a plain fetch deletes `v1.0-local` because of this Mac's global git
  settings. Restore it with `git update-ref refs/tags/v1.0-local 1b971a980974281dd9730cdc44d8879f386bd709`.
- Commit as `ubeast` with GitHub's noreply address (`git config user.email`); check before committing.
  Commit credit: `AGENTS.md`, "Commit credit".
- Everything in this repository is public: keep notes to facts about the project.

## Local files not in the repository

- Planning notes: `docs/improvement-ideas.md` and `docs/sharing-plan.md`.
- `output/`: screenshots, demo video (remake with `uv run --group demo python demo/make_video.py`),
  README preview.

## Next steps

1. New GitHub issues may arrive; discuss them before acting.
2. Still open:
   - Most page code has no tests (only the screensaver's bounce and the demo's answers).
   - The two-copies guard can still be beaten by two starts in the same instant (no OS-level lock);
     fine for double-clicks.

## Desktop apps

- Launcher window (`desktop.py`), data folder `Documents/Screening Room`, PyInstaller packaging
  (`packaging/`), release workflow (`.github/workflows/release.yml`). Details: `DEVELOPMENT.md`
  "Desktop app".
- Two Mac downloads because Pillow has no universal2 wheel; Windows is a zipped folder with
  `Screening Room.exe` (a single-file .exe starts slower and antivirus flags it more often).
- Unsigned: Apple signing costs $99/year.
- Before a release, run "Release apps" (build only) to check all three platforms, and try the new
  app on a data folder made by the previous release.

## Open questions

| Item | Observed | Don't know | How to find out | Options | Who decides |
|---|---|---|---|---|---|
| QR stickers from the desktop app | `site/print.js` puts the page's own address in each code. In the desktop app that is `http://127.0.0.1:…`, which a phone can't open, so scanning works only with `dvd-serve --lan` | Whether people expect to scan them | Watch GitHub issues | 1. A "phone on this Wi-Fi" option (anyone on the network could browse). 2. Say so on the print page. 3. Leave | Owner |
| Ticket barcode for 13-digit codes | `upcSVG` in `site/app.js` cuts to 12 digits while printing the full code (not reproduced with a 13-digit disc). A fix touches the locked film page | Whether anyone has such a disc | Watch GitHub issues | 1. Fix once one turns up, after confirming the page change. 2. Leave | Owner |
