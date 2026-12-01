"""upcs.txt parsing, covers merge, cover-change detection, link building."""

import json
from pathlib import Path

from screening_room import lookup, people, posters, site_data


def test_load_upcs_skips_comments_typos_and_duplicates(data_dir: Path) -> None:
    (data_dir / "upcs.txt").write_text(
        "# my discs\n053939273427\n\n085391176428  # Gladiator\nnot-a-upc\n053939273427\n1234\n"
    )
    assert lookup.load_upcs() == ["053939273427", "085391176428"]


def test_publish_merges_covers_into_site_catalog(data_dir: Path) -> None:
    (data_dir / "catalog.json").write_text(json.dumps([{"upc": "1", "title": "A"}, {"upc": "2", "title": "B"}]))
    (data_dir / "covers.json").write_text(json.dumps({"1": {"key": "x", "poster": "posters/1.jpg",
                                                            "palette": {"accent": "#fff"}}}))
    site_data.publish()
    text = (data_dir / "catalog.js").read_text()
    films = json.loads(text[text.index("=") + 1:].strip().rstrip(";"))
    assert films[0] == {"upc": "1", "title": "A", "poster": "posters/1.jpg", "palette": {"accent": "#fff"}}
    assert films[1] == {"upc": "2", "title": "B"}  # no cover yet, still listed; "key" never leaks


def test_override_key_changes_with_cover_overrides() -> None:
    base = {"upc": "1", "title": "A"}
    assert posters.override_key(base) != posters.override_key({**base, "cover_url": "https://x/y.jpg"})
    assert posters.override_key({**base, "cover_url": "u"}) != \
        posters.override_key({**base, "cover_url": "u", "cover_crop_top": 0.1})


def test_wiki_url_encodes_quotes() -> None:
    assert people.wiki_url("Catherine O'Hara") == "https://en.wikipedia.org/wiki/Catherine_O'Hara"
    assert '"' not in people.wiki_url('"Weird Al" Yankovic')
