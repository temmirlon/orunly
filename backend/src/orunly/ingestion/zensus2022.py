"""Ingestion adapter for Destatis Zensus 2022 100m grid rent & apartment size (dl-de/by-2-0)."""

import csv
import io
import json
import logging
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

import httpx
from pyproj import Transformer
from shapely.geometry import Point, shape
from shapely.prepared import prep

from orunly.core.constants import (
    HTTP_TIMEOUT_SECONDS,
    MUNICH_CITY_ID,
    USER_AGENT,
    ZENSUS2022_AREA_100M_URL,
    ZENSUS2022_RENT_100M_URL,
)
from orunly.core.errors import DataSourceError
from orunly.ingestion.munich_districts import DISTRICTS_FILENAME
from orunly.ingestion.store import append_ingestion_run, upsert_ingested_metrics

logger = logging.getLogger(__name__)

RENT_GRID_FILENAME = "munich_zensus2022_rent_100m.geojson"

# Fast EPSG:3035 bounding box covering Munich + small margin
_MUNICH_3035_X_MIN = 4422000
_MUNICH_3035_X_MAX = 4460000
_MUNICH_3035_Y_MIN = 2770000
_MUNICH_3035_Y_MAX = 2800000


def _parse_de_number(raw: str) -> float | None:
    cleaned = raw.strip().replace(",", ".")
    if not cleaned or cleaned == "-":
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def aggregate_zensus_rent_100m(
    csv_text: str,
    district_geometries: dict[str, dict[str, Any]],
) -> tuple[dict[str, float], list[dict[str, Any]]]:
    """Compute apartment-weighted rent per district and GeoJSON features for 100m cells."""
    transformer = Transformer.from_crs("EPSG:3035", "EPSG:4326", always_xy=True)
    prepared = {code: prep(shape(geom)) for code, geom in district_geometries.items()}

    weighted_sum: dict[str, float] = {code: 0.0 for code in prepared}
    weight_total: dict[str, float] = {code: 0.0 for code in prepared}
    grid_features: list[dict[str, Any]] = []

    reader = csv.DictReader(io.StringIO(csv_text), delimiter=";")
    for row in reader:
        try:
            x = int(row["x_mp_100m"])
            y = int(row["y_mp_100m"])
        except (KeyError, ValueError):
            continue
        if not (
            _MUNICH_3035_X_MIN <= x <= _MUNICH_3035_X_MAX
            and _MUNICH_3035_Y_MIN <= y <= _MUNICH_3035_Y_MAX
        ):
            continue

        rent = _parse_de_number(row.get("durchschnMieteQM") or "")
        count = _parse_de_number(row.get("AnzahlWohnungen") or "") or 1.0
        if rent is None or rent <= 0:
            continue

        lon, lat = transformer.transform(x, y)
        pt = Point(lon, lat)
        for code, pred in prepared.items():
            if pred.contains(pt):
                weighted_sum[code] += rent * count
                weight_total[code] += count
                grid_features.append(
                    {
                        "type": "Feature",
                        "geometry": {
                            "type": "Point",
                            "coordinates": [round(float(lon), 5), round(float(lat), 5)],
                        },
                        "properties": {
                            "rent": round(rent, 2),
                            "units": round(count),
                            "sb": code,
                        },
                    }
                )
                break

    district_avgs = {
        code: round(weighted_sum[code] / weight_total[code], 2)
        for code in prepared
        if weight_total[code] > 0
    }
    return (district_avgs, grid_features)


def aggregate_zensus_area_100m(
    csv_text: str,
    district_geometries: dict[str, dict[str, Any]],
) -> dict[str, float]:
    """Compute average dwelling living area (m²) per Munich district from 100m cells."""
    transformer = Transformer.from_crs("EPSG:3035", "EPSG:4326", always_xy=True)
    prepared = {code: prep(shape(geom)) for code, geom in district_geometries.items()}

    totals: dict[str, float] = {code: 0.0 for code in prepared}
    counts: dict[str, int] = {code: 0 for code in prepared}

    reader = csv.DictReader(io.StringIO(csv_text), delimiter=";")
    for row in reader:
        try:
            x = int(row["x_mp_100m"])
            y = int(row["y_mp_100m"])
        except (KeyError, ValueError):
            continue
        if not (
            _MUNICH_3035_X_MIN <= x <= _MUNICH_3035_X_MAX
            and _MUNICH_3035_Y_MIN <= y <= _MUNICH_3035_Y_MAX
        ):
            continue

        area = _parse_de_number(row.get("durchschnFlaechejeWohn") or "")
        if area is None or area <= 0:
            continue

        lon, lat = transformer.transform(x, y)
        pt = Point(lon, lat)
        for code, pred in prepared.items():
            if pred.contains(pt):
                totals[code] += area
                counts[code] += 1
                break

    return {code: round(totals[code] / counts[code], 1) for code in prepared if counts[code] > 0}


def _extract_100m_csv(archive_bytes: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(archive_bytes)) as zf:
        candidates = [n for n in zf.namelist() if "100m" in n and n.endswith(".csv")]
        if not candidates:
            raise KeyError("No 100m CSV found in Zensus ZIP archive")
        return zf.read(candidates[0]).decode("utf-8-sig", errors="replace")


class Zensus2022Source:
    """Downloads official Destatis Zensus 2022 100m grid data for rent & living area."""

    def __init__(
        self,
        data_dir: Path,
        rent_url: str = ZENSUS2022_RENT_100M_URL,
        area_url: str = ZENSUS2022_AREA_100M_URL,
    ) -> None:
        self._data_dir = data_dir
        self._rent_url = rent_url
        self._area_url = area_url

    @property
    def source_id(self) -> str:
        return "destatis_zensus_2022"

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
            async with httpx.AsyncClient(
                timeout=HTTP_TIMEOUT_SECONDS * 3,
                headers={"User-Agent": USER_AGENT},
                follow_redirects=True,
            ) as client:
                logger.info("Downloading Zensus 2022 100m rent grid from %s", self._rent_url)
                rent_resp = await client.get(self._rent_url)
                rent_resp.raise_for_status()
                rent_csv = _extract_100m_csv(rent_resp.content)

                logger.info("Downloading Zensus 2022 100m living area grid from %s", self._area_url)
                area_resp = await client.get(self._area_url)
                area_resp.raise_for_status()
                area_csv = _extract_100m_csv(area_resp.content)

            rent_avgs, grid_features = aggregate_zensus_rent_100m(rent_csv, geometries)
            area_avgs = aggregate_zensus_area_100m(area_csv, geometries)
        except (httpx.HTTPError, OSError, KeyError, zipfile.BadZipFile) as exc:
            append_ingestion_run(
                self._data_dir, self.source_id, started_at, "failed", {"error": str(exc)}
            )
            raise DataSourceError(self.source_id, str(exc)) from exc

        self._data_dir.mkdir(parents=True, exist_ok=True)
        grid_path = self._data_dir / RENT_GRID_FILENAME
        grid_payload = {"type": "FeatureCollection", "features": grid_features}
        grid_path.write_text(json.dumps(grid_payload, ensure_ascii=False), encoding="utf-8")
        logger.info("Saved %d Munich 100m Zensus rent cells to %s", len(grid_features), grid_path)

        now_iso = started_at.isoformat()
        records: list[dict[str, Any]] = []
        for code, val in rent_avgs.items():
            records.append(
                {
                    "region_id": f"{MUNICH_CITY_ID}-sb{code}",
                    "metric_key": "rent_net_cold_eur_sqm",
                    "value": val,
                    "period": "2022 (Zensus)",
                    "source_id": self.source_id,
                    "fetched_at": now_iso,
                    "confidence": "official",
                    "data_kind": "statistics",
                }
            )
        for code, val in area_avgs.items():
            records.append(
                {
                    "region_id": f"{MUNICH_CITY_ID}-sb{code}",
                    "metric_key": "avg_apartment_sqm",
                    "value": val,
                    "period": "2022 (Zensus)",
                    "source_id": self.source_id,
                    "fetched_at": now_iso,
                    "confidence": "official",
                    "data_kind": "statistics",
                }
            )

        count = upsert_ingested_metrics(self._data_dir, records)
        append_ingestion_run(
            self._data_dir,
            self.source_id,
            started_at,
            "success",
            {"records": count, "grid_cells": len(grid_features)},
        )
        return count
