""""Is there a newer Screening Room?": what the catalog's update bar asks.

The downloaded app has no installer or store behind it, so without this a
person only learns of a new version by going back to GitHub. At most once a
day it asks GitHub for the latest *published* release (drafts and
pre-releases are not included) and remembers the answer in the data folder.
It only tells: downloading and replacing the app stays the person's choice.

The page can't ask GitHub itself (its security policy allows only its own
server), so it asks us (server.py, GET /api/update) and site/update.js shows
the answer.

Off when running from the code (those people update with git, not with a
download) and when SCREENING_ROOM_UPDATE_CHECK=off.

Nothing here may break the catalog: offline, a refusal or a damaged cache
file all mean "no news".
"""

import re
import threading
import time
from typing import Any

import httpx

from screening_room import config, files

# One check at a time: two open tabs must not both ask GitHub.
_LOCK = threading.Lock()


def parse_version(text: str) -> tuple[int, ...] | None:
    """"v1.2" or "1.2.0" -> (1, 2). None for anything that isn't plain numbers.

    Trailing zeros are dropped so the tag "v1.2" equals the app's "1.2.0".
    """
    match = re.fullmatch(r"v?(\d{1,6}(?:\.\d{1,6}){0,3})", text.strip())
    if not match:
        return None
    parts = [int(p) for p in match.group(1).split(".")]
    while parts and parts[-1] == 0:
        parts.pop()
    return tuple(parts)


def is_newer(latest: str, current: str) -> bool:
    """True only when both are real versions and `latest` is higher."""
    new, old = parse_version(latest), parse_version(current)
    return new is not None and old is not None and new > old


def enabled() -> bool:
    """Only the downloaded app checks, unless the person switched it off."""
    return config.FROZEN and config.UPDATE_CHECK


def fetch_latest(client: httpx.Client) -> str | None:
    """The latest published release's tag, or None if GitHub can't say."""
    try:
        resp = client.get(config.UPDATE_API_URL, headers={"Accept": "application/vnd.github+json"})
        resp.raise_for_status()
        data: Any = resp.json()
    except (httpx.HTTPError, ValueError):
        return None
    tag = data.get("tag_name") if isinstance(data, dict) else None
    # Only a plain version number is ever stored or shown: it comes from outside.
    return tag if isinstance(tag, str) and parse_version(tag) is not None else None


def _new_client() -> httpx.Client:
    # Not config.USER_AGENT: a person may have put contact details in that for
    # Wikimedia, and GitHub has no need for them. One try, short timeout.
    return httpx.Client(timeout=config.UPDATE_TIMEOUT_S, follow_redirects=True,
                        headers={"User-Agent": f"ScreeningRoom/{config.VERSION}"})


def latest_version(client: httpx.Client | None = None, now: float | None = None) -> str | None:
    """The latest release's tag, asking GitHub at most once per interval.

    A failed try counts too (the promise is "at most once a day"), and keeps
    the answer from the last one that worked.
    """
    now = time.time() if now is None else now
    with _LOCK:
        try:
            cache: Any = files.read_json(config.UPDATE_CACHE_FILE, {})
            checked, latest = float(cache.get("checked", 0)), cache.get("latest")
        except (OSError, ValueError, TypeError, AttributeError):
            checked, latest = 0.0, None
        if not isinstance(latest, str) or parse_version(latest) is None:
            latest = None
        # abs(): a computer clock set back mustn't silence the check for years.
        if abs(now - checked) < config.UPDATE_INTERVAL_S:
            return latest
        if client is None:
            with _new_client() as own:
                latest = fetch_latest(own) or latest
        else:
            latest = fetch_latest(client) or latest
        try:
            files.write_json(config.UPDATE_CACHE_FILE, {"checked": now, "latest": latest})
        except OSError as exc:
            print(f"Couldn't save the update check: {exc}")
        return latest


def available() -> dict[str, str | None]:
    """The answer for the page.

    "current" is the running version, which the page shows. "version" and "url"
    name a newer release, and are None when there's nothing to download.
    """
    latest = latest_version() if enabled() else None
    if latest is None or not is_newer(latest, config.VERSION):
        return {"current": config.VERSION, "version": None, "url": None}
    # Our own constant, not a link from GitHub's answer.
    return {"current": config.VERSION, "version": latest.removeprefix("v"), "url": config.UPDATE_DOWNLOAD_URL}
