"""Central settings for the Screening Room pipeline.

Everything tunable lives here so the lookup/enrich/build scripts stay free of
magic values. Paths are resolved relative to PROJECT_ROOT: the repository
when run with `uv run`, or the person's own data folder in the desktop app.
"""

import os
import sys
import tomllib
from pathlib import Path

APP_NAME: str = "Screening Room"
# True inside the PyInstaller-built desktop app (Mac .app / Windows .exe).
FROZEN: bool = bool(getattr(sys, "frozen", False))
# The program's own read-only files: the repository, or the folder PyInstaller
# unpacks the app into. The desktop app copies the sample shelf from here.
BUNDLE_ROOT: Path = Path(getattr(sys, "_MEIPASS", "")) if FROZEN else Path(__file__).resolve().parents[2]
# Environment variable that moves the data folder (tests, or a person who
# keeps their catalog somewhere other than Documents).
HOME_ENV_VAR: str = "SCREENING_ROOM_HOME"
# Prefix of the optional settings below (SCREENING_ROOM_PORT etc.). The project
# was called dvd-catalog until 2026-11-30, so the old DVD_CATALOG_* names are
# still read when the new one isn't set: an older .env keeps working.
ENV_PREFIX: str = "SCREENING_ROOM_"
OLD_ENV_PREFIX: str = "DVD_CATALOG_"


def _setting(name: str, default: str) -> str:
    """Read an optional SCREENING_ROOM_<name> setting, falling back to DVD_CATALOG_<name>."""
    return os.environ.get(ENV_PREFIX + name) or os.environ.get(OLD_ENV_PREFIX + name) or default


def _project_root() -> Path:
    """Where data/ and site/ are read and written.

    The desktop app keeps each person's films in a normal folder outside the
    app (Documents/Screening Room on every OS), so replacing the app with a
    newer version never touches them.
    """
    override = os.environ.get(HOME_ENV_VAR)
    if override:
        return Path(override).expanduser()
    if FROZEN:
        return Path.home() / "Documents" / APP_NAME
    return BUNDLE_ROOT


PROJECT_ROOT: Path = _project_root()


def _version() -> str:
    """The app's version, from pyproject.toml (its one home).

    Read from the file rather than the installed package's metadata because
    the desktop app carries pyproject.toml (packaging/screening-room.spec) but
    no package metadata. "dev" if it can't be read.
    """
    try:
        with (BUNDLE_ROOT / "pyproject.toml").open("rb") as f:
            return str(tomllib.load(f)["project"]["version"])
    except (OSError, KeyError, tomllib.TOMLDecodeError):
        return "dev"


VERSION: str = _version()
DATA_DIR: Path = PROJECT_ROOT / "data"
SITE_DIR: Path = PROJECT_ROOT / "site"
ENV_FILE: Path = PROJECT_ROOT / ".env"


def _load_env_file(path: Path) -> None:
    """Load KEY=VALUE lines from a git-ignored .env into os.environ.

    A ten-line parser instead of a python-dotenv dependency: we only need
    plain assignments. Real environment variables win over the file.
    """
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip("'\""))


_load_env_file(ENV_FILE)

# Your own discs, one barcode per line (the add-barcodes panel writes here too).
UPC_FILE: Path = DATA_DIR / "upcs.txt"
# The 17-film public-domain sample shelf, kept apart from your discs so the
# panel can hide it ("Remove samples") without deleting anything.
SAMPLES_FILE: Path = DATA_DIR / "samples.txt"
# Collection settings the panel changes: {"show_samples": true}. Missing
# means the defaults (samples shown).
LIBRARY_FILE: Path = DATA_DIR / "library.json"
# Raw barcode -> product-title results (cached so we don't burn API quota).
UPC_CACHE_FILE: Path = DATA_DIR / "upc_lookup.json"
# Hand-editable overrides: fix titles/years the barcode DB got wrong.
OVERRIDES_FILE: Path = DATA_DIR / "overrides.json"
# Film metadata written by `dvd-enrich` (step 2). Only that step writes it.
CATALOG_FILE: Path = DATA_DIR / "catalog.json"
# Cover/palette results written by `dvd-posters` (step 3). Only that step
# writes it. Keeping it separate means re-running enrich can't wipe covers.
COVERS_FILE: Path = DATA_DIR / "covers.json"
# Which Commons photo each portrait was cut from, so a changed Wikidata
# photo is noticed and re-downloaded (written by `dvd-people`, step 4).
PORTRAITS_FILE: Path = DATA_DIR / "portraits.json"
# Saved Wikipedia/Wikidata results per film, so a build only fetches
# films that are new or whose title/year override changed. Regenerable, so
# git-ignored. `dvd-build --refresh` (or `dvd-enrich --refresh`) ignores it.
ENRICH_CACHE_FILE: Path = DATA_DIR / "enrich_cache.json"
# Bump when enrich.build_record changes what it extracts, so old cached
# records are refetched instead of silently lacking the new fields.
ENRICH_CACHE_VERSION: int = 1
# What the page loads: catalog.json + covers.json merged (see site_data.py).
SITE_DATA_FILE: Path = SITE_DIR / "catalog.js"

# UPCitemdb free "trial" tier: no key needed, but throttled (~6 req/min,
# 100/day). The delay keeps us under the per-minute cap.
UPC_API_URL: str = "https://api.upcitemdb.com/prod/trial/lookup"
UPC_REQUEST_DELAY_S: float = 11.0
# When throttled anyway, wait out the per-minute window before retrying.
UPC_THROTTLE_WAIT_S: float = 65.0
# Still throttled after that wait = the ~100-a-day limit. Stop asking for
# this long, so a long list fails fast instead of a minute per barcode.
UPC_LIMIT_PAUSE_S: float = 3600.0

# Local poster cache (served by the site) + palette extraction tuning.
POSTER_DIR: Path = SITE_DIR / "posters"
POSTER_MAX_W: int = 700          # px; crisp for a ~350px card on retina
POSTER_JPEG_QUALITY: int = 86
PALETTE_COLORS: int = 8          # median-cut buckets considered for the accent

# A standard DVD keep-case cover is 7.25" x 10.25" -> height/width ~1.414.
COVER_RATIO: float = 1.414
# Accept as a front cover; 1.25 admits wider collector's-edition slipcovers,
# which crop_to_ratio then trims at the sides.
COVER_RATIO_RANGE: tuple[float, float] = (1.25, 1.47)
# Covers wider than COVER_RATIO minus this get padded rather than side-cropped.
COVER_PAD_TOLERANCE: float = 0.06
COVER_MIN_W: int = 450                                   # reject thumbnails
COVER_FETCH_PX: int = 1400                               # retailer rendition size
WHITE_TRIM_THRESHOLD: int = 18                           # 0-255 diff from pure white
# Retailer CDNs block obvious script UAs; a plain browser UA is enough.
BROWSER_UA: str = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"

# `uv run dvd-serve` — YouTube embeds refuse to play from file:// pages
# (no Referer -> "Error 153"), so trailers need the site served over http.
SERVE_HOST: str = "127.0.0.1"
SERVE_PORT: int = int(_setting("PORT", "8765"))
# `dvd-serve --lan` binds every interface so phones on the same Wi-Fi can
# open the catalog (that's what the printed shelf QR stickers point at).
SERVE_LAN_HOST: str = "0.0.0.0"
# Used only to discover this machine's LAN address (no packets are sent:
# connecting a UDP socket just picks the outgoing interface).
LAN_PROBE_ADDR: tuple[str, int] = ("192.0.2.1", 80)   # TEST-NET-1, never routed
# Host names the server always answers to; with --lan it adds this
# machine's LAN address and name. Anything else is refused (see
# server.SiteHandler: it stops "DNS rebinding" pages reading your catalog).
SERVE_LOCAL_NAMES: frozenset[str] = frozenset({"127.0.0.1", "localhost", "::1"})
# Sent with every file. nosniff: browsers must trust the declared file type
# rather than guess. frame-ancestors / X-Frame-Options: other sites can't
# show the catalog inside their own pages. Referrer-Policy: outbound links
# don't reveal your LAN address; YouTube still gets the origin it needs to
# play embeds.
SERVE_SECURITY_HEADERS: dict[str, str] = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Content-Security-Policy": "frame-ancestors 'none'",
    "Referrer-Policy": "strict-origin-when-cross-origin",
}

HTTP_TIMEOUT_S: float = 20.0
HTTP_RETRIES: int = 5
HTTP_RETRY_BACKOFF_S: float = 3.0
# Never wait longer than this for a server's Retry-After header.
HTTP_MAX_RETRY_AFTER_S: float = 120.0
# Status codes that mean "try again later" rather than "no such thing".
HTTP_RETRY_STATUSES: frozenset[int] = frozenset({429, 500, 502, 503, 504})
# Status codes that mean "no such thing": net.get_json raises NotFound at once.
HTTP_NOT_FOUND_STATUSES: frozenset[int] = frozenset({404, 410})
# Query parameters that hold secrets: replaced with "***" in error messages
# so a failed request can't print your TMDB key to the terminal.
SECRET_QUERY_PARAMS: frozenset[str] = frozenset({"api_key"})
# Refuse image downloads bigger than this (a misbehaving CDN or a huge
# original shouldn't eat memory). Real covers/portraits are well under 5 MB.
MAX_DOWNLOAD_BYTES: int = 25 * 1024 * 1024
# Refuse images with more pixels than this before decoding them (a small
# compressed file can expand to gigabytes). 40 MP is far beyond any real
# cover or portrait; Pillow's own guard only errors at ~179 MP.
MAX_IMAGE_PIXELS: int = 40_000_000

# Wikipedia / Wikidata / Commons endpoints.
WIKIPEDIA_SUMMARY_URL: str = "https://en.wikipedia.org/api/rest_v1/page/summary/"
WIKIPEDIA_API_URL: str = "https://en.wikipedia.org/w/api.php"
WIKIPEDIA_PAGE_URL: str = "https://en.wikipedia.org/wiki/"
WIKIDATA_ENTITY_URL: str = "https://www.wikidata.org/wiki/Special:EntityData/{qid}.json"
WIKIDATA_API_URL: str = "https://www.wikidata.org/w/api.php"
COMMONS_API_URL: str = "https://commons.wikimedia.org/w/api.php"
WIKIDATA_BATCH: int = 50              # API maximum ids/titles per request
# Wikidata time precision: 11 = day. Lower values (year, month) lack a day.
WIKIDATA_DAY_PRECISION: int = 11
# Pauses between requests, to stay polite with Wikimedia's free APIs.
WIKI_REQUEST_DELAY_S: float = 0.3
PORTRAIT_DOWNLOAD_DELAY_S: float = 0.15   # upload.wikimedia.org

# Film matching: how far a Wikipedia/Wikidata year may differ from the year
# in overrides.json and still count as the same film (festival premieres
# often land the year before the wide release).
YEAR_TOLERANCE: int = 1
GENRE_LIMIT: int = 3                  # Wikidata genres kept per film

# People: how many billed cast members to keep per film, and portrait sizing.
CAST_LIMIT: int = 10
PEOPLE_DIR: Path = SITE_DIR / "people"
PEOPLE_DATA_FILE: Path = SITE_DIR / "people.js"
PORTRAIT_FETCH_W: int = 500      # a Wikimedia "standard" thumb width (others get throttled)
PORTRAIT_SIZE: tuple[int, int] = (400, 500)   # 4:5 card portrait
PORTRAIT_JPEG_QUALITY: int = 84
# Wikimedia rejects User-Agents without a contact URL (403 "robot policy").
# Set SCREENING_ROOM_USER_AGENT to include your own site/email if you like; the
# default is generic so no personal details leave your machine.
USER_AGENT: str = _setting(
    "USER_AGENT",
    f"ScreeningRoom/{VERSION} (personal home-media catalog; https://www.mediawiki.org/wiki/API:Etiquette) python-httpx",
)

# Release dates: Wikidata lists many (festival premieres, each country).
# We prefer the one whose "place of publication" is this country, so
# "On this day" anniversaries match the release you remember.
RELEASE_COUNTRY_QID: str = "Q30"   # United States of America

# --------------------------------------------------------- streaming ---
# "Watch without the disc": where each film streams, via TMDB's watch-
# provider data (supplied by JustWatch). Needs a free TMDB key in .env;
# without one the step is skipped and the site simply hides the feature.
TMDB_API_KEY: str = os.environ.get("TMDB_API_KEY", "")
TMDB_API_URL: str = "https://api.themoviedb.org/3"
TMDB_LOGO_URL: str = "https://image.tmdb.org/t/p/w92"
STREAMING_REGION: str = _setting("REGION", "US")
STREAMING_DATA_FILE: Path = SITE_DIR / "streaming.js"
TMDB_ID_CACHE_FILE: Path = DATA_DIR / "tmdb_ids.json"   # upc -> TMDB id
PROVIDER_LOGO_DIR: Path = SITE_DIR / "providers"
# Services that are free with a public-library card. TMDB files them under
# "free" or "flatrate" depending on the region; we pull them into their own
# bucket because "free with your library card" is the useful framing.
LIBRARY_PROVIDERS: frozenset[str] = frozenset({"Kanopy", "Hoopla"})
TMDB_REQUEST_DELAY_S: float = 0.25   # TMDB allows ~40 req/s; stay far below
# Inside a full build, a film's streaming result younger than this is kept
# (adding one disc shouldn't re-ask about the whole shelf). `dvd-streaming`
# and `dvd-build --refresh` check everything.
STREAMING_MAX_AGE_DAYS: int = 7
# Films in a row that can't be checked before the step stops asking (TMDB
# is probably down); the rest keep their last results.
STREAMING_MAX_FAILURES: int = 3

# ------------------------------------------------- add-barcodes panel ---
# After a disc is added or removed, wait this long for more changes before
# rebuilding, so pasting ten films means one rebuild, not ten.
REBUILD_DELAY_S: float = 4.0
# Film choices offered by "No, search for it" and by a barcode lookup.
MATCH_LIMIT: int = 5
# Wikipedia pages fetched per search before keeping only films (many hits
# are actors, novels or soundtracks).
MATCH_SEARCH_POOL: int = 12
MATCH_THUMB_PX: int = 240
# Film pictures in the panel come through the server (the page's security
# policy allows only its own images), and only from Wikimedia's image hosts.
THUMB_HOSTS: frozenset[str] = frozenset({"upload.wikimedia.org", "thumb.wikimedia.org"})
THUMB_CACHE_ITEMS: int = 200
# Largest film picture passed through. Panel thumbnails are ~240 px (tens of
# KB); with MAX_DOWNLOAD_BYTES instead, 200 cached pictures could in theory
# hold several GB in memory.
THUMB_MAX_BYTES: int = 2 * 1024 * 1024
# Words retailers put in product titles that aren't part of the film's
# title. Matched as whole words, case-insensitive, after edition.py's own
# edition/format patterns.
SHOP_TITLE_NOISE: tuple[str, ...] = (
    r"dvd", r"blu-?\s*ray", r"digital video disc", r"ntsc", r"pal", r"region\s*\d",
    r"new", r"sealed", r"factory sealed", r"brand new", r"used", r"r\d",
)
# Studio names retailers put in front of a title ("Paramount - Gladiator").
# Only dropped when followed by a dash, so a title like "Universal Soldier"
# is left alone.
SHOP_TITLE_STUDIOS: tuple[str, ...] = (
    "paramount", "universal", "warner bros", "warner home video", "warner", "disney",
    "walt disney", "sony pictures", "sony", "columbia", "mgm", "lionsgate", "lions gate",
    "20th century fox", "fox", "criterion", "kino lorber", "kino", "miramax", "dreamworks",
)
# Wikipedia descriptions that mention "film" but aren't one ("2000
# soundtrack album", "1993 novel adapted into a film").
MATCH_NOT_FILM_WORDS: tuple[str, ...] = (
    "soundtrack", "album", "song", "score", "novel", "book", "video game", "character",
    "franchise", "series", "festival", "studio", "company", "actor", "actress", "director",
)
# Desktop app: once no catalog page has been open for this long, the app
# quits by itself. Long enough for a reload (the page says goodbye, then
# hello again) not to count as closing.
PAGE_CLOSE_GRACE_S: float = 10.0
# Desktop app: written while it runs (its address and a random id), so a
# second start opens the running one's catalog instead of starting a second
# server and rebuilder on the same data folder. Removed on Quit; a file left
# by a crash is ignored because no server answers with its id.
INSTANCE_FILE: Path = PROJECT_ROOT / ".screening-room-running.json"
# How long a second start waits for the running app's server to answer.
INSTANCE_CHECK_TIMEOUT_S: float = 2.0
# Desktop app: the "a new version is available" bar (updates.py). Switch it
# off with SCREENING_ROOM_UPDATE_CHECK=off.
UPDATE_CHECK: bool = _setting("UPDATE_CHECK", "on").strip().lower() not in ("off", "no", "false", "0")
# GitHub's public "latest published release" of this project, and the page a
# person downloads from.
UPDATE_API_URL: str = "https://api.github.com/repos/ubeast/screening-room/releases/latest"
UPDATE_DOWNLOAD_URL: str = "https://github.com/ubeast/screening-room/releases/latest"
UPDATE_INTERVAL_S: float = 24 * 3600.0
UPDATE_TIMEOUT_S: float = 5.0
# When it last asked, and the answer. Regenerable, so git-ignored.
UPDATE_CACHE_FILE: Path = DATA_DIR / "update_check.json"
# Largest JSON body the panel's API accepts (a title search is tiny).
API_MAX_BODY_BYTES: int = 16 * 1024
