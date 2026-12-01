"""The optional settings use SCREENING_ROOM_* names, and the old DVD_CATALOG_* names still work.

The project was renamed from dvd-catalog on 2026-11-30; an older .env must keep working.
"""

import pytest

from screening_room import config


def test_new_name_is_read(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SCREENING_ROOM_REGION", "GB")
    monkeypatch.delenv("DVD_CATALOG_REGION", raising=False)
    assert config._setting("REGION", "US") == "GB"


def test_old_name_still_works(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SCREENING_ROOM_REGION", raising=False)
    monkeypatch.setenv("DVD_CATALOG_REGION", "CA")
    assert config._setting("REGION", "US") == "CA"


def test_new_name_wins_over_old(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SCREENING_ROOM_REGION", "GB")
    monkeypatch.setenv("DVD_CATALOG_REGION", "CA")
    assert config._setting("REGION", "US") == "GB"


def test_default_when_neither_is_set(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SCREENING_ROOM_REGION", raising=False)
    monkeypatch.delenv("DVD_CATALOG_REGION", raising=False)
    assert config._setting("REGION", "US") == "US"
