"""Step 2: enrich each disc with poster art, trailer, and film metadata.

Sources (all free, no API key):
  * Wikipedia REST summary -> poster image, synopsis, Wikidata item id.
  * Wikidata entity        -> director, cast, genres, runtime, MPA rating,
                              box office, IMDb id, official YouTube trailer id.
  * iTunes Search API      -> fallback trailer (.m4v) when Wikidata has no
                              YouTube id. (Its catalog search skips most
                              big-studio films, hence fallback only.)

Writes data/catalog.json (this step's file only), then refreshes
site/catalog.js via site_data.publish().

Fetched results are saved per film in data/enrich_cache.json, keyed by the
title + year in overrides.json, so a build only goes online for films that
are new or whose title/year changed. Every other override field is applied
after the cache, so editing a quote or genre never needs a refetch.
`--refresh` ignores the saved results and fetches everything again.
"""

import argparse
import json
import re
import time
import unicodedata
from collections.abc import Callable
from typing import Any
from urllib.parse import quote

import httpx

from screening_room import config, edition, files, net, site_data
from screening_room.lookup import load_upcs

Movie = dict[str, Any]

# Wikidata property ids we read. Kept here so the meaning is obvious.
P_DIRECTOR = "P57"
P_CAST = "P161"
P_GENRE = "P136"
P_DURATION = "P2047"
P_MPA_RATING = "P1657"
P_YOUTUBE = "P1651"
P_IMDB = "P345"
P_BOX_OFFICE = "P2142"
P_COMPOSER = "P86"
P_VOICE_ACTOR = "P725"        # animated films list their cast here
P_PUBLICATION_DATE = "P577"   # release dates, one per country/festival
Q_PLACE_OF_PUBLICATION = "P291"
Q_CHARACTER_ROLE = "P453"     # qualifier: character played (an item)
Q_CHARACTER_NAME = "P4633"    # qualifier: character played (free text)

# A 4-digit year in a Wikipedia short description ("1994 film by ...").
DESCRIPTION_YEAR = re.compile(r"\b(1[89]\d{2}|20\d{2})\b")
# A Wikidata item id ("Q51511"). People's ids become file names
# (site/people/<id>.jpg) and HTML attributes, so anything else is dropped
# rather than trusted, however unlikely from Wikidata itself.
QID = re.compile(r"Q[1-9]\d*")


def is_qid(value: Any) -> bool:
    return isinstance(value, str) and QID.fullmatch(value) is not None


# ---------------------------------------------------------------- helpers ---

def normalize(title: str) -> str:
    """Lowercase, strip accents/punctuation/leading article for fuzzy matching."""
    t = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    t = re.sub(r"\(.*?\)", "", t.lower()).replace("&", "and")
    t = re.sub(r"[^a-z0-9 ]", "", t)
    t = re.sub(r"^(the|a|an) ", "", t.strip())
    return re.sub(r"\s+", " ", t).strip()


def claim_values(claims: dict[str, Any], prop: str) -> list[Any]:
    """Pull raw datavalues for a property, preferring 'preferred'-rank claims."""
    stmts = claims.get(prop, [])
    preferred = [s for s in stmts if s.get("rank") == "preferred"]
    out: list[Any] = []
    for s in preferred or stmts:
        if s.get("rank") == "deprecated":
            continue
        val = s["mainsnak"].get("datavalue", {}).get("value")
        if val is not None:
            out.append(val)
    return out


# ---------------------------------------------------------------- sources ---

def description_matches(description: str, year: int) -> bool:
    """Is this Wikipedia short description about a film from about `year`?

    "1994 film by Frank Darabont" matches 1994 (± YEAR_TOLERANCE). A film
    description without a year is accepted; a different year is not, which
    stops a bare-title lookup landing on a remake or a same-named film.
    """
    desc = description.lower()
    if "film" not in desc:
        return False
    m = DESCRIPTION_YEAR.search(desc)
    return m is None or abs(int(m.group(1)) - year) <= config.YEAR_TOLERANCE


def wiki_summary(client: httpx.Client, title: str, year: int) -> dict[str, Any] | None:
    """Wikipedia page summary; tries '(YEAR film)' first to dodge disambiguation.

    A 404 means "no such page, try the next name". Throttling and timeouts
    are retried inside net.get and raise if they never clear, instead of
    being mistaken for "not found" (which used to drop all of a film's data
    without a word).
    """
    for page in (f"{title} ({year} film)", f"{title} (film)", title):
        url = config.WIKIPEDIA_SUMMARY_URL + quote(page.replace(" ", "_"), safe="")
        resp = net.get(client, url)
        if resp.status_code == 200:
            data: dict[str, Any] = resp.json()
            if data.get("type") == "standard" and description_matches(data.get("description", ""), year):
                return data
    return None


def release_date(claims: dict[str, Any]) -> str | None:
    """ISO release date ("1990-11-16"), preferring the configured country.

    A country often has several dates: a premiere, the wide release a few
    days or weeks later, and re-releases years later (e.g. a 3D re-issue).
    Taking the *latest date within the first year* skips the premiere and
    the re-releases, landing on the wide release. Falls back to the same rule
    over all countries when none is tagged with ours. Override with
    `released` in overrides.json if it still picks wrong.
    """
    local: list[str] = []
    every: list[str] = []
    for st in claims.get(P_PUBLICATION_DATE, []):
        if st.get("rank") == "deprecated":
            continue
        val = st["mainsnak"].get("datavalue", {}).get("value", {})
        m = re.match(r"\+(\d{4}-\d{2}-\d{2})", val.get("time", ""))
        if not m or val.get("precision", 0) < config.WIKIDATA_DAY_PRECISION:
            continue
        every.append(m.group(1))
        places = {q.get("datavalue", {}).get("value", {}).get("id")
                  for q in st.get("qualifiers", {}).get(Q_PLACE_OF_PUBLICATION, [])}
        if config.RELEASE_COUNTRY_QID in places:
            local.append(m.group(1))
    dates = local or every
    if not dates:
        return None
    first_year = min(dates)[:4]
    return max(d for d in dates if d.startswith(first_year))


def wikidata_entity(client: httpx.Client, qid: str) -> dict[str, Any]:
    data = net.get_json(client, config.WIKIDATA_ENTITY_URL.format(qid=qid))
    entity: dict[str, Any] = data["entities"][qid]
    return entity


def cast_statements(claims: dict[str, Any]) -> list[dict[str, str | None]]:
    """Billing-ordered cast with the character each person plays.

    Live-action casts are under P161; voice casts (Pixar, DreamWorks, Disney)
    under P725. Both carry the character as a qualifier: either an item
    (P453, resolved to a label later) or plain text (P4633).
    """
    out: list[dict[str, str | None]] = []
    seen: set[str] = set()
    for prop in (P_CAST, P_VOICE_ACTOR):
        for st in claims.get(prop, []):
            if st.get("rank") == "deprecated":
                continue
            person = st["mainsnak"].get("datavalue", {}).get("value", {}).get("id")
            if not person or person in seen:
                continue
            seen.add(person)
            quals = st.get("qualifiers", {})
            role_item = next((q["datavalue"]["value"]["id"] for q in quals.get(Q_CHARACTER_ROLE, [])
                              if "datavalue" in q), None)
            role_text = next((q["datavalue"]["value"] for q in quals.get(Q_CHARACTER_NAME, [])
                              if "datavalue" in q), None)
            out.append({"person": person, "role_item": role_item, "role_text": role_text})
    # Wikidata's statement order is NOT billing order; main() re-sorts using
    # the Wikipedia infobox and only then trims to CAST_LIMIT.
    return out


def wiki_starring(client: httpx.Client, page: str) -> list[str]:
    """Billing-ordered 'Starring' names from the film's Wikipedia infobox.

    Returns normalized names, including both the link target and the display
    text of `[[Target|Shown]]` so either can match the Wikidata label.
    """
    data = net.get_json(client, config.WIKIPEDIA_API_URL, params={
        "action": "parse", "page": page, "prop": "wikitext", "section": 0,
        "format": "json", "redirects": 1,
    })
    text = data.get("parse", {}).get("wikitext", {}).get("*", "")
    m = re.search(r"\|\s*starring\s*=(.*?)(?:\n\s*\|\s*\w+\s*=|\n}})", text, re.DOTALL)
    if not m:
        return []
    names: list[str] = []
    for line in re.split(r"\n|<br\s*/?>|\{\{!}}", m.group(1)):
        for target, shown in re.findall(r"\[\[([^\]|]+)(?:\|([^\]]+))?]]", line) or []:
            names += [normalize_name(target), normalize_name(shown)] if shown else [normalize_name(target)]
        plain = re.sub(r"\{\{[^}]*}}|\[\[[^\]]*]]|<[^>]+>|^[*\s]+", "", line).strip()
        if plain and names[-1:] != [normalize_name(plain)]:
            names.append(normalize_name(plain))
    return [n for n in names if n]


def normalize_name(name: str) -> str:
    n = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    n = re.sub(r"\(.*?\)", "", n)
    return re.sub(r"[^a-z ]", "", n).strip()


def wikidata_labels(client: httpx.Client, qids: list[str]) -> dict[str, str]:
    """Resolve item ids to English labels, WIKIDATA_BATCH at a time."""
    labels: dict[str, str] = {}
    step = config.WIKIDATA_BATCH
    for i in range(0, len(qids), step):
        data = net.get_json(client, config.WIKIDATA_API_URL, params={
            "action": "wbgetentities", "ids": "|".join(qids[i:i + step]),
            # Wikidata increasingly stores personal names only as a language-
            # neutral "mul" label (e.g. Christopher Nolan), so ask for both.
            "props": "labels", "languages": "en|mul", "format": "json",
        })
        for qid, ent in data.get("entities", {}).items():
            lab = ent.get("labels", {})
            labels[qid] = (lab.get("en") or lab.get("mul") or {}).get("value", "")
    return labels


def itunes_trailer(client: httpx.Client, title: str, year: int) -> str | None:
    """Return an iTunes trailer preview URL for an exact title+year match."""
    want = normalize(title)
    try:
        resp = net.get(client, config.ITUNES_API_URL,
                        params={"term": title, "country": config.ITUNES_COUNTRY, "limit": 50})
    except net.FetchError:
        return None  # only a fallback trailer; not worth failing the film over
    if resp.status_code != 200:
        return None
    for r in resp.json().get("results", []):
        if r.get("kind") != "feature-movie":
            continue
        got_year = int(r.get("releaseDate", "0")[:4] or 0)
        if normalize(r.get("trackName", "")) == want and abs(got_year - year) <= 1:
            return r.get("previewUrl")
    return None


# ---------------------------------------------------------------- builder ---

def build_record(client: httpx.Client, upc: str, base: dict[str, Any],
                 upc_hit: dict[str, Any] | None) -> tuple[Movie, dict[str, Any]]:
    """Return the movie record plus item ids whose labels still need resolving.

    `pending["_warnings"]` collects anything a person should double-check
    (no Wikipedia match, a year that disagrees with overrides.json).
    """
    title: str = base["title"]
    year: int = base["year"]
    movie: Movie = {"upc": upc, "title": title, "year": year}
    warnings: list[str] = []
    pending: dict[str, Any] = {"_warnings": warnings}

    wk = wiki_summary(client, title, year)
    if not wk:
        warnings.append(f"no Wikipedia film page for {title!r} ({year}); check the title/year in overrides.json")
    if wk:
        img = (wk.get("originalimage") or wk.get("thumbnail") or {}).get("source")
        movie["poster_wiki"] = img
        movie["synopsis"] = wk.get("extract")
        movie["wikipedia"] = wk.get("content_urls", {}).get("desktop", {}).get("page")
        pending["_starring"] = wiki_starring(client, wk.get("title", title))
        if qid := wk.get("wikibase_item"):
            claims = wikidata_entity(client, qid).get("claims", {})
            def ids(prop: str, n: int = 99) -> list[str]:
                return [v["id"] for v in claim_values(claims, prop)][:n]
            cast = cast_statements(claims)
            pending |= {
                "director": ids(P_DIRECTOR),
                "cast": [c["person"] for c in cast],
                "roles": [c["role_item"] for c in cast if c["role_item"]],
                "_cast": cast,
                "genres": ids(P_GENRE, config.GENRE_LIMIT),
                "composer": ids(P_COMPOSER, 1),
                "rating": ids(P_MPA_RATING, 1),
            }
            if dur := claim_values(claims, P_DURATION):
                movie["runtime"] = int(float(dur[0]["amount"]))
            if yt := claim_values(claims, P_YOUTUBE):
                movie["youtube"] = yt[0]
            if imdb := claim_values(claims, P_IMDB):
                movie["imdb"] = f"https://www.imdb.com/title/{imdb[0]}/"
            if released := release_date(claims):
                movie["released"] = released
                if abs(int(released[:4]) - year) > config.YEAR_TOLERANCE:
                    warnings.append(f"Wikidata says {released[:4]}, overrides.json says {year}: "
                                    f"is {wk.get('title')!r} the right film?")
            if box := claim_values(claims, P_BOX_OFFICE):
                # Several figures exist (domestic/worldwide); the largest is worldwide.
                movie["box_office"] = max(int(float(b["amount"])) for b in box)

    if not movie.get("youtube"):
        movie["trailer_mp4"] = itunes_trailer(client, title, year)

    if upc_hit:  # last-resort fallbacks from the barcode database
        movie.setdefault("synopsis", upc_hit.get("description"))

    movie["youtube_search"] = (
        "https://www.youtube.com/results?search_query="
        + quote(f"{title} {year} official trailer")
    )
    return movie, pending


def clean_character(label: str | None) -> str | None:
    """'Ellis Boyd "Red" Redding (character)' -> 'Ellis Boyd "Red" Redding'."""
    if not label:
        return None
    return re.sub(r"\s*\((character|fictional character)[^)]*\)$", "", label).strip() or None


# MPA rating items on Wikidata are labelled e.g. "R (MPA rating)"; we want "R".
def clean_rating(label: str) -> str:
    return label.split(" (")[0].replace("Rated ", "").strip()


def billing_rank(c: dict[str, Any], starring: list[str], name: Callable[[str | None], str]) -> tuple[int, int]:
    """Sort key for a cast entry: infobox "Starring" order, then known roles."""
    n = normalize_name(name(c["person"]))
    if n in starring:
        return (0, starring.index(n))
    return (1 if (c["role_item"] or c["role_text"]) else 2, 0)


def override_problem(base: dict[str, Any]) -> str | None:
    """Why an overrides.json entry can't be used, or None if it's fine.

    A quoted year ("1994") used to crash the build with a TypeError deep in
    the Wikipedia matching, and reached the page as text (trivia then
    offered years like "19941"). Say what's wrong instead.
    """
    title, year = base.get("title"), base.get("year")
    if not isinstance(title, str) or not title.strip():
        return 'needs a "title"'
    if isinstance(year, bool) or not isinstance(year, int):
        return f'needs "year" as a plain number, e.g. 1994 (got {year!r})'
    return None


def cache_key(base: dict[str, Any]) -> str:
    """What a saved film record depends on: its override title and year."""
    return f"{base['title']}|{base['year']}"


def load_enrich_cache(refresh: bool) -> dict[str, Any]:
    """Saved per-film results + labels, or an empty cache (refresh / new version)."""
    empty: dict[str, Any] = {"version": config.ENRICH_CACHE_VERSION, "films": {}, "labels": {}}
    if refresh or not config.ENRICH_CACHE_FILE.exists():
        return empty
    cache: dict[str, Any] = files.read_json(config.ENRICH_CACHE_FILE, {})
    return cache if cache.get("version") == config.ENRICH_CACHE_VERSION else empty


def main(refresh: bool = False) -> None:
    overrides: dict[str, Any] = files.read_json(config.OVERRIDES_FILE, {})
    upc_cache: dict[str, Any] = files.read_json(config.UPC_CACHE_FILE, {})
    cache = load_enrich_cache(refresh)
    records: list[tuple[Movie, dict[str, Any], dict[str, Any]]] = []
    fetched = 0

    with httpx.Client(timeout=config.HTTP_TIMEOUT_S, follow_redirects=True,
                      headers={"User-Agent": config.USER_AGENT}) as client:
        for upc in load_upcs():
            base = overrides.get(upc)
            if not base:
                print(f"  {upc}: no entry in overrides.json, skipping")
                continue
            if problem := override_problem(base):
                print(f"  {upc}: overrides.json {problem}, skipping")
                continue
            saved = cache["films"].get(upc)
            if saved and saved["key"] == cache_key(base):
                movie, pending = saved["movie"], saved["pending"]
            else:
                try:
                    movie, pending = build_record(client, upc, base, upc_cache.get(upc))
                except net.FetchError as exc:
                    # Stop rather than publish a catalog with this film's data
                    # missing. Films fetched so far are saved, so a re-run
                    # picks up where this one stopped.
                    raise SystemExit(f"  Couldn't fetch {base['title']!r}: {exc}\n"
                                     "  Nothing was changed. Try again later.") from None
                cache["films"][upc] = {"key": cache_key(base), "movie": movie, "pending": pending}
                # Save as we go so an interrupted build keeps what it fetched.
                files.write_json(config.ENRICH_CACHE_FILE, cache, indent=None)
                fetched += 1
                time.sleep(config.WIKI_REQUEST_DELAY_S)
            # Copies: the steps below add fields, and the cache must stay raw.
            records.append((json.loads(json.dumps(movie)), pending, base))

        all_ids = sorted({q for _, p, _ in records for k, lst in p.items()
                          if not k.startswith("_") for q in lst if is_qid(q)})
        labels: dict[str, str] = cache["labels"]
        if missing := [q for q in all_ids if q not in labels]:
            labels.update(wikidata_labels(client, missing))
            files.write_json(config.ENRICH_CACHE_FILE, cache, indent=None)
    print(f"  fetched {fetched} film(s), reused {len(records) - fetched} saved")

    catalog: list[Movie] = []
    warnings: list[str] = []
    for movie, pending, base in records:
        def name(q: str | None) -> str:
            # No label for a malformed id, so it drops out of directors/cast.
            return labels.get(q, "") if is_qid(q) else ""
        # Structured people (stable Wikidata ids) power the people index,
        # portraits and the actor/director filters on the site.
        movie["directors"] = [{"id": q, "name": name(q)} for q in pending.get("director", []) if name(q)]
        movie["director"] = ", ".join(d["name"] for d in movie["directors"]) or None
        # Billing order: infobox "Starring" rank first, then people we at
        # least know a character for, then everyone else (stable sort).
        starring: list[str] = pending.get("_starring", [])
        ordered = sorted((c for c in pending.get("_cast", []) if name(c["person"])),
                         key=lambda c, st=starring, nm=name: billing_rank(c, st, nm))
        movie["cast"] = [
            {"id": c["person"], "name": name(c["person"]),
             "character": clean_character(name(c["role_item"]) if c["role_item"] else c["role_text"])}
            for c in ordered[: config.CAST_LIMIT]
        ]
        movie["genres"] = [n.replace(" film", "").title() for n in map(name, pending.get("genres", [])) if n]
        movie["composer"] = next(iter(map(name, pending.get("composer", []))), None)
        movie["rating"] = next((clean_rating(name(q)) for q in pending.get("rating", [])), None)
        # Hand-filled character names, keyed by actor name (Wikidata gaps).
        for member in movie["cast"]:
            if fix := base.get("characters", {}).get(member["name"]):
                member["character"] = fix
        # Manual overrides always win (fix a bad trailer id, poster, etc.).
        movie.update({k: v for k, v in base.items() if k not in ("title", "year", "characters", "edition")})
        # Your physical copy: retailer-title hints + the `edition` override.
        movie["edition"] = edition.build((upc_cache.get(movie["upc"]) or {}).get("title"), base.get("edition"))
        flags = "".join(ch if movie.get(k) else "·" for ch, k in
                        (("W", "wikipedia"), ("Y", "youtube"), ("D", "director"), ("R", "rating")))
        print(f"  [{flags}] {movie['title']} ({movie['year']})")
        warnings += [f"{movie['title']} ({movie['upc']}): {w}" for w in pending.get("_warnings", [])]
        catalog.append(movie)

    files.write_json(config.CATALOG_FILE, catalog)
    print(f"  data/catalog.json: {len(catalog)} films  (flags: W=Wikipedia Y=YouTube D=director R=rating)")
    if warnings:
        print(f"  ! {len(warnings)} thing(s) to check:")
        for w in warnings:
            print(f"    - {w}")
    site_data.publish()


def cli() -> None:
    """`dvd-enrich [--refresh]`."""
    parser = argparse.ArgumentParser(prog="dvd-enrich", description="Fetch film metadata (step 2).")
    parser.add_argument("--refresh", action="store_true", help="ignore saved results and fetch every film again")
    main(refresh=parser.parse_args().refresh)


if __name__ == "__main__":
    cli()
