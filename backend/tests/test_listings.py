"""Unit and API tests for listing analysis (F-15) and Suchauftrag email parsing."""

from email.message import EmailMessage
from pathlib import Path

import httpx
import pytest

from orunly.api.app import create_app
from orunly.core.config import Settings
from orunly.ingestion.email_alerts import parse_email_message
from orunly.ingestion.listing_parser import parse_listing_text


def test_parse_listing_text_extracts_rent_area_rooms_plz_and_portal() -> None:
    text = (
        "Helle 2,5 Zimmer Wohnung in 80799 München Maxvorstadt, "
        "65 m², Kaltmiete: 1300 € — gefunden auf immowelt.de"
    )
    parsed = parse_listing_text(text)
    assert parsed.rent_eur == 1300.0
    assert parsed.area_sqm == 65.0
    assert parsed.rooms == 2.5
    assert parsed.postal_code == "80799"
    assert parsed.portal == "Immowelt"


def test_parse_email_message_handles_suchauftrag_and_ignores_unrelated() -> None:
    alert = EmailMessage()
    alert["From"] = "Suchauftrag <alerts@immobilienscout24.de>"
    alert["Subject"] = "Neue Wohnung in 80636 München Neuhausen"
    alert.set_content(
        "2 Zimmer, 58 m², Kaltmiete 1160 EUR\nhttps://www.immobilienscout24.de/expose/123456"
    )
    parsed_alert = parse_email_message(alert.as_bytes())
    assert parsed_alert is not None
    assert parsed_alert.parsed.portal == "ImmoScout24"
    assert parsed_alert.parsed.postal_code == "80636"
    assert parsed_alert.parsed.rent_eur == 1160.0
    assert parsed_alert.parsed.area_sqm == 58.0

    spam = EmailMessage()
    spam["From"] = "newsletter@example.com"
    spam["Subject"] = "Weekly digest"
    spam.set_content("Hello world")
    assert parse_email_message(spam.as_bytes()) is None


@pytest.mark.asyncio
async def test_analyze_listing_endpoint(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path / "data", log_dir=tmp_path / "logs")
    app = create_app(settings=settings)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        resp = await client.post(
            "/api/v1/listings/analyze",
            json={
                "text": "Schöne 2 Zimmer Wohnung in 80799 München, 60 m², Kaltmiete 1080 €",
                "url": "https://www.kleinanzeigen.de/s-anzeige/test",
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["matched_region_id"] == "de-by-munich-sb03"
        assert body["price_per_sqm"] == 18.0
        assert body["portal"] == "Kleinanzeigen"
        assert body["verdict"] == "below_market"
        assert body["delta_pct"] < 0


@pytest.mark.asyncio
async def test_saved_listings_crud_summary_and_imap_unconfigured(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path / "data", log_dir=tmp_path / "logs")
    app = create_app(settings=settings)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        create = await client.post(
            "/api/v1/listings",
            json={
                "title": "Maxvorstadt 2-Zi Altbau",
                "text": "2 Zimmer, 60 m², Kaltmiete 1320 €, 80799 München",
                "url": "https://www.immowelt.de/expose/abc123",
            },
        )
        assert create.status_code == 201
        listing = create.json()
        assert listing["price_per_sqm"] == 22.0
        assert listing["matched_region_id"] == "de-by-munich-sb03"
        assert listing["lat"] is not None

        listed = await client.get("/api/v1/listings")
        assert listed.status_code == 200
        lbody = listed.json()
        assert len(lbody["listings"]) == 1
        assert lbody["district_summary"]["de-by-munich-sb03"]["avg_asking_eur_sqm"] == 22.0

        sync = await client.post("/api/v1/listings/sync-imap")
        assert sync.status_code == 200
        assert sync.json()["configured"] is False

        deleted = await client.delete(f"/api/v1/listings/{listing['id']}")
        assert deleted.status_code == 200
        assert deleted.json()["deleted"] is True
