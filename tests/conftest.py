"""Shared fixtures: no real network, no real sleeping, no real data files."""

from collections.abc import Callable, Iterator
from pathlib import Path

import httpx
import pytest

from screening_room import config

Handler = Callable[[httpx.Request], httpx.Response]


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch: pytest.MonkeyPatch) -> None:
    """Retry back-offs would make the suite take minutes; skip the waiting."""
    monkeypatch.setattr("time.sleep", lambda _s: None)


@pytest.fixture
def mock_client() -> Iterator[Callable[[Handler], httpx.Client]]:
    """Build an httpx.Client whose requests are answered by a test function."""
    clients: list[httpx.Client] = []

    def make(handler: Handler) -> httpx.Client:
        client = httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True)
        clients.append(client)
        return client

    yield make
    for c in clients:
        c.close()


@pytest.fixture
def data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point every data/site path in config at a temp folder."""
    for name, filename in {
        "UPC_FILE": "upcs.txt", "CATALOG_FILE": "catalog.json", "COVERS_FILE": "covers.json",
        "SITE_DATA_FILE": "catalog.js", "SAMPLES_FILE": "samples.txt", "LIBRARY_FILE": "library.json",
        "OVERRIDES_FILE": "overrides.json", "UPC_CACHE_FILE": "upc_lookup.json",
    }.items():
        monkeypatch.setattr(config, name, tmp_path / filename)
    return tmp_path
