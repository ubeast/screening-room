"""The "new version available" check: comparing, once a day, offline, off."""

from collections.abc import Callable
from pathlib import Path

import httpx
import pytest

from screening_room import config, updates

MakeClient = Callable[[Callable[[httpx.Request], httpx.Response]], httpx.Client]
DAY = 24 * 3600.0
START = 1_000_000.0


@pytest.fixture(autouse=True)
def cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "update_check.json"
    monkeypatch.setattr(config, "UPDATE_CACHE_FILE", path)
    return path


def release(tag: object) -> Callable[[httpx.Request], httpx.Response]:
    return lambda _r: httpx.Response(200, json={"tag_name": tag})


def offline(request: httpx.Request) -> httpx.Response:
    raise httpx.ConnectError("no network", request=request)


@pytest.mark.parametrize(("latest", "current", "newer"), [
    ("v1.2", "1.1.0", True), ("v1.2", "1.2.0", False), ("v1.1", "1.2.0", False),
    ("v1.10", "1.9.0", True), ("v1.2.1", "1.2.0", True), ("v2", "1.9.9", True),
    ("v1.2-beta", "1.1.0", False), ("nightly", "1.1.0", False), ("v1.2", "dev", False),
])
def test_is_newer(latest: str, current: str, newer: bool) -> None:
    assert updates.is_newer(latest, current) is newer


def test_asks_at_most_once_a_day(mock_client: MakeClient) -> None:
    assert updates.latest_version(mock_client(release("v1.3")), now=START) == "v1.3"
    later = mock_client(release("v1.4"))
    assert updates.latest_version(later, now=START + DAY - 1) == "v1.3"   # remembered
    assert updates.latest_version(later, now=START + DAY) == "v1.4"


def test_a_clock_set_back_does_not_silence_the_check(mock_client: MakeClient) -> None:
    updates.latest_version(mock_client(release("v1.3")), now=START + 400 * DAY)
    assert updates.latest_version(mock_client(release("v1.4")), now=START) == "v1.4"


def test_offline_says_nothing_and_keeps_the_last_answer(mock_client: MakeClient) -> None:
    assert updates.latest_version(mock_client(offline), now=START) is None
    # The failed try counted: no second question the same day.
    assert updates.latest_version(mock_client(release("v1.3")), now=START + 60) is None
    assert updates.latest_version(mock_client(release("v1.3")), now=START + DAY) == "v1.3"
    assert updates.latest_version(mock_client(offline), now=START + 2 * DAY) == "v1.3"


@pytest.mark.parametrize("response", [
    httpx.Response(404, json={}), httpx.Response(403, json={"message": "rate limit"}),
    httpx.Response(200, text="<html>busy</html>"), httpx.Response(200, json=[]),
    httpx.Response(200, json={"tag_name": "<img src=x>"}), httpx.Response(200, json={"tag_name": 2}),
])
def test_odd_answers_are_ignored(mock_client: MakeClient, response: httpx.Response) -> None:
    assert updates.latest_version(mock_client(lambda _r: response), now=START) is None


@pytest.mark.parametrize("content", ["not json", "[1]", '{"checked": "yesterday"}', '{"latest": "<b>"}'])
def test_damaged_cache_is_ignored(cache: Path, mock_client: MakeClient, content: str) -> None:
    cache.write_text(content, encoding="utf-8")
    assert updates.latest_version(mock_client(release("v1.3")), now=START) == "v1.3"


@pytest.mark.parametrize(("frozen", "switched_on"), [(False, True), (True, False)])
def test_no_question_from_the_code_or_when_switched_off(
    monkeypatch: pytest.MonkeyPatch, frozen: bool, switched_on: bool,
) -> None:
    monkeypatch.setattr(config, "FROZEN", frozen)
    monkeypatch.setattr(config, "UPDATE_CHECK", switched_on)
    monkeypatch.setattr(updates, "latest_version", lambda: pytest.fail("asked GitHub"))
    assert updates.available() == {"current": config.VERSION, "version": None, "url": None}


@pytest.mark.parametrize(("tag", "shown"), [("v1.3", "1.3"), ("v1.2", None), (None, None)])
def test_answer_for_the_page(monkeypatch: pytest.MonkeyPatch, tag: str | None, shown: str | None) -> None:
    monkeypatch.setattr(config, "FROZEN", True)
    monkeypatch.setattr(config, "UPDATE_CHECK", True)
    monkeypatch.setattr(config, "VERSION", "1.2.0")
    monkeypatch.setattr(updates, "latest_version", lambda: tag)
    assert updates.available() == {
        "current": "1.2.0", "version": shown, "url": config.UPDATE_DOWNLOAD_URL if shown else None}
