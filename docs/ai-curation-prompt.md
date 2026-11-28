# AI curation prompt: turn barcode lookups into `overrides.json` entries

The pipeline needs a clean `title` and `year` for every disc before it can find
the film on Wikipedia/Wikidata, and the page is nicer with a few hand-curated
extras (genres, a famous quote, holiday tags). This is the one step that takes
judgment rather than code.

This prompt lets you do it with **any AI assistant** (Claude, ChatGPT, Gemini,
a local model…). It is model-agnostic: plain text in, JSON out. Nothing here
needs API keys, and the AI never touches your files or the internet on your
behalf; you paste its answer into `data/overrides.json` yourself.

> **Most people don't need this any more.** The "+ My Collection" panel in the
> catalog finds the film for each barcode and writes `title` and `year` for you;
> its **Copy prompt for your AI** button copies a short version of this prompt
> for one disc it can't identify. Use the full prompt below for curating many
> discs at once, or for the optional extras (genres, quote, holiday tags).

## How to use it

1. Add your UPCs to `data/upcs.txt` and run `uv run dvd-lookup`.
   This fills `data/upc_lookup.json` with the retailer product names.
2. Make the input list: one line per **new** disc, `UPC<TAB>product title`.
   (Planned helper, not built yet: `uv run dvd-prompt` would print the prompt
   below with this list already filled in, ready to paste.)
3. Paste the prompt below into your AI, then your list where it says so.
4. Merge the JSON it returns into `data/overrides.json` (it's one object keyed
   by UPC, the same shape as the existing entries). Read the "Please check"
   list it gives you.
5. Run `uv run dvd-build`. Then skim the result: right film (remakes!), cover,
   trailer.

**Trust, but verify.** Models can misremember quotes and character names. The
prompt tells the model to leave a field out rather than guess, and the pipeline
fetches all the factual data (cast, director, runtime, rating, release date…)
itself from Wikidata. The AI only supplies the title/year used to find the
film, plus optional flavor text, all of which you can edit later.

---

## The prompt

Copy everything inside the box.

````text
You are helping catalog a personal DVD collection. For each disc I give you a
UPC barcode and the product title a retailer database returned. Retailer titles
are messy, e.g. "Paramount - Gladiator [DIGITAL VIDEO DISC]" or
"Peter Jackson s The Lord of the Rings: The Fellowship of the Ring (DVD) [2002]".

Your job: identify the film on each disc and return one JSON object keyed by
UPC, in exactly the format below. A program will use "title" and "year" to look
the film up on Wikipedia and Wikidata, so those two must be right.

OUTPUT FORMAT (one entry per UPC; omit optional keys you are unsure of):

{
  "012345678905": {
    "title": "The Lord of the Rings: The Fellowship of the Ring",
    "year": 2001,
    "genres": ["Fantasy", "Adventure", "Epic"],
    "quote": "You shall not pass!",
    "seasons": ["christmas"],
    "edition": { "label": "Special Extended Edition", "discs": 4 }
  }
}

RULES

title (required)
- The film's common English title as used by English Wikipedia, with normal
  capitalization and punctuation. Restore apostrophes retailers drop
  ("Harry Potter & The Sorcerer s Stone" -> "Harry Potter and the Sorcerer's Stone").
- Remove studio names, "DVD", "Blu-ray", "Widescreen", edition names, years in
  brackets, "NEW", and similar packaging words.

year (required)
- The year the FILM was first released in theaters, NOT the DVD's year.
  Retailer titles often contain the DVD release year or a re-release year
  (e.g. "[2002]" on a 2001 film, "(2018)" on a 2001 film). Ignore those.
- If a title has been remade (The Lion King 1994/2019, The Parent Trap
  1961/1998), use clues in the product title to pick the right one. If you
  cannot tell, pick the most likely one and list the UPC under "Please check".

genres (optional, 1-3 items)
- Use only these names, best fit first: Action, Adventure, Animation, Comedy,
  Crime, Documentary, Drama, Epic, Family, Fantasy, Horror, Musical, Mystery,
  Romance, Sci-Fi, Sports, Teen, Thriller, War, Western.

quote (optional)
- The film's single most famous line, verbatim, without surrounding quotation
  marks. Only include it if you are confident of the exact wording; otherwise
  leave it out. Never invent or paraphrase a line.

seasons (optional)
- Only when the film is strongly associated with a holiday or season. Allowed
  values: "christmas", "halloween", "valentine", "summer". Most films get none.

edition (optional)
- Only facts that appear in the product title itself, never assumptions.
  Allowed keys: "label" (e.g. "Special Collector's Edition", "25th Anniversary
  Edition"), "aspect" ("Widescreen" or "Full Screen"), "discs" (a number),
  "case" (e.g. "Steelbook", "Slipcover"), "extras" (a list, e.g.
  ["Digital code"]), "format" ("DVD", "Blu-ray", "4K UHD", "DVD + Blu-ray").

If the product title is empty or you cannot identify the film at all, do not
guess: leave that UPC out of the JSON and list it under "Please check".

RESPONSE
1. The JSON object, in a single code block, valid JSON (double quotes, no
   comments, no trailing commas).
2. After the code block, a short list headed "Please check" naming any UPC
   where you were unsure of the film, the year, or skipped it, with a
   one-line reason each. Write "Please check: none" if there are none.

MY DISCS (UPC, then the retailer title):
<paste your list here>
````

---

## Notes for maintainers

- The genre list and season ids in the prompt must stay in sync with the site:
  genres are free-form on the site but this list keeps them tidy; season ids
  must match `SETTINGS.seasons` in `site/app.js`.
- Fields the prompt deliberately leaves to the pipeline: cast, characters,
  director, composer, runtime, rating, box office, release date, synopsis,
  trailer. Character-name gaps (`characters`) are best filled by hand after a
  build, because only the build shows which ones Wikidata is missing.
- If a future `dvd-prompt` command is built, it should print this prompt with
  the input list filled from `data/upc_lookup.json` for UPCs that have no
  entry in `data/overrides.json` yet.
