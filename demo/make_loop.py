"""Record the looping clip at the top of the README (docs/media/screening-room.webp).

    uv run --group demo python demo/make_loop.py

Unlike make_video.py, this records the real catalog (site/, sample shelf) in
real time: headless Chrome plays the page, a short script "uses" it (views,
pointer moves, a film page), and every screenshot is kept with the moment it
was taken, so the clip plays at the true speed. Needs Chrome.

Animated WebP rather than GIF: it loops and plays by itself in every current
browser like a GIF, at about an eighth of the size (4 MB instead of 32 MB here).
"""

import asyncio
import base64
import functools
import http.server
import json
import subprocess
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
CLIP_SECONDS: float = 17.0         # ends just after the film page, then loops
CLIP_QUALITY: int = 70             # WebP quality: 70 is sharp text at ~4 MB
HTTP_PORT: int = 8796
CDP_PORT: int = 9476
# A film on the sample shelf with a strong cover, for the film-page moment.
FILM_UPC: str = "715515189514"     # His Girl Friday


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:  # name set by the base class
        pass


async def key(page: Page, ch: str) -> None:
    await page.send("Input.dispatchKeyEvent", type="keyDown", key=ch, text=ch)
    await page.send("Input.dispatchKeyEvent", type="keyUp", key=ch)


async def move(page: Page, x: float, y: float) -> None:
    await page.send("Input.dispatchMouseEvent", type="mouseMoved", x=x, y=y)


async def record(page: Page) -> list[tuple[Path, float]]:
    """Play the script while taking screenshots; return (file, seconds) pairs."""
    FRAMES_DIR.mkdir(parents=True, exist_ok=True)
    for old in FRAMES_DIR.glob("*.jpg"):
        old.unlink()
    # (at second, action). Pointer sweeps happen between steps.
    steps = [
        (4.2, lambda: key(page, "1")),                      # wall
        (7.4, lambda: key(page, "2")),                      # shelf
        (10.4, lambda: key(page, "3")),                     # reel
        (13.0, lambda: page.js(f"location.hash = '#film/{FILM_UPC}'")),
        (17.0, lambda: page.js("history.back(); scrollTo({top: 0, behavior: 'instant'})")),
    ]
    end = 18.6
    frames: list[tuple[Path, float]] = []
    start = time.monotonic()
    step = 0
    while (now := time.monotonic() - start) < end:
        while step < len(steps) and now >= steps[step][0]:
            await steps[step][1]()
            step += 1
        # Glide the pointer over the wall (covers tilt) and along the shelf (cases slide out).
        if 5.0 < now < 7.3:
            k = (now - 5.0) / 2.3
            await move(page, 160 + k * 1100, 560 + 60 * (k - 0.5))
        elif 8.2 < now < 10.3:
            k = (now - 8.2) / 2.1
            await move(page, 470 + k * 520, 640)
        elif 10.3 <= now < 10.5:
            await move(page, WIDTH - 10, HEIGHT - 10)   # off the films, so no hover label lingers
        path = FRAMES_DIR / f"{len(frames):05d}.jpg"
        shot = await page.send("Page.captureScreenshot", format="jpeg", quality=90, optimizeForSpeed=True)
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


async def main() -> None:
    httpd = http.server.ThreadingHTTPServer(
        ("127.0.0.1", HTTP_PORT), functools.partial(Quiet, directory=str(ROOT / "site")))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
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
