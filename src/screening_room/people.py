"""Step 4: build the people index (actors + directors) with portraits.

For every person referenced by the catalog's `cast` / `directors`:
  * Wikidata  -> portrait file (P18), birth/death dates (year, plus the full
                 date when known, for birthdays), English Wikipedia page.
  * Commons   -> a 500px thumbnail plus author + license for attribution
                 (Commons images are freely licensed, but most licenses
                 require crediting the photographer; the site shows this).
  * Pillow    -> center/top-weighted crop to a uniform 4:5 card portrait,
                 cached at site/people/<wikidata-id>.jpg.

Writes site/people.js as `window.PEOPLE = {qid: {...}}`. Re-runs only
download portraits that are missing, or whose Wikidata photo has changed
since (tracked in data/portraits.json). Delete a file to force a refresh.

Note: these are real-life portraits of the performers. Freely licensed images
of actors *in character* (film stills) essentially don't exist; stills are
copyrighted by the studios.
"""

import json
import re
import time
from html import unescape
from typing import Any
from urllib.parse import quote

import httpx
from PIL import Image, ImageOps

from screening_room import config, files, net
from screening_room.enrich import is_qid
from screening_room.net import get_json
from screening_room.posters import decode_image, jpeg_bytes

Person = dict[str, Any]


def collect_people(catalog: list[dict[str, Any]]) -> dict[str, Person]:
    """Invert the catalog: person id -> name + the films they're credited on."""
    people: dict[str, Person] = {}
    for film in catalog:
        for d in film.get("directors", []):
            if not is_qid(d.get("id")):
                continue
            p = people.setdefault(d["id"], {"id": d["id"], "name": d["name"], "credits": []})
            p["credits"].append({"upc": film["upc"], "job": "director"})
        for billing, c in enumerate(film.get("cast", [])):
            if not is_qid(c.get("id")):
                continue
            p = people.setdefault(c["id"], {"id": c["id"], "name": c["name"], "credits": []})
            p["credits"].append({"upc": film["upc"], "job": "actor",
                                 "character": c.get("character"), "billing": billing})
    return people


def year_of(claims: dict[str, Any], prop: str) -> int | None:
    for st in claims.get(prop, []):
        t = st["mainsnak"].get("datavalue", {}).get("value", {}).get("time")
        if t and (m := re.match(r"[+-](\d{4})", t)):
            return int(m.group(1))
    return None


def date_of(claims: dict[str, Any], prop: str) -> str | None:
    """Full ISO date ("1956-07-09") when Wikidata knows the day, else None.

    Powers the site's "born on this day" birthdays; year-only values are
    common for lesser-known people and are simply skipped.
    """
    for st in claims.get(prop, []):
        val = st["mainsnak"].get("datavalue", {}).get("value", {})
        m = re.match(r"\+(\d{4}-\d{2}-\d{2})", val.get("time", ""))
        if m and val.get("precision", 0) >= config.WIKIDATA_DAY_PRECISION:
            return m.group(1)
    return None


def fetch_wikidata(client: httpx.Client, ids: list[str]) -> dict[str, dict[str, Any]]:
    """Portrait filename, birth/death year and enwiki link per person id."""
    out: dict[str, dict[str, Any]] = {}
    step = config.WIKIDATA_BATCH
    for i in range(0, len(ids), step):
        data = get_json(client, config.WIKIDATA_API_URL, params={
            "action": "wbgetentities", "ids": "|".join(ids[i:i + step]),
            "props": "claims|sitelinks", "sitefilter": "enwiki", "format": "json",
        })
        for qid, ent in data.get("entities", {}).items():
            claims = ent.get("claims", {})
            image = next((s["mainsnak"]["datavalue"]["value"] for s in claims.get("P18", [])
                          if "datavalue" in s["mainsnak"]), None)
            wiki = ent.get("sitelinks", {}).get("enwiki", {}).get("title")
            out[qid] = {
                "image_file": image,
                "born": year_of(claims, "P569"),
                "died": year_of(claims, "P570"),
                "born_date": date_of(claims, "P569"),
                "died_date": date_of(claims, "P570"),
                "wikipedia": wiki_url(wiki) if wiki else None,
            }
        time.sleep(config.WIKI_REQUEST_DELAY_S)
    return out


def wiki_url(title: str) -> str:
    """English Wikipedia link for a page title, percent-encoded.

    Keeps the characters Wikipedia itself shows unencoded so links stay
    readable; anything else (quotes, spaces, ?, #) is encoded.
    """
    return config.WIKIPEDIA_PAGE_URL + quote(title.replace(" ", "_"), safe="_(),'!:-.")


def strip_html(s: str) -> str:
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", "", s or ""))).strip()


def fetch_commons(client: httpx.Client, file_names: list[str]) -> dict[str, dict[str, str]]:
    """Thumbnail URL + attribution for Commons files, 50 titles per request."""
    out: dict[str, dict[str, str]] = {}
    step = config.WIKIDATA_BATCH
    for i in range(0, len(file_names), step):
        batch = file_names[i:i + step]
        data = get_json(client, config.COMMONS_API_URL, params={
            "action": "query", "titles": "|".join(f"File:{f}" for f in batch),
            "prop": "imageinfo", "iiprop": "url|extmetadata",
            "iiurlwidth": config.PORTRAIT_FETCH_W,
            "iiextmetadatafilter": "Artist|LicenseShortName|LicenseUrl", "format": "json",
        })
        # The API normalizes titles (underscores, capitalization); map them back.
        norm = {n["to"]: n["from"] for n in data.get("query", {}).get("normalized", [])}
        for page in data.get("query", {}).get("pages", {}).values():
            info = (page.get("imageinfo") or [{}])[0]
            if not info.get("thumburl"):
                continue
            title = norm.get(page["title"], page["title"]).removeprefix("File:")
            meta = info.get("extmetadata", {})
            out[title.replace("_", " ")] = {
                "thumb": info["thumburl"],
                "source": info.get("descriptionurl", ""),
                "artist": strip_html(meta.get("Artist", {}).get("value", "")),
                "license": strip_html(meta.get("LicenseShortName", {}).get("value", "")),
            }
        time.sleep(config.WIKI_REQUEST_DELAY_S)
    return out


def crop_portrait(img: Image.Image) -> Image.Image:
    """4:5 crop biased toward the top, where faces almost always are."""
    img = ImageOps.exif_transpose(img).convert("RGB")
    tw, th = config.PORTRAIT_SIZE
    target = tw / th
    w, h = img.size
    if w / h > target:  # too wide: center horizontally
        nw = round(h * target)
        img = img.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))
    else:               # too tall: keep the top ~15% of the excess above the crop
        nh = round(w / target)
        top = round((h - nh) * 0.15)
        img = img.crop((0, top, w, top + nh))
    return img.resize(config.PORTRAIT_SIZE, Image.Resampling.LANCZOS)


def main() -> None:
    catalog: list[dict[str, Any]] = files.read_json(config.CATALOG_FILE, [])
    sources: dict[str, str] = files.read_json(config.PORTRAITS_FILE, {})
    people = collect_people(catalog)
    config.PEOPLE_DIR.mkdir(parents=True, exist_ok=True)
    print(f"  {len(people)} people across {len(catalog)} films")

    with httpx.Client(timeout=config.HTTP_TIMEOUT_S, follow_redirects=True,
                      headers={"User-Agent": config.USER_AGENT}) as client:
        wd = fetch_wikidata(client, sorted(people))
        image_files = sorted({v["image_file"] for v in wd.values() if v["image_file"]})
        commons = fetch_commons(client, image_files)

        got = 0
        for qid, person in people.items():
            info = wd.get(qid, {})
            person.update({k: info.get(k) for k in ("born", "died", "born_date", "died_date", "wikipedia")})
            dest = config.PEOPLE_DIR / f"{qid}.jpg"
            image_file = info.get("image_file") or ""
            cm = commons.get(image_file.replace("_", " "))
            # A portrait with no record (made before portraits.json existed)
            # is adopted as matching today's photo rather than refetched.
            if dest.exists():
                sources.setdefault(qid, image_file)
            if cm and (not dest.exists() or sources.get(qid) != image_file):
                raw = net.fetch_bytes(client, cm["thumb"])
                img = decode_image(raw) if raw else None
                if img:
                    files.write_bytes(dest, jpeg_bytes(crop_portrait(img), config.PORTRAIT_JPEG_QUALITY))
                    sources[qid] = image_file
                time.sleep(config.PORTRAIT_DOWNLOAD_DELAY_S)
            if dest.exists():
                got += 1
                person["photo"] = f"people/{dest.name}"
                if cm and sources.get(qid) == image_file:  # credit must match the saved photo
                    person["photo_credit"] = {k: cm[k] for k in ("artist", "license", "source")}

    print(f"  portraits: {got}/{len(people)}")
    files.write_json(config.PORTRAITS_FILE, sources, sort_keys=True)
    files.write_text(
        config.PEOPLE_DATA_FILE,
        "// Generated by `uv run dvd-build`. People index: actors + directors.\n"
        f"window.PEOPLE = {json.dumps(people, ensure_ascii=False)};\n"
    )


if __name__ == "__main__":
    main()
