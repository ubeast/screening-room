"""Cover cropping, palettes, image decoding, edition detection, streaming buckets."""

import io

import pytest
from PIL import Image

from screening_room import config, edition, posters, streaming


@pytest.mark.parametrize("size", [(500, 900), (500, 700), (700, 500), (600, 700)])
def test_crop_to_ratio_always_hits_dvd_ratio(size: tuple[int, int]) -> None:
    out = posters.crop_to_ratio(Image.new("RGB", size, (200, 30, 30)), config.COVER_RATIO)
    assert abs(out.height / out.width - config.COVER_RATIO) < 0.01


def test_palette_returns_hex_colors() -> None:
    pal = posters.palette(Image.new("RGB", (100, 140), (20, 120, 220)))
    assert set(pal) == {"accent", "deep", "spine"}
    assert all(v.startswith("#") and len(v) == 7 for v in pal.values())


def test_decode_image_rejects_junk_and_bombs(monkeypatch: pytest.MonkeyPatch) -> None:
    assert posters.decode_image(b"<html>not an image</html>") is None
    buf = io.BytesIO()
    Image.new("RGB", (400, 400)).save(buf, "PNG")
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 1000)  # 160k px is now "2x too big"
    assert posters.decode_image(buf.getvalue()) is None


def test_edition_detects_retailer_hints_and_override_wins() -> None:
    title = "Mean Girls (DVD 2004 Widescreen Special Collectors Edition) Digital Code"
    found = edition.detect(title)
    assert found["aspect"] == "Widescreen"
    assert found["label"] == "Special Collector's Edition"
    assert found["extras"] == ["Digital code"]
    built = edition.build(title, {"aspect": "Full Screen", "notes": ""})
    assert built["aspect"] == "Full Screen" and built["format"] == "DVD" and "notes" not in built


def test_bucket_providers_pulls_out_library_services(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(streaming, "download_logo", lambda path, pid: None)
    region = {
        "flatrate": [{"provider_id": 8, "provider_name": "Netflix"},
                     {"provider_id": 191, "provider_name": "Kanopy"}],
        "rent": [{"provider_id": 2, "provider_name": "Apple TV"}],
        "buy": [{"provider_id": 2, "provider_name": "Apple TV"}],
    }
    out = streaming.bucket_providers(region)
    assert [p["name"] for p in out["subscription"]] == ["Netflix"]
    assert [p["name"] for p in out["library"]] == ["Kanopy"]
    assert out["rent"][0]["name"] == out["buy"][0]["name"] == "Apple TV"
