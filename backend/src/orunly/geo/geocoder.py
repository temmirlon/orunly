"""Geocoder protocol and Nominatim OpenStreetMap adapter with in-memory cache."""

import logging
from dataclasses import dataclass
from typing import Any, Protocol, cast

import httpx

from orunly.core.constants import (
    HTTP_TIMEOUT_SECONDS,
    NOMINATIM_MUNICH_VIEWBOX,
    NOMINATIM_SEARCH_URL,
    USER_AGENT,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class GeocodeHit:
    display_name: str
    lat: float
    lon: float
    source: str = "osm_nominatim"


class Geocoder(Protocol):
    async def search(self, query: str, limit: int = 5) -> list[GeocodeHit]: ...


class NominatimGeocoder:
    """Rate-friendly cached Nominatim adapter scoped to Munich viewbox."""

    def __init__(self, url: str = NOMINATIM_SEARCH_URL) -> None:
        self._url = url
        self._cache: dict[str, list[GeocodeHit]] = {}

    async def search(self, query: str, limit: int = 5) -> list[GeocodeHit]:
        normalized = query.strip().lower()
        if not normalized:
            return []
        cache_key = f"{normalized}:{limit}"
        if cache_key in self._cache:
            return self._cache[cache_key]

        params: dict[str, str | int] = {
            "q": query.strip(),
            "format": "jsonv2",
            "limit": limit,
            "viewbox": NOMINATIM_MUNICH_VIEWBOX,
            "bounded": 1,
            "addressdetails": 1,
        }
        try:
            async with httpx.AsyncClient(
                timeout=HTTP_TIMEOUT_SECONDS,
                headers={"User-Agent": USER_AGENT},
            ) as client:
                resp = await client.get(self._url, params=params)
                resp.raise_for_status()
                raw = cast(list[dict[str, Any]], resp.json())
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("Nominatim geocoding failed for query length %d: %s", len(query), exc)
            return []

        hits: list[GeocodeHit] = []
        for item in raw:
            try:
                hits.append(
                    GeocodeHit(
                        display_name=str(item.get("display_name", "")),
                        lat=float(item["lat"]),
                        lon=float(item["lon"]),
                    )
                )
            except (KeyError, ValueError):
                continue

        self._cache[cache_key] = hits
        return hits
