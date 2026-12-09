# Screening Room: developer guide

How the catalog is built, run and released. For what the app does and how to download it, see
the [README](README.md).

## Running it from the code (Mac, Windows or Linux)

The repository ships with a ready-built sample shelf of 17 public-domain films, so you can
look around before adding anything.

1. **Just look:** download the code (green **Code** button → **Download ZIP**), unzip it
   and double-click `site/index.html`. No install needed.
2. **Run it properly** (in-page trailers, and building your own shelf): install
   [uv](https://docs.astral.sh/uv/), which fetches the right Python by itself.
   - Mac / Linux, in Terminal: `curl -LsSf https://astral.sh/uv/install.sh | sh`
   - Windows, in PowerShell: `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`

   Then, in the unzipped folder: `uv run dvd-serve`. It opens the catalog in your browser.
   `uv run screening-room` starts the desktop app's launcher window instead (see
   [Desktop app](#desktop-app)).
3. **Your own discs:** see [Adding a DVD](#adding-a-dvd) below.

## Commands

```
uv run dvd-build          # barcodes -> metadata -> covers + palettes -> people -> streaming
uv run dvd-build --refresh  # same, but re-fetch every film instead of reusing saved results
uv run dvd-serve          # opens http://127.0.0.1:8765
uv run dvd-serve --lan    # same, plus reachable from phones on your Wi-Fi (for QR stickers)
```

You can also double-click `site/index.html`. Everything works from disk, fonts
included, except embedded trailers: YouTube refuses to play inside `file://`
pages, so the page offers a "Watch on YouTube" link there instead. `dvd-serve`
fixes that.

## What's on the page

| Feature | Notes |
|---|---|
| **Full screen** | **Full screen** button in the top bar, or **F**. Browsers don't let a page start full screen by itself, so it takes that one click. **Esc** leaves. |
| **Now Showing hero** | Rotates through the collection; the film's disc (with its own cover art printed on it) spins out of a 3D keep-case. **Programmed for the moment**: films that suit today lead the rotation, and the kicker says why ("Holiday pick", "Late show", "Released 31 years ago today"). |
| **Birthdays & anniversaries this week** | Above the filters, in every view, open when the page loads (click the line to close the cards): birthdays of the actors and directors in your films, and release anniversaries of the films themselves, in the next 7 days. Each card says which of your films the person is in and their role (a candle burns on today's birthdays). If the week is empty, it shows the next one coming up. |
| **Ambient re-lighting** | Each film has a palette extracted at build time; hovering or featuring a film smoothly re-tints the whole page. |
| **Wall view** | Cover grid with pointer-tracked 3D tilt and glare. |
| **Shelf view** | DVD spines on a lit shelf. Spine thickness encodes runtime. Hover/focus pulls a case out and turns it to show the cover. |
| **Reel view** | A filmstrip timeline by release year with decade markers. |
| **List view** | A table, one row per film: cover, title, year, rating, runtime, genres, director and top-billed cast. Uses the same search, filters and Sort menu; click a row for details or a name for their profile. Fewer columns on small screens. |
| **Cast view** | Portrait wall of every director and actor in the films currently shown; "2 films" badges reveal people who recur across your shelf. |
| **Links view** | A draggable graph of how your films connect through shared actors, directors and composers. **Six degrees** finds and animates the shortest chain between any two films. |
| **Year / Director / Actor filters** | Toolbar panels (years by decade; searchable portrait grids for people). Combine with genre + search: pick the genre first, because clicking a genre or All starts a fresh browse (clears the search, year, actor/director and "without the disc"). Active filters appear as removable chips. |
| **Person profiles** | Click any face or name: portrait, life dates, their films in your collection with the character they play, "Show only their films", Wikipedia, photo credit. |
| **Detail page** | Two columns. Left, your disc: the case, Play trailer and IMDb/Wikipedia links, an "Admit one" ticket stub with the film's release date, your copy's picture shape and edition when known, and a real UPC-A barcode of *your* disc, any edition details you've filled in (edition, picture format, packaging, shelf location…), and **Watch without the disc** (when streaming data exists). Right, the film: title, quote, synopsis, director, music, box office and the full cast. Deep-linkable: `#film/<upc>`. |
| **Theater mode** | Lights down and the trailer plays straight away, under a projector beam with dust motes and a row of audience silhouettes. Afterwards it offers the full film: free streaming if available, otherwise where the disc is on your shelf. |
| **Trivia** | Ten questions generated from your shelf: famous quotes, a slowly un-blurring cover, cast lineups, "who played…", "who directed…", which came first, release year. Speed and streak bonuses; best score is remembered. |
| **Screensaver** | After 3 idle minutes, a disc bounces around the screen, swapping to the next film's cover on every wall hit. Exact corner hits are celebrated and counted. |
| **Surprise me** | Slot-machine reel that lands on a random film (respects the active filter). |
| **Free to stream** | With a TMDB key (below): badges on covers, a dot on spines, a "Free to stream" filter, and a full where-to-watch list per film. |
| **Print** | From the **⋯** menu (top right), or `print.html`: a catalog booklet (cover, index, an entry per film with a QR code) and a sheet of cut-out **shelf QR stickers**. Scanning a sticker opens that film's page on your phone. |
| **Keyboard** | `/` search · `R` surprise · `G` trivia · `1`–`6` views · `← →` browse · `T` trailer (in detail) · `Esc` close · `?` lists them all. Each button shows its key in a small badge (hidden on touch screens). |
| **Layout** | Switching views scrolls to the collection. The filter/sort toolbar stays pinned under the top bar while you scroll (not on phones). Wall covers come in three sizes (**Size S/M/L**, remembered per device). Birthdays & anniversaries sit open above the filters (one click closes them), so on a laptop the covers start below the first screen until you scroll or close them. |

Views are bookmarkable (`?view=shelf`). Animations respect *prefers-reduced-motion*
(the graph lays out instantly, the screensaver doesn't bounce).

### Trying the time-based features

- `?date=2026-12-24` or `?date=2026-12-24T23:30` pretends it's that day/time, to preview
  holiday picks, "Late show", anniversaries and birthdays.
- `?idle=5` starts the screensaver after 5 seconds instead of 3 minutes.

## The sample shelf

The repo ships with 17 public-domain classics so the page works the moment you
clone it: *Night of the Living Dead*, *Charade*, *His Girl Friday*,
*Metropolis*, *The General*, *Plan 9 from Outer Space*, *House on Haunted Hill*,
*Detour*, *My Man Godfrey*, *Meet John Doe*, *The Kid*, *The Gold Rush*,
*The Phantom of the Opera* (1925), *Safety Last!*, *Wings*,
*All Quiet on the Western Front* (1930) and *Animal Crackers*.

- **Barcodes** are real retail DVD releases of each film.
- **Covers** are the films' original theatrical posters from Wikimedia
  Commons, all tagged public domain there, set with `cover_url` in
  `data/overrides.json`. Retail case scans are *not* used: a budget DVD of a
  public-domain film still has copyrighted packaging.
- **Portraits** are Wikimedia Commons photos, as for any shelf.
- **Trailers** are YouTube embeds set with `youtube` in `overrides.json`
  (Wikidata's links were often full movies, removed, private or
  age-restricted, none of which play inside the page). Each was checked to
  be public, embeddable and not age-restricted on 2026-11-27. The repo
  stores only the video id, not the video.

These films were chosen as public domain in the United States as of 2026
(published before 1931, or later films whose copyright lapsed). Status can
differ in other countries.

To catalog your own discs instead, replace `data/upcs.txt` and
`data/overrides.json` with your own and run `uv run dvd-build`. If your shelf
uses retail cover scans, keep it out of any public repository (see Notes).

## Adding a DVD

**The easy way: "+ My Collection"** (top bar of the catalog, served by `uv run dvd-serve` or
the desktop app):

1. Paste barcodes (12-digit UPC or 13-digit EAN, separated any way you like). Each is marked
   *Valid UPC*, *Valid EAN*, *Wrong check digit (typo?)*, *Already in your collection* or
   *Not a barcode* as you type.
2. **Look up & match**: for each barcode the panel asks "Is this *Charade* (1963)?" with the
   film's picture, director, runtime and genres. **Yes, add it to my collection**, or **No,
   it's a different film** (type the title, year optional, then pick one). Below: **Ask an AI
   (copies a question for you)** for a disc you can't identify, and **Skip this disc for now**.
   The free barcode database allows about 6 lookups a minute and 100 a day, so long lists are slow.
   If a lookup fails, the card offers **Try again** and **Search by title instead** (Wikipedia
   only, so it works without the barcode service).
3. The catalog rebuilds in the background a few seconds after your last change (about a
   minute per new film, for its poster and cast), then the page reloads with the new films. **Your discs** lists them, each with **Remove** (and Undo).
4. **Hide the 17 sample films** (in the strip at the top of the panel) leaves only your own
   discs; **Show the sample films again** brings them back. Nothing is deleted.

The panel writes the same files you would by hand (a line in `data/upcs.txt`, a
`title`/`year` in `data/overrides.json`), so everything below still works. Only the computer
running the server can add or remove discs: phones on the Wi-Fi (`--lan`) can look, not
change. Opened straight from disk, the panel explains that the server is needed.

**By hand:**

1. Add its 12-digit UPC to `data/upcs.txt`.
2. Add an entry to `data/overrides.json` with at least a clean `title` and `year`
   (barcode databases return messy product names like
   `"Paramount - Gladiator [DIGITAL VIDEO DISC]"`, which is why this step is manual).
   To have an AI assistant of your choice write these entries, use the prompt in
   [`docs/ai-curation-prompt.md`](docs/ai-curation-prompt.md).
3. `uv run dvd-build`.

### Override fields (`data/overrides.json`)

Anything here wins over fetched data.

| Key | Purpose |
|---|---|
| `title`, `year` | **Required.** Used to find the right Wikipedia/Wikidata film. |
| `characters` | `{"Actor Name": "Character"}` to fill roles Wikidata lacks. |
| `genres` | Curated browse genres (Wikidata's are often odd, e.g. "Buddy"). |
| `quote` | The famous line shown in the hero/detail (and used by Trivia). |
| `seasons` | Hand-picked holiday tags for hero programming, e.g. `["christmas"]`. Known ids: `christmas`, `halloween`, `valentine`, `summer` (see `SETTINGS.seasons` in `site/app.js`). |
| `released` | ISO date (`"1990-11-16"`) when Wikidata's US release date is wrong (it sometimes only has the premiere). |
| `edition` | Your physical copy; see below. |
| `youtube` | YouTube video id for the trailer, when Wikidata has none or it isn't embeddable. |
| `director`, `rating`, `runtime`, … | Patch any field. |
| `cover_url`, `cover_crop_top` | Force a specific cover image; optionally trim a top banner (fraction 0–1). |

### Your copy (`edition`)

Some of this is detected automatically from the retailer title the barcode
lookup returned ("Widescreen", "Special Collector's Edition", "Digital Code",
"2-Disc", "Steelbook"…). Anything you write wins. All keys are optional:

```json
"edition": {
  "format": "DVD", "label": "Special Collector's Edition", "aspect": "Widescreen",
  "discs": 2, "region": 1, "case": "Slipcover", "extras": ["Digital code"],
  "condition": "Good", "location": "Living room · Shelf 2", "acquired": "2004", "notes": "Signed insert"
}
```

`location` is worth filling in: it appears on the detail page, the printed
catalog, and in theater mode ("Disc 07 on your shelf · Living room · Shelf 2").
Edition text is also searchable ("steelbook", "shelf 2").

Changing `cover_url` or `cover_crop_top` re-picks that cover on the next build
(the build remembers which overrides each cover was made from, in
`data/covers.json`). To re-pick a cover without changing an override, delete
`site/posters/<upc>.jpg` and rebuild.

**Privacy:** everything in `edition`, including `location`, `acquired` and
`notes`, is copied into `site/catalog.js`. That's fine on your own machine or
Wi-Fi, but if you ever put `site/` on the public web, anyone can read it there.
Leave out anything you wouldn't want public.

## Data files

You edit two files; the build writes the rest. Each build step writes only its
own file, so re-running one step never wipes another's results.

| File | Who writes it | What it's for |
|---|---|---|
| `data/upcs.txt` | **You** (or the panel) | Your discs: one barcode per line (`#` comments allowed). Duplicates, and typos (wrong length or a check digit that doesn't add up), are skipped with a warning. |
| `data/samples.txt` | Shipped | The 17-film sample shelf, kept apart so it can be hidden. |
| `data/library.json` | The panel | *Git-ignored.* `{"show_samples": true}`. Missing means samples shown. Created the first time it's needed; in an older data folder that listed the samples in `upcs.txt`, that first time also moves them out. |
| `data/overrides.json` | **You** (or the panel) | Clean title + year per barcode, plus any corrections. Always wins over fetched data. |
| `data/upc_lookup.json` | `dvd-lookup` | Saved barcode lookups. Barcodes the database didn't know (`null`) are asked about again each run. |
| `data/catalog.json` | `dvd-enrich` | Film metadata with your overrides applied. |
| `data/covers.json` | `dvd-posters` | Cover image, palette, and which overrides and film each cover was made from (a barcode re-added as a different film gets a new cover). Keeps entries of removed discs for that reason. |
| `data/portraits.json` | `dvd-people` | Which Commons photo each portrait came from, so a changed photo is re-downloaded. |
| `data/enrich_cache.json` | `dvd-enrich` | *Git-ignored.* Saved Wikipedia/Wikidata results per film, so builds only fetch new films or films whose title/year changed. Safe to delete. |
| `data/tmdb_ids.json` | `dvd-streaming` | *Git-ignored.* Barcode → TMDB id and the film it was found for. Safe to delete. |
| `data/update_check.json` | The desktop app | The last answer to "is there a newer version?" (at most one question a day). Safe to delete. |
| `site/catalog.js` | `dvd-enrich`, `dvd-posters` | What the page loads: `catalog.json` + `covers.json` merged. Don't edit it. |

## Pipeline

| Step | Module | Source | Output |
|---|---|---|---|
| 1 | `lookup.py` | UPCitemdb free trial API (no key; ~100 lookups/day) | `data/upc_lookup.json` (cached, only new UPCs are queried) |
| 2 | `enrich.py` | Wikipedia summary → Wikidata (director, cast, MPA rating, runtime, box office, IMDb id, trailer id, **US release date**); films without a YouTube trailer get a YouTube search link. `edition.py` merges retailer-title hints with your `edition` override. | `data/catalog.json` (results saved in `data/enrich_cache.json`; `--refresh` ignores them) |
| 3 | `posters.py` | Retailer scans of the actual DVD case (Target/Best Buy/Walmart, via the barcode lookup), white-trimmed and normalized to the DVD keep-case ratio; Wikipedia poster as fallback. Palette extracted with Pillow. | `site/posters/*.jpg`, `data/covers.json` |
| 4 | `people.py` | Wikidata (portrait file, birth/death dates, Wikipedia page) → Wikimedia Commons 500px thumbnails + author/license, cropped 4:5 | `site/people/<wikidata-id>.jpg`, `site/people.js` |
| 5 | `streaming.py` | *Optional.* TMDB watch providers (data from JustWatch) for your region, bucketed into free / free with ads / free with a library card / subscription / rent / buy. Provider logos cached locally. | `site/streaming.js`, `site/providers/`, `data/tmdb_ids.json` |

Steps 2 and 3 both finish by rebuilding `site/catalog.js` from `catalog.json` +
`covers.json` (`site_data.py`), so either can be re-run alone.

**When something goes wrong:** every request retries timeouts and "try again
later" replies (`net.py`). If a film's data still can't be fetched, the build
stops with "Nothing was changed" rather than publishing that film with missing
details; re-run later and it resumes where it stopped. At the end of step 2 the
build lists anything worth a look, such as a film with no Wikipedia match or a
Wikidata year that disagrees with `overrides.json` (often a wrong film match).

Step 5 can be re-run on its own (`uv run dvd-streaming`) because availability
changes weekly; that checks every film. Inside a full build it only checks films
that are new, re-matched, or last checked 7 or more days ago (`STREAMING_MAX_AGE_DAYS`),
so adding one disc doesn't re-ask TMDB about the whole shelf; `dvd-build --refresh`
checks all. The page shows the date of the oldest check. A film that can't be checked
keeps its last result, and after 3 failures in a row (`STREAMING_MAX_FAILURES`) the step
stops asking. Without a key it is skipped and the streaming features stay hidden.

When UPCitemdb's free daily limit (about 100) runs out, a build stops looking up barcodes
for that run (titles come from `overrides.json`, so it still builds), and the panel asks for
the film's title instead of waiting a minute per barcode.

All Python settings (paths, sizes, ratios, rate limits, port, region) live in
`src/screening_room/config.py`; page settings (timings, seasons, dayparts, trivia
length) in the `SETTINGS` block at the top of `site/app.js`.

`site/catalog.js` is a JS global rather than JSON so the page works from
`file://` without `fetch()`.

### Environment variables

Put these in a git-ignored `.env` (copy `.env.example`); real environment variables win.

| Variable | Default | Why |
|---|---|---|
| `TMDB_API_KEY` | *(none)* | Enables step 5. Free at <https://www.themoviedb.org/settings/api>; the v3 "API Key" or v4 "Read Access Token" both work. |
| `SCREENING_ROOM_REGION` | `US` | Country for streaming availability. |
| `SCREENING_ROOM_USER_AGENT` | generic | Wikimedia rejects requests without a descriptive UA containing a URL. Put your own contact URL here if you run this a lot. |
| `SCREENING_ROOM_PORT` | `8765` | Port for `dvd-serve`. |
| `SCREENING_ROOM_UPDATE_CHECK` | `on` | `off` stops the downloaded app asking GitHub for a newer version. |

The project was called dvd-catalog until 2026-11-30. The old `DVD_CATALOG_*` names still work when the new name isn't set, so an older `.env` needs no change.

## Desktop app

`src/screening_room/desktop.py` is a small launcher window, hidden at start (Mac: click the
Dock icon to show it; Windows and Linux: minimised to the taskbar; tkinter, part of Python) that starts
the same server as `dvd-serve`, opens the browser, and has **Open catalog**, **Rebuild
catalog** (runs the `dvd-build` pipeline and shows its progress), **Open my catalog folder**
and **Quit**. It also shows the running version (from `pyproject.toml`), as does the catalog's top bar, under the name
(`/api/update`; absent when opened from disk; the test drive gets it from `pages.yml`). Closing the catalog in the browser closes the app too: each page tells the
server when it opens and closes (`site/presence.js`), and the app quits once no page has been
open for 10 seconds (`PAGE_CLOSE_GRACE_S`, long enough for a reload), never mid-rebuild. Try it
from the repository with `uv run screening-room`; there it uses the repository's own `data/`
and `site/`.

The built app keeps each person's films in `Documents/Screening Room` (or wherever the
`SCREENING_ROOM_HOME` environment variable points). The first start copies the sample shelf
there, with a `READ ME.txt` on adding discs. Every start refreshes the page's program files
(`app.js`, styles, fonts...) from the app but never the person's `data/` or the files a
build writes (`catalog.js`, `posters/`, `people/`...), so a newer app never touches their films.
That also means a newer `app.js` must still work with the `catalog.js` an older version built,
until the person rebuilds: before a release that changes what the page reads, start the new
app on a data folder made by the previous release and check the catalog opens.

Only one copy runs per data folder: while running, the app writes
`.screening-room-running.json` (its address and a random id) there. Starting it again
(double-clicking on Windows) opens the running copy's catalog instead of starting a second
server and rebuilder. Quit removes the file; one left by a crash is ignored, because no server
answers with its id.

**New-version bar:** at most once a day the downloaded app asks GitHub for the latest
*published* release (`updates.py`; the answer is kept in `data/update_check.json`). If it's
higher than the app's own version, the main page shows a bar at the top with **Download** and
**Not now** (`site/update.js`); "Not now" hides it until a later version. Offline or with no
answer, nothing shows. Running from the code never checks. So publishing a release is what
tells people about it: a draft isn't announced, and the tag must be a plain number (`v1.3`).
To see the bar without releasing, build the app with a lower version in `pyproject.toml`.

Building (PyInstaller, for the computer you're on):

```
uv run --group app python packaging/build.py
```

It draws the icon, builds `output/dist/Screening Room.app` (Mac) or
`output/dist/Screening Room/Screening Room.exe` (Windows), runs the app's `--self-test` in a
throwaway folder, and zips it to `output/Screening-Room-<version>-<platform>.zip`. Only files
tracked by git go into the app, so local caches and `.env` never do.

**Releases:** pushing a tag such as `v1.1` (it must match the version in `pyproject.toml`)
runs `.github/workflows/release.yml`. It builds on an Apple-chip Mac, an Intel Mac and
Windows, checks each build, and attaches the three zips to a *draft* GitHub Release with
`packaging/release-notes.md` as its text. Nothing is public until you publish the draft.
There are two Mac downloads because Pillow has no single wheel for both chips. The apps are
unsigned for now, so Mac and Windows warn on first open (the release notes explain the
click-through).

## Test drive (GitHub Pages)

`.github/workflows/pages.yml` publishes `site/`, with the sample shelf as committed, to
<https://ubeast.github.io/screening-room/> on every push to `main` that changes `site/`,
`pyproject.toml` or the workflow. It adds two attributes to `<html>`:

- `data-testdrive` (the download address) turns the page into the demo: an amber **DEMO** bar with
  **← Back to GitHub** and **Get the app**; My Collection can be tried with sample barcodes
  (`testdrive.js` answers in place of the server, in memory, so nothing is saved); and the page
  stops sending open/close messages.
- `data-version` (from `pyproject.toml`) is shown under the name. It is the version on `main`,
  which can be ahead of the latest published download.

To try the demo on your computer, add both attributes to a copy of `site/` and serve that copy
(`python3 -m http.server`); opened straight from disk the top bar doesn't lay out properly.
Everything in `site/` becomes public there, so commit only the sample shelf. One-time setup:
repository Settings → Pages → Source: **GitHub Actions**.

## Development

```
uv run pytest            # unit tests; no network needed
uv run ruff check src tests packaging demo
uv run mypy              # type hints in src/screening_room
node --test "tests/js/*.test.mjs"    # page logic (screensaver bounce, demo answers); needs Node
```

The same checks run on GitHub Actions (`.github/workflows/ci.yml`) for every
push, along with a syntax check of the site's JavaScript. The workflow's actions
are pinned to exact commits; Dependabot (`.github/dependabot.yml`) opens weekly
pull requests to update them and the Python dependencies.

Data files are written through `files.py`: always UTF-8, and atomically (a
temporary file renamed into place), so Ctrl+C mid-build can't leave a
half-written JSON file behind.

## Demo video and README clip

`demo/` holds two recorders (they need Google Chrome; the video also needs Homebrew `ffmpeg`):

```
uv run --group demo python demo/make_loop.py    # docs/media/screening-room.webp, the README's looping clip
uv run --group demo python demo/make_video.py   # output/demo/screening-room-demo.mp4, a 2-minute captioned slideshow
```

`make_loop.py` records a 31-second tour of the real catalog in real time in headless Chrome:
the featured film's disc, the wall, a film page, its trailer, a round of trivia, a barcode
looked up in "+ My Collection" (on a throwaway copy of the sample shelf, never added) and the
printed catalog. It saves an animated WebP (loops like a GIF, at a fraction of the size) and
needs an internet connection for the lookup and the trailer. `make_video.py` draws
`demo/slideshow.html` frame by frame from the screenshots in `output/screenshots/` (git-ignored)
and encodes an MP4 into `output/demo/` (git-ignored). The README's still pictures are in
`docs/media/`.

### Social preview image

The picture shown when the GitHub link is shared is `demo/social-preview.html` (1280×640). Render
it with the project served on a local port, then upload `output/demo/social-preview.png` by hand
under the repository's **Settings → General → Social preview** (GitHub has no API for it):

```
python3 -m http.server 8797 --bind 127.0.0.1 &
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new --hide-scrollbars \
  --force-device-scale-factor=1 --virtual-time-budget=6000 --window-size=1280,640 \
  --screenshot="$PWD/output/demo/social-preview.png" http://127.0.0.1:8797/demo/social-preview.html
```

## Shelf QR stickers

1. `uv run dvd-serve --lan` and note the "On your phone" address it prints.
2. Open `print.html` **from that address** (or type it into the "QR codes open"
   box). The page warns you if the codes would point at `localhost` or `file://`,
   which a phone can't open.
3. Choose "Shelf QR stickers", a size, and print. Each code opens `#film/<upc>`.

The server must be running (with `--lan`) whenever you scan. `--lan` exposes the
read-only site to everyone on your network, so use it on networks you trust.
(The server doesn't list folder contents, but every file in `site/` can be
opened by anyone on the network who knows its name.) It only answers requests
addressed to this machine (`127.0.0.1`, `localhost`, and with `--lan` its LAN
address and `<name>.local`), which stops other websites you visit from reading
your catalog through it ("DNS rebinding"). If you reach it by some other name,
add that name to `SERVE_LOCAL_NAMES` in `config.py`.
If you host the `site/` folder somewhere else, enter that URL instead.

## Site files

| File | What it does |
|---|---|
| `index.html`, `styles.css`, `app.js` | The page, its styles, and the core app (hero, views, filters, detail, theater, roulette). |
| `collection.js`, `collection.css` | The "+ My Collection" panel (its own file and `coll-*` classes, so the locked film page's styles are untouched). |
| `update.js`, `update.css` | The bar at the top ("new version available", or the demo bar) and the version under the name (`up-*` classes). |
| `testdrive.js` | Stands in for the server in the demo; does nothing elsewhere. |
| `presence.js` | Tells the desktop app when a page opens and closes, so it can quit by itself. |
| `connections.js`, `trivia.js`, `screensaver.js` | Feature modules. Each registers on `window.SR_MODULES`; `app.js` boots them with the helpers they need. |
| `print.html`, `print.css`, `print.js` | Catalog booklet + QR sticker layouts. |
| `fonts/` | Fraunces, Inter, JetBrains Mono (variable woff2, Latin subset) with their SIL Open Font License files. |
| `vendor/qrcode.js` | QR encoder by Kazuhiko Arase, MIT license (from the `qrcode-generator` npm package, v2.0.4). |

## Notes

- **Cast** comes from Wikidata (live-action `P161` and voice `P725`, with the
  character qualifier), sorted into billing order using the Wikipedia infobox
  "Starring" list, trimmed to `CAST_LIMIT` (10) per film.
- **Portraits are real-life photos of the performers** from Wikimedia Commons
  (freely licensed; credit is shown in each profile). Images of actors *in
  character* are studio-copyrighted stills with no free source. About 10% of
  people have no Commons photo and get a tinted monogram instead.
- **Release dates**: Wikidata lists premieres, wide releases and re-releases.
  The pipeline takes the latest US date within the first release year, which
  skips premieres and later re-issues; set `released` in overrides if it's still off.
- Trailers were checked to be embeddable (via YouTube oEmbed) when this was built;
  studios occasionally pull videos. Fix one by setting `youtube` in overrides.
- Retail cover scans and most posters are copyrighted artwork, fine for a
  personal catalog of discs you own; don't republish such a `site/posters`
  folder publicly (this includes pushing it to a public git repository). The
  sample shelf avoids this by using public-domain posters only.
- Streaming data: "This product uses the TMDB API but is not endorsed or
  certified by TMDB." Availability data is from JustWatch; the page credits both
  whenever it shows streaming information.
- Site: plain HTML/CSS/JS in `site/`, no build step, no network needed at runtime
  except for trailers and outbound links.
- Security: film data comes from Wikipedia/Wikidata, which anyone can edit, so
  the page escapes every fetched value before showing it (`esc()` / `safeUrl()`
  in `app.js`). As a backstop, `index.html` and `print.html` carry a
  Content-Security-Policy that only runs the site's own script files. Don't add
  inline `<script>` blocks or `onclick=` attributes: the policy blocks them.

## Licenses

MIT, see [`LICENSE`](LICENSE). The sample films and their posters are public domain in the
US; portraits are from Wikimedia Commons under the licenses credited on each profile; the
fonts and `vendor/qrcode.js` keep their own licenses (listed above).
