"""API v1 integration tests."""

from pathlib import Path
from typing import Any

import httpx
import pytest

from orunly.api.app import create_app
from orunly.core.config import Settings
from orunly.geo.geocoder import GeocodeHit


class FakeGeocoder:
    async def search(self, query: str, limit: int = 5) -> list[GeocodeHit]:
        del limit
        if "marienplatz" in query.lower():
            return [GeocodeHit("Marienplatz, München", 48.1372, 11.5755)]
        return []


def _make_client(tmp_path: Path) -> httpx.AsyncClient:
    settings = Settings(data_dir=tmp_path / "data", log_dir=tmp_path / "logs")
    transport = httpx.ASGITransport(app=create_app(settings=settings, geocoder=FakeGeocoder()))
    return httpx.AsyncClient(transport=transport, base_url="http://test")


@pytest.mark.asyncio
async def test_health_and_cities(tmp_path: Path) -> None:
    async with _make_client(tmp_path) as client:
        health = await client.get("/api/v1/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"
        assert "X-Request-ID" in health.headers

        cities = await client.get("/api/v1/cities")
        assert cities.status_code == 200
        data: list[dict[str, Any]] = cities.json()
        assert len(data) == 1
        assert data[0]["city_id"] == "de-by-munich"
        assert len(data[0]["metrics"]) >= 5


@pytest.mark.asyncio
async def test_list_regions_and_compare(tmp_path: Path) -> None:
    async with _make_client(tmp_path) as client:
        resp = await client.get("/api/v1/regions?city_id=de-by-munich&profile_id=value")
        assert resp.status_code == 200
        payload: dict[str, Any] = resp.json()
        assert payload["profile_id"] == "value"
        assert len(payload["regions"]) == 25

        compare = await client.post(
            "/api/v1/regions/compare",
            json={
                "city_id": "de-by-munich",
                "region_ids": ["de-by-munich-sb03", "de-by-munich-sb09"],
            },
        )
        assert compare.status_code == 200
        compared: list[dict[str, Any]] = compare.json()
        assert len(compared) == 2

        invalid = await client.post(
            "/api/v1/regions/compare",
            json={"city_id": "de-by-munich", "region_ids": ["de-by-munich-sb03"]},
        )
        assert invalid.status_code == 400
        assert invalid.json()["code"] == "INVALID_COMPARISON"


@pytest.mark.asyncio
async def test_geo_lookup_search_and_custom_score(tmp_path: Path) -> None:
    async with _make_client(tmp_path) as client:
        lookup = await client.get("/api/v1/geo/lookup?lat=48.1372&lon=11.5755")
        assert lookup.status_code == 200
        assert lookup.json()["region"]["id"] == "de-by-munich-sb01"

        search = await client.get("/api/v1/geo/search?q=Marienplatz")
        assert search.status_code == 200
        hits: list[dict[str, Any]] = search.json()
        assert len(hits) == 1
        assert hits[0]["region_id"] == "de-by-munich-sb01"

        custom = await client.post(
            "/api/v1/regions/score",
            json={
                "city_id": "de-by-munich",
                "weights": {"rent_net_cold_eur_sqm": 5.0, "green_space_pct": 1.0},
            },
        )
        assert custom.status_code == 200
        assert custom.json()["profile_id"] == "custom"
        assert len(custom.json()["regions"]) == 25

        filtered = await client.post(
            "/api/v1/regions/filter",
            json={
                "city_id": "de-by-munich",
                "max_rent_eur_sqm": 18.0,
                "min_green_space_pct": 25.0,
                "anchor_id": "tum",
                "max_travel_minutes": 35,
            },
        )
        assert filtered.status_code == 200
        matched: list[dict[str, Any]] = filtered.json()["regions"]
        assert len(matched) >= 1
        assert all(r["metrics"]["rent_net_cold_eur_sqm"]["value"] <= 18.0 for r in matched)

        radius = await client.get("/api/v1/geo/radius?lat=48.1497&lon=11.5677&radius_m=1000")
        assert radius.status_code == 200
        rbody = radius.json()
        assert rbody["matched_region_id"] == "de-by-munich-sb03"
        assert rbody["travel_minutes"]["tum"] <= 6
