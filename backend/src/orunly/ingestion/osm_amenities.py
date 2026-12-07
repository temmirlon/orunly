"""Ingestion adapter for OpenStreetMap 15-minute daily amenities via Overpass API (ODbL 1.0)."""

import json
import logging
import math
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

import httpx
from shapely.geometry import Point, shape
from shapely.prepared import prep

from orunly.core.constants import (
    HTTP_TIMEOUT_SECONDS,
    MUNICH_CITY_ID,
    OVERPASS_API_URL,
    USER_AGENT,
)
from orunly.core.errors import DataSourceError
from orunly.ingestion.munich_districts import DISTRICTS_FILENAME
from orunly.ingestion.store import append_ingestion_run, upsert_ingested_metrics

logger = logging.getLogger(__name__)

_DEG_TO_KM_LAT = 111.32
_MUNICH_COS_LAT = math.cos(math.radians(48.137))

# Single lightweight Overpass query for daily 15-minute amenities inside Munich bbox
_MUNICH_OVERPASS_QUERY = """
[out:json][timeout:45];
(
  node["shop"~"supermarket|bakery|convenience"](48.06,11.36,48.25,11.73);
  node["amenity"~"pharmacy|doctors|clinic|cafe"](48.06,11.36,48.25,11.73);
);
out body;
""".strip()


def _approx_area_sqkm(geom: Any) -> float:
    km_per_deg_lon = _DEG_TO_KM_LAT * _MUNICH_COS_LAT
    return max(0.1, float(geom.area) * _DEG_TO_KM_LAT * km_per_deg_lon)


def compute_amenity_scores(
    elements: list[dict[str, Any]],
    district_geometries: dict[str, dict[str, Any]],
) -> dict[str, float]:
    """Spatially join OSM daily POIs to districts and map log-density to 0..100."""
    prepared: dict[str, tuple[Any, float]] = {}
    counts: dict[str, int] = {}
    for code, geom_dict in district_geometries.items():
        poly = shape(geom_dict)
        prepared[code] = (prep(poly), _approx_area_sqkm(poly))
        counts[code] = 0

    for el in elements:
        lat = el.get("lat")
        lon = el.get("lon")
        if lat is None or lon is None:
            continue
        try:
            pt = Point(float(lon), float(lat))
        except ValueError:
            continue
        for code, (pred, _area) in prepared.items():
            if pred.contains(pt):
                counts[code] += 1
                break

    densities = {code: counts[code] / prepared[code][1] for code in prepared}
    if not densities:
        return {}
    log_vals = {code: math.log1p(val) for code, val in densities.items()}
    min_v = min(log_vals.values())
    max_v = max(log_vals.values())
    span = max(max_v - min_v, 1e-6)
    return {code: round(40.0 + ((val - min_v) / span) * 59.0, 1) for code, val in log_vals.items()}


_OVERPASS_MIRRORS: tuple[str, ...] = (
    OVERPASS_API_URL,
    "https://overpass.kumi.systems/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
)


class OsmAmenitiesSource:
    """Queries Overpass API for Munich 15-min daily amenities and computes per-district scores."""

    def __init__(self, data_dir: Path, urls: tuple[str, ...] = _OVERPASS_MIRRORS) -> None:
        self._data_dir = data_dir
        self._urls = urls

    @property
    def source_id(self) -> str:
        return "osm"

    def _load_districts(self) -> dict[str, dict[str, Any]]:
        path = self._data_dir / DISTRICTS_FILENAME
        if not path.is_file():
            raise DataSourceError(
                self.source_id,
                f"District geometries missing at {path}. Run districts ingestion first.",
            )
        payload = cast(dict[str, Any], json.loads(path.read_text(encoding="utf-8")))
        result: dict[str, dict[str, Any]] = {}
        for feat in cast(list[dict[str, Any]], payload.get("features") or []):
            props = cast(dict[str, Any], feat.get("properties") or {})
            raw = props.get("sb_nummer") or props.get("SB_NUMMER")
            geom = feat.get("geometry")
            if raw is not None and isinstance(geom, dict):
                code = "".join(c for c in str(raw) if c.isdigit()).zfill(2)
                result[code] = cast(dict[str, Any], geom)
        return result

    async def run(self) -> int:
        started_at = datetime.now(UTC)
        try:
            geometries = self._load_districts()
            elements: list[dict[str, Any]] | None = None
            last_error: Exception | None = None
            async with httpx.AsyncClient(
                timeout=HTTP_TIMEOUT_SECONDS * 2,
                headers={"User-Agent": USER_AGENT},
            ) as client:
                for endpoint in self._urls:
                    try:
                        logger.info("Querying Overpass mirror %s for Munich amenities", endpoint)
                        resp = await client.post(endpoint, data={"data": _MUNICH_OVERPASS_QUERY})
                        resp.raise_for_status()
                        body = cast(dict[str, Any], resp.json())
                        elements = cast(list[dict[str, Any]], body.get("elements") or [])
                        break
                    except (httpx.HTTPError, ValueError) as exc:
                        last_error = exc
                        logger.warning("Overpass mirror %s failed: %s", endpoint, exc)
            if elements is None:
                raise DataSourceError(self.source_id, str(last_error or "All mirrors failed"))
            scores = compute_amenity_scores(elements, geometries)
        except (DataSourceError, OSError) as exc:
            append_ingestion_run(
                self._data_dir, self.source_id, started_at, "failed", {"error": str(exc)}
            )
            if isinstance(exc, DataSourceError):
                raise
            raise DataSourceError(self.source_id, str(exc)) from exc

        now_iso = started_at.isoformat()
        period = started_at.strftime("%Y-%m")
        records = [
            {
                "region_id": f"{MUNICH_CITY_ID}-sb{code}",
                "metric_key": "amenities_15min",
                "value": score,
                "period": period,
                "source_id": self.source_id,
                "fetched_at": now_iso,
                "confidence": "official",
                "data_kind": "statistics",
            }
            for code, score in scores.items()
        ]
        count = upsert_ingested_metrics(self._data_dir, records)
        append_ingestion_run(
            self._data_dir,
            self.source_id,
            started_at,
            "success",
            {"records": count, "pois": len(elements)},
        )
        logger.info("Ingested %d OSM amenity scores from %d POIs", count, len(elements))
        return count
