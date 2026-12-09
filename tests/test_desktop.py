"""Desktop app: the data folder outside the app, and the launcher's server."""

import json
import queue
import socket
import urllib.request
from pathlib import Path

import pytest

from screening_room import config, desktop, server


def make_bundle(root: Path) -> Path:
    """A miniature app bundle: sample data, page program files, generated files."""
    files = {
        "data/upcs.txt": "sample barcodes",
        "data/overrides.json": "{}",
        "site/index.html": "<html>v1</html>",
        "site/app.js": "app v1",
        "site/catalog.js": "sample catalog",
        "site/posters/1.jpg": "sample poster",
        "site/people/Q1.jpg": "sample portrait",
        "packaging/READ ME.txt": "how to add discs",
        ".env.example": "TMDB_API_KEY=",
    }
    for rel, text in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text)
    return root


def test_first_start_fills_data_folder(tmp_path: Path) -> None:
    bundle, home = make_bundle(tmp_path / "app"), tmp_path / "home"
    desktop.prepare_home(bundle, home)
    assert (home / "data" / "upcs.txt").read_text() == "sample barcodes"
    assert (home / "site" / "catalog.js").read_text() == "sample catalog"
    assert (home / "site" / "posters" / "1.jpg").exists()
    assert (home / "READ ME.txt").read_text() == "how to add discs"
    assert (home / ".env.example").exists()


def test_app_update_refreshes_page_but_keeps_their_films(tmp_path: Path) -> None:
    bundle, home = make_bundle(tmp_path / "app"), tmp_path / "home"
    desktop.prepare_home(bundle, home)
    # The person edits their shelf and rebuilds (a new poster set, no sample portrait).
    (home / "data" / "upcs.txt").write_text("my barcodes")
    (home / "site" / "catalog.js").write_text("my catalog")
    (home / "site" / "posters" / "1.jpg").unlink()
    (home / "site" / "posters" / "2.jpg").write_text("my poster")
    (home / "site" / "people" / "Q1.jpg").unlink()
    # A newer app arrives.
    (bundle / "site" / "app.js").write_text("app v2")
    (bundle / "site" / "fonts").mkdir()
    (bundle / "site" / "fonts" / "new.woff2").write_text("font")

    desktop.prepare_home(bundle, home)

    assert (home / "site" / "app.js").read_text() == "app v2"
    assert (home / "site" / "fonts" / "new.woff2").exists()
    assert (home / "data" / "upcs.txt").read_text() == "my barcodes"
    assert (home / "site" / "catalog.js").read_text() == "my catalog"
    assert not (home / "site" / "posters" / "1.jpg").exists()
    assert not (home / "site" / "people" / "Q1.jpg").exists()


def test_running_from_the_repository_copies_nothing(tmp_path: Path) -> None:
    bundle = make_bundle(tmp_path / "repo")
    before = sorted(p.relative_to(bundle) for p in bundle.rglob("*"))
    desktop.prepare_home(bundle, bundle)
    assert sorted(p.relative_to(bundle) for p in bundle.rglob("*")) == before


def test_generated_names_follow_config() -> None:
    assert config.SITE_DATA_FILE.name in desktop.GENERATED_SITE_NAMES
    assert config.POSTER_DIR.name in desktop.GENERATED_SITE_NAMES
    assert "app.js" not in desktop.GENERATED_SITE_NAMES


def test_home_folder_choice(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv(config.HOME_ENV_VAR, str(tmp_path))
    assert config._project_root() == tmp_path
    monkeypatch.delenv(config.HOME_ENV_VAR)
    monkeypatch.setattr(config, "FROZEN", True)
    assert config._project_root() == Path.home() / "Documents" / config.APP_NAME
    monkeypatch.setattr(config, "FROZEN", False)
    assert config._project_root() == config.BUNDLE_ROOT


def test_queue_writer_passes_print_output() -> None:
    q: queue.Queue[str] = queue.Queue()
    print("hello", file=desktop.QueueWriter(q))  # type: ignore[arg-type]  # duck-typed file
    assert "".join(q.queue) == "hello\n"


def test_server_falls_back_to_a_free_port(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Needs local binding (blocked inside the Claude Code sandbox, see AGENTS.md)."""
    (tmp_path / "index.html").write_text("<html>ok</html>")
    monkeypatch.setattr(config, "SITE_DIR", tmp_path)
    with socket.socket() as busy:
        busy.bind((config.SERVE_HOST, 0))
        busy.listen()
        monkeypatch.setattr(config, "SERVE_PORT", busy.getsockname()[1])
        httpd, url = desktop.start_server()
        try:
            assert not url.endswith(f":{config.SERVE_PORT}/")
            with urllib.request.urlopen(url) as resp:
                assert b"ok" in resp.read()
            # The window shows rebuild progress, not a line per request.
            assert server.SiteHandler.log_requests is False
        finally:
            httpd.shutdown()
            httpd.server_close()


def test_no_running_app_without_a_lock_file_or_with_a_stale_one(tmp_path: Path) -> None:
    lock = tmp_path / "running.json"
    assert desktop.running_instance(lock) is None
    lock.write_text("not json")
    assert desktop.running_instance(lock) is None
    with socket.socket() as s:   # a port nothing listens on any more
        s.bind((config.SERVE_HOST, 0))
        port = s.getsockname()[1]
    lock.write_text(json.dumps({"url": f"http://{config.SERVE_HOST}:{port}/", "instance": "x"}))
    assert desktop.running_instance(lock) is None
    lock.write_text(json.dumps({"url": "http://evil.example/", "instance": "x"}))
    assert desktop.running_instance(lock) is None


def test_second_start_finds_the_running_app(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Needs local binding (blocked inside the Claude Code sandbox, see AGENTS.md)."""
    (tmp_path / "index.html").write_text("<html>ok</html>")
    monkeypatch.setattr(config, "SITE_DIR", tmp_path)
    monkeypatch.setattr(config, "SERVE_PORT", 0)
    monkeypatch.setattr(server, "INSTANCE_ID", None)
    monkeypatch.setattr("screening_room.collection.sample_codes", list)
    monkeypatch.setattr("screening_room.collection.read_library", lambda: {"show_samples": True})
    monkeypatch.setattr("screening_room.collection.own_discs", list)
    lock = tmp_path / "running.json"
    httpd, url = desktop.start_server()
    try:
        token = desktop.claim_instance(lock, url)
        assert desktop.running_instance(lock) == url
        # Another program's id on that port doesn't count.
        monkeypatch.setattr(server, "INSTANCE_ID", "someone-else")
        assert desktop.running_instance(lock) is None
        # Quit removes the file only if it's still ours.
        desktop.release_instance(lock, "not-ours")
        assert lock.exists()
        desktop.release_instance(lock, token)
        assert not lock.exists()
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_window_says_which_version_is_running() -> None:
    assert config.VERSION != "dev"
    assert f"Version: {config.VERSION}" in desktop.window_info("http://127.0.0.1:1/").splitlines()
