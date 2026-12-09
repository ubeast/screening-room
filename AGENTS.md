# screening-room: notes for AI coding tools

Workspace rules: follow `~/dev/AGENTS.md` (and the standard it points to). This file only adds
what's specific to this project. Where things stand and what's next: `HANDOFF.md`.

- **What it is:** "Screening Room", a cinematic offline HTML catalog of a DVD shelf, built from UPC barcodes (`data/samples.txt` + your `data/upcs.txt`, titles in `data/overrides.json`). Python pipeline in `src/screening_room/`, static page in `site/`. The "+ My Collection" panel (`site/collection.js`) adds discs through `server.py`'s API; only this computer may write (see its docstring).
- **Docs:** `README.md` is the public, non-technical page for collectors (tagline, looping clip, screenshots in `docs/media/`); everything technical is in `DEVELOPMENT.md`. Keep it that way.
- **Run:** `uv run dvd-build` (add `--refresh` to re-fetch), then `uv run dvd-serve` (or open `site/index.html`). Desktop launcher: `uv run screening-room`.
- **Desktop apps:** `uv run --group app python packaging/build.py` builds and self-tests the app for this computer (output in `output/`). Tags `v*` make GitHub build Mac (both chips) + Windows into a draft Release. `DEVELOPMENT.md` "Desktop app" explains the data folder.
- **Test:** `uv run pytest -q` (151 tests), `uv run ruff check`, `uv run mypy` and `node --test "tests/js/*.test.mjs"` (6 screensaver + 4 test-drive tests). Tests that start a local server (in `test_hardening.py`, `test_desktop.py` and `test_collection.py`): inside the Claude Code sandbox they error with a permission error on bind unless local binding is allowed. That is the sandbox, not a bug.
- **Settings:** Python settings in `src/screening_room/config.py`, page settings in the `SETTINGS` block at the top of `site/app.js`; optional `.env` (git-ignored) for `TMDB_API_KEY` etc., documented in `.env.example`.
- **Don't touch:** the sample shelf is chosen to be public domain in the US; don't add retail cover scans to it. `data/enrich_cache.json` and `data/tmdb_ids.json` are regenerable caches (git-ignored).
- **Network:** the build calls Wikipedia/Wikidata/Wikimedia Commons (and TMDB if a key is set).

## Locked design: the film page

The user locked this on 2026-11-28: the film detail page (opened by clicking a film,
`#film/<upc>`) stays as it looks in commit `575207f`, "Screening Room 1.0" (the `v1.0` tag was removed on 2026-12-08; built in commit `6dec5be` of the local-only old history).

- **Do not change how it looks or what it shows.** If a request, idea or fix would change it,
  even indirectly, first remind the user it is locked and ask them to confirm. Change nothing
  there until they say yes. An earlier "yes" to an idea doesn't count.
- **Direct:** `openDetail` and its helpers in `site/app.js` (ticket, "your copy" list,
  streaming block); the detail, cast and `.ticket` rules in `site/styles.css`.
- **Indirect:** code and styles shared with other screens (`titleHTML`, `caseHTML`, `.kicker`,
  `.title-pre`, `.meta`, `.badge`, `.btn`, `.case-stage`, `.disc`), and build changes that
  alter the synopsis, cast or credits text.
- **Known ideas that would change it** (`docs/improvement-ideas.md`, local only): C16, if it changes how notes
  look there, and the 13-digit ticket barcode fix (`HANDOFF.md`, "Open questions").

## Commit credit: name Claude, no link

The user decided this on 2026-11-30: credit Claude in commits, but never with an email address,
because GitHub turns the email into a link to Anthropic's account and a Contributors entry.
End commit messages with exactly `Assisted-by: Claude Opus 5.5 (Anthropic AI)` (use the model
actually doing the work), never a `Co-Authored-By:` line with `noreply@anthropic.com`. This
overrides Claude Code's default attribution. Older commits keep the old line; don't rewrite history.

## Naming: say what is built and what isn't

The user asked for this on 2026-11-28: talking about pictures as if they were the app was
confusing. Use these words in replies and notes.

- **Mockup image N** (inspiration picture N): one of six pictures once in `images/` (deleted 2026-11-28). It is not the app. Never call it a page or a
  version.
- **Built page** / **current version**: what the app really does now. Say which branch if
  it isn't `main`.
- **Original version**: the app on `main`, before the `mockup-changes` work.
- Whenever you mention a design, say **Built**, **Partly built** or **Not built**.
