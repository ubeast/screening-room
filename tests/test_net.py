"""Retry, size-limit and redaction behavior of the shared HTTP helper."""

from collections.abc import Callable

import httpx
import pytest

from screening_room import net

MakeClient = Callable[[Callable[[httpx.Request], httpx.Response]], httpx.Client]


def sequence(*responses: httpx.Response | Exception) -> Callable[[httpx.Request], httpx.Response]:
    """A handler that answers with each item in turn (raising exceptions)."""
    items = list(responses)

    def handler(request: httpx.Request) -> httpx.Response:
        item = items.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    return handler


def test_retries_throttling_then_succeeds(mock_client: MakeClient) -> None:
    client = mock_client(sequence(httpx.Response(429), httpx.Response(503), httpx.Response(200, text="ok")))
    assert net.get(client, "https://example.org/").text == "ok"


def test_retries_timeouts(mock_client: MakeClient) -> None:
    client = mock_client(sequence(httpx.ReadTimeout("slow"), httpx.Response(200, text="ok")))
    assert net.get(client, "https://example.org/").text == "ok"


def test_returns_definitive_statuses_without_retrying(mock_client: MakeClient) -> None:
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        return httpx.Response(404)

    assert net.get(mock_client(handler), "https://example.org/").status_code == 404
    assert len(calls) == 1


def test_gives_up_with_key_redacted(mock_client: MakeClient) -> None:
    client = mock_client(lambda r: httpx.Response(429))
    with pytest.raises(net.FetchError) as err:
        net.get(client, "https://api.example.org/x", params={"api_key": "SECRET123", "q": "film"})
    assert "SECRET123" not in str(err.value)
    assert "api_key=%2A%2A%2A" in str(err.value) or "api_key=***" in str(err.value)
    assert err.value.__cause__ is None and err.value.__suppress_context__


def test_size_limit(mock_client: MakeClient) -> None:
    client = mock_client(lambda r: httpx.Response(200, content=b"x" * 100))
    with pytest.raises(net.TooLarge):
        net.get(client, "https://example.org/big", max_bytes=50)
    assert net.get(client, "https://example.org/big", max_bytes=500).content == b"x" * 100


def test_fetch_bytes_returns_none_instead_of_raising(mock_client: MakeClient) -> None:
    assert net.fetch_bytes(mock_client(lambda r: httpx.Response(500)), "https://example.org/a.jpg") is None
    assert net.fetch_bytes(mock_client(lambda r: httpx.Response(404)), "https://example.org/a.jpg") is None


def test_get_json_retries_wikidata_error_bodies(mock_client: MakeClient) -> None:
    client = mock_client(sequence(httpx.Response(200, json={"error": "maxlag"}),
                                  httpx.Response(200, json={"entities": {}})))
    assert net.get_json(client, "https://example.org/api") == {"entities": {}}


def test_redact_leaves_other_params() -> None:
    assert net.redact("https://x.org/p", {"q": "a b"}) == "https://x.org/p?q=a+b"


def test_get_json_does_not_retry_final_statuses(mock_client: MakeClient) -> None:
    calls: list[int] = []

    def handler(status: int) -> Callable[[httpx.Request], httpx.Response]:
        def answer(request: httpx.Request) -> httpx.Response:
            calls.append(status)
            return httpx.Response(status)
        return answer

    with pytest.raises(net.NotFound):
        net.get_json(mock_client(handler(404)), "https://example.org/api")
    with pytest.raises(net.FetchError) as err:
        net.get_json(mock_client(handler(403)), "https://example.org/api")
    assert not isinstance(err.value, net.NotFound)
    assert calls == [404, 403]
