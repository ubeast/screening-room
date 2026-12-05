"""The "+ My Collection" panel: data files, film matching, the server API."""

import http.client
import json
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Iterator
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from typing import Any

import httpx
import pytest

from screening_room import collection, config, lookup, match
from screening_room import server as dev_server

SAMPLE = "025192117404"   # Charade, in the sample shelf
MINE = "012345678905"     # a valid UPC-A that isn't a sample


@pytest.fixture
def shelf(data_dir: Path) -> Path:
    (data_dir / "samples.txt").write_text(f"# samples\n{SAMPLE}  # Charade (1963)\n")
    (data_dir / "upcs.txt").write_text("# my discs\n")
    (data_dir / "overrides.json").write_text(json.dumps({SAMPLE: {"title": "Charade", "year": 1963}}))
    return data_dir


# ------------------------------------------------------------ data files ---

def test_classify() -> None:
    assert collection.classify(MINE, set()) == "upc"
    assert collection.classify("4006381333931", set()) == "ean"
    assert collection.classify("012345678906", set()) == "bad_check"
    assert collection.classify("hello", set()) == "not_barcode"
    assert collection.classify(MINE, {MINE}) == "owned"


def test_add_and_remove_keep_comments_and_other_entries(shelf: Path) -> None:
    collection.add_disc(MINE, "The Kid", 1921)
    assert lookup.load_upcs() == [SAMPLE, MINE]
    assert "# my discs" in (shelf / "upcs.txt").read_text()
    assert f"{MINE}  # The Kid (1921)" in (shelf / "upcs.txt").read_text()
    overrides = json.loads((shelf / "overrides.json").read_text())
    assert overrides[MINE] == {"title": "The Kid", "year": 1921}
    assert SAMPLE in overrides

    assert collection.remove_disc(MINE) == {"upc": MINE, "title": "The Kid", "year": 1921}
    assert lookup.load_upcs() == [SAMPLE]
    assert "# my discs" in (shelf / "upcs.txt").read_text()
    assert MINE not in json.loads((shelf / "overrides.json").read_text())


def test_add_twice_updates_rather_than_duplicates(shelf: Path) -> None:
    collection.add_disc(MINE, "The Kid", 1920)
    collection.add_disc(MINE, "The Kid", 1921)
    assert (shelf / "upcs.txt").read_text().count(MINE) == 1
    assert collection.own_discs() == [{"upc": MINE, "title": "The Kid", "year": 1921}]


@pytest.mark.parametrize(("upc", "title", "year"), [
    ("012345678906", "X", 2000),   # bad check digit
    (SAMPLE, "Charade", 1963),     # a sample film
    (MINE, "", 2000),
    (MINE, "X", "2000"),           # year as text
    (MINE, "X", True),
])
def test_add_refuses_bad_input(shelf: Path, upc: str, title: Any, year: Any) -> None:
    with pytest.raises(collection.CollectionError):
        collection.add_disc(upc, title, year)


def test_title_cannot_break_the_barcode_line(shelf: Path) -> None:
    collection.add_disc(MINE, "Evil\n999999999999 # x", 2000)
    assert lookup.load_upcs() == [SAMPLE, MINE]


def test_hiding_samples_hides_them_everywhere(shelf: Path) -> None:
    collection.add_disc(MINE, "The Kid", 1921)
    collection.set_show_samples(False)
    assert lookup.load_upcs() == [MINE]
    collection.set_show_samples(True)
    assert lookup.load_upcs() == [SAMPLE, MINE]


def test_old_data_folder_is_migrated_once(shelf: Path) -> None:
    """Before the panel, the samples were listed in upcs.txt."""
    (shelf / "upcs.txt").write_text(f"# old\n{SAMPLE}  # Charade (1963)\n{MINE}  # mine\n")
    assert lookup.load_upcs() == [SAMPLE, MINE]
    assert SAMPLE not in (shelf / "upcs.txt").read_text()
    assert "# old" in (shelf / "upcs.txt").read_text()
    assert json.loads((shelf / "library.json").read_text()) == {"show_samples": True}


def test_broken_overrides_gives_a_plain_message(shelf: Path) -> None:
    (shelf / "overrides.json").write_text("{ oops")
    with pytest.raises(collection.CollectionError, match="overrides.json"):
        collection.add_disc(MINE, "X", 2000)


# ---------------------------------------------------------- film matching ---

@pytest.mark.parametrize(("shop", "title", "year"), [
    ("Charade (DVD, 1963) [Criterion Collection]", "Charade", 1963),
    ("Mean Girls (DVD 2004 Widescreen Special Collectors Edition)", "Mean Girls", 2004),
    ("Paramount - Gladiator [DIGITAL VIDEO DISC]", "Gladiator", None),
    ("The Kid DVD Full Screen", "The Kid", None),
    ("Metropolis Blu-ray 2-Disc Steelbook", "Metropolis", None),
])
def test_clean_title(shop: str, title: str, year: int | None) -> None:
    assert match.clean_title(shop) == (title, year)


def wiki_handler(request: httpx.Request) -> httpx.Response:
    """Stub Wikipedia search, Wikidata claims and labels."""
    params = request.url.params
    if "wikipedia" in request.url.host:
        return httpx.Response(200, json={"query": {"pages": [
            {"index": 2, "title": "Charade (1963 film)", "description": "1963 film by Stanley Donen",
             "pageprops": {"wikibase_item": "Q1"},
             "thumbnail": {"source": "https://upload.wikimedia.org/c.jpg"}},
            {"index": 1, "title": "Charade (game)", "description": "word game",
             "pageprops": {"wikibase_item": "Q9"}},
            {"index": 3, "title": "Charade (2002 film)", "description": "2002 film",
             "pageprops": {"wikibase_item": "Q2"}, "thumbnail": {"source": "https://evil.example/x.jpg"}},
        ]}})
    if params.get("props") == "claims":
        def claim(prop: str, value: Any) -> dict[str, Any]:
            return {prop: [{"rank": "normal", "mainsnak": {"datavalue": {"value": value}}}]}
        return httpx.Response(200, json={"entities": {
            "Q1": {"claims": claim("P57", {"id": "Q10"}) | claim("P2047", {"amount": "+113"})
                   | claim("P136", {"id": "Q20"})},
            "Q2": {"claims": {}},
        }})
    return httpx.Response(200, json={"entities": {
        "Q10": {"labels": {"en": {"value": "Stanley Donen"}}},
        "Q20": {"labels": {"en": {"value": "comedy thriller"}}},
    }})


def test_search_films_keeps_films_with_facts(mock_client: Callable[..., httpx.Client]) -> None:
    found = match.search_films(mock_client(wiki_handler), "Charade")
    assert [(c["title"], c["year"]) for c in found] == [("Charade", 1963), ("Charade", 2002)]
    assert found[0]["director"] == ["Stanley Donen"]
    assert found[0]["runtime"] == 113
    assert found[0]["genres"] == ["comedy thriller"]
    assert found[0]["thumb"] == "https://upload.wikimedia.org/c.jpg"
    assert found[1]["thumb"] == ""   # pictures only from Wikimedia


def test_search_films_with_year_drops_other_years(mock_client: Callable[..., httpx.Client]) -> None:
    found = match.search_films(mock_client(wiki_handler), "Charade", 1963)
    assert [c["year"] for c in found] == [1963]


def test_unknown_barcode_is_saved_and_has_no_candidates(
        shelf: Path, mock_client: Callable[..., httpx.Client]) -> None:
    client = mock_client(lambda _r: httpx.Response(404))
    result = match.match_barcode(client, MINE)
    assert result["candidates"] == [] and result["shop_title"] is None
    assert json.loads((shelf / "upc_lookup.json").read_text()) == {MINE: None}


# ----------------------------------------------------------------- server ---

class FakeRebuilder(dev_server.Rebuilder):
    def __init__(self) -> None:
        super().__init__(run=lambda: None)
        self.requests = 0

    def request(self, delay_s: float | None = None) -> None:
        self.requests += 1


@pytest.fixture
def api(shelf: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[str, FakeRebuilder]]:
    """The real handler on a free local port (needs local binding, see AGENTS.md)."""
    site = shelf / "site"
    site.mkdir()
    (site / "index.html").write_text("<html></html>")
    fake = FakeRebuilder()
    monkeypatch.setattr(dev_server, "REBUILDER", fake)
    monkeypatch.setattr(dev_server.SiteHandler, "allowed_hosts", frozenset(config.SERVE_LOCAL_NAMES))
    monkeypatch.setattr(dev_server.SiteHandler, "log_requests", False)
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), partial(dev_server.SiteHandler, directory=str(site)))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        yield f"127.0.0.1:{httpd.server_address[1]}", fake
    finally:
        httpd.shutdown()
        httpd.server_close()


def post(host: str, path: str, body: dict[str, Any], **headers: str) -> tuple[int, dict[str, Any]]:
    base = {"Content-Type": "application/json", "Origin": f"http://{host}"}
    req = urllib.request.Request(f"http://{host}{path}", data=json.dumps(body).encode(),
                                 headers={**base, **headers}, method="POST")
    try:
        with urllib.request.urlopen(req) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        text = exc.read()
        return exc.code, json.loads(text) if text.startswith(b"{") else {}


def test_add_and_remove_through_the_api(api: tuple[str, FakeRebuilder]) -> None:
    host, fake = api
    assert post(host, "/api/add", {"upc": MINE, "title": "The Kid", "year": 1921}) == (200, {"ok": True})
    with urllib.request.urlopen(f"http://{host}/api/status") as resp:
        status = json.loads(resp.read())
    assert status["can_edit"] is True
    assert status["own"] == [{"upc": MINE, "title": "The Kid", "year": 1921}]
    assert status["samples"] == {"count": 1, "shown": True}
    code, body = post(host, "/api/remove", {"upc": MINE})
    assert code == 200 and body["removed"]["title"] == "The Kid"
    assert fake.requests == 2


def test_bad_input_is_a_400_with_a_message(api: tuple[str, FakeRebuilder]) -> None:
    code, body = post(api[0], "/api/add", {"upc": "012345678906", "title": "X", "year": 2000})
    assert code == 400 and "barcode" in body["error"]


@pytest.mark.parametrize("headers", [
    {"Origin": "http://evil.example"},          # another website
    {"Origin": ""},                             # no origin at all
    {"Content-Type": "text/plain"},             # a plain form-style post
])
def test_writes_refused_without_all_four_checks(api: tuple[str, FakeRebuilder], headers: dict[str, str]) -> None:
    host, fake = api
    code, _ = post(host, "/api/add", {"upc": MINE, "title": "X", "year": 2000}, **headers)
    assert code == 403
    assert fake.requests == 0
    assert lookup.load_upcs() == [SAMPLE]


def test_writes_refused_for_a_rebound_hostname(api: tuple[str, FakeRebuilder]) -> None:
    host, _ = api
    port = host.rsplit(":", 1)[1]
    code, _ = post(host, "/api/add", {"upc": MINE, "title": "X", "year": 2000},
                   Host=f"evil.example:{port}", Origin=f"http://evil.example:{port}")
    assert code == 403


def test_lan_name_may_look_but_not_edit(api: tuple[str, FakeRebuilder], monkeypatch: pytest.MonkeyPatch) -> None:
    """A phone uses the computer's LAN name: allowed to read, never to change."""
    host, _ = api
    port = host.rsplit(":", 1)[1]
    monkeypatch.setattr(dev_server.SiteHandler, "allowed_hosts", frozenset({*config.SERVE_LOCAL_NAMES, "my-mac.local"}))
    req = urllib.request.Request(f"http://{host}/api/status", headers={"Host": f"my-mac.local:{port}"})
    with urllib.request.urlopen(req) as resp:
        assert json.loads(resp.read())["can_edit"] is False
    code, _ = post(host, "/api/add", {"upc": MINE, "title": "X", "year": 2000},
                   Host=f"my-mac.local:{port}", Origin=f"http://my-mac.local:{port}")
    assert code == 403


def test_thumb_only_from_wikimedia(api: tuple[str, FakeRebuilder]) -> None:
    with pytest.raises(urllib.error.HTTPError) as err:
        urllib.request.urlopen(f"http://{api[0]}/api/thumb?url=https://evil.example/x.jpg")
    assert err.value.code == 403


# --------------------------------------------------------------- rebuilds ---

def test_rebuilder_merges_quick_changes_into_one_run(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.undo()   # real waiting: conftest stubs out time.sleep, the worker uses Condition.wait
    runs: list[float] = []
    r = dev_server.Rebuilder(run=lambda: runs.append(time.monotonic()))
    for _ in range(5):
        r.request(delay_s=0.2)
    deadline = time.monotonic() + 5
    while r.status()["generation"] < 1 and time.monotonic() < deadline:
        time.sleep(0.02)
    time.sleep(0.3)
    assert len(runs) == 1
    assert r.status() == {"state": "idle", "generation": 1, "error": None}


def test_rebuilder_reports_failures_and_keeps_going(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.undo()
    def boom() -> None:
        raise SystemExit("TMDB rejected the key")
    r = dev_server.Rebuilder(run=boom)
    r.request(delay_s=0)
    deadline = time.monotonic() + 5
    while r.status()["generation"] < 1 and time.monotonic() < deadline:
        time.sleep(0.02)
    assert r.status()["error"] == "TMDB rejected the key"
    assert r.status()["state"] == "idle"


# ---------------------------------------------- desktop app: open pages ---

def test_presence_counts_pages_and_survives_a_reload(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = [100.0]
    monkeypatch.setattr(dev_server.time, "monotonic", lambda: clock[0])
    p = dev_server.Presence()
    assert p.closed_for() is None            # no page yet: never "closed"
    p.hello("a")
    p.hello("b")
    p.bye("a")
    assert p.closed_for() is None            # b still open
    p.bye("b")
    clock[0] += 3
    assert p.closed_for() == 3
    p.hello("c")                             # a reload says hello again
    assert p.closed_for() is None


def test_hello_and_bye_through_the_api(api: tuple[str, FakeRebuilder], monkeypatch: pytest.MonkeyPatch) -> None:
    presence = dev_server.Presence()
    monkeypatch.setattr(dev_server, "PRESENCE", presence)
    host = api[0]
    assert post(host, "/api/hello", {"id": "page-1"})[0] == 200
    assert post(host, "/api/bye", {"id": "page-1"})[0] == 200
    assert presence.closed_for() is not None
    assert post(host, "/api/bye", {"id": "../../etc"})[0] == 400
    # Another website can't close the app.
    assert post(host, "/api/hello", {"id": "x"}, Origin="http://evil.example")[0] == 403


def test_non_numeric_content_length_is_a_400(api: tuple[str, FakeRebuilder]) -> None:
    host = api[0]
    conn = http.client.HTTPConnection(host, timeout=5)
    try:
        conn.putrequest("POST", "/api/add", skip_host=True)
        for name, value in (("Host", host), ("Origin", f"http://{host}"),
                            ("Content-Type", "application/json"), ("Content-Length", "abc")):
            conn.putheader(name, value)
        conn.endheaders()
        resp = conn.getresponse()
        assert resp.status == 400
        assert "body" in json.loads(resp.read())["error"]
    finally:
        conn.close()
