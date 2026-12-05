"""Shared HTTP helpers: retries, size limits, and secret-free error messages.

(Named net.py rather than http.py so it can never shadow Python's own
`http` package, which httpx and the dev server both import.)

Every pipeline step talks to free public APIs (UPCitemdb, Wikipedia,
Wikidata, Commons, TMDB) that throttle bursts and occasionally time
out. Before this module each step handled that differently, and some not at
all: a single "429 Too Many Requests" from Wikipedia was treated as "no such
page" and silently stripped a film of its data, and one network timeout
crashed the whole build. Now every request goes through `get`, which:

  * retries timeouts, dropped connections and "try again later" statuses
    (429/5xx), honoring Retry-After, with growing back-off;
  * returns the final response for any other status, so callers decide
    what 404 or 401 means for them;
  * raises FetchError once retries run out, with any API key in the URL
    replaced by "***" (httpx's own errors include the full URL).
"""

import time
from collections.abc import Mapping
from typing import Any

import httpx

from screening_room import config


class FetchError(RuntimeError):
    """A request kept failing after every retry (message has secrets removed).

    `status` is the last HTTP status when retries ran out on one (e.g. 429
    for throttling), else None: lookup.py tells the barcode database's daily
    limit from a dropped connection with it.
    """

    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


class TooLarge(FetchError):
    """The response was bigger than the caller's byte limit."""


class NotFound(FetchError):
    """get_json: the server answered 404/410, so retrying can't help.

    A FetchError, so callers that don't care stop as before; callers for
    whom "no such thing" is normal (a deleted Wikidata item) catch it.
    """


def redact(url: str | httpx.URL, params: Mapping[str, Any] | None = None) -> str:
    """The URL with any secret query parameters (e.g. api_key) blanked out."""
    full = httpx.URL(str(url), params=dict(params) if params else None)
    pairs = [(k, "***" if k in config.SECRET_QUERY_PARAMS else v) for k, v in full.params.multi_items()]
    return str(full.copy_with(params=pairs)) if pairs else str(full)


def _retry_wait(resp: httpx.Response | None, attempt: int, backoff_s: float) -> float:
    """Seconds to wait before the next try: Retry-After if sane, else back-off."""
    if resp is not None:
        after = resp.headers.get("Retry-After", "")
        if after.isdigit():
            return min(float(after), config.HTTP_MAX_RETRY_AFTER_S)
    return backoff_s * (attempt + 1)


def get(
    client: httpx.Client,
    url: str,
    *,
    params: Mapping[str, Any] | None = None,
    headers: Mapping[str, str] | None = None,
    max_bytes: int | None = None,
    retries: int = config.HTTP_RETRIES,
    backoff_s: float = config.HTTP_RETRY_BACKOFF_S,
) -> httpx.Response:
    """GET with retries. Returns the first response whose status isn't transient.

    The body is fully read before returning. With `max_bytes`, the body is
    streamed and TooLarge is raised as soon as it passes the limit, so an
    oversized download never sits in memory.
    """
    last: str = ""
    last_status: int | None = None
    resp: httpx.Response | None = None
    for attempt in range(retries):
        if attempt:
            time.sleep(_retry_wait(resp, attempt - 1, backoff_s))
        resp = None
        last_status = None
        try:
            request = client.build_request("GET", url, params=params, headers=headers)
            resp = client.send(request, stream=True)
            try:
                if resp.status_code in config.HTTP_RETRY_STATUSES:
                    last, last_status = f"HTTP {resp.status_code}", resp.status_code
                    continue
                if max_bytes is None:
                    resp.read()
                else:
                    declared = resp.headers.get("Content-Length", "")
                    if declared.isdigit() and int(declared) > max_bytes:
                        raise TooLarge(f"{redact(url, params)} is {declared} bytes (limit {max_bytes})")
                    body = bytearray()
                    for chunk in resp.iter_bytes():
                        body += chunk
                        if len(body) > max_bytes:
                            raise TooLarge(f"{redact(url, params)} exceeded {max_bytes} bytes")
                    # A fresh response carrying the capped body. The body is
                    # already decompressed, so drop the encoding headers or
                    # httpx would try to decompress it a second time.
                    kept = {k: v for k, v in resp.headers.items()
                            if k.lower() not in ("content-encoding", "content-length", "transfer-encoding")}
                    return httpx.Response(resp.status_code, headers=kept, content=bytes(body), request=request)
                return resp
            finally:
                resp.close()
        except httpx.TransportError as exc:  # timeouts, DNS, dropped connections
            last = f"{type(exc).__name__}: {exc}"
    # `from None`: the chained httpx error would print the unredacted URL.
    raise FetchError(f"Gave up on {redact(url, params)} after {retries} tries ({last})", last_status) from None


def get_json(client: httpx.Client, url: str, params: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """GET a JSON API that must answer 200; also retries Wikidata's error bodies.

    Wikidata sometimes answers 200 with {"error": ...} when throttling, and
    an overloaded server may send an HTML page with status 200; both count as
    transient too, so they end in FetchError (the build's "Nothing was
    changed") rather than a traceback.
    """
    last = ""
    for attempt in range(config.HTTP_RETRIES):
        if attempt:
            time.sleep(config.HTTP_RETRY_BACKOFF_S * attempt)
        resp = get(client, url, params=params)
        # Any other status is final: `get` has already retried the transient
        # ones (429/5xx). Asking again would repeat each 404 five more times,
        # each with its own retries, before giving up anyway.
        if resp.status_code in config.HTTP_NOT_FOUND_STATUSES:
            raise NotFound(f"{redact(url, params)} answered HTTP {resp.status_code}")
        if resp.status_code != 200:
            raise FetchError(f"{redact(url, params)} answered HTTP {resp.status_code}")
        try:
            data: Any = resp.json()
        except ValueError:
            # An HTML maintenance/throttling page served with status 200.
            last = "response wasn't JSON"
            continue
        if not isinstance(data, dict):
            last = "unexpected JSON shape"
            continue
        if "error" not in data:
            return data
        last = str(data["error"])[:200]
    raise FetchError(f"Gave up on {redact(url, params)}: {last}")


def fetch_bytes(
    client: httpx.Client, url: str, *, headers: Mapping[str, str] | None = None,
    max_bytes: int = config.MAX_DOWNLOAD_BYTES,
) -> bytes | None:
    """Download a file (image) up to `max_bytes`; None if it can't be had.

    Missing images are normal (dead retailer links), so this reports and
    moves on instead of stopping the build.
    """
    try:
        resp = get(client, url, headers=headers, max_bytes=max_bytes)
    except FetchError as exc:
        print(f"    ! {exc}")
        return None
    return resp.content if resp.status_code == 200 else None
