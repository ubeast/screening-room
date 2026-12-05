"""Finding the film on a disc, for the "+ My Collection" panel.

1. Barcode -> shop title, via UPCitemdb (lookup.lookup_upc), saved in
   data/upc_lookup.json like the build does, so a disc is only asked about once.
2. Shop title -> a clean title and a year guess: retailer listings look like
   "Charade (DVD, 1963) [Criterion Collection] Widescreen".
3. Title -> up to MATCH_LIMIT films on Wikipedia, each with director,
   runtime and genres from Wikidata, so you can confirm the right one.
   "No, search for it" runs step 3 alone on a title you type.

Three Wikimedia requests per search (search, film facts, names), however
many candidates: the panel waits on these while you watch.
"""

import re
import threading
import time
from typing import Any

import httpx

from screening_room import config, edition, enrich, lookup, net

Candidate = dict[str, Any]

# "(1963 film)", "(film)", "(American film)": Wikipedia's disambiguation suffix.
_PAGE_SUFFIX = re.compile(r"\s*\((?:[^()]*\bfilm)\)$", re.IGNORECASE)
_BRACKETS = re.compile(r"\([^()]*\)|\[[^\[\]]*\]|\{[^{}]*\}")
_YEAR = re.compile(r"\b(1[89]\d{2}|20\d{2})\b")
# "Paramount - Gladiator": a studio name, then a dash, at the start.
_STUDIO = re.compile(r"^\s*(?:" + "|".join(map(re.escape, config.SHOP_TITLE_STUDIOS)) + r")\s+-\s+", re.IGNORECASE)
_NOISE = re.compile(r"\b(?:" + "|".join(config.SHOP_TITLE_NOISE) + r")\b", re.IGNORECASE)

_NOT_FILM = re.compile(r"\b(?:" + "|".join(map(re.escape, config.MATCH_NOT_FILM_WORDS)) + r")\b", re.IGNORECASE)

# UPCitemdb's free tier allows ~6 lookups a minute. The panel looks discs up
# one after another; this keeps the server from asking faster than that.
_UPC_LOCK = threading.Lock()
_last_upc_request = 0.0


def clean_title(shop_title: str) -> tuple[str, int | None]:
    """A searchable film title and a year guess from a retailer listing."""
    years = [int(y) for y in _YEAR.findall(shop_title)]
    text = _BRACKETS.sub(" ", shop_title)
    # Edition words ("Widescreen", "Special Collector's Edition", "2-Disc")
    # use edition.py's own patterns, so both stay in step.
    for pattern, _field, _value in edition._RULES:
        text = re.sub(pattern, " ", text, flags=re.IGNORECASE)
    text = _NOISE.sub(" ", text)
    text = _YEAR.sub(" ", text)
    text = _STUDIO.sub(" ", text)
    text = re.sub(r"\s+", " ", text).strip(" -:,/|")
    return text, (years[0] if years else None)


def _film_year(description: str, claims: dict[str, Any]) -> int | None:
    if m := _YEAR.search(description):
        return int(m.group(1))
    if released := enrich.release_date(claims):
        return int(released[:4])
    return None


def search_films(client: httpx.Client, title: str, year: int | None = None) -> list[Candidate]:
    """Films on Wikipedia matching a title (and year, if given), best first."""
    query = f"{title} {year} film" if year else f"{title} film"
    data = net.get_json(client, config.WIKIPEDIA_API_URL, params={
        "action": "query", "format": "json", "formatversion": "2",
        "generator": "search", "gsrsearch": query, "gsrnamespace": "0",
        "gsrlimit": str(config.MATCH_SEARCH_POOL),
        "prop": "description|pageprops|pageimages", "ppprop": "wikibase_item",
        # pilicense=any: film posters are non-free images, left out by default.
        "piprop": "thumbnail", "pithumbsize": str(config.MATCH_THUMB_PX), "pilicense": "any",
    })
    pages = sorted(data.get("query", {}).get("pages", []), key=lambda p: p.get("index", 0))
    films: list[dict[str, Any]] = []
    for page in pages:
        desc = page.get("description", "")
        qid = page.get("pageprops", {}).get("wikibase_item")
        ok = enrich.description_matches(desc, year) if year else "film" in desc.lower()
        ok = ok and not _NOT_FILM.search(desc)
        if ok and enrich.is_qid(qid):
            films.append({"page": page, "qid": qid, "description": desc})
        if len(films) == config.MATCH_LIMIT:
            break
    if not films:
        return []

    entities = net.get_json(client, config.WIKIDATA_API_URL, params={
        "action": "wbgetentities", "ids": "|".join(f["qid"] for f in films),
        "props": "claims", "format": "json",
    }).get("entities", {})
    facts: list[tuple[dict[str, Any], dict[str, Any]]] = []
    wanted: set[str] = set()
    for f in films:
        claims = entities.get(f["qid"], {}).get("claims", {})
        facts.append((f, claims))
        for prop in (enrich.P_DIRECTOR, enrich.P_GENRE):
            wanted |= {v["id"] for v in enrich.claim_values(claims, prop) if enrich.is_qid(v.get("id"))}
    labels = enrich.wikidata_labels(client, sorted(wanted)) if wanted else {}

    out: list[Candidate] = []
    for f, claims in facts:
        def names(prop: str, n: int, claims: dict[str, Any] = claims) -> list[str]:
            ids = [v["id"] for v in enrich.claim_values(claims, prop)][:n]
            return [labels[q] for q in ids if labels.get(q)]
        duration = enrich.claim_values(claims, enrich.P_DURATION)
        thumb = f["page"].get("thumbnail", {}).get("source", "")
        out.append({
            "title": _PAGE_SUFFIX.sub("", f["page"]["title"]),
            "year": _film_year(f["description"], claims),
            "description": f["description"],
            "director": names(enrich.P_DIRECTOR, 2),
            "runtime": int(float(duration[0]["amount"])) if duration else None,
            "genres": names(enrich.P_GENRE, config.GENRE_LIMIT),
            "thumb": thumb if thumb and httpx.URL(thumb).host in config.THUMB_HOSTS else "",
            "wikipedia": config.WIKIPEDIA_PAGE_URL + f["page"]["title"].replace(" ", "_"),
        })
    # A film without a year can't be added (the build needs one). With a year
    # given, Wikidata's year must agree too: a description may not say it.
    return [c for c in out if c["year"] and (not year or abs(c["year"] - year) <= config.YEAR_TOLERANCE)]


def shop_title(client: httpx.Client, upc: str) -> str | None:
    """The retailer's name for a barcode, asking UPCitemdb only if not saved."""
    global _last_upc_request
    cache = lookup.load_cache()
    if cache.get(upc):
        return str(cache[upc].get("title") or "") or None
    with _UPC_LOCK:
        wait = _last_upc_request + config.UPC_REQUEST_DELAY_S - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        try:
            result = lookup.lookup_upc(client, upc)
        finally:
            _last_upc_request = time.monotonic()
        lookup.save_result(upc, result)
    return (str(result.get("title") or "") or None) if result else None


def match_barcode(client: httpx.Client, upc: str) -> dict[str, Any]:
    """Everything the panel needs to ask "Is this <film>?" for one barcode.

    With the barcode database's daily limit used up, `limit` is true and the
    panel asks for the title instead: the disc can still be added.
    """
    try:
        shop = shop_title(client, upc)
    except lookup.DailyLimit:
        return {"upc": upc, "shop_title": None, "guess": None, "candidates": [], "limit": True}
    if not shop:
        return {"upc": upc, "shop_title": None, "guess": None, "candidates": []}
    title, year = clean_title(shop)
    candidates = search_films(client, title, year) if title else []
    if not candidates and year and title:
        # The year in a listing is often the DVD's release, not the film's.
        candidates = search_films(client, title)
    return {"upc": upc, "shop_title": shop, "guess": {"title": title, "year": year}, "candidates": candidates}
