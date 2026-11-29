"""Record demo/slideshow.html into an MP4, frame by frame.

    uv run --group demo python demo/make_video.py            # the whole video
    uv run --group demo python demo/make_video.py --stills 5 12.5 40   # check single frames

Needs Google Chrome and ffmpeg (Homebrew: `brew install ffmpeg`). The pictures
come from output/screenshots/ (git-ignored, sample shelf only).

How: serve the project over a local port, open the page in headless Chrome
through its debugging protocol, and for each frame call window.renderAt(t),
take a screenshot and pipe it into ffmpeg. The page never animates on its
own, so a slow computer gives the same video, just more slowly.
"""

import argparse
import asyncio
import base64
import functools
import http.server
import json
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

import websockets

ROOT: Path = Path(__file__).resolve().parents[1]
OUT_DIR: Path = ROOT / "output" / "demo"
VIDEO: Path = OUT_DIR / "screening-room-demo.mp4"
PAGE: str = "demo/slideshow.html"
CHROME: str = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
WIDTH, HEIGHT = 1920, 1080
FPS: int = 30
JPEG_QUALITY: int = 92
# Free local ports for the file server and Chrome's debugging connection.
HTTP_PORT: int = 8793
CDP_PORT: int = 9475


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:  # name set by the base class
        pass


def serve() -> http.server.ThreadingHTTPServer:
    httpd = http.server.ThreadingHTTPServer(
        ("127.0.0.1", HTTP_PORT), functools.partial(Quiet, directory=str(ROOT)))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


class Page:
    """Just enough of Chrome's debugging protocol: send a command, get its answer."""

    def __init__(self, ws: websockets.ClientConnection) -> None:
        self.ws = ws
        self.n = 0

    async def send(self, method: str, **params: object) -> dict:
        self.n += 1
        my = self.n
        await self.ws.send(json.dumps({"id": my, "method": method, "params": params}))
        while True:
            msg = json.loads(await self.ws.recv())
            if msg.get("method") == "Runtime.exceptionThrown":
                raise RuntimeError(msg["params"]["exceptionDetails"])
            if msg.get("id") == my:
                if "error" in msg:
                    raise RuntimeError(msg["error"])
                return msg.get("result", {})

    async def js(self, expr: str, await_promise: bool = False) -> object:
        r = await self.send("Runtime.evaluate", expression=expr, awaitPromise=await_promise, returnByValue=True)
        return r.get("result", {}).get("value")

    async def frame(self, t: float, fmt: str = "jpeg") -> bytes:
        await self.js(f"renderAt({t})")
        r = await self.send("Page.captureScreenshot", format=fmt, quality=JPEG_QUALITY, optimizeForSpeed=True)
        return base64.b64decode(r["data"])


async def run(stills: list[float]) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    httpd = serve()
    chrome = subprocess.Popen(
        [CHROME, "--headless=new", f"--remote-debugging-port={CDP_PORT}", f"--user-data-dir={tempfile.mkdtemp()}",
         "--hide-scrollbars", "--force-device-scale-factor=1", f"--window-size={WIDTH},{HEIGHT}", "about:blank"],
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
            await page.send("Runtime.enable")
            await page.send("Page.enable")
            await page.send("Emulation.setDeviceMetricsOverride", width=WIDTH, height=HEIGHT, deviceScaleFactor=1, mobile=False)
            await page.send("Page.navigate", url=f"http://127.0.0.1:{HTTP_PORT}/{PAGE}")
            for _ in range(100):
                if await page.js("typeof window.ready === 'object'"):
                    break
                await asyncio.sleep(0.1)
            total = float(await page.js("window.ready", await_promise=True))

            if stills:
                for t in stills:
                    dest = OUT_DIR / f"still-{t:06.2f}.png"
                    dest.write_bytes(await page.frame(t, "png"))
                    print(dest)
                return

            ffmpeg = shutil.which("ffmpeg")
            if not ffmpeg:
                sys.exit("ffmpeg not found. Install it with: brew install ffmpeg")
            frames = int(total * FPS)
            enc = subprocess.Popen(
                [ffmpeg, "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg",
                 "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p",
                 "-movflags", "+faststart", str(VIDEO)],
                stdin=subprocess.PIPE)
            assert enc.stdin is not None
            started = time.monotonic()
            for i in range(frames):
                enc.stdin.write(await page.frame(i / FPS))
                if i % (FPS * 10) == 0:
                    print(f"  {i / FPS:5.1f}s of {total:.1f}s  ({time.monotonic() - started:.0f}s elapsed)", flush=True)
            enc.stdin.close()
            if enc.wait() != 0:
                sys.exit("ffmpeg failed")
            print(f"Video: {VIDEO}  ({total:.1f}s, {frames} frames)")
    finally:
        chrome.terminate()
        httpd.shutdown()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--stills", nargs="*", type=float, default=[], help="save these moments (seconds) as PNGs instead")
    args = parser.parse_args()
    asyncio.run(run(args.stills))


if __name__ == "__main__":
    main()
