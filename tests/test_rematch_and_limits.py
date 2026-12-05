"""A disc re-matched to another film, TMDB trouble, and the barcode database's daily limit.

Added after the second review (2026-12-05): each test is a case that used to
go wrong (see CHANGELOG).
"""

import datetime as dt
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
import pytest
from PIL import Image

from screening_room import config, lookup, match, net, posters, streaming

MakeClient = Callable[[Callable[[httpx.Request], httpx.Response]], httpx.Client]
UPC = "053939273427"


# ------------------------------------------------------------- covers ---

@pytest.fixture
def cover_dirs(data_dir: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(config, "POSTER_DIR", data_dir / "posters")
    monkeypatch.setattr(posters.site_data, "publish", lambda: None)
    return data_dir


def run_posters(data_dir: Path, monkeypatch: pytest.MonkeyPatch, title: str, color: tuple[int, int, int] | None) -> None:
    """One posters run for a one-film catalog; `color` is the cover found (None: none found)."""
    (data_dir / "catalog.json").write_text(json.dumps([{"upc": UPC, "title": title, "year": 1950}]))
    picked = (Image.new("RGB", (500, 707), color), "https://x/c.jpg") if color else None
    monkeypatch.setattr(posters, "choose_cover", lambda client, m, hit: picked)
    posters.main()


def test_rematched_disc_gets_a_new_cover(cover_dirs: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    run_posters(cover_dirs, monkeypatch, "Wrong Film", (200, 0, 0))
    # Removed (a rebuild without it), then re-added as the right film.
    (cover_dirs / "catalog.json").write_text("[]")
    posters.main()
    run_posters(cover_dirs, monkeypatch, "Right Film", (0, 0, 200))
    with Image.open(cover_dirs / "posters" / f"{UPC}.jpg") as img:
        r, _g, b = img.convert("RGB").getpixel((10, 10))
    assert b > r   # the new film's cover, not the old one
    assert json.loads((cover_dirs / "covers.json").read_text())[UPC]["film"] == "Right Film (1950)"


def test_rematched_disc_with_no_cover_drops_the_old_films(cover_dirs: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    run_posters(cover_dirs, monkeypatch, "Wrong Film", (200, 0, 0))
    run_posters(cover_dirs, monkeypatch, "Right Film", None)
    assert not (cover_dirs / "posters" / f"{UPC}.jpg").exists()


def test_same_film_keeps_its_cover_without_fetching(cover_dirs: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    run_posters(cover_dirs, monkeypatch, "A Film", (200, 0, 0))

    def must_not_fetch(*_a: Any) -> None:
        raise AssertionError("fetched again")

    monkeypatch.setattr(posters, "choose_cover", must_not_fetch)
    posters.main()


def test_old_covers_without_a_film_are_adopted(cover_dirs: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Covers saved before the film field existed must not all be fetched again."""
    run_posters(cover_dirs, monkeypatch, "A Film", (200, 0, 0))
    saved = json.loads((cover_dirs / "covers.json").read_text())
    del saved[UPC]["film"]
    (cover_dirs / "covers.json").write_text(json.dumps(saved))
    monkeypatch.setattr(posters, "choose_cover", lambda *_a: pytest.fail("fetched again"))
    posters.main()


# ---------------------------------------------------------- streaming ---

@pytest.fixture
def tmdb(data_dir: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(config, "TMDB_API_KEY", "k")
    monkeypatch.setattr(config, "TMDB_ID_CACHE_FILE", data_dir / "tmdb_ids.json")
    monkeypatch.setattr(config, "STREAMING_DATA_FILE", data_dir / "streaming.js")
    monkeypatch.setattr(streaming, "download_logo", lambda path, pid: None)
    films = [{"upc": str(n), "title": f"Film {n}", "year": 1950, "imdb": f"https://www.imdb.com/title/tt{n}/"}
             for n in (1, 2, 3)]
    (data_dir / "catalog.json").write_text(json.dumps(films))
    return data_dir


def fake_tmdb(monkeypatch: pytest.MonkeyPatch, answer: Callable[[str], dict[str, Any]]) -> list[str]:
    calls: list[str] = []

    def tmdb_get(client: httpx.Client, path: str, **params: Any) -> dict[str, Any]:
        calls.append(path)
        return answer(path)

    monkeypatch.setattr(streaming, "tmdb_get", tmdb_get)
    return calls


def providers(name: str) -> dict[str, Any]:
    return {"results": {"US": {"link": "https://tmdb/x", "flatrate": [{"provider_id": 1, "provider_name": name}]}}}


def written(data_dir: Path) -> dict[str, Any]:
    text = (data_dir / "streaming.js").read_text()
    data: dict[str, Any] = json.loads(text.partition(streaming.STREAMING_PREFIX)[2].strip().removesuffix(";"))
    return data


def test_a_vanished_tmdb_entry_skips_one_film_not_the_step(tmdb: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def answer(path: str) -> dict[str, Any]:
        if path.startswith("/find/"):
            return {"movie_results": [{"id": int(path[-1])}]}
        if path == "/movie/2/watch/providers":
            raise net.NotFound("gone")
        return providers("Netflix")

    fake_tmdb(monkeypatch, answer)
    streaming.main()
    assert sorted(written(tmdb)["films"]) == ["1", "3"]
    # The gone id is forgotten, so the next run looks the film up afresh.
    assert "2" not in json.loads((tmdb / "tmdb_ids.json").read_text())


def test_failures_keep_last_results_and_stop_after_a_few(tmdb: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "STREAMING_MAX_FAILURES", 2)
    fake_tmdb(monkeypatch, lambda p: {"movie_results": [{"id": int(p[-1])}]} if p.startswith("/find/")
              else providers("Netflix"))
    streaming.main()

    def down(path: str) -> dict[str, Any]:
        raise net.FetchError("TMDB down")

    calls = fake_tmdb(monkeypatch, down)
    streaming.main()
    assert len(calls) == 2                                # stopped asking after 2 failures
    assert sorted(written(tmdb)["films"]) == ["1", "2", "3"]   # everyone kept their last result


def test_build_only_rechecks_new_or_old_results(tmdb: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake_tmdb(monkeypatch, lambda p: {"movie_results": [{"id": int(p[-1])}]} if p.startswith("/find/")
              else providers("Netflix"))
    streaming.main()
    calls = fake_tmdb(monkeypatch, lambda p: providers("Netflix"))
    streaming.main(refresh=False)
    assert calls == []                                    # all checked today
    streaming.main(refresh=True)                          # dvd-streaming: everything
    assert len(calls) == 3
    # A result from 8 days ago is checked again inside a build.
    data = written(tmdb)
    data["films"]["1"]["checked"] = (dt.date.today() - dt.timedelta(days=8)).isoformat()
    (tmdb / "streaming.js").write_text(f"{streaming.STREAMING_PREFIX}{json.dumps(data)};\n")
    calls.clear()
    streaming.main(refresh=False)
    assert calls == ["/movie/1/watch/providers"]
    assert written(tmdb)["checked"] == dt.date.today().isoformat()


def test_rematched_disc_gets_a_new_tmdb_id(tmdb: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake_tmdb(monkeypatch, lambda p: {"movie_results": [{"id": 1}]} if p.startswith("/find/")
              else providers("Netflix"))
    streaming.main()
    films = json.loads((tmdb / "catalog.json").read_text())
    films[0] = {**films[0], "title": "Another Film", "imdb": "https://www.imdb.com/title/tt9/"}
    (tmdb / "catalog.json").write_text(json.dumps(films))
    calls = fake_tmdb(monkeypatch, lambda p: {"movie_results": [{"id": 9}]} if p.startswith("/find/")
                      else providers("Kanopy"))
    streaming.main(refresh=False)
    assert "/find/tt9" in calls
    assert json.loads((tmdb / "tmdb_ids.json").read_text())["1"] == {"id": 9, "film": "Another Film (1950)"}


def test_older_tmdb_id_files_still_work(tmdb: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmdb / "tmdb_ids.json").write_text(json.dumps({"1": 1, "2": 2, "3": 3}))   # bare ids, pre-2026-12-05
    fake_tmdb(monkeypatch, lambda p: {"movie_results": [{"id": int(p[-1])}]} if p.startswith("/find/")
              else providers("Netflix"))
    streaming.main()
    assert json.loads((tmdb / "tmdb_ids.json").read_text())["1"] == {"id": 1, "film": "Film 1 (1950)"}


# --------------------------------------------------- barcode database ---

@pytest.fixture(autouse=True)
def no_daily_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(lookup, "_limit_until", 0.0, raising=False)


def test_daily_limit_fails_fast_after_the_first_wait(mock_client: MakeClient) -> None:
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        return httpx.Response(429)

    client = mock_client(handler)
    with pytest.raises(lookup.DailyLimit):
        lookup.lookup_upc(client, UPC)
    asked = len(calls)
    with pytest.raises(lookup.DailyLimit):
        lookup.lookup_upc(client, UPC)
    assert len(calls) == asked   # the second barcode didn't ask (or wait) at all


def test_panel_asks_for_the_title_when_the_limit_is_used_up(data_dir: Path, mock_client: MakeClient,
                                                            monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(match, "_last_upc_request", 0.0)
    result = match.match_barcode(mock_client(lambda r: httpx.Response(429)), UPC)
    assert result["limit"] is True and result["candidates"] == []
    assert UPC not in lookup.load_cache()   # not saved as "unknown": asked again later


def test_build_stops_looking_up_at_the_limit(data_dir: Path, monkeypatch: pytest.MonkeyPatch,
                                             capsys: pytest.CaptureFixture[str]) -> None:
    (data_dir / "upcs.txt").write_text("053939273427\n085391176428\n")
    asked: list[str] = []

    def limited(client: httpx.Client, upc: str) -> None:
        asked.append(upc)
        raise lookup.DailyLimit("used up")

    monkeypatch.setattr(lookup, "lookup_upc", limited)
    lookup.main()
    assert asked == ["053939273427"]
    assert "daily limit" in capsys.readouterr().out


def test_saving_a_lookup_keeps_results_saved_meanwhile(data_dir: Path) -> None:
    """The panel and a rebuild both save lookups; neither may drop the other's."""
    lookup.save_result("111111111117", {"title": "From the panel"})
    lookup.save_result("222222222224", {"title": "From the rebuild"})
    assert set(lookup.load_cache()) == {"111111111117", "222222222224"}
