"""Desktop app: a small control window that serves the catalog and rebuilds it.

This is what the Mac .app and the Windows .exe run (built by
`packaging/build.py`). It can also be started from the repository with
`uv run screening-room`.

What happens on start:
0. If this data folder's app is already running (running_instance), its
   catalog is opened in the browser and this copy stops.
1. The person's data folder (config.PROJECT_ROOT, normally
   Documents/Screening Room) is created from the sample shelf the first time,
   and the page's program files are refreshed from the app on every start, so
   a newer app brings a newer page without touching anyone's films.
2. The catalog is served on this computer only (the same server and
   protections as `dvd-serve`) and opened in the browser, so in-page trailers
   work.
3. A window offers: open the catalog again, rebuild it after editing the
   barcode files, open the data folder, quit. It starts hidden (Mac: click
   the Dock icon to show it) or minimised (Windows/Linux), and the app quits
   by itself once the catalog is closed in the browser.

Why a window at all: an app with no window can't be quit cleanly on a Mac,
and the rebuild needs somewhere to show its progress. tkinter ships with
Python, so it costs no extra dependency and works on Mac, Windows and Linux.
"""

import argparse
import contextlib
import filecmp
import http.server
import json
import os
import queue
import secrets
import shutil
import subprocess
import sys
import threading
import urllib.request
import webbrowser
from collections.abc import Callable
from pathlib import Path

from screening_room import config, files, server

# Pages and pictures the build writes into site/. They belong to the person's
# own shelf, so an app update must never overwrite them; the app's copies
# (the sample shelf) are only used to fill a new data folder.
GENERATED_SITE_NAMES: frozenset[str] = frozenset({
    config.SITE_DATA_FILE.name, config.PEOPLE_DATA_FILE.name, config.STREAMING_DATA_FILE.name,
    config.POSTER_DIR.name, config.PEOPLE_DIR.name, config.PROVIDER_LOGO_DIR.name,
})
# Extra files put at the top of a new data folder (path in the app -> name):
# how to add discs, and where an optional TMDB key goes.
HOME_EXTRAS: dict[str, str] = {
    "packaging/READ ME.txt": "READ ME.txt",
    ".env.example": ".env.example",
}
# How often the window checks for new log lines from the rebuild thread (ms).
LOG_POLL_MS: int = 150
SELF_TEST_TIMEOUT_S: float = 10.0
WINDOW_SIZE: str = "640x420"


def _copy_if_changed(src: Path, dest: Path) -> bool:
    """Copy src over dest unless they're already identical. True if copied."""
    if dest.exists() and filecmp.cmp(src, dest, shallow=False):
        return False
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dest)
    return True


def prepare_home(bundle: Path, home: Path) -> None:
    """Create or refresh the data folder `home` from the app's files in `bundle`.

    * data/ (barcodes, titles, saved lookups): copied only when missing. These
      are the person's files from the first start onwards.
    * site/ program files (app.js, styles.css, fonts, ...): always refreshed,
      so updating the app updates the page.
    * site/ generated files (catalog.js, posters/, people/, ...): copied only
      when missing, so the sample shelf shows on the first start and a rebuilt
      shelf is never replaced by the sample.

    Running the app from the repository (home is the repository) does nothing.
    """
    if bundle.resolve() == home.resolve():
        return
    for src in sorted((bundle / "data").rglob("*")):
        dest = home / "data" / src.relative_to(bundle / "data")
        if src.is_file() and not dest.exists():
            _copy_if_changed(src, dest)
    site_home = home / "site"
    # Decided before copying anything: once a generated file or folder exists,
    # all of it belongs to the person's shelf (no sample portraits mixed in).
    theirs = {name for name in GENERATED_SITE_NAMES if (site_home / name).exists()}
    for src in sorted((bundle / "site").rglob("*")):
        rel = src.relative_to(bundle / "site")
        if src.is_file() and rel.parts[0] not in theirs:
            _copy_if_changed(src, site_home / rel)
    for src_rel, dest_name in HOME_EXTRAS.items():
        src = bundle / src_rel
        if src.is_file() and not (home / dest_name).exists():
            _copy_if_changed(src, home / dest_name)


def start_server() -> tuple[http.server.ThreadingHTTPServer, str]:
    """Serve site/ on this computer only; return the server and its address.

    Uses the usual port so the browser keeps the page's saved settings (they
    belong to the address, port included). If something else already uses
    it, the computer picks a free one instead.
    """
    hosts = frozenset(config.SERVE_LOCAL_NAMES)
    try:
        httpd = server.make_server(config.SERVE_HOST, config.SERVE_PORT, hosts, log_requests=False)
    except OSError:
        httpd = server.make_server(config.SERVE_HOST, 0, hosts, log_requests=False)
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, f"http://{config.SERVE_HOST}:{port}/"


def running_instance(lock: Path) -> str | None:
    """The catalog address of this data folder's app if it is already running.

    Why: double-clicking the app again (normal on Windows; a Mac re-activates
    the running app instead) used to start a second copy. It moved to another
    port, so the page's saved settings vanished, and ran a second rebuilder on
    the same files; collection.py's lock only works within one copy.

    Trusts the lock file only if a server on this computer answers at its
    address with the same random id, so a file left by a crash, or another
    program now on that port, doesn't count.
    """
    try:
        info = json.loads(files.read_text(lock))
        url, token = str(info["url"]), str(info["instance"])
    except (OSError, ValueError, KeyError, TypeError):
        return None
    if not url.startswith(f"http://{config.SERVE_HOST}:"):
        return None
    try:
        with urllib.request.urlopen(url + "api/status", timeout=config.INSTANCE_CHECK_TIMEOUT_S) as resp:
            status = json.loads(resp.read())
    except (OSError, ValueError):
        return None
    return url if isinstance(status, dict) and status.get("instance") == token else None


def claim_instance(lock: Path, url: str) -> str:
    """Record this app as the running one; return its random id."""
    token = secrets.token_hex(8)
    server.INSTANCE_ID = token
    files.write_json(lock, {"url": url, "instance": token})
    return token


def release_instance(lock: Path, token: str) -> None:
    """Remove the lock file on Quit, unless another copy has since claimed it."""
    try:
        if json.loads(files.read_text(lock)).get("instance") == token:
            lock.unlink()
    except (OSError, ValueError, AttributeError):
        pass


def open_folder(path: Path) -> None:
    """Show a folder in Finder / Explorer / the Linux file manager."""
    if sys.platform == "win32":
        os.startfile(path)  # type: ignore[attr-defined]  # Windows-only function
    elif sys.platform == "darwin":
        subprocess.run(["open", str(path)], check=False)
    else:
        subprocess.run(["xdg-open", str(path)], check=False)


class QueueWriter:
    """A file-like object that hands each write to a queue.

    The pipeline reports progress with print(). The window shows those lines
    by reading the queue from tkinter's own thread (tkinter must not be
    touched from the rebuild thread). Also stands in for the missing console
    of a windowed Windows app, where sys.stdout is None and print() fails.
    """

    def __init__(self, q: "queue.Queue[str]") -> None:
        self.q = q

    def write(self, text: str) -> int:
        if text:
            self.q.put(text)
        return len(text)

    def flush(self) -> None:
        pass


def self_test() -> int:
    """Check a built app works without opening a window; return an exit code.

    Run by packaging/build.py right after building (and in GitHub Actions),
    so a missing bundled file or module fails the build, not a person's first
    double-click. Expects SCREENING_ROOM_HOME to point at an empty folder.
    """
    import tkinter  # noqa: F401

    import PIL.Image  # noqa: F401  # the rebuild needs these; make sure they're bundled

    from screening_room import enrich, lookup, people, posters, streaming  # noqa: F401

    # pyproject.toml must be bundled (the spec's file list): it's where the
    # app reads its version, sent to Wikimedia in the User-Agent.
    if config.VERSION == "dev":
        return 4
    prepare_home(config.BUNDLE_ROOT, config.PROJECT_ROOT)
    if not (config.SITE_DIR / "index.html").exists() or not config.SITE_DATA_FILE.exists():
        return 2
    httpd, url = start_server()
    try:
        with urllib.request.urlopen(url, timeout=SELF_TEST_TIMEOUT_S) as resp:  # our own server
            ok = resp.status == 200 and b"<html" in resp.read().lower()
    finally:
        httpd.shutdown()
    return 0 if ok else 3


def _find_tcl_tk() -> None:
    """Point tkinter at Python's own Tcl/Tk files when it can't find them.

    Some uv-installed Pythons look for them in a folder that only existed on
    the machine they were built on ("Can't find a usable init.tcl"). The
    built app carries its own copies, so this is only for `uv run
    screening-room`. An explicit TCL_LIBRARY / TK_LIBRARY always wins.
    """
    if config.FROZEN:
        return
    base = Path(sys.base_prefix)
    for var, pattern, marker in (("TCL_LIBRARY", "tcl8.*", "init.tcl"), ("TK_LIBRARY", "tk8.*", "tk.tcl")):
        if var in os.environ:
            continue
        # lib/ on Mac and Linux, tcl/ on Windows.
        found = sorted(p for folder in ("lib", "tcl") for p in (base / folder).glob(pattern) if (p / marker).exists())
        if found:
            os.environ[var] = str(found[-1])


def window_info(url: str) -> str:
    """The window's facts, one per line.

    The version is here so someone reporting a problem can say which app they
    have; the update bar only names the newer one.
    """
    return f"Catalog: {url}\nCatalog folder: {config.PROJECT_ROOT}\nVersion: {config.VERSION}"


class ControlWindow:
    """The app's window: where the catalog is, and its buttons."""

    def __init__(self, url: str, stop_server: Callable[[], None]) -> None:
        import tkinter as tk
        from tkinter import scrolledtext

        self.url = url
        self.stop_server = stop_server
        self.log_q: queue.Queue[str] = queue.Queue()
        # Last open-page count shown in the log, so each change is reported once.
        self.pages_shown = 0
        self.closing_shown = False

        _find_tcl_tk()
        self.root = tk.Tk()
        self.root.title(config.APP_NAME)
        self.root.geometry(WINDOW_SIZE)
        self.root.protocol("WM_DELETE_WINDOW", self.quit)
        if sys.platform == "darwin":
            # Cmd+Q and the Dock's Quit should stop the server too.
            self.root.createcommand("::tk::mac::Quit", self.quit)
            # Clicking the Dock icon (or opening the app again) shows the window.
            self.root.createcommand("::tk::mac::ReopenApplication", self.show)

        frame = tk.Frame(self.root, padx=14, pady=12)
        frame.pack(fill="both", expand=True)
        tk.Label(frame, text=f"{config.APP_NAME} is running", font=("TkDefaultFont", 15, "bold")).pack(anchor="w")
        tk.Label(frame, text=window_info(url), justify="left").pack(
            anchor="w", pady=(2, 10))

        buttons = tk.Frame(frame)
        buttons.pack(fill="x")
        tk.Button(buttons, text="Open catalog", command=self.open_catalog).pack(side="left")
        self.rebuild_btn = tk.Button(buttons, text="Rebuild catalog", command=self.rebuild)
        self.rebuild_btn.pack(side="left", padx=6)
        tk.Button(buttons, text="Open my catalog folder",
                  command=lambda: open_folder(config.PROJECT_ROOT)).pack(side="left")
        tk.Button(buttons, text="Quit", command=self.quit).pack(side="right")

        tk.Label(frame, justify="left", wraplength=600, text=(
            "To add discs: in the catalog, click \"+ My Collection\" and paste their barcodes. "
            "The catalog updates by itself. Closing the catalog in your browser closes this window "
            "too; Quit stops it straight away.")).pack(
            anchor="w", pady=(10, 6))
        self.log = scrolledtext.ScrolledText(frame, height=10, state="disabled")
        self.log.pack(fill="both", expand=True)
        self.append("Rebuild progress appears here.\n")

    def append(self, text: str) -> None:
        self.log.configure(state="normal")
        self.log.insert("end", text)
        self.log.see("end")
        self.log.configure(state="disabled")

    def poll_log(self) -> None:
        with contextlib.suppress(queue.Empty):
            while True:
                self.append(self.log_q.get_nowait())
        # Greyed out while any rebuild is waiting or running (also those the
        # panel started), so it can't be clicked twice.
        idle = server.REBUILDER.status()["state"] == "idle"
        self.rebuild_btn.configure(state="normal" if idle else "disabled")
        # Closing the catalog in the browser closes the app (the user's choice,
        # 2026-11-28), but never in the middle of a rebuild.
        # Say what the app sees, so the self-closing is never a mystery.
        pages = server.PRESENCE.open_pages()
        if pages != self.pages_shown:
            if pages > self.pages_shown:
                self.append(f"Catalog page opened in your browser ({pages} open).\n")
            elif pages:
                self.append(f"A catalog page was closed ({pages} still open).\n")
            self.pages_shown = pages
            self.closing_shown = False
        gone = server.PRESENCE.closed_for()
        if gone is not None and not pages and not self.closing_shown:
            wait = round(config.PAGE_CLOSE_GRACE_S)
            self.append(f"Catalog closed in your browser. Closing in {wait} seconds "
                        "(open the catalog again to keep it running).\n"
                        if idle else "Catalog closed in your browser. Closing once the rebuild is done.\n")
            self.closing_shown = True
        if idle and gone is not None and gone >= config.PAGE_CLOSE_GRACE_S:
            self.quit()
            return
        self.root.after(LOG_POLL_MS, self.poll_log)

    def open_catalog(self) -> None:
        webbrowser.open(self.url)

    def rebuild(self) -> None:
        """Rebuild now, on the server's one background worker.

        The same worker handles rebuilds the catalog's "+ My Collection"
        panel asks for, so two rebuilds can never run at once.
        """
        if server.REBUILDER.status()["state"] != "idle":
            return
        self.append("\nRebuilding the catalog (looking up new barcodes can take a while)...\n")
        server.REBUILDER.request(delay_s=0)

    def quit(self) -> None:
        self.stop_server()
        self.root.destroy()

    def hide(self) -> None:
        """Start out of the way: the browser is where people look.

        The user's choice (2026-11-28): no window at all. On a Mac the app
        stays in the Dock, and clicking it shows the window again. Windows
        and Linux have no such way back to a hidden window, so there it
        starts minimised to the taskbar instead.
        """
        if sys.platform == "darwin":
            self.root.withdraw()
        else:
            self.root.iconify()

    def show(self) -> None:
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def run(self) -> None:
        sys.stdout = sys.stderr = QueueWriter(self.log_q)  # duck-typed file: write() and flush() are all print() needs
        self.poll_log()
        self.root.mainloop()


def main() -> None:
    """Start the desktop app (or, with --self-test, check a built one)."""
    parser = argparse.ArgumentParser(prog="screening-room", description=main.__doc__)
    parser.add_argument("--self-test", action="store_true", help="check the app works, without a window")
    parser.add_argument("--no-browser", action="store_true", help="don't open the catalog in a browser")
    # parse_known_args: macOS may pass its own arguments (e.g. -psn_...) to apps.
    args, _unknown = parser.parse_known_args()
    if args.self_test:
        sys.exit(self_test())

    # Already running for this data folder: show its catalog and stop here.
    if running := running_instance(config.INSTANCE_FILE):
        webbrowser.open(running)
        return

    prepare_home(config.BUNDLE_ROOT, config.PROJECT_ROOT)
    httpd, url = start_server()
    token = claim_instance(config.INSTANCE_FILE, url)

    def stop() -> None:
        httpd.shutdown()
        release_instance(config.INSTANCE_FILE, token)

    window = ControlWindow(url, stop)
    if not args.no_browser:
        # Hidden only when the browser opens: otherwise nothing would show at all.
        window.hide()
        webbrowser.open(url)
    window.run()


if __name__ == "__main__":
    main()
