"""Step 3: pick, download and normalize cover art, then extract a palette.

Cover choice, best first:
  1. `cover_url` in data/overrides.json (optional `cover_crop_top` fraction
     trims a banner, e.g. a "BLU-RAY + DVD" strip).
  2. Retailer scans of the *actual DVD case* that the barcode lookup returned
     (Target / Best Buy / Walmart serve these at 1000px+). We request large
     renditions, trim the white product-photo border, and keep the largest
     image whose shape matches a DVD keep-case.
  3. The Wikipedia theatrical poster (low-res, fair-use sized ~250px).

Every cover is center-cropped to the DVD keep-case ratio so the grid is
perfectly uniform, then saved to site/posters/<upc>.jpg.

Results go to data/covers.json (this step's file only; see site_data.py),
including which `cover_url` / `cover_crop_top` produced each cover and which
film it was for. When you change either override, or a barcode is re-added
as a different film (a wrong match corrected), the next run notices and picks
the cover again; no need to delete the old image by hand. Entries of discs
no longer in the catalog are kept, so a removed-then-re-added disc is still
recognised (their images are small and stay in posters/).

Palettes are computed here rather than in the browser so the page can tint
itself even when opened from file:// (where <canvas> reads are blocked).
"""

import colorsys
import io
import json
import re
from typing import Any
from urllib.parse import urlsplit

import httpx
from PIL import Image, ImageChops

from screening_room import config, files, net, site_data

Rgb = tuple[int, int, int]


# ------------------------------------------------------------- cover art ---

def on_host(url: str, domain: str) -> bool:
    """Is `url` an https/http link served by `domain` or one of its subdomains?

    Checks the parsed hostname, not the text: these URLs come from a third-
    party barcode database, and a substring test would accept something like
    https://evil.example/scene7.com/x.jpg.
    """
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    return parts.scheme in ("http", "https") and (host == domain or host.endswith("." + domain))


def retailer_variant(url: str) -> str | None:
    """Rewrite a retailer thumbnail URL to request a large, unpadded rendition."""
    if on_host(url, "scene7.com"):  # Target
        return re.sub(r"\?.*$", "", url) + f"?wid={config.COVER_FETCH_PX}&fmt=pjpeg&qlt=90"
    if on_host(url, "bbystatic.com"):  # Best Buy
        px = config.COVER_FETCH_PX
        return url.split(";")[0] + f";maxHeight={px};maxWidth={px}"
    if on_host(url, "walmartimages.com"):  # strip the square white-padding params
        return url.split("?")[0]
    return None


def trim_white(img: Image.Image) -> Image.Image:
    """Crop away the flat white background retailers put around products."""
    bg = Image.new("RGB", img.size, (255, 255, 255))
    mask = ImageChops.difference(img, bg).convert("L").point(
        lambda p: 255 if p > config.WHITE_TRIM_THRESHOLD else 0
    )
    box = mask.getbbox()
    return img.crop(box) if box else img


def decode_image(raw: bytes) -> Image.Image | None:
    """Decode downloaded bytes, or None if they aren't a usable image.

    Catches Pillow's DecompressionBombError too: a small file that expands
    to a gigantic image would otherwise crash the build (it isn't an OSError).
    Pillow only raises that error above twice its pixel limit and merely
    warns below it, so the size is also checked here, from the header,
    before any pixels are decoded.
    """
    try:
        img = Image.open(io.BytesIO(raw))
        if img.width * img.height > config.MAX_IMAGE_PIXELS:
            return None
        img.load()
        return img
    except (OSError, ValueError, Image.DecompressionBombError):
        return None


def jpeg_bytes(img: Image.Image, quality: int) -> bytes:
    """Encode as a progressive JPEG in memory.

    Images are encoded first and then written with files.write_bytes (temp
    file + rename). Saving straight to the final name meant a build stopped
    mid-save left a truncated JPEG that later runs took for a finished
    cover, and then crashed on when reading its palette.
    """
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=quality, optimize=True, progressive=True)
    return buf.getvalue()


def fetch_image(client: httpx.Client, url: str) -> Image.Image | None:
    # Wikimedia requires an identifying UA; retailer CDNs want a browser one.
    ua = config.USER_AGENT if on_host(url, "wikimedia.org") else config.BROWSER_UA
    raw = net.fetch_bytes(client, url, headers={"User-Agent": ua})
    img = decode_image(raw) if raw else None
    return img.convert("RGB") if img else None


def looks_like_cover(img: Image.Image) -> bool:
    ratio = img.height / img.width
    lo, hi = config.COVER_RATIO_RANGE
    return lo <= ratio <= hi and img.width >= config.COVER_MIN_W


def edge_color(img: Image.Image, rows: tuple[int, int]) -> Rgb:
    """Average color of a horizontal band (used to extend a cover seamlessly)."""
    band = img.crop((0, rows[0], img.width, rows[1])).resize((1, 1), Image.Resampling.BOX)
    r, g, b = band.getpixel((0, 0))  # type: ignore[misc]
    return (r, g, b)


def crop_to_ratio(img: Image.Image, ratio: float) -> Image.Image:
    """Make height/width == ratio.

    Too tall -> center-crop. Too wide -> if only slightly, crop the sides; if
    noticeably (collector's-edition slipcovers), pad top/bottom with the
    cover's own edge colors instead so title lettering at the sides survives.
    """
    w, h = img.size
    if h / w < ratio - config.COVER_PAD_TOLERANCE:
        new_h = round(w * ratio)
        pad = new_h - h
        canvas = Image.new("RGB", (w, new_h))
        top_band = max(2, h // 60)
        top_c, bot_c = edge_color(img, (0, top_band)), edge_color(img, (h - top_band, h))
        canvas.paste(Image.new("RGB", (w, pad // 2 + 1), top_c), (0, 0))
        canvas.paste(Image.new("RGB", (w, pad - pad // 2 + 1), bot_c), (0, pad // 2 + h - 1))
        canvas.paste(img, (0, pad // 2))
        return canvas
    if h / w > ratio:
        new_h = round(w * ratio)
        top = (h - new_h) // 2
        return img.crop((0, top, w, top + new_h))
    new_w = round(h / ratio)
    left = (w - new_w) // 2
    return img.crop((left, 0, left + new_w, h))


def choose_cover(client: httpx.Client, movie: dict[str, Any],
                 upc_hit: dict[str, Any] | None) -> tuple[Image.Image, str] | None:
    if url := movie.get("cover_url"):
        img = fetch_image(client, url)
        if img:
            img = trim_white(img)
            if frac := movie.get("cover_crop_top"):
                img = img.crop((0, round(img.height * frac), img.width, img.height))
            return img, url

    best: tuple[Image.Image, str] | None = None
    for raw in (upc_hit or {}).get("images", []):
        url = retailer_variant(raw)
        if not url:
            continue
        img = fetch_image(client, url)
        if img is None:
            continue
        img = trim_white(img)
        if looks_like_cover(img) and (best is None or img.width > best[0].width):
            best = (img, url)
    if best:
        return best

    if (src := movie.get("poster_wiki")) and (img := fetch_image(client, src)):
        return img, src
    return None


# --------------------------------------------------------------- palette ---

def to_hex(rgb: Rgb) -> str:
    return "#{:02x}{:02x}{:02x}".format(*rgb)


def adjust(rgb: Rgb, *, min_l: float | None = None, max_l: float | None = None,
           min_s: float | None = None) -> Rgb:
    """Clamp lightness/saturation in HLS space (keeps hue intact)."""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    if min_l is not None:
        l = max(l, min_l)
    if max_l is not None:
        l = min(l, max_l)
    if min_s is not None:
        s = max(s, min_s)
    r, g, b = colorsys.hls_to_rgb(h, l, s)
    return (round(r * 255), round(g * 255), round(b * 255))


def palette(img: Image.Image) -> dict[str, str]:
    """Pick a vivid accent and a deep background tone from the cover.

    Accent = quantized color with the best saturation x presence score,
    lifted so it reads on a near-black UI. Deep = darkened dominant color for
    ambient gradients. Spine = mid-dark accent for the shelf view.
    """
    small = img.convert("RGB").resize((80, 112))
    q = small.quantize(colors=config.PALETTE_COLORS, method=Image.Quantize.MEDIANCUT)
    pal = q.getpalette() or []
    counts = sorted(q.getcolors() or [], reverse=True)  # [(count, index)]
    total = sum(c for c, _ in counts) or 1
    rgb_at = lambda i: (pal[i * 3], pal[i * 3 + 1], pal[i * 3 + 2])
    scored: list[tuple[float, Rgb]] = []
    for count, idx in counts:
        _, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb_at(idx)))
        vivid = s * max(0.0, 1 - abs(l - 0.5) * 1.6)  # favor saturated mid-tones
        scored.append((vivid * (count / total) ** 0.35, rgb_at(idx)))
    accent = max(scored)[1]
    dominant = rgb_at(counts[0][1])
    return {
        "accent": to_hex(adjust(accent, min_l=0.55, max_l=0.72, min_s=0.45)),
        "deep": to_hex(adjust(dominant, max_l=0.14, min_s=0.25)),
        "spine": to_hex(adjust(accent, min_l=0.22, max_l=0.36)),
    }


# ------------------------------------------------------------------ main ---

def override_key(movie: dict[str, Any]) -> str:
    """The cover overrides a saved cover was made from (to notice edits)."""
    return json.dumps([movie.get("cover_url"), movie.get("cover_crop_top")])


def film_key(movie: dict[str, Any]) -> str:
    """Which film a saved cover shows (a separate field from `key`, so covers
    saved before it existed are adopted rather than all fetched again)."""
    return f"{movie.get('title')} ({movie.get('year')})"


def main() -> None:
    catalog: list[dict[str, Any]] = files.read_json(config.CATALOG_FILE, [])
    upc_cache: dict[str, Any] = files.read_json(config.UPC_CACHE_FILE, {})
    old: dict[str, dict[str, Any]] = files.read_json(config.COVERS_FILE, {})
    covers: dict[str, dict[str, Any]] = {}
    config.POSTER_DIR.mkdir(parents=True, exist_ok=True)

    with httpx.Client(timeout=config.HTTP_TIMEOUT_S, follow_redirects=True,
                      headers={"User-Agent": config.BROWSER_UA}) as client:
        for m in catalog:
            dest = config.POSTER_DIR / f"{m['upc']}.jpg"
            key, film = override_key(m), film_key(m)
            # An image with no record (made before covers.json existed) is
            # adopted as matching today's overrides rather than refetched.
            entry = old.get(m["upc"]) or ({"key": key} if dest.exists() else {})
            same_film = entry.get("film", film) == film
            if dest.exists() and entry.get("key") == key and same_film:
                cover = {**entry, "film": film}
            else:
                cover = {"key": key, "film": film}
                picked = choose_cover(client, m, upc_cache.get(m["upc"]))
                if picked:
                    img, src = picked
                    img = crop_to_ratio(img, config.COVER_RATIO)
                    img.thumbnail((config.POSTER_MAX_W, round(config.POSTER_MAX_W * config.COVER_RATIO)))
                    files.write_bytes(dest, jpeg_bytes(img, config.POSTER_JPEG_QUALITY))
                    cover["cover_source"] = src
                elif dest.exists() and same_film:
                    # Overrides changed but nothing new could be fetched: keep
                    # the old cover, and try again next run.
                    cover = {**entry, "key": entry.get("key")}
                    print(f"    ! couldn't fetch a new cover for {m['title']}; kept the old one")
                elif dest.exists():
                    # Another film's cover: never show it on this one.
                    dest.unlink()
                    print(f"    ! no cover found for {m['title']}; removed the previous film's")
            size: tuple[int, int] | None = None
            if dest.exists():
                cover["poster"] = f"posters/{dest.name}"
                with Image.open(dest) as img:
                    cover["palette"] = palette(img)
                    size = img.size
                covers[m["upc"]] = cover
            accent = cover.get("palette", {}).get("accent", "-------")
            print(f"  {accent}  {size or 'NO COVER'}  {m['title']}")

    # Keep entries for discs not in the catalog (removed, or samples hidden):
    # see the module docstring. The page only reads entries of catalog films.
    files.write_json(config.COVERS_FILE, {**{u: e for u, e in old.items() if u not in covers}, **covers})
    site_data.publish()


if __name__ == "__main__":
    main()
