"""Spatial radius analysis (F-03) and transit travel-time estimation to Munich anchors."""

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

from orunly.core.constants import BAVARIA_RENT_INDEX_2022_TO_2026
from orunly.ingestion.zensus2022 import RENT_GRID_FILENAME

_EARTH_RADIUS_M = 6_371_000.0


@dataclass(frozen=True, slots=True)
class MunichAnchor:
    id: str
    name: str
    lat: float
    lon: float


MUNICH_ANCHORS: tuple[MunichAnchor, ...] = (
    MunichAnchor("marienplatz", "Marienplatz", 48.1372, 11.5755),
    MunichAnchor("hbf", "München Hbf", 48.1402, 11.5583),
    MunichAnchor("tum", "TUM Stammgelände", 48.1497, 11.5677),
    MunichAnchor("lmu", "LMU Hauptgebäude", 48.1508, 11.5802),
)


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    return 2.0 * _EARTH_RADIUS_M * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def estimate_transit_minutes(
    lat: float,
    lon: float,
    anchor: MunichAnchor,
    transit_score: float = 80.0,
) -> int:
    """Estimate door-to-door MVV transit minutes (walk + wait + ride)."""
    dist_km = haversine_meters(lat, lon, anchor.lat, anchor.lon) / 1000.0
    if dist_km <= 0.35:
        return 4
    # Higher transit_score => shorter walk/wait overhead and slightly faster average speed
    score_norm = max(0.0, min(1.0, (transit_score - 45.0) / 55.0))
    overhead_min = 8.5 - score_norm * 3.5
    effective_kmh = 18.0 + score_norm * 7.0
    return max(4, round(overhead_min + (dist_km / effective_kmh) * 60.0))


@dataclass(frozen=True, slots=True)
class RadiusSummary:
    lat: float
    lon: float
    radius_m: int
    zensus_cells: int
    total_units: int
    avg_rent_2022_eur_sqm: float | None
    indexed_rent_2026_est_eur_sqm: float | None
    min_rent_2022_eur_sqm: float | None
    max_rent_2022_eur_sqm: float | None
    travel_minutes: dict[str, int]


def analyze_radius(
    *,
    lat: float,
    lon: float,
    radius_m: int,
    data_dir: Path,
    transit_score: float = 80.0,
) -> RadiusSummary:
    """Analyze Zensus 2022 100m rent cells and anchor travel times inside a radius."""
    grid_path = data_dir / RENT_GRID_FILENAME
    rents: list[tuple[float, int]] = []

    if grid_path.is_file():
        payload = cast(dict[str, Any], json.loads(grid_path.read_text(encoding="utf-8")))
        for feat in cast(list[dict[str, Any]], payload.get("features") or []):
            geom = cast(dict[str, Any], feat.get("geometry") or {})
            coords = cast(list[float], geom.get("coordinates") or [])
            if len(coords) < 2:
                continue
            flon, flat = float(coords[0]), float(coords[1])
            # Fast bounding pre-filter (~0.01 deg ~ 1.1 km)
            deg_margin = (radius_m / 111_000.0) * 1.6
            if abs(flat - lat) > deg_margin or abs(flon - lon) > deg_margin * 1.5:
                continue
            if haversine_meters(lat, lon, flat, flon) <= radius_m:
                props = cast(dict[str, Any], feat.get("properties") or {})
                rent = float(props.get("rent") or 0.0)
                units = max(1, int(props.get("units") or 1))
                if rent > 0:
                    rents.append((rent, units))

    avg_2022: float | None = None
    indexed_2026: float | None = None
    min_2022: float | None = None
    max_2022: float | None = None
    total_units = sum(u for _, u in rents)

    if rents and total_units > 0:
        avg_2022 = round(sum(r * u for r, u in rents) / total_units, 2)
        indexed_2026 = round(avg_2022 * BAVARIA_RENT_INDEX_2022_TO_2026, 2)
        min_2022 = round(min(r for r, _ in rents), 2)
        max_2022 = round(max(r for r, _ in rents), 2)

    travel = {
        anchor.id: estimate_transit_minutes(lat, lon, anchor, transit_score=transit_score)
        for anchor in MUNICH_ANCHORS
    }

    return RadiusSummary(
        lat=lat,
        lon=lon,
        radius_m=radius_m,
        zensus_cells=len(rents),
        total_units=total_units,
        avg_rent_2022_eur_sqm=avg_2022,
        indexed_rent_2026_est_eur_sqm=indexed_2026,
        min_rent_2022_eur_sqm=min_2022,
        max_rent_2022_eur_sqm=max_2022,
        travel_minutes=travel,
    )
