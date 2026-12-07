"""`dvd-serve`: the catalog over http, plus the "+ My Collection" panel's API.

Serving over http (rather than opening site/index.html from disk) is needed
for in-page YouTube trailers and for the panel, which saves discs through
this server. The desktop app runs the same server (desktop.py).

API (JSON):
    GET  /api/status   can this browser edit; samples; your discs; build state
    GET  /api/thumb    a film picture from Wikimedia, passed through
    GET  /api/update   a newer version of the app, if any (updates.py)
    POST /api/lookup   {"upc"}                -> shop title + film candidates
    POST /api/search   {"title", "year"?}     -> film candidates
    POST /api/add      {"upc","title","year"} -> saved; rebuild scheduled
    POST /api/remove   {"upc"}                -> removed; old title/year for Undo
    POST /api/samples  {"show": bool}         -> samples shown/hidden
    POST /api/hello, /api/bye  {"id"}         -> a catalog page opened / closed

Who may change things: only a browser on this computer. Every POST must
pass all four checks in `may_edit`, each stopping a different trick:
  1. from a loopback address        -> not phones on the Wi-Fi (--lan)
  2. addressed to localhost/127.0.0.1 -> not DNS rebinding (an outside site
                                       pointing its own name at 127.0.0.1)
  3. Origin is this server itself   -> not other websites posting here
  4. Content-Type application/json  -> not plain HTML form posts
Everything else gets 403. Works the same on Mac, Windows and Linux.
"""

import argparse
import functools
import http.server
import io
import ipaddress
import json
import re
import socket
import threading
import time
import webbrowser
from collections import OrderedDict
from typing import Any, ClassVar
from urllib.parse import parse_qs, urlsplit

import httpx

from screening_room import cli, collection, config, match, net, updates

# Host names that mean "this computer" (no port). LAN names never count.
LOOPBACK_NAMES: frozenset[str] = frozenset({"localhost", "127.0.0.1", "::1"})
THUMB_TYPES: dict[str, str] = {
    ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
    ".gif": "image/gif", ".webp": "image/webp", ".svg": "image/svg+xml",
}


class Rebuilder:
    """One background worker that rebuilds the catalog after changes settle.

    `request()` (re)starts a short countdown (REBUILD_DELAY_S), so pasting
    ten films means one rebuild. A request during a rebuild runs another one
    afterwards. `generation` counts finished rebuilds: the page reloads when
    it goes up.
    """

    def __init__(self, run: Any = None) -> None:
        self._run = run or cli.run_pipeline
        self._cond = threading.Condition()
        self._due: float | None = None
        self.state = "idle"          # idle | waiting | running
        self.generation = 0
        self.error: str | None = None
        self._thread: threading.Thread | None = None

    def request(self, delay_s: float | None = None) -> None:
        with self._cond:
            self._due = time.monotonic() + (config.REBUILD_DELAY_S if delay_s is None else delay_s)
            if self.state == "idle":
                self.state = "waiting"
            if self._thread is None:
                self._thread = threading.Thread(target=self._loop, daemon=True, name="rebuild")
                self._thread.start()
            self._cond.notify_all()

    def status(self) -> dict[str, Any]:
        with self._cond:
            return {"state": self.state, "generation": self.generation, "error": self.error}

    def _loop(self) -> None:
        while True:
            with self._cond:
                while self._due is None:
                    self._cond.wait()
                while (left := self._due - time.monotonic()) > 0:
                    self._cond.wait(left)
                self._due = None
                self.state = "running"
            error = None
            try:
                self._run()
                print("Done. Reload the catalog page in your browser to see the changes.")
            # Report every failure (SystemExit too: some steps stop with a
            # message, e.g. a rejected TMDB key) and keep the worker alive.
            except (Exception, SystemExit) as exc:  # noqa: BLE001
                error = str(exc) or type(exc).__name__
                print(f"Rebuild failed: {error}")
            with self._cond:
                self.generation += 1
                self.error = error
                self.state = "waiting" if self._due is not None else "idle"


REBUILDER = Rebuilder()


class Presence:
    """Which catalog pages are open in this computer's browser.

    Each page says hello when it loads and goodbye when it closes or
    navigates away (site/presence.js). The desktop app quits by itself once
    every page has been gone for PAGE_CLOSE_GRACE_S (see desktop.py), so
    closing the catalog closes the app. Plain `dvd-serve` ignores this.
    Silence alone never counts as closed: browsers pause background tabs.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._pages: set[str] = set()
        self._seen = False
        self._empty_since: float | None = None

    def hello(self, page: str) -> None:
        with self._lock:
            self._pages.add(page)
            self._seen = True
            self._empty_since = None

    def bye(self, page: str) -> None:
        with self._lock:
            self._pages.discard(page)
            if self._seen and not self._pages and self._empty_since is None:
                self._empty_since = time.monotonic()

    def open_pages(self) -> int:
        with self._lock:
            return len(self._pages)

    def closed_for(self) -> float | None:
        """Seconds since the last page closed; None while any is open (or none ever was)."""
        with self._lock:
            return None if self._empty_since is None else time.monotonic() - self._empty_since


PRESENCE = Presence()

# Set by the desktop app to a random id it also writes to its "running" file
# (desktop.claim_instance). /api/status reports it, so a second start of the
# app can tell its own data folder's server from anything else on that port.
INSTANCE_ID: str | None = None


class SiteHandler(http.server.SimpleHTTPRequestHandler):
    """Static files plus the panel's API, for this machine's addresses only.

    * No folder listings: the stock handler shows a clickable index of any
      folder without an index.html (posters/, people/, ...).
    * Host check (DNS rebinding): a web page you visit elsewhere can point
      its own domain name at 127.0.0.1 and then read this server's files as
      if they were its own. Such requests still carry that domain in the
      Host header, so anything not addressed to this machine is refused.
    """

    # Filled in by make_server(): host names this server answers to.
    allowed_hosts: frozenset[str] = frozenset()
    # The desktop app turns off the one-line-per-request log, which would
    # bury the rebuild progress in its window.
    log_requests: bool = True
    # Film pictures already passed through (the panel re-renders often).
    _thumbs: ClassVar[OrderedDict[str, tuple[str, bytes]]] = OrderedDict()
    _thumb_lock: ClassVar[threading.Lock] = threading.Lock()

    # ------------------------------------------------------------ checks ---
    def host_name(self) -> str:
        host = (self.headers.get("Host") or "").lower()
        # Strip the port, keeping bracketed IPv6 literals intact.
        name = host.rsplit(":", 1)[0] if host.count(":") == 1 or "]:" in host else host
        return name.strip("[]")

    def host_allowed(self) -> bool:
        return self.host_name() in self.allowed_hosts

    def from_this_computer(self) -> bool:
        """Checks 1 and 2: a loopback client, addressing the server as localhost."""
        try:
            client = ipaddress.ip_address(self.client_address[0])
        except ValueError:
            return False
        mapped = getattr(client, "ipv4_mapped", None)
        return (mapped or client).is_loopback and self.host_name() in LOOPBACK_NAMES

    def may_edit(self) -> bool:
        """All four checks (see the module docstring)."""
        origin = self.headers.get("Origin") or ""
        own_origin = f"http://{(self.headers.get('Host') or '').lower()}"
        ctype = (self.headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
        return self.from_this_computer() and origin.lower() == own_origin and ctype == "application/json"

    # ---------------------------------------------------------- plumbing ---
    def send_head(self) -> Any:
        if not self.host_allowed():
            self.send_error(403, "Unknown host")
            return None
        return super().send_head()

    def list_directory(self, path: Any) -> io.BytesIO | None:
        self.send_error(404, "Not found")
        return None

    def log_message(self, format: str, *args: Any) -> None:  # name set by the base class
        if self.log_requests:
            super().log_message(format, *args)

    def end_headers(self) -> None:
        # Without this, browsers may reuse a cached app.js/catalog.js after a
        # rebuild or edit, so a plain refresh shows the old page. "no-cache"
        # still allows caching; the browser just checks for changes first.
        self.send_header("Cache-Control", "no-cache")
        for name, value in config.SERVE_SECURITY_HEADERS.items():
            self.send_header(name, value)
        super().end_headers()

    def send_json(self, data: Any, status: int = 200) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def read_json(self) -> dict[str, Any]:
        # A missing or non-numeric length is refused like an empty body
        # (int() on it used to crash the request with a traceback).
        declared = (self.headers.get("Content-Length") or "").strip()
        length = int(declared) if declared.isdigit() else 0
        if not 0 < length <= config.API_MAX_BODY_BYTES:
            raise collection.CollectionError("request body missing or too large")
        try:
            data = json.loads(self.rfile.read(length))
        except ValueError:
            raise collection.CollectionError("request body isn't JSON") from None
        if not isinstance(data, dict):
            raise collection.CollectionError("request body should be a JSON object")
        return data

    # -------------------------------------------------------------- GET ---
    def do_GET(self) -> None:
        path = urlsplit(self.path).path
        if not path.startswith("/api/"):
            super().do_GET()
            return
        if not self.host_allowed():
            self.send_error(403, "Unknown host")
        elif path == "/api/status":
            self.send_json(status_payload(self.from_this_computer()))
        elif path == "/api/update" and self.from_this_computer():
            # May wait a few seconds for GitHub (once a day); each request
            # has its own thread, so nothing else waits with it.
            self.send_json(updates.available())
        elif path == "/api/thumb" and self.from_this_computer():
            self.send_thumb(parse_qs(urlsplit(self.path).query).get("url", [""])[0])
        else:
            self.send_error(404 if path != "/api/thumb" else 403)

    def send_thumb(self, url: str) -> None:
        """Pass a film picture through, only from Wikimedia's image hosts."""
        try:
            parsed = httpx.URL(url)
        except (httpx.InvalidURL, TypeError):
            self.send_error(400, "Bad picture address")
            return
        if parsed.scheme != "https" or parsed.host not in config.THUMB_HOSTS:
            self.send_error(403, "Pictures only from Wikimedia")
            return
        with self._thumb_lock:
            hit = self._thumbs.get(url)
        if hit is None:
            # No redirects: they could lead away from Wikimedia.
            with httpx.Client(timeout=config.HTTP_TIMEOUT_S, follow_redirects=False,
                              headers={"User-Agent": config.USER_AGENT}) as client:
                data = net.fetch_bytes(client, url, max_bytes=config.THUMB_MAX_BYTES)
            if not data:
                self.send_error(502, "Picture unavailable")
                return
            suffix = "." + parsed.path.rsplit(".", 1)[-1].lower() if "." in parsed.path else ""
            hit = (THUMB_TYPES.get(suffix, "image/jpeg"), data)
            with self._thumb_lock:
                self._thumbs[url] = hit
                while len(self._thumbs) > config.THUMB_CACHE_ITEMS:
                    self._thumbs.popitem(last=False)
        self.send_response(200)
        self.send_header("Content-Type", hit[0])
        self.send_header("Content-Length", str(len(hit[1])))
        self.end_headers()
        self.wfile.write(hit[1])

    # ------------------------------------------------------------- POST ---
    def do_POST(self) -> None:
        if not self.host_allowed() or not self.may_edit():
            self.send_error(403, "Changes are only accepted from this computer")
            return
        path = urlsplit(self.path).path
        try:
            body = self.read_json()
            if path == "/api/lookup":
                upc = str(body.get("upc", ""))
                if collection.classify(upc, set()) not in ("upc", "ean"):
                    raise collection.CollectionError("not a valid barcode")
                with _client() as client:
                    self.send_json(match.match_barcode(client, upc))
            elif path == "/api/search":
                title = str(body.get("title", "")).strip()
                year = body.get("year")
                if not title:
                    raise collection.CollectionError("type a title to search for")
                with _client() as client:
                    found = match.search_films(client, title, year if isinstance(year, int) else None)
                self.send_json({"candidates": found})
            elif path == "/api/add":
                collection.add_disc(str(body.get("upc", "")), body.get("title"), body.get("year"))
                REBUILDER.request()
                self.send_json({"ok": True})
            elif path == "/api/remove":
                old = collection.remove_disc(str(body.get("upc", "")))
                REBUILDER.request()
                self.send_json({"ok": True, "removed": old})
            elif path in ("/api/hello", "/api/bye"):
                page = str(body.get("id", ""))
                if not re.fullmatch(r"[A-Za-z0-9-]{1,64}", page):
                    raise collection.CollectionError("bad page id")
                (PRESENCE.hello if path == "/api/hello" else PRESENCE.bye)(page)
                self.send_json({"ok": True})
            elif path == "/api/samples":
                collection.set_show_samples(bool(body.get("show")))
                REBUILDER.request(delay_s=0)
                self.send_json({"ok": True})
            else:
                self.send_error(404)
        except collection.CollectionError as exc:
            self.send_json({"error": str(exc)}, status=400)
        except net.FetchError as exc:
            self.send_json({"error": f"Couldn't reach the film databases ({exc}). Try again shortly."}, status=502)


def _client() -> httpx.Client:
    return httpx.Client(timeout=config.HTTP_TIMEOUT_S, follow_redirects=True,
                        headers={"User-Agent": config.USER_AGENT})


def status_payload(can_edit: bool) -> dict[str, Any]:
    """What the panel shows: samples, your discs, the rebuild's progress."""
    payload: dict[str, Any] = {
        "can_edit": can_edit,
        "samples": {"count": len(collection.sample_codes()),
                    "shown": collection.read_library()["show_samples"]},
        "build": REBUILDER.status(),
        "instance": INSTANCE_ID,
    }
    try:
        payload["own"] = collection.own_discs()
    except collection.CollectionError as exc:
        payload["own"], payload["error"] = [], str(exc)
    return payload


def lan_address() -> str | None:
    """This machine's address on the local network, e.g. 192.168.1.20.

    Connecting a UDP socket sends nothing; it just makes the OS choose the
    outgoing interface, whose address is what other devices can reach.
    """
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(config.LAN_PROBE_ADDR)
            return s.getsockname()[0]
    except OSError:
        return None


def make_server(
    host: str, port: int, hosts: frozenset[str], log_requests: bool = True,
) -> http.server.ThreadingHTTPServer:
    """A server for site/ that answers only to the given host names.

    Raises OSError when the port is taken. Used by `dvd-serve` and the
    desktop app.
    """
    SiteHandler.allowed_hosts = frozenset(h.lower() for h in hosts)
    SiteHandler.log_requests = log_requests
    handler = functools.partial(SiteHandler, directory=str(config.SITE_DIR))
    return http.server.ThreadingHTTPServer((host, port), handler)


def serve() -> None:
    """Serve site/ over http so embedded YouTube trailers and the "+ My Collection" panel work.

    --lan also exposes it to other devices on your Wi-Fi, so the QR stickers
    from the printable catalog open on your phone. Only use it on a network
    you trust: anyone on it can browse the catalog (but not change it).
    """
    parser = argparse.ArgumentParser(prog="dvd-serve", description=serve.__doc__)
    parser.add_argument("--lan", action="store_true", help="make the catalog reachable from phones on this network")
    parser.add_argument("--no-browser", action="store_true", help="don't open a browser tab")
    args = parser.parse_args()

    host = config.SERVE_LAN_HOST if args.lan else config.SERVE_HOST
    ip = lan_address() if args.lan else None
    hosts = set(config.SERVE_LOCAL_NAMES)
    if args.lan:
        # The LAN address phones use, plus this machine's Bonjour/mDNS name
        # ("my-mac" and "my-mac.local").
        name = socket.gethostname().lower()
        hosts |= {h for h in (ip, name, name.removesuffix(".local") + ".local") if h}
    local_url = f"http://{config.SERVE_HOST}:{config.SERVE_PORT}/"
    with make_server(host, config.SERVE_PORT, frozenset(hosts)) as httpd:
        print(f"Catalog live at {local_url}  (Ctrl+C to stop)")
        if args.lan:
            if ip:
                lan_url = f"http://{ip}:{config.SERVE_PORT}/"
                print(f"On your phone (same Wi-Fi): {lan_url}")
                print(f"Print QR stickers from {lan_url}print.html so they point here.")
            else:
                print("Couldn't detect a LAN address; are you on a network?")
        if not args.no_browser:
            webbrowser.open(local_url)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass
