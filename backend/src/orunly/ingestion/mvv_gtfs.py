"""Ingestion adapter for official MVV Gesamtnetz GTFS stops (CC BY 4.0)."""

import csv
import io
import json
import logging
import math
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

import httpx
from shapely.geometry import Point, shape
from shapely.prepared import prep

from orunly.core.constants import (
    HTTP_TIMEOUT_SECONDS,
    MUNICH_CITY_ID,
    MVV_GTFS_URL,
    USER_AGENT,
)
from orunly.core.errors import DataSourceError
from orunly.ingestion.munich_districts import DISTRICTS_FILENAME
from orunly.ingestion.store import append_ingestion_run, upsert_ingested_metrics

logger = logging.getLogger(__name__)

_DEG_TO_KM_LAT = 111.32
_MUNICH_COS_LAT = math.cos(math.radians(48.137))


def _approx_area_sqkm(geom: Any) -> float:
    """Fast local planar area estimate in km² around Munich latitude."""
    km_per_deg_lon = _DEG_TO_KM_LAT * _MUNICH_COS_LAT
    return max(0.1, float(geom.area) * _DEG_TO_KM_LAT * km_per_deg_lon)


def compute_transit_scores_from_stops(
    stops_csv_text: str,
    district_geometries: dict[str, dict[str, Any]],
) -> dict[str, float]:
    """Spatially join GTFS stops to district polygons and map stop density to 0..100."""
    prepared: dict[str, tuple[Any, float]] = {}
    counts: dict[str, int] = {}
    for code, geom_dict in district_geometries.items():
        poly = shape(geom_dict)
        prepared[code] = (prep(poly), _approx_area_sqkm(poly))
        counts[code] = 0

    reader = csv.DictReader(io.StringIO(stops_csv_text))
    seen_coords: set[tuple[int, int]] = set()
    for row in reader:
        try:
            lat = float(row.get("stop_lat") or "")
            lon = float(row.get("stop_lon") or "")
        except ValueError:
            continue
        # Quick bounding-box reject outside Munich
        if not (48.05 <= lat <= 48.26 and 11.35 <= lon <= 11.74):
            continue
        # Deduplicate individual platforms at the same station (~10m bucket)
        bucket = (round(lat * 10000), round(lon * 10000))
        if bucket in seen_coords:
            continue
        seen_coords.add(bucket)

        pt = Point(lon, lat)
        for code, (pred, _area) in prepared.items():
            if pred.contains(pt):
                counts[code] += 1
                break

    densities: dict[str, float] = {
        code: counts[code] / prepared[code][1] for code in prepared if prepared[code][1] > 0
    }
    if not densities:
        return {}
    # Log-scale normalization so outer districts aren't crushed to 0 while central hubs approach 100
    log_vals = {code: math.log1p(d) for code, d in densities.items()}
    min_v = min(log_vals.values())
    max_v = max(log_vals.values())
    span = max(max_v - min_v, 1e-6)
    return {code: round(45.0 + ((val - min_v) / span) * 54.0, 1) for code, val in log_vals.items()}


class MvvGtfsSource:
    """Downloads MVV GTFS ZIP and computes real per-district transit connectivity scores."""

    def __init__(self, data_dir: Path, url: str = MVV_GTFS_URL) -> None:
        self._data_dir = data_dir
        self._url = url

    @property
    def source_id(self) -> str:
        return "mvv_gtfs"

    def _load_districts(self) -> dict[str, dict[str, Any]]:
        path = self._data_dir / DISTRICTS_FILENAME
        if not path.is_file():
            raise DataSourceError(
                self.source_id,
                f"District geometries missing at {path}. Run munich_districts first.",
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
            logger.info("Downloading MVV GTFS feed from %s", self._url)
            async with httpx.AsyncClient(
                timeout=HTTP_TIMEOUT_SECONDS * 2,
                headers={"User-Agent": USER_AGENT},
                follow_redirects=True,
            ) as client:
                resp = await client.get(self._url)
                resp.raise_for_status()
                archive_bytes = resp.content

            with zipfile.ZipFile(io.BytesIO(archive_bytes)) as zf:
                stops_text = zf.read("stops.txt").decode("utf-8-sig")

            scores = compute_transit_scores_from_stops(stops_text, geometries)
        except (httpx.HTTPError, OSError, KeyError, zipfile.BadZipFile) as exc:
            append_ingestion_run(
                self._data_dir, self.source_id, started_at, "failed", {"error": str(exc)}
            )
            raise DataSourceError(self.source_id, str(exc)) from exc

        now_iso = started_at.isoformat()
        period = started_at.strftime("%Y-%m")
        records = [
            {
                "region_id": f"{MUNICH_CITY_ID}-sb{code}",
                "metric_key": "transit_score",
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
            self._data_dir, self.source_id, started_at, "success", {"records": count}
        )
        logger.info("Ingested %d MVV GTFS transit scores", count)
        return count
