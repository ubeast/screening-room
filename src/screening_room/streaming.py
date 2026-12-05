"""Step 5 (optional): where can each film be watched *without* the disc?

Source: TMDB's watch-provider data, which TMDB licenses from JustWatch. For
every film we resolve a TMDB id (via its IMDb id, falling back to a title +
year search), then read the providers for STREAMING_REGION, bucketed as:

    free          no account, no payment
    ads           free with ads (Tubi, Pluto TV, ...)
    library       free with a library card (Kanopy, Hoopla; see config)
    subscription  included with a paid service
    rent / buy    pay per film

Availability changes weekly, so this step writes its own file
(site/streaming.js) and can be re-run alone: `uv run dvd-streaming`, which
checks every film again. Inside a full build (the panel's rebuild after
adding a disc), a film checked less than STREAMING_MAX_AGE_DAYS ago keeps
its result, so adding one disc doesn't re-ask TMDB about the whole shelf.
The page shows the date of the oldest check, and the TMDB/JustWatch credit
both services require.

One film's trouble never stops the step (it used to: a TMDB id that had
gone, saved in tmdb_ids.json, failed every rebuild after it). A film that
can't be checked keeps its last result; after STREAMING_MAX_FAILURES in a
row (TMDB is probably down) the rest keep theirs too.

Requires a free TMDB API key in .env (see .env.example). Either the v3
"API Key" or the v4 "API Read Access Token" works. Without one, the step
prints how to get one and exits cleanly; the site hides the feature.

TMDB does not provide direct deep links into each service, only a per-film
"where to watch" page; that's what the site links to.

Key safety: a v3 key has to travel in the URL (`?api_key=`), and httpx puts
the full URL in its error messages. All requests go through net.get, whose
errors show `api_key=***` instead, so a failure can't print your key.
"""

import datetime as dt
import json
import time
from typing import Any

import httpx

from screening_room import config, files, net

Provider = dict[str, Any]
BUCKETS: tuple[str, ...] = ("free", "ads", "library", "subscription", "rent", "buy")
# How site/streaming.js assigns its data (also read back by previous_results).
STREAMING_PREFIX: str = "window.STREAMING = "


def make_client() -> httpx.Client:
    """TMDB client authenticated with whichever kind of key the user has."""
    key = config.TMDB_API_KEY
    headers = {"Accept": "application/json"}
    params: dict[str, str] = {}
    if key.startswith("eyJ"):        # v4 read-access token (a JWT)
        headers["Authorization"] = f"Bearer {key}"
    else:                            # v3 API key
        params["api_key"] = key
    return httpx.Client(base_url=config.TMDB_API_URL, headers=headers, params=params,
                        timeout=config.HTTP_TIMEOUT_S, follow_redirects=True)


def tmdb_get(client: httpx.Client, path: str, **params: Any) -> dict[str, Any]:
    """GET with polite pacing; retries and key-free errors come from net.get."""
    time.sleep(config.TMDB_REQUEST_DELAY_S)
    resp = net.get(client, path, params=params)
    if resp.status_code == 401:
        raise SystemExit("TMDB rejected the key in .env (401). Check TMDB_API_KEY.")
    # Path only in these messages: the full URL could carry the v3 key.
    if resp.status_code in config.HTTP_NOT_FOUND_STATUSES:
        raise net.NotFound(f"TMDB has no {path} (HTTP {resp.status_code})")
    if resp.status_code != 200:
        raise net.FetchError(f"TMDB answered HTTP {resp.status_code} for {path}")
    data: dict[str, Any] = resp.json()
    return data


def resolve_tmdb_id(client: httpx.Client, film: dict[str, Any]) -> int | None:
    """IMDb id is exact; title + year search is the fallback."""
    imdb = (film.get("imdb") or "").rstrip("/").rsplit("/", 1)[-1]
    if imdb.startswith("tt"):
        hits = tmdb_get(client, f"/find/{imdb}", external_source="imdb_id").get("movie_results", [])
        if hits:
            return int(hits[0]["id"])
    hits = tmdb_get(client, "/search/movie", query=film["title"], year=film["year"]).get("results", [])
    return int(hits[0]["id"]) if hits else None


def download_logo(path: str | None, provider_id: int) -> str | None:
    """Cache a provider logo locally so the page keeps working offline.

    Uses its own keyless client: logos live on TMDB's public image CDN, so
    there's no reason to send the API key there.
    """
    if not path:
        return None
    config.PROVIDER_LOGO_DIR.mkdir(parents=True, exist_ok=True)
    dest = config.PROVIDER_LOGO_DIR / f"{provider_id}.jpg"
    if not dest.exists():
        with httpx.Client(timeout=config.HTTP_TIMEOUT_S, follow_redirects=True) as client:
            raw = net.fetch_bytes(client, config.TMDB_LOGO_URL + path)
        if not raw:
            return None
        files.write_bytes(dest, raw)
    return f"providers/{dest.name}"


def bucket_providers(region: dict[str, Any]) -> dict[str, list[Provider]]:
    """Map TMDB's categories onto ours, pulling library services out."""
    source = {"free": "free", "ads": "ads", "subscription": "flatrate", "rent": "rent", "buy": "buy"}
    out: dict[str, list[Provider]] = {b: [] for b in BUCKETS}
    seen: set[int] = set()
    for bucket, tmdb_key in source.items():
        for p in sorted(region.get(tmdb_key, []), key=lambda p: p.get("display_priority", 99)):
            pid = int(p["provider_id"])
            name = p["provider_name"]
            target = "library" if name in config.LIBRARY_PROVIDERS and bucket in ("free", "subscription") else bucket
            key = pid * 10 + BUCKETS.index(target)   # same service may rent AND sell
            if key in seen:
                continue
            seen.add(key)
            out[target].append({"id": pid, "name": name, "logo": download_logo(p.get("logo_path"), pid)})
    return {k: v for k, v in out.items() if v}


def film_key(film: dict[str, Any]) -> str:
    """What a saved TMDB id was found for. A disc re-added as a different
    film (a wrong match corrected) gets a new id instead of the old film's."""
    return f"{film['title']} ({film['year']})"


def previous_results() -> dict[str, Any]:
    """The films in the last streaming.js, to keep when a check fails."""
    if not config.STREAMING_DATA_FILE.exists():
        return {}
    text = files.read_text(config.STREAMING_DATA_FILE)
    _, _, payload = text.partition(STREAMING_PREFIX)
    try:
        data = json.loads(payload.strip().removesuffix(";"))
    except ValueError:
        return {}
    films = data.get("films", {}) if isinstance(data, dict) else {}
    return films if isinstance(films, dict) else {}


def check_film(client: httpx.Client, film: dict[str, Any], ids: dict[str, Any]) -> dict[str, Any] | None:
    """One film's providers (None if TMDB doesn't know it). Updates `ids`."""
    upc, key = film["upc"], film_key(film)
    saved = ids.get(upc)
    if not isinstance(saved, dict) or saved.get("film") != key:
        if (tid := resolve_tmdb_id(client, film)) is None:
            ids.pop(upc, None)
            return None
        saved = ids[upc] = {"id": tid, "film": key}
        files.write_json(config.TMDB_ID_CACHE_FILE, ids)   # as we go: an interruption keeps it
    try:
        data = tmdb_get(client, f"/movie/{saved['id']}/watch/providers")
    except net.NotFound:
        # TMDB removed or merged that entry: forget it, find it again next run.
        ids.pop(upc, None)
        files.write_json(config.TMDB_ID_CACHE_FILE, ids)
        raise
    region = data.get("results", {}).get(config.STREAMING_REGION, {})
    buckets = bucket_providers(region)
    return {"tmdb": saved["id"], "link": region.get("link"), "checked": dt.date.today().isoformat(), **buckets}


def main(refresh: bool = True) -> None:
    """Check where each film streams. refresh=False (inside a full build)
    keeps results younger than STREAMING_MAX_AGE_DAYS."""
    if not config.TMDB_API_KEY:
        print("  Skipped: no TMDB_API_KEY in .env. Get a free key at "
              "https://www.themoviedb.org/settings/api and see .env.example.")
        return
    catalog: list[dict[str, Any]] = files.read_json(config.CATALOG_FILE, [])
    # Older files map barcode -> bare id, without the film it was found for;
    # those are looked up once more.
    ids: dict[str, Any] = {u: v for u, v in files.read_json(config.TMDB_ID_CACHE_FILE, {}).items()
                           if isinstance(v, dict)}
    old = previous_results()
    today = dt.date.today()
    films: dict[str, Any] = {}
    failures = 0

    with make_client() as client:
        for film in catalog:
            upc, title = film["upc"], film["title"]
            prev = old.get(upc)
            fresh = (isinstance(prev, dict) and prev.get("checked")
                     and isinstance(ids.get(upc), dict) and ids[upc].get("film") == film_key(film)
                     and (today - dt.date.fromisoformat(prev["checked"])).days < config.STREAMING_MAX_AGE_DAYS)
            if fresh and not refresh:
                films[upc] = prev
                continue
            if failures >= config.STREAMING_MAX_FAILURES:
                if prev:
                    films[upc] = prev
                continue
            try:
                result = check_film(client, film, ids)
            except net.FetchError as exc:
                if not isinstance(exc, net.NotFound):
                    failures += 1
                print(f"  !  {title}: couldn't check ({exc}); kept the last result")
                if prev and not isinstance(exc, net.NotFound):
                    films[upc] = prev
                continue
            failures = 0
            if result is None:
                print(f"  ?  {title}: not found on TMDB")
                continue
            films[upc] = result
            free = [p["name"] for b in ("free", "ads", "library") for p in result.get(b, [])]
            print(f"  {'FREE' if free else '    '}  {title}{': ' + ', '.join(free) if free else ''}")
    if failures >= config.STREAMING_MAX_FAILURES:
        print("  ! TMDB kept failing; the remaining films keep their last results. Try `uv run dvd-streaming` later.")

    files.write_json(config.TMDB_ID_CACHE_FILE, ids)
    dates = [f["checked"] for f in films.values() if f.get("checked")]
    payload = {
        # The page shows one "Checked" date (the locked film page): the oldest.
        "checked": min(dates) if dates else today.isoformat(),
        "region": config.STREAMING_REGION,
        "films": films,
    }
    files.write_text(
        config.STREAMING_DATA_FILE,
        "// Generated by `uv run dvd-streaming`. Availability changes often; re-run to refresh.\n"
        f"{STREAMING_PREFIX}{json.dumps(payload, ensure_ascii=False)};\n"
    )
    n_free = sum(1 for f in films.values() if any(b in f for b in ("free", "ads", "library")))
    print(f"  {n_free}/{len(films)} films watchable free in {config.STREAMING_REGION} -> {config.STREAMING_DATA_FILE}")


def cli() -> None:
    """`uv run dvd-streaming`: check every film again, whatever its age."""
    main(refresh=True)

if __name__ == "__main__":
    cli()
