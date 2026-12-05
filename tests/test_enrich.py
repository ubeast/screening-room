"""Film matching and Wikidata parsing."""

from collections.abc import Callable
from typing import Any

import httpx

from screening_room import enrich

MakeClient = Callable[[Callable[[httpx.Request], httpx.Response]], httpx.Client]


def date_claim(day: str, place: str | None = None, precision: int = 11) -> dict[str, Any]:
    claim: dict[str, Any] = {"rank": "normal", "mainsnak": {"datavalue": {"value": {
        "time": f"+{day}T00:00:00Z", "precision": precision}}}}
    if place:
        claim["qualifiers"] = {enrich.Q_PLACE_OF_PUBLICATION: [{"datavalue": {"value": {"id": place}}}]}
    return claim


def test_deleted_wikidata_item_is_none_not_a_stopped_build(mock_client: MakeClient) -> None:
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        return httpx.Response(404)

    assert enrich.wikidata_entity(mock_client(handler), "Q1") is None
    assert len(calls) == 1   # a 404 is final: asked once, not 25 times


def test_merged_wikidata_item_uses_the_item_it_redirects_to(mock_client: MakeClient) -> None:
    client = mock_client(lambda r: httpx.Response(200, json={"entities": {"Q2": {"claims": {"P1": []}}}}))
    assert enrich.wikidata_entity(client, "Q1") == {"claims": {"P1": []}}


def test_description_matches_year() -> None:
    assert enrich.description_matches("1994 film by Frank Darabont", 1994)
    assert enrich.description_matches("1999 American film", 2000)  # within tolerance
    assert not enrich.description_matches("2019 film by Jon Favreau", 1994)  # remake
    assert enrich.description_matches("American animated film", 1994)  # no year given
    assert not enrich.description_matches("1994 novel", 1994)


def test_release_date_prefers_us_wide_release() -> None:
    claims = {enrich.P_PUBLICATION_DATE: [
        date_claim("1994-09-10"),                       # festival premiere, no country
        date_claim("1994-09-23", place="Q30"),         # US release
        date_claim("2004-09-23", place="Q30"),         # 10th-anniversary re-release
        date_claim("1994-01-01", place="Q30", precision=9),  # year only: ignored
    ]}
    assert enrich.release_date(claims) == "1994-09-23"


def test_clean_character_and_rating() -> None:
    assert enrich.clean_character('Ellis Boyd "Red" Redding (character)') == 'Ellis Boyd "Red" Redding'
    assert enrich.clean_character(None) is None
    assert enrich.clean_rating("R (MPA rating)") == "R"


def test_claim_values_prefers_preferred_rank() -> None:
    claims = {"P1": [
        {"rank": "normal", "mainsnak": {"datavalue": {"value": "a"}}},
        {"rank": "preferred", "mainsnak": {"datavalue": {"value": "b"}}},
    ]}
    assert enrich.claim_values(claims, "P1") == ["b"]


def test_wiki_summary_skips_wrong_year_and_retries_throttling(mock_client: MakeClient) -> None:
    """A 429 must be retried, not read as "no page"; a remake must be skipped."""
    seen: list[str] = []
    throttled = {"once": True}

    def handler(request: httpx.Request) -> httpx.Response:
        page = request.url.path.rsplit("/", 1)[-1]
        seen.append(page)
        if "1994_film" in page:
            if throttled.pop("once", False):
                return httpx.Response(429)
            return httpx.Response(404)
        if page == "The_Lion_King_(film)":  # url.path is already decoded
            return httpx.Response(200, json={"type": "standard", "description": "2019 film by Jon Favreau"})
        return httpx.Response(200, json={"type": "standard", "description": "1994 animated film", "title": "TLK"})

    result = enrich.wiki_summary(mock_client(handler), "The Lion King", 1994)
    assert result is not None and result["title"] == "TLK"
    assert len(seen) == 4  # 429 retried, 404, wrong-year remake skipped, bare title


def test_billing_rank_orders_by_infobox() -> None:
    names = {"Q1": "Tim Robbins", "Q2": "Morgan Freeman", "Q3": "Extra"}
    cast = [{"person": q, "role_item": None, "role_text": None} for q in ("Q3", "Q2", "Q1")]
    starring = ["tim robbins", "morgan freeman"]
    ordered = sorted(cast, key=lambda c: enrich.billing_rank(c, starring, lambda q: names.get(q or "", "")))
    assert [c["person"] for c in ordered] == ["Q1", "Q2", "Q3"]
