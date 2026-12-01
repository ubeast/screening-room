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
(site/streaming.js) and can be re-run alone: `uv run dvd-streaming`.
The page shows the date it was checked, and the TMDB/JustWatch credit
both services require.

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
    if resp.status_code != 200:
        # Path only: the full URL could carry the v3 key.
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


def main() -> None:
    if not config.TMDB_API_KEY:
        print("  Skipped: no TMDB_API_KEY in .env. Get a free key at "
              "https://www.themoviedb.org/settings/api and see .env.example.")
        return
    catalog: list[dict[str, Any]] = files.read_json(config.CATALOG_FILE, [])
    ids: dict[str, int] = files.read_json(config.TMDB_ID_CACHE_FILE, {})
    films: dict[str, Any] = {}
    region = config.STREAMING_REGION

    with make_client() as client:
        for film in catalog:
            upc = film["upc"]
            if upc not in ids:
                if (tid := resolve_tmdb_id(client, film)) is None:
                    print(f"  ?  {film['title']}: not found on TMDB")
                    continue
                ids[upc] = tid
            data = tmdb_get(client, f"/movie/{ids[upc]}/watch/providers").get("results", {}).get(region, {})
            buckets = bucket_providers(data)
            films[upc] = {"tmdb": ids[upc], "link": data.get("link"), **buckets}
            free = [p["name"] for b in ("free", "ads", "library") for p in buckets.get(b, [])]
            print(f"  {'FREE' if free else '    '}  {film['title']}{': ' + ', '.join(free) if free else ''}")

    files.write_json(config.TMDB_ID_CACHE_FILE, ids)
    payload = {
        "checked": dt.date.today().isoformat(),
        "region": region,
        "films": films,
    }
    files.write_text(
        config.STREAMING_DATA_FILE,
        "// Generated by `uv run dvd-streaming`. Availability changes often; re-run to refresh.\n"
        f"window.STREAMING = {json.dumps(payload, ensure_ascii=False)};\n"
    )
    n_free = sum(1 for f in films.values() if any(b in f for b in ("free", "ads", "library")))
    print(f"  {n_free}/{len(films)} films watchable free in {region} -> {config.STREAMING_DATA_FILE}")


if __name__ == "__main__":
    main()
