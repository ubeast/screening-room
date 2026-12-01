"""Your collection's files, as the "+ My Collection" panel changes them.

The panel writes exactly what you'd write by hand, so the files stay plain
and editable:

* data/upcs.txt          one line per disc: `<barcode>  # Title (year)`
* data/overrides.json    `{"<barcode>": {"title": ..., "year": ...}}`
* data/library.json      `{"show_samples": true}` ("Remove samples" hides the
                         17 sample films in data/samples.txt; nothing is deleted)

Comments and other entries in these files are kept. Every write goes
through files.py (atomic), under one lock, because the server answers
several browser requests at once.
"""

import re
import threading
from typing import Any

from screening_room import config, files, lookup

# One writer at a time: two quick "Confirm & Add" clicks must not both read
# upcs.txt, each add a line, and the second save drop the first one's line.
_LOCK = threading.Lock()

DEFAULT_LIBRARY: dict[str, Any] = {"show_samples": True}


class CollectionError(ValueError):
    """A request the collection can't carry out (bad barcode, title, ...)."""


def classify(code: str, owned: set[str]) -> str:
    """What a pasted code is: upc, ean, owned, bad_check or not_barcode.

    The page shows the same labels as you type (site/collection.js has the
    same rules); the server checks again before writing anything.
    """
    if not lookup.UPC_PATTERN.fullmatch(code):
        return "not_barcode"
    if not lookup.check_digit_ok(code):
        return "bad_check"
    if code in owned:
        return "owned"
    return "upc" if len(code) == 12 else "ean"


def _migrate() -> None:
    """Data folders from before the panel listed the samples in upcs.txt.

    Runs once, when library.json doesn't exist yet: takes the sample codes
    out of upcs.txt (they now live in samples.txt), so hiding the samples
    hides all of them. Your own lines and comments are untouched.
    """
    samples = set(lookup.read_codes(config.SAMPLES_FILE))
    if samples and config.UPC_FILE.exists():
        lines = files.read_text(config.UPC_FILE).splitlines()
        kept = [ln for ln in lines if ln.split("#", 1)[0].strip() not in samples]
        if len(kept) != len(lines):
            files.write_text(config.UPC_FILE, "\n".join(kept) + "\n")
    files.write_json(config.LIBRARY_FILE, DEFAULT_LIBRARY)


def read_library() -> dict[str, Any]:
    """Collection settings, creating library.json (and migrating) the first time."""
    with _LOCK:
        if not config.LIBRARY_FILE.exists():
            _migrate()
        data = files.read_json(config.LIBRARY_FILE, {})
    return {**DEFAULT_LIBRARY, **(data if isinstance(data, dict) else {})}


def set_show_samples(show: bool) -> None:
    library = read_library()
    with _LOCK:
        files.write_json(config.LIBRARY_FILE, {**library, "show_samples": bool(show)})


def sample_codes() -> list[str]:
    return lookup.read_codes(config.SAMPLES_FILE)


def own_codes() -> list[str]:
    return lookup.read_codes(config.UPC_FILE)


def read_overrides() -> dict[str, Any]:
    """overrides.json, with a plain message if hand edits broke it."""
    try:
        data = files.read_json(config.OVERRIDES_FILE, {})
    except ValueError as exc:  # json.JSONDecodeError
        raise CollectionError(f"overrides.json can't be read ({exc}); fix it by hand first") from None
    if not isinstance(data, dict):
        raise CollectionError("overrides.json should be one { ... } object")
    return data


def own_discs() -> list[dict[str, Any]]:
    """Your discs, newest first, with the title and year the panel shows."""
    overrides = read_overrides()
    discs = []
    for upc in reversed(own_codes()):
        entry = overrides.get(upc, {})
        discs.append({"upc": upc, "title": entry.get("title"), "year": entry.get("year")})
    return discs


def _check_film(title: Any, year: Any) -> tuple[str, int]:
    if not isinstance(title, str) or not title.strip():
        raise CollectionError("a title is needed")
    if isinstance(year, bool) or not isinstance(year, int) or not 1870 <= year <= 2100:
        raise CollectionError("a year like 1963 is needed")
    # One line in upcs.txt: no line breaks or # sneaking into the comment.
    return re.sub(r"[\r\n#]+", " ", title).strip(), year


def add_disc(upc: str, title: Any, year: Any) -> None:
    """Add a disc: its line in upcs.txt and its title/year in overrides.json.

    Adding a disc that's already yours updates its title/year (an "Undo"
    after Remove, or a correction). Other override fields are kept.
    """
    if classify(upc, set()) not in ("upc", "ean"):
        raise CollectionError(f"{upc!r} isn't a valid barcode")
    if upc in sample_codes():
        raise CollectionError("that barcode is one of the sample films; show the samples instead")
    title, year = _check_film(title, year)
    with _LOCK:
        overrides = read_overrides()
        overrides[upc] = {**overrides.get(upc, {}), "title": title, "year": year}
        text = files.read_text(config.UPC_FILE) if config.UPC_FILE.exists() else ""
        if upc not in own_codes():
            text = (text if not text or text.endswith("\n") else text + "\n") + f"{upc}  # {title} ({year})\n"
            files.write_text(config.UPC_FILE, text)
        files.write_json(config.OVERRIDES_FILE, overrides)


def remove_disc(upc: str) -> dict[str, Any]:
    """Take a disc out of both files; return its old override (for Undo)."""
    if upc not in own_codes():
        raise CollectionError("that barcode isn't one of your discs")
    with _LOCK:
        overrides = read_overrides()
        old = overrides.pop(upc, {})
        lines = files.read_text(config.UPC_FILE).splitlines()
        files.write_text(config.UPC_FILE, "".join(
            ln + "\n" for ln in lines if ln.split("#", 1)[0].strip() != upc))
        files.write_json(config.OVERRIDES_FILE, overrides)
    return {"upc": upc, "title": old.get("title"), "year": old.get("year")}
