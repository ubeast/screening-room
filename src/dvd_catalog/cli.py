"""Convenience entry points: one-shot build and a tiny local web server."""

import argparse
import functools
import http.server
import io
import socket
import webbrowser
from typing import Any

from dvd_catalog import config, enrich, lookup, people, posters, streaming


def run_pipeline(refresh: bool = False) -> None:
    """Barcodes -> metadata -> covers/palettes -> people -> streaming.

    Shared by `dvd-build` and the desktop app's "Rebuild catalog" button.
    """
    print("1/5 Looking up barcodes")
    lookup.main()
    print("2/5 Fetching film metadata")
    enrich.main(refresh=refresh)
    print("3/5 Caching posters + extracting palettes")
    posters.main()
    print("4/5 Building cast & crew index + portraits")
    people.main()
    print("5/5 Checking where films stream (optional)")
    streaming.main()


def build() -> None:
    """Run the full pipeline: barcodes -> metadata -> covers/palettes -> people -> streaming."""
    parser = argparse.ArgumentParser(prog="dvd-build", description=build.__doc__)
    parser.add_argument("--refresh", action="store_true",
                        help="ignore saved Wikipedia/Wikidata results and fetch every film again")
    args = parser.parse_args()
    run_pipeline(refresh=args.refresh)
    print(f"Done. Run `uv run dvd-serve` or open {config.SITE_DIR / 'index.html'}")


class SiteHandler(http.server.SimpleHTTPRequestHandler):
    """Static file handler: no folder listings, only this machine's addresses.

    * The stock handler shows a clickable index of any folder without an
      index.html (posters/, people/, ...). With --lan there's no reason to
      hand out a directory browser to the whole network.
    * Host check (DNS rebinding): a web page you visit elsewhere can point
      its own domain name at 127.0.0.1 and then read this server's files
      as if they were its own, including catalog.js with your shelf
      locations and notes. Such requests still carry that domain in the
      Host header, so anything not addressed to this machine is refused.
    """

    # Filled in by serve(): host names this server answers to (lowercase).
    allowed_hosts: frozenset[str] = frozenset()
    # Filled in by make_server(): the desktop app turns off the one-line-per-
    # request log, which would bury the rebuild progress in its window.
    log_requests: bool = True

    def host_allowed(self) -> bool:
        host = (self.headers.get("Host") or "").lower()
        # Strip the port, keeping bracketed IPv6 literals intact.
        name = host.rsplit(":", 1)[0] if host.count(":") == 1 or "]:" in host else host
        return name.strip("[]") in self.allowed_hosts

    def send_head(self) -> Any:
        if not self.host_allowed():
            self.send_error(403, "Unknown host")
            return None
        return super().send_head()

    def log_message(self, format: str, *args: Any) -> None:  # name set by the base class
        if self.log_requests:
            super().log_message(format, *args)

    def list_directory(self, path: Any) -> io.BytesIO | None:
        self.send_error(404, "Not found")
        return None

    def end_headers(self) -> None:
        # Without this, browsers may reuse a cached app.js/catalog.js after a
        # rebuild or edit, so a plain refresh shows the old page. "no-cache"
        # still allows caching; the browser just checks for changes first
        # (cheap 304 replies for unchanged files).
        self.send_header("Cache-Control", "no-cache")
        for name, value in config.SERVE_SECURITY_HEADERS.items():
            self.send_header(name, value)
        super().end_headers()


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
    """Serve site/ over http so embedded YouTube trailers can play.

    --lan also exposes it to other devices on your Wi-Fi, so the QR stickers
    from the printable catalog open on your phone. Only use it on a network
    you trust: anyone on it can browse the catalog (read-only static files).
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
