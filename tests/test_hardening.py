"""Safe file writes, barcode check digits, host checks and image size caps."""

import io
import json
import threading
import urllib.error
import urllib.request
from collections.abc import Callable, Iterator
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path

import httpx
import pytest
from PIL import Image

from screening_room import config, enrich, files, lookup, net, people, posters
from screening_room import server as dev_server

MakeClient = Callable[[Callable[[httpx.Request], httpx.Response]], httpx.Client]


def test_write_json_is_utf8_and_leaves_no_temp_files(tmp_path: Path) -> None:
    path = tmp_path / "people.json"
    files.write_json(path, {"name": "Erich von Stroheim", "role": "Maître d'"})
    assert path.read_bytes().decode("utf-8").count("Maître") == 1   # raw UTF-8, not \u escapes
    assert files.read_json(path, None) == {"name": "Erich von Stroheim", "role": "Maître d'"}
    assert [p.name for p in tmp_path.iterdir()] == ["people.json"]


def test_interrupted_write_keeps_the_old_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "cache.json"
    files.write_json(path, {"saved": 1})

    def crash(_src: str, _dst: Path) -> None:
        raise KeyboardInterrupt  # Ctrl+C at the worst moment

    monkeypatch.setattr("os.replace", crash)
    with pytest.raises(KeyboardInterrupt):
        files.write_json(path, {"saved": 2})
    assert json.loads(path.read_text(encoding="utf-8")) == {"saved": 1}
    assert [p.name for p in tmp_path.iterdir()] == ["cache.json"]


def test_read_json_default_when_missing(tmp_path: Path) -> None:
    assert files.read_json(tmp_path / "nope.json", {"x": 1}) == {"x": 1}


@pytest.mark.parametrize("code", ["053939273427", "085391176428", "4006381333931"])
def test_check_digit_accepts_real_barcodes(code: str) -> None:
    assert lookup.check_digit_ok(code)


@pytest.mark.parametrize("code", ["053939273428", "035939273427", "4006381333932"])
def test_check_digit_rejects_typos(code: str) -> None:
    assert not lookup.check_digit_ok(code)


def test_load_upcs_skips_bad_check_digit(data_dir: Path) -> None:
    (data_dir / "upcs.txt").write_text("053939273427\n053939273428\n", encoding="utf-8")
    assert lookup.load_upcs() == ["053939273427"]


def test_retailer_variant_checks_the_real_hostname() -> None:
    assert posters.retailer_variant("https://target.scene7.com/is/image/Target/X?wid=100")
    assert posters.retailer_variant("https://evil.example/scene7.com/x.jpg") is None
    assert posters.retailer_variant("https://scene7.com.evil.example/x.jpg") is None
    assert posters.retailer_variant("file:///etc/scene7.com") is None


def test_decode_image_refuses_too_many_pixels(monkeypatch: pytest.MonkeyPatch) -> None:
    buf = io.BytesIO()
    Image.new("RGB", (300, 300)).save(buf, "PNG")
    assert posters.decode_image(buf.getvalue()) is not None
    monkeypatch.setattr(config, "MAX_IMAGE_PIXELS", 300 * 300 - 1)
    assert posters.decode_image(buf.getvalue()) is None


@pytest.fixture
def server(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    """The real dev-server handler on a free local port, serving a temp site."""
    (tmp_path / "catalog.js").write_text("window.CATALOG = [];", encoding="utf-8")
    (tmp_path / "posters").mkdir()
    monkeypatch.setattr(dev_server.SiteHandler, "allowed_hosts", frozenset(config.SERVE_LOCAL_NAMES))
    monkeypatch.setattr(dev_server.SiteHandler, "log_message", lambda *_a: None)
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), partial(dev_server.SiteHandler, directory=str(tmp_path)))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()
    httpd.server_close()


def fetch(url: str, host: str | None = None) -> tuple[int, dict[str, str]]:
    req = urllib.request.Request(url, headers={"Host": host} if host else {})
    try:
        with urllib.request.urlopen(req) as resp:
            return resp.status, dict(resp.headers)
    except urllib.error.HTTPError as err:
        return err.code, dict(err.headers)


def test_server_serves_local_hosts_with_security_headers(server: str) -> None:
    status, headers = fetch(f"{server}/catalog.js")
    assert status == 200
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["X-Frame-Options"] == "DENY"
    assert fetch(f"{server}/catalog.js", host="localhost:8765")[0] == 200


def test_server_refuses_rebound_hostnames(server: str) -> None:
    assert fetch(f"{server}/catalog.js", host="attacker.example:8765")[0] == 403
    assert fetch(f"{server}/catalog.js", host="attacker.example")[0] == 403


def test_server_hides_folder_listings(server: str) -> None:
    assert fetch(f"{server}/posters/")[0] == 404


@pytest.mark.parametrize(("value", "ok"), [
    ("Q51511", True), ("Q1", True), ("Q0", False), ("q51511", False),
    ("../../etc/x", False), ("Q51511.jpg", False), ("Q5 ", False), (None, False), (51511, False),
])
def test_is_qid(value: object, ok: bool) -> None:
    assert enrich.is_qid(value) is ok


def test_collect_people_ignores_malformed_ids() -> None:
    film = {"upc": "1", "directors": [{"id": "../evil", "name": "X"}],
            "cast": [{"id": "Q7", "name": "Ann"}, {"id": "Q7/../../x", "name": "Bob"}]}
    assert list(people.collect_people([film])) == ["Q7"]


def test_jpeg_bytes_is_a_complete_jpeg() -> None:
    raw = posters.jpeg_bytes(Image.new("RGB", (40, 56), "red"), quality=80)
    assert raw[:2] == b"\xff\xd8" and raw[-2:] == b"\xff\xd9"   # JPEG start and end markers
    assert posters.decode_image(raw) is not None


def test_get_json_retries_html_pages_then_gives_up(mock_client: MakeClient) -> None:
    pages = iter([httpx.Response(200, text="<html>Down for maintenance</html>"),
                  httpx.Response(200, json={"ok": 1})])
    assert net.get_json(mock_client(lambda _r: next(pages)), "https://x.test/api") == {"ok": 1}
    always_html = mock_client(lambda _r: httpx.Response(200, text="<html>busy</html>"))
    with pytest.raises(net.FetchError, match="wasn't JSON"):
        net.get_json(always_html, "https://x.test/api")


@pytest.mark.parametrize(("base", "bad"), [
    ({"title": "Wings", "year": 1927}, False),
    ({"title": "Wings", "year": "1927"}, True),
    ({"title": "Wings", "year": True}, True),
    ({"title": "", "year": 1927}, True),
    ({"year": 1927}, True),
])
def test_override_problem(base: dict[str, object], bad: bool) -> None:
    assert (enrich.override_problem(base) is not None) is bad


def test_upc_lookup_html_reply_is_a_fetch_error(mock_client: MakeClient) -> None:
    """An HTML page with status 200 means "ask again next run", not a crash."""
    client = mock_client(lambda r: httpx.Response(200, text="<html>busy</html>"))
    with pytest.raises(net.FetchError):
        lookup.lookup_upc(client, "053939273427")
