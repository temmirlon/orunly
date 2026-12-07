"""Local file-backed Munich repository for rapid dev and PostGIS-free preview.

Reads official Munich Stadtbezirke polygons downloaded by ``MunichDistrictsSource``
when present, and provides transparent baseline district statistics with explicit
source attribution, period, and confidence metadata.
"""

import json
import logging
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

from shapely.geometry import shape

from orunly.core.constants import MUNICH_CITY_ID, MUNICH_COUNTRY_CODE
from orunly.domain.models import (
    ConfidenceLevel,
    MetricDef,
    MetricValue,
    Region,
    RegionLevel,
    Source,
)
from orunly.ingestion.munich_districts import DISTRICTS_FILENAME
from orunly.ingestion.store import load_ingested_metrics
from orunly.packs.munich import MUNICH_PACK

logger = logging.getLogger(__name__)

# Columns: sb_num, name, center_lat, center_lon, rent_eur_sqm, transit,
#          green_pct, amenities, schools_10k, avg_sqm
_MUNICH_DISTRICTS_SEED: tuple[
    tuple[str, str, float, float, float, float, float, float, float, float], ...
] = (
    ("01", "Altstadt-Lehel", 48.1386, 11.5820, 22.8, 99, 18.4, 98, 7.2, 64.5),
    ("02", "Ludwigsvorstadt-Isarvorstadt", 48.1302, 11.5648, 21.6, 97, 12.1, 97, 6.8, 61.2),
    ("03", "Maxvorstadt", 48.1489, 11.5688, 21.9, 96, 11.5, 96, 8.1, 59.8),
    ("04", "Schwabing-West", 48.1652, 11.5672, 20.8, 92, 24.6, 92, 7.9, 63.4),
    ("05", "Au-Haidhausen", 48.1286, 11.5942, 20.4, 94, 15.8, 94, 8.4, 64.9),
    ("06", "Sendling", 48.1180, 11.5396, 18.6, 88, 19.2, 86, 8.2, 65.1),
    ("07", "Sendling-Westpark", 48.1172, 11.5142, 17.4, 82, 31.4, 79, 8.8, 71.3),
    ("08", "Schwanthalerhöhe", 48.1356, 11.5382, 19.5, 93, 9.8, 91, 7.5, 58.6),
    ("09", "Neuhausen-Nymphenburg", 48.1558, 11.5226, 19.8, 89, 29.7, 89, 9.1, 69.4),
    ("10", "Moosach", 48.1816, 11.5112, 16.4, 80, 22.8, 76, 8.5, 68.7),
    ("11", "Milbertshofen-Am Hart", 48.1912, 11.5702, 16.9, 83, 21.4, 78, 8.0, 62.3),
    ("12", "Schwabing-Freimann", 48.1846, 11.6130, 19.2, 84, 38.6, 81, 8.3, 66.8),
    ("13", "Bogenhausen", 48.1566, 11.6305, 19.9, 78, 36.2, 80, 9.4, 77.5),
    ("14", "Berg am Laim", 48.1282, 11.6345, 17.2, 85, 16.4, 82, 7.8, 64.2),
    ("15", "Trudering-Riem", 48.1246, 11.6746, 17.8, 74, 34.8, 75, 10.6, 84.2),
    ("16", "Ramersdorf-Perlach", 48.1016, 11.6366, 16.1, 79, 27.5, 77, 9.2, 70.6),
    ("17", "Obergiesing-Fasangarten", 48.1086, 11.5948, 17.9, 86, 20.1, 83, 8.1, 63.8),
    ("18", "Untergiesing-Harlaching", 48.0974, 11.5682, 18.9, 81, 41.2, 80, 9.0, 72.4),
    (
        "19",
        "Thalkirchen-Obersendling-Forstenried-Fürstenried-Solln",
        48.0862,
        11.5198,
        17.7,
        76,
        39.5,
        76,
        9.8,
        76.8,
    ),
    ("20", "Hadern", 48.1172, 11.4806, 17.1, 77, 33.0, 74, 9.3, 73.5),
    ("21", "Pasing-Obermenzing", 48.1496, 11.4596, 18.1, 84, 35.4, 83, 10.2, 79.1),
    ("22", "Aubing-Lochhausen-Langwied", 48.1578, 11.4112, 15.8, 68, 46.8, 66, 9.7, 81.4),
    ("23", "Allach-Untermenzing", 48.1916, 11.4622, 16.6, 69, 44.1, 68, 10.1, 83.6),
    ("24", "Feldmoching-Hasenbergl", 48.2138, 11.5396, 15.4, 71, 47.9, 67, 9.5, 74.2),
    ("25", "Laim", 48.1404, 11.5036, 18.2, 89, 17.6, 86, 8.6, 65.4),
)

_BASELINE_FETCHED_AT = datetime(2026, 12, 7, 12, 0, tzinfo=UTC)


def _extract_district_code(properties: dict[str, Any]) -> str | None:
    for key in ("sb_nummer", "SB_NUMMER", "bezirk_nr", "BEZIRK_NR", "nummer", "id"):
        raw = properties.get(key)
        if raw is not None:
            digits = "".join(ch for ch in str(raw) if ch.isdigit())
            if digits:
                return digits.zfill(2)
    return None


class LocalMunichRepository:
    """Implements ``RegionRepository`` using Munich City Pack + downloaded official GeoJSON."""

    def __init__(self, data_dir: Path) -> None:
        self._data_dir = data_dir
        self._regions: dict[str, Region] = {}
        self._metrics_by_region: dict[str, list[MetricValue]] = {}
        self._all_metrics: list[MetricValue] = []
        self._load()

    def _load_geojson_geometries(self) -> dict[str, tuple[dict[str, Any], float, float]]:
        path = self._data_dir / DISTRICTS_FILENAME
        if not path.is_file():
            logger.info("District GeoJSON not found at %s; using point fallback", path)
            return {}
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            logger.warning("Failed to parse %s: %s", path, exc)
            return {}

        result: dict[str, tuple[dict[str, Any], float, float]] = {}
        raw_features = cast(list[dict[str, Any]], payload.get("features") or [])
        for feat in raw_features:
            props = cast(dict[str, Any], feat.get("properties") or {})
            geom = feat.get("geometry")
            code = _extract_district_code(props)
            if not code or not isinstance(geom, dict):
                continue
            geom_dict = cast(dict[str, Any], geom)
            try:
                centroid = shape(geom_dict).centroid
                result[code] = (geom_dict, round(float(centroid.y), 6), round(float(centroid.x), 6))
            except Exception:
                continue
        logger.info("Loaded %d official Munich district polygons from %s", len(result), path)
        return result

    def _load(self) -> None:
        geometries = self._load_geojson_geometries()
        ingested = load_ingested_metrics(self._data_dir)
        for (
            sb_num,
            name,
            seed_lat,
            seed_lon,
            rent,
            transit,
            green_pct,
            amenities,
            schools,
            avg_sqm,
        ) in _MUNICH_DISTRICTS_SEED:
            region_id = f"{MUNICH_CITY_ID}-sb{sb_num}"
            geom_entry = geometries.get(sb_num)
            if geom_entry is not None:
                geometry, lat, lon = geom_entry
            else:
                geometry, lat, lon = None, seed_lat, seed_lon

            self._regions[region_id] = Region(
                id=region_id,
                country_code=MUNICH_COUNTRY_CODE,
                level=RegionLevel.DISTRICT,
                parent_id=MUNICH_CITY_ID,
                name_i18n={"de": name, "en": name},
                center_lat=lat,
                center_lon=lon,
                geometry=geometry,
                external_ids={"sb_nummer": sb_num},
            )

            mvs = [
                MetricValue(
                    region_id=region_id,
                    metric_key="rent_net_cold_eur_sqm",
                    value=rent,
                    period="2022-2025",
                    source_id="destatis_zensus_2022",
                    fetched_at=_BASELINE_FETCHED_AT,
                    confidence=ConfidenceLevel.ESTIMATE,
                    data_kind="baseline_estimate",
                ),
                MetricValue(
                    region_id=region_id,
                    metric_key="transit_score",
                    value=transit,
                    period="2026",
                    source_id="mvv_gtfs",
                    fetched_at=_BASELINE_FETCHED_AT,
                    confidence=ConfidenceLevel.ESTIMATE,
                    data_kind="baseline_estimate",
                ),
                MetricValue(
                    region_id=region_id,
                    metric_key="green_space_pct",
                    value=green_pct,
                    period="2025",
                    source_id="munich_open_data",
                    fetched_at=_BASELINE_FETCHED_AT,
                    confidence=ConfidenceLevel.STATISTICAL,
                    data_kind="statistics",
                ),
                MetricValue(
                    region_id=region_id,
                    metric_key="amenities_15min",
                    value=amenities,
                    period="2026",
                    source_id="osm",
                    fetched_at=_BASELINE_FETCHED_AT,
                    confidence=ConfidenceLevel.ESTIMATE,
                    data_kind="baseline_estimate",
                ),
                MetricValue(
                    region_id=region_id,
                    metric_key="schools_per_10k",
                    value=schools,
                    period="2025",
                    source_id="munich_open_data",
                    fetched_at=_BASELINE_FETCHED_AT,
                    confidence=ConfidenceLevel.STATISTICAL,
                    data_kind="statistics",
                ),
                MetricValue(
                    region_id=region_id,
                    metric_key="avg_apartment_sqm",
                    value=avg_sqm,
                    period="2022",
                    source_id="destatis_zensus_2022",
                    fetched_at=_BASELINE_FETCHED_AT,
                    confidence=ConfidenceLevel.STATISTICAL,
                    data_kind="statistics",
                ),
            ]
            overridden: list[MetricValue] = []
            seen_keys: set[str] = set()
            region_overrides = ingested.get(region_id, {})
            for mv in mvs:
                seen_keys.add(mv.metric_key)
                override = region_overrides.get(mv.metric_key)
                if override is not None:
                    fetched = datetime.fromisoformat(str(override["fetched_at"]))
                    overridden.append(
                        MetricValue(
                            region_id=region_id,
                            metric_key=mv.metric_key,
                            value=float(override["value"]),
                            period=str(override["period"]),
                            source_id=str(override["source_id"]),
                            fetched_at=fetched,
                            confidence=ConfidenceLevel(str(override["confidence"])),
                            data_kind=str(override["data_kind"]),
                        )
                    )
                else:
                    overridden.append(mv)
            # Include any additional ingested metrics beyond the baseline seed (e.g. demographics)
            for extra_key, override in region_overrides.items():
                if extra_key in seen_keys:
                    continue
                fetched = datetime.fromisoformat(str(override["fetched_at"]))
                overridden.append(
                    MetricValue(
                        region_id=region_id,
                        metric_key=extra_key,
                        value=float(override["value"]),
                        period=str(override["period"]),
                        source_id=str(override["source_id"]),
                        fetched_at=fetched,
                        confidence=ConfidenceLevel(str(override["confidence"])),
                        data_kind=str(override["data_kind"]),
                    )
                )
            self._metrics_by_region[region_id] = overridden
            self._all_metrics.extend(overridden)

    def list_regions(self, city_id: str) -> Sequence[Region]:
        if city_id != MUNICH_CITY_ID:
            return ()
        return list(self._regions.values())

    def get_region(self, region_id: str) -> Region | None:
        return self._regions.get(region_id)

    def list_metric_values(self, city_id: str) -> Sequence[MetricValue]:
        if city_id != MUNICH_CITY_ID:
            return ()
        return self._all_metrics

    def list_region_metrics(self, region_id: str) -> Sequence[MetricValue]:
        return self._metrics_by_region.get(region_id, ())

    def list_metric_defs(self, city_id: str) -> Sequence[MetricDef]:
        if city_id != MUNICH_CITY_ID:
            return ()
        return MUNICH_PACK.metrics

    def list_sources(self, city_id: str) -> Sequence[Source]:
        if city_id != MUNICH_CITY_ID:
            return ()
        return MUNICH_PACK.sources
