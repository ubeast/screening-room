"""Record the looping clip at the top of the README (docs/media/screening-room.webp).

    uv run --group demo python demo/make_loop.py

Unlike make_video.py, this records the real catalog in real time: the app's own
server runs on a throwaway copy of the sample shelf, headless Chrome plays the
page, and a short script "uses" it: the featured film's disc, the wall, a film
page, its trailer in the theater, a round of trivia, typing a barcode into
"+ My Collection" (looked up for real, never added) and the printed catalog.
Every screenshot is kept with the moment it was taken, so the clip plays at the
true speed. Needs Chrome and an internet connection (lookups, trailer).

Animated WebP rather than GIF: it loops and plays by itself in every current
browser like a GIF, at about an eighth of the size (4 MB instead of 32 MB here).
"""

import asyncio
import base64
import http.server
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

import websockets
from make_video import CHROME, Page  # same folder

ROOT: Path = Path(__file__).resolve().parents[1]
FRAMES_DIR: Path = ROOT / "output" / "demo" / "loop-frames"
CLIP: Path = ROOT / "docs" / "media" / "screening-room.webp"
WIDTH, HEIGHT = 1440, 900          # a common laptop window
CLIP_WIDTH: int = 900              # README column width; keeps the file small
CLIP_SECONDS: float = 31.0         # the whole tour, then it loops
CLIP_QUALITY: int = 70             # WebP quality: 70 is sharp text at ~4 MB
HTTP_PORT: int = 8796
CDP_PORT: int = 9476
# Must match config.HOME_ENV_VAR: the server's data folder.
HOME_ENV_VAR: str = "SCREENING_ROOM_HOME"
# A film on the sample shelf with a strong cover and a trailer, for the film page and theater.
FILM_UPC: str = "715515189514"     # His Girl Friday
# A real retail barcode that isn't on the sample shelf, typed into "+ My Collection".
DEMO_BARCODE: str = "883929243716"  # Casablanca (DVD)
# Address the printed QR codes would open (any phone-reachable one; only shown in the clip).
PRINT_BASE: str = "http://screening-room.local:8765/"


async def key(page: Page, ch: str) -> None:
    await page.send("Input.dispatchKeyEvent", type="keyDown", key=ch, text=ch)
    await page.send("Input.dispatchKeyEvent", type="keyUp", key=ch)


async def move(page: Page, x: float, y: float) -> None:
    await page.send("Input.dispatchMouseEvent", type="mouseMoved", x=x, y=y)


async def click(page: Page, selector: str) -> None:
    await page.js(f"document.querySelector({json.dumps(selector)})?.click()")


async def record(page: Page) -> list[tuple[Path, float]]:
    """Play the tour while taking screenshots; return (file, seconds) pairs."""
    FRAMES_DIR.mkdir(parents=True, exist_ok=True)
    for old in FRAMES_DIR.glob("*.jpg"):
        old.unlink()
    # (at second, action). Pointer moves and typing happen between steps, below.
    steps = [
        (3.4, lambda: key(page, "1")),                                          # the wall
        (6.0, lambda: page.js(f"location.hash = '#film/{FILM_UPC}'")),          # the film page: case, disc, ticket
        (9.4, lambda: key(page, "t")),                                          # the trailer in the theater
        (13.6, lambda: click(page, "#theaterClose")),
        (13.8, lambda: page.js("history.back()")),
        (14.2, lambda: key(page, "g")),                                         # trivia night
        (15.2, lambda: click(page, "[data-trivia-start]")),
        (17.6, lambda: click(page, ".tq-opt")),
        (19.4, lambda: click(page, "[data-trivia-close]")),
        (19.7, lambda: click(page, "#collectionBtn")),                          # + My Collection
        (21.9, lambda: click(page, "#collLookup")),
        # The print page warns that QR codes made for "localhost" won't open on a phone. Give it a
        # phone-style address first (print.js remembers it in localStorage), so no warning shows.
        (26.9, lambda: page.js(f"localStorage.setItem('screening-room.print.base', {json.dumps(PRINT_BASE)})")),
        (27.0, lambda: page.send("Page.navigate", url=f"http://127.0.0.1:{HTTP_PORT}/print.html")),  # print
    ]
    end = CLIP_SECONDS + 0.3
    frames: list[tuple[Path, float]] = []
    start = time.monotonic()
    step = 0
    typed = 0
    while (now := time.monotonic() - start) < end:
        while step < len(steps) and now >= steps[step][0]:
            await steps[step][1]()
            step += 1
        if 4.0 < now < 5.8:                      # glide over the wall: covers tilt and light up
            k = (now - 4.0) / 1.8
            await move(page, 160 + k * 1100, 560 + 60 * (k - 0.5))
        elif 5.8 <= now < 6.0:
            await move(page, WIDTH - 10, HEIGHT - 10)
        if 20.6 < now < 21.8:                    # type the barcode, a digit at a time
            want = min(len(DEMO_BARCODE), int((now - 20.6) / 1.1 * len(DEMO_BARCODE)) + 1)
            if want > typed:
                typed = want
                await page.js("(() => { const t = document.querySelector('#collInput');"
                              f" t.value = {json.dumps(DEMO_BARCODE[:typed])};"
                              " t.dispatchEvent(new Event('input', {bubbles: true})); })()")
        if now > 28.2:                           # page through the printed catalog
            try:
                await page.js(f"scrollTo(0, {(now - 28.2) * 420:.0f})")
            except RuntimeError:
                pass
        path = FRAMES_DIR / f"{len(frames):05d}.jpg"
        try:
            shot = await page.send("Page.captureScreenshot", format="jpeg", quality=90, optimizeForSpeed=True)
        except RuntimeError:
            # For a moment while the print page loads there's nothing to capture.
            await asyncio.sleep(0.05)
            continue
        path.write_bytes(base64.b64decode(shot["data"]))
        frames.append((path, time.monotonic() - start))
    return frames


def encode(frames: list[tuple[Path, float]]) -> None:
    """Frames with their real timings -> a looping animated WebP."""
    from PIL import Image  # the project's own image library (has WebP support)

    images: list[Image.Image] = []
    durations_ms: list[int] = []
    for (path, t), (_, t_next) in zip(frames, frames[1:] + [(frames[-1][0], frames[-1][1] + 0.05)], strict=True):
        if t - frames[0][1] >= CLIP_SECONDS:
            break
        im = Image.open(path).convert("RGB")
        images.append(im.resize((CLIP_WIDTH, round(im.height * CLIP_WIDTH / im.width)), Image.LANCZOS))
        durations_ms.append(max(20, round((t_next - t) * 1000)))
    CLIP.parent.mkdir(parents=True, exist_ok=True)
    images[0].save(CLIP, save_all=True, append_images=images[1:], duration=durations_ms,
                   loop=0, quality=CLIP_QUALITY, method=6)


def start_server() -> http.server.ThreadingHTTPServer:
    """The app's own server (so "+ My Collection" works) on a throwaway copy of the sample shelf."""
    os.environ[HOME_ENV_VAR] = tempfile.mkdtemp(prefix="sr-loop-")
    sys.path.insert(0, str(ROOT / "src"))
    from screening_room import config, desktop, server  # imported after HOME is set: config reads it

    desktop.prepare_home(config.BUNDLE_ROOT, config.PROJECT_ROOT)
    httpd = server.make_server("127.0.0.1", HTTP_PORT, frozenset(config.SERVE_LOCAL_NAMES), log_requests=False)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


async def main() -> None:
    httpd = start_server()
    chrome = subprocess.Popen(
        [CHROME, "--headless=new", f"--remote-debugging-port={CDP_PORT}", f"--user-data-dir={tempfile.mkdtemp()}",
         "--hide-scrollbars", f"--window-size={WIDTH},{HEIGHT}", "about:blank"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            try:
                tabs = json.load(urllib.request.urlopen(f"http://127.0.0.1:{CDP_PORT}/json"))
                break
            except OSError:
                time.sleep(0.1)
        ws_url = next(t for t in tabs if t["type"] == "page")["webSocketDebuggerUrl"]
        async with websockets.connect(ws_url, max_size=100_000_000) as ws:
            page = Page(ws)
            await page.send("Page.enable")
            await page.send("Emulation.setDeviceMetricsOverride", width=WIDTH, height=HEIGHT, deviceScaleFactor=1, mobile=False)
            await page.send("Page.navigate", url=f"http://127.0.0.1:{HTTP_PORT}/index.html")
            await asyncio.sleep(2.5)          # fonts, covers, first hero film
            await page.js("document.fonts.ready", await_promise=True)
            frames = await record(page)
        encode(frames)
        print(f"{CLIP}  {CLIP.stat().st_size / 1e6:.1f} MB")
    finally:
        chrome.terminate()
        httpd.shutdown()


if __name__ == "__main__":
    asyncio.run(main())
