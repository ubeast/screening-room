# Sharing Screening Room with other people (idea, not started)

Status: **discussion notes only, nothing built.** Recorded 2026-11-25 so the
decision can be picked up later.

## Goal

Ship the app with a sample shelf so new users see everything working
immediately. When they're ready, they paste their own DVD barcodes (UPCs) into
the app and it builds their collection.

## Where things stand today

- **The site is already generic.** Every view, Trivia, the Links graph, the
  almanac and the print/QR page are driven by `site/catalog.js` and
  `site/people.js`, so they work with anyone's films.
- **The Python pipeline is generic too.** Each person running it locally gets
  their own barcode lookups, covers, and API rate limits.
- **What blocks other users:**
  1. Adding a disc requires a hand-written entry in `data/overrides.json`
     (clean title + year, plus optional genres, quote, characters, season
     tags). Today that part is done by hand or by an AI assistant.
  2. It requires a terminal and `uv`.
  3. An empty catalog shows "No catalog found" instead of onboarding.

  **Update 2026-11-28 (branch `add-barcodes`):** 1 is solved by the "+ My
  Collection" panel, 2 by the desktop apps (`packaging/`), and 3 by a friendly
  empty start ("Your screening room is empty · + Add your discs").

### Who does what today

| Python pipeline (automatic) | Manual / AI assistant (judgment) |
|---|---|
| Barcode lookup, Wikipedia/Wikidata metadata (cast, characters, director, composer, runtime, rating, box office, release date, synopsis, trailer id), cover scans + cropping + palette, portraits + credits, edition hints, streaming availability | Clean title and *film* year from messy retailer names; curated genres, famous quote, holiday tags, missing character names; checking the right film matched (remakes), covers look right, trailers embed |

No AI runs when the site is used: trivia, graph, almanac and hero
programming are plain JavaScript over the collected data.

### Bring your own AI

The judgment column above is a plain text task (messy product names in, clean
JSON out), so it doesn't have to be done by any particular assistant.
[`ai-curation-prompt.md`](ai-curation-prompt.md) is a model-agnostic prompt
users can paste into whichever AI they prefer (Claude, ChatGPT, Gemini, a local
model) to produce `overrides.json` entries. The maintainer can keep using
Claude Code; everyone else chooses their own model, and no API keys or
AI integration are built into the app.

This also gives option A a usable workflow before any automatic matching
exists: `dvd-lookup` → paste the prompt + titles into an AI → merge the JSON →
`dvd-build`. Planned helper: a `dvd-prompt` command that prints the prompt with
the new discs already filled in. In option B, the "My collection" page could
offer the same thing as a "Copy prompt for your AI" button next to the
automatic matcher, for discs the matcher gets wrong.

## Options considered

| Option | Audience | Effort | Notes |
|---|---|---|---|
| **A. Open-source repo** | Comfortable with a terminal | ~1 day | Ship with empty or sample data, add a `dvd-add <upc>` command with automatic matching + confirmation, setup docs. |
| **B. Local app with "My collection" page** | Most people | ~1 week | One command (or packaged app). Add discs in the browser; Python does lookups behind the scenes. Data stays on the user's machine. |
| **C. Hosted website with accounts** | Anyone, no install | Weeks + running costs | Accounts, database, storage, server. Free barcode API is ~100 lookups/day per address, so a paid plan is needed. Hosting cover scans = redistributing copyrighted art. TMDB's free terms don't cover commercial use. |
| Browser-only (no server) | Anyone | Unknown | Data in the browser. **Unverified:** whether the barcode API and retailer image CDNs allow direct browser requests (CORS). If not, lookups and cover palettes break. Test before considering. |

**Leaning toward B**, built in two steps: first A's automatic matching (the
core problem either way), then the browser page on top.

## Design notes for option B

### Two places, not one "settings page"

- **My collection** (used often): paste box, progress list, match
  confirmation, remove/edit a disc.
- **Settings** (rarely): streaming region + TMDB key, "let phones on my
  Wi-Fi open this" (needed for QR stickers), export/backup, reset.

### Forgiving paste

- Accept any separators (commas, spaces, new lines) and ignore stray characters.
- Validate the UPC-A **check digit** before lookup to flag typos instantly.
- Accept 13-digit **EAN** barcodes (non-US discs). The pipeline currently
  assumes 12-digit UPC-A.
- Skip duplicates and discs already on the shelf.

### Confirm every match

- Show "Is this *Gladiator* (2000)?" with cover, plus "No, search for it".
- Unknown barcodes go to a "couldn't find these, type the title" list,
  never silently dropped.
- Honest progress for large pastes ("17 of 40 · about 3 minutes left");
  anything past the daily barcode limit queues for the next day.
- Replaces the manual `overrides.json` step: strip retailer junk from the
  product name, search Wikipedia/Wikidata by title, let the user confirm.
  Quotes and curated genres become optional (Trivia already adapts when a film
  has no quote).

### Keep samples separate from the user's discs

- "This is a sample shelf" banner while samples are showing.
- On the first real disc, ask "Remove the samples?" Mixing them makes the
  stats, "In your collection" wording and ticket stubs wrong.
- Store samples in their own folder, and user data where app updates can't
  overwrite it.

### Choose public-domain films for the sample shelf

**Done on the `sample-shelf` branch (2026-11-27).** The original 20 films'
retailer cover scans were copyrighted artwork, so they were replaced with 17
public-domain classics using Commons posters tagged public domain (list in the
README). *Nosferatu*, *The Last Man on Earth* and *The Little Shop of Horrors*
were dropped because Commons had no usable public-domain poster.

**Before publishing:** the old cover scans are still in git history (commit
`3393af6` and later). Start the public repository from a fresh history, or
rewrite history to remove the old `site/posters`, rather than pushing this
repository as it is.

### Technical consequence

A paste box means the page must *do* things (call lookups, write files),
which a static page can't. `dvd-serve` would become a small local app server
with a few endpoints, and the pipeline would process one disc at a time
(incremental) instead of rebuilding everything.

## Open questions

- Packaging: `uvx` / pip install, or a double-click desktop app?
- Should "My collection" also allow manual entry for discs with no barcode?
- Privacy before publishing anything: `edition.location`, `acquired` and
  `notes` end up in `site/catalog.js`. A hosted or shared version should strip
  those (or make them opt-in) before the file leaves the owner's machine.
- Should the app *call* an AI directly (user supplies their own API key) or only offer the copy-paste prompt? Copy-paste keeps it model-agnostic and key-free.
