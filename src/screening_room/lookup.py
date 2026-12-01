"""Step 1: turn barcodes (UPCs) into product titles via UPCitemdb.

Results are cached in data/upc_lookup.json; re-running only queries UPCs that
are missing from the cache, so adding a new DVD is cheap. Barcodes the
database didn't know are cached as null and asked about again on every run,
because UPCitemdb adds products over time.
"""

import re
import time
from pathlib import Path
from typing import Any

import httpx

from screening_room import config, files, net

# UPC-A is 12 digits; EAN-13 (13) shows up on imported discs.
UPC_PATTERN = re.compile(r"\d{12,13}")


def check_digit_ok(code: str) -> bool:
    """Does the barcode's last digit match the rest (UPC-A / EAN-13 rule)?

    Catches most typos (one wrong digit, two swapped neighbors) before they
    spend one of the barcode database's ~100 free daily lookups.
    Weights 3,1,3,1... run from the digit just left of the check digit.
    """
    *body, check = (int(c) for c in code)
    total = sum(d * (3 if i % 2 == 0 else 1) for i, d in enumerate(reversed(body)))
    return (10 - total % 10) % 10 == check


def read_codes(path: Path, seen: set[str] | None = None) -> list[str]:
    """Barcodes in one list file, ignoring blanks and # comments.

    Duplicates (within the file, or already in `seen`) are dropped, first one
    wins, and lines that aren't 12-13 digit barcodes, or whose check digit is
    wrong, are skipped with a warning, so a typo can't break the build.
    A missing file is an empty list.
    """
    seen = set() if seen is None else seen
    upcs: list[str] = []
    if not path.exists():
        return upcs
    for n, raw in enumerate(files.read_text(path).splitlines(), start=1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        if not UPC_PATTERN.fullmatch(line):
            print(f"  ! {path.name} line {n}: {line!r} isn't a 12-13 digit barcode, skipped")
            continue
        if not check_digit_ok(line):
            print(f"  ! {path.name} line {n}: {line} has a wrong check digit (typo?), skipped")
            continue
        if line in seen:
            print(f"  ! {path.name} line {n}: {line} is listed twice, skipped")
            continue
        seen.add(line)
        upcs.append(line)
    return upcs


def load_upcs() -> list[str]:
    """Every disc the catalog shows: the sample shelf (unless hidden), then yours.

    Every step reads this, so the wall, Links, Trivia and Print all agree on
    what's in the collection.
    """
    from screening_room import collection  # here, not at the top: collection imports this module

    seen: set[str] = set()
    samples = read_codes(config.SAMPLES_FILE, seen) if collection.read_library()["show_samples"] else []
    if not samples:
        # Hidden samples still count as "seen", so a sample code that is also
        # in upcs.txt (an older data folder) doesn't sneak back in.
        seen |= set(read_codes(config.SAMPLES_FILE))
    return samples + read_codes(config.UPC_FILE, seen)


def load_cache() -> dict[str, Any]:
    if config.UPC_CACHE_FILE.exists():
        cache: dict[str, Any] = files.read_json(config.UPC_CACHE_FILE, {})
        return cache
    return {}


def lookup_upc(client: httpx.Client, upc: str) -> dict[str, Any] | None:
    """Return the first product match for a UPC, or None if unknown.

    Throttling (429) is retried after UPC_THROTTLE_WAIT_S, which outlasts the
    trial tier's per-minute window.
    """
    resp = net.get(client, config.UPC_API_URL, params={"upc": upc},
                    retries=2, backoff_s=config.UPC_THROTTLE_WAIT_S)
    if resp.status_code in (400, 404):  # 400 = INVALID_UPC (bad check digit)
        return None
    if resp.status_code != 200:
        raise net.FetchError(f"UPCitemdb answered HTTP {resp.status_code} for {upc}")
    items: list[dict[str, Any]] = resp.json().get("items", [])
    if not items:
        return None
    item = items[0]
    return {
        "title": item.get("title", ""),
        "description": item.get("description", ""),
        "images": item.get("images", []),
    }


def main() -> None:
    cache = load_cache()
    # `cache.get(u) is None` covers both never-asked and asked-but-unknown.
    todo = [u for u in load_upcs() if cache.get(u) is None]
    print(f"{len(todo)} UPC(s) to look up")
    with httpx.Client(
        timeout=config.HTTP_TIMEOUT_S, headers={"User-Agent": config.USER_AGENT}
    ) as client:
        for i, upc in enumerate(todo):
            if i:
                time.sleep(config.UPC_REQUEST_DELAY_S)
            try:
                result = lookup_upc(client, upc)
            except net.FetchError as exc:
                # Leave it uncached so the next run tries again.
                print(f"  {upc} -> lookup failed, will retry next run ({exc})")
                continue
            cache[upc] = result
            print(f"  {upc} -> {result['title'] if result else 'NOT FOUND (will ask again next run)'}")
            # Save after every hit so an interruption loses nothing.
            files.write_json(config.UPC_CACHE_FILE, cache)


if __name__ == "__main__":
    main()
