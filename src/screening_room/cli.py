"""`dvd-build`: the one-shot pipeline. (`dvd-serve` lives in server.py.)"""

import argparse

from screening_room import config, enrich, lookup, people, posters, streaming


def run_pipeline(refresh: bool = False) -> None:
    """Barcodes -> metadata -> covers/palettes -> people -> streaming.

    Shared by `dvd-build` and the server's background rebuild (the panel and
    the desktop app's "Rebuild catalog" button).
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
    streaming.main(refresh=refresh)


def build() -> None:
    """Run the full pipeline: barcodes -> metadata -> covers/palettes -> people -> streaming."""
    parser = argparse.ArgumentParser(prog="dvd-build", description=build.__doc__)
    parser.add_argument("--refresh", action="store_true",
                        help="ignore saved Wikipedia/Wikidata results and fetch every film again")
    args = parser.parse_args()
    run_pipeline(refresh=args.refresh)
    print(f"Done. Run `uv run dvd-serve` or open {config.SITE_DIR / 'index.html'}")
